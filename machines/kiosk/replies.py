#!/usr/bin/env python3
"""replies: the door's intake for what a wizard made. A wizard is a page that helps a person form
one reply (site/lights.md was the first; /host/ the second; /check-in/ the first public one). The reply travels in a bottle: a
signed transfer, as AC1 frames for a camera, or the same bytes set down over the LAN (POST /drop).
A bottle is KEPT FIRST, as the file it arrived as; on the next pass it is read, checked and applied,
or held with the reason. Nothing is refused at the door, and nothing is applied on arrival.

    replies.py take                 one pass over the inbox: apply what is good, hold what is not
    replies.py status               each room's state, then what is held and why
    replies.py friends              who signs for us: name and fingerprint
    replies.py trust <fp> <name>    add one (a phone's key, from a held reply or the wizard's page)

Helms are peers (machines/helms.yml). A reply whose wizard another job's helm holds is not read for
its meaning here: it is passed, as it came, to that helm's /drop, and moved to routed/. While that helm
does not answer, it waits in the inbox and is passed on a later pass. A machine that wears an intake
(helms.yml `intakes:`) and no helm applies nothing: what no helm holds, or what it cannot read, goes to its
`hands_to` helm.

Under the door's state (~/.local/state/media-node/replies on Linux, %LOCALAPPDATA%\\media-node\\replies):
    inbox/      set down, not yet read         applied/     read, good, acted on
    held/       read, not acted on             state/<room>.json   what a room's page reads
    routed/     passed to the helm that holds its wizard
    visits.ndjson   one line per check-in shown to us, timed when it was read
    seats/queue/    an advocate seat called in by hand (wizard:seat+run), waiting; machines/digitization/seats runs
                    it, keeps seats/runs/<nonce>/, and files its finished reply as asks/answers/<nonce>.json
    asks/queue/     a question for the model (wizard:model+ask), waiting its turn; asks/answers/<nonce>.json
                    its answer, written by machines/digitization/asks; asks/recall.json what wizard:loop+recall
                    brought back into the loop
A form's reply (wizard:site+answers) goes where the tanks' replies go: the drain's archive,
~/fcpm/answers/<tank>/ ($FCPM_ANSWERS), one file per reply, in the site-worker's record shape.
An ask of the library (wizard:library+ask, +urgent) goes to the library's own inbox, ~/code/library/inbox/<lane>/
($FCPM_LIBRARY), at the helm that holds it; machines/library.py takes it from there (docs/library.md).
    log.ndjson  one line per arrival and per verdict        nonces.json   replies already applied
The signature is read by the composer (verify-bottle.mjs, Node, troves/scanner/composer); without it
the payload's hash is still checked here and the reply is applied as `unverified`. docs/kiosk.md, Replies.
"""
import base64
import datetime
import hashlib
import itertools
import json
import os
import pathlib
import re
import secrets
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STATE = (pathlib.Path(os.environ["LOCALAPPDATA"]) if "LOCALAPPDATA" in os.environ
         else pathlib.Path.home() / ".local" / "state") / "media-node" / "replies"
COMPOSER = ROOT / "troves" / "scanner" / "composer"
ANSWERS = pathlib.Path(os.environ.get("FCPM_ANSWERS") or pathlib.Path.home() / "fcpm" / "answers")
SCHEMA = "fcpm.reply/v0"
TRANSFER = "anecdote.transfer/v1"
MAX_BYTES = 64 * 1024          # a reply is words; a file in a form is a longer bottle, for later
SKEW = datetime.timedelta(days=1)   # `issued` may be this far from our clock: phones drift, bottles wait
AGELESS = {"wizard:site+answers", "wizard:keys+birth"}  # a form's answers are good however long they were kept; only a future `issued` is held
NONCES_KEPT = 5000
HELMS = pathlib.Path(os.environ.get("FCPM_HELMS") or ROOT / "machines" / "helms.yml")   # FCPM_HELMS: a test's own map
ROUTE_TIMEOUT = 10


def now():
    return datetime.datetime.now().astimezone()


def load_yaml(path):
    import yaml
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


# ---- rooms --------------------------------------------------------------------------------------

def rooms():
    """{id: its rooms/<id>.yml}, every room the kiosk knows."""
    out = {}
    for f in sorted((HERE / "rooms").glob("*.yml")):
        cfg = load_yaml(f)
        if cfg.get("room"):
            out[str(cfg["room"])] = cfg
    return out


def room_state(room):
    try:
        return json.loads((STATE / "state" / ("%s.json" % room)).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def room_now(room, cfg=None, at=None):
    """What a room's page shows: hosting only while a reply says so and its `until` has not passed;
    gear lit as the last reply left it, or as `usually:` says while no reply has spoken."""
    cfg = cfg or rooms().get(room) or {}
    at = at or now()
    s = room_state(room)
    hosting = bool(s.get("hosting"))
    if hosting and s.get("until"):
        try:
            hosting = datetime.datetime.fromisoformat(s["until"]) > at
        except ValueError:
            hosting = False
    present = s.get("present") if isinstance(s.get("present"), list) else None
    gear = []
    for g in cfg.get("gear") or []:
        lit = (g["id"] in present) if present is not None else bool(g.get("usually"))
        gear.append({"id": g["id"], "name": g.get("name", g["id"]), "say": g.get("say", ""),
                     "count": g.get("count"), "lit": lit})
    return {"room": room, "hosting": hosting, "host": s.get("host") if hosting else None,
            "since": s.get("since") if hosting else None, "until": s.get("until") if hosting else None,
            "gear": gear, "spoken": present is not None, "trust": s.get("trust")}


# ---- arrivals -------------------------------------------------------------------------------------

def log(entry):
    STATE.mkdir(parents=True, exist_ok=True)
    entry = dict({"at": now().isoformat(timespec="seconds")}, **entry)
    with open(STATE / "log.ndjson", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


_arrivals = itertools.count()


def name_for():
    """Sorts by arrival (take() reads in name order), to the microsecond: a line of phones at once. Windows' clock
    can give two arrivals the same microsecond, so this door's own count of them comes before the random part."""
    return "%s-%06d-%s" % (datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ"),
                           next(_arrivals) % 1000000, secrets.token_hex(3))


def drop(data, origin="", kind="json"):
    """Keep a bottle exactly as it was set down. Returns its name; `take()` reads it later."""
    if not isinstance(data, (bytes, bytearray)):
        data = str(data).encode("utf-8")
    if len(data) > MAX_BYTES:
        raise ValueError("too big: %d bytes, %d allowed" % (len(data), MAX_BYTES))
    (STATE / "inbox").mkdir(parents=True, exist_ok=True)
    name = name_for()
    (STATE / "inbox" / ("%s.%s" % (name, kind))).write_bytes(bytes(data))
    log({"name": name, "kept": kind, "bytes": len(data), "from": origin})
    return name


def drop_frames(frames, origin=""):
    """AC1 frames as a camera read them, one per line: the eyes' path (troves/scanner page.py)."""
    return drop("\n".join(f for f in frames if isinstance(f, str)), origin, "frames")


def where(name):
    """inbox, routed, applied or held, with the last word said about it; None if never seen."""
    for folder in ("inbox", "routed", "applied", "held"):
        if list((STATE / folder).glob(name + ".*")) if (STATE / folder).is_dir() else []:
            why = ""
            try:
                for line in (STATE / "log.ndjson").read_text(encoding="utf-8").splitlines():
                    row = json.loads(line)
                    if row.get("name") == name and (row.get("verdict") or row.get("waiting")):
                        why = row.get("why", "")
            except (OSError, ValueError):
                pass
            return {"name": name, "state": folder, "why": why}
    return None


# ---- reading ---------------------------------------------------------------------------------------

def friends():
    try:
        return json.loads((STATE / "friends.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def node_exe():
    for c in (shutil.which("node"), pathlib.Path.home() / ".local" / "share" / "pnpm" / "bin" / "node",
              "/usr/local/bin/node", "/usr/bin/node"):
        if c and pathlib.Path(c).is_file():
            return str(c)
    return None


def composer_reads(payload):
    """Ask the composer (verify-bottle.mjs) to read a transfer or frames. None when it cannot be asked."""
    node = node_exe()
    if not node or not (COMPOSER / "transfer.mjs").is_file():
        return None
    try:
        out = subprocess.run([node, str(HERE / "verify-bottle.mjs"), str(COMPOSER)],
                             input=json.dumps(dict(payload, friends=[f["fingerprint"] for f in friends()])),
                             capture_output=True, text=True, timeout=60, cwd=str(ROOT))
        return json.loads(out.stdout) if out.returncode == 0 and out.stdout.strip() else \
            {"ok": False, "errors": ["verifier: " + (out.stderr.strip() or "exit %d" % out.returncode)[:200]]}
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return {"ok": False, "errors": ["verifier: %r" % exc]}


def trust_of(v):
    return "friend" if v.get("trusted") else "unsigned" if v.get("unsigned") else "signed"


def hash_ok(transfer):
    """The payload's own check, in Python: its bytes hash to its `hash`."""
    try:
        data = base64.b64decode(transfer["bytes"])
        return "sha256:" + hashlib.sha256(data).hexdigest() == transfer.get("hash"), data
    except (KeyError, TypeError, ValueError):
        return False, None


def read(path):
    """A kept bottle -> (reply dict, meta) or (None, why). meta: by, trust, kind."""
    raw = path.read_bytes()
    if path.suffix == ".frames":
        frames = raw.decode("utf-8", "replace").splitlines()
        v = composer_reads({"frames": frames})
        if v is None:
            return None, "frames need the composer (node and troves/scanner)"
        if not v.get("ok"):
            return None, "; ".join(v.get("errors") or ["unreadable frames"])
        return parse_reply(v.get("text")), {"by": v.get("by"), "kind": v.get("kind"),
                                             "trust": trust_of(v)}
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None, "not JSON"
    if not isinstance(obj, dict):
        return None, "not an object"
    if obj.get("schema") == TRANSFER:
        ok, data = hash_ok(obj)
        if not ok:
            return None, "payload hash mismatch"
        v = composer_reads({"transfer": obj})
        if v is None:
            return parse_reply(data.decode("utf-8", "replace")), {
                "by": (obj.get("sig") or {}).get("by"), "kind": obj.get("kind"), "trust": "unverified"}
        if not v.get("ok"):
            return None, "; ".join(v.get("errors") or ["signature"])
        return parse_reply(v.get("text")), {"by": v.get("by"), "kind": v.get("kind"),
                                             "trust": trust_of(v)}
    return obj, {"by": None, "kind": None, "trust": "unsigned"}


def parse_reply(text):
    try:
        r = json.loads(text or "")
        return r if isinstance(r, dict) else None
    except ValueError:
        return None


# ---- the wizards known here ------------------------------------------------------------------------

def host_reply(reply, meta):
    """wizard:kiosk+host: somebody is hosting a room (or has left it), and what is in it."""
    cfg = rooms().get(str(reply.get("room") or ""))
    if not cfg:
        return "no such room: %r" % reply.get("room")
    hosting = reply.get("hosting")
    if hosting not in (True, False):
        return "hosting must be true or false"
    host = str(reply.get("host") or "").strip()
    if hosting and not (0 < len(host) <= 40):
        return "host: a name, up to 40 characters"
    until = None
    if hosting and reply.get("until"):
        try:
            until = datetime.datetime.fromisoformat(str(reply["until"]))
            if until.tzinfo is None:
                until = until.astimezone()
        except ValueError:
            return "until: not a time"
        if until <= now():
            return "until has already passed"
    ids = {g["id"] for g in cfg.get("gear") or []}
    present = reply.get("present")
    if present is not None and not (isinstance(present, list) and all(isinstance(p, str) for p in present)):
        return "present: a list of gear ids"
    unknown = [p for p in present or [] if p not in ids]
    state = room_state(cfg["room"])
    new = {"room": cfg["room"], "hosting": hosting, "host": host or state.get("host"),
           "since": state.get("since") if hosting and state.get("hosting") else (now().isoformat(timespec="seconds") if hosting else None),
           "until": until.isoformat(timespec="seconds") if until else None,
           "present": [p for p in present if p in ids] if present is not None else state.get("present"),
           "by": meta.get("by"), "trust": meta.get("trust"),
           "applied": now().isoformat(timespec="seconds"), "wizard_at": reply.get("at")}
    if not hosting:
        new["left"] = now().isoformat(timespec="seconds")
    (STATE / "state").mkdir(parents=True, exist_ok=True)
    tmp = STATE / "state" / ("%s.json.new" % cfg["room"])
    tmp.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, STATE / "state" / ("%s.json" % cfg["room"]))
    note = "%s %s %s" % (host or "somebody", "hosting" if hosting else "left", cfg["room"])
    return None, note + ("; unknown gear ignored: %s" % ", ".join(unknown) if unknown else "")


def checkin_reply(reply, meta):
    """wizard:kiosk+checkin: somebody showed us their check-in. One visit, timed when we read it; when they
    made it (`issued`) is theirs to say. Everything in it may be empty."""
    for key, most in (("name", 80), ("email", 254), ("reason", 80)):
        v = reply.get(key)
        if v is not None and not (isinstance(v, str) and len(v) <= most):
            return "%s: text, up to %d characters" % (key, most)
    visit = {"seen": now().isoformat(timespec="seconds"), "issued": reply.get("issued"),
             "name": reply.get("name"), "email": reply.get("email"), "reason": reply.get("reason"),
             "by": meta.get("by"), "trust": meta.get("trust"), "wizard_at": reply.get("at")}
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / "visits.ndjson", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(visit, ensure_ascii=False) + "\n")
    return None, "%s checked in%s" % (visit["name"] or "somebody", " (%s)" % visit["reason"] if visit["reason"] else "")


def visits(day=None):
    """The check-ins read on `day` (a date; today by default), oldest first."""
    day = day or now().date()
    out = []
    try:
        for line in (STATE / "visits.ndjson").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if datetime.datetime.fromisoformat(row["seen"]).date() == day:
                out.append(row)
    except (OSError, ValueError, KeyError):
        pass
    return out


def answer_value(v):
    return isinstance(v, (str, bool)) or (isinstance(v, list) and all(isinstance(x, str) for x in v))


def answers_reply(reply, meta):
    """wizard:site+answers: a form's reply, shown to our camera instead of (or as well as) sent to its tank.
    It joins the tank's archive as the drain writes it, `origin` saying it came by camera; a reference
    the archive already holds (it went by the tank too) is noted, not written twice. Fields are kept as
    they came: the tank's own schema is the site-worker's, and bad data is data."""
    tank = str(reply.get("tank") or "")
    if not tank or len(tank) > 40 or not all(ch.isalnum() or ch in "@._-" for ch in tank):
        return "tank: a tank's name"
    reference = str(reply.get("reference") or "")
    if not (8 <= len(reference) <= 64 and all(ch.isalnum() or ch == "-" for ch in reference)):
        return "reference: the form's reference"
    answers = reply.get("answers")
    if not isinstance(answers, dict) or not all(isinstance(k, str) and answer_value(v) for k, v in answers.items()):
        return "answers: names and text, yes, or lists of text"
    answers = dict(answers)
    sku = answers.pop("sku", None)
    folder = ANSWERS / tank
    if folder.is_dir() and any(folder.glob("*--%s.json" % reference)):
        return None, "%s %s: already in the tank's archive" % (tank, reference[:8])
    received = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    record = {"form": tank, "received": received, "reference": reference, "origin": "camera",
              "sku": sku if isinstance(sku, str) else None, "answers": answers,
              "issued": reply.get("issued"), "by": meta.get("by"), "trust": meta.get("trust"), "wizard_at": reply.get("at")}
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = folder / ("%s--%s.json" % (received.replace(":", "-"), reference))
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False))
    return None, "%s %s: into the tank's archive" % (tank, reference[:8])


ASK_SHAPE = ROOT / "machines" / "production" / "shapes" / "ask.yml"
ASK_TURNS = 24
URGENT = 600           # seconds an answer rides the public loop after it is given; after, it is on hand, not on air
RECALLED_FOR = 600     # seconds a recalled answer rides it again
RECALL_MOST = 20       # answers one recall may ask for


def ask_reply(reply, meta):
    """wizard:model+ask: a question for the model, with whatever context the asker quoted in, as OpenAI-enough
    messages (a role and its text; no model, no bay, no session). It is queued here, one file a question, oldest
    first; machines/digitization/asks answers them one at a time and keeps each answer under the question's
    nonce, which is how the asker's inbox finds it in the public loop."""
    msgs = reply.get("messages")
    if not isinstance(msgs, list) or not 1 <= len(msgs) <= ASK_TURNS:
        return "messages: a list of 1 to %d" % ASK_TURNS
    for m in msgs:
        if not (isinstance(m, dict) and m.get("role") in ("system", "user", "assistant")
                and isinstance(m.get("content"), str)):
            return "messages: each a role (system, user or assistant) and its text"
    if msgs[-1]["role"] != "user" or not msgs[-1]["content"].strip():
        return "messages: the last is the question (role user)"
    nonce = str(reply.get("nonce") or "")
    if not (8 <= len(nonce) <= 64 and all(ch.isascii() and (ch.isalnum() or ch in "-_") for ch in nonce)):
        return "nonce: 8 to 64 letters, digits, dashes or underscores (the answer is filed under it)"
    size = sum(len(m["content"]) for m in msgs)
    limit = int((load_yaml(ASK_SHAPE) or {}).get("limit") or 1500)
    if size > limit:
        return "messages: %d characters; model+ask takes %d" % (size, limit)
    queued = now().isoformat(timespec="seconds")
    entry = {"nonce": nonce, "issued": reply.get("issued"), "queued": queued, "shape": "model+ask",
             "messages": [{"role": m["role"], "content": m["content"]} for m in msgs],
             "by": meta.get("by"), "trust": meta.get("trust"), "wizard_at": reply.get("at")}
    folder = STATE / "asks" / "queue"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ("%s--%s.json" % (queued.replace(":", "-"), nonce))).write_text(
        json.dumps(entry, ensure_ascii=False), encoding="utf-8")
    return None, "a question queued for the model (%d characters)" % size


def recall_reply(reply, meta):
    """wizard:loop+recall: bring answers back into the public loop after they fell off it (they stay on hand).
    `nonces` names the questions; `mode` is takeover (shown at once, the loop then goes back to normal: what one
    person asking for theirs wants) or inject (back in the running loop for RECALLED_FOR seconds). Kept as
    asks/recall.json; machines/digitization/asks makes the index again from it."""
    nonces = reply.get("nonces")
    if not isinstance(nonces, list) or not 1 <= len(nonces) <= RECALL_MOST or not all(isinstance(n, str) for n in nonces):
        return "nonces: a list of 1 to %d" % RECALL_MOST
    mode = reply.get("mode") or ("takeover" if len(nonces) == 1 else "inject")
    if mode not in ("takeover", "inject"):
        return "mode: takeover or inject"
    have = [n for n in nonces if (STATE / "asks" / "answers" / ("%s.json" % n)).is_file()
            and all(ch.isascii() and (ch.isalnum() or ch in "-_") for ch in n)]
    if not have:
        return "no answer on hand for %s" % ", ".join("…" + n[-6:] for n in nonces[:3])
    path = STATE / "asks" / "recall.json"
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        kept = {}
    at = now().isoformat(timespec="seconds")
    kept.update({n: {"at": at, "mode": mode} for n in have})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(kept), encoding="utf-8")
    return None, "%d answer%s back in the loop (%s)" % (len(have), "" if len(have) == 1 else "s", mode)


# ---- an advocate seat called in by hand (wizard:seat+run), by the helm that holds the seat ----

SEAT_QUOTES = 5        # earlier replies one call may quote in
SEAT_QUOTED = 8000     # characters of them, all told


def seat_reply(reply, meta):
    """{seat, note?, quote?}: run this seat now. `quote` is earlier replies, whole, which the seat is shown as relayed
    context. Queued as seats/queue/<queued>--<nonce>.json; machines/digitization/seats runs it and files the finished
    reply under this call's nonce, the way an answer comes back in the public loop."""
    seat = str(reply.get("seat") or "")
    names = [a.get("name") for a in (load_yaml(ROOT / "advocate.yml").get("advocates") or []) if isinstance(a, dict)]
    if seat not in names:
        return "seat: %r is no seat in advocate.yml" % seat
    nonce = str(reply.get("nonce") or "")
    if not (8 <= len(nonce) <= 64 and all(ch.isascii() and (ch.isalnum() or ch in "-_") for ch in nonce)):
        return "nonce: 8 to 64 letters, digits, dashes or underscores (the reply is filed under it)"
    quote = reply.get("quote") or []
    if not isinstance(quote, list) or len(quote) > SEAT_QUOTES or not all(isinstance(q, dict) for q in quote):
        return "quote: a list of at most %d earlier replies" % SEAT_QUOTES
    if len(json.dumps(quote, ensure_ascii=False)) > SEAT_QUOTED:
        return "quote: more than %d characters" % SEAT_QUOTED
    queued = now().isoformat(timespec="seconds")
    entry = {"nonce": nonce, "seat": seat, "note": str(reply.get("note") or "")[:400], "quote": quote,
             "issued": reply.get("issued"), "queued": queued, "wizard_at": reply.get("at"),
             "by": meta.get("by"), "trust": meta.get("trust")}
    folder = STATE / "seats" / "queue"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ("%s--%s.json" % (queued.replace(":", "-"), nonce))).write_text(
        json.dumps(entry, ensure_ascii=False), encoding="utf-8")
    return None, "the %s seat called in" % seat


# ---- the models that are up (wizard:model+up), applied by the helm of the job that serves them ----

MODELS = ROOT / "machines" / "production" / "models"
PICK_LOG = "model-pick.log"


def pick_command():
    """How this helm says which models are up: its own job's model.ps1 pick, on the Windows bay that serves
    them (production's, or a twin's that runs it: ../editing-bay-2/model.ps1). FCPM_MODEL_PICK (a JSON list)
    stands in for it in a test."""
    if os.environ.get("FCPM_MODEL_PICK"):
        return json.loads(os.environ["FCPM_MODEL_PICK"])
    if os.name != "nt":
        return None
    own = [ROOT / "machines" / j / "model.ps1" for j in sorted(wears())]
    script = next((p for p in own if p.is_file()), ROOT / "machines" / "production" / "model.ps1")
    return ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), "pick"]


def model_up_reply(reply, meta):
    """{up: [names]}: the models to be up on this bay, the whole line-up; any may be down, and
    an empty list is none up.
    model.ps1 pick is started and left to run (fetching a model takes minutes); its words go to model-pick.log."""
    up = reply.get("up")
    if not isinstance(up, list) or not all(isinstance(n, str) and n for n in up):
        return "up: a list of model names"
    known = {p.stem for p in MODELS.glob("*.yml")}
    unknown = [n for n in up if n not in known]
    if unknown:
        return "not in the spread: %s" % ", ".join(unknown)
    cmd = pick_command()
    if not cmd:
        return "this helm cannot run model.ps1 (not Windows)"
    names = ",".join(up) or "none"
    with open(STATE / PICK_LOG, "ab") as out:          # the pick keeps its own handle; ours closes
        out.write(("\n%s %s, by %s\n" % (now().isoformat(timespec="seconds"), names, (meta or {}).get("by") or "unsigned")).encode())
        out.flush()
        subprocess.Popen(cmd + [names], stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, cwd=str(ROOT),
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return None, "up: %s; model.ps1 pick started (%s)" % (names, PICK_LOG)


# ---- the site, onto Cloudflare Pages (wizard:site+deploy), by the helm of the job that holds the deploy ----

DEPLOY_LOG = "deploy.log"
_deploy = None         # the deploy this helm started, while it runs: one at a time


def git_bash():
    """Git's bash on Windows, never WSL's: deploy-site is a sh script."""
    exe = shutil.which("git")
    for p in pathlib.Path(exe).resolve().parents if exe else ():
        if (p / "bin" / "bash.exe").exists():
            return str(p / "bin" / "bash.exe")
    return "bash"


def deploy_command():
    """machines/deploy-site, then its exit status into the log. FCPM_DEPLOY (a JSON list) stands in for it in a test."""
    if os.environ.get("FCPM_DEPLOY"):
        return json.loads(os.environ["FCPM_DEPLOY"])
    return [git_bash() if os.name == "nt" else "sh", "-c", 'sh "$0"; echo "deploy-site: exit $?"',
            str(ROOT / "machines" / "deploy-site")]


def head():
    out = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%H %s"], capture_output=True, text=True)
    full, _, subject = out.stdout.strip().partition(" ")
    return full, subject


def origin_url():
    """Where this checkout's `origin` points: our origin, as follow sets it."""
    out = subprocess.run(["git", "-C", str(ROOT), "remote", "get-url", "origin"], capture_output=True, text=True)
    return out.stdout.strip() or None


def origin_main():
    """Our origin's main, asked now (never a remembered fetch); None where the origin doesn't answer."""
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "ls-remote", "origin", "refs/heads/main"], capture_output=True,
                             text=True, timeout=30, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    except (OSError, subprocess.TimeoutExpired):
        return None
    sha = out.stdout.split()[0] if out.returncode == 0 and out.stdout.split() else ""
    return sha if re.fullmatch(r"[0-9a-f]{40}", sha) else None


def deploying():
    return _deploy is not None and _deploy.poll() is None


def deploy_reply(reply, meta):
    """{rev}: deploy that commit, only if it is our origin's main, asked now, and this helm's checkout holds it.
    deploy-site builds that commit and no other, and is left to run (a few minutes); its words go to deploy.log."""
    global _deploy
    rev = str(reply.get("rev") or "").lower()
    if not (7 <= len(rev) <= 40 and all(c in "0123456789abcdef" for c in rev)):
        return "rev: the commit to deploy"
    full, subject = head()
    if not full.startswith(rev):
        return "rev %s: this helm's checkout is at %s" % (rev[:7], full[:7] or "no commit")
    if deploying():
        return "a deploy is already running (%s)" % DEPLOY_LOG
    main = origin_main()
    if main is None:
        return "our origin is not answering, so nothing says which commit its main is; nothing deployed"
    if main != full:
        return "rev %s: our origin's main is %s now; nothing deployed" % (rev[:7], main[:7])
    STATE.mkdir(parents=True, exist_ok=True)
    with open(STATE / DEPLOY_LOG, "ab") as out:
        out.write(("\n%s %s %s, by %s\n" % (now().isoformat(timespec="seconds"), full[:7], subject,
                                            (meta or {}).get("by") or "unsigned")).encode())
        out.flush()
        _deploy = subprocess.Popen(deploy_command(), stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   cwd=str(ROOT), env=dict(os.environ, FCPM_DEPLOY_REV=full),
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return None, "deploy of %s started (%s)" % (full[:7], DEPLOY_LOG)


# ---- a machine's newborn key (wizard:keys+birth), put in the keychain by the keystore's helm ----

KEY_LINE = re.compile(r"(ssh-ed25519|sk-ssh-ed25519@openssh\.com) [A-Za-z0-9+/]{40,}={0,2}( [^\n]*)?")


class Waiting(Exception):
    """A wizard that cannot finish yet: its bottle stays in the inbox for the next pass."""


class Refused(Exception):
    """The keychain answered no (exit 3), and why: held, never tried again."""


def keychain_put(group, key, value):
    """Through the keychain's door (machines/keychain/door) by this helm's own holder key."""
    to = os.environ.get("FCPM_KEYCHAIN_SSH", "fcpm-keychain")
    try:
        done = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", to, "put", group, key],
                              input=value, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Waiting("for the keychain, which did not answer (%s)" % exc)
    said = (done.stdout or done.stderr).strip().removeprefix("door: ")
    if done.returncode == 3:
        raise Refused(said)
    if done.returncode:
        raise Waiting("for the keychain, which did not take it: %s" % (said or "no answer"))
    return said


def birth_reply(reply, meta):
    """{job, host, key}: a machine's own key, born there (machines/keys birth), put in the keychain as `birth <job>`."""
    key = str(reply.get("key") or "").strip()
    if not KEY_LINE.fullmatch(key):
        return "key: one public key line (ssh-ed25519)"
    job = str(reply.get("job") or "")
    if not re.fullmatch(r"[a-z0-9-]+", job) or not (ROOT / "machines" / job / "PROFILE.md").is_file():
        return "job: %r is no profile in machines/" % job
    host = str(reply.get("host") or "")
    names = ROOT / "machines" / job / "names"
    listed = [line.split("#")[0].split() for line in names.read_text(encoding="utf-8").splitlines()] if names.is_file() else []
    if not any(len(w) == 3 and w[2].lower() == host.lower() for w in listed):
        return "host: %r is not in machines/%s/names" % (host, job)
    try:
        said = keychain_put("birth", job, key + "\n")
    except Refused as no:
        if "change of identity" not in str(no):
            return "not let in: %s" % no
        branch = ask_rotation(job, key, host)
        return None, ("asked: %s's new key from %s waits on its merge (branch %s; its pull request opens once the relay "
                      "carries it)" % (job, host or "?", branch))
    return None, "in the keychain: %s's key from %s (%s)" % (job, reply.get("host") or "?", said)


# ---- a key changed by merge: a born job's new key is asked for as a branch and its pull request ----

def keys_repo():
    return STATE / "keys.git"         # where a key's change is made, a bare copy of the origin's repository


def prs_file():
    return STATE / "prs.json"         # pull requests to open once the relay has carried their branches


def git(*args, cwd=None, input=None, env=None, check=True):
    return subprocess.run(["git", *args], cwd=cwd, input=input, env=env, capture_output=True, text=True, check=check)


def ask_rotation(job, key, host):
    """A born job's new key, asked for as a branch changing its KEYHOLDERS line; the merge is the consent."""
    line = " ".join(key.split()[:2])
    KEYS, PRS = keys_repo(), prs_file()
    waiting = json.loads(PRS.read_text()) if PRS.exists() else {}
    for branch, pr in waiting.items():
        if pr.get("job") == job and pr.get("key") == line:
            return branch
    if not (KEYS / "HEAD").exists():
        git("init", "-q", "--bare", str(KEYS))
        git("-C", str(KEYS), "remote", "add", "origin", git("-C", str(ROOT), "remote", "get-url", "origin").stdout.strip())
    git("-C", str(KEYS), "fetch", "-q", "origin", "+refs/heads/main:refs/heads/main",
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    old = git("-C", str(KEYS), "show", "main:machines/origin/KEYHOLDERS").stdout
    today = datetime.date.today().isoformat()
    rows, found = [], False
    for row in old.splitlines():
        w = row.split("#", 1)[0].split()
        if len(w) >= 4 and w[1] == job:
            row, found = "%-13s %-13s %s  %s" % (w[0], job, line, today), True
        rows.append(row)
    if not found:
        rows.append("%-13s %-13s %s  %s" % ("machine", job, line, today))
    new = "\n".join(rows) + "\n"
    blob = git("-C", str(KEYS), "hash-object", "-w", "--stdin", input=new).stdout.strip()
    index = STATE / "keys.index"
    ienv = dict(os.environ, GIT_INDEX_FILE=str(index))
    git("-C", str(KEYS), "read-tree", "main", env=ienv)
    git("-C", str(KEYS), "update-index", "--cacheinfo", "100644,%s,machines/origin/KEYHOLDERS" % blob, env=ienv)
    tree = git("-C", str(KEYS), "write-tree", env=ienv).stdout.strip()
    index.unlink(missing_ok=True)
    who = ["-c", "user.name=" + git("-C", str(ROOT), "config", "user.name", check=False).stdout.strip(),
           "-c", "user.email=" + git("-C", str(ROOT), "config", "user.email", check=False).stdout.strip()]
    sign = ["-c", "gpg.format=ssh", "-c", "user.signingkey=" + git("-C", str(ROOT), "config", "user.signingkey",
                                                                    check=False).stdout.strip()]
    msg = "KEYHOLDERS: %s's new key, from %s\n\n%s was born already with another key; this asks for the change." % (
        job, host or "?", job)
    made = git("-C", str(KEYS), *who, *sign, "commit-tree", "-S", tree, "-p", "main", "-m", msg, check=False)
    if made.returncode:                    # the signing key is locked: the change is still asked for, unsigned
        made = git("-C", str(KEYS), *who, "commit-tree", tree, "-p", "main", "-m", msg)
    commit = made.stdout.strip()
    branch = "keys/%s-%s" % (job, datetime.datetime.now().strftime("%Y%m%d-%H%M"))
    git("-C", str(KEYS), "push", "-q", "origin", "%s:refs/heads/%s" % (commit, branch),
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    waiting[branch] = {"job": job, "key": line, "host": host, "commit": commit,
                       "title": "KEYHOLDERS: %s's new key, from %s" % (job, host or "?"),
                       "body": ("%s was born already with another key, so this new key from %s is a change of identity. "
                                "Merging it is the consent: KEYHOLDERS changes on main, the origin's door takes the new "
                                "key within a minute, and the keychain's born key follows main." % (job, host or "?"))}
    PRS.write_text(json.dumps(waiting, indent=1))
    return branch


def open_prs():
    """Each asked-for branch's pull request, once the relay has carried it."""
    PRS = prs_file()
    waiting = json.loads(PRS.read_text()) if PRS.exists() else {}
    if not waiting:
        return []
    hub = re.sub(r"^https://github\.com/|\.git$", "", git("-C", str(ROOT), "remote", "get-url", "github", check=False).stdout.strip())
    if not hub:
        return []
    out = []
    for branch, pr in list(waiting.items()):
        here = subprocess.run(["gh", "api", "repos/%s/branches/%s" % (hub, branch), "--jq", ".commit.sha"],
                              capture_output=True, text=True)
        if here.returncode or not here.stdout.strip().startswith(pr["commit"][:12]):
            continue                       # not carried yet
        made = subprocess.run(["gh", "pr", "create", "--repo", hub, "--base", "main", "--head", branch,
                               "--reviewer", "tiliv", "--title", pr["title"], "--body", pr["body"]],
                              capture_output=True, text=True)
        if made.returncode == 0 or "already exists" in made.stderr:
            del waiting[branch]
            out.append((branch, (made.stdout or made.stderr).strip().splitlines()[-1:]))
    PRS.write_text(json.dumps(waiting, indent=1))
    return out


# ---- an ask of the library (wizard:library+ask, +urgent), set down in the library's inbox at its helm ----

LIBRARY = pathlib.Path(os.environ.get("FCPM_LIBRARY") or pathlib.Path.home() / "code" / "library")
LIBRARY_LANES = {"wizard:library+ask": "ask", "wizard:library+urgent": "urgent"}
LIBRARY_LIMIT = 2000


def library_reply(reply, meta):
    """{words, to?, holding?}: an ask of the library, for its receptionist unless `to` names another seat.
    Its lane is its wizard, which the asker chose: nothing here decides what a request wants. Set down, one
    file an ask, in ~/code/library/inbox/<lane>/, for a seat to take on its round (machines/library.py inbox)."""
    words = reply.get("words")
    if not isinstance(words, str) or not words.strip():
        return "words: what you ask of the library"
    if len(words) > LIBRARY_LIMIT:
        return "words: %d characters; the library takes %d" % (len(words), LIBRARY_LIMIT)
    to = str(reply.get("to") or "receptionist")
    if not re.fullmatch(r"[a-z][a-z-]{1,31}", to):
        return "to: a seat's name, such as receptionist"
    holding = reply.get("holding")
    declared = (load_yaml(ROOT / "library.yml") or {}).get("holdings") or {}
    if holding is not None and holding not in declared:
        return "holding: %r is not in library.yml" % holding
    nonce = str(reply.get("nonce") or "")
    if not (8 <= len(nonce) <= 64 and all(ch.isascii() and (ch.isalnum() or ch in "-_") for ch in nonce)):
        return "nonce: 8 to 64 letters, digits, dashes or underscores (the answer is filed under it)"
    lane = LIBRARY_LANES[reply.get("wizard")]
    queued = now().isoformat(timespec="seconds")
    entry = {"nonce": nonce, "lane": lane, "to": to, "holding": holding, "words": words,
             "issued": reply.get("issued"), "queued": queued, "by": (meta or {}).get("by"),
             "trust": (meta or {}).get("trust"), "wizard_at": reply.get("at")}
    folder = LIBRARY / "inbox" / lane
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ("%s--%s.json" % (queued.replace(":", "-"), nonce))).write_text(
        json.dumps(entry, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return None, "an ask for the library's %s, in its %s lane (%d characters)" % (to, lane, len(words))


def helms():
    return (load_yaml(HELMS).get("helms") or {}) if HELMS.is_file() else {}


def wears():
    """The jobs this machine wears (machines/binding: each profile's `names` against the host's own name).
    FCPM_WEARS, a comma list, stands in for it."""
    if os.environ.get("FCPM_WEARS") is not None:
        return {j for j in os.environ["FCPM_WEARS"].split(",") if j}
    path = ROOT / "machines" / "binding"                  # run as source: no __pycache__ beside the profiles
    b = {"__name__": "binding", "__file__": str(path)}
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), b)
    system = b["this_platform"]()
    fact = b["actual"](system) if system else None
    if not fact:
        return set()
    return {p.name for p in b["profiles"]() if (b["declared"](p).get(system) or "").casefold() == fact.casefold()}


def intakes():
    return (load_yaml(HELMS).get("intakes") or {}) if HELMS.is_file() else {}


def handed_to():
    """(job, its helm's address) a reply no helm holds goes to, when this machine wears an intake and no helm;
    None when it is read here."""
    worn = wears()
    if worn & set(helms()):
        return None
    to = next(((i or {}).get("hands_to") for j, i in intakes().items() if j in worn), None)
    return (to, (helms().get(to) or {}).get("at")) if to else None


def holder(wizard, job=None):
    """(job, its helm's address) when a job's helm holds this wizard; None when any helm applies it. When
    several hold it (each bay's models), the reply's own `job` says which, and else the first listed does."""
    held = [(j, (h or {}).get("at")) for j, h in helms().items() if wizard in ((h or {}).get("holds") or [])]
    return next((o for o in held if o[0] == job), held[0] if held else None)


def route(path, at):
    """The bottle, byte for byte as it was kept, to another helm's /drop. Returns the name it was kept by there."""
    if not at:
        raise ValueError("it has no address in helms.yml yet")
    req = urllib.request.Request(at.rstrip("/") + "/drop", path.read_bytes(),
                                 {"Content-Type": "text/plain" if path.suffix == ".frames" else "application/json"})
    with urllib.request.urlopen(req, timeout=ROUTE_TIMEOUT) as r:
        return json.load(r).get("kept")


_waiting = set()       # bottles already said to be waiting for a helm, so a long wait is one line


WIZARDS = {"wizard:kiosk+host": host_reply, "wizard:kiosk+checkin": checkin_reply,
           "wizard:site+answers": answers_reply, "wizard:model+ask": ask_reply,
           "wizard:loop+recall": recall_reply, "wizard:model+up": model_up_reply,
           "wizard:site+deploy": deploy_reply, "wizard:keys+birth": birth_reply, "wizard:seat+run": seat_reply,
           "wizard:library+ask": library_reply, "wizard:library+urgent": library_reply}


def nonces():
    try:
        return json.loads((STATE / "nonces.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def examine(reply, meta):
    """The checks every reply passes before its wizard's own: shape, age, and never twice."""
    if reply.get("schema") != SCHEMA:
        return "not a %s" % SCHEMA
    handler = WIZARDS.get(str(reply.get("wizard") or ""))
    if not handler:
        return "unknown wizard: %r" % reply.get("wizard")
    try:
        issued = datetime.datetime.fromisoformat(str(reply.get("issued")))
        if issued.tzinfo is None:
            issued = issued.astimezone()
    except ValueError:
        return "issued: not a time"
    late = now() - issued
    if late < -SKEW or (late > SKEW and reply.get("wizard") not in AGELESS):
        return "issued %s: too far from now" % reply.get("issued")
    nonce = str(reply.get("nonce") or "")
    if not nonce:
        return "no nonce"
    seen = nonces()
    if nonce in seen:
        return "already applied (nonce seen)"
    out = handler(reply, meta)
    verdict, note = out if isinstance(out, tuple) else (out, "")
    if verdict:
        return verdict
    seen.append(nonce)
    (STATE / "nonces.json").write_text(json.dumps(seen[-NONCES_KEPT:]), encoding="utf-8")
    return None, note


_opened = [0.0]


def take():
    """One pass: every bottle in the inbox is read, then moved to applied/ or held/. Returns the verdicts. Once a
    minute, the pull requests asked for that the relay has carried are opened (open_prs)."""
    if time.time() - _opened[0] >= 60:
        _opened[0] = time.time()
        try:
            open_prs()
        except Exception as exc:          # GitHub out of reach: the next minute tries again
            log({"name": "prs", "error": repr(exc)})
    inbox = STATE / "inbox"
    if not inbox.is_dir():
        return []
    out = []
    for path in sorted(inbox.iterdir()):
        if not path.is_file():
            continue
        name = path.stem                      # the name has a dot of its own (the microseconds)
        reply, meta = read(path)
        owner = holder(str(reply.get("wizard") or ""), reply.get("job")) if reply is not None else None
        if owner is None:
            owner = handed_to()               # an intake reads nothing for meaning, not even what it cannot read
        if owner and owner[0] not in wears():
            job, at = owner
            try:
                far = route(path, at)
            except (urllib.error.URLError, OSError, ValueError) as exc:
                if name not in _waiting:
                    _waiting.add(name)
                    log({"name": name, "waiting": job, "error": str(exc),
                         "why": "for %s's helm at %s, which is not answering" % (job, (at or "no address").split("//")[-1])})
                    out.append((name, "waiting", "for %s's helm (%s)" % (job, exc)))
                continue
            _waiting.discard(name)
            verdict, why = "routed", "to %s's helm, kept there as %s" % (job, far)
        elif reply is None:
            verdict, why = "held", meta
        else:
            try:
                res = examine(reply, meta)
            except Waiting as exc:
                if name not in _waiting:
                    _waiting.add(name)
                    log({"name": name, "waiting": "keychain", "why": str(exc)})
                    out.append((name, "waiting", str(exc)))
                continue
            _waiting.discard(name)
            if isinstance(res, tuple):
                verdict, why = "applied", res[1]
            else:
                verdict, why = "held", res
        folder = STATE / verdict
        folder.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(folder / path.name))
        log({"name": name, "verdict": verdict, "why": why, "wizard": (reply or {}).get("wizard"),
             "by": (meta or {}).get("by") if isinstance(meta, dict) else None})
        out.append((name, verdict, why))
    return out



# ---- what qr.local's inbox shows ------------------------------------------------------------------

def asks_state():
    """machines/digitization/asks's word on itself (asks/state.json): shape, by, model, up, working, trouble."""
    try:
        return json.loads((STATE / "asks" / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def inbox(most=6):
    """The last things this door took, newest first, each {at, what, state, why}: a question by its label once
    answered (queued, answering, answered), and anything held, with the reason. What a station's inbox shows."""
    rows, working = [], (asks_state() or {}).get("working")
    for name, state in (("queue", "queued"), ("answers", "answered")):
        folder = STATE / "asks" / name
        for p in sorted(folder.glob("*.json"))[-most * 2:] if folder.is_dir() else []:
            try:
                a = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if state == "queued":
                rows.append({"at": a.get("queued"), "nonce": a.get("nonce"), "state": "answering" if a.get("nonce") == working
                             else "queued", "what": " ".join(a["messages"][-1]["content"].split())[:80], "why": ""})
            else:
                rows.append({"at": a.get("answered"), "nonce": a.get("in_reply_to"), "state": "answered",
                             "what": a.get("label") or " ".join((a.get("answer") or "").split())[:40], "why": ""})
    try:
        lines = (STATE / "log.ndjson").read_text(encoding="utf-8").splitlines()[-400:]
    except OSError:
        lines = []
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("verdict") == "held" or (r.get("verdict") == "applied" and r.get("wizard") != "wizard:model+ask"):
            rows.append({"at": r.get("at"), "nonce": None, "state": r["verdict"],
                         "what": (r.get("wizard") or "a bottle").replace("wizard:", ""), "why": r.get("why") or ""})
    rows.sort(key=lambda r: r.get("at") or "", reverse=True)
    return rows[:most]


# ---- the command -----------------------------------------------------------------------------------

def status():
    for room, cfg in rooms().items():
        r = room_now(room, cfg)
        lit = [g["id"] for g in r["gear"] if g["lit"]]
        print("%-12s %s%s  gear: %s" % (room, ("hosting: %s until %s" % (r["host"], r["until"])) if r["hosting"] else "nobody hosting",
                                        " (%s)" % r["trust"] if r["spoken"] and r["trust"] else "", ", ".join(lit) or "none"))
    today = visits()
    print("visits today: %d%s" % (len(today), "  last: %s at %s" % (today[-1].get("name") or "somebody", today[-1]["seen"][11:16])
                                   if today else ""))
    held = sorted((STATE / "held").iterdir()) if (STATE / "held").is_dir() else []
    waiting = sorted((STATE / "inbox").iterdir()) if (STATE / "inbox").is_dir() else []
    print("inbox: %d waiting · held: %d" % (len(waiting), len(held)))
    whys = {}
    try:
        for line in (STATE / "log.ndjson").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("verdict") == "held":
                whys[row["name"]] = row.get("why", "")
    except (OSError, ValueError):
        pass
    for p in held[-10:]:
        print("  held  %s  %s" % (p.name, whys.get(p.name.split(".", 1)[0], "")))


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "status"
    if cmd == "take":
        for name, verdict, why in take():
            print("%-8s %s  %s" % (verdict, name, why))
    elif cmd == "status":
        status()
    elif cmd == "friends":
        for f in friends():
            print("%-20s %s" % (f.get("name", ""), f.get("fingerprint", "")))
    elif cmd == "trust" and len(argv) == 4:
        fp, name = argv[2], argv[3]
        if not fp.startswith("key:sha256:"):
            sys.exit("a fingerprint looks like key:sha256:<hex>")
        rows = [f for f in friends() if f.get("fingerprint") != fp] + [{"name": name, "fingerprint": fp}]
        STATE.mkdir(parents=True, exist_ok=True)
        (STATE / "friends.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
        print("trusted %s as %s" % (fp, name))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
