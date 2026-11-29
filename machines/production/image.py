#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["pyyaml", "huggingface_hub", "torch==2.11.0", "diffusers==0.43.0", "transformers==5.24.1", "accelerate==1.16.0", "safetensors", "sentencepiece"]
# [tool.uv.sources]
# torch = { index = "pytorch-cu128" }
# [[tool.uv.index]]
# name = "pytorch-cu128"
# url = "https://download.pytorch.org/whl/cu128"
# explicit = true
# ///
"""image.py: the studio's image models (images/), on this bay's card. An order in, a post take out, landed.

    image.py status                       each model, placed or not; the card's free memory; orders not landed
    image.py install [NAME] [--from DIR]  place a model's files, from Hugging Face or a folder holding them; every file checked
    image.py make "PROMPT" [--shots N] [--seed S] [--size WxH] [--model NAME] [--id ID] [--for WHO]
    image.py order FILE                   an order as a request carries it: JSON, make's fields
    image.py deliver [TAKE]               land what has not landed (post.yml's deliver:)

An order is a post take (troves/post) in %LOCALAPPDATA%\\<node>\\image\\orders\\: route.json, 0-source\\order.json,
1-image\\ (a PNG a shot, record.json), each sealed, and delivered as post delivers.
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import secrets
import shutil
import socket
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))
import scopes  # noqa: E402
SPREAD = HERE / "images"
MAX_SHOTS = 8
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def spread(where=SPREAD):
    import yaml
    return {p.stem: yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(where.glob("*.yml"))}


def root(node):
    return pathlib.Path(os.environ.get("LOCALAPPDATA", pathlib.Path.home() / ".local/state")) / node / "image"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def git_blob(path):
    data = pathlib.Path(path).read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def check(model, d, deep):
    """What is wrong with a model's files in d; sizes always, hashes when deep."""
    wrong = []
    for f in model["files"]:
        p = d / f["path"]
        if not p.is_file():
            wrong.append(f"{f['path']}: missing")
        elif p.stat().st_size != f["size"]:
            wrong.append(f"{f['path']}: {p.stat().st_size} bytes, not {f['size']}")
        elif deep and "sha256" in f and sha256(p) != f["sha256"]:
            wrong.append(f"{f['path']}: sha256 differs")
        elif deep and "git" in f and git_blob(p) != f["git"]:
            wrong.append(f"{f['path']}: git blob differs")
    return wrong


def card():
    """(free MiB, total MiB, [what holds it]) or None where there is no nvidia-smi."""
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=memory.free,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=15).stdout.split("\n")[0]
        apps = subprocess.run(["nvidia-smi", "--query-compute-apps=process_name,used_memory", "--format=csv,noheader"],
                              capture_output=True, text=True, timeout=15).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    free, total = (int(x) for x in q.split(","))
    return free, total, [a.strip() for a in apps.splitlines() if a.strip().endswith("MiB")]


def order_from(fields, models, placed, now=None):
    """An order's fields, checked and filled in: what make and order both run. Raises ValueError."""
    prompt = str(fields.get("prompt", "")).strip()
    if not prompt:
        raise ValueError("an order needs a prompt")
    name = fields.get("model") or (placed[0] if placed else None)
    if name not in models:
        raise ValueError(f"no image model {name!r} here (images/: {', '.join(models) or 'none'})")
    shots = int(fields.get("shots", 1))
    if not 1 <= shots <= MAX_SHOTS:
        raise ValueError(f"shots: 1 to {MAX_SHOTS}")
    seed = fields.get("seed")
    seed = secrets.randbelow(2**31) if seed is None else int(seed)
    m = re.fullmatch(r"(\d+)x(\d+)", str(fields.get("size", "1024x1024")))
    w, h = (int(m[1]), int(m[2])) if m else (0, 0)
    if not (512 <= w <= 2048 and 512 <= h <= 2048 and w % 16 == 0 and h % 16 == 0):
        raise ValueError("size: WxH, each 512 to 2048 and a multiple of 16")
    now = now or datetime.datetime.now(datetime.timezone.utc)
    oid = fields.get("id") or now.strftime("%Y%m%d-%H%M%S-") + hashlib.sha256(
        f"{prompt}|{name}|{seed}|{shots}".encode()).hexdigest()[:8]
    if not NAME.match(oid):
        raise ValueError("id: letters, digits, '.', '_' and '-'")
    who = fields.get("for")
    if who is not None and not NAME.match(str(who)):
        raise ValueError("for: letters, digits, '.', '_' and '-'")
    o = {"id": oid, "prompt": prompt, "model": name, "shots": shots, "seed": seed, "size": f"{w}x{h}"}
    return {**o, "for": str(who)} if who is not None else o


def take_of(o, model):
    """The order as a post take: its order.json's bytes and route.json, named as post-receive checks it."""
    raw = (json.dumps(o, indent=2) + "\n").encode()
    route = {"out": o["id"], "show": None, "for": {"crew": "production", "recipe": "image"},
             "steps": [{"step": "image", "model": o["model"], "revision": model["revision"]}],
             "source": [{"name": "order.json", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}],
             "settings": {}}
    digest = hashlib.sha256(json.dumps(route, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return raw, {**route, "id": f"{o['id']}.{digest[:8]}", "sha256": digest}


def own_lines(o, model, shots, when):
    """image.scopes: this reader's lines for the take, made with it and sealed with its shots."""
    out = [scopes.line("prompt", o["prompt"]), scopes.line("order", o["id"]), scopes.line("for", o.get("for")),
           scopes.line("model", o["model"], "revision", model["revision"]),
           scopes.line("size", o["size"]), scopes.line("steps", model["steps"]), scopes.line("made", when)]
    out += [scopes.line("shot", pathlib.Path(s["file"]).stem, "seed", s["seed"]) for s in shots]
    return [x for x in out if "." in x]


def seal(d):
    lines = [f"{sha256(f)}  {f.relative_to(d).as_posix()}"
             for f in sorted(d.rglob("*")) if f.is_file() and f.name != "SHA256SUMS"]
    (d / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def run(o, model, node):
    src = root(node) / "models" / o["model"]
    wrong = check(model, src, deep=False)
    if wrong:
        sys.exit(f"image: {o['model']} is not placed ({wrong[0]}): fcpm image install {o['model']}")
    raw, route = take_of(o, model)
    take = root(node) / "orders" / route["id"]
    if take.exists():
        print(f"already made: {take}")
        return take
    c = card()
    need = model.get("vram", 0)
    if c and need and c[0] < need:
        sys.exit(f"image: the card has {c[0]} MiB free, {o['model']} needs {need}; holding it: {'; '.join(c[2]) or 'unknown'}")

    import torch
    from diffusers import DiffusionPipeline
    from PIL.PngImagePlugin import PngInfo

    part = take.with_name(f".{take.name}.partial")
    shutil.rmtree(part, ignore_errors=True)
    (part / "0-source").mkdir(parents=True)
    (part / "0-source" / "order.json").write_bytes(raw)
    seal(part / "0-source")
    out = part / "1-image"
    out.mkdir()

    t = time.time()
    pipe = DiffusionPipeline.from_pretrained(src, dtype=torch.bfloat16)
    pipe.enable_model_cpu_offload()
    loaded = round(time.time() - t, 1)
    torch.cuda.reset_peak_memory_stats()
    w, h = (int(x) for x in o["size"].split("x"))
    shots = []
    for i in range(o["shots"]):
        seed = o["seed"] + i
        t = time.time()
        img = pipe(prompt=o["prompt"], width=w, height=h, num_inference_steps=model["steps"],
                   guidance_scale=model["guidance"], generator=torch.Generator("cuda").manual_seed(seed)).images[0]
        info = PngInfo()
        info.add_text("fcpm", json.dumps({"prompt": o["prompt"], "model": o["model"], "revision": model["revision"],
                                          "seed": seed, "steps": model["steps"], "size": o["size"]}))
        name = f"{i + 1:02d}-{seed}.png"
        img.save(out / name, pnginfo=info)
        shots.append({"file": name, "seed": seed, "seconds": round(time.time() - t, 1)})
        print(f"{name}  {shots[-1]['seconds']}s", flush=True)

    import diffusers
    record = {"take": take.name, "node": node, "model": o["model"], "revision": model["revision"],
              "steps": model["steps"], "guidance": model["guidance"], "size": o["size"], "prompt": o["prompt"],
              "shots": shots, "load_seconds": loaded,
              "peak_vram_mib": round(torch.cuda.max_memory_allocated() / 2**20),
              "torch": torch.__version__, "diffusers": diffusers.__version__,
              "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    (out / "record.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8", newline="\n")
    (out / "image.scopes").write_text("\n".join(own_lines(o, model, shots, record["at"][:10])) + "\n",
                                      encoding="utf-8", newline="\n")
    seal(out)
    route.update(admitted=datetime.datetime.now().astimezone().isoformat(timespec="seconds"), by=socket.gethostname())
    (part / "route.json").write_text(json.dumps(route, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    os.replace(part, take)
    print(take)
    return take


def post_module():
    sys.path.insert(0, str(REPO / "troves" / "post"))
    try:
        import post
    except ImportError:
        return None
    return post


def deliver(node, only=None):
    """Every order not yet landed, by post's own delivery; each line says what happened."""
    post = post_module()
    if not post:
        return ["not landed: troves/post is not checked out here"]
    import yaml
    d = (yaml.safe_load((HERE / "post.yml").read_text(encoding="utf-8")) or {}).get("deliver")
    if not d:
        return ["not landed: post.yml names no deliver:"]
    return post.deliver({"root": root(node) / "orders", "deliver": dict(d)}, only) or ["nothing waiting to land"]


def waiting(node):
    """Orders with a sealed folder not yet receipted by the landing."""
    post = post_module()
    orders = root(node) / "orders"
    if not post or not orders.is_dir():
        return []
    return [t.name for t in post.takes({"root": orders})
            if any(not post.receipt_file(t, i).is_file() for i in post.deliverables(t, post.route_of(t)))]


def install(name, model, node, src):
    d = root(node) / "models" / name
    d.mkdir(parents=True, exist_ok=True)
    paths = [f["path"] for f in model["files"]]
    if src:
        for p in paths:
            a, b = pathlib.Path(src) / p, d / p
            if b.is_file() and b.stat().st_size == a.stat().st_size:
                continue
            b.parent.mkdir(parents=True, exist_ok=True)
            print(f"copy {p}", flush=True)
            shutil.copyfile(a, b)
    else:
        from huggingface_hub import snapshot_download
        snapshot_download(model["repo"], revision=model["revision"], local_dir=d, allow_patterns=paths)
    print("checking every file's hash", flush=True)
    wrong = check(model, d, deep=True)
    for w in wrong:
        print(f"  {w}")
    print(f"{name}: {'NOT placed' if wrong else 'placed'} at {d}")
    return 1 if wrong else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="fcpm image")
    ap.add_argument("--node", default="editing-bay-1")
    sub = ap.add_subparsers(dest="verb")
    sub.add_parser("status")
    i = sub.add_parser("install")
    i.add_argument("name", nargs="?")
    i.add_argument("--from", dest="src")
    mk = sub.add_parser("make")
    mk.add_argument("prompt")
    for f in ("shots", "seed"):
        mk.add_argument(f"--{f}", type=int)
    for f in ("size", "model", "id", "for"):
        mk.add_argument(f"--{f}")
    od = sub.add_parser("order")
    od.add_argument("file")
    dl = sub.add_parser("deliver")
    dl.add_argument("take", nargs="?")
    a = ap.parse_args(argv)

    models = spread()
    placed = [n for n, m in models.items() if not check(m, root(a.node) / "models" / n, deep=False)]
    if a.verb in (None, "status"):
        for n, m in models.items():
            print(f"{n:20} {m['size'] / 2**30:5.1f} GiB  {'placed' if n in placed else 'not placed'}  {m['license']}")
        c = card()
        print(f"card: {c[0]} of {c[1]} MiB free" + (f"; holding it: {'; '.join(c[2])}" if c[2] else "") if c else "card: no nvidia-smi")
        w = waiting(a.node)
        print(f"orders: {root(a.node) / 'orders'}" + (f"; not landed: {', '.join(w)}" if w else ""))
        return 0
    if a.verb == "deliver":
        for line in deliver(a.node, a.take):
            print(line)
        return 1 if waiting(a.node) else 0
    if a.verb == "install":
        name = a.name or next(iter(models), None)
        if name not in models:
            sys.exit(f"image: no image model {name!r} (images/)")
        return install(name, models[name], a.node, a.src)
    fields = json.loads(pathlib.Path(a.file).read_text(encoding="utf-8")) if a.verb == "order" else \
        {k: v for k, v in vars(a).items() if k in ("prompt", "shots", "seed", "size", "model", "id", "for") and v is not None}
    try:
        o = order_from(fields, models, placed)
    except ValueError as e:
        sys.exit(f"image: {e}")
    take = run(o, models[o["model"]], a.node)
    for line in deliver(a.node, take.name):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
