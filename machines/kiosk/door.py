"""door — the one address the media node answers on.

    door.py serve              become the door, on [::]:8080 (FCPM_DOOR_PORT moves it; FCPM_DOOR_BIND=127.0.0.1
                               puts it behind a front such as digitization's nginx, FCPM_DOOR_FRONT its port;
                               FCPM_DOOR_WATCH=replies keeps only the intake, for a helm that is not the media node;
                               `consoles` in it keeps ../consoles.py's pages written, each on its beat)
    door.py supervise          run `serve`, restart it when it exits, pull in the background, follow its folder if a pull moves it
    door.py screens [--launch|--reset]  are the screens up, each in its own browser; put them back
    door.py startup            what starts the door at logon, and does it point here
    door.py startup --xml      the logon task this checkout implies, to stdout
    door.py startup --install  register that task, and retire the Startup shortcut
    door.py sessions           what Claude sessions are running, and what ran at the last pass
    door.py server             the root's Remote Control server: up, current, and what holds a bounce
    door.py dropbox link|status|pass   the TO DROPBOX queue's app, and one look at it
    door.py tell [mint|register]       our Tell's signer, and listing it with our Atlas
    door.py camera [arm [SECS]|off]    arm the camera for a code (THE CAMERA), stop it, or ask
    door.py wifi-password "<ssid>"     store a guest network's password in Credential Manager
    door.py                    is the door up

One port that never moves (8080 taken: refuse), dual-stack, and no document root: only the
surfaces below. See machines/kiosk/PROFILE.md and docs/kiosk.md.

    GET /                  the board: an index by noun (board.yml), one row a page, lit by /board/now; then this machine's switches
    GET /board/now         what lights the board's rows now, by their `live` key
    GET /spend/, /spend/now   every paid call (the seats' runs): who, what it read, tokens and dollars; by month
    GET /jobs/<job>/       one job: its profile, who wears it, its helm, its crew's lines here
    GET /qr/               the scanner's console as a page: its eyes, the inbox, what it last heard
    GET /verbs/            fcpm's verbs, as machines/fcpm.yml defines them, for this platform
    GET /ask/              wizard:model+ask, a question as a code; /loop/ the public loop of answers
    GET /inbox/now         this door's inbox and the answerer, as JSON; /asks/bottles/<name>.json the loop's bottles
                           as asks wrote them: what a joined intake's screen shows (machines/qr)
    GET /kiosk/            the welcome screen
    GET /kiosk/qr/<n>      the check-in QR for panel n, as welcome.yml names it
    GET /kiosk/wifi/<n>    Wi-Fi QR n, built in memory. See node.yml
    GET /kiosk/now         who is on, and the studio map, as JSON. The page polls it
    GET /depot/            what is on the studio drive, for the third panel
    GET /depot/now         the drive's index, as JSON. The page polls it
    GET /broadcast/        channel 97, out: where the Live 350 pushes it, each a switch (machines/broadcast)
    GET /broadcast/now     the same as JSON; POST /broadcast/push {name, on} switches one, {name, again} restarts ours, from that page only
    GET /broadcast/youtube the episodes marked not for YouTube; POST {show, youtube, title} marks one (ch97's page, through its nginx)
    GET /origin/           a universe (one of our origin branches, ../places.py) picked on the left, then its repositories:
                           each one's issues and branches, read through the origin's `look`, and the orders waiting
                           (machines/origin/traffic.py). ?u=BRANCH&r=OWNER/REPO is what is picked
    GET /origin/now        the same as JSON; POST /origin/land {repo, branch, tip} orders a branch into main on the
                           origin's next beat, /origin/hold {repo, branch} takes it back, from that page only
    GET /deploy/           the site's deploy: live, our origin's main and this checkout, and wizard:site+deploy naming that main
    GET /deploy/now        the same as JSON, with the deploy's log where it runs here and the branches waiting on our origin
    GET /turn/             the wall's turning shell over live pages, for a panel here (node.yml turn:)
    GET /room/<room>/      a room's hallway door, any shape (rooms/<room>.yml): who is hosting, what is coming, what is in
    GET /room/<room>/now   the same as JSON. The page polls it
    GET /host/?room=<room> wizard:kiosk+host, the staff check-in: a reply bottled for a camera, or set down here
    POST /drop             a bottle set down: kept as a file, read later (replies.py); GET /drop/<name> says where it got
    GET /js/qr-encode.mjs  the site's QR encoder, for pages here
    Host: <a LAN name>     what the profile's lan.yml says the name serves (machines/lan.py): the board, this
                           machine's directory of its gear, or one piece of gear. Any other name is the board.
                           A static site's names never reach the door: nginx serves them (machines/static)
    GET /ti-89/            the TI-89 runner, from its mirror (node.yml ti89:); /ti-89/local/rom to this box only
    POST /aside            a panel's Minimize: the screens step aside for the desk (see STEPPING ASIDE)
    GET /input             seconds since this computer was last touched, as JSON. Every page polls it (AWAKE_JS)
    POST /input            a panel was touched: count it, whether or not Windows does; this box only
    GET /camera          the camera: armed, seconds left, what it last heard (THE CAMERA). The desk polls it
    POST /camera/arm?for=N, /camera/disarm   arm or stop the camera; this box only (door.py camera)
    GET /camera/eye        the page the camera runs, in a headless Edge; it POSTs /camera/read
    GET /idle/             brand/idle/index.html (?say=... fills its slot)
    GET /wallpaper/<file>  brand/wallpaper/
    GET /revision          what a screen polls: <commit>-<kiosk revision>[-<ti-89 commit>]
    POST /key/unlock       the signing key into this session's agent, its passphrase asked on this screen; this box only
    POST /dev/on, /dev/off `fcpm dev`: GitHub asked every ten minutes, or weekly; this box only. The board shows it to all
    POST /studio-camera/on, /off   the USB camera's console (troves/camera), opened from the board; this box only

Runs from the fixed venv %LOCALAPPDATA%\\media-node\\venv (pyyaml, qrcode), so the firewall asks once.
"""
import base64
import ctypes
import datetime
import html
import importlib.util
import json
import os
import pathlib
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PORT = int(os.environ.get("FCPM_DOOR_PORT") or 8080)
# Behind a front (nginx on digitization, ../static/nginx.conf) the door listens on loopback only, and the
# LAN reaches it on the front's port: links and its own name say that one.
BIND = os.environ.get("FCPM_DOOR_BIND") or "::"
FRONT = int(os.environ.get("FCPM_DOOR_FRONT") or PORT)
# What the door watches besides answering. A helm on a machine that is not the media node (bay 1's) keeps
# only the intake: the depot and the wall are the media node's, and a second writer would fight it.
WATCH = set((os.environ.get("FCPM_DOOR_WATCH") or "commit,depot,wall,camera,replies").split(","))
LOOPBACK = ("127.0.0.1", "::1", "::ffff:127.0.0.1")
_OWN = [0.0, set()]


def own_addresses():
    """This computer's own LAN addresses, asked again each minute (a page opened by a LAN name comes from one)."""
    if time.time() - _OWN[0] > 60:
        try:
            _OWN[1] = set(subprocess.run(["hostname", "-I"], capture_output=True, text=True, timeout=5).stdout.split())
        except (OSError, subprocess.SubprocessError):
            _OWN[1] = set()
        _OWN[0] = time.time()
    return _OWN[1]
BOUNCE = 75          # exit code meaning "my code changed, start me again"
PULL_EVERY = 300
STATE = (pathlib.Path(os.environ["LOCALAPPDATA"]) if "LOCALAPPDATA" in os.environ
         else pathlib.Path.home() / ".local" / "state") / "media-node"
DEV = (pathlib.Path(os.environ["LOCALAPPDATA"]) if "LOCALAPPDATA" in os.environ      # `fcpm dev on`: the origin's beat
       else pathlib.Path.home() / ".local" / "state") / "fcpm" / "dev"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

NAMED_DIRS = {"wallpaper": ROOT / "brand" / "wallpaper",
              "idle": ROOT / "brand" / "idle"}          # /idle/ is the idle screen; these are its dim.js and dim.css
TYPES = {".html": "text/html; charset=utf-8", ".svg": "image/svg+xml",
         ".png": "image/png", ".txt": "text/plain; charset=utf-8",
         ".json": "application/json",
         ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8",
         ".webmanifest": "application/manifest+json"}


# ------------------------------------------------------------------- sources --
def git(*args, where=None, timeout=60):
    try:
        out = subprocess.run(["git", "-C", str(where or ROOT), *args], capture_output=True,
                             text=True, timeout=timeout, creationflags=NO_WINDOW)
        return out.stdout.strip() if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def load(path):
    import yaml
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def welcome():
    return load(HERE / "welcome" / "welcome.yml")


def node():
    return load(HERE / "node.yml")


def revision():
    try:
        kiosk = str(welcome().get("revision", "?"))
    except Exception:
        kiosk = "unreadable"
    rev = "%s-%s" % (git("rev-parse", "--short", "HEAD") or "nogit", kiosk)
    code = ti89_path("code")
    if code and (code / ".git").exists():       # the runner moves on its own merges too
        rev += "-" + (git("rev-parse", "--short", "HEAD", where=code) or "nogit")
    return rev


# THE TI-89: FC-Public-Media/ti-89 served from its mirror; the ROM is TI's, to this box only.
def ti89_path(key):
    v = (node().get("ti89") or {}).get(key)
    return pathlib.Path(os.path.expandvars(str(v))).expanduser() if v else None


def ti89_pull():
    """Fast-forward the runner's mirror; one that has diverged or has changes is left alone."""
    code = ti89_path("code")
    if not code or not (code / ".git").exists():
        return
    if git("status", "--porcelain", where=code) != "":
        return log("ti-89: mirror has changes, not pulling")
    before = git("rev-parse", "--short", "HEAD", where=code)
    if polls(code) and git("fetch", "--quiet", "origin", where=code) is None:
        return log("ti-89: fetch failed")
    if git("merge", "--ff-only", "--quiet", "origin/main", where=code) is None:
        return log("ti-89: mirror cannot fast-forward to origin/main; left as it is")
    after = git("rev-parse", "--short", "HEAD", where=code)
    if after != before:
        log("ti-89: mirror %s -> %s" % (before, after))


# -------------------------------------------------------------- the schedule --
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def occurrences(entries, now, days_ahead=8):
    """Weekly entries (days, from, to) as unended spans, soonest first, from yesterday (past midnight)."""
    out = []
    for s in entries:
        days = [d.lower()[:3] for d in s.get("days") or []]
        start = datetime.datetime.strptime(str(s["from"]), "%H:%M").time()
        end = datetime.datetime.strptime(str(s["to"]), "%H:%M").time()
        for ahead in range(-1, days_ahead):
            day = now.date() + datetime.timedelta(days=ahead)
            if DAYS[day.weekday()] not in days:
                continue
            begins = datetime.datetime.combine(day, start)
            ends = datetime.datetime.combine(day, end)
            if ends <= begins:
                ends += datetime.timedelta(days=1)
            if ends > now:
                out.append((begins, ends, s))
    return sorted(out, key=lambda o: o[0])


# site/_data/hosts.yml is who is on: each person's day keys are their standing shift, `[from, to]`, local
# and 24-hour. A day key is a letter (M T W R F S U), a name (Mon..Sun, any case, three letters), or a
# range of either (`Sun-M`). docs/kiosk.md, Hosts.
DAY_KEYS = {"m": "mon", "t": "tue", "w": "wed", "r": "thu", "f": "fri", "s": "sat", "u": "sun"}
DAY_KEYS.update({d: d for d in DAYS})


def day_key(key):
    """The days a hosts.yml key names, in order: `W` is wed, `Sun-M` is sun and mon. None if it names none."""
    ends = [DAY_KEYS.get(part.strip().lower()) for part in str(key).split("-")]
    if not 1 <= len(ends) <= 2 or None in ends:
        return None
    first, last = DAYS.index(ends[0]), DAYS.index(ends[-1])
    return [DAYS[(first + i) % 7] for i in range((last - first) % 7 + 1)]


def first_name(person):
    return str(person.get("name") or "").split(" ")[0]


def hosts():
    """hosts.yml, read as the schedule: its people, and their shifts as (days, from, to, who) entries."""
    data = load(ROOT / "site" / "_data" / "hosts.yml")
    people = [p for p in data.get("people") or [] if first_name(p)]
    shifts = []
    for p in people:
        if p.get("scheduled") is False:
            continue
        for key, span in p.items():
            days = day_key(key)
            if days and isinstance(span, list) and len(span) == 2 and str(span[0]) != str(span[1]):
                shifts.append({"days": days, "from": span[0], "to": span[1], "who": [first_name(p)]})
    return {"people": people, "shifts": shifts}


AWAKE_LEAD = datetime.timedelta(minutes=60)


def awake_windows(now=None, days=7):
    """Awake windows as [startMs, endMs]: host shifts, classes and lights (docs/kiosk.md, Dim)."""
    now = now or datetime.datetime.now()
    spans = [(b, e) for b, e, _ in occurrences(hosts()["shifts"], now, days + 1)]
    for c in class_config().get("sessions") or []:
        try:
            b = datetime.datetime.fromisoformat(c["starts"]).astimezone().replace(tzinfo=None)
            e = datetime.datetime.fromisoformat(c["ends"]).astimezone().replace(tzinfo=None)
        except (KeyError, TypeError, ValueError):
            continue
        if now - AWAKE_LEAD < e and b < now + datetime.timedelta(days=days):
            spans.append((b, e))
    lit = lights_until()                    # somebody here off hours said so (THE CAMERA)
    if lit:
        spans.append((now, datetime.datetime.fromtimestamp(lit)))
    merged = []
    for b, e in sorted((b - AWAKE_LEAD, e) for b, e in spans):
        if merged and b <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([b, e])
    ms = lambda t: int(time.mktime(t.timetuple()) * 1000)
    return [[ms(b), ms(e)] for b, e in merged if e > now]


def when(t, now):
    """`3 PM` if it is today, `Thu 10:30 AM` otherwise."""
    s = t.strftime("%I:%M %p").lstrip("0").replace(":00", "")
    return s if t.date() == now.date() else t.strftime("%a ") + s


def on_now(now=None):
    """Who is on now, and who is next, from hosts.yml."""
    now = now or datetime.datetime.now()
    spans = occurrences(hosts()["shifts"], now)

    def who(s):
        return ", ".join(s.get("who") or [])
    current = [who(s) for b, _, s in spans if b <= now]
    later = [(b, s) for b, _, s in spans if b > now]
    nxt = {"who": who(later[0][1]), "when": when(later[0][0], now)} if later else None
    return {"now": current, "next": nxt, "source": "hosts"}


WEEK = datetime.timedelta(days=7)


def helpers(activities, now):
    """Up to three people on this week whose `supports` meet these activities. `orientation`, or no
    tags at all, meets any: getting someone started is every host's."""
    h = hosts()
    supports = {first_name(p): set(p.get("supports") or []) for p in h["people"]}
    seen, out = set(), []
    for begins, _, s in occurrences(h["shifts"], now):
        if begins > now + WEEK:
            break
        for person in s.get("who") or []:
            tags = supports.get(person) or set()
            if person in seen or (tags and "orientation" not in tags and not tags & set(activities)):
                continue
            seen.add(person)
            # Non-breaking spaces: wrap between people, never between a name and its time.
            out.append(("%s %s" % (person, "now" if begins <= now else when(begins, now))).replace(" ", " "))
            if len(out) == 3:
                return out
    return out


def stations(now=None):
    """The studio map, lit while in use; bookings ranked across the whole map: solid, outline, soft."""
    now = now or datetime.datetime.now()
    cfg = node()
    facilities = {f["name"]: f for f in cfg.get("facilities") or []}
    wanted = list(facilities)
    groups, placed = [], set()
    for name in wanted:
        f = facilities.get(name)
        if not f or name in placed:
            continue
        if f.get("stations"):
            single = name[:-1] if name.endswith("s") else name
            groups += [{"names": ["%s %d" % (single, i + 1)], "activities": f.get("activities") or []}
                       for i in range(int(f["stations"]))]
            placed.add(name)
            continue
        names = [name]
        acts = list(f.get("activities") or [])
        if f.get("couples_with") in wanted:
            names.append(f["couples_with"])
            acts += (facilities.get(f["couples_with"]) or {}).get("activities") or []
        placed.update(names)
        groups.append({"names": names, "activities": acts})
    for s in cfg.get("stations") or []:
        groups.append({"names": [s["name"]], "note": s.get("note", ""),
                       "activities": s.get("activities") or [],
                       "preparing": bool(s.get("preparing"))})

    sample = cfg.get("bookings") == "sample"
    entries = (load(HERE / "bookings.sample.yml").get("bookings") or []) if sample else []
    upcoming = []
    for g in groups:
        g["coupled"] = len(g["names"]) > 1
        spans = [] if g.get("preparing") else occurrences(
            [b for b in entries if b.get("station") in g["names"]], now)
        live = [sp for sp in spans if sp[0] <= now]
        g["lit"] = bool(live)
        g["until"] = when(max(sp[1] for sp in live), now) if live else None
        g["next"] = []
        upcoming += [(sp[0], g, sp[2]) for sp in spans if now < sp[0] <= now + WEEK]

    # The sample week's bookings are for "Sample", which is how the screen says it is not the real day.
    for rank, (begins, g, b) in enumerate(sorted(upcoming, key=lambda u: u[0])):
        if len(g["next"]) < 2:
            g["next"].append({"when": when(begins, now), "rank": min(rank, 2),
                              "who": b.get("who") or ("Sample" if sample else "")})
    for g in groups:
        g["helpers"] = [] if (g["next"] or g["lit"] or g.get("preparing")) else helpers(g["activities"], now)
        del g["activities"]
    return {"groups": groups, "sample": sample}


# ---------------------------------------------------------------- the Wi-Fi --
class CREDENTIAL(ctypes.Structure):
    _fields_ = [("Flags", ctypes.c_uint32), ("Type", ctypes.c_uint32),
                ("TargetName", ctypes.c_wchar_p), ("Comment", ctypes.c_wchar_p),
                ("LastWritten", ctypes.c_uint64), ("CredentialBlobSize", ctypes.c_uint32),
                ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)), ("Persist", ctypes.c_uint32),
                ("AttributeCount", ctypes.c_uint32), ("Attributes", ctypes.c_void_p),
                ("TargetAlias", ctypes.c_wchar_p), ("UserName", ctypes.c_wchar_p)]


def secret(target):
    """A generic credential's password (UTF-16) from Windows Credential Manager, or None."""
    if os.name != "nt":
        return None
    adv = ctypes.windll.advapi32
    ptr = ctypes.POINTER(CREDENTIAL)()
    if not adv.CredReadW(target, 1, 0, ctypes.byref(ptr)):      # 1 = CRED_TYPE_GENERIC
        return None
    try:
        c = ptr.contents
        raw = bytes(c.CredentialBlob[:c.CredentialBlobSize])
        return raw.decode("utf-16-le") if raw else None
    finally:
        adv.CredFree(ptr)


def set_secret(target, user, password):
    """Store a generic credential that survives logoff; OSError if Windows refuses."""
    blob = password.encode("utf-16-le")
    buf = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
    cred = CREDENTIAL(Type=1, TargetName=target, UserName=user, Persist=2,
                      CredentialBlobSize=len(blob), CredentialBlob=buf)
    if not ctypes.windll.advapi32.CredWriteW(ctypes.byref(cred), 0):
        raise ctypes.WinError()


def wifi_password(ssid):
    """door.py wifi-password "<ssid>": prompt without echo, store it here."""
    import getpass
    known = [n["ssid"] for n in networks_declared()]
    if ssid not in known:
        print("not a network node.yml names: %r (it names %s)" % (ssid, ", ".join(map(repr, known))))
        return 2
    first = getpass.getpass("Password for %s: " % ssid)
    if not first or getpass.getpass("Again: ") != first:
        print("empty, or the two did not match. Nothing stored.")
        return 1
    set_secret("fcpm-wifi:" + ssid, ssid, first)
    print("stored in Windows Credential Manager as fcpm-wifi:%s" % ssid)
    return 0


# ------------------------------------------------------------------ the Tell --
TELL_SIGNER = "fcpm-tell-signer"                  # its Credential Manager target
OUR_ATLAS = "FC-Public-Media/fcpublicmedia.org"   # we are our own Atlas


def git_bash():
    """Git's bash, which the engines' scripts are written for. Never WSL's."""
    exe = shutil.which("git")
    for p in pathlib.Path(exe).resolve().parents if exe else ():
        if (p / "bin" / "bash.exe").exists():
            return str(p / "bin" / "bash.exe")
    return "bash"


def tell(args):
    """door.py tell [mint|register]: our Tell's signer, private half in Credential Manager (docs/members.md)."""
    import tempfile
    keys, verb = ROOT / "keys", (args[0] if args else "status")
    held = secret(TELL_SIGNER)
    if verb == "mint":
        if held or (keys / "tell.fpr").exists():
            print("already minted. A new signer makes every pile re-pin; rotate by hand if you mean it.")
            return 1
        with tempfile.TemporaryDirectory() as tmp:
            key = pathlib.Path(tmp) / "tell-signer"
            subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "tell-delivery-signer",
                            "-f", str(key)], check=True)
            pub = key.with_suffix(".pub").read_text().strip()
            fpr = subprocess.run(["ssh-keygen", "-lf", str(key.with_suffix(".pub"))], capture_output=True,
                                 text=True, check=True).stdout.split()[1]
            set_secret(TELL_SIGNER, "tell", key.read_text())
        keys.mkdir(exist_ok=True)
        for name, text in (("tell.pub", pub), ("tell.signers", "tell " + pub), ("tell.fpr", fpr)):
            with open(keys / name, "w", newline="\n") as f:     # LF: piles compare these byte for byte
                f.write(text + "\n")
        print("minted %s\n  private  Credential Manager, %s\n  public   keys/tell.{pub,signers,fpr}; commit them"
              % (fpr, TELL_SIGNER))
        return 0
    if verb == "register":
        if not held:
            print("no signer on this machine. door.py tell mint")
            return 1
        token = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True).stdout.strip()
        with tempfile.TemporaryDirectory() as tmp:
            key = pathlib.Path(tmp) / "tell-signer"
            with open(key, "w", newline="\n") as f:
                f.write(held)
            env = dict(os.environ, ATLAS_REPO=OUR_ATLAS, TELL_SIGNER_KEY_FILE=key.as_posix(), GH_TOKEN=token)
            return subprocess.run([git_bash(), "-c", "chmod 600 \"$TELL_SIGNER_KEY_FILE\"; bash .tell-engine/bin/register pr"],
                                  cwd=str(ROOT), env=env).returncode
    fpr = (keys / "tell.fpr").read_text().strip() if (keys / "tell.fpr").exists() else None
    print("signer    %s" % (fpr or "none published.  door.py tell mint"))
    print("private   %s" % ("in Credential Manager, %s" % TELL_SIGNER if held else "not on this machine"))
    print("lists to  %s, _data/tells.yml.  door.py tell register" % OUR_ATLAS)
    return 0 if fpr and held else 1


def networks_declared():
    out = []
    for n in node().get("networks") or []:
        if n.get("from") == "wifi":
            out.append(dict(load(ROOT / "site" / "_data" / "wifi.yml").get("network") or {}))
        else:
            out.append({"ssid": n["ssid"]})
    return out


def _wifi_module():
    """site/bin/make-wifi-qr.py, for its payload(): one copy of the escaping."""
    spec = importlib.util.spec_from_file_location(
        "make_wifi_qr", ROOT / "site" / "bin" / "make-wifi-qr.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def networks():
    """node.yml's networks: ssid, security, label, and `ready` (a password is set). Never the password."""
    out = []
    for n in node().get("networks") or []:
        if n.get("from") == "wifi":
            net = dict(load(ROOT / "site" / "_data" / "wifi.yml").get("network") or {})
            if not net.get("confirmed"):
                continue          # the site's own gate: an unconfirmed SSID is not shown
        else:
            net = {"ssid": n["ssid"], "security": n.get("security", "wpa")}
        net["label"] = n.get("label", "")
        is_open = (net.get("security") or "wpa").lower() == "open"
        net["ready"] = is_open or secret("fcpm-wifi:" + net["ssid"]) is not None
        out.append(net)
    return out


def wifi_svg(i):
    nets = networks()
    if not (0 <= i < len(nets)) or not nets[i]["ready"]:
        return None
    net = nets[i]
    password = secret("fcpm-wifi:" + net["ssid"]) or ""
    data, _ = _wifi_module().payload(net, password)
    import io
    import qrcode
    import qrcode.image.svg
    code = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, border=0)
    code.add_data(data)
    code.make(fit=True)
    buf = io.BytesIO()
    code.make_image(image_factory=qrcode.image.svg.SvgPathImage).save(buf)
    return buf.getvalue()


# ----------------------------------------------------------------- the depot --
# The studio drive's index (docs/services.md#depot-index). It names people's files: memory only.
DEPOT_EVERY = 15
_depot = {"at": None, "shares": [], "files": {}}
_heard, _serving_since = {}, time.time()     # screen name -> when its page last polled; this serve's start
_depot_lock = threading.Lock()


def share_root(server, share):
    return "\\\\%s\\%s\\" % (server, share)


def discover_shares(server):
    """The disk shares the router offers (`net view`), or [] if it cannot be asked."""
    try:
        out = subprocess.run(["net", "view", "\\\\" + server], capture_output=True, text=True,
                             timeout=20, creationflags=NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    found = []
    for line in out.splitlines():
        m = re.match(r"^(\S.*?)\s{2,}Disk\b", line)
        if m:
            found.append(m.group(1))
    return found


def depot_layout(cfg, discovered):
    """Every share to scan: [(group, row, share-config)], row None for unknowns."""
    out, known = [], set()
    for group in cfg.get("groups") or []:
        for r, row in enumerate(group.get("rows") or []):
            for sh in row.get("shares") or []:
                known.add(sh["share"])
                out.append((group, r, dict(sh, files=row.get("files", True))))
    groups = cfg.get("groups") or []
    for name in discovered:
        if name in known or not groups:
            continue
        home = next((g for g in groups if g.get("match") and name.upper().startswith(g["match"].upper())),
                    groups[0])
        out.append((home, None, {"share": name, "label": name, "files": True}))
    return out


def scan_depot(now=None, discovered=None):
    cfg = node().get("depot") or {}
    server = cfg.get("server")
    now = now or time.time()
    if discovered is None:
        discovered = discover_shares(server) if server else []
    prev, files, shares = _depot["files"], {}, []
    for group, row, sh in depot_layout(cfg, discovered):
        root = sh.get("path") or share_root(server, sh["share"])     # `path` is for tests
        entry = {"share": sh["share"], "label": sh.get("label", sh["share"]),
                 "group": group["name"], "row": row, "files": sh["files"], "ok": False, "items": []}
        try:
            usage = shutil.disk_usage(root)
            entry.update(ok=True, total=usage.total, free=usage.free)
            for dirpath, dirnames, filenames in os.walk(root):
                # Dot-directories (.Spotlight-V100) are other machines' bookkeeping.
                dirnames[:] = [d for d in dirnames if not d.startswith(".")]
                for f in filenames:
                    if f.startswith(".") or f.endswith(".sha256"):
                        continue
                    full = os.path.join(dirpath, f)
                    try:
                        size = os.stat(full).st_size
                    except OSError:
                        continue
                    old = prev.get(full)
                    growing = bool(old) and size != old["size"]
                    stopped = growing is False and bool(old) and old["growing"]
                    rec = {"size": size, "seen": old["seen"] if old else now, "growing": growing,
                           "growth_last_observed": now if stopped else (old or {}).get("growth_last_observed")}
                    files[full] = rec
                    state = ("declared" if os.path.exists(full + ".sha256")
                             else "arriving" if growing else "unwitnessed")
                    rel = os.path.relpath(full, root).replace("\\", "/")
                    entry["items"].append({"name": rel, "size": size, "state": state,
                                           "seen": rec["seen"],
                                           "growth_last_observed": rec["growth_last_observed"]})
        except OSError as exc:
            entry["error"] = exc.strerror or str(exc)
        entry["items"].sort(key=lambda i: -i["seen"])
        shares.append(entry)
    with _depot_lock:
        _depot.update(at=now, shares=shares, files=files)


def watch_depot():
    while True:
        try:
            scan_depot()
        except Exception as exc:
            log("depot: %r" % exc)
        time.sleep(DEPOT_EVERY)


def depot_now():
    with _depot_lock:
        out = {"at": _depot["at"], "now": time.time(), "shares": _depot["shares"]}
    out["awake"] = awake_windows()
    return out


def kiosk_now():
    return {"on": on_now(), "map": stations(), "awake": awake_windows()}


# -------------------------------------------------------------------- camera --
# THE CAMERA: armed, a headless Edge on /camera/eye reads one reply QR (made at /lights/), video only.
CAMERA_ARM_FOR = 120          # seconds armed, unless asked for longer
CAMERA_SAY_FOR = 20           # seconds the desk shows what was heard
REPLY_FRESH = 12 * 3600       # a reply's `issued` must be this recent
LIGHTS = STATE / "lights.json"
HEARD = STATE / "camera-heard.json"
_camera = {"until": 0.0, "proc": None, "said": None, "at": 0.0}
_camera_lock = threading.Lock()


def lights_until():
    """When the lights go off, epoch seconds, or 0."""
    try:
        until = float(json.loads(LIGHTS.read_text(encoding="utf-8")).get("until") or 0)
    except (OSError, ValueError, AttributeError):
        return 0
    return until if until > time.time() else 0


def camera_running():
    p = _camera["proc"]
    return p is not None and p.poll() is None


def camera_arm(secs=CAMERA_ARM_FOR):
    """Arm for `secs`: start the camera if it isn't running."""
    with _camera_lock:
        _camera["until"] = time.time() + max(10, min(int(secs), 3600))
        _camera["said"] = None
        if camera_running():
            return
        args = [BROWSERS["msedge"], "--headless=new", "--no-first-run",
                "--user-data-dir=%s" % (STATE / "camera"),
                "--use-fake-ui-for-media-stream",          # the page asks for video, and gets it unasked
                "http://127.0.0.1:%d/camera/eye" % PORT]
        _camera["proc"] = subprocess.Popen(args, creationflags=NO_WINDOW)
    log("camera: armed for %ds" % secs)


def camera_disarm(why="disarmed"):
    with _camera_lock:
        _camera["until"] = 0
        p, _camera["proc"] = _camera["proc"], None
    if p is not None and p.poll() is None:
        # The whole tree: Edge's renderer is what holds the camera.
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True,
                       creationflags=NO_WINDOW)
        log("camera: %s" % why)


def watch_camera():
    """Disarm when the time is up or the eye has died, so the light never stays on for nothing."""
    while True:
        time.sleep(1)
        if _camera["proc"] is not None and (time.time() > _camera["until"] or not camera_running()):
            camera_disarm("timed out" if camera_running() else "stopped by itself")


def heard_nonces():
    try:
        heard = json.loads(HEARD.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        heard = {}
    cutoff = time.time() - REPLY_FRESH - 3600       # older replies are refused anyway
    return {k: v for k, v in heard.items() if isinstance(v, (int, float)) and v > cutoff}


def judge_reply(text):
    """(kind, words, reply); kind is "ok", "seen", "no", or "other" for a code not ours."""
    try:
        r = json.loads(text)
    except ValueError:
        return "other", "That code isn't one for the kiosk", None
    if not isinstance(r, dict) or r.get("schema") != "fcpm.reply/v0" or r.get("wizard") != "wizard:kiosk+lights":
        return "other", "That code isn't one for the kiosk", None
    now = time.time()
    try:
        issued = datetime.datetime.fromisoformat(str(r.get("issued"))).timestamp()
    except ValueError:
        return "no", "Not taken: it has no time it was made", r
    if not (-300 < now - issued < REPLY_FRESH):
        return "no", "Not taken: that code is too old. Make a fresh one", r
    nonce = r.get("nonce")
    if not isinstance(nonce, str) or len(nonce) < 16:
        return "no", "Not taken: it has no nonce", r
    if r.get("sig") is not None:
        return "no", "Not taken: signatures aren't checked here yet", r
    if r.get("lights") == "on":
        try:
            until = datetime.datetime.fromisoformat(str(r.get("until"))).timestamp()
        except ValueError:
            return "no", "Not taken: lights on needs an until time", r
        if until <= now:
            return "no", "Not taken: that time has passed", r
    elif r.get("lights") != "off":
        return "no", "Not taken: lights are on or off", r
    heard = heard_nonces()
    if nonce in heard:
        return "seen", "Already heard. Make a fresh code", r
    heard[nonce] = issued
    HEARD.write_text(json.dumps(heard), encoding="utf-8")
    if r["lights"] == "off":
        LIGHTS.unlink(missing_ok=True)
        return "ok", "Lights off", r
    LIGHTS.write_text(json.dumps({"until": until, "issued": issued, "nonce": nonce}), encoding="utf-8")
    now_dt = datetime.datetime.now()
    return "ok", "Lights on until %s" % when(datetime.datetime.fromtimestamp(until), now_dt), r


def camera_read(text):
    """The eye read a code: a reply trips the camera; anything else is said, and it keeps looking."""
    kind, words, _ = judge_reply(text)
    with _camera_lock:
        if _camera["proc"] is None:
            return                                   # not armed: nobody asked
        _camera["said"], _camera["at"] = {"kind": kind, "words": words}, time.time()
    log("camera: read %d bytes: %s" % (len(text), words))
    if kind != "other":
        camera_disarm("tripped")


CAMERA_EYE = """<!doctype html><meta charset=utf-8><title>camera</title>
<video id=v muted playsinline></video><canvas id=c></canvas>
<script type=module>
import { decodeImage } from "/camera/qr-decode.mjs";
const v = document.getElementById("v"), c = document.getElementById("c"),
      g = c.getContext("2d", { willReadFrequently: true });
const s = await navigator.mediaDevices.getUserMedia({ audio: false,
  video: { width: { ideal: 1920 }, height: { ideal: 1080 } } });
v.srcObject = s; await v.play();
let last = "";
async function look() {
  c.width = v.videoWidth; c.height = v.videoHeight; g.drawImage(v, 0, 0);
  const r = decodeImage(g.getImageData(0, 0, c.width, c.height));
  if (r && r.text !== last) {
    last = r.text;
    await fetch("/camera/read", { method: "POST", body: r.text }).catch(() => {});
  }
  setTimeout(look, 250);
}
look();
</script>"""


def camera_state():
    now = time.time()
    said = _camera["said"] if now - _camera["at"] < CAMERA_SAY_FOR else None
    armed = _camera["proc"] is not None
    return {"armed": armed, "left": max(0, int(_camera["until"] - now)) if armed else 0,
            "said": said, "awake": awake_windows()}


# ------------------------------------------------------------ studio camera --
# The USB camera's console (troves/camera), started from the board and nowhere else.
STUDIO = ROOT / "troves" / "camera" / "camera.py"
STUDIO_URL = "http://127.0.0.1:8790/"
_studio = {"proc": None}


def studio_here():
    return os.name == "nt" and STUDIO.exists()


def studio_up():
    try:
        with socket.create_connection(("127.0.0.1", 8790), timeout=0.5):
            return True
    except OSError:
        return False


def studio_on():
    if studio_up():
        return True
    uv = shutil.which("uv") or os.path.join(os.environ.get("LOCALAPPDATA", ""), "Microsoft", "WinGet", "Links", "uv.exe")
    p = subprocess.Popen([uv, "run", "--no-project", "--python", "3.12", "--with", "comtypes", "--with", "pyyaml",
                          str(STUDIO), "console", "--no-open"], cwd=str(STUDIO.parent), creationflags=NO_WINDOW,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _studio["proc"] = p
    for _ in range(120):
        if studio_up():
            log("studio camera: on")
            return True
        if p.poll() is not None:
            break
        time.sleep(0.25)
    log("studio camera: did not come up")
    studio_off()
    return False


def studio_off():
    p, _studio["proc"] = _studio["proc"], None
    if p is not None and p.poll() is None:
        subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
        log("studio camera: off")


# ------------------------------------------------------------------- the key --
# THE SIGNING KEY: the machine's own SSH key (GitHub's "FCPM Digitization") signs commits once it is in
# this desktop's ssh-agent. Asked from this computer only; the passphrase goes into a dialog on this
# screen (askpass, beside this file), never through a page. Whoever asks is the one who answers.
KEY = pathlib.Path.home() / ".ssh" / "id_ed25519"
_key_asking = threading.Lock()


def key_state():
    """"unlocked", "locked", or None where this door holds no key (Windows, no agent, no key)."""
    if os.name == "nt" or not os.environ.get("SSH_AUTH_SOCK") or not KEY.with_suffix(".pub").is_file():
        return None
    fp = subprocess.run(["ssh-keygen", "-lf", str(KEY.with_suffix(".pub"))],
                        capture_output=True, text=True).stdout.split()
    held = subprocess.run(["ssh-add", "-l"], capture_output=True, text=True).stdout
    return "unlocked" if len(fp) > 1 and fp[1] in held else "locked"


def key_unlock():
    if not os.environ.get("DISPLAY") or not _key_asking.acquire(blocking=False):
        return False                                   # no screen to ask on, or already asking
    try:
        env = dict(os.environ, SSH_ASKPASS=str(HERE / "askpass"), SSH_ASKPASS_REQUIRE="force")
        r = subprocess.run(["ssh-add", str(KEY)], env=env, stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, timeout=300)
        log("key: unlock asked here, ssh-add %d" % r.returncode)
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        log("key: unlock asked here, nobody answered")
        return False
    finally:
        _key_asking.release()


# --------------------------------------------------------------------- pages --
POLL = """<script>
(function () {
  var seen = null;
  function check() {
    // A screen's page says which screen it is (?screen=, from the launch), so
    // the door can tell a page that has gone quiet (screens(), "silent").
    var q = /[?&]screen=([\\w-]+)/.exec(location.search);
    fetch('/revision' + (q ? '?screen=' + q[1] : ''), {cache: 'no-store'}).then(function (r) { return r.text(); })
      .then(function (v) {
        if (seen === null) seen = v; else if (v !== seen) return location.reload();
        // The door answers, but a picture on this page never arrived: the page
        // loaded while the door was restarting. Load it again (2026-09-26).
        if (Array.prototype.some.call(document.images, function (i) { return i.complete && !i.naturalWidth; }))
          location.reload();
      })
      .catch(function () {});
  }
  check(); setInterval(check, 20000);
})();
</script>"""


def with_poll(page):
    i = page.lower().rfind("</body>")
    return page[:i] + POLL + page[i:] if i >= 0 else page + POLL


# The brand, from site/_data/brand.json (written by FC-Public-Media/brand's render.py): colours, the
# names and the mark's tilt. Nothing brand is written here by hand.
BRANDING = json.loads((ROOT / "site" / "_data" / "brand.json").read_text(encoding="utf-8"))
_C, _D = BRANDING["colours"], BRANDING["dark"]
LOCKUP = "<span class=words><b>%s</b><span>%s</span></span>" % tuple(html.escape(w) for w in BRANDING["names"]["lockup"])
BRAND = (":root { --signal:%s; --slate:%s; --ink:%s;\n  --paper:%s; --dim:%s; --soft:%s; --rule:%s;\n"
         "  --record:%s; --tilt:%sdeg; }  /* on-air red: for what is live */\n" % (
             _C["signal"], _C["slate"], _C["ink"], _C["paper"], _D["ink-soft"], _C["masthead-soft"], _D["rule"],
             _C["record"], BRANDING["tilt"])) + """html,body { margin:0; background:var(--ink); color:var(--paper);
  font:18px/1.35 system-ui,-apple-system,"Segoe UI",sans-serif; }
a { color:inherit; }
/* THE MARK: the brand square, and a shape any page here may reuse. Signal
   yellow, hard edges, leaning by the brand's tilt: counterclockwise, always (brand/README.md,
   "The tilt"). Unlit it is slate, as in brand/idle. */
.mark { background:var(--signal); rotate:var(--tilt); }
.mark.unlit { background:var(--slate); }
/* The clock mark: the same square with clock hands drawn on top of whatever
   it holds (site/_includes/clock-hands.html). */
.mark.clock { position:relative; }"""


def clock_hands():
    """The clock-hands fragment, the same file the site includes."""
    return (ROOT / "site" / "_includes" / "clock-hands.html").read_text(encoding="utf-8")


def clock_mark(inner="", cls=""):
    """The mark with a live clock in it, drawn over `inner` (the check-in QR)."""
    return '<div class="mark clock%s">%s%s</div>' % (" " + cls if cls else "", inner, clock_hands())


# The dim layer's side of every page: FCPM_AWAKE, fcpmAwake(), and /input (docs/kiosk.md, Dim).
AWAKE_JS = """<script>
window.FCPM_AWAKE = %s;
// One computer, one waking (Autumn, 2026-09-28, and again 2026-10-10: "their
// two pages wake up separately"): touching this computer anywhere ends the
// dim on every panel at once, and the hour runs from that touch. The door
// reads the session's last input (Windows keeps it for the whole computer),
// and a touch on a panel also tells the door, since Windows may not count
// touch. Every page asks twice a second and hands the time of the last input
// to its dim layer: no guessing whether it is new, so no touch is missed and
// the panels wake within half a second of each other. A file:// page has no
// door to ask, so the host that plays it says where it keeps the last input
// instead, in the query (?input=file:///.../input.js, troves/kiosk-screen on
// bay 1): a script calling fcpmInput(ms), read twice a second too.
(function () {
  // The door keeps one mark for the whole computer. Tell it at once while the clocks are on,
  // and at most once a minute while they are off: the mark is an hour wide.
  if (location.protocol.indexOf('http') === 0) {
    var told = 0, px = null, py = null;
    var tell = function () {
      var dim = window.FCPMDim && window.FCPMDim.isDim();
      if (!dim && Date.now() - told < 60000) return;
      told = Date.now();
      fetch('/input', {method: 'POST', cache: 'no-store'}).catch(function () {});
    };
    ['pointerdown', 'touchstart', 'keydown', 'wheel'].forEach(function (type) {
      window.addEventListener(type, tell, {capture: true, passive: true});
    });
    window.addEventListener('pointermove', function (ev) {
      if (px !== null && (Math.abs(ev.screenX - px) > 2 || Math.abs(ev.screenY - py) > 2)) tell();
      px = ev.screenX; py = ev.screenY;
    }, true);
  }
  if (window !== window.top) return;
  if (location.protocol === 'file:') {
    var src = new URLSearchParams(location.search).get('input');
    if (!src || src.indexOf('file:') !== 0) return;
    window.fcpmInput = function (at) {
      if (at && window.FCPMDim && window.FCPMDim.wake) window.FCPMDim.wake(at);
    };
    setInterval(function () {
      var s = document.createElement('script');
      s.src = src + (src.indexOf('?') < 0 ? '?' : '&') + 't=' + Date.now();
      s.onload = s.onerror = function () { s.parentNode && s.parentNode.removeChild(s); };
      document.head.appendChild(s);
    }, 500);
    return;
  }
  if (location.protocol.indexOf('http') !== 0) return;
  setInterval(function () {
    fetch('/input', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (d) {
      if (window.FCPMDim && window.FCPMDim.mark)
        window.FCPMDim.mark(typeof d.idle === 'number' ? Date.now() - d.idle * 1000 : null);
    }).catch(function () {});
  }, 500);
})();
window.fcpmAwake = function (list) {
  if (!list) return;
  window.FCPM_AWAKE = list;
  try { window.dispatchEvent(new CustomEvent('fcpm:awake')); } catch (e) {}
};
</script>"""


DIM = ROOT / "brand" / "idle"


def dim_inline():
    """brand/idle/dim.css and dim.js, inlined (the wall is read over file://), or "" if missing."""
    try:
        return "<style>%s</style><script>%s</script>" % (
            (DIM / "dim.css").read_text(encoding="utf-8"), (DIM / "dim.js").read_text(encoding="utf-8"))
    except OSError:
        return ""


def idle_seconds():
    """Seconds since this computer last had mouse or keyboard input, anywhere: Windows' last input,
    or X's screensaver clock on a Linux desktop. None where neither can say."""
    if os.name == "nt":
        from ctypes import wintypes as W

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", W.UINT), ("dwTime", W.DWORD)]
        li = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO), 0)
        if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li)):
            return None
        tick = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
        return ((tick - li.dwTime) & 0xFFFFFFFF) / 1000.0
    return x_idle()


_x = []


def x_idle():
    """X's idle time (libXss), from the desktop this door was started in; None without one."""
    if not os.environ.get("DISPLAY"):
        return None
    try:
        if not _x:
            class Info(ctypes.Structure):
                _fields_ = [("window", ctypes.c_ulong), ("state", ctypes.c_int), ("kind", ctypes.c_int),
                            ("til_or_since", ctypes.c_ulong), ("idle", ctypes.c_ulong), ("mask", ctypes.c_ulong)]
            x11, xss = ctypes.CDLL("libX11.so.6"), ctypes.CDLL("libXss.so.1")
            x11.XOpenDisplay.restype = ctypes.c_void_p
            x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
            x11.XDefaultRootWindow.restype = ctypes.c_ulong
            xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(Info)
            xss.XScreenSaverQueryInfo.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(Info)]
            dpy = x11.XOpenDisplay(None)
            if not dpy:
                return None
            _x.extend([xss, dpy, x11.XDefaultRootWindow(dpy), xss.XScreenSaverAllocInfo()])
        xss, dpy, root, info = _x
        return info.contents.idle / 1000.0 if xss.XScreenSaverQueryInfo(dpy, root, info) else None
    except (OSError, AttributeError):
        return None


# THE MARK: this computer's last touch, one file every page here reads (Autumn, 2026-10-13: "the
# machine's own local state is the lock"). Present and under an hour old, every clock stays off;
# missing, every clock is on. A touch writes it at once when it is missing, and at most once a minute
# while it is fresh, so moving the mouse does not write to the disk. The first look that finds it an
# hour old removes it, so every page finds the clocks on together.
MARK = STATE / "awake"
MARK_EVERY = 60
MARK_HOUR = 3600


def touched():
    """Someone touched this computer: refresh the mark, sparingly while it is fresh."""
    try:
        if time.time() - MARK.stat().st_mtime < MARK_EVERY:
            return
    except OSError:
        pass                                            # missing: write it now, and every page wakes
    STATE.mkdir(parents=True, exist_ok=True)
    MARK.touch()


def input_idle():
    """Seconds since this computer was last touched, by the mark; None once it is gone (the clocks
    are on). Input the system saw in the last few seconds counts as a touch. What GET /input says."""
    seen = idle_seconds()
    if seen is not None and seen < 5:
        touched()
    try:
        age = time.time() - MARK.stat().st_mtime
    except OSError:
        return None
    if age >= MARK_HOUR:
        MARK.unlink(missing_ok=True)                    # the clocks come on, everywhere at once
        return None
    return age


def page(title, body, style=""):
    return with_poll("""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title><style>%s
%s</style>%s%s</head><body>%s</body></html>""" % (html.escape(title), BRAND, style,
                                               AWAKE_JS % json.dumps(awake_windows()), dim_inline(), body))


def e(s):
    return html.escape(str(s or ""))


def masthead(where):
    """The board's lockup: the mark and the wordmark, as the site's (site/_includes/header.html).
    The names come from the brand (site/_data/brand.json); the mark is the CSS .mark above."""
    return ('<header class=masthead><span class=mark aria-hidden=true></span>' + LOCKUP
            + '<span class=where>%s</span></header>' % where)


def verbs_here():
    """machines/fcpm.yml, split by whether each verb runs on this platform ("not: ..." does not)."""
    import yaml
    plat = "windows" if os.name == "nt" else "linux"
    here, away = [], []
    for v in yaml.safe_load((ROOT / "machines" / "fcpm.yml").read_text(encoding="utf-8"))["verbs"]:
        how = str(v.get(plat, ""))
        if how.startswith("not:"):
            away.append((v, how[4:].strip()))
        else:
            here.append((v, how))
    return plat, here, away


BOARD = HERE / "board.yml"


def board_rows(spec, domain):
    """board.yml's rows for one noun, with `from:` rows made from what this machine knows."""
    import replies
    host = socket.gethostname().split(".")[0].lower()
    out = []
    for r in spec.get("rows") or []:
        made = r.get("from")
        if made == "rooms":
            try:
                for room, cfg in replies.rooms().items():
                    t = cfg.get("title", room)
                    out += [{"title": "%s, its door" % t, "href": "/room/%s/" % room, "says": "the hallway tablet",
                             "staff": True},
                            {"title": "%s, host check-in" % t, "href": "/host/?room=%s" % room,
                             "says": "who hosts, and what is in the room", "staff": True, "live": "room:%s" % room}]
            except Exception as exc:
                log("board: rooms: %r" % exc)
        elif made == "seats":
            out += [{"title": s["name"], "href": "/ask/#seats-call", "says": s["mission"], "staff": True,
                     "live": "seat:%s" % s["name"]} for s in seats_called()]
        elif made == "jobs":
            out += [{"title": j["job"], "href": "/jobs/%s/" % j["job"], "says": j["says"], "live": "job:%s" % j["job"]}
                    for j in jobs()]
        elif made == "wallpapers":
            out += [{"title": f.stem.replace("-1050x1680", "").replace("-", " ").capitalize() + " wallpaper",
                     "href": "/wallpaper/" + f.name, "says": "this panel's size"}
                    for f in sorted(NAMED_DIRS["wallpaper"].glob("*1050x1680.png"))]
        else:
            href = str(r.get("href") or "")
            out.append(dict(r, href=href.replace("{domain}", domain).replace("{host}", host)))
    return out


def binding():
    """machines/binding, run as source (no __pycache__ beside the profiles): profiles(), declared(), this_platform()."""
    b = {"__name__": "binding", "__file__": str(ROOT / "machines" / "binding")}
    exec(compile((ROOT / "machines" / "binding").read_text(encoding="utf-8"), b["__file__"], "exec"), b)
    return b


def jobs():
    """Every job in machines/ (a folder with a PROFILE.md): its name, its first line, the machines its `names` say
    wear it, whether this one does, and its helm (helms.yml)."""
    import replies
    b, here, helms = binding(), replies.wears(), replies.helms()
    out = []
    for prof in b["profiles"]():
        text = (prof / "PROFILE.md").read_text(encoding="utf-8")
        para = next((l.strip() for l in text.split("\n\n")[1:] if l.strip() and not l.lstrip().startswith(("#", "|", "-", "`"))), "")
        first = re.split(r"(?<=[.:;])\s", " ".join(para.split()), 1)[0].rstrip(".:;")
        first = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", first).replace("`", "")
        worn = sorted({str(v) for v in b["declared"](prof).values() if v})
        out.append({"job": prof.name, "says": first[:110], "by": worn, "here": prof.name in here,
                    "helm": (helms.get(prof.name) or {}).get("at") or "", "path": prof})
    return out


def job_now(j):
    """A job's state for the board: its crew's lines where this machine wears it, else whether its helm answers."""
    import urllib.request
    crew = crew_lines(j["job"]) if j["here"] else None
    if crew:
        keep = [l for l in crew if l["kind"] == "keep"]
        down = [l["name"] for l in keep if l["up"] is False]
        if down:
            return {"say": "here · down: %s" % ", ".join(down), "on": "bad"}
        return {"say": "here · %d line%s" % (len(crew), "" if len(crew) == 1 else "s"), "on": "live"}
    if j["here"]:
        return {"say": "worn here"}
    if j["helm"]:
        try:
            with urllib.request.urlopen(j["helm"].rstrip("/") + "/revision", timeout=2):
                return {"say": "its helm answers", "on": "live"}
        except Exception:
            return {"say": "its helm is not answering", "on": "bad"}
    return {"say": "worn by %s" % ", ".join(j["by"]) if j["by"] else "worn by no machine yet"}


def crew_lines(job):
    """The crew's lines for a job this machine wears (machines/<job>/services): each name, when, and whether it is up
    (True, False, or None when the crew cannot tell), as `crew.py status` asks them."""
    if not (ROOT / "machines" / job / "services").is_file():
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location("crew", ROOT / "machines" / "crew.py")
    crew = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(crew)
    lines, _ = crew.order(job)
    out = []
    for l in lines:
        kind, every = l["when"]
        log = crew.STATE / ("%s.log" % l["name"])
        out.append({"name": l["name"], "kind": kind, "every": every, "up": crew.alive(l["svc"]),
                    "ran": time.strftime("%H:%M", time.localtime(log.stat().st_mtime)) if log.exists() else None,
                    "for": l["svc"].get("for", "")})
    return out


def job_page(name):
    """One job: what it is (its PROFILE.md), who wears it, its helm and what that holds, and its crew's lines here."""
    import replies
    j = next((x for x in jobs() if x["job"] == name), None)
    if not j:
        return None
    holds = (replies.helms().get(name) or {}).get("holds") or []
    facts = [("worn by", ", ".join(j["by"]) or "no machine yet"), ("here", "yes" if j["here"] else "no"),
             ("helm", j["helm"] or "none listed"), ("holds", ", ".join(holds) or "nothing of its own")]
    if name == "qr":
        facts.append(("its screen", '<a href="/qr/">the scanner</a>'))
    rows = "".join('<div class="row switch"><b>%s</b><span class=says>%s</span></div>' % (e(k), v if k == "its screen" else e(v))
                   for k, v in facts)
    lines = crew_lines(name) if j["here"] else None
    crew = ""
    if lines:
        crew = "<section class=noun><h2>Its crew here</h2><div class=rows>%s</div></section>" % "".join(
            '<div class="row%s"><b>%s</b><span class=says>%s</span><span class="state%s">%s</span></div>' % (
                " live" if l["up"] else "", e(l["name"]), e(l["for"][:110]),
                " live" if l["up"] else " bad" if l["up"] is False else "",
                "up" if l["up"] else "DOWN" if l["up"] is False else
                ("last ran %s" % l["ran"] if l["ran"] else "never ran") + ("" if l["kind"] == "keep" else ", %s %s" % (l["kind"], l["every"])))
            for l in lines)
    profile = (j["path"] / "PROFILE.md").read_text(encoding="utf-8")
    body = """%s<main><section class=noun><h2>%s</h2><div class=rows>%s</div></section>%s
<section class=noun><h2>Its profile</h2><pre class=profile>%s</pre></section></main>
<footer class=bar><a href="/#jobs">Helm</a><code>machines/%s/PROFILE.md</code></footer>""" % (
        masthead("Helm &middot; %s" % e(name)), e(name), rows, crew, e(profile), e(name))
    return shell("%s · Helm" % name, body, BOARD_CSS)


QR_EVENTS = pathlib.Path.home() / ".local" / "state" / "fcpm" / "scanner" / "events.log"


def qr_now():
    """The qr row: its eyes here, or its intake's door where another box wears it (helms.yml `intakes:`)."""
    import replies
    import urllib.request
    at = (replies.intakes().get("qr") or {}).get("at")
    if at and "qr" not in replies.wears():
        try:
            with urllib.request.urlopen(at.rstrip("/") + "/revision", timeout=3):
                return {"say": "joined, at %s" % at.split("//")[-1], "on": "live"}
        except (OSError, ValueError):
            return {"say": "its intake is not answering", "on": "bad"}
    if subprocess.run(["pgrep", "-f", "scanner/page.py"], capture_output=True).returncode == 0:
        return {"say": "eyes connected", "on": "live"}
    return {"say": "no eyes", "on": "bad"}


def qr_page():
    """The scanner as a page: on this machine's own screen, its camera (QR_JS); anywhere, the Pi's eyes, the door's
    inbox, and what the scanner last heard (its own events.log)."""
    import replies
    try:
        rows = [json.loads(l) for l in QR_EVENTS.read_text(encoding="utf-8").splitlines()[-12:]]
    except (OSError, ValueError):
        rows = []
    eyes = subprocess.run(["pgrep", "-f", "scanner/page.py"], capture_output=True).returncode == 0 if os.name != "nt" else None
    events = "".join('<div class=row><b>%s</b><span class="says%s">%s</span></div>' % (
        time.strftime("%a %H:%M", time.localtime(r.get("at") or 0)), " bad" if r.get("bad") else "", e(r.get("text")))
        for r in reversed(rows)) or '<div class=row><span class=says>nothing yet</span></div>'
    inbox = "".join('<div class="row%s"><b>%s</b><span class=says>%s</span><span class=state>%s</span></div>' % (
        " live" if i["state"] in ("answering", "queued") else "", e((i.get("at") or "")[11:16]), e(i.get("what")),
        e(i["state"] + (": " + i["why"] if i.get("why") else ""))) for i in replies.inbox(10)) \
        or '<div class=row><span class=says>inbox zero</span></div>'
    body = """%s<main><section class=noun id=camera hidden><h2>This camera</h2><div class=rows>
<video id=eye muted playsinline></video><div class=hits id=hits></div>
<div class=row><b id=cam-state>opening</b><span class=says id=cam-says></span></div>
</div></section>
<section class=noun id=eyes><h2>Eyes</h2><div class=rows><div class="row%s"><b>the Pi</b><span class=says>%s</span></div></div></section>
<section class=noun><h2>Inbox</h2><ol class=bottles id=bottles></ol><div class=rows id=inbox>%s</div></section>
<section class=noun id=latest><h2>Latest</h2><div class=rows>%s</div></section></main>
<footer class=bar><a href="/#jobs">Helm</a><code>qr</code></footer>%s""" % (
        masthead("Helm &middot; qr"), " live" if eyes else "",
        "connected: its camera looks for codes, its picture on the Pi's screen" if eyes else "not connected",
        inbox, events, QR_JS)
    return shell("qr · Helm", body, BOARD_CSS + QR_CSS)


QR_CSS = """
#eye { display:block; width:100%; max-height:60vh; background:#000; object-fit:contain; }
.hits { display:flex; gap:2px; height:14px; padding:6px .75rem; overflow:hidden; justify-content:flex-end; background:var(--ink); }
.hits i { flex:none; width:8px; height:14px; background:var(--slate); }
.hits i.new { background:var(--signal); } .hits i.seen { background:#a8841a; opacity:.55; }
.bottles { list-style:none; margin:0; padding:0; }
.bottles li { display:grid; grid-template-columns:7rem 1fr auto; gap:.8rem; align-items:center; padding:.45rem .75rem;
  border-top:1px solid var(--ink); font-variant-numeric:tabular-nums; }
.bottles .chunks { display:flex; gap:2px; height:12px; }
.bottles .chunks i { flex:1; max-width:22px; background:var(--ink); }
.bottles .chunks i.got { background:var(--signal); }
.bottles li { background:var(--slate); border-left:4px solid var(--signal); }
.bottles li.hit { background:#3a3220; } .bottles li.held { border-left-color:#ff7a66; }
.bottles li.done .chunks i { background:var(--signal); } .bottles .n { color:var(--soft); font-size:.85rem; }
"""

# Where the page may open a camera (this machine's own screen, on localhost; a secure page), it is the scanner. Every
# code read is a hit in the strip, yellow when its frame is new and muted when already seen. Each bottle (its id is in
# every frame) is a row at the top of the inbox while it is in view: a bar of its blocks lit as they are recovered
# (catch.mjs), lit again by every hit, repeats too. It is set down at /drop the moment it is whole, or once nothing new
# came for QUIET seconds, and its row then follows the drop (/drop/<name>) to applied or held, with the door's reason.
QR_JS = """<script type=module>
import { can, readAll } from "/ask/camera.mjs";
import { catcher } from "/ask/catch.mjs";
const QUIET = 8000, STRIP = 90, SHOWN = 120000, $ = (id) => document.getElementById(id);
const seen = new Set(), got = new Map(), c = catcher(() => false);
let looks = 0, since = Date.now();
const say = (state, says) => { $("cam-state").textContent = state; $("cam-says").textContent = says || ""; };
const one = (id) => { if (!got.has(id)) got.set(id, { frames: new Set(), last: 0, newest: 0, kept: null, where: null }); return got.get(id); };
function hit(isNew) {
  const strip = $("hits"), i = document.createElement("i");
  i.className = isNew ? "new" : "seen";
  strip.append(i);
  while (strip.children.length > STRIP) strip.firstChild.remove();
}
function said(b, g) {
  if (g.where && g.where.state) return g.where.state + (g.where.why ? ": " + g.where.why : "");
  if (g.kept) return "set down, waiting for the next pass";
  return b && b.total ? `building · ${b.have} of ${b.total}` : `building · ${g.frames.size} frames`;
}
function paint() {
  const now = Date.now(), rows = [...got.entries()].filter(([, g]) => now - g.last < SHOWN).sort((x, y) => y[1].last - x[1].last);
  $("bottles").replaceChildren(...rows.map(([id, g]) => {
    const b = c.bottles.find((x) => x.id === id), li = document.createElement("li"), bar = document.createElement("span");
    li.className = [(b && b.done) || g.kept ? "done" : "", now - g.last < 600 ? "hit" : "",
                    g.where && g.where.state === "held" ? "held" : ""].join(" ");
    bar.className = "chunks";
    for (let k = 0; k < ((b && b.total) || 1); k++) bar.append(Object.assign(document.createElement("i"), { className: b && k < b.have ? "got" : "" }));
    li.append(Object.assign(document.createElement("b"), { textContent: "…" + id.slice(-6) }), bar,
              Object.assign(document.createElement("span"), { className: "n", textContent: said(b, g) }));
    return li;
  }));
}
async function follow(g) {
  for (let i = 0; i < 40 && !(g.where && ["applied", "held", "routed"].includes(g.where.state)); i++) {
    await new Promise((r) => setTimeout(r, 3000));
    try { g.where = await (await fetch("/drop/" + g.kept, { cache: "no-store" })).json(); } catch { /* the next time */ }
    paint();
  }
}
async function setDown(id) {
  const g = got.get(id);
  if (g.kept || g.dropping) return;
  g.dropping = true;
  try {
    const r = await fetch("/drop", { method: "POST", headers: { "Content-Type": "text/plain" }, body: [...g.frames].join("\\n") });
    if (r.ok) { g.kept = (await r.json()).kept; follow(g); } else say("not kept", String(r.status));
  } catch (e) { say("not set down", String(e)); }
  g.dropping = false;
  paint();
}
async function look(video, gc, canvas) {
  if (video.videoWidth) {
    canvas.width = video.videoWidth; canvas.height = video.videoHeight;
    gc.drawImage(video, 0, 0);
    looks++;
    for (const text of readAll(gc, canvas.width, canvas.height)) {
      const isNew = !seen.has(text);
      hit(isNew);
      if (!text.startsWith("AC1|")) continue;
      const g = one(text.split("|")[3]);
      g.last = Date.now();
      if (!isNew) continue;
      seen.add(text); g.frames.add(text); g.newest = Date.now();
      await c.feed(text);
      if (c.bottles.find((b) => b.id === text.split("|")[3] && b.done)) setDown(text.split("|")[3]);
    }
    paint();
  }
  setTimeout(() => look(video, gc, canvas), 60);
}
if (can()) {
  $("camera").hidden = false;
  try {
    const video = $("eye");
    video.srcObject = await navigator.mediaDevices.getUserMedia({ audio: false,
      video: { width: { ideal: 1280 }, height: { ideal: 720 } } });   // each look reads nine regions: more looks beat more pixels
    await video.play();
    const canvas = document.createElement("canvas");
    look(video, canvas.getContext("2d", { willReadFrequently: true }), canvas);
    setInterval(() => {
      for (const [id, g] of got) if (!g.kept && g.frames.size && Date.now() - g.newest > QUIET) setDown(id);
      const s = (Date.now() - since) / 1000;
      say("looking", `${(looks / s).toFixed(1)} looks a second · ${seen.size} frames seen`);
      looks = 0; since = Date.now();
      paint();
    }, 2000);
  } catch (e) { say("no camera", String(e && e.message || e)); }
}
setInterval(async () => {
  try {
    const doc = new DOMParser().parseFromString(await (await fetch("/qr/", { cache: "no-store" })).text(), "text/html");
    for (const id of ["eyes", "inbox", "latest"]) $(id).innerHTML = doc.getElementById(id).innerHTML;
  } catch { /* the next time */ }
}, 10000);
</script>"""


def board_page(here=False, host=""):
    """Helm's board: an index by noun (board.yml), one row a page, each row lit by what is happening now
    (/board/now, asked after the page is up), staff functions marked; then this machine's switches. Every row shows
    however the board was reached; a LAN name may not resolve from away. fcpm's verbs are /verbs/."""
    import replies
    domain = "fcpublicmedia.local"
    nouns = []
    for spec in (replies.load_yaml(BOARD).get("nouns") or []):
        rows = board_rows(spec, domain)
        if rows:
            nouns.append((spec["noun"], rows))

    def row(r):
        return ('<a class="row%s" href="%s"%s><b>%s</b><span class=says>%s</span><span class=state></span>%s</a>' % (
            " staff" if r.get("staff") else "", html.escape(r["href"], quote=True),
            ' data-live="%s"' % e(r["live"]) if r.get("live") else "", e(r.get("title")), e(r.get("says")),
            "<em class=tag>staff</em>" if r.get("staff") else ""))

    def button(action, label):
        return "<form method=post action=%s><button>%s</button></form>" % (action, label) if here else ""

    dev = DEV.exists()
    switches = ['<div class="row switch"><b>GitHub</b><span class=says>%s</span>%s</div>' % (
        "asked every ten minutes" if dev else "asked weekly",
        button("/dev/off", "Back to weekly") if dev else button("/dev/on", "Every ten minutes"))]
    key = key_state() if here else None
    if key:
        switches.append('<div class="row switch"><b>Signing key</b><span class=says>%s</span>%s</div>' % (
            "unlocked" if key == "unlocked" else "locked",
            "" if key == "unlocked" else button("/key/unlock", "Unlock")))
    if here and studio_here():
        up = studio_up()
        ours = _studio["proc"] is not None and _studio["proc"].poll() is None
        switches.append('<div class="row switch"><b>Studio camera</b><span class=says>%s</span>%s</div>' % (
            "its console is open" if up else "the USB camera's console",
            ('<a href="%s">Open</a>' % STUDIO_URL + (button("/studio-camera/off", "Stop") if ours else ""))
            if up else button("/studio-camera/on", "Open")))
    switches += ['<div class="row switch"><b>%s</b><span class=says>%s</span></div>' % (
        e(n["ssid"]), "Wi-Fi code ready" if n["ready"] else "no password here yet") for n in networks()]
    nouns.append(("Machine", None))

    slug = lambda n: re.sub(r"[^a-z0-9]+", "-", n.lower()).strip("-")
    menu = "".join('<a href="#%s">%s</a>' % (slug(n), e(n)) for n, _ in nouns)
    sections = "".join('<section class=noun id="%s"><h2>%s</h2><div class=rows>%s</div></section>' % (
        slug(n), e(n), "".join(row(r) for r in rows) if rows is not None else "".join(switches)) for n, rows in nouns)
    body = """%s<nav class=nouns aria-label="Helm">%s</nav><main>%s</main>
<footer class=bar><a href="/verbs/">fcpm's verbs</a><code>%s</code></footer>%s""" % (
        masthead("Helm &middot; %s" % e(socket.gethostname().lower())), menu, sections, e(revision()), BOARD_JS)
    return shell("Helm", body, BOARD_CSS)


def board_now():
    """What lights the board's rows, by their `live`: {key: {"say": words, "on": "live" | "air" | ""}}. Each is asked
    on its own and all at once, so the board waits only on its slowest; one that cannot answer says nothing, and the
    rest still come."""
    import replies
    from concurrent.futures import ThreadPoolExecutor
    asked = []

    def put(key, fn):
        asked.append((key, fn))

    def deploy():
        d = deploy_now(ask_origin=False)
        if d.get("running"):
            return {"say": "deploying %s" % d.get("head"), "on": "live"}
        return {"say": "live at %s" % d["live"][:7]} if d.get("live") else None

    def broadcast():
        on = []
        d = broadcast_now()                      # our relay's own word is its card (relay_now), wherever it runs
        if any(x.get("name") == "YouTube" and x.get("again") for x in d.get("destinations") or []):
            on.append("YouTube primary")
        on += [x.get("name") for x in d.get("destinations") or [] if x.get("on")]
        return {"say": "on air: %s" % ", ".join(on).strip(), "on": "air"} if on else {"say": d.get("why") or "off the air"}

    def loop():
        n = len(loop_now().get("bottles") or [])
        return {"say": "%d on the air" % n, "on": "live"} if n else {"say": "quiet"}

    def asks():
        st = replies.asks_state() or {}
        waiting = len(list(asks_dir("queue").glob("*.json"))) if asks_dir("queue").is_dir() else 0
        if st.get("working"):
            return {"say": "answering", "on": "live"}
        if waiting:
            return {"say": "%d waiting" % waiting, "on": "live"}
        return {"say": "model up" if st.get("up") else "model asleep"}

    def models():
        m = models_now()
        if not m.get("answering"):
            return {"say": "bay 1 asleep"}
        up = [x for x in m.get("models") or [] if x.get("state") == "loaded"]
        return {"say": "%d up" % len(up), "on": "live" if up else ""}

    def workshed():
        up = [w for w in shed().everything()["worktrees"] if w["running"]]
        return {"say": "%d up" % len(up) if up else "", "on": "live" if up else ""}

    for key, fn in (("deploy", deploy), ("broadcast", broadcast), ("loop", loop), ("asks", asks), ("models", models),
                    ("workshed", workshed)):
        put(key, fn)
    for room, cfg in (replies.rooms() or {}).items():
        put("room:%s" % room, lambda room=room, cfg=cfg: (lambda r: {"say": "%s until %s" % (r["host"], r["until"]),
                                                                     "on": "live"} if r.get("hosting") else
                                                         {"say": "nobody hosting"})(replies.room_now(room, cfg)))
    for s in seats_called():
        put("seat:%s" % s["name"], lambda name=s["name"]: seat_now(name))
    put("spend", spend_now)
    for j in jobs():
        put("job:%s" % j["job"], lambda j=j: job_now(j))
    put("qr", qr_now)

    def answer(item):
        key, fn = item
        try:
            return key, fn()
        except Exception as exc:
            log("board: %s: %r" % (key, exc))
            return key, None
    with ThreadPoolExecutor(max_workers=len(asked) or 1) as pool:
        return {k: v for k, v in pool.map(answer, asked) if v}


def spent():
    """Every paid call this helm made (the seats' runs, seats/runs/<nonce>/run.json), newest first, each with who called
    it, what it read and what the API said it used, priced at seats.yml's prices; and the totals by month."""
    import replies
    rows = []
    for p in (replies.STATE / "seats" / "runs").glob("*/run.json") if (replies.STATE / "seats" / "runs").is_dir() else []:
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        u = r.get("usage") or {}
        rows.append({"at": r.get("finished") or r.get("started") or "", "seat": r.get("seat"), "outcome": r.get("outcome"),
                     "by": r.get("by") or "unsigned", "trust": r.get("trust"), "nonce": r.get("nonce"),
                     "commits": (r.get("range") or {}).get("commits"), "model": u.get("model"),
                     "input": u.get("input") or 0, "output": u.get("output") or 0, "dollars": u.get("dollars") or 0.0,
                     "commit": r.get("commit")})
    rows.sort(key=lambda r: r["at"], reverse=True)
    months = {}
    for r in rows:
        m = months.setdefault(r["at"][:7], {"month": r["at"][:7], "calls": 0, "paid": 0, "dollars": 0.0, "input": 0, "output": 0})
        m["calls"] += 1
        m["paid"] += 1 if r["input"] else 0
        for k in ("dollars", "input", "output"):
            m[k] += r[k]
    return {"calls": rows, "months": sorted(months.values(), key=lambda m: m["month"], reverse=True)}


def spend_now():
    m = (spent()["months"] or [None])[0]
    this = time.strftime("%Y-%m")
    if not m or m["month"] != this:
        return {"say": "nothing spent this month"}
    return {"say": "$%.2f this month · %d call%s" % (m["dollars"], m["calls"], "" if m["calls"] == 1 else "s")}


def spend_page():
    """What this helm has spent on the API, call by call: when, which seat, who called it and how far it was trusted,
    the call's number, what it read, the tokens the API counted and their price. Nothing here asks the vendor."""
    s = spent()
    months = "".join('<div class="row switch"><b>%s</b><span class=says>%d call%s, %s tokens in, %s out</span>'
                     '<span class="state live">$%.2f</span></div>' % (
                         e(m["month"]), m["calls"], "" if m["calls"] == 1 else "s", format(m["input"], ","),
                         format(m["output"], ","), m["dollars"]) for m in s["months"]) \
        or '<div class=row><span class=says>nothing spent yet</span></div>'
    calls = "".join('<div class=row><b>%s</b><span class=says>%s · %s · %s · …%s%s</span>'
                    '<span class=state>%s</span></div>' % (
                        e(r["at"][:16].replace("T", " ")), e(r["seat"]), e(r["outcome"]),
                        "an unsigned call" if r["by"] == "unsigned" else "called by %s (%s)" % (e(r["by"]), e(r["trust"])),
                        e((r["nonce"] or "")[-6:]), " · read %d commits" % r["commits"] if r["commits"] else "",
                        "%s in, %s out, %s · $%.2f" % (format(r["input"], ","), format(r["output"], ","), e(r["model"]), r["dollars"])
                        if r["input"] else "no API call")
                    for r in s["calls"]) or '<div class=row><span class=says>no calls yet</span></div>'
    body = """%s<main><section class=noun><h2>By month</h2><div class=rows>%s</div></section>
<section class=noun><h2>Every call</h2><div class=rows>%s</div></section></main>
<footer class=bar><a href="/#spend">Helm</a><code>/spend/now</code></footer>""" % (
        masthead("Helm &middot; spend"), months, calls)
    return shell("Spend · Helm", body, BOARD_CSS)


def seat_now(name):
    """A seat's state for the board: called and not yet answered, or its last run's outcome and day."""
    import replies
    q = replies.STATE / "seats" / "queue"
    for p in q.glob("*.json") if q.is_dir() else []:
        if json.loads(p.read_text(encoding="utf-8")).get("seat") == name:
            return {"say": "at work", "on": "live"}
    runs = []
    for p in (replies.STATE / "seats" / "runs").glob("*/run.json"):
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("seat") == name:
            runs.append(r)
    if not runs:
        return {"say": "never called here"}
    last = max(runs, key=lambda r: r.get("finished") or "")
    return {"say": "%s %s" % (last.get("outcome"), (last.get("finished") or "")[:10])}


BOARD_JS = """<script>
(() => {
  const light = async () => {
    let now;
    try { now = await (await fetch("/board/now", {cache: "no-store"})).json(); } catch { return; }
    for (const row of document.querySelectorAll("[data-live]")) {
      const s = now[row.dataset.live], state = row.querySelector(".state");
      state.textContent = s ? s.say : "";
      state.className = "state" + (s && s.on ? " " + s.on : "");
      row.classList.toggle("live", Boolean(s && s.on));
    }
    for (const sec of document.querySelectorAll("section.noun")) {
      const a = document.querySelector('.nouns a[href="#' + sec.id + '"]');
      if (a) a.classList.toggle("lit", Boolean(sec.querySelector(".row.live")));
    }
  };
  light();
  setInterval(light, 30000);
})();
</script>"""


def verbs_page():
    """fcpm's verbs as machines/fcpm.yml defines them: what runs on this platform, and what stands in elsewhere."""
    plat, ok, away = verbs_here()
    verbs = "".join("<dt><code>fcpm %s</code></dt><dd>%s%s</dd>" % (
        e(v["verb"]), e(v.get("says")),
        "<code class=args>%s</code>" % e(v["args"]) if v.get("args") else "") for v, _ in ok)
    elsewhere = "".join("<dt><code>fcpm %s</code></dt><dd>%s</dd>" % (e(v["verb"]), e(why)) for v, why in away)
    body = """%s<main><h2>fcpm, on this %s machine</h2><dl class=verbs>%s</dl>
<details><summary>Not on %s yet, and what stands in</summary><dl class=verbs>%s</dl></details></main>
<footer class=bar><a href="/">the board</a><code>machines/fcpm.yml</code></footer>""" % (
        masthead("%s &middot; fcpm" % e(socket.gethostname().lower())),
        plat.capitalize(), verbs, plat.capitalize(), elsewhere)
    return shell("fcpm's verbs", body, BOARD_CSS)

BOARD_CSS = """
.masthead { display:flex; align-items:center; gap:.8rem; padding:18px max(16px, calc(50vw - 30rem));
  background:var(--slate); border-bottom:3px solid var(--signal); }
.masthead .mark { width:1.6rem; height:1.6rem; flex:none; }
.masthead .words { display:flex; flex-direction:column; line-height:1.05; }
.masthead .words b { font-size:1.25rem; font-weight:780; letter-spacing:-.02em; }
.masthead .words span { font-size:.72rem; text-transform:uppercase; letter-spacing:.14em; color:var(--soft); }
.masthead .where { margin-left:auto; color:var(--dim); font-size:.9rem; }
main { max-width:60rem; margin:1.4rem auto 4.5rem; padding:0 16px; display:flex; flex-direction:column; gap:1.6rem; }
h2 { font-size:.78rem; text-transform:uppercase; letter-spacing:.14em; color:var(--signal); margin:0 0 .5rem; }
.nouns { position:sticky; top:0; z-index:2; display:flex; gap:1.3rem; overflow-x:auto; background:var(--ink);
  padding:.65rem max(16px, calc(50vw - 30rem)) 0; border-bottom:1px solid var(--slate); }
.nouns a { color:var(--soft); text-decoration:none; font-weight:650; white-space:nowrap; padding-bottom:.45rem;
  border-bottom:3px solid transparent; }
.nouns a:hover, .nouns a:focus-visible { color:var(--paper); }
.nouns a.lit { color:var(--paper); border-bottom-color:var(--signal); }
.noun { scroll-margin-top:3.4rem; }
.rows { display:flex; flex-direction:column; background:var(--slate); }
.row { --staff:#7cc4d8; display:grid; grid-template-columns:minmax(9rem, 14rem) 1fr auto auto; align-items:baseline;
  gap:.15rem 1rem; padding:.55rem .9rem .55rem .75rem; border-left:4px solid transparent; color:var(--paper);
  text-decoration:none; }
.row + .row { border-top:1px solid var(--ink); }
.row b { font-weight:700; } .row .says { color:var(--soft); font-size:.88rem; min-width:0; }
.row .state { font-size:.8rem; color:var(--soft); white-space:nowrap; font-variant-numeric:tabular-nums; }
.row .state.live { background:var(--signal); color:var(--ink); font-weight:700; padding:.05rem .5rem; }
.row .state.air { background:var(--record); color:var(--paper); font-weight:700; padding:.05rem .5rem; }
.row .tag { font-style:normal; font-size:.68rem; font-weight:700; text-transform:uppercase; letter-spacing:.12em;
  color:var(--staff); }
.row .state.bad, .row .says.bad { color:#ff7a66; font-weight:700; }
.profile { margin:0; padding:1rem; background:var(--slate); color:var(--soft); white-space:pre-wrap; font-size:.85rem; }
.row.staff { border-left-color:var(--staff); }
.row.live { border-left-color:var(--signal); background:#2c323b; }
a.row:hover, a.row:focus-visible { background:var(--ink); outline:none; }
.switch form { margin:0; grid-column:3 / 5; justify-self:end; }
@media (max-width: 40rem) {
  .row { grid-template-columns:1fr auto; } .row .says { grid-column:1 / -1; grid-row:2; }
  .row .tag { display:none; } .switch form { grid-column:2; grid-row:1; } .row .state { white-space:normal; text-align:right; }
}
button { font:inherit; font-weight:650; background:var(--signal); color:var(--ink); border:0;
  padding:.45rem 1rem; cursor:pointer; }
.bar { position:fixed; left:0; right:0; bottom:0; display:flex; justify-content:space-between; gap:1rem;
  padding:.7rem max(16px, calc(50vw - 30rem)); background:var(--slate); font-size:.85rem; }
.bar a { color:var(--paper); } .bar code { color:var(--dim); }
.verbs { display:grid; grid-template-columns:max-content 1fr; gap:.45rem 1.4rem; margin:0; }
.verbs dt code { color:var(--paper); } .verbs dd { margin:0; color:var(--dim); min-width:0; }
.verbs .args { display:block; font-size:.8em; color:var(--soft); overflow-wrap:anywhere; }
details { margin-top:1.2rem; color:var(--dim); } summary { cursor:pointer; }
details .verbs { margin-top:.8rem; }
@media (max-width: 34rem) { .verbs { grid-template-columns:1fr; } .verbs dd { margin-bottom:.5rem; } }
"""


KIOSK_CSS = """
html, body { height:100%; overflow:hidden; }
body { display:grid; grid-template-rows:1fr 1fr auto; }
.half { position:relative; overflow:hidden; }
.checkin { background:var(--slate); }
.map { background:var(--ink); }

/* Check-in: the code IS the mark, sitting on the first-third line. */
.checkin .mark { position:absolute; left:33.333%; top:50%; translate:-50% -50%;
  width:25vh; height:25vh; padding:1.1vh; box-sizing:border-box; }
.checkin .mark img { display:block; width:100%; height:100%; }
.checkin .mark .ticks { display:none; }
.checkin .words { position:absolute; top:50%; translate:0 -50%;
  left:calc(33.333% + 15vh + 3vw); right:4vw; }
h1 { margin:0; font-size:min(5.2vh, 8.2vw); line-height:1; font-weight:750;
  letter-spacing:-.01em; white-space:nowrap; }
.sub { margin:1.4vh 0 0; font-size:min(2.5vh, 4.4vw); line-height:1.25; white-space:pre-line; font-weight:500; color:var(--soft); }

/* The map: what can be booked, lit when in use. */
.stations { position:absolute; left:6vw; right:calc(16% + 5vh + 2vw); top:50%; translate:0 -50%;
  display:flex; flex-direction:column; gap:2.6vh; }
.group { display:grid; grid-template-columns:2.4vh 1fr; column-gap:1.6vw; align-items:center; }
.group .mark { width:2.4vh; height:2.4vh; }
.names { display:flex; flex-direction:column; gap:.4vh; }
.names span { font-size:2.3vh; font-weight:600; line-height:1.15; }
.times { grid-column:2; display:flex; flex-wrap:wrap; align-items:center; gap:.9vh 1vw; margin-top:1vh; }
.times:empty { display:none; }
.pill { font-size:1.5vh; font-weight:650; padding:.35vh 1.05vh; border-radius:99px;
  border:.25vh solid var(--signal); font-variant-numeric:tabular-nums; white-space:nowrap; }
.pill.solid { background:var(--signal); color:var(--ink); }
.pill.outline { color:var(--signal); }
.pill.soft { color:var(--dim); border-color:var(--rule); font-weight:500; }
.names .until { font-size:1.6vh; font-weight:650; color:var(--signal); white-space:nowrap; }
.note { font-size:1.7vh; color:var(--dim); }
.group.preparing .names span { color:var(--dim); }
.group.preparing .mark { opacity:.6; }

/* The guest Wi-Fi code: one now, top right of the map half, at its smaller size
   (Autumn, 2026-09-26: small and alone, it reads as less of a demand). */
.wifi { position:absolute; right:6vw; top:5vh; display:flex; flex-direction:column; gap:3vh; }
.qr { display:block; width:10vh; height:10vh; background:#fff; padding:.9vh; box-sizing:border-box; }
.qr img { display:block; width:100%; height:100%; }
.net { display:flex; flex-direction:column; align-items:center; gap:.9vh; }
.net b { font-size:1.25vh; letter-spacing:.1em; text-transform:uppercase; font-weight:650; white-space:nowrap; }
.slot { width:10vh; height:10vh; border:.25vh dashed var(--dim); color:var(--dim);
  display:flex; align-items:center; justify-content:center; text-align:center; font-size:1.2vh;
  padding:1vh; box-sizing:border-box; }

footer { background:var(--slate); display:flex; align-items:baseline;
  justify-content:space-between; gap:3vw; padding:2.4vh 5vw; }
.on { display:flex; align-items:baseline; gap:1.6vw; min-width:0; }
.on b { font-size:1.5vh; letter-spacing:.1em; text-transform:uppercase; color:var(--signal); white-space:nowrap; }
.on span { font-size:2.2vh; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.place { font-size:1.4vh; letter-spacing:.1em; text-transform:uppercase; color:var(--dim); white-space:nowrap; }
"""

NOW_JS = """<script>
(function () {
  var W = %s;
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls;
    if (text != null) n.textContent = text; return n; }
  function footer(d) {
    var label = document.getElementById('on-label'), who = document.getElementById('on-who');
    if (d.now.length) { label.textContent = W.on; who.textContent = d.now.join(', '); }
    else if (d.next) { label.textContent = W.next; who.textContent = d.next.who + ' \\u00b7 ' + d.next.when; }
    else { label.textContent = ''; who.textContent = W.none; }
  }
  function map(m) {
    var box = document.getElementById('stations'); box.textContent = '';
    m.groups.forEach(function (g) {
      var row = el('div', 'group' + (g.coupled ? ' coupled' : '') + (g.preparing ? ' preparing' : ''));
      row.appendChild(el('div', 'mark' + (g.lit ? '' : ' unlit')));
      var names = el('div', 'names');
      g.names.forEach(function (n) { names.appendChild(el('span', null, n)); });
      row.appendChild(names);
      var times = el('div', 'times');
      if (g.preparing && g.note) times.appendChild(el('span', 'note', g.note));
      if (g.until) names.appendChild(el('span', 'until', W.until + ' ' + g.until));
      g.next.forEach(function (b) {
        times.appendChild(el('span', 'pill ' + ['solid', 'outline', 'soft'][b.rank], b.when + (b.who ? ' \\u00b7 ' + b.who : '')));
      });
      if (g.helpers.length) times.appendChild(el('span', 'note', g.helpers.join(' \\u00b7 ')));
      row.appendChild(times);
      box.appendChild(row);
    });
  }
  function tick() {
    fetch('/kiosk/now', {cache: 'no-store'}).then(function (r) { return r.json(); })
      .then(function (d) { footer(d.on); map(d.map); window.fcpmAwake(d.awake); }).catch(function () {});
  }
  tick(); setInterval(tick, 60000);
})();
</script>"""


def qr_image(n):
    """The file behind the check-in QR for panel n, or None."""
    panels = welcome().get("panels") or []
    if n < len(panels) and isinstance(panels[n].get("qr"), dict):
        rel = pathlib.PurePosixPath(panels[n]["qr"]["image"]).relative_to("site/assets")
        return inside(ROOT / "site" / "assets", rel)
    return None


def checkin_mark(inline=False):
    """The check-in code on the mark, under the clock; inline, as data, for pages on a share."""
    panels = welcome().get("panels") or []
    idx = next((i for i, p in enumerate(panels) if isinstance(p.get("qr"), dict)), None)
    if idx is None:
        return ""
    src = "/kiosk/qr/%d" % idx
    if inline:
        img = qr_image(idx)
        if not img:
            return ""
        src = "data:%s;base64,%s" % (TYPES.get(img.suffix.lower(), "application/octet-stream"),
                                     base64.b64encode(img.read_bytes()).decode())
    return clock_mark('<img src="%s" alt="%s">' % (src, html.escape(panels[idx]["qr"].get("alt", ""), quote=True)))


def kiosk_page(wall=False, map_only=False):
    """The welcome screen. For the wall: its QR inline and no Wi-Fi codes (a share is readable by all)."""
    w, n = welcome(), node()
    words = n.get("wording") or {}
    ci, mp, ft = words.get("checkin") or {}, words.get("map") or {}, words.get("footer") or {}

    code = checkin_mark(inline=wall)

    nets = []
    for i, net in enumerate([] if wall else networks()):
        img = ('<div class=qr><img src="/kiosk/wifi/%d" alt="Wi-Fi code for %s"></div>' % (i, e(net["ssid"]))
               if net["ready"] else
               '<div class=slot>%s<br>needs its password set on this machine</div>' % e(net["ssid"]))
        nets.append('<div class=net>%s<b>%s</b></div>' % (img, e(net.get("label") or net["ssid"])))

    body = """
<section class="half checkin">
  %s
  <div class=words><h1>%s</h1><p class=sub>%s</p></div>
  <div class="words class" id=class hidden></div>
  <div class=camera id=camera hidden><h1></h1><p class=sub></p></div>
  <button type=button class=arm id=camera-arm hidden></button>
</section>
<section class="half map">
  <div class=stations id=stations></div>
  <div class=wifi>%s</div>
</section>
<footer><div class=on><b id=on-label></b><span id=on-who></span></div><div class=place>%s</div></footer>
%s""" % (code, e(ci.get("head")), e(ci.get("sub")), "".join(nets),
         e(w.get("place")),
         NOW_JS % json.dumps({"on": ft.get("on", ""), "next": ft.get("next", ""),
                              "none": ft.get("none", ""), "until": mp.get("until", "until")}))
    if map_only:
        body = body[body.index('<section class="half map">'):]
        return page(w.get("place", "Welcome"), body, KIOSK_CSS + MAP_ONLY_CSS)
    if not wall:
        cam = words.get("camera") or {}
        body += class_js() + DESK_CLASS_JS + CAMERA_JS % json.dumps(
            {"head": cam.get("head", ""), "sub": cam.get("sub", ""), "arm": cam.get("arm", "")}) + ASIDE_HTML
    return page(w.get("place", "Welcome"), body, KIOSK_CSS + CLASS_CSS + DESK_CLASS_CSS + CAMERA_CSS)


# The wall's map: a frame half the desk's height, read across a room, so about twice the size.
MAP_ONLY_CSS = """
body { grid-template-rows:1fr auto; }
.stations { top:6vh; translate:none; left:7vw; right:7vw; gap:5vh; }
.group { grid-template-columns:4.4vh 1fr; column-gap:3vw; }
.group .mark { width:4.4vh; height:4.4vh; }
.names { gap:.8vh; }
.names span { font-size:4.4vh; }
.names .until { font-size:3vh; }
.times { margin-top:1.8vh; gap:1.6vh 2vw; }
.pill { font-size:2.9vh; padding:.6vh 2vh; border-width:.45vh; }
.note { font-size:3.1vh; }
footer { padding:3.4vh 7vw; }
.on b { font-size:2.6vh; }
.on span { font-size:4vh; }
.place { font-size:2.3vh; }
"""

# The desk's card is the check-in words' size, with the code beside it.
DESK_CLASS_CSS = """
.checkin .class .kicker { font-size:1.5vh; }
.checkin .class .title { margin-top:.8vh; font-size:3.4vh; }
.checkin .class .room { margin-top:1vh; font-size:2vh; }
.checkin .class .when { margin-top:.3vh; font-size:2vh; }
.checkin .class .join { margin-top:1.4vh; }
"""

DESK_CLASS_JS = """<script>
(function () {
  var K = window.FCPMClass, box = document.getElementById('class'),
      words = document.querySelector('.checkin .words:not(.class)');
  function draw() {
    var s = K.pick();
    if (s) K.card(box, s);
    box.hidden = !s; words.hidden = !!s;
    document.documentElement.classList.toggle('fcpm-awake', !!s || !!window.FCPMCameraUp);
  }
  draw(); setInterval(draw, 15000);
})();
</script>"""


# The camera on the desk, laid over the check-in words at their place, so the code never moves.
CAMERA_CSS = """
.checkin .camera { position:absolute; top:50%; translate:0 -50%;
  left:calc(33.333% + 15vh + 3vw); right:4vw; background:var(--slate); }
.checkin .camera h1 { white-space:normal; }          /* longer than "Check in"; it wraps */
.checkin .camera.ok h1 { color:var(--signal); }
.checkin .camera.no h1, .checkin .camera.other h1 { font-size:min(3.6vh, 6vw); }
/* The panel takes touch: a tap arms the camera (Autumn, 2026-10-08). */
.checkin .arm { position:absolute; left:calc(33.333% + 15vh + 3vw); bottom:5vh;
  padding:1.2vh 2.6vh; border:.25vh solid var(--signal); border-radius:99px; background:none;
  color:var(--signal); font-family:inherit; font-weight:650; font-size:2.2vh; line-height:1; cursor:pointer; }
.checkin .arm[hidden] { display:none; }
"""

CAMERA_JS = """<script>
(function () {
  var W = %s, box = document.getElementById('camera'), arm = document.getElementById('camera-arm'),
      head = box.querySelector('h1'), sub = box.querySelector('.sub'), was = '';
  arm.textContent = W.arm;
  arm.addEventListener('click', function () {
    arm.hidden = true;
    fetch('/camera/arm', {method: 'POST'}).then(tick, tick);
  });
  function draw(d) {
    var s = d.said, show = d.armed || !!s, K = window.FCPMClass;
    box.hidden = !show; arm.hidden = show || !W.arm;
    // Awake while it looks and while it speaks; the class card's own hold
    // (DESK_CLASS_JS) is kept when the camera lets go.
    window.FCPMCameraUp = show;
    document.documentElement.classList.toggle('fcpm-awake', show || !!(K && K.pick && K.pick()));
    if (!show) return;
    box.className = 'camera ' + (s ? s.kind : 'armed');
    head.textContent = s ? s.words : W.head;
    sub.textContent = d.armed ? W.sub.replace('{s}', d.left) : '';
    var now = s ? s.words : '';
    if (now !== was && s && s.kind === 'ok') window.fcpmAwake(d.awake);
    was = now;
  }
  function tick() {
    fetch('/camera', {cache: 'no-store'}).then(function (r) { return r.json(); })
      .then(draw).catch(function () {});
  }
  tick(); setInterval(tick, 1500);
})();
</script>"""


DEPOT_CSS = """
html, body { height:100%; overflow:hidden; }
body { display:grid; grid-template-rows:auto auto 1fr; }
/* The gateway strip: the check-in footer turned over. Where the files are,
   and how many partitions it offers. */
.gateway { background:var(--slate); border-bottom:.15vh solid var(--rule); display:flex;
  align-items:baseline; justify-content:space-between; gap:3vw; padding:2.2vh 6vw; }
.gateway .on { display:flex; align-items:baseline; gap:1.6vw; }
.gateway .on b { font-size:1.5vh; letter-spacing:.1em; text-transform:uppercase; color:var(--signal); }
.gateway .on span { font-size:2.2vh; font-weight:600; }
.gateway .ip { font-size:1.6vh; letter-spacing:.06em; color:var(--soft); font-variant-numeric:tabular-nums; }
header { background:var(--slate); padding:3.6vh 6vw 3.4vh; display:flex; align-items:center; gap:4vw; }
header .mark { width:7vh; height:7vh; flex:none; }
header h1 { margin:0; font-size:5.2vh; line-height:1; font-weight:750; letter-spacing:-.01em; }
header p { margin:1vh 0 0; font-size:1.7vh; color:var(--soft); }
main { padding:3.4vh 6vw; display:flex; flex-direction:column; gap:3.6vh; overflow:hidden; }
h2 { margin:0 0 1.6vh; font-size:1.5vh; letter-spacing:.14em; text-transform:uppercase; color:var(--signal); font-weight:650; }
.rows { display:flex; flex-direction:column; gap:3vh; }

/* A row of known shares sits side by side, one column each. */
.row { display:flex; gap:4vw; }
.row > .share { flex:1 1 0; min-width:0; }
/* The name line: name, a soft note (a file count), and the free-space badge. */
.head { display:flex; align-items:center; gap:.6vw; }
.share b { flex:0 1 auto; min-width:0; font-size:2.15vh; font-weight:600; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.note { flex:none; font-size:1.45vh; color:var(--dim); white-space:nowrap; }
.free { flex:none; margin-left:auto; background:var(--slate); border-radius:.9vh; padding:.45vh .65vh;
  display:flex; flex-direction:column; align-items:center; line-height:1; font-variant-numeric:tabular-nums; }
.free span { font-size:1.55vh; font-weight:650; }
.free small { font-size:1vh; letter-spacing:.1em; color:var(--dim); margin-top:.3vh; }
.bar { height:.45vh; background:var(--slate); margin-top:.9vh; }
.bar i { display:block; height:100%; background:var(--signal); }

.items { list-style:none; margin:1.4vh 0 0; padding:0; display:flex; flex-direction:column; gap:1.1vh; }
.items li { display:grid; grid-template-columns:1.5vh 1fr; column-gap:.9vw; align-items:start; }
.items .mark { width:1.5vh; height:1.5vh; box-sizing:border-box; margin-top:.35vh; }
.items .mark.arriving { background:transparent; border:.25vh solid var(--signal); }
.items li > div { min-width:0; }
.items .name { display:block; font-size:1.6vh; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.items .state { display:block; font-size:1.3vh; color:var(--dim); white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.more { font-size:1.35vh; color:var(--dim); margin:1vh 0 0; }
.error { font-size:1.45vh; color:var(--signal); margin:.8vh 0 0; }

/* A share nobody has described: the plain full-width line, beneath the rows. */
.unknown { display:flex; flex-direction:column; gap:2vh; }
.unknown .share b { display:inline; }
"""

DEPOT_JS = """<script>
(function () {
  var MAX = 3;
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls;
    if (text != null) n.textContent = text; return n; }
  function size(b) {
    var u = ['B', 'KB', 'MB', 'GB'], i = 0;
    while (b >= 1000 && i < u.length - 1) { b /= 1000; i++; }
    return (i ? b.toFixed(b < 10 ? 1 : 0) : b) + '\\u00a0' + u[i];
  }
  function ago(s) {
    s = Math.max(0, Math.round(s));
    return s < 60 ? s + 's' : s < 3600 ? Math.round(s / 60) + ' min' : Math.round(s / 3600) + ' h';
  }
  function state(it, now) {
    if (it.state === 'declared') return 'declared';
    if (it.state === 'arriving') return 'arriving';
    // unwitnessed: say what we did see, never that it is done.
    return it.growth_last_observed ? 'stopped growing ' + ago(now - it.growth_last_observed) + ' ago'
                                   : 'unwitnessed';
  }
  function share(s) {
    var col = el('div', 'share'), head = el('div', 'head');
    head.appendChild(el('b', null, s.label)); col.appendChild(head);
    if (s.error) { col.appendChild(el('p', 'error', 'Cannot reach it')); return col; }
    if (!s.files && s.items.length)
      head.appendChild(el('span', 'note', s.items.length + (s.items.length === 1 ? ' file' : ' files')));
    // The badge: free space, number over unit. An estimate: this much, give
    // or take what is being written right now.
    var free = el('div', 'free'), f = size(s.free).split('\\u00a0');
    free.appendChild(el('span', null, f[0])); free.appendChild(el('small', null, f[1]));
    head.appendChild(free);
    var bar = el('div', 'bar'), fill = el('i');
    fill.style.width = (100 * (1 - s.free / s.total)).toFixed(1) + '%';
    bar.appendChild(fill); col.appendChild(bar);
    if (s.files && s.items.length) {
      var ul = el('ul', 'items');
      s.items.slice(0, MAX).forEach(function (it) {
        var li = el('li'), text = el('div');
        li.appendChild(el('div', 'mark' + (it.state === 'declared' ? '' : it.state === 'arriving' ? ' arriving' : ' unlit')));
        text.appendChild(el('span', 'name', it.name));
        text.appendChild(el('span', 'state', size(it.size) + '  \\u00b7  ' + state(it, d_now)));
        li.appendChild(text); ul.appendChild(li);
      });
      col.appendChild(ul);
      if (s.items.length > MAX) col.appendChild(el('p', 'more', '+ ' + (s.items.length - MAX) + ' more'));
    }
    return col;
  }
  var d_now = 0;
  function draw(d) {
    d_now = d.now;
    document.getElementById('partitions').textContent =
      d.shares.length + (d.shares.length === 1 ? ' partition' : ' partitions');
    document.getElementById('scanned').textContent =
      d.at ? 'Checked ' + ago(d.now - d.at) + ' ago' : 'Not checked yet';
    var boxes = {};
    Array.prototype.forEach.call(document.querySelectorAll('[data-group]'), function (b) {
      b.textContent = ''; boxes[b.getAttribute('data-group')] = {box: b, rows: {}, unknown: null};
    });
    d.shares.forEach(function (s) {
      var g = boxes[s.group]; if (!g) return;
      if (s.row === null) {
        if (!g.unknown) { g.unknown = el('div', 'unknown'); }
        g.unknown.appendChild(share(s));
        return;
      }
      if (!g.rows[s.row]) { g.rows[s.row] = el('div', 'row'); }
      g.rows[s.row].appendChild(share(s));
    });
    Object.keys(boxes).forEach(function (k) {
      var g = boxes[k];
      Object.keys(g.rows).sort(function (a, b) { return a - b; }).forEach(function (r) { g.box.appendChild(g.rows[r]); });
      if (g.unknown) g.box.appendChild(g.unknown);
    });
  }
  function tick() {
    fetch('/depot/now', {cache: 'no-store'}).then(function (r) { return r.json(); })
      .then(function (d) { draw(d); window.fcpmAwake(d.awake); }).catch(function () {});
  }
  tick(); setInterval(tick, 10000);
})();
</script>"""


def depot_page():
    cfg = node().get("depot") or {}
    words = (node().get("wording") or {}).get("depot") or {}
    sections = "".join('<section><h2>%s</h2><div class=rows data-group="%s"></div></section>' % (
        e(g.get("title", g["name"])), html.escape(g["name"], quote=True)) for g in cfg.get("groups") or [])
    body = """<div class=gateway><div class=on><b>%s</b><span id=partitions></span></div><div class=ip>%s</div></div>
<header>%s<div><h1>%s</h1><p><span>%s</span> &middot; <span id=scanned></span></p></div></header>
<main>%s</main>%s""" % (e(words.get("gateway", "Gateway")), e(cfg.get("server", "")), clock_mark(),
                        e(words.get("head", "Files")), e(words.get("sub", "")), sections, DEPOT_JS)
    return page("Depot", body, DEPOT_CSS)


# ------------------------------------------------------------------- classes --
# The class on now (docs/kiosk.md): pickSession is copied out of classes.js on every page drawn.
CLASSES_JS = ROOT / "site" / "assets" / "js" / "classes.js"


def pick_session_js():
    """pickSession, byte for byte from classes.js, minus its `export`."""
    src = CLASSES_JS.read_text(encoding="utf-8")
    m = re.search(r"^export (function pickSession\(.*?^\})$", src, re.S | re.M)
    if not m:
        raise ValueError("pickSession not found in %s" % CLASSES_JS)
    return m.group(1)


def class_config(now=None):
    """The classes panel's config as pickSession takes it; `classes: sample` in node.yml invents three."""
    if node().get("classes") == "sample":
        base = (now or datetime.datetime.now()).astimezone()

        def at(days, hour):
            d = (base + datetime.timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0)
            return d.isoformat()
        rows = [(1, 18, "Podcasting 101 (sample)", "Podcast Studio"),
                (3, 18, "Social Media Marketing 101 (sample)", "Video Studio"),
                (8, 10, "Digitizing Home Movies (sample)", "Digitization")]
        return {"leadMinutes": 90, "lateMinutes": 45, "sample": True,
                "sessions": [{"title": t, "room": r, "starts": at(d, h), "ends": at(d, h + 2),
                              "summary": "A made-up class, so the screen has something to show."}
                             for d, h, t, r in rows]}
    panel = next((q for q in welcome().get("panels") or [] if isinstance(q.get("classes"), dict)), {})
    c = panel.get("classes") or {}
    keep = ("title", "room", "starts", "ends", "summary")
    return {"leadMinutes": c.get("leadMinutes", 90), "lateMinutes": c.get("lateMinutes", 45),
            "sessions": [{k: x[k] for k in keep if k in x}
                         for x in c.get("sessions") or [] if isinstance(x, dict) and not x.get("cancelled")]}


def class_words():
    w = (node().get("wording") or {}).get("classes") or {}
    return {"soon": w.get("soon", "Starting soon"), "now": w.get("now", "Happening now"),
            "starts": w.get("starts", "Starts"), "until": w.get("until", "Until"),
            "join": w.get("join", "Join until"), "next": w.get("next", "Next class"),
            "head": w.get("head", "Classes"), "none": w.get("none", "No classes on the calendar yet."),
            "sample": w.get("sample", "Sample classes"),
            "hint_wall": w.get("hint_wall", "Check in with the code above.")}


# The clock every class view shares; `?at=<ISO time>` pretends it is then.
CLASS_JS = """<script>
(function () {
  var C = @CONFIG@, W = @WORDS@;
  @PICK@
  var at = Date.parse(new URLSearchParams(location.search).get('at') || ''), skew = isNaN(at) ? 0 : at - Date.now();
  function now() { return Date.now() + skew; }
  function time(ms) { return new Date(ms).toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'}); }
  function day(ms) { return new Date(ms).toLocaleDateString([], {weekday: 'short', month: 'short', day: 'numeric'}); }
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls;
    if (text != null) n.textContent = text; return n; }
  function upcoming(n) {
    var t = now();
    return (C.sessions || []).map(function (s) {
      return {title: s.title, room: s.room, summary: s.summary, starts: Date.parse(s.starts), ends: Date.parse(s.ends)};
    }).filter(function (s) { return s.starts > t; })
      .sort(function (a, b) { return a.starts - b.starts; }).slice(0, n);
  }
  // The takeover card: what is on, where, and until when. Late also says how
  // long there is to walk in.
  function card(box, s, hint) {
    box.textContent = '';
    box.appendChild(el('p', 'kicker', s.phase === 'soon' ? W.soon : W.now));
    box.appendChild(el('h2', 'title', s.title));
    if (s.room) box.appendChild(el('p', 'room', s.room));
    box.appendChild(el('p', 'when', s.phase === 'soon' ? W.starts + ' ' + time(s.starts) : W.until + ' ' + time(s.ends)));
    if (s.phase === 'late') {
      var j = el('p', 'join'); j.appendChild(el('span', 'pill solid', W.join + ' ' + time(s.starts + (C.lateMinutes == null ? 45 : C.lateMinutes) * 60000)));
      box.appendChild(j);
      if (hint) box.appendChild(el('p', 'hint', hint));
    }
  }
  window.FCPMClass = {config: C, words: W, now: now, time: time, day: day, el: el, card: card, upcoming: upcoming,
                      pick: function () { return pickSession(C, now()); }};
})();
</script>"""

CLASS_CSS = """
.class .kicker { margin:0; font-size:1.7vh; letter-spacing:.14em; text-transform:uppercase; font-weight:700; color:var(--signal); }
.class .title { margin:1vh 0 0; font-size:5vh; line-height:1.05; font-weight:750; letter-spacing:-.01em; }
.class .room { margin:1.2vh 0 0; font-size:2.4vh; font-weight:600; }
.class .when { margin:.6vh 0 0; font-size:2.4vh; color:var(--soft); font-variant-numeric:tabular-nums; }
.class .join { margin:1.8vh 0 0; }
.class .hint { margin:1.2vh 0 0; font-size:1.8vh; color:var(--dim); }
.class .pill { font-size:1.6vh; font-weight:650; padding:.4vh 1.2vh; border-radius:99px;
  border:.25vh solid var(--signal); font-variant-numeric:tabular-nums; white-space:nowrap; }
.class .pill.solid { background:var(--signal); color:var(--ink); }
"""


def class_js():
    return (CLASS_JS.replace("@CONFIG@", json.dumps(class_config()).replace("</", "<\\/"))
            .replace("@WORDS@", json.dumps(class_words()))
            .replace("@PICK@", pick_session_js()))


CLASSES_CSS = """
html, body { height:100%; overflow:hidden; }
main { padding:6vh 7vw; }
h1 { margin:0 0 5vh; font-size:3vh; letter-spacing:.14em; text-transform:uppercase; color:var(--signal); font-weight:700; }
ol { list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:5.5vh; }
.when { display:block; font-size:2.7vh; font-weight:650; color:var(--signal); font-variant-numeric:tabular-nums; }
.what { display:block; margin-top:.8vh; font-size:4.6vh; font-weight:750; line-height:1.1; }
.room { display:block; margin-top:.8vh; font-size:2.9vh; font-weight:600; }
li p { margin:.8vh 0 0; font-size:2.5vh; color:var(--soft); line-height:1.3; }
.empty { font-size:3.6vh; color:var(--soft); }
.flag { margin:5vh 0 0; font-size:2.2vh; letter-spacing:.1em; text-transform:uppercase; color:var(--dim); }
"""

CLASSES_LIST_JS = """<script>
(function () {
  var K = window.FCPMClass, box = document.getElementById('upcoming');
  function draw() {
    var list = K.upcoming(5); box.textContent = '';
    if (!list.length) { box.appendChild(K.el('p', 'empty', K.words.none)); return; }
    var ol = K.el('ol');
    list.forEach(function (s) {
      // A line of text per class, never a calendar leaf (Autumn: "calendar-
      // powered but not displaying like a calendar").
      var li = K.el('li');
      li.appendChild(K.el('span', 'when', K.day(s.starts) + '  \\u00b7  ' + K.time(s.starts) + '\\u2013' + K.time(s.ends)));
      li.appendChild(K.el('span', 'what', s.title));
      if (s.room) li.appendChild(K.el('span', 'room', s.room));
      if (s.summary) li.appendChild(K.el('p', null, s.summary));
      ol.appendChild(li);
    });
    box.appendChild(ol);
  }
  draw(); setInterval(draw, 60000);
})();
</script>"""


def classes_page():
    """Upcoming classes, as a list and never as a calendar grid."""
    w, cfg = class_words(), class_config()
    body = '<main><h1>%s</h1><div id=upcoming></div>%s</main>%s%s' % (
        e(w["head"]), '<p class=flag>%s</p>' % e(w["sample"]) if cfg.get("sample") else "",
        class_js(), CLASSES_LIST_JS)
    return page(w["head"], body, CLASSES_CSS)


# The wall's Files: a module like Classes, the partitions down the page with free space and a bar.
DRIVE_CSS = """
html, body { height:100%; overflow:hidden; }
main { padding:6vh 7vw; }
h1 { margin:0; font-size:3vh; letter-spacing:.14em; text-transform:uppercase; color:var(--signal); font-weight:700; }
.lede { margin:1.4vh 0 4vh; font-size:2.6vh; color:var(--soft); }
h2 { margin:3.4vh 0 1.6vh; font-size:2.1vh; letter-spacing:.12em; text-transform:uppercase; color:var(--dim); font-weight:650; }
ul { list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:2.6vh; }
.row { display:flex; align-items:baseline; gap:2vw; }
.row b { font-size:3.6vh; font-weight:700; }
.row span { font-size:2.3vh; color:var(--dim); }
.row em { margin-left:auto; font-style:normal; font-size:2.6vh; font-weight:650; font-variant-numeric:tabular-nums; }
.bar { height:.7vh; background:var(--slate); margin-top:1vh; }
.bar i { display:block; height:100%; background:var(--signal); }
.gone { font-size:2.3vh; color:var(--signal); }
"""

DRIVE_JS = """<script>
(function () {
  var T = @TITLES@, W = @WORDS@, box = document.getElementById('drive'), lede = document.getElementById('lede');
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls;
    if (text != null) n.textContent = text; return n; }
  function size(b) {
    var u = ['B', 'KB', 'MB', 'GB', 'TB'], i = 0;
    while (b >= 1000 && i < u.length - 1) { b /= 1000; i++; }
    return (i ? b.toFixed(b < 10 ? 1 : 0) : b) + '\\u00a0' + u[i];
  }
  function draw(d) {
    lede.textContent = W.sub + '  \\u00b7  ' + d.shares.length + ' ' + W.partitions;
    box.textContent = ''; var group = null, ul = null;
    d.shares.forEach(function (s) {
      if (s.group !== group) {
        group = s.group; box.appendChild(el('h2', null, T[group] || group));
        ul = el('ul'); box.appendChild(ul);
      }
      var li = el('li'), row = el('div', 'row');
      row.appendChild(el('b', null, s.label));
      if (s.error) { row.appendChild(el('span', 'gone', W.gone)); li.appendChild(row); ul.appendChild(li); return; }
      if (s.items.length) row.appendChild(el('span', null, s.items.length + (s.items.length === 1 ? W.file : W.files)));
      row.appendChild(el('em', null, size(s.free) + ' ' + W.free));
      var bar = el('div', 'bar'), i = el('i');
      i.style.width = (100 * (1 - s.free / s.total)).toFixed(1) + '%';
      bar.appendChild(i); li.appendChild(row); li.appendChild(bar); ul.appendChild(li);
    });
  }
  fetch('/depot/now').then(function (r) { return r.json(); }).then(draw).catch(function () {});
})();
</script>"""


def drive_page():
    cfg = node().get("depot") or {}
    words = (node().get("wording") or {}).get("depot") or {}
    titles = {g["name"]: g.get("title", g["name"]) for g in cfg.get("groups") or []}
    w = {"sub": words.get("sub", ""), "partitions": words.get("partitions", "partitions"),
         "free": words.get("free", "free"), "file": words.get("file", " file"),
         "files": words.get("files", " files"), "gone": words.get("gone", "Cannot reach it")}
    body = "<main><h1>%s</h1><p class=lede id=lede></p><div id=drive></div></main>%s" % (
        e(words.get("head", "Files")),
        DRIVE_JS.replace("@TITLES@", json.dumps(titles)).replace("@WORDS@", json.dumps(w)))
    return page(words.get("head", "Files"), body, DRIVE_CSS)


# ---------------------------------------------------------------- class mode --
# CLASS MODE (roller-tv/README.md). md_html knows headings, lists, paragraphs, bold.
def md_html(text):
    out, para, lst = [], [], None

    def inline(t):
        t = html.escape(t)
        return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)

    def flush():
        nonlocal para, lst
        if para:
            out.append("<p>%s</p>" % inline(" ".join(para)))
            para = []
        if lst:
            out.append("<%s>%s</%s>" % (lst[0], "".join("<li>%s</li>" % inline(i) for i in lst[1]), lst[0]))
            lst = None
    for line in text.splitlines():
        m = re.match(r"(#{1,3})\s+(.*)", line)
        item = re.match(r"\s*(?:([-*])|\d+[.)])\s+(.*)", line)
        if m:
            flush()
            out.append("<h%d>%s</h%d>" % (len(m.group(1)), inline(m.group(2)), len(m.group(1))))
        elif item:
            kind = "ul" if item.group(1) else "ol"
            if para or (lst and lst[0] != kind):
                flush()
            lst = lst or (kind, [])
            lst[1].append(item.group(2))
        elif not line.strip():
            flush()
        else:
            if lst:
                flush()
            para.append(line.strip())
    flush()
    return "\n".join(out)


def class_folder(path):
    """A class folder, read: its card and its sections, by kind."""
    root = ROOT / path
    card = load(root / "class.yml")
    kinds = []
    for d in sorted(q for q in root.iterdir() if q.is_dir()):
        secs = []
        for f in sorted(q for q in d.iterdir() if q.suffix.lower() in (".md", ".txt")):
            m = re.match(r"(\d+)\s*[-.]?\s*(.*)", f.stem)
            text = f.read_text(encoding="utf-8")
            secs.append({"num": str(int(m.group(1))) if m else "", "title": (m.group(2) if m else f.stem) or f.stem,
                         "html": md_html(text) if f.suffix.lower() == ".md" else
                         "".join("<p>%s</p>" % html.escape(b.strip()) for b in text.split("\n\n") if b.strip())})
        if secs:
            kinds.append({"kind": d.name, "sections": secs})
    return card, kinds


CLASSMODE_CSS = """html, body { height:100%; overflow:hidden; }
/* The frame (header, footer) is the lighter slate. The content is the dark
   slate, or white (?light), and the tabs at rest are the dark slate too.
   Yellow is only the mark and the tab that is up. */
body { display:grid; grid-template-rows:25vh 1fr auto; grid-template-columns:minmax(0, 1fr); user-select:none;
  background:var(--ink); }
body.light { background:#fff; }
/* Two whites for the dark, as the ink and slate are for the light: the bright
   one says "now", the dim one "before" and "the time". */
body { --now:var(--paper); --then:#7d848d; --yet:transparent; }
body.light { --now:var(--ink); --then:var(--slate); --yet:transparent; }
.top { position:relative; z-index:2; pointer-events:none; }
.top a, .top button { pointer-events:auto; }
.head { height:100%; box-sizing:border-box; background:var(--slate); display:flex; align-items:flex-start; gap:6vw;
  clip-path:polygon(0 0, 100% 0, 100% calc(100% - 14.05vw), 0 100%); padding:3.4vh 7vw 0; }
.head .mark { flex:none; width:14vh; height:14vh; padding:.9vh; box-sizing:border-box; }
.head .mark img { display:block; width:100%; height:100%; }
.head .mark .ticks { display:none; }
.head h1 { margin:.6vh 0 0; font-size:4.2vh; line-height:1.05; font-weight:750; letter-spacing:-.01em; }
/* On the slant, above the edge: who is presenting at the left, in a serif so
   the name reads apart from everything else; the class's hours at the right. */
.who, .hours { position:absolute; bottom:1.4vh; rotate:-8deg; margin:0; white-space:nowrap; }
.who { left:7vw; transform-origin:0 100%; font:600 2.5vh/1 Georgia, "Times New Roman", serif;
  color:var(--paper); }
.hours { right:5vw; bottom:calc(13.35vw + 1.2vh); transform-origin:100% 100%; font-size:2vh; color:var(--soft);
  font-variant-numeric:tabular-nums; }
/* Under the edge at the right, tucked toward the corner: a pill for each hour
   of the class, an overline for the time. The hour we are in is lit; the ones
   before it stay lit, dimmer; hours not yet reached are not drawn at all
   (their places are kept); outside the class's hours nothing is bright, so
   the floor is visibly given back. Fixed pills, anchored at the right: a
   longer class reaches further toward the middle, not off the screen. The
   time under it is a convenience: small, dim, for the edge of the eye. */
.hourbar { position:absolute; right:5vw; top:calc(100% - 13.35vw + .9vh); transform-origin:100% 0; rotate:-8deg;
  display:flex; gap:.5vw; }
.hourbar i { width:3.6vw; height:.7vh; border-radius:99px; background:var(--yet); }
.hourbar i.then { background:var(--then); }
.hourbar i.on { background:var(--now); }
.now { position:absolute; right:5vw; top:calc(100% - 13.35vw + 2.4vh); transform-origin:100% 0; rotate:-8deg;
  font-size:1.8vh; font-weight:400; color:var(--then); font-variant-numeric:tabular-nums; white-space:nowrap; }

/* The content runs under the overhang if it has to scroll: its top reaches up
   behind the header's slant, which hides its top-left corner, and its
   scrollbar starts at the slant. */
main { position:relative; z-index:1; margin-top:-14.05vw; padding:calc(14.05vw + 4vh) 7vw 4vh; overflow-y:auto;
  color:var(--paper); }
body.light main { color:var(--ink); }
main article[hidden] { display:none; }
main h1 { margin:0 0 2.4vh; font-size:4.6vh; line-height:1.1; }
main h2 { margin:3vh 0 1.4vh; font-size:3.4vh; }
main p, main li { font-size:2.8vh; line-height:1.4; }
main p { margin:0 0 1.8vh; }
main ul, main ol { margin:0 0 1.8vh; padding-left:1.4em; }
main li { margin:.6vh 0; }

/* The footer is the sections, as strips the full height of the footer, flush
   against each other, no gaps. Each strip is a tab turned -90 degrees (its
   name reads bottom to top), then skewed so its bottom pulls left: its top
   and bottom stay level with the screen, only its sides lean. The skew is
   the strip's alone (a pseudo-element behind the name); the name is turned
   the same 8 degrees, so it runs along the strip without being sheared. Up is signal; the one before it is signal at 30%%; the rest are
   the dark slate, told apart by a hairline (Autumn, 2026-09-26). */
footer { background:var(--slate); padding:0 6vw 0 5vw; display:flex; align-items:stretch; gap:5vw; overflow:hidden; }
/* The footer's own corner: CLASS, as the wall's bar says FCPM, over four
   round keys. Dark and Light are two keys, not a toggle, and the arrows stop
   at the ends: pressing anything again, or fast, cannot make the screen
   flicker (Autumn, 2026-09-26). */
.keys { flex:none; align-self:center; display:flex; flex-direction:column; align-items:center; gap:1.4vh; padding:2vh 0; }
.keys b { font-size:1.8vh; font-weight:750; letter-spacing:.14em; text-transform:uppercase; color:var(--paper); }
.keys div { display:grid; grid-template-columns:repeat(2, 4.6vh); gap:1.1vh; }
/* A key's face is the slate, its underside the ink: raised, not a hole. The
   Light key always wears light mode's colours, so it shows what it gives
   before it is pressed. Pressed, a key sits down on its underside. */
.keys button { width:4.6vh; height:4.6vh; padding:0; border:0; border-radius:50%; cursor:pointer;
  display:flex; align-items:center; justify-content:center; background:var(--slate); color:var(--soft);
  box-shadow:inset 0 0 0 1px var(--rule), 0 .45vh 0 var(--ink); transition:transform .08s, box-shadow .08s; }
.keys #light { background:#fff; color:var(--ink); box-shadow:inset 0 0 0 1px #d5d9de, 0 .45vh 0 #aeb4bb; }
.keys button:active, .keys button[aria-pressed=true] { transform:translateY(.35vh);
  box-shadow:inset 0 0 0 1px var(--rule), 0 .1vh 0 var(--ink); }
.keys #light:active, .keys #light[aria-pressed=true] { box-shadow:inset 0 0 0 1px #d5d9de, 0 .1vh 0 #aeb4bb; }
.keys #dark[aria-pressed=true] { color:var(--paper); }
.keys button:disabled { opacity:.35; cursor:default; }
/* In light mode the footer and the arrow keys take the two lights, so the
   Dark key (always dark) and the Light key (always white) each stand out
   against it: a key wears the mode it gives. */
body.light footer { background:#e9ecef; }
body.light .keys b { color:var(--ink); }
body.light .keys button { background:#f6f7f8; color:#6b737c; box-shadow:inset 0 0 0 1px #d5d9de, 0 .45vh 0 #bcc2c9; }
body.light .keys button:active { box-shadow:inset 0 0 0 1px #d5d9de, 0 .1vh 0 #bcc2c9; }
body.light .keys #dark { background:var(--slate); color:var(--soft); box-shadow:inset 0 0 0 1px var(--rule), 0 .45vh 0 var(--ink); }
body.light .keys #dark:active { box-shadow:inset 0 0 0 1px var(--rule), 0 .1vh 0 var(--ink); }
body.light .keys #light { background:#fff; color:var(--ink); }
/* The section strips in light mode: at rest they are the content's white,
   as at night they are the content's dark; every name is ink, whatever its
   strip's colour (Autumn, 2026-09-26). */
body.light .tabs button, body.light .tabs button.recent { color:var(--ink); }
body.light .tabs button:not([aria-current=true]):not(.recent)::before { background:#fff; box-shadow:inset 1px 0 0 #d5d9de; }
.keys svg { width:55%; height:55%; }
.tabs { display:flex; align-items:stretch; }
.tabs button { position:relative; isolation:isolate; writing-mode:vertical-rl; rotate:180deg; margin:0;
  padding:2.2vh .6vh; border:0; background:transparent; cursor:pointer; font:inherit; font-size:1.6vh;
  font-weight:650; line-height:1.2; white-space:nowrap; color:var(--soft); }
.tabs button span { display:block; max-height:18vh; overflow:hidden; text-overflow:ellipsis; rotate:8deg; }
.tabs button::before { content:""; position:absolute; z-index:-1; inset:-1px 0; background:var(--ink);
  box-shadow:inset 1px 0 0 var(--rule); transform:skewX(-8deg); }
.tabs button.recent { color:var(--paper); }
.tabs button.recent::before { background:rgba(255,198,26,.3); }
.tabs button[aria-current=true] { color:var(--ink); }
.tabs button[aria-current=true]::before { background:var(--signal); box-shadow:none; }
"""

# THE KEYS: 1-9 pick the first nine pages, a-z the rest; the turn and the wall add space to hold.
KEYED_JS = """
  function keyed(ev) {
    var t = ev.target, k = ev.key || '';
    if (ev.ctrlKey || ev.altKey || ev.metaKey || ev.defaultPrevented || k.length !== 1) return -1;
    if (t && (t.isContentEditable || /^(input|textarea|select)$/i.test(t.tagName || ''))) return -1;
    k = k.toLowerCase();
    if (k >= '1' && k <= '9') return k.charCodeAt(0) - 49;
    if (k >= 'a' && k <= 'z') return 9 + k.charCodeAt(0) - 97;
    return -1;
  }"""

CLASSMODE_JS = """<script>
(function () {
  var tabs = document.querySelectorAll('.tabs button'), arts = document.querySelectorAll('main article'),
      now = document.getElementById('now'), bar = document.getElementById('hourbar'), cur = -1, recent = -1,
      H = @HOURS@, at = /[?&]at=(\\d\\d?):(\\d\\d)/.exec(location.search), skew = 0;
  if (at) { var t = new Date(); t.setHours(+at[1], +at[2], 0, 0); skew = t - Date.now(); }
  function clock() { return new Date(Date.now() + skew); }
  var dark = document.getElementById('dark'), light = document.getElementById('light'),
      prev = document.getElementById('prev'), next = document.getElementById('next'), stepped = 0;
  // Two keys, each only ever sets its own mode: a second press is nothing.
  function mode(lit) {
    document.body.classList.toggle('light', lit);
    dark.setAttribute('aria-pressed', !lit); light.setAttribute('aria-pressed', lit);
  }
  mode(/[?&]light\\b/.test(location.search));
  dark.addEventListener('click', function () { mode(false); });
  light.addEventListener('click', function () { mode(true); });
  function show(i) {
    if (i === cur) return;
    if (cur >= 0) recent = cur;
    cur = i;
    tabs.forEach(function (t, k) {
      t.setAttribute('aria-current', k === cur); t.classList.toggle('recent', k === recent);
    });
    arts.forEach(function (a, k) { a.hidden = k !== cur; });
    prev.disabled = cur <= 0; next.disabled = cur >= tabs.length - 1;
    try { history.replaceState(null, '', location.search + '#' + (cur + 1)); } catch (e) {}
  }
  tabs.forEach(function (t, k) { t.addEventListener('click', function () { show(k); }); });
@KEYED@
  document.addEventListener('keydown', function (ev) {
    var i = keyed(ev);
    if (i >= 0 && i < tabs.length) { ev.preventDefault(); show(i); }
  });
  // The arrows step one section, stop at the ends (no wrapping round), and
  // take at most one step per quarter second, however fast they are pressed.
  function step(d) {
    var t = Date.now(); if (t - stepped < 250) return; stepped = t;
    show(Math.max(0, Math.min(tabs.length - 1, cur + d)));
  }
  prev.addEventListener('click', function () { step(-1); });
  next.addEventListener('click', function () { step(1); });
  // One pill per hour of the class, from its start: lit while it is on, the
  // earlier ones dimmer; nothing bright before the start or after the end.
  function hours(d) {
    if (!H) return;
    var m = d.getHours() * 60 + d.getMinutes();
    Array.prototype.forEach.call(bar.children, function (p, k) {
      var from = H[0] + 60 * k, to = Math.min(H[1], from + 60);
      p.className = m >= to ? 'then' : m >= from && m < H[1] ? 'on' : '';
    });
  }
  function tick() {
    var d = clock(); now.textContent = d.toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'}); hours(d);
  }
  tick(); setInterval(tick, 5000);
  var h = parseInt(location.hash.slice(1), 10);
  show(h >= 1 && h <= tabs.length ? h - 1 : 0);
  document.addEventListener('contextmenu', function (ev) { ev.preventDefault(); });
})();
</script>"""


def class_hours(card):
    """(start, end) in minutes after midnight, from class.yml's starts/ends."""
    def mins(v):
        m = re.fullmatch(r"(\d{1,2}):(\d{2})", str(v or ""))
        return int(m.group(1)) * 60 + int(m.group(2)) if m else None
    a, b = mins(card.get("starts")), mins(card.get("ends"))
    return (a, b) if a is not None and b is not None and b > a else None


def hours_label(span):
    """6–8 PM: the minutes only when they are not :00, the half once."""
    def part(v, half):
        h, m = divmod(v, 60)
        return "%d%s%s" % ((h - 1) % 12 + 1, ":%02d" % m if m else "", " " + half if half else "")
    a, b = span
    ha, hb = ("AM" if a < 720 else "PM"), ("AM" if b < 720 else "PM")
    return "%s\u2013%s" % (part(a, ha if ha != hb else ""), part(b, hb))


def class_mode_page(path):
    card, kinds = class_folder(path)
    span = class_hours(card)
    kind = kinds[0] if kinds else {"kind": "", "sections": []}
    tabs = "".join('<button type=button><span>%s</span></button>' % e(x["title"]) for x in kind["sections"])
    arts = "".join("<article hidden>%s</article>" % x["html"] for x in kind["sections"])
    pills = "<i></i>" * (-(-(span[1] - span[0]) // 60)) if span else ""
    body = """<div class=top><header class=head>%s<div><h1>%s</h1></div></header>
<p class=who>%s</p><p class=hours>%s</p><div class=hourbar id=hourbar aria-hidden=true>%s</div>
<div class=now id=now aria-hidden=true></div></div>
<main>%s</main>
<footer><div class=keys><b>%s</b><div>
<button type=button id=dark aria-label="Dark" aria-pressed=true><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx=12 cy=12 r=8 fill=none stroke=currentColor stroke-width=2 /><path d="M12 4 A8 8 0 0 0 12 20 Z" fill=currentColor /></svg></button>
<button type=button id=light aria-label="Light" aria-pressed=false><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx=12 cy=12 r=4.5 fill=currentColor /><g stroke=currentColor stroke-width=2 stroke-linecap=round><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8" /></g></svg></button>
<button type=button id=prev aria-label="Previous section"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5 L8 12 L15 19" fill=none stroke=currentColor stroke-width=2.6 stroke-linecap=round stroke-linejoin=round /></svg></button>
<button type=button id=next aria-label="Next section"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5 L16 12 L9 19" fill=none stroke=currentColor stroke-width=2.6 stroke-linecap=round stroke-linejoin=round /></svg></button>
</div></div><nav class=tabs aria-label="%s">%s</nav></footer>%s""" % (
        checkin_mark(inline=True), e(card.get("title")), e(card.get("presenter")),
        e(hours_label(span) if span else card.get("hours")), pills, arts,
        e(card.get("label", "Class")), html.escape(kind["kind"], quote=True), tabs, CLASSMODE_JS.replace("@KEYED@", KEYED_JS).replace("@HOURS@", json.dumps(list(span) if span else None)))
    return page(card.get("title", "Class"), body, CLASSMODE_CSS.replace("%%", "%")).replace(POLL, "")


# ---------------------------------------------------------------------- wall --
# THE WALL: nothing can reach this port, so pages for other screens are written to a share, fetching nothing.
WALL_PAGES = {
    "kiosk": (lambda: kiosk_page(wall=True, map_only=True), "/kiosk/now", kiosk_now),
    "depot": (depot_page, "/depot/now", depot_now),
    "drive": (lambda: drive_page(), "/depot/now", depot_now),
    "classes": (classes_page, None, None),
}

WALL_SHIM = """<script>
(function () {
  var snap = %s, real = window.fetch;
  window.fetch = function (url) {
    if (Object.prototype.hasOwnProperty.call(snap, url))
      return Promise.resolve(new Response(JSON.stringify(snap[url]),
        {headers: {'Content-Type': 'application/json'}}));
    return real ? real.apply(this, arguments) : Promise.reject(new Error('offline'));
  };
})();
</script>"""

WALL_CSS = """html, body { height:100%; overflow:hidden; }
body { display:grid; grid-template-rows:auto 1fr auto; user-select:none; }

/* The superheader: check-in with the colours inverted. A plane of signal at
   the brand's tilt, cropped off left, right and top, so its one edge is the
   divider at the bottom, rising to the right: -8deg, counterclockwise
   (brand/README.md, "The tilt"). 14.05vw is the rise, tan 8deg of the width. */
.top { position:relative; }
.super { background:var(--signal); color:var(--ink); display:flex; align-items:center; gap:6vw;
  clip-path:polygon(0 0, 100% 0, 100% calc(100% - 14.05vw), 0 100%);
  padding:4.5vh 7vw calc(3vh + 14.05vw); }
/* One shape: the code is the black tilted square, straight on the field. The
   field is the light a phone needs around it. */
.super .mark { flex:none; width:21vh; height:21vh; padding:0; background:transparent; }
.super .mark img { display:block; width:100%; height:100%; }
.super .mark .ticks { display:none; }
.super h1 { margin:0; font-size:6vh; line-height:1; font-weight:750; letter-spacing:-.01em; }
.super .sub { margin:1.4vh 0 0; font-size:2.6vh; line-height:1.25; white-space:pre-line; font-weight:600;
  color:rgba(18,20,23,.7); }

/* The turn: a track under the edge at the right, parallel to it, a fifth of
   the width projected (20.2vw along the tilt). The brighter slate, so its whole
   length reads before the red fills it from the right; the knob is the record
   button, a red dot in a half-clear ring of the same red. Thin while it runs;
   held, it thickens and turns signal, so the two never look alike. */
.timer { position:absolute; right:0; bottom:calc(14.05vw - 3vh); width:20.2vw; height:.4vh;
  background:var(--rule); border-radius:.45vh 0 0 .45vh; transform-origin:100% 50%; rotate:-8deg;
  transition:height .3s; }
.timer i { position:absolute; top:0; bottom:0; right:0; left:100%; background:var(--record);
  border-radius:.45vh 0 0 .45vh; transition:background-color .3s; }
.timer.held { height:.9vh; }
.timer.held i { background:var(--signal); }
.timer b { position:absolute; top:50%; left:0; width:2.4vh; height:2.4vh; border-radius:50%;
  background:var(--record); box-shadow:0 0 0 .9vh rgba(217,58,38,.5); opacity:0; translate:-50% -50%; }
.timer.off { display:none; }

.stage { position:relative; overflow:hidden; }
.stage iframe { position:absolute; inset:0; width:100%; height:100%; border:0; background:var(--ink);
  opacity:0; transition:opacity .6s; }
.stage iframe.shown { opacity:1; }
.stage.taken iframe { visibility:hidden; }
.takeover { position:absolute; inset:0; padding:5vh 7vw 4vh; background:var(--ink); }
.takeover .title { font-size:6.5vh; }
.takeover .room, .takeover .when { font-size:3vh; }

/* The bar: small, because this screen gets a pointer at most. */
.bar { background:var(--slate); padding:1.1vh 4vw 1.3vh; }
nav { display:flex; align-items:center; gap:1.2vw; }
.showing { margin:0 auto 0 0; font-size:1.3vh; letter-spacing:.1em; text-transform:uppercase; color:var(--dim); }
/* The brand, then what is up: FCPM STUDIO, FCPM FILES, FCPM CLASSES. */
.showing b, .showing span { font-size:1.8vh; font-weight:750; letter-spacing:.14em; }
.showing b { color:var(--paper); }
.showing span { margin-left:.5em; color:var(--signal); }
nav button { padding:.5vh 1.6vw; border:.2vh solid var(--rule); border-radius:99px; background:transparent;
  color:var(--soft); font:inherit; font-size:1.35vh; font-weight:650; cursor:pointer; }
nav button[aria-current=true] { background:var(--signal); border-color:var(--signal); color:var(--ink); }
/* Hold is a narrow pause button. Pressed, it is a countdown, a ring draining
   around the seconds left; pressed again, it keeps the wall paused, the ring
   full, and shows play: the only thing left to do. See press() below. */
nav #hold { flex:none; width:3.8vh; height:3.8vh; padding:0; border:0; border-radius:50%; }
nav #hold svg { display:block; width:100%; height:100%; }
#hold .track { fill:none; stroke:var(--rule); stroke-width:2.4; }
#hold .left { fill:none; stroke:var(--signal); stroke-width:2.4; stroke-dasharray:100.53; stroke-dashoffset:100.53; }
#hold .pause { fill:var(--soft); }
#hold .secs { fill:var(--signal); font:700 12px system-ui, sans-serif; }
#hold .play { fill:var(--signal); }
#hold:not([data-state=run]) .pause, #hold:not([data-state=count]) .secs,
#hold:not([data-state=pinned]) .play { display:none; }
nav.taken button[data-m], nav.taken #hold { display:none; }"""

WALL_JS = """<script>
(function () {
  var M = @MODS@, EVERY = @EVERY@, RELOAD = @RELOAD@, HOLD_FOR = 90, W = @WORDS@, pinned = false,
      K = window.FCPMClass, qs = location.search, born = Date.now(),
      stage = document.getElementById('stage'), card = document.getElementById('class'),
      nav = document.querySelector('nav'),
      hold = document.getElementById('hold'), ring = hold.querySelector('.left'), secs = hold.querySelector('.secs'),
      showing = document.getElementById('showing'),
      timer = document.getElementById('timer'), fill = timer.querySelector('i'), knob = timer.querySelector('b'),
      buttons = document.querySelectorAll('nav button[data-m]'),
      still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches,
      EXIT = still ? 0 : 1100, GAP = 500, FILL = Math.max(1000, EVERY * 1000 - EXIT - GAP),
      cur = 0, held = 0, taken = false, t0 = 0, stopped = 0, up = null, left = {};
  function find(name) { for (var i = 0; i < M.length; i++) if (M[i].name === name) return i; return 0; }
  // Away and straight back (Autumn, 2026-10-07): a module left less than
  // 2.5 s ago and shown again gets {type: 'fcpm:next'} once it has loaded,
  // a nudge to its next part. A page with parts of its own (the TI-89's
  // show: its next block) steps on; any other page never hears it.
  function show(i) {
    cur = (i + M.length) %% M.length;
    var m = M[cur], f = document.createElement('iframe'), now = Date.now();
    if (up && up !== m.name) left[up] = now;
    var nudge = up !== m.name && now - (left[m.name] || 0) < 2500;
    up = m.name;
    // The panel's own query (?screen=left) rides along, joined with '&' to a
    // url that has one already: '/ti-89/?show?screen=left' has no 'show'.
    var src = m.src || m.name + '.html';
    f.title = m.label; f.src = src + (qs && src.indexOf('?') >= 0 ? '&' + qs.slice(1) : qs);
    f.addEventListener('load', function () {
      f.classList.add('shown');
      try {                                           // the keys work with the page focused, too
        f.contentWindow.addEventListener('keydown', key);
        f.contentWindow.addEventListener('keyup', key);
      } catch (e) {}
      if (nudge) try { f.contentWindow.postMessage({type: 'fcpm:next'}, '*'); } catch (e) {}
      Array.prototype.forEach.call(stage.querySelectorAll('iframe'), function (o) {
        if (o !== f) setTimeout(function () { o.remove(); }, 700);
      });
    });
    stage.insertBefore(f, card);
    buttons.forEach(function (b) { b.setAttribute('aria-current', b.dataset.m === m.name); });
    showing.textContent = m.label;
    try { history.replaceState(null, '', qs + '#' + m.name); } catch (e) {}
    t0 = performance.now(); stopped = 0;
  }
  // The turn, drawn every frame. Stopped (held, or a class on), time stops
  // with it and picks up where it was.
  function frame(now) {
    var dim = window.FCPMDim && window.FCPMDim.isDim && window.FCPMDim.isDim();
    document.body.classList.toggle('stilled', !!dim);
    if (held || taken || dim) { if (!stopped) stopped = now; return requestAnimationFrame(frame); }
    if (stopped) { t0 += now - stopped; stopped = 0; }
    var t = now - t0;
    if (t < 0) {                                      // the gap after the take-off: empty
      fill.style.left = '100%%'; knob.style.opacity = 0;
    } else if (t < FILL) {                            // quick, then slow: ease-out
      var p = t / FILL, e = 1 - Math.pow(1 - p, 3);
      fill.style.left = (100 - 100 * e) + '%%'; knob.style.opacity = 0;
    } else if (t < FILL + EXIT) {                     // the knob, then the take-off
      var q = (t - FILL) / EXIT, pop = Math.min(1, q / .2),
          go = q < .2 ? 0 : Math.pow((q - .2) / .8, 2.4), x = 118 * go;
      knob.style.opacity = 1; knob.style.left = x + '%%';
      knob.style.transform = 'scale(' + (.3 + .7 * pop) + ')';
      fill.style.left = Math.min(100, x) + '%%';
    } else {
      knob.style.opacity = 0; fill.style.left = '100%%';
      // The shell reloads now and then, for a change in its modules or
      // classes, but only here, as a turn ends, and straight into the next
      // module: mid-turn, it restarted the timer on the module already up.
      if (!held && Date.now() - born > RELOAD * 1000) {
        try { history.replaceState(null, '', qs + '#' + M[(cur + 1) %% M.length].name); } catch (e) {}
        return location.reload();
      }
      show(cur + 1); t0 += GAP;                       // a breath before it creeps again
    }
    requestAnimationFrame(frame);
  }
  // One button, three steps, each drawn as what the next press does (Autumn,
  // 2026-09-26): running, a pause glyph; pressed, a countdown, the ring
  // draining around the seconds left; pressed again, held for good, and only
  // now a play glyph, which can mean nothing but "run again". A double-click
  // is just the first two steps. Each state is named for what it shows
  // ("Pause", "Keep paused", "Play"), so voice control says what it sees;
  // the name changes with the state, never with the ticking seconds.
  function label() {
    var state = !held ? 'run' : pinned ? 'pinned' : 'count',
        used = state === 'run' ? 1 : pinned ? 0 : Math.min(1, (Date.now() - held) / (HOLD_FOR * 1000));
    ring.style.strokeDashoffset = (100.53 * used).toFixed(2);
    secs.textContent = state === 'count' ? String(Math.max(0, Math.ceil(HOLD_FOR * (1 - used)))) : '';
    if (hold.dataset.state !== state) {
      hold.dataset.state = state;
      hold.setAttribute('aria-label', state === 'run' ? W.pause : state === 'count' ? W.keep : W.play);
    }
  }
  function setHold(on) {
    held = on ? Date.now() : 0; pinned = false; label();
    timer.classList.toggle('held', !!on);
    document.documentElement.classList.toggle('fcpm-awake', !!held || taken);
  }
  function press() {
    if (!held) return setHold(true);
    if (!pinned) { pinned = true; return label(); }
    setHold(false);
  }
  function classes() {
    var s = K.pick(), was = taken;
    taken = !!s;
    if (s) K.card(card, s, K.words.hint_wall);
    card.hidden = !taken; stage.classList.toggle('taken', taken); nav.classList.toggle('taken', taken);
    document.documentElement.classList.toggle('fcpm-awake', !!held || taken);
    timer.classList.toggle('off', taken);
    if (taken) showing.textContent = K.words.head;
    else if (was) show(cur);
  }
  buttons.forEach(function (b) { b.addEventListener('click', function () { show(find(b.dataset.m)); }); });
  hold.addEventListener('click', press);
  // The keys: a number or letter picks a module (KEYED_JS), and space keeps
  // what is showing for good, straight to the play glyph; space again lets
  // it turn. On a focused button too, so space never also clicks it.
@KEYED@
  function stay() {
    if (!held) setHold(true);
    if (!pinned) { pinned = true; return label(); }
    setHold(false);
  }
  function key(ev) {
    if (taken) return;
    if (ev.key === ' ' && !ev.ctrlKey && !ev.altKey && !ev.metaKey && !ev.defaultPrevented) {
      ev.preventDefault();
      if (ev.type === 'keydown' && !ev.repeat) stay();
      return;
    }
    if (ev.type !== 'keydown') return;
    var i = keyed(ev);
    if (i < 0 || i >= M.length) return;
    ev.preventDefault();
    if (i !== cur) show(i);
  }
  document.addEventListener('keydown', key);
  document.addEventListener('keyup', key);
  document.addEventListener('contextmenu', function (ev) { ev.preventDefault(); });
  setInterval(function () {
    if (held && !pinned && Date.now() - held >= HOLD_FOR * 1000) setHold(false);
    else if (held) label();
  }, 250);
  show(find(location.hash.slice(1)));
  classes(); setInterval(classes, 15000);
  requestAnimationFrame(frame);
})();
</script>"""


def wall_cfg():
    return node().get("wall") or {}


def wall_modules():
    return [m for m in wall_cfg().get("modules") or []
            if m.get("page") in WALL_PAGES and re.fullmatch(r"[a-z0-9-]+", str(m.get("name", "")))]


def wall_files():
    """Every file of the wall, by name: the shell, then one per module."""
    cfg = wall_cfg()
    mods = wall_modules()
    files = {}
    for m in mods:
        build, url, data = WALL_PAGES[m["page"]]
        shim = WALL_SHIM % json.dumps({url: data()}).replace("</", "<\\/") if url else ""
        files[m["name"] + ".html"] = build().replace(POLL, "").replace("</head>", shim + "</head>", 1)
    files["index.html"] = wall_shell(cfg, mods).replace(POLL, "")
    if cfg.get("class"):                       # class mode's demo: beside the wall, never in its turn
        files["class.html"] = class_mode_page(cfg["class"])
    return files


# THE TURN: the wall's shell on a panel here, over live pages (`url:`) or wall pages (`page:`).
def turn_modules():
    return [m for m in (node().get("turn") or {}).get("modules") or []
            if re.fullmatch(r"[a-z0-9-]+", str(m.get("name", "")))
            and (str(m.get("url", "")).startswith("/") or m.get("page") in WALL_PAGES)]


# The turn's head is our name in the wordmark's face; while dim, its pause shows pressed.
TURN_CSS = """%s
.super h1.name { font-family:"Source Serif 4", Georgia, serif; font-size:6vh; font-weight:780; letter-spacing:-.02em; }
.stilled .timer { height:.9vh; }
.stilled .timer i { background:var(--signal); }
.stilled #hold { background:var(--signal); }
.stilled #hold .pause { fill:var(--ink); }"""


def turn_font():
    """The wordmark's face (site/assets/fonts), inlined, read every time."""
    try:
        data = (ROOT / "site" / "assets" / "fonts" / "source-serif-4.woff2").read_bytes()
    except OSError:
        return ""
    return ('@font-face { font-family:"Source Serif 4"; font-weight:200 900; '
            'src:url(data:font/woff2;base64,%s) format("woff2"); }' % base64.b64encode(data).decode())


def turn_file(name):
    mods = turn_modules()
    if name == "index.html":
        cfg = node().get("turn") or {}
        shell = wall_shell(cfg, mods, head="<h1 class=name>%s</h1>" % e(cfg.get("name", BRANDING["names"]["name"])),
                           css=TURN_CSS % turn_font())
        i = shell.rfind("</body>")
        return shell[:i] + ASIDE_HTML + shell[i:]
    for m in mods:
        if name == m["name"] + ".html" and m.get("page") in WALL_PAGES:
            return WALL_PAGES[m["page"]][0]()
    return None


def wall_shell(cfg, mods, head=None, css=""):
    every, rotate = int(cfg.get("every", 60)), int(cfg.get("rotate", 45))
    ci = (node().get("wording") or {}).get("checkin") or {}
    ww = (node().get("wording") or {}).get("wall") or {}
    rail = "".join('<button type=button data-m="%s">%s</button>' % (
        html.escape(m["name"], quote=True), e(m.get("label", m["name"]))) for m in mods)
    if head is None:
        head = "%s<div><h1>%s</h1><p class=sub>%s</p></div>" % (
            checkin_mark(inline=True), e(ci.get("head")), e(ww.get("sub", ci.get("sub"))))
    body = """<div class=top><header class=super>%s</header>
<div class=timer id=timer aria-hidden=true><i></i><b></b></div></div>
<main class=stage id=stage><div class="class takeover" id=class hidden></div></main>
<footer class=bar>
  <nav aria-label="Wall"><p class=showing><b>%s</b><span id=showing></span></p>%s<button type=button id=hold aria-label="%s" data-state=run title="Pause for a minute and a half; press again to keep it paused"><svg viewBox="0 0 36 36" aria-hidden="true"><circle class=track cx=18 cy=18 r=16 /><circle class=left cx=18 cy=18 r=16 transform="rotate(-90 18 18)" /><g class=pause><rect x=12.5 y=11 width=3.6 height=14 /><rect x=19.9 y=11 width=3.6 height=14 /></g><text class=secs x=18 y=18.5 text-anchor=middle dominant-baseline=central></text><path class=play d="M14.5 11 L25.5 18 L14.5 25 Z" /></svg></button></nav>
</footer>
%s%s""" % (head,
           e(ww.get("brand", "FCPM")), rail, e(cfg.get("pause", "Pause")),
           class_js(),
           WALL_JS.replace("%%", "%").replace("@KEYED@", KEYED_JS).replace("@MODS@", json.dumps(
               [{"name": m["name"], "label": m.get("label", m["name"]), "src": m.get("url")} for m in mods]))
           .replace("@EVERY@", str(rotate)).replace("@RELOAD@", str(every * 10))
           .replace("@WORDS@", json.dumps({"pause": cfg.get("pause", "Pause"), "keep": cfg.get("keep", "Keep paused"),
                                    "play": cfg.get("play", "Play")})))
    return page("Studio wall", body, WALL_CSS + CLASS_CSS + css)


def wall_target():
    cfg, server = wall_cfg(), (node().get("depot") or {}).get("server")
    if not (cfg.get("share") and server):
        return None
    return pathlib.Path(share_root(server, cfg["share"])) / cfg.get("folder", ".wall")


def write_wall():
    """Write the wall to its share, each file whole, removing old ones; what went wrong, or None."""
    target = wall_target()
    if target is None:
        return "no wall share in node.yml"
    files = wall_files()
    target.mkdir(exist_ok=True)
    ctypes.windll.kernel32.SetFileAttributesW(str(target), 0x2)   # hidden, for Explorer
    for name, body in files.items():
        part = target / (name + ".part")
        part.write_bytes(body.encode("utf-8"))
        os.replace(part, target / name)
    for old in target.iterdir():
        if old.is_file() and old.name not in files:
            old.unlink()
    return None


def watch_wall():
    said = ...                                       # so the first outcome is logged too
    while True:
        try:
            err = write_wall()
        except Exception as exc:
            err = repr(exc)
        if err != said:                              # log changes, not every beat
            log("wall: " + (err or "writing to %s" % wall_target()))
            said = err
        time.sleep(int(wall_cfg().get("every", 60)))


# -------------------------------------------------------------------- server --
# ROOMS: a room's hallway door, a tablet in a holder, any shape (rooms/<room>.yml). It never dims:
# the tablet is put away when nobody is in. Who is hosting and what is in the room are the last
# host reply's (replies.py); hosts.yml and the classes say what is coming. docs/kiosk.md, Rooms.
COMPOSER = ROOT / "troves" / "scanner" / "composer"        # the bottle codec, when the scanner trove is checked out
COMPOSER_FILES = ("sign.mjs", "transfer.mjs", "carrier.mjs", "fountain.mjs", "anecdote.mjs")


def lan_module():
    """machines/lan.py, loaded without leaving a __pycache__ in machines/ (every folder there is a profile)."""
    spec = importlib.util.spec_from_file_location("lan", ROOT / "machines" / "lan.py")
    mod = importlib.util.module_from_spec(spec)
    was, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = was
    return mod


try:
    LAN = lan_module()
    NAMES = LAN.load()                                     # {name: (serves, gear)}, this machine's profile
except Exception as exc:                                   # no profile, or no PyYAML: every name is the board
    LAN, NAMES = None, {}
    print("door: no LAN names: %r" % exc, file=sys.stderr)


def static_sites():
    """The static job's sites (machines/static/sites.yml): nginx serves their names, never the door."""
    try:
        import yaml
        cfg = yaml.safe_load((ROOT / "machines" / "static" / "sites.yml").read_text(encoding="utf-8")) or {}
        return set(cfg.get("sites") or {})
    except Exception:
        return set()


STATIC_SITES = static_sites()


def lan_link(name):
    return "http://%s%s/" % (name, "" if FRONT == 80 else ":%d" % FRONT)


def lan_where(names):
    """{name: phrase} for each name: who holds it now, asked at once."""
    from concurrent.futures import ThreadPoolExecutor
    here = LAN.address()
    with ThreadPoolExecutor(8) as pool:
        got = dict(zip(names, pool.map(LAN.resolve, names)))
    return {n: "" if a == here else ("held by %s" % a if a else "nobody holds it") for n, a in got.items()}


def directory_page():
    """<hostname>.<domain>: this machine's names, its gear first, each a link one level deeper."""
    from concurrent.futures import ThreadPoolExecutor
    gear = [(n, g) for n, (s, g) in NAMES.items() if s == "gear"]
    with ThreadPoolExecutor(8) as pool:
        facts = list(pool.map(LAN.gear_facts, [g for _, g in gear]))
        seen = list(pool.map(LAN.presence, facts))
    rows = ['<li><a href="%s">%s</a> <span>%s</span></li>' % (
        html.escape(lan_link(n), quote=True), e(n), e(", ".join(x for x in (f.get("model"), w or "not seen") if x)))
        for (n, _), f, w in zip(gear, facts, seen)]
    shared = [n for n, (s, _) in NAMES.items() if s == "board" or s in STATIC_SITES]
    held = lan_where(shared)
    says = {"board": "the board", "site": "the public site, built here", "wix": "the Wix site, photocopied"}
    rows2 = ['<li><a href="%s">%s</a> <span>%s</span></li>' % (
        html.escape(lan_link(n), quote=True), e(n), e(", ".join(x for x in (says.get(NAMES[n][0], NAMES[n][0]), held[n]) if x)))
        for n in shared]
    own = next(n for n, (s, _) in NAMES.items() if s == "directory")
    body = """%s<main><h2>Gear</h2><ul>%s</ul><h2>Names</h2><ul>%s</ul></main>""" % (
        masthead(e(own)), "".join(rows), "".join(rows2))
    return shell(own, body, BOARD_CSS)


def gear_page(gear):
    """One piece of gear, under its own name: its facts as its trove has them, and where it is now."""
    name = next(n for n, (s, g) in NAMES.items() if g == gear)
    f = LAN.gear_facts(gear)
    where = LAN.presence(f)
    rows = [("Model", e(f.get("model"))), ("Serial", e(f.get("serial"))), ("Now", e(where or "not seen"))]
    if where and f.get("http") and f.get("mdns"):
        rows.append(("Its own page", '<a href="http://%s/">%s</a>' % (html.escape(f["mdns"], quote=True), e(f["mdns"]))))
    rows.append(("Facts", '<a href="%s">%s</a>' % (html.escape(f["repo"], quote=True), e(f["repo"].split("//", 1)[1]))))
    dl = "".join("<dt>%s</dt><dd>%s</dd>" % (k, v) for k, v in rows if v)
    body = """%s<main>%s<dl class=verbs>%s</dl>%s</main>""" % (
        masthead(e(name)), "<p>%s</p>" % e(f["about"]) if f.get("about") else "", dl,
        "<h2>instrument.yml</h2><pre class=facts>%s</pre>" % e(f["text"]) if f.get("text") else
        "<p class=dim>Its trove is not checked out here: <code>troves/%s</code></p>" % e(gear))
    return shell(name, body, BOARD_CSS + ".facts { white-space:pre-wrap; color:var(--dim); font-size:.8rem; }")


def shell(title, body, style=""):
    """A page that never dims: the brand and the reload on /revision, no awake windows."""
    return with_poll("""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title><style>%s
%s</style></head><body>%s</body></html>""" % (html.escape(title), BRAND, style, body))


def room_cfg(room):
    import replies
    return replies.rooms().get(room) if re.fullmatch(r"[a-z0-9-]{1,32}", room or "") else None


def room_classes(cfg, now, limit=3):
    """This room's next classes (site/_data/calendar.json, by the room's name), the one on now first."""
    want = str(cfg.get("classes") or "")
    out = []
    for c in class_config(now).get("sessions") or []:
        if want and c.get("room") != want:
            continue
        try:
            b = datetime.datetime.fromisoformat(c["starts"]).astimezone().replace(tzinfo=None)
            d = datetime.datetime.fromisoformat(c["ends"]).astimezone().replace(tzinfo=None)
        except (KeyError, TypeError, ValueError):
            continue
        if d < now:
            continue
        out.append({"title": c.get("title", ""), "when": "now" if b <= now else when(b, now), "on": b <= now})
    return sorted(out, key=lambda c: not c["on"])[:limit]


def room_now(room):
    """What the room's page polls: hosting as the last reply left it, who is on (hosts.yml), this room's classes, the gear."""
    import replies
    cfg = room_cfg(room)
    if not cfg:
        return None
    now = datetime.datetime.now()
    r = replies.room_now(room, cfg)
    r["on"] = on_now(now)
    r["classes"] = room_classes(cfg, now)
    return r


def room_page(room):
    import replies
    cfg = room_cfg(room)
    if not cfg:
        return None
    lit = {g["id"] for g in replies.room_now(room, cfg)["gear"] if g["lit"]}     # as the page's first poll will say
    gear = "".join('<li%s data-id="%s"><span class="mark%s"></span><b>%s</b><span>%s</span></li>' % (
        "" if g["id"] in lit else " class=unlit", e(g["id"]), "" if g["id"] in lit else " unlit",
        e(g.get("name", g["id"])) + (" ×%d" % g["count"] if g.get("count") else ""), e(g.get("say")))
        for g in cfg.get("gear") or [])
    body = """
<main class=room>
  <section class=who>
    <div class=lockup><span class=mark aria-hidden=true></span>%s</div>
    <h1>%s</h1>
    <p class=say>%s</p>
    <div class="host quiet" id=host><b class=label></b><span class=name>%s</span><p class=welcome></p></div>
  </section>
  <section class=what>
    <div class=code><canvas role=img aria-label="Code for %s"></canvas><div><b>%s</b><span class=hint>Point your camera at it</span></div></div>
    <div class=coming id=coming hidden><h2>Coming up</h2><ul></ul></div>
    <ul class=gear id=gear>%s</ul>
  </section>
</main>
<footer><span>%s</span><a href="/host/?room=%s">Staff</a></footer>
%s""" % (LOCKUP, e(cfg.get("title", room)), e(cfg.get("say")), e(cfg.get("quiet")), e(cfg.get("shown") or cfg.get("encodes")),
         e(cfg.get("shown") or cfg.get("encodes")), gear, e(((load(ROOT / "site" / "_config.yml").get("fcpm") or {}).get("address") or {}).get("street", "")),
         e(room), ROOM_JS % json.dumps({"room": room, "encodes": cfg.get("encodes") or "", "quiet": cfg.get("quiet") or "",
                                        "welcome": cfg.get("welcome") or ""}))
    return shell(cfg.get("title", room), body, ROOM_CSS)


ROOM_CSS = """
html, body { height:100%; overflow:hidden; }
body { display:flex; flex-direction:column; }
.room { flex:1; min-height:0; display:grid; grid-template-columns:1fr 1fr; }
@media (orientation: portrait) { .room { grid-template-columns:1fr; grid-template-rows:auto 1fr; } }
.who { background:var(--slate); padding:5vmin 6vmin; display:flex; flex-direction:column; justify-content:center; gap:2.6vmin; min-width:0; }
.lockup { display:flex; align-items:center; gap:1.6vmin; }
.lockup .mark { width:4.2vmin; height:4.2vmin; flex:none; }
.lockup .words { display:flex; flex-direction:column; line-height:1.05; font-size:2vmin; letter-spacing:.06em; text-transform:uppercase; }
.lockup .words b { font-weight:750; }
h1 { margin:0; font-size:min(9vmin, 7.4vw); line-height:.98; font-weight:750; letter-spacing:-.01em; }
.say { margin:0; font-size:min(3.3vmin, 3vw); line-height:1.3; font-weight:500; color:var(--soft); max-width:36ch; }
.host { margin-top:2vmin; }
.host .label { display:block; font-size:2.1vmin; letter-spacing:.12em; text-transform:uppercase; color:var(--signal); }
.host .label:empty { display:none; }
.host .name { display:block; font-size:min(7vmin, 6vw); font-weight:750; line-height:1.05; }
.host .welcome { margin:.9vmin 0 0; font-size:2.9vmin; line-height:1.25; }
.host .welcome:empty { display:none; }
.host.quiet .name { font-size:min(4.2vmin, 4vw); font-weight:600; color:var(--paper); }
.host.desk .label { color:var(--dim); }
.what { padding:4.5vmin 5vmin; display:grid; grid-template-rows:auto auto 1fr; gap:3.2vmin; min-height:0; min-width:0; overflow:hidden; }
.code { display:flex; align-items:center; gap:2.6vmin; min-width:0; }
.code canvas { width:28vmin; height:28vmin; flex:none; background:#fff; box-sizing:border-box; image-rendering:pixelated; image-rendering:crisp-edges; }
.code div { display:flex; flex-direction:column; gap:.8vmin; min-width:0; }
.code b { font-size:2.4vmin; letter-spacing:.02em; overflow-wrap:anywhere; }
.code .hint { font-size:2vmin; line-height:1.25; color:var(--soft); }
.coming h2 { margin:0 0 1vmin; font-size:1.9vmin; letter-spacing:.12em; text-transform:uppercase; color:var(--signal); }
.coming ul { list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:.6vmin; }
.coming li { font-size:2.7vmin; font-weight:600; }
.coming li span { color:var(--dim); font-weight:500; }
.coming li.on span { color:var(--signal); }
.coming[hidden] { display:none; }
.gear { list-style:none; margin:0; padding:0; display:grid; grid-template-columns:repeat(auto-fill, minmax(22vmin, 1fr));
  gap:1.8vmin 2.6vmin; align-content:start; min-width:0; }
.gear li { display:grid; grid-template-columns:2vmin 1fr; column-gap:1.5vmin; align-items:center; min-width:0; }
.gear .mark { width:2vmin; height:2vmin; }
.gear b { font-size:2.4vmin; font-weight:650; line-height:1.15; }
.gear li > span:last-child { grid-column:2; font-size:1.85vmin; line-height:1.25; color:var(--dim); }
.gear li.unlit b { color:var(--dim); }
.gear li.unlit .mark { opacity:.6; }
footer { flex:none; display:flex; justify-content:space-between; align-items:baseline; padding:1.5vmin 6vmin;
  background:var(--slate); font-size:1.7vmin; letter-spacing:.1em; text-transform:uppercase; color:var(--dim); }
footer a { text-decoration:none; opacity:.45; }
"""

ROOM_JS = """<script type=module>
import { encodeQR } from "/js/qr-encode.mjs";
var W = %s, QUIET = 4;
var canvas = document.querySelector('.code canvas'), host = document.getElementById('host'),
    coming = document.getElementById('coming'), gear = document.getElementById('gear');
function code() {
  if (!W.encodes) return;
  var qr = encodeQR(W.encodes, {ecLevel: 'M'}), box = canvas.getBoundingClientRect(),
      dpr = window.devicePixelRatio || 1, n = qr.size + 2 * QUIET,
      s = Math.max(1, Math.floor(Math.min(box.width, box.height) * dpr / n)), g = canvas.getContext('2d');
  canvas.width = canvas.height = n * s;
  g.fillStyle = '#fff'; g.fillRect(0, 0, canvas.width, canvas.height); g.fillStyle = '#000';
  for (var r = 0; r < qr.size; r++) for (var c = 0; c < qr.size; c++)
    if (qr.modules[r][c]) g.fillRect((c + QUIET) * s, (r + QUIET) * s, s, s);
}
function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls;
  if (text != null) n.textContent = text; return n; }
function paint(d) {
  var label = host.querySelector('.label'), name = host.querySelector('.name'), welcome = host.querySelector('.welcome');
  host.className = 'host';
  if (d.hosting) { label.textContent = 'Hosting'; name.textContent = d.host; welcome.textContent = W.welcome; }
  else if (d.on && d.on.now.length) { host.className += ' desk'; label.textContent = 'At the desk'; name.textContent = d.on.now.join(', '); welcome.textContent = ''; }
  else if (d.on && d.on.next) { host.className += ' quiet'; label.textContent = 'Next'; name.textContent = d.on.next.who + ' \\u00b7 ' + d.on.next.when; welcome.textContent = ''; }
  else { host.className += ' quiet'; label.textContent = ''; name.textContent = W.quiet; welcome.textContent = ''; }
  var list = coming.querySelector('ul'); list.textContent = '';
  (d.classes || []).forEach(function (c) {
    var li = el('li', c.on ? 'on' : '', c.title + ' '); li.appendChild(el('span', null, c.when)); list.appendChild(li);
  });
  coming.hidden = !(d.classes || []).length;
  (d.gear || []).forEach(function (g) {
    var li = gear.querySelector('[data-id="' + g.id + '"]'); if (!li) return;
    li.className = g.lit ? '' : 'unlit'; li.querySelector('.mark').className = 'mark' + (g.lit ? '' : ' unlit');
  });
}
function tick() {
  fetch('/room/' + W.room + '/now', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(paint).catch(function () {});
}
code(); addEventListener('resize', code);
tick(); setInterval(tick, 30000);
</script>"""


# THE HOST WIZARD: wizard:kiosk+host, on a staff phone on the LAN (host.js forms the reply and bottles it).
def host_page(room):
    import replies
    cfg = room_cfg(room)
    if not cfg:
        return None
    state = replies.room_now(room, cfg)
    lit = {g["id"] for g in state["gear"] if g["lit"]}
    crew = [first_name(p) for p in hosts()["people"]]
    gear = "".join('<label><input type=checkbox name=present value="%s"%s><span class=mark></span><span>%s</span></label>' % (
        e(g["id"]), " checked" if g["id"] in lit else "", e(g.get("name", g["id"]))) for g in cfg.get("gear") or [])
    body = """
<div class=host data-host>
  <form id=host-form onsubmit="return false">
    <h1>%s</h1>
    <p class=lede>Check in as the host, and say what is in the room. The code is your reply: show it to a
    camera, or set it down on this network.</p>
    <label class=field><span>Your name</span><input id=name type=text maxlength=40 autocomplete=name autocapitalize=words></label>
    <div class=picks id=picks></div>
    <div class=seg>
      <label><input type=radio name=hosting value=on checked><span>Hosting</span></label>
      <label><input type=radio name=hosting value=off><span>Left</span></label>
    </div>
    <label class=field><span>Until</span><input id=until type=time value="23:59"></label>
    <fieldset class=gear><legend>In the room</legend>%s</fieldset>
  </form>
  <div class=code><canvas role=img aria-label="Your reply, as a code; tap for a fresh one"></canvas><span id=read></span></div>
  <div class=bar><button id=drop type=button>Set it down here</button><span id=said></span></div>
</div>
<script type=application/json id=host-config>%s</script>
<script type=module src="/host/host.js?v=%s"></script>""" % (
        e(cfg.get("title", room)), gear,
        json.dumps({"room": room, "at": git("rev-parse", "--short", "HEAD") or "nogit", "crew": crew,
                    "composer": (COMPOSER / "transfer.mjs").is_file()}),
        e(git("rev-parse", "--short", "HEAD") or "0"))
    return shell("Host · %s" % cfg.get("title", room), body, HOST_CSS)


# THE ASK WIZARD and THE PUBLIC LOOP: wizard:model+ask on a phone (ask.js forms the reply and bottles it),
# and the screen that shows every answer back (loop.js). The answers and their bottles are made by
# machines/digitization/asks under the door's state; these pages only read them. See digitization/PROFILE.md.
SITE_JS = ROOT / "site" / "assets" / "js"
ASK_FILES = ("ask.js", "bottle.js", "sha256.mjs", "qr-encode.mjs", "qr-decode.mjs", "catch.mjs", "camera.mjs")


def asks_dir(name):
    import replies
    return replies.STATE / "asks" / name


def seats_called():
    """The advocate seats any helm holds (machines/*/seats.yml) that advocate.yml declares: each name, mission, cadence."""
    import replies
    held = set()
    for p in (ROOT / "machines").glob("*/seats.yml"):
        held |= set((replies.load_yaml(p) or {}).get("seats") or {})
    spec = replies.load_yaml(ROOT / "advocate.yml") if (ROOT / "advocate.yml").is_file() else {}
    return [{"name": a["name"], "mission": a.get("mission") or "", "cadence": a.get("cadence") or "weekly"}
            for a in spec.get("advocates") or [] if isinstance(a, dict) and a.get("name") in held]


def ask_page():
    import replies
    limit = int((replies.load_yaml(ROOT / "machines" / "production" / "shapes" / "ask.yml") or {}).get("limit") or 1500)
    body = """
<div class="host ask">
  <h1>Ask the model</h1>
  <p class=lede>Write one question. It becomes a code: show it to the camera and its answer comes back in the
  loop on the big screen, under this question's own number. Tick an earlier answer to quote it in.</p>
  <label class=field><span>Your question</span><textarea id=box rows=4 maxlength=%d></textarea></label>
  <details><summary>Your own instructions (if you like)</summary>
    <label class=field><textarea id=inst rows=2 maxlength=400 placeholder="Answer like a librarian."></textarea></label></details>
  <div class=bar><button id=pour type=button disabled>Make the code</button><span id=count></span>
    <button id=blank type=button class=quiet>Start over</button></div>
  <section id=outbox hidden>
    <p class=asked id=asked></p>
    <div class=code><canvas id=code role=img aria-label="Your question, as a code"></canvas><span id=read></span></div>
    <div class=bar><button id=drop type=button>Set it down here</button><span id=said></span></div>
  </section>
  <section id=seats-call class=seats hidden><h2>Call a seat</h2>
    <p class=lede>An advocate seat, run now. It works on its own branch here and its finished reply comes back in the
    loop under the call's number. Ticked answers go with it, quoted whole.</p>
    <label class=field><span>A note for it (if you like)</span><textarea id=seat-note rows=2 maxlength=400></textarea></label>
    <ol id=seats></ol></section>
  <section id=loop-catch hidden><h2>From the loop</h2>
    <div class=bar><button id=catch type=button>Catch from the loop</button><span id=caught></span></div>
    <ol id=catching class=catching></ol>
    <video id=eye hidden muted playsinline></video>
  </section>
  <section class=notebook><h2>Carried for others</h2><p id=carried-empty class=lede>Nothing yet. Everyone's answers in the loop are caught,
    so you can carry them to the people they answer.</p><ol id=carried></ol>
    <div class=code id=relay hidden><canvas id=relay-code role=img aria-label="A carried answer, as a code"></canvas><span id=relay-read></span>
      <div class=bar><button id=relay-stop type=button class=quiet>Done showing it</button></div></div></section>
  <section class=notebook><h2>Kept on this phone</h2><p id=notebook-empty class=lede>Nothing yet.</p>
    <ol id=notebook></ol><button id=forget type=button class=quiet>Forget them all</button></section>
</div>
<script type=application/json id=ask-config>%s</script>
<script type=module src="/ask/ask.js?v=%s"></script>""" % (
        limit, json.dumps({"at": git("rev-parse", "--short", "HEAD") or "nogit", "limit": limit, "lan": True,
                    "urgent": replies.URGENT, "seats": seats_called()}),
        e(git("rev-parse", "--short", "HEAD") or "0"))
    return shell("Ask the model", body, HOST_CSS + ASK_CSS)


ASK_CSS = """
.seats ol { list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:.6rem; }
.seats li { display:flex; justify-content:space-between; align-items:center; gap:1rem; border-top:1px solid var(--rule); padding-top:.5rem; }
.seats li p { margin:0; } .seats li .meta { font-size:.75rem; color:var(--soft); display:block; }
textarea { font:inherit; font-size:1.1rem; padding:.55rem .7rem; border-radius:.6rem; border:1px solid var(--rule);
  background:var(--slate); color:var(--paper); resize:vertical; }
details summary { color:var(--soft); font-size:.9rem; cursor:pointer; }
.bar button.quiet, .notebook button.quiet { background:none; border:1px solid var(--rule); color:var(--soft); font-weight:500; }
#count { font-variant-numeric:tabular-nums; font-size:.8rem; color:var(--dim); }
#count.over { color:var(--signal); }
#eye { width:100%; border-radius:.6rem; background:#000; }
.notebook .acts { display:flex; flex-wrap:wrap; gap:.5rem; align-items:center; margin-top:.45rem; }
.notebook .acts button { font:inherit; font-size:.85rem; padding:.35rem .8rem; border-radius:99px; cursor:pointer; }
.notebook li.showing { border-top-color:var(--signal); }
#catching { list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:.35rem; }
#catching li { position:relative; display:flex; justify-content:space-between; gap:1rem; padding:.45rem .7rem; overflow:hidden; }
#catching .bar { position:absolute; left:0; bottom:0; height:3px; width:calc(var(--p) * 100%); background:var(--signal); }
#catching .how { font-variant-numeric:tabular-nums; }
#catching li.mine { font-weight:700; } #catching li.passing { opacity:.55; }
#catching li { background:var(--slate); }
.asked { margin:0; font-size:1.05rem; }
.notebook h2 { font-size:.75rem; letter-spacing:.1em; text-transform:uppercase; color:var(--dim); margin:1rem 0 .4rem; }
.notebook ol { list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:.8rem; }
.notebook li { border-top:1px solid var(--rule); padding-top:.6rem; }
.notebook .q { margin:0; font-weight:650; } .notebook .a { margin:.3rem 0; color:var(--soft); white-space:pre-wrap; }
.notebook .meta { font-size:.75rem; color:var(--dim); display:block; }
.notebook label { display:inline-flex; gap:.4rem; align-items:center; font-size:.85rem; margin-top:.3rem; }
"""


def loop_now():
    """What the loop shows now: the index bottle and each answer's, as asks made them."""
    try:
        idx = json.loads((asks_dir("bottles") / "index.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"index": None, "bottles": []}
    bottles = []
    for row in idx.get("index", {}).get("answers", []):
        try:
            b = json.loads((asks_dir("bottles") / ("%s.json" % row["in_reply_to"])).read_text(encoding="utf-8"))
            bottles.append({k: b.get(k) for k in ("in_reply_to", "label", "id", "K", "frames", "answered")})
        except (OSError, ValueError, KeyError):
            continue
    return {"now": idx.get("index", {}).get("now"),
            "index": {"id": idx.get("id"), "K": idx.get("K"), "frames": idx.get("frames"), "at": idx.get("index", {}).get("at"),
                      "answers": len(bottles)}, "bottles": bottles}


def loop_head():
    """Just which index is up and the latest takeover: what the loop's screen asks every few seconds."""
    try:
        idx = json.loads((asks_dir("bottles") / "index.json").read_text(encoding="utf-8"))
        return {"id": idx.get("id"), "now": idx.get("index", {}).get("now")}
    except (OSError, ValueError):
        return {"id": None, "now": None}


def loop_page():
    body = """<main class=loop><div class=frame id=tiles><canvas class=code role=img aria-label="The answers, as codes"></canvas></div>
<p class=what id=what>Waiting for the first pass.</p><p class=said id=said></p>
<p class=how>Every answer of the last ten minutes, each under the number of the question it answers. Ask at <b>/ask/</b>.</p></main>
<script type=module src="/loop/loop.js?v=%s"></script>""" % e(git("rev-parse", "--short", "HEAD") or "0")
    return shell("The loop", body, LOOP_CSS)


LOOP_CSS = """
body { margin:0; height:100vh; overflow:hidden; }
.loop { height:100vh; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:1.5vmin; }
.frame { width:min(96vw, 150vh); height:76vh; display:grid; gap:3vmin; align-items:center; justify-items:center;
  grid-template-columns:repeat(var(--cols, 1), 1fr); grid-template-rows:repeat(var(--rows, 1), 1fr); }
.frame > div { width:100%; height:100%; display:flex; align-items:center; justify-content:center; min-height:0; }
.frame canvas { background:#fff; image-rendering:pixelated; image-rendering:crisp-edges; }
.what { margin:0; font-size:4vmin; font-weight:750; }
.said { margin:0; font-size:2vmin; color:var(--dim); font-variant-numeric:tabular-nums; }
.how { margin:0; font-size:1.8vmin; color:var(--soft); }
"""


HOST_CSS = """
body { font-size:17px; }
.host { max-width:36rem; margin:0 auto; padding:1.2rem 1rem calc(1.2rem + env(safe-area-inset-bottom)); display:flex; flex-direction:column; gap:1rem; }
h1 { margin:0; font-size:1.7rem; line-height:1.05; font-weight:750; letter-spacing:-.01em; }
.lede { margin:0; color:var(--soft); font-size:.95rem; line-height:1.35; }
form { display:flex; flex-direction:column; gap:.9rem; }
.field { display:flex; flex-direction:column; gap:.3rem; }
.field span { font-size:.75rem; letter-spacing:.1em; text-transform:uppercase; color:var(--dim); }
input[type=text], input[type=time] { font:inherit; font-size:1.2rem; padding:.55rem .7rem; border-radius:.6rem;
  border:1px solid var(--rule); background:var(--slate); color:var(--paper); }
input[type=time]:disabled { opacity:.35; }
.picks { display:flex; flex-wrap:wrap; gap:.4rem; }
.picks:empty { display:none; }
.picks button { font:inherit; font-size:.9rem; padding:.35rem .8rem; border-radius:99px; border:1px solid var(--rule);
  background:none; color:var(--paper); cursor:pointer; }
.seg { display:flex; }
.seg label { flex:1; }
.seg input { position:absolute; opacity:0; pointer-events:none; }
.seg span { display:block; text-align:center; padding:.6rem; border:1px solid var(--rule); font-weight:650; cursor:pointer; }
.seg label:first-child span { border-radius:.6rem 0 0 .6rem; }
.seg label:last-child span { border-radius:0 .6rem .6rem 0; border-left:none; }
.seg input:checked + span { background:var(--signal); color:var(--ink); border-color:var(--signal); }
.seg input:focus-visible + span { outline:2px solid #6af; outline-offset:2px; }
.gear { border:1px solid var(--rule); border-radius:.6rem; padding:.6rem .8rem .8rem; display:flex; flex-direction:column; gap:.5rem; }
.gear legend { font-size:.75rem; letter-spacing:.1em; text-transform:uppercase; color:var(--dim); padding:0 .3rem; }
/* What is in the room: a mark lit or unlit, never a check mark (docs/kiosk.md). The box itself is kept for the keyboard. */
.gear label { display:flex; align-items:center; gap:.8rem; font-weight:600; cursor:pointer; }
.gear input { position:absolute; opacity:0; width:1px; height:1px; }
.gear .mark { width:1.1rem; height:1.1rem; flex:none; background:var(--slate); }
.gear input:checked ~ .mark { background:var(--signal); }
.gear input:focus-visible ~ .mark { outline:2px solid #6af; outline-offset:2px; }
.gear input:not(:checked) ~ span:last-child { color:var(--dim); }
.code { display:flex; flex-direction:column; align-items:center; gap:.5rem; }
.code canvas { width:min(84vw, 46vh); height:min(84vw, 46vh); background:#fff; image-rendering:pixelated; image-rendering:crisp-edges;
  cursor:pointer; touch-action:manipulation; }
.code span { font-size:.75rem; color:var(--dim); font-variant-numeric:tabular-nums; text-align:center; }
.bar { display:flex; align-items:center; gap:.8rem; flex-wrap:wrap; }
.bar button { font:inherit; font-weight:650; padding:.7rem 1.2rem; border-radius:99px; border:none; background:var(--signal); color:var(--ink); cursor:pointer; }
.bar button:disabled { opacity:.4; cursor:default; }
.bar span { color:var(--soft); font-size:.9rem; }
"""


def watch_replies():
    """Every 20 s, the bottles set down since are read (replies.take): applied, or held with the reason."""
    import replies
    while True:
        try:
            for name, verdict, why in replies.take():
                log("replies: %s %s: %s" % (verdict, name, why))
        except Exception as exc:
            log("replies: %r" % exc)
        time.sleep(20)


def inside(base, rel):
    """The file at base/rel, or None if rel steps outside base or is not a file."""
    target = (base / rel).resolve()
    if base.resolve() not in target.parents or not target.is_file():
        return None
    return target


def origin_dev(state):
    """The LAN's dev switch is the origin's (machines/origin/dev): flip it there too, by this
    machine's key for its git account. Not from Windows, which holds no key for it yet."""
    if os.name == "nt":
        return

    def tell():
        try:
            r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                                os.environ.get("FCPM_ORIGIN_SSH") or "fcpm-origin", "dev", state],
                               capture_output=True, text=True, timeout=30)
            log("dev: origin.local says %s" % ((r.stdout or r.stderr).strip() or "nothing"))
        except Exception as exc:
            log("dev: origin.local did not answer: %r" % exc)
    threading.Thread(target=tell, daemon=True).start()


class Door(BaseHTTPRequestHandler):
    server_version = "media-node-door"

    def peer(self):
        """Who asked. Through a front on this computer, the address it says (X-Real-IP); a LAN
        machine cannot say it, since a door behind a front listens on loopback only."""
        addr = self.client_address[0]
        headers = getattr(self, "headers", None)       # not yet, for a request line that would not parse
        real = headers.get("X-Real-IP") if headers else None
        return real.strip() if real and addr in LOOPBACK else addr

    def here(self):
        """Whether the asker is this computer."""
        return self.peer() in LOOPBACK or self.peer() in own_addresses()

    def address_string(self):
        return self.peer()

    def log_message(self, fmt, *args):
        if getattr(self, "path", "").split("?", 1)[0] == "/input":
            return   # every panel asks twice a second; the log is for what happens
        log("%s %s" % (self.address_string(), fmt % args))

    def reply(self, code, body, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def file(self, path):
        if path is None:
            return self.reply(404, shell("Not here", "<p>Nothing by that name.</p>"))
        data = path.read_bytes()
        if path.suffix.lower() == ".html":
            data = with_poll(data.decode("utf-8")).encode("utf-8")
        self.reply(200, data, TYPES.get(path.suffix.lower(), "application/octet-stream"))

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        route = self.path.split("?", 1)[0]
        here = self.here()
        # A panel was touched: the other panels wake on it too (AWAKE_JS).
        if route == "/input" and here:
            touched()
            return self.reply(204, "", TYPES[".txt"])
        # Only the panels themselves step aside: they are on this computer.
        if route == "/aside" and here:
            try:
                step_aside()
            except Exception as exc:
                log("aside: %r" % exc)
            return self.reply(204, "", TYPES[".txt"])
        # A bottle set down, from anywhere on the LAN: kept as it came, read on the next pass (replies.py).
        if route == "/drop":
            import replies
            n = int(self.headers.get("Content-Length") or 0)
            if n > replies.MAX_BYTES:
                return self.reply(413, json.dumps({"why": "too big: %d bytes allowed" % replies.MAX_BYTES}), TYPES[".json"])
            data = self.rfile.read(n)
            if not data.strip():
                return self.reply(400, json.dumps({"why": "nothing in it"}), TYPES[".json"])
            text = data.lstrip()[:4]
            kind = "frames" if text.startswith(b"AC1") else "json"      # a camera's frames, passed on by another helm
            try:
                name = replies.drop(data, self.peer(), kind)
            except (OSError, ValueError) as exc:
                log("drop: %r" % exc)
                return self.reply(500, json.dumps({"why": "not kept: %s" % exc}), TYPES[".json"])
            return self.reply(202, json.dumps({"kept": name}), TYPES[".json"])
        # The camera answers to this computer only: its eye, and a session's verb.
        if route == "/camera/read" and here:
            n = min(int(self.headers.get("Content-Length") or 0), 8192)
            camera_read(self.rfile.read(n).decode("utf-8", "replace"))
            return self.reply(204, "", TYPES[".txt"])
        if route == "/camera/arm" and here:
            m = re.search(r"[?&]for=(\d+)", self.path)
            camera_arm(int(m.group(1)) if m else CAMERA_ARM_FOR)
            return self.reply(200, json.dumps(camera_state()), TYPES[".json"])
        if route == "/camera/disarm" and here:
            camera_disarm()
            return self.reply(200, json.dumps(camera_state()), TYPES[".json"])
        # Channel 97's destinations: switched by whoever is on Helm (the Guest network can't reach this),
        # from this page only: a browser names the page that asks, and it must be one of ours.
        if route == "/broadcast/push":
            if (self.headers.get("Origin") or "") != "http://%s" % (self.headers.get("Host") or ""):
                return self.reply(403, json.dumps({"why": "asked from another page"}), TYPES[".json"])
            try:
                ask = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1024)))
                name, again = str(ask["name"]), bool(ask.get("again"))
                on = None if again else bool(ask["on"])
            except (ValueError, KeyError, TypeError):
                return self.reply(400, json.dumps({"why": "asks for a name and on"}), TYPES[".json"])
            log("broadcast: %s %s, from %s" % (name, "again" if again else "on" if on else "off", self.peer()))
            return self.reply(200, json.dumps(broadcast_now(name, on, again)), TYPES[".json"])
        if route in ("/origin/land", "/origin/hold"):                 # a traffic order, from the origin's own page here
            if (self.headers.get("Origin") or "") != "http://%s" % (self.headers.get("Host") or ""):
                return self.reply(403, json.dumps({"ok": False, "said": "asked from another page"}), TYPES[".json"])
            try:
                ask = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1024)))
            except ValueError:
                ask = None
            if not isinstance(ask, dict):
                return self.reply(400, json.dumps({"ok": False, "said": "asks in JSON"}), TYPES[".json"])
            return self.reply(200, json.dumps(origin_order(route.rsplit("/", 1)[1], ask)), TYPES[".json"])
        if route == "/broadcast/youtube":
            if (self.headers.get("Origin") or "") != "http://%s" % (self.headers.get("Host") or ""):
                return self.reply(403, json.dumps({"why": "asked from another page"}), TYPES[".json"])
            try:
                ask = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1024)))
                show, yes, title = int(ask["show"]), bool(ask["youtube"]), str(ask.get("title") or "")[:200]
            except (ValueError, KeyError, TypeError):
                return self.reply(400, json.dumps({"why": "asks for a show and youtube"}), TYPES[".json"])
            log("broadcast: show %d %s YouTube, from %s" % (show, "back on" if yes else "not for", self.peer()))
            have, why = youtube_hand().mark(show, yes, title)
            return self.reply(200, json.dumps({"marks": {str(k): v for k, v in have.items()}, "why": why}),
                              TYPES[".json"])
        # The board's switches: asked here, by this computer's own page. A page from elsewhere may not ask.
        mine = here and (self.headers.get("Origin") or "null") in (
            "null", "http://localhost", "http://127.0.0.1", "http://[::1]",
            "http://localhost:%d" % PORT, "http://127.0.0.1:%d" % PORT, "http://" + (self.headers.get("Host") or "localhost"))
        if mine and route == "/workshed/do":                 # its servers answer on this computer only
            try:
                ask = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1024)))
            except ValueError:
                ask = None
            if not isinstance(ask, dict):
                return self.reply(400, json.dumps({"ok": False, "said": "asks in JSON"}), TYPES[".json"])
            return self.reply(200, json.dumps(workshed_do(ask)), TYPES[".json"])
        if mine and route == "/studio-camera/on" and studio_here():
            if not studio_on():
                return self.reply(503, shell("Studio camera", "<p>Its console did not start; the helm's log says why.</p>"))
            self.send_response(303)
            self.send_header("Location", STUDIO_URL)
            self.end_headers()
            return
        if mine and route == "/studio-camera/off":
            studio_off()
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        if mine and route in ("/key/unlock", "/dev/on", "/dev/off"):
            if route == "/key/unlock":
                key_unlock()                                   # answered on this screen
            elif route == "/dev/on":
                DEV.parent.mkdir(parents=True, exist_ok=True)
                DEV.touch()
                log("dev: on, from the board")
                origin_dev("on")
            else:
                DEV.unlink(missing_ok=True)
                log("dev: off, from the board")
                origin_dev("off")
            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()
            return
        return self.reply(404, "", TYPES[".txt"])

    def query(self):
        import urllib.parse
        return {k: v[-1] for k, v in urllib.parse.parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "").items()}

    def do_GET(self):
        route = self.path.split("?", 1)[0]
        tail = route.rsplit("/", 1)[-1]
        serves, gear = NAMES.get((self.headers.get("Host") or "").split(":")[0].rstrip(".").lower(), (None, None))
        try:
            if route == "/" and serves == "directory":
                return self.reply(200, directory_page())
            if route == "/" and serves == "gear":
                return self.reply(200, gear_page(gear))
            if route == "/":
                return self.reply(200, board_page(self.here(), (self.headers.get("Host") or "").split(":")[0].rstrip(".").lower()))
            if route in ("/spend", "/spend/"):
                return self.reply(200, spend_page())
            if route == "/spend/now":
                return self.reply(200, json.dumps(spent()), TYPES[".json"])
            if route in ("/qr", "/qr/"):
                return self.reply(200, qr_page())
            m = re.fullmatch(r"/jobs/([a-z0-9-]+)/?", route)
            if m:
                got = job_page(m.group(1))
                return self.reply(200 if got else 404, got or "no such job")
            if route == "/board/now":
                return self.reply(200, json.dumps(board_now()), TYPES[".json"])
            if route in ("/verbs", "/verbs/"):
                return self.reply(200, verbs_page())
            if route == "/revision":
                m = re.search(r"[?&]screen=([\w-]+)", self.path)
                if m:
                    _heard[m.group(1)] = time.time()
                return self.reply(200, revision(), TYPES[".txt"])
            if route == "/heard":
                now = time.time()
                return self.reply(200, json.dumps({"up": now - _serving_since,
                                                   "heard": {k: now - v for k, v in _heard.items()}}), TYPES[".json"])
            if route in ("/kiosk", "/kiosk/"):
                return self.reply(200, kiosk_page())
            m = re.fullmatch(r"/room/([a-z0-9-]+)(/|/now)?", route)
            if m:
                if not m.group(2):
                    self.send_response(301)
                    self.send_header("Location", route + "/")
                    self.end_headers()
                    return
                if m.group(2) == "/now":
                    now = room_now(m.group(1))
                    return self.reply(200, json.dumps(now), TYPES[".json"]) if now else self.file(None)
                body = room_page(m.group(1))
                return self.reply(200, body) if body else self.file(None)
            if route in ("/ask", "/loop"):
                self.send_response(301)
                self.send_header("Location", route + "/")
                self.end_headers()
                return
            if route == "/ask/":
                return self.reply(200, ask_page())
            if route.startswith("/ask/") and tail in ASK_FILES and route.count("/") == 2:
                return self.file(SITE_JS / tail)
            if route.startswith("/ask/composer/") and tail in COMPOSER_FILES:
                return self.file(inside(SITE_JS / "composer", tail))
            if route == "/loop/":
                return self.reply(200, loop_page())
            if route == "/loop/loop.js":
                return self.file(HERE / "loop.js")
            if route == "/loop/now":
                return self.reply(200, json.dumps(loop_now()), TYPES[".json"])
            if route == "/loop/head":
                return self.reply(200, json.dumps(loop_head()), TYPES[".json"])
            if route == "/inbox/now":
                import replies
                return self.reply(200, json.dumps({"rows": replies.inbox(12), "answerer": replies.asks_state()}),
                                  TYPES[".json"])
            m = re.fullmatch(r"/asks/bottles/(index|[A-Za-z0-9_-]{8,64})\.json", route)
            if m:
                path = asks_dir("bottles") / ("%s.json" % m.group(1))
                return self.file(path if path.is_file() else None)
            m = re.fullmatch(r"/asks/answer/([A-Za-z0-9_-]{8,64})", route)
            if m:
                path = asks_dir("answers") / ("%s.json" % m.group(1))
                if not path.is_file():
                    return self.reply(404, json.dumps({"in_reply_to": m.group(1), "answer": None}), TYPES[".json"])
                a = json.loads(path.read_text(encoding="utf-8"))
                return self.reply(200, json.dumps({k: a.get(k) for k in ("in_reply_to", "label", "answer", "answered")}),
                                  TYPES[".json"])
            if route == "/host":
                self.send_response(301)
                self.send_header("Location", "/host/" + (("?" + self.path.split("?", 1)[1]) if "?" in self.path else ""))
                self.end_headers()
                return
            if route == "/host/":
                import replies
                m = re.search(r"[?&]room=([a-z0-9-]+)", self.path)
                room = m.group(1) if m else next(iter(replies.rooms()), "")
                body = host_page(room)
                return self.reply(200, body) if body else self.file(None)
            if route == "/host/host.js":
                return self.file(HERE / "host.js")
            if route.startswith("/host/composer/") and tail in COMPOSER_FILES:
                return self.file(inside(COMPOSER, tail))
            if route in ("/host/qr-encode.mjs", "/js/qr-encode.mjs"):
                return self.file(ROOT / "site" / "assets" / "js" / "qr-encode.mjs")
            if route.startswith("/drop/") and re.fullmatch(r"[0-9TZ.]+(-[0-9]{6})?-[0-9a-f]+", tail):
                import replies
                got = replies.where(tail)
                return self.reply(200 if got else 404, json.dumps(got or {"name": tail, "state": None}), TYPES[".json"])
            if route in ("/depot", "/depot/"):
                return self.reply(200, depot_page())
            if route in ("/broadcast", "/broadcast/"):
                return self.reply(200, broadcast_page())
            if route in ("/models", "/models/"):
                return self.reply(200, models_page())
            if route == "/models/now":
                return self.reply(200, json.dumps(models_now()), TYPES[".json"])
            if route in ("/workshed", "/workshed/"):
                return self.reply(200, workshed_page(self.here()))
            if route == "/workshed/now":
                return self.reply(200, json.dumps(workshed_now(self.here())), TYPES[".json"])
            # The origin's face: everything origin.local holds, and the branches ordered to land (machines/origin/traffic.py).
            if route in ("/origin", "/origin/"):
                return self.reply(200, origin_page())
            if route == "/origin/now":
                return self.reply(200, json.dumps(origin_now()), TYPES[".json"])
            # The library's search: a shed's worktrees, every word in any order (../workshed.py, docs/workshed.md, Search).
            if route in ("/library", "/library/"):
                return self.reply(200, library_page(self.query()))
            if route == "/library/search":
                return self.reply(200, json.dumps(library_search(self.query())), TYPES[".json"])
            if route == "/library/read":
                return self.reply(200, library_read(self.query()))
            # Consoles: what this helm holds up to read, a screen each (../consoles.py, docs/consoles.md). The list
            # is Fighter's CONSOLES, with this helm's addresses for paths; a page is served as it was last written.
            if route in ("/consoles", "/consoles/"):
                base = "http://%s" % (self.headers.get("Host") or "localhost:%d" % PORT)
                return self.reply(200, machines_module("consoles").listing(base), TYPES[".txt"])
            m = re.fullmatch(r"/consoles/([a-z-]+)", route)
            if m and m.group(1) in machines_module("consoles").CONSOLES:
                return self.reply(200, machines_module("consoles").read(m.group(1)), TYPES[".txt"])
            # Places: an origin branch's repositories, as Fighter's location providers read them (../places.py).
            m = re.fullmatch(r"/places(?:/([A-Za-z0-9._/-]+))?/?", route)
            if m:
                return self.reply(200, machines_module("places").listing(m.group(1)), TYPES[".txt"])
            if route in ("/deploy", "/deploy/"):
                return self.reply(200, deploy_page())
            if route == "/deploy/now":
                return self.reply(200, json.dumps(deploy_now()), TYPES[".json"])
            if route == "/broadcast/youtube":
                return self.reply(200, json.dumps({"marks": {str(k): v for k, v in youtube_hand().marks().items()}}),
                                  TYPES[".json"])
            if route == "/broadcast/now":
                return self.reply(200, json.dumps(broadcast_now()), TYPES[".json"])
            if route in ("/preview", "/preview/"):
                return self.reply(200, preview_page())
            if route == "/helo/feed.jpg":
                try:
                    return self.reply(200, helo_feed(), "image/jpeg")
                except Exception:
                    return self.reply(503, "", TYPES[".txt"])
            if route == "/helo/state":
                return self.reply(200, json.dumps(helo_state()), TYPES[".json"])
            if route == "/input":
                return self.reply(200, json.dumps({"idle": input_idle()}), TYPES[".json"])
            if route == "/depot/now":
                return self.reply(200, json.dumps(depot_now()), TYPES[".json"])
            if route == "/kiosk/now":
                return self.reply(200, json.dumps(kiosk_now()), TYPES[".json"])
            if route == "/camera":
                return self.reply(200, json.dumps(camera_state()), TYPES[".json"])
            if route == "/camera/eye":
                return self.reply(200, CAMERA_EYE)
            if route in ("/camera/qr-decode.mjs", "/camera/qr-encode.mjs"):
                return self.file(ROOT / "site" / "assets" / "js" / tail)
            if route.startswith("/kiosk/wifi/") and tail.isdigit():
                svg = wifi_svg(int(tail))
                return self.reply(200, svg, TYPES[".svg"]) if svg else self.file(None)
            if route.startswith("/kiosk/qr/") and tail.isdigit():
                return self.file(qr_image(int(tail)))
            if route == "/wall" or route.startswith("/wall/"):
                files = wall_files()           # the same bytes the share gets
                name = tail or "index.html"
                return self.reply(200, files[name]) if name in files else self.file(None)
            if route == "/turn" or route.startswith("/turn/"):
                body = turn_file(tail or "index.html")
                return self.reply(200, body) if body else self.file(None)
            if route == "/ti-89":
                self.send_response(301)
                self.send_header("Location", "/ti-89/")
                self.end_headers()
                return
            if route.startswith("/ti-89/"):
                rest = route[len("/ti-89/"):]
                if rest == "local/rom":
                    if not self.here():
                        return self.reply(403, "", TYPES[".txt"])
                    rom = ti89_path("rom")
                    return self.reply(200, rom.read_bytes(), "application/octet-stream") \
                        if rom and rom.is_file() else self.file(None)
                code = ti89_path("code")
                return self.file(inside(code, rest or "index.html") if code else None)
            if route in ("/idle", "/idle/"):
                return self.file(ROOT / "brand" / "idle" / "index.html")
            head, _, rest = route.strip("/").partition("/")
            if head in NAMED_DIRS and rest:
                return self.file(inside(NAMED_DIRS[head], rest))
            return self.file(None)
        except Exception as exc:          # a broken data file is a page, not a dead door
            log("error on %s: %r" % (route, exc))
            return self.reply(500, shell("Something is wrong",
                "<main style='padding:5vh'><h1>This screen could not be drawn.</h1><p>%s</p></main>"
                % e(repr(exc))))


class DualStack(ThreadingHTTPServer):
    address_family = socket.AF_INET6
    daemon_threads = True

    def server_bind(self):
        self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        super().server_bind()


class Loopback(ThreadingHTTPServer):
    """Behind a front: IPv4 loopback only (FCPM_DOOR_BIND=127.0.0.1)."""
    daemon_threads = True


_logfh = None


def log(msg):
    global _logfh
    if _logfh is None:
        STATE.mkdir(parents=True, exist_ok=True)
        _logfh = open(STATE / "door.log", "a", encoding="utf-8")
    _logfh.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    _logfh.flush()


def watch_commit(server):
    start = git("rev-parse", "HEAD")
    while True:
        time.sleep(15)
        now = git("rev-parse", "HEAD")
        if now and start and now != start:
            log("worktree moved %s -> %s; bouncing" % (start[:8], now[:8]))
            server.bounce = True
            server.shutdown()
            return


def serve():
    try:
        server = (DualStack if BIND == "::" else Loopback)((BIND, PORT), Door)
    except OSError as exc:
        log("port %d unavailable, refusing to pick another: %s" % (PORT, exc))
        return 1
    server.bounce = False
    for job, watch in (("commit", watch_commit), ("depot", watch_depot), ("wall", watch_wall),
                       ("camera", watch_camera), ("replies", watch_replies)):
        if job in WATCH:
            threading.Thread(target=watch, args=(server,) if job == "commit" else (), daemon=True).start()
    if "consoles" in WATCH:
        machines_module("consoles").keep()
    log("door up on %s:%d from %s at %s%s" % ("[::]" if BIND == "::" else BIND, PORT, ROOT, git("rev-parse", "--short", "HEAD"),
                                                 "; %d LAN names" % len(NAMES) if NAMES else ""))
    server.serve_forever()
    server.server_close()
    return BOUNCE if server.bounce else 0


def troves_checkout():
    """troves/ are submodules: each at the commit this checkout pins. --checkout reaches the
    private ones, which say `update = none` so that CI's token never tries them."""
    if " troves/" not in (git("config", "-f", ".gitmodules", "--get-regexp", r"^submodule\..*\.path$") or ""):
        return
    os.environ.update(GCM_INTERACTIVE="never", GIT_TERMINAL_PROMPT="0")      # nobody is at this machine
    if git("submodule", "update", "--init", "--checkout", "--quiet", "--", "troves", timeout=600) is None:
        log("pull: troves submodule update failed; the next pull tries again")


def polls(where=None):
    """Fetch on the timer when the checkout's origin is the LAN's origin; a checkout still named at GitHub
    waits for machines/pull to point it there."""
    url = git("remote", "get-url", "origin", where=where) or ""
    return url != "" and "github.com" not in url


def pull_once():
    """Rebase onto origin/main if it moved; a dirty tree is left alone, a conflict aborted."""
    if git("status", "--porcelain", "--ignore-submodules=all") != "":
        return log("pull: worktree has changes, not rebasing")
    if (ROOT / ".git").is_file():
        gitdir = pathlib.Path(git("rev-parse", "--git-dir") or "")
        if (gitdir / "rebase-merge").exists() or (gitdir / "rebase-apply").exists():
            return log("pull: a rebase is in progress, leaving it")
    if polls() and git("fetch", "--quiet", "origin") is None:
        return log("pull: fetch failed")
    if git("merge-base", "--is-ancestor", "origin/main", "HEAD") is not None:
        return troves_checkout()                     # already on top of main
    if git("rebase", "--quiet", "origin/main") is None:
        git("rebase", "--abort")
        return log("pull: rebase onto origin/main stopped on a conflict; aborted, still on %s"
                   % git("rev-parse", "--short", "HEAD"))
    log("pull: rebased onto origin/main, now %s" % git("rev-parse", "--short", "HEAD"))
    troves_checkout()


def supervise():
    # The logon task starts supervise every five minutes; this mutex makes a second one leave.
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    mutex = k.CreateMutexW(None, False, "Local\\media-node-supervise")
    if ctypes.get_last_error() == 183:                  # ERROR_ALREADY_EXISTS
        log("supervise: already running; this one leaves")
        return 0
    me = pathlib.Path(__file__).read_bytes()

    def raise_screens():
        # Every half minute once the door answers; only lines that change are logged.
        for _ in range(60):
            if door_answers():
                break
            time.sleep(2)
        else:
            log("screens: the door did not answer in two minutes; keeping watch anyway")
        said = None
        while True:
            try:
                out = []
                screens(launch=True, say=out.append)
                news = [l for l in out if not l.startswith("ok ")]
                if news and news != said:
                    for l in news:
                        log("screens: " + l.strip())
                said = news
            except Exception as exc:
                log("screens: %r" % exc)
            time.sleep(30)

    def puller():
        while True:
            try:
                pull_once()
            except Exception as exc:
                log("pull: %r" % exc)
            try:
                ti89_pull()
            except Exception as exc:
                log("ti-89: %r" % exc)
            time.sleep(PULL_EVERY)
    threading.Thread(target=puller, daemon=True).start()
    threading.Thread(target=raise_screens, daemon=True).start()
    threading.Thread(target=keep_sessions, daemon=True).start()
    threading.Thread(target=keep_server, daemon=True).start()
    threading.Thread(target=keep_helo_clock, daemon=True).start()
    threading.Thread(target=keep_dropbox, daemon=True).start()
    while True:
        code = subprocess.run([sys.executable, __file__, "serve"], creationflags=NO_WINDOW).returncode
        if not pathlib.Path(__file__).exists():
            # A pull moved the door's folder (a profile renamed): nobody is at
            # this machine to re-point the logon task, so the door does, and starts from there.
            moved = sorted(ROOT.glob("machines/*/door.py"))
            if len(moved) != 1:
                log("supervise: door.py is gone from %s and not found once under machines/ (%d); waiting"
                    % (HERE.relative_to(ROOT), len(moved)))
                time.sleep(60)
                continue
            new = moved[0]
            log("supervise: the door moved to %s; following it" % new.relative_to(ROOT))
            out = subprocess.run([sys.executable, "-X", "utf8", str(new), "startup", "--install"],
                                 capture_output=True, text=True, creationflags=NO_WINDOW)
            for l in (out.stdout or out.stderr or "").strip().splitlines()[:2]:
                log("supervise: " + l)
            k.CloseHandle(mutex)
            subprocess.Popen([sys.executable, "-X", "utf8", str(new), "supervise"], close_fds=True,
                             creationflags=NO_WINDOW | getattr(subprocess, "DETACHED_PROCESS", 0))
            return 0
        if code == BOUNCE and pathlib.Path(__file__).read_bytes() != me:
            # supervise's own code moved too: hand the mutex to a fresh supervise and leave.
            log("supervise: my code changed; starting a fresh one")
            k.CloseHandle(mutex)
            subprocess.Popen([sys.executable, "-X", "utf8", __file__, "supervise"], close_fds=True,
                             creationflags=NO_WINDOW | getattr(subprocess, "DETACHED_PROCESS", 0))
            return 0
        time.sleep(1 if code == BOUNCE else 10)


# ------------------------------------------------------------------- screens --
def browser_windows(exe):
    """A browser's visible top-level windows: title, rect, and fullscreen (no caption bar)."""
    u = ctypes.windll.user32
    try:
        u.SetProcessDPIAware()
    except Exception:
        pass
    k = ctypes.windll.kernel32
    found = []

    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def each(h, _):
        if not u.IsWindowVisible(h):
            return True
        pid = ctypes.c_ulong()
        u.GetWindowThreadProcessId(h, ctypes.byref(pid))
        hp = k.OpenProcess(0x1000, False, pid.value)     # PROCESS_QUERY_LIMITED_INFORMATION
        name = ""
        if hp:
            buf = ctypes.create_unicode_buffer(1024)
            size = ctypes.c_ulong(1024)
            if k.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(size)):
                name = pathlib.Path(buf.value).stem.lower()
            k.CloseHandle(hp)
        if name != exe:
            return True
        title = ctypes.create_unicode_buffer(512)
        u.GetWindowTextW(h, title, 512)
        if not title.value:
            return True
        r = RECT()
        u.GetWindowRect(h, ctypes.byref(r))
        style = u.GetWindowLongW(h, -16)
        found.append({"title": title.value, "rect": [r.l, r.t, r.r - r.l, r.b - r.t],
                      "fullscreen": not (style & 0x00C00000), "pid": pid.value, "hwnd": h})
        return True

    u.EnumWindows(each, 0)
    return found


BROWSERS = {"msedge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            "chrome": r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"}


def launch_screen(exe, s, url):
    """One kiosk-mode browser per screen, with its own profile, or the open browser swallows it."""
    x, y, w, h = s["rect"]
    args = [BROWSERS[exe], "--user-data-dir=%s" % (STATE / "screens" / s["name"]),
            "--no-first-run", "--kiosk", url,
            "--window-position=%d,%d" % (x, y), "--window-size=%d,%d" % (w, h)]
    if exe == "msedge":
        args.append("--edge-kiosk-type=fullscreen")
    subprocess.Popen(args)


def command_line(pid):
    """A process's command line (ours, so no administrator), or ""."""
    from ctypes import wintypes as W
    k, nt = ctypes.windll.kernel32, ctypes.windll.ntdll
    k.OpenProcess.restype = W.HANDLE
    h = k.OpenProcess(0x1000, False, pid)                  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        size = W.ULONG(0)
        nt.NtQueryInformationProcess(W.HANDLE(h), 60, None, 0, ctypes.byref(size))   # ProcessCommandLineInformation
        if not size.value:
            return ""
        buf = ctypes.create_string_buffer(size.value)
        if nt.NtQueryInformationProcess(W.HANDLE(h), 60, buf, size, ctypes.byref(size)) != 0:
            return ""

        class USTR(ctypes.Structure):
            _fields_ = [("Length", W.USHORT), ("MaximumLength", W.USHORT), ("Buffer", ctypes.c_void_p)]
        u = USTR.from_buffer(buf)
        return ctypes.wstring_at(u.Buffer, u.Length // 2) if u.Buffer else ""
    finally:
        k.CloseHandle(W.HANDLE(h))


def monitors():
    """The rects of the monitors attached right now."""
    u = ctypes.windll.user32
    found = []

    class RECT(ctypes.Structure):
        _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long), ("r", ctypes.c_long), ("b", ctypes.c_long)]

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(RECT), ctypes.c_void_p)
    def each(hm, dc, r, _):
        found.append([r.contents.l, r.contents.t, r.contents.r - r.contents.l, r.contents.b - r.contents.t])
        return True
    u.EnumDisplayMonitors(None, None, each, 0)
    return found


def top_pid(x, y):
    """The process of the top-level window at a point on the screen."""
    from ctypes import wintypes as W
    u = ctypes.windll.user32
    u.WindowFromPoint.restype = W.HWND
    u.WindowFromPoint.argtypes = [W.POINT]
    u.GetAncestor.restype = W.HWND
    u.GetAncestor.argtypes = [W.HWND, W.UINT]
    h = u.GetAncestor(u.WindowFromPoint(W.POINT(x, y)), 2)             # GA_ROOT
    if not h:
        return None
    pid = W.DWORD()
    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    return pid.value


def raise_window(hwnd):
    from ctypes import wintypes as W
    u = ctypes.windll.user32
    u.keybd_event(0x12, 0, 0, 0); u.keybd_event(0x12, 0, 2, 0)          # an Alt tap lets the next line through
    u.SetForegroundWindow(W.HWND(hwnd))
    u.SetWindowPos(W.HWND(hwnd), W.HWND(0), 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)   # HWND_TOP, no move/size, show


def close_profile(pids, wait=10):
    """Close a screen's own browser (these pids only): WM_CLOSE, then terminate."""
    from ctypes import wintypes as W
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    k.OpenProcess.restype = W.HANDLE
    for win in browser_windows(node().get("browser", "msedge")):
        if win["pid"] in pids:
            u.PostMessageW(W.HWND(win["hwnd"]), 0x0010, 0, 0)            # WM_CLOSE
    for pid in pids:
        h = k.OpenProcess(0x00100001, False, pid)                       # SYNCHRONIZE | PROCESS_TERMINATE
        if not h:
            continue
        if k.WaitForSingleObject(W.HANDLE(h), wait * 1000) != 0:        # still running
            k.TerminateProcess(W.HANDLE(h), 1)
            k.WaitForSingleObject(W.HANDLE(h), 5000)
        k.CloseHandle(W.HANDLE(h))


SILENT = 120     # seconds a screen's page may go without polling before it is relaunched


# STEPPING ASIDE: a page's Minimize posts /aside; the screens stay down until ASIDE_FOR without input.
ASIDE_FOR = 600
ASIDE = STATE / "aside"

ASIDE_HTML = """<button type=button id=fcpm-aside hidden aria-label=Minimize title=Minimize>
<svg viewBox="0 0 24 24" aria-hidden=true><rect x=4 y=17 width=16 height=3 /></svg></button>
<style>#fcpm-aside { position:fixed; top:2.5vh; right:2.5vw; z-index:2147483000; display:flex; align-items:center;
  gap:1.2vh; padding:1.6vh 3vh; border:0; border-radius:1vh; background:var(--signal); color:var(--ink);
  font:750 3.4vh/1 system-ui, sans-serif; cursor:pointer; box-shadow:0 .6vh 3vh rgba(0,0,0,.5); }
#fcpm-aside[hidden] { display:none; }
#fcpm-aside svg { width:3.4vh; height:3.4vh; fill:currentColor; }</style>
<script>
(function () {
  // Shown only while a real mouse moves here; gone ten seconds after it stops.
  if (location.protocol.indexOf('http') !== 0 || window !== window.top) return;
  var b = document.getElementById('fcpm-aside'), px = null, py = null, t = 0;
  window.addEventListener('pointermove', function (ev) {
    if (px !== null && (Math.abs(ev.screenX - px) > 2 || Math.abs(ev.screenY - py) > 2)) {
      b.hidden = false; clearTimeout(t); t = setTimeout(function () { b.hidden = true; }, 10000);
    }
    px = ev.screenX; py = ev.screenY;
  }, true);
  b.addEventListener('click', function () {
    b.hidden = true;
    fetch('/aside', {method: 'POST'}).catch(function () {});
  });
})();
</script>"""


def aside():
    """True while stepped aside; ends, and logs it, after ASIDE_FOR without input."""
    if not ASIDE.exists():
        return False
    idle = idle_seconds()
    if idle is not None and idle >= ASIDE_FOR:
        try:
            ASIDE.unlink()
        except OSError:
            pass
        log("screens: nobody at the desk for %d min; the screens come back" % (ASIDE_FOR // 60))
        return False
    return True


def step_aside():
    """Minimize every screen's own browser, and keep them down (aside())."""
    from ctypes import wintypes as W
    STATE.mkdir(parents=True, exist_ok=True)
    ASIDE.write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
    log("screens: stepped aside for somebody at the desk")
    profs = [str(STATE / "screens" / s["name"]).lower() for s in node().get("screens") or []]
    for win in browser_windows(node().get("browser", "msedge")):
        line = command_line(win["pid"]).lower()
        if any(p in line for p in profs):
            ctypes.windll.user32.ShowWindow(W.HWND(win["hwnd"]), 6)       # SW_MINIMIZE


def screen_url(s):
    """Loopback, never the name (its IPv6 addresses rotate); ?screen= says which screen it is."""
    return "http://127.0.0.1:%d%s%sscreen=%s" % (PORT, s["url"], "&" if "?" in s["url"] else "?", s["name"])


def camera(argv):
    """door.py camera [arm [SECONDS] | off]: arm (two minutes), stop, or ask the running door."""
    import urllib.request
    verb = argv[0] if argv else ""
    path = {"arm": "/camera/arm", "off": "/camera/disarm"}.get(verb, "/camera")
    if verb == "arm" and len(argv) > 1 and argv[1].isdigit():
        path += "?for=" + argv[1]
    try:
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (PORT, path),
                                     data=b"" if verb in ("arm", "off") else None)
        with urllib.request.urlopen(req, timeout=10) as r:
            d = json.loads(r.read().decode())
    except Exception as exc:
        print("the door did not answer: %s" % exc)
        return 1
    said = d.get("said") or {}
    print("armed, %ds left" % d["left"] if d["armed"] else "not armed")
    if said:
        print("heard: %s" % said.get("words"))
    lit = lights_until()
    print("lights on until %s" % when(datetime.datetime.fromtimestamp(lit), datetime.datetime.now())
          if lit else "lights: off (the schedule decides)")
    return 0


def heard():
    """{"up": seconds served, "heard": {screen: seconds since its last poll}}, or None."""
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/heard" % PORT, timeout=5) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None


def screens(launch=False, reset=False, say=print):
    """Each screen in its own browser, full-screen at its rect; launch puts back, reset relaunches all."""
    if reset and ASIDE.exists():
        ASIDE.unlink()
    elif aside():
        say("aside    minimized for somebody at the desk; back after %d min with no mouse or keyboard"
            % (ASIDE_FOR // 60))
        return 0
    cfg = node()
    exe = cfg.get("browser", "msedge")
    wins = browser_windows(exe)
    mons = monitors()
    lines = {}
    for w in wins:
        if w["pid"] not in lines:
            lines[w["pid"]] = command_line(w["pid"]).lower()
    bad = 0
    ears = heard()
    for s in cfg.get("screens") or []:
        x, y, w, h = s["rect"]
        prof = str(STATE / "screens" / s["name"]).lower()
        own = [win for win in wins if prof in lines.get(win["pid"], "")]
        hit = next((win for win in own if win["fullscreen"]
                    and abs(win["rect"][0] - x) <= 8 and abs(win["rect"][1] - y) <= 8
                    and abs(win["rect"][2] - w) <= 16 and abs(win["rect"][3] - h) <= 16), None)
        # Its page has stopped polling: stuck, whatever the cause, and a fresh launch mends it.
        quiet = (hit and ears and ears["up"] > SILENT and
                 ears["heard"].get(s["name"], SILENT + 1) > SILENT)
        if quiet and not reset:
            bad += 1
            say("silent   %-8s %-9s its page has not asked the door anything for %d s" % (
                s["name"], s["display"], min(ears["heard"].get(s["name"], ears["up"]), ears["up"])))
            if launch:
                close_profile({hit["pid"]})
                launch_screen(exe, s, screen_url(s))
                say("         relaunched %s" % screen_url(s))
            continue
        # node.yml moved its url since launch; a reload keeps the old address, so relaunch.
        if hit and not reset and screen_url(s).lower() not in lines.get(hit["pid"], ""):
            bad += 1
            say("moved    %-8s %-9s node.yml has it at %s now" % (s["name"], s["display"], s["url"]))
            if launch:
                close_profile({win["pid"] for win in own})
                launch_screen(exe, s, screen_url(s))
                say("         relaunched %s" % screen_url(s))
            continue
        if hit and not reset:
            top = top_pid(x + w // 2, y + h // 2)
            if top is not None and top != hit["pid"]:
                # Something else covers it: raise ours, never close somebody else's.
                bad += 1
                say("covered  %-8s %-9s by another window" % (s["name"], s["display"]))
                if launch:
                    raise_window(hit["hwnd"])
                    say("         raised %s's browser" % s["name"])
                continue
            say("ok       %-8s %-9s full-screen  %s" % (s["name"], s["display"], hit["title"]))
            continue
        bad += 1
        here = any(abs(m[0] - x) <= 8 and abs(m[1] - y) <= 8 for m in mons)
        what = ("reset" if reset and hit else
                "astray   %-8s %-9s its browser is not full-screen at %s" % (s["name"], s["display"], s["rect"]) if own else
                "missing  %-8s %-9s its browser is not running" % (s["name"], s["display"]))
        if what != "reset":
            say(what)
        if not (launch or reset):
            continue
        if not here:
            say("         its monitor is not attached; waiting for it")
            continue
        if own:
            close_profile({win["pid"] for win in own})
            say("         closed %s's browser" % s["name"])
        url = screen_url(s)
        launch_screen(exe, s, url)
        say("         launched %s there" % url)
    return 1 if bad and not (launch or reset) else 0


# ------------------------------------------------------------------ sessions --
# The door starts no session. The snapshot is a record only; ids stay in LOCALAPPDATA, never the repo.
SESSIONS = STATE / "sessions.json"
CLAUDE = shutil.which("claude") or str(pathlib.Path.home() / ".local" / "bin" / "claude.exe")


def claude(*args, cwd=None):
    try:
        out = subprocess.run([CLAUDE, *args], capture_output=True, text=True, timeout=120,
                             cwd=cwd, creationflags=NO_WINDOW, encoding="utf-8", errors="replace")
        return out.returncode, (out.stdout + out.stderr).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return None, repr(exc)


def running_sessions():
    """What `claude agents --json` lists as live; None if it could not be asked (not "none running")."""
    code, out = claude("agents", "--json")
    if code != 0:
        return None
    try:
        rows = json.loads(out[out.index("["):])
    except ValueError:
        return None
    return [{"id": r["sessionId"], "name": r.get("name") or r["sessionId"][:8],
             "cwd": r.get("cwd"), "kind": r.get("kind")} for r in rows if r.get("sessionId")]


def booted_at():
    ms = ctypes.windll.kernel32.GetTickCount64
    ms.restype = ctypes.c_ulonglong
    return time.time() - ms() / 1000


def signed_in_at():
    """When this sign-in began, from LSA (Fast Startup carries uptime across Shut down); else the boot."""
    from ctypes import wintypes as W

    class LUID(ctypes.Structure):
        _fields_ = [("Low", W.DWORD), ("High", W.LONG)]

    class STATS(ctypes.Structure):          # TOKEN_STATISTICS
        _fields_ = [("TokenId", LUID), ("AuthenticationId", LUID), ("ExpirationTime", ctypes.c_longlong),
                    ("TokenType", ctypes.c_int), ("ImpersonationLevel", ctypes.c_int),
                    ("DynamicCharged", W.DWORD), ("DynamicAvailable", W.DWORD),
                    ("GroupCount", W.DWORD), ("PrivilegeCount", W.DWORD), ("ModifiedId", LUID)]

    class USTR(ctypes.Structure):           # LSA_UNICODE_STRING
        _fields_ = [("Length", W.USHORT), ("MaximumLength", W.USHORT), ("Buffer", W.LPWSTR)]

    class LOGON(ctypes.Structure):          # SECURITY_LOGON_SESSION_DATA, as far as LogonTime
        _fields_ = [("Size", W.ULONG), ("LogonId", LUID), ("UserName", USTR), ("LogonDomain", USTR),
                    ("AuthenticationPackage", USTR), ("LogonType", W.ULONG), ("Session", W.ULONG),
                    ("Sid", ctypes.c_void_p), ("LogonTime", ctypes.c_longlong)]

    adv, k32, sec = ctypes.windll.advapi32, ctypes.windll.kernel32, ctypes.windll.secur32
    k32.GetCurrentProcess.restype = W.HANDLE
    adv.OpenProcessToken.argtypes = [W.HANDLE, W.DWORD, ctypes.POINTER(W.HANDLE)]
    k32.CloseHandle.argtypes = [W.HANDLE]
    tok, st, n, data = W.HANDLE(), STATS(), W.DWORD(), ctypes.POINTER(LOGON)()
    if not adv.OpenProcessToken(k32.GetCurrentProcess(), 0x0008, ctypes.byref(tok)):     # TOKEN_QUERY
        return booted_at()
    try:
        if not adv.GetTokenInformation(tok, 10, ctypes.byref(st), ctypes.sizeof(st), ctypes.byref(n)):
            return booted_at()
    finally:
        k32.CloseHandle(tok)
    if sec.LsaGetLogonSessionData(ctypes.byref(st.AuthenticationId), ctypes.byref(data)) != 0 or not data:
        return booted_at()
    try:
        return data.contents.LogonTime / 1e7 - 11644473600        # FILETIME, 1601 UTC -> Unix
    finally:
        sec.LsaFreeReturnBuffer(data)


def read_sessions():
    try:
        return json.loads(SESSIONS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"taken": 0, "sessions": [], "startup": {}}


def write_sessions(book):
    STATE.mkdir(parents=True, exist_ok=True)
    tmp = SESSIONS.with_suffix(".tmp")
    tmp.write_text(json.dumps(book, indent=1), encoding="utf-8")
    os.replace(tmp, SESSIONS)


def snapshot_sessions():
    live = running_sessions()
    if live is None:
        return log("sessions: could not list them; keeping the last snapshot")
    book = read_sessions()
    book.pop("pins", None)          # revival is gone; the key was its, not the snapshot's
    book.pop("startup", None)       # so is the seat, and its off switch
    book.update(taken=time.time(), sessions=live)
    write_sessions(book)


def keep_sessions():
    while True:
        try:
            snapshot_sessions()
        except Exception as exc:
            log("sessions: %r" % exc)
        time.sleep(PULL_EVERY)


def sessions(argv):
    """door.py sessions        what is running, and what ran at the last pass"""
    book = read_sessions()
    if argv:
        print(sessions.__doc__)
        return 2
    live = running_sessions()
    live_ids = {s["id"] for s in live or []}
    taken = book.get("taken") or 0
    # A snapshot older than this sign-in lists sessions that are gone.
    print("snapshot  %s%s" % (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(taken)) if taken else "never",
                              "  (before this sign-in: what it lists is gone)"
                              if taken and taken < signed_in_at() else ""))
    rows = {s["id"]: s for s in book.get("sessions") or []}
    rows.update({s["id"]: s for s in live or []})
    for sid, s in rows.items():
        state = "running" if sid in live_ids else ("unknown" if live is None else "stopped")
        print("%-9s %-11s %s  %s" % (state, s.get("kind") or "", sid[:8], s.get("name") or ""))
    return 0


# -------------------------------------------------------------------- server --
# The root's Remote Control server: started if missing, bounced onto a newer claude.exe once calm.
SERVER_EVERY = 60
CALM_FOR = 15 * 60
ROOT_CWD = pathlib.Path.home() / "code"         # AGENTS.md: sessions start here
TRANSCRIPTS = pathlib.Path.home() / ".claude" / "projects"
OURS = {"claude.exe", "conhost.exe"}            # under a server, these are not a task


def processes():
    """{pid: (parent pid, exe name)} for every process, from a Toolhelp snapshot."""
    from ctypes import wintypes as W
    k = ctypes.windll.kernel32

    class ENTRY(ctypes.Structure):          # PROCESSENTRY32W
        _fields_ = [("dwSize", W.DWORD), ("cntUsage", W.DWORD), ("th32ProcessID", W.DWORD),
                    ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", W.DWORD),
                    ("cntThreads", W.DWORD), ("th32ParentProcessID", W.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", W.DWORD), ("szExeFile", W.WCHAR * 260)]
    k.CreateToolhelp32Snapshot.restype = W.HANDLE
    snap = k.CreateToolhelp32Snapshot(0x2, 0)                   # TH32CS_SNAPPROCESS
    if not snap or snap == W.HANDLE(-1).value:
        return {}
    found, e = {}, ENTRY()
    e.dwSize = ctypes.sizeof(ENTRY)
    try:
        ok = k.Process32FirstW(W.HANDLE(snap), ctypes.byref(e))
        while ok:
            found[e.th32ProcessID] = (e.th32ParentProcessID, e.szExeFile.lower())
            ok = k.Process32NextW(W.HANDLE(snap), ctypes.byref(e))
    finally:
        k.CloseHandle(W.HANDLE(snap))
    return found


def started_at(pid):
    """When a process started, as Unix time, or None."""
    from ctypes import wintypes as W
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = W.HANDLE
    h = k.OpenProcess(0x1000, False, pid)                       # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        t = [ctypes.c_ulonglong() for _ in range(4)]
        if not k.GetProcessTimes(W.HANDLE(h), *[ctypes.byref(x) for x in t]):
            return None
        return t[0].value / 1e7 - 11644473600                   # FILETIME, 1601 UTC -> Unix
    finally:
        k.CloseHandle(W.HANDLE(h))


def under(pid, procs):
    """Every process below pid; Windows reuses pids, so a child must start after its parent."""
    kids, out, todo = {}, [], [pid]
    for p, (pp, _) in procs.items():
        kids.setdefault(pp, []).append(p)
    while todo:
        parent = todo.pop()
        born = started_at(parent) or 0
        for c in kids.get(parent, []):
            if c not in out and c != pid and (started_at(c) or born) >= born:
                out.append(c)
                todo.append(c)
    return out


def servers(procs):
    """claude.exe running the `remote-control` subcommand (not a session's --remote-control flag)."""
    return [pid for pid, (_, exe) in procs.items() if exe == "claude.exe"
            and re.search(r"(^|\s)remote-control(\s|$)", command_line(pid))]


def holds(pid, procs):
    """Why the server at pid can't be bounced now: a task under it, a busy session, a fresh transcript."""
    below = under(pid, procs)
    why = ["running %s (%d)" % (procs[c][1], c) for c in below if procs[c][1] not in OURS]
    # Transcripts of sessions outside the server don't count.
    code, out = claude("agents", "--json")
    rows = []
    if code == 0 and "[" in out:
        try:
            rows = json.loads(out[out.index("["):])
        except ValueError:
            rows = []
    mine = set(below) | {pid}
    elsewhere = {r.get("sessionId") for r in rows if r.get("pid") not in mine}
    why += ["busy: %s" % (r.get("name") or r.get("sessionId", "")[:8])
            for r in rows if r.get("pid") in mine and r.get("status") == "busy"]
    now = time.time()
    for f in TRANSCRIPTS.rglob("*.jsonl") if TRANSCRIPTS.is_dir() else []:
        try:
            age = now - f.stat().st_mtime
        except OSError:
            continue
        if age >= CALM_FOR:
            continue
        # A transcript is <id>.jsonl, and a subagent's sits in <id>/subagents/.
        sid = f.name.split(".")[0]
        if {sid, f.parent.name, f.parent.parent.name} & elsewhere:
            continue
        why.append("written %d min ago: %s" % (age // 60, sid[:8]))
    return why


def start_server():
    STATE.mkdir(parents=True, exist_ok=True)
    none = STATE / "server.in"
    none.touch()
    cwd = str(ROOT_CWD) if ROOT_CWD.is_dir() else None
    with open(none, "rb") as i, open(STATE / "server.out", "ab") as o, open(STATE / "server.err", "ab") as e:
        p = subprocess.Popen([CLAUDE, "remote-control", "--no-create-session-in-dir",
                              "--debug-file", str(STATE / "server.log")],
                             cwd=cwd, stdin=i, stdout=o, stderr=e, close_fds=True,
                             creationflags=NO_WINDOW | getattr(subprocess, "DETACHED_PROCESS", 0))
    return p.pid


def end_tree(pid, procs):
    from ctypes import wintypes as W
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = W.HANDLE
    for p in list(reversed(under(pid, procs))) + [pid]:
        h = k.OpenProcess(0x0001, False, p)                     # PROCESS_TERMINATE
        if h:
            k.TerminateProcess(W.HANDLE(h), 1)
            k.CloseHandle(W.HANDLE(h))


def installed():
    """(mtime of claude.exe, its version), or (None, "")."""
    try:
        when = pathlib.Path(CLAUDE).stat().st_mtime
    except OSError:
        return None, ""
    code, out = claude("--version")
    return when, (out.split()[0] if code == 0 and out else "")


def server_pass(state):
    """One minute's look; state carries what was said last, so only changes are logged."""
    procs = processes()
    up = servers(procs)
    if not up:
        if state.get("said") != "starting":
            log("server: none up; starting the root's server")
        state["said"] = "starting"
        try:
            pid = start_server()
        except OSError as exc:
            return log("server: could not start: %r" % exc)
        time.sleep(5)
        if pid in processes():
            log("server: started in %s (pid %d)" % (ROOT_CWD, pid))
            state["said"] = None
        return
    when, version = installed()
    stale = [pid for pid in up if when and (started_at(pid) or when) < when]
    if not stale:
        if state.get("said"):
            log("server: current%s" % (" (%s)" % version if version else ""))
        state["said"] = None
        return
    for pid in stale:
        why = holds(pid, procs)
        if why:
            line = "server: %d predates %s; held: %s" % (pid, version or "the installed claude", "; ".join(why))
            if state.get("said") != line:
                log(line)
            state["said"] = line
            continue
        log("server: %d predates %s, calm for %d min: bouncing it" % (pid, version or "the installed claude",
                                                                      CALM_FOR // 60))
        end_tree(pid, procs)
        state["said"] = "starting"


def keep_server():
    state = {}
    while True:
        try:
            server_pass(state)
        except Exception as exc:
            log("server: %r" % exc)
        time.sleep(SERVER_EVERY)


def server_status():
    """door.py server: what keep_server sees this minute."""
    procs = processes()
    up = servers(procs)
    when, version = installed()
    print("installed %s%s" % (version or "unknown",
                              time.strftime("  (%Y-%m-%d %H:%M)", time.localtime(when)) if when else ""))
    if not up:
        print("server    none up: the door starts one within a minute")
        return 1
    for pid in up:
        at = started_at(pid)
        print("server    pid %d, started %s, %s" % (pid, time.strftime("%Y-%m-%d %H:%M", time.localtime(at))
                                                   if at else "unknown",
                                                   "current" if not when or not at or at >= when else "stale"))
        why = holds(pid, procs)
        print("calm      %s" % ("yes" if not why else "no: " + "; ".join(why)))
    return 0


def door_url():
    return "http://%s.local:%d/" % (socket.gethostname().lower(), FRONT)


def door_answers():
    """The revision, if the door answers by name, else None."""
    import urllib.request
    try:
        with urllib.request.urlopen(door_url() + "revision", timeout=5) as r:
            return r.read().decode()
    except Exception:
        return None


def status():
    rev = door_answers()
    if rev:
        print("up    %s   revision %s" % (door_url(), rev))
        return 0
    print("down  %s" % door_url())
    print("log   %s" % (STATE / "door.log"))
    return 1


# ----------------------------------------------------------------- broadcast --
# CHANNEL 97, OUT: each place the Live 350 may push the channel, as a switch (machines/broadcast).
def broadcast_hand():
    """cablecast.py, the hand on the box. Reading needs no token; switching needs the one it keeps."""
    sys.path.insert(0, str(ROOT / "machines" / "broadcast"))
    import cablecast
    return cablecast


def youtube_hand():
    """youtube.py: the episodes marked not for YouTube, kept in the broadcast repository."""
    sys.path.insert(0, str(ROOT / "machines" / "broadcast"))
    import youtube
    return youtube


STANDBY_STATE = pathlib.Path.home() / ".local/state/fcpm/broadcast"   # machines/broadcast/standby's


def standby_now(on=None):
    """Our standby on YouTube's backup ingest, where this machine runs it: {name, on, said}, or None.
    Switched by its file (standby.off), which standby reads every two seconds."""
    try:
        said = json.loads((STANDBY_STATE / "standby.json").read_text())
    except (OSError, ValueError):
        return None
    off = STANDBY_STATE / "standby.off"
    if on is not None:
        if on:
            off.unlink(missing_ok=True)
        else:
            off.write_text(time.strftime("%Y-%m-%dT%H:%M:%S%z") + "\n")
    words = {"sending": "Sending to YouTube's backup", "off": "Off: not sent to YouTube",
             "yielded": "Standing aside: %s has the air" % said.get("holder")}
    return {"name": "Standby", "on": not off.exists(), "free": True,
            "said": words.get(said.get("state"), said.get("why") or said.get("state") or "")}


def relay_host():
    """The host whose crew runs the relay (a `youtube` line in its job's services), or None for this machine."""
    import replies
    for services in sorted((ROOT / "machines").glob("*/services")):
        if not any(l.split()[:1] == ["youtube"] for l in services.read_text(encoding="utf-8").splitlines()):
            continue
        if services.parent.name in replies.wears():
            return None
        names = services.parent / "names"
        for line in names.read_text(encoding="utf-8").splitlines() if names.is_file() else []:
            w = line.split("#")[0].split()
            if w[:2] == ["linux", "Hostname"] and len(w) == 3:
                return w[2] + ".local"
    return None


def relay_now(on=None, again=False):
    """Our relay to YouTube's primary ingest: {name, on, again, said}, or None where nothing runs it. Here, switched
    by its files (relay.off, relay.again), which the relay reads every two seconds; on another machine, by its
    relay-door (machines/broadcast/relay-door), which takes a helm's word."""
    host = relay_host()
    if host:
        import urllib.request
        do = {True: "on", False: "off"}.get(on) or ("again" if again else None)
        url = "http://%s:8483/relay" % host
        try:
            req = urllib.request.Request(url, data=json.dumps({"do": do}).encode(),
                                         headers={"Content-Type": "application/json"}) if do else url
            with urllib.request.urlopen(req, timeout=4) as r:
                said = json.loads(r.read())
        except (OSError, ValueError) as e:
            return {"name": "YouTube", "on": True, "free": True, "again": False,
                    "said": "%s's relay did not answer (%s)" % (host.split(".")[0], getattr(e, "reason", e))}
        off = bool(said.get("off"))
    else:
        try:
            said = json.loads((STANDBY_STATE / "relay.json").read_text())
        except (OSError, ValueError):
            return None
        path = STANDBY_STATE / "relay.off"
        if on is not None:
            if on:
                path.unlink(missing_ok=True)
            else:
                path.write_text(time.strftime("%Y-%m-%dT%H:%M:%S%z") + "\n")
        if again and not path.exists():
            (STANDBY_STATE / "relay.again").write_text(time.strftime("%Y-%m-%dT%H:%M:%S%z") + "\n")
        off = path.exists()
    pushing = said.get("state") == "pushing"
    where = " (%s)" % host.split(".")[0] if host else ""
    words = {"pushing": "Sending to YouTube's primary since %s%s" % ((said.get("since") or "")[11:16], where),
             "off": "Off: nothing of ours reaches YouTube's primary"}
    return {"name": "YouTube", "on": not off, "free": True, "again": pushing and not off,
            "said": words.get(said.get("state"), said.get("why") or said.get("state") or "")}


OURS = ("YouTube", "Standby")                    # the cards switched here, without the box


def broadcast_now(name=None, on=None, again=False):
    """{"destinations": [{id, name, on}], "keyed": bool}, or {"why": ...} when the box can't say. Ours,
    where they run here, are the last cards: the relay to YouTube's primary, then the standby."""
    relay = relay_now(on if name == "YouTube" else None, again and name == "YouTube")
    standby = standby_now(on if name == "Standby" else None)
    try:
        hand = broadcast_hand()
        out = {"destinations": hand.push(None if name in OURS else name, on), "keyed": hand.TOKEN.exists()}
    except SystemExit as exc:                    # cablecast.py says what went wrong, then exits
        out = {"why": str(exc.code), "destinations": []}
    except Exception as exc:
        log("broadcast: %r" % exc)
        out = {"why": "the box is not answering", "destinations": []}
    out["destinations"] += [x for x in (relay, standby) if x]
    return out


BROADCAST_JS = """<script>
(function () {
  var list = document.getElementById('dests'), said = document.getElementById('said'), busy = false, was = '';
  function show(d) {
    if (!d) { said.textContent = 'The box is not answering'; return; }
    said.textContent = d.why || (d.keyed ? '' : 'Switching needs the Cablecast key, which this machine does not hold.');
    if (JSON.stringify(d) + busy === was) return;   // redrawn only on a change, so a tap is never lost
    was = JSON.stringify(d) + busy;
    list.textContent = '';
    d.destinations.forEach(function (x) {
      var card = document.createElement('div'), b = document.createElement('b'),
          p = document.createElement('p'), go = document.createElement('button');
      card.className = 'card' + (x.on ? ' on' : '');
      b.textContent = x.name;
      p.textContent = x.said || (x.on ? 'Streaming' : 'Not streaming');
      go.textContent = x.on ? 'Stop' : 'Start';
      go.disabled = busy || !(d.keyed || x.free);
      go.onclick = function () { flip(x.name, {on: !x.on}, x.on ? 'Stopping ' : 'Starting '); };
      card.append(b, p, go);
      if (x.again) {
        var re = document.createElement('button');
        re.textContent = 'Restart';
        re.disabled = busy;
        re.onclick = function () { flip(x.name, {again: true}, 'Restarting '); };
        card.append(re);
      }
      list.append(card);
    });
  }
  function now() {
    if (busy) return;
    fetch('/broadcast/now', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(show)
      .catch(function () { said.textContent = 'This machine is not answering'; });
  }
  function flip(name, ask, doing) {
    busy = true;
    list.querySelectorAll('button').forEach(function (b) { b.disabled = true; });
    said.textContent = doing + name + '...';
    ask.name = name;
    fetch('/broadcast/push', {method: 'POST', headers: {'Content-Type': 'application/json'},
                              body: JSON.stringify(ask)})
      .then(function (r) { return r.json(); })
      .then(function (d) { busy = false; show(d); setTimeout(now, 4000); })
      .catch(function () { busy = false; now(); });
  }
  now(); setInterval(now, 5000);
})();
</script>"""

BROADCAST_CSS = BOARD_CSS + """
.card.on { border-left-color:#3fb950; } .card button:disabled { opacity:.4; cursor:default; }
.card { margin-bottom:1.5em; } .card button + button { margin-left:.6em; }
#said { min-height:1.4em; }
"""


# ---------------------------------------------------------------------- models --
# BAY 1's MODELS: the spread (../production/models/), which are up, and a toggle for each. A toggle is a
# reply, wizard:model+up, set down at this door like any other: production's helm applies it, and any
# other helm passes it there (replies.py, route). The list is what bay 1's server answers, read-only.
MODEL_AT = os.environ.get("FCPM_MODEL_AT", "10.209.1.20:9931")


def models_now():
    """Each model of the spread with its lab, size and state on bay 1's server (loaded, unloaded, or not
    served), and whether that server answered at all."""
    import urllib.request
    import replies
    try:
        with urllib.request.urlopen("http://%s/models" % MODEL_AT, timeout=2) as r:
            listed = {d["id"]: (d.get("status") or {}).get("value") or "loaded" for d in json.load(r).get("data") or []}
        up = True
    except (OSError, ValueError, KeyError, TypeError):
        listed, up = {}, False
    models = []
    for f in sorted((ROOT / "machines" / "production" / "models").glob("*.yml")):
        m = replies.load_yaml(f)
        models.append({"model": f.stem, "lab": m.get("lab"), "params": m.get("params"), "active": m.get("active"),
                       "gb": round((m.get("size") or 0) / 1e9, 1), "why": m.get("why"),
                       "state": listed.get(f.stem)})
    models.sort(key=lambda m: (float(m["params"] or 0), m["model"]))       # a ladder of sizes, smallest first
    holder = replies.holder("wizard:model+up")
    return {"answering": up, "models": models, "at": MODEL_AT,
            "holder": holder[0] if holder else None, "here": bool(holder) and holder[0] in replies.wears()}


def models_page():
    body = """%s<main>
<h2>Bay 1's models</h2>
<p class=dim>Stock models, as their labs made them, for testing what each can do. Tap the ones to be up and
keep the line-up: it goes to the helm of the bay that serves them, which fetches any it lacks (minutes, for a
big one) and serves them. Nothing is up until it is picked. A model up but not asked lately waits on the disk.</p>
<form id=pick data-at="%s"><section id=list></section>
<p><button id=keep>Keep this line-up</button></p></form>
<p class=dim id=said></p></main>%s""" % (masthead("%s &middot; models" % e(socket.gethostname().lower())),
                                         e(revision()), MODELS_JS)
    return shell("Bay 1's models", body, MODELS_CSS)


MODELS_CSS = BOARD_CSS + """
#list { display:grid; grid-template-columns:repeat(auto-fill, minmax(17rem, 1fr)); gap:.6rem; margin:1.2rem 0; }
.model { display:flex; flex-direction:column; gap:.25rem; text-align:left; padding:.9rem 1.1rem; font-weight:400;
  background:var(--slate); color:var(--dim); border:0; border-left:4px solid transparent; cursor:pointer; }
.model b { font-size:1.05rem; color:var(--dim); } .model .why { font-size:.85rem; line-height:1.3; }
.model .state { font-size:.8rem; text-transform:uppercase; letter-spacing:.1em; }
.model.up { border-left-color:var(--signal); color:var(--paper); } .model.up b { color:var(--paper); font-size:1.2rem; }
.model.loaded .state { color:var(--signal); }
#said { min-height:1.4em; }
"""


MODELS_JS = """<script>
(function () {
  var list = document.getElementById('list'), said = document.getElementById('said'), drawn = false;
  function size(m) { return m.active != null && m.active !== m.params ? m.params + 'B, ' + m.active + 'B at work' : m.params + 'B'; }
  function draw(d) {
    if (!drawn) {                                  // drawn once, so a tap is never lost to a refresh
      drawn = true;
      d.models.forEach(function (m) {
        var card = document.createElement('button'), b = document.createElement('b'), p = document.createElement('span'),
            w = document.createElement('span'), s = document.createElement('span');
        card.type = 'button'; card.className = 'model'; card.dataset.model = m.model;
        card.classList.toggle('up', !!m.state);
        b.textContent = m.model; p.textContent = m.lab + ', ' + size(m) + ', ' + m.gb + ' GB';
        w.className = 'why'; w.textContent = m.why || ''; s.className = 'state';
        card.onclick = function () { card.classList.toggle('up'); };
        card.append(b, p, w, s); list.append(card);
      });
    }
    d.models.forEach(function (m) {
      var card = list.querySelector('[data-model="' + m.model + '"]');
      card.classList.toggle('loaded', m.state === 'loaded');
      card.querySelector('.state').textContent = !d.answering ? '' : m.state === 'loaded' ? 'loaded' : m.state ? 'up, on the disk' : '';
    });
    if (!said.dataset.busy) said.textContent = d.answering ? '' : "Bay 1's model server is not answering. A line-up kept now waits for its helm.";
  }
  function now() { fetch('/models/now', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(draw).catch(function () {}); }
  function hex(n) { var a = new Uint8Array(n); crypto.getRandomValues(a); return Array.from(a, function (x) { return ('0' + x.toString(16)).slice(-2); }).join(''); }
  function iso(d) {
    var o = -d.getTimezoneOffset(), p = function (n) { return ('0' + Math.floor(Math.abs(n))).slice(-2); };
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes()) + ':' +
      p(d.getSeconds()) + (o >= 0 ? '+' : '-') + p(o / 60) + ':' + p(o % 60);
  }
  function follow(name, tries) {
    fetch('/drop/' + name, {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (w) {
      var s = w.state;
      said.textContent = s === 'applied' ? 'Kept: ' + w.why : s === 'routed' ? 'Passed on ' + w.why + '.' :
        s === 'held' ? 'Held: ' + w.why : s === 'inbox' && w.why ? 'Waiting ' + w.why + '; it goes when that helm answers.' :
        'Set down; read within 20 seconds...';
      if ((s === 'inbox' || !s) && tries > 0) setTimeout(function () { follow(name, tries - 1); }, 3000);
      else delete said.dataset.busy;
    });
  }
  document.getElementById('pick').onsubmit = function (ev) {
    ev.preventDefault();
    var up = Array.from(list.querySelectorAll('.model.up'), function (b) { return b.dataset.model; });
    var reply = {schema: 'fcpm.reply/v0', wizard: 'wizard:model+up', at: this.dataset.at, issued: iso(new Date()),
                 nonce: hex(16), up: up};
    said.dataset.busy = 1; said.textContent = 'Keeping ' + up.join(', ') + '...';
    fetch('/drop', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(reply)})
      .then(function (r) { return r.json(); }).then(function (k) { follow(k.kept, 20); })
      .catch(function () { said.textContent = 'This machine is not answering'; delete said.dataset.busy; });
  };
  now(); setInterval(now, 10000);
})();
</script>"""


# -------------------------------------------------------------------- workshed --
# THE WORKSHED (../workshed.py, docs/workshed.md): each worktree someone is working in, its port, whether it is
# up, and its site's pages, the changed ones first. Shown to all; started, stopped and made from this computer
# only, since what it serves is on localhost and answers to nobody else.
def machines_module(name):
    """A tool in machines/ (workshed, consoles, places), imported without leaving __pycache__ there."""
    if str(ROOT / "machines") not in sys.path:
        sys.path.append(str(ROOT / "machines"))
    was, sys.dont_write_bytecode = sys.dont_write_bytecode, True   # machines/ holds only profiles (test_binding)
    try:
        return importlib.import_module(name)
    finally:
        sys.dont_write_bytecode = was


def shed():
    return machines_module("workshed")


def workshed_now(here=False):
    d = shed().everything()
    if not here:                                                # where things are on the disk is this computer's business
        for k in ("log", "node", "engine"):
            d[k] = "here" if d[k] else ""
        d["sheds"] = {k: "here" for k in d["sheds"]}
        for w in d["worktrees"]:
            w["path"] = ""
    d["here"] = here
    return d


def workshed_do(ask):
    """A board button: start, stop or make one. Says what happened in a sentence, as the verb does."""
    import contextlib
    import io
    w = shed()
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            if ask.get("do") == "start":
                w.start(str(ask["name"]))
            elif ask.get("do") == "stop":
                w.stop(str(ask["name"]))
            elif ask.get("do") == "new":
                w.new(str(ask["branch"]).strip())
            else:
                return {"ok": False, "said": "asks for start, stop or new"}
    except w.Wrong as exc:
        return {"ok": False, "said": str(exc)}
    except (KeyError, TypeError):
        return {"ok": False, "said": "asks for a name (or a branch, for new)"}
    log("workshed: %s %s, from the board" % (ask.get("do"), ask.get("name") or ask.get("branch")))
    return {"ok": True, "said": said.getvalue().strip()}


def workshed_page(here=False):
    make = """<form id=new class=new><label>Something new to work on: <input name=branch required
pattern="[A-Za-z0-9][A-Za-z0-9._\\-]*" placeholder="meet-photos, christmas, ..."></label>
<button>Make a worktree for it</button></form>""" if here else ""
    body = """%s<main>
<h2>Workshed</h2>
<p class=dim>Each card is a worktree: a copy of a site on its own branch, kept for as long as someone works in it.
Start one and it is built whole and served on its own port, here on this computer, and built again each time a
file in it is saved. Its pages are listed with the ones its branch changes first. %s</p>
%s<section id=list></section>
<p class=dim id=said></p>
<p class=dim>From a terminal: <code>fcpm workshed</code>, and <code>fcpm workshed check NAME</code> for what is
done and what is wrong, a line each. Everything done is on the workshed's log (<code>fcpm workshed log</code>).</p>
</main>%s""" % (masthead("%s &middot; workshed" % e(socket.gethostname().lower())),
                "" if here else "Its pages open on this computer only, so starting and opening them is done there.",
                make, WORKSHED_JS)
    return shell("Workshed", body, WORKSHED_CSS)


WORKSHED_CSS = BOARD_CSS + """
#list { display:grid; grid-template-columns:repeat(auto-fill, minmax(22rem, 1fr)); gap:.8rem; margin:1.2rem 0; }
.wt { display:flex; flex-direction:column; gap:.4rem; padding:1rem 1.2rem; background:var(--slate); color:var(--dim);
  border-left:4px solid transparent; }
.wt.up { border-left-color:var(--signal); color:var(--paper); }
.wt h3 { margin:0; font-size:1.3rem; color:var(--paper); } .wt .where { font-size:.85rem; }
.wt .state { font-size:.8rem; text-transform:uppercase; letter-spacing:.1em; }
.wt.up .state { color:var(--signal); } .wt .wrong { color:#ff7b72; }
.wt .acts { display:flex; gap:.5rem; flex-wrap:wrap; } .wt .acts a, .wt .acts button { font-size:.95rem; }
.wt ul { list-style:none; margin:.2rem 0 0; padding:0; columns:2; font-size:.9rem; }
.wt li { break-inside:avoid; } .wt li.changed a, .wt li.changed span { color:var(--signal); font-weight:700; }
.wt a { color:inherit; } .wt.up a { color:var(--paper); }
.new { display:flex; gap:.6rem; align-items:end; flex-wrap:wrap; margin:1rem 0; }
.new input { font:inherit; padding:.4rem .6rem; min-width:16rem; }
#said { min-height:1.4em; }
"""


WORKSHED_JS = """<script>
(function () {
  var list = document.getElementById('list'), said = document.getElementById('said'), here = false;
  function el(tag, cls, text) { var x = document.createElement(tag); if (cls) x.className = cls; if (text != null) x.textContent = text; return x; }
  function ask(body) {
    said.textContent = body.do === 'new' ? 'Making ' + body.branch + '...' : (body.do === 'start' ? 'Starting ' : 'Stopping ') + body.name + '...';
    return fetch('/workshed/do', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})
      .then(function (r) { return r.json(); }).then(function (k) { said.textContent = k.said; now(); })
      .catch(function () { said.textContent = 'This machine is not answering'; });
  }
  function card(w) {
    var c = el('article', 'wt' + (w.running ? ' up' : ''));
    c.append(el('h3', null, w.branch), el('span', 'where', w.shed + ' / ' + w.repo + (w.port ? ', port ' + w.port : '')));
    c.append(el('span', 'state', w.running ? (w.ok === false ? 'up, but its build failed' : 'up') : 'stopped'));
    if (w.running && w.ok === false) c.append(el('span', 'wrong', w.error));
    if (w.gaps && w.gaps.length) c.append(el('span', 'wrong', 'Not built as the real site would be: ' + w.gaps.join('; ')));
    var bits = [];
    if (w.ahead) bits.push(w.ahead + ' commit' + (w.ahead === 1 ? '' : 's') + ' past main');
    if (w.behind) bits.push(w.behind + ' behind main');
    if (w.dirty) bits.push('changes not committed');
    if (w.let_go) bits.push(w.let_go === 'landed' ? 'landed in main, and the origin let its branch go' : 'the origin let its branch go, with commits main does not have as they are');
    if (w.changed_other.length) bits.push(w.changed_other.length + ' other file' + (w.changed_other.length === 1 ? '' : 's') + ' changed');
    c.append(el('span', null, bits.length ? bits.join(', ') : 'the same as main'));
    var acts = el('div', 'acts');
    if (w.running) { var o = el('a', null, 'Open'); o.href = w.url; o.target = '_blank'; acts.append(o); }
    if (here && w.site) {
      var b = el('button', null, w.running ? 'Stop' : 'Start');
      b.onclick = function () { b.disabled = true; ask({do: w.running ? 'stop' : 'start', name: w.name}); };
      acts.append(b);
    }
    c.append(acts);
    if (w.pages.length) {
      var ul = el('ul'), changed = {};
      w.changed_pages.forEach(function (u) { changed[u] = 1; });
      w.pages.slice().sort(function (a, b) { return (changed[b.url] || 0) - (changed[a.url] || 0); }).forEach(function (p) {
        var li = el('li', changed[p.url] ? 'changed' : ''), a = el(w.running ? 'a' : 'span', null, p.title || p.url);
        if (w.running) { a.href = 'http://localhost:' + w.port + p.url; a.target = '_blank'; }
        a.title = p.url; li.append(a); ul.append(li);
      });
      c.append(ul);
    }
    return c;
  }
  function draw(d) {
    here = d.here;
    list.replaceChildren.apply(list, d.worktrees.map(card));
    if (!d.worktrees.length) list.append(el('p', 'dim', 'Nothing in the workshed yet.'));
    if (!d.engine || !d.node) said.textContent = 'This computer cannot build sites yet: fcpm workshed check says what is missing.';
  }
  function now() { fetch('/workshed/now', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(draw).catch(function () {}); }
  var form = document.getElementById('new');
  if (form) form.onsubmit = function (ev) { ev.preventDefault(); ask({do: 'new', branch: form.branch.value}).then(function () { form.reset(); }); };
  now(); setInterval(now, 5000);
})();
</script>"""


# ---------------------------------------------------------------------- origin --
# THE ORIGIN'S FACE: everything origin.local holds, read through its door in one look (`look`), and traffic orders:
# a branch ordered to land goes into main on the origin's next ten-minute beat, in turn (machines/origin/traffic.py).
ORIGIN_LOOK = {"at": 0.0, "d": None}
ORIGIN_LOCK = threading.Lock()


def origin_door(*words, timeout=30):
    """Words to the origin's door, by this machine's key for its git account (as origin_dev)."""
    return subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10",
                           os.environ.get("FCPM_ORIGIN_SSH") or "fcpm-origin", *words],
                          capture_output=True, text=True, timeout=timeout)


def origin_now(fresh=False):
    """The origin's reading, asked again when it is older than 20 s (or fresh), one asking at a time."""
    with ORIGIN_LOCK:
        if fresh or ORIGIN_LOOK["d"] is None or time.time() - ORIGIN_LOOK["at"] > 20:
            try:
                r = origin_door("look", timeout=120)
                d = json.loads(r.stdout) if r.returncode == 0 else {"said": (r.stderr or "").strip()[-300:]}
            except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                d = {"said": "origin.local did not answer (%s)" % exc.__class__.__name__}
            if "said" in d and ORIGIN_LOOK["d"] and "repos" in ORIGIN_LOOK["d"]:
                d = dict(ORIGIN_LOOK["d"], said=d["said"])          # the last good reading, and why it is not newer
            ORIGIN_LOOK.update(at=time.time(), d=d)
        return dict(ORIGIN_LOOK["d"], universes=origin_universes())


def origin_universes():
    """Our origin-shaped branches (../places.py), each with the repositories it pins: what the page is drawn for."""
    try:
        places = machines_module("places")
        return [{"name": b, "pins": {r: sha for r, (sha, _) in (places.pins(b) or {}).items()}} for b in places.origins()]
    except Exception as exc:
        log("origin: the universes could not be read: %r" % exc)
        return []


def origin_order(verb, ask):
    """A traffic order from the page: land a branch as it was seen, or hold it. Says how it went in a sentence."""
    try:
        repo, branch = str(ask["repo"]), str(ask["branch"])
        words = [verb, repo, branch] + ([str(ask["tip"])] if verb == "land" else [])
    except (KeyError, TypeError):
        return {"ok": False, "said": "asks for a repo, a branch%s" % (" and its commit" if verb == "land" else "")}
    if not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", w) for w in words):
        return {"ok": False, "said": "that is not a branch here"}
    try:
        r = origin_door(*words)
    except (OSError, subprocess.TimeoutExpired):
        return {"ok": False, "said": "origin.local did not answer"}
    said = (r.stdout if r.returncode == 0 else r.stderr).strip().removeprefix("origin: ")
    log("origin: %s %s %s, %s" % (verb, repo, branch, said))
    return {"ok": r.returncode == 0, "said": said, "now": origin_now(fresh=True)}


def origin_page():
    body = """%s<main class=origin>
<nav class=side id=side aria-label="Universes"></nav>
<section id=pane><p class=dim id=said></p><div id=view></div></section>
</main>%s""" % (masthead("%s &middot; origin" % e(socket.gethostname().lower())), ORIGIN_JS)
    return shell("Origin", body, ORIGIN_CSS)


ORIGIN_CSS = BOARD_CSS + """
main.origin { display:grid; grid-template-columns:16rem minmax(0, 1fr); gap:2rem; align-items:start; max-width:none; }
.side { display:flex; flex-direction:column; position:sticky; top:1rem; }
.side a { display:flex; justify-content:space-between; gap:.5rem; padding:.2rem .6rem; color:var(--dim); text-decoration:none;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.side a:hover { color:var(--paper); } .side a.on { color:var(--paper); background:var(--slate); }
.side a.u { font-size:1.1rem; } .side a.u.on { border-left:3px solid var(--signal); }
.side h5 { margin:.8rem .6rem .1rem; font-size:.7rem; letter-spacing:.1em; text-transform:uppercase; color:var(--dim); }
.side .r { padding-left:1.2rem; }
.badge { font-size:.75rem; display:flex; gap:.35rem; } .badge .w { color:var(--signal); font-weight:700; }
.grid { width:100%; border-collapse:collapse; font-variant-numeric:tabular-nums; }
.grid th { text-align:left; font-weight:400; font-size:.7rem; letter-spacing:.1em; text-transform:uppercase; color:var(--dim);
  padding:.3rem .6rem; border-bottom:1px solid rgba(255,255,255,.12); }
.grid td { padding:.3rem .6rem; border-bottom:1px solid rgba(255,255,255,.05); color:var(--paper); white-space:nowrap; }
.grid td.t { white-space:normal; color:var(--dim); } .grid tr.dim td { color:var(--dim); }
.grid a { color:inherit; } .grid .n { text-align:right; } .grid button { font-size:.85rem; padding:.1rem .6rem; }
.collides, .grid td.collides { color:#ff7b72; } .grid td.held, .grid td.unrelated { color:var(--dim); }
.waiting, .grid td.waiting { color:var(--signal); font-weight:700; }
.top { display:flex; gap:1.5rem; align-items:baseline; margin:0 0 1rem; color:var(--dim); }
.top h2 { margin:0; color:var(--paper); }
.tape { list-style:none; margin:0 0 1.2rem; padding:0; } .tape li { display:flex; gap:.7rem; padding:.15rem 0; }
.tape b { min-width:1.2rem; color:var(--dim); font-size:.85rem; } .tape b.ready { color:var(--paper); font-size:1.1rem; }
#said { min-height:1.4em; margin:0; }
@media (max-width:50rem) { main.origin { grid-template-columns:1fr; } .side { position:static; } }
"""


ORIGIN_JS = """<script>
(function () {
  var side = document.getElementById('side'), view = document.getElementById('view'), said = document.getElementById('said'), last = null;
  function el(tag, cls, text) { var x = document.createElement(tag); if (cls) x.className = cls; if (text != null) x.textContent = text; return x; }
  function clock(at) { return new Date(at).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'}); }
  function when(t) {
    var d = new Date(t * 1000), days = (Date.now() - d) / 864e5;
    return days < 1 ? clock(d) : days < 7 ? d.toLocaleDateString([], {weekday: 'short'}) : d.toLocaleDateString([], {month: 'short', day: 'numeric'});
  }
  function here() { var q = new URLSearchParams(location.search); return {u: q.get('u') || '', r: q.get('r') || ''}; }
  function href(u, r) { var q = new URLSearchParams(); if (u) q.set('u', u); if (r) q.set('r', r); return '?' + q.toString(); }
  function link(cls, text, u, r, on) {
    var a = el('a', cls + (on ? ' on' : '')); a.href = href(u, r);
    a.onclick = function (ev) { ev.preventDefault(); history.pushState(null, '', a.href); draw(); };
    a.append(el('span', null, text)); return a;
  }
  function open(b) { return !b.library; }
  function tally(repo, waiting) {
    var r = repo || {branches: []}, o = r.branches.filter(open);
    return {clean: o.filter(function (b) { return b.lands === 'clean'; }).length,
            collides: o.filter(function (b) { return b.lands === 'collides'; }).length,
            waiting: waiting.filter(function (w) { return w.repo === r.repo; }).length, open: o.length};
  }
  function badge(t) {
    var s = el('span', 'badge');
    if (t.waiting) s.append(el('span', 'w', t.waiting));
    if (t.clean) s.append(el('span', null, t.clean));
    return s;
  }
  function ask(verb, body) {
    said.textContent = verb === 'land' ? 'ordering ' + body.branch : 'holding ' + body.branch;
    fetch('/origin/' + verb, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})
      .then(function (r) { return r.json(); }).then(function (k) { if (k.now) last = k.now; draw(); said.textContent = k.said; })
      .catch(function () { said.textContent = 'not answering'; });
  }
  function table(heads) {
    var t = el('table', 'grid'), tr = el('tr');
    heads.forEach(function (h) { tr.append(el('th', /^[+\\u2212#]/.test(h) ? 'n' : null, h)); });
    t.append(tr); return t;
  }
  function row(t, cells, cls) {
    var tr = el('tr', cls || null);
    cells.forEach(function (c) { var td = el('td', c && c.cls || null); if (c && c.node) td.append(c.node); else td.textContent = c && c.text != null ? c.text : (c == null ? '' : c); if (c && c.title) td.title = c.title; tr.append(td); });
    t.append(tr); return tr;
  }
  function tape(lines) {
    var ul = el('ul', 'tape');
    lines.forEach(function (t) { var li = el('li'); li.append(el('b', /^[A-Z]/.test(t[0]) ? 'ready' : '', t[0]), el('span', null, t[1])); ul.append(li); });
    return ul;
  }
  function universe(d, u) {
    var byRepo = {};
    d.repos.forEach(function (r) { byRepo[r.repo] = r; });
    return Object.keys(u.pins).sort(function (a, b) { return a.toLowerCase() < b.toLowerCase() ? -1 : 1; })
      .map(function (k) { return {name: k, pin: u.pins[k], repo: byRepo[k]}; });
  }
  function drawSide(d, at) {
    side.replaceChildren();
    d.universes.forEach(function (u) {
      side.append(link('u', u.name, u.name, '', at.u === u.name && !at.r));
      if (at.u !== u.name) return;
      var owner = null;
      universe(d, u).forEach(function (x) {
        var parts = x.name.split('/');
        if (parts[0] !== owner) { owner = parts[0]; side.append(el('h5', null, owner)); }
        var a = link('r', parts[1], u.name, x.name, at.r === x.name);
        a.append(badge(tally(x.repo, d.waiting))); side.append(a);
      });
    });
  }
  function top(d, title) {
    var h = el('div', 'top');
    h.append(el('h2', null, title), el('span', null, 'next ' + clock(d.next_beat)));
    if (d.waiting.length) h.append(el('span', 'waiting', d.waiting.length + ' waiting'));
    if (d.said) h.append(el('span', 'collides', d.said));
    return h;
  }
  function drawUniverse(d, u) {
    var t = table(['repository', 'pin', 'main', '#', '+', '\\u00d7', 'waiting']);
    universe(d, u).forEach(function (x) {
      var r = x.repo, c = tally(r, d.waiting), parts = x.name.split('/');
      var a = el('a', null, parts[1]); a.href = href(u.name, x.name);
      a.onclick = function (ev) { ev.preventDefault(); history.pushState(null, '', a.href); draw(); };
      row(t, [{node: a, title: x.name}, x.pin.slice(0, 7), r ? (r.main === x.pin ? '=' : (r.main || '').slice(0, 7)) : '\\u2205',
              {text: r && r.tape ? r.tape.length : '', cls: 'n'}, {text: c.clean || '', cls: 'n'},
              {text: c.collides || '', cls: 'n collides'}, {text: c.waiting || '', cls: 'waiting'}],
          r && (c.open || (r.tape && r.tape.length)) ? null : 'dim');
    });
    view.replaceChildren(top(d, u.name), t);
  }
  function drawRepo(d, u, name) {
    var r = d.repos.filter(function (x) { return x.repo === name; })[0], pin = u.pins[name] || '';
    var parts = [top(d, name)];
    if (!r) { view.replaceChildren(top(d, name)); said.textContent = 'not on the origin'; return; }
    var head = table(['pin', 'main', 'github']);
    row(head, [pin.slice(0, 7), r.main === pin ? '=' : (r.main || '').slice(0, 7),
               r.began_here ? 'here only' : !r.github ? '' : (r.github.ours_ahead || r.github.theirs_ahead) ? '\\u2191' + r.github.ours_ahead + ' \\u2193' + r.github.theirs_ahead : '=']);
    parts.push(head, el('p'));
    if (r.tape && r.tape.length) parts.push(tape(r.tape));
    var waiting = {};
    d.waiting.forEach(function (w, i) { if (w.repo === name) waiting[w.branch] = i + 1; });
    var t = table(['branch', '+', '\\u2212', 'lands', 'issues', 'last', 'by', '']);
    r.branches.filter(open).forEach(function (b) {
      var act = null, w = waiting[b.name];
      if (w) {
        act = el('span'); act.append(el('span', 'waiting', '#' + w + ' '));
        var h = el('button', null, 'Hold'); h.onclick = function () { h.disabled = true; ask('hold', {repo: name, branch: b.name}); }; act.append(h);
      } else if (b.lands === 'clean') {
        act = el('button', null, 'Land'); act.onclick = function () { act.disabled = true; ask('land', {repo: name, branch: b.name, tip: b.tip}); };
      }
      row(t, [{text: b.name, title: b.said}, {text: b.ahead || '', cls: 'n'}, {text: b.behind || '', cls: 'n'},
              {text: b.lands, cls: b.lands, title: (b.conflicts || []).join('\\n')},
              {text: (b.issues || []).length || '', cls: 'n', title: (b.issues || []).join('\\n')},
              when(b.when), b.author, act ? {node: act} : ''], b.lands === 'held' ? 'dim' : null);
    });
    parts.push(t);
    var lib = r.branches.filter(function (b) { return b.library; });
    if (lib.length) {
      var l = table(["library's", 'last']);
      lib.forEach(function (b) { row(l, [{text: b.name, title: b.said}, when(b.when)], 'dim'); });
      parts.push(el('p'), l);
    }
    var done = d.done.filter(function (o) { return o.repo === name; });
    if (done.length) {
      var o = table(['at', 'branch', 'done']);
      done.slice().reverse().forEach(function (x) { row(o, [clock(x.at), x.branch, {text: x.done || x.order, title: x.said || '', cls: x.done === 'landed' ? null : 'collides'}]); });
      parts.push(el('p'), o);
    }
    view.replaceChildren.apply(view, parts);
  }
  function draw() {
    var d = last, at = here();
    if (!d) return;
    if (!d.repos) { said.textContent = d.said || 'the origin has not answered yet'; return; }
    drawSide(d, at);
    var u = d.universes.filter(function (x) { return x.name === at.u; })[0];
    if (!u) { view.replaceChildren(); return; }
    if (at.r) drawRepo(d, u, at.r); else drawUniverse(d, u);
  }
  function now() { fetch('/origin/now', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (d) { last = d; draw(); }).catch(function () {}); }
  window.addEventListener('popstate', draw);
  now(); setInterval(now, 30000);
})();
</script>"""


# --------------------------------------------------------------------- library --
# THE LIBRARY'S SEARCH: pick a shed, give words in any order, get every file in its worktrees that holds them all,
# as a list. A fact in a file read here is itself a search, so one thing leads to the next. docs/workshed.md, Search.
def library_words(q):
    import shlex
    try:
        return shlex.split(q or "")
    except ValueError:
        return (q or "").split()


def library_where(q, wheres):
    """Where a search is kept to: asked for (where=, or the older shed=), else the library shed, else the first."""
    asked = q.get("where") or ("shed:" + q["shed"] if q.get("shed") else "")
    known = [w["where"] for w in wheres]
    return asked if asked in known else ("shed:library" if "shed:library" in known else (known[0] if known else ""))


def library_search(q):
    wheres = shed().wheres()
    where = library_where(q, wheres)
    if not where:
        return {"wheres": [], "where": "", "hits": [], "total": 0, "files": 0, "words": [], "said": "Nothing here to search yet."}
    try:
        d = shed().search(where, library_words(q.get("q")))
    except shed().Wrong as exc:
        return {"wheres": wheres, "where": where, "hits": [], "total": 0, "files": 0, "words": [], "said": str(exc)}
    d["wheres"] = wheres
    return d


def library_label(d):
    """The picked place as a sentence says it: the shed's name, or the repository and branch."""
    for w in d["wheres"]:
        if w["where"] == d["where"]:
            return w["label"] if w["group"] == "Worksheds" else "%s, %s" % (w["where"].split(":", 1)[1].split("@")[0], w["label"])
    return d["where"]


def library_said(d):
    if d.get("said"):
        return d["said"]
    more = ", the first %d" % len(d["hits"]) if d["total"] > len(d["hits"]) else ""
    return "%d of %d in %s%s, %d ms" % (d["total"], d["files"], library_label(d), more, d.get("ms", 0))


def library_also(h):
    n = len(h.get("also") or ())
    return " (and %d other branch%s)" % (n, "" if n == 1 else "es") if n else ""


def library_hit(d, h):
    """One hit as the page lists it; the script draws the same."""
    import urllib.parse
    href = "/library/read?" + urllib.parse.urlencode({"where": d["where"], "tree": h["tree"], "path": h["path"]})
    def lit(line):
        low, marks, at, out = line.lower(), [], 0, ""
        for w in d["words"]:
            i = low.find(w)
            if i >= 0:
                marks.append((i, i + len(w)))
        for a, b in sorted(marks):
            if a >= at:
                out += e(line[at:a]) + "<mark>" + e(line[a:b]) + "</mark>"
                at = b
        return out + e(line[at:])
    more = ' <i>+%d</i>' % h["more"] if h.get("more") else ""
    lines = '<span class=ln>%s%s</span>' % (" &middot; ".join(lit(x) for x in h["lines"]), more) if h["lines"] else ""
    return '<li><a href="%s">%s</a><span class=at>%s &middot; %s%s</span>%s</li>' % (
        e(href), e(h["title"]), e(h["branch"]), e(h["object"]), e(library_also(h)), lines)


def library_options(d):
    """The picker: each shed, then each mirrored repository's branches, grouped."""
    out, group = [], None
    for w in d["wheres"]:
        if w["group"] != group:
            out.append(("</optgroup>" if group else "") + '<optgroup label="%s">' % e(w["group"]))
            group = w["group"]
        out.append('<option value="%s"%s>%s</option>' % (e(w["where"]), " selected" if w["where"] == d["where"] else "", e(w["label"])))
    return "".join(out) + ("</optgroup>" if group else "")


def library_page(q):
    d = library_search(q)
    body = """%s<main>
<form id=ask class=ask role=search action="/library/"><select name=where aria-label="Where to look">%s</select>
<input name=q type=search autofocus autocomplete=off value="%s" placeholder="words, any order: route 14 park" aria-label="Words">
</form>
<p class=dim id=said>%s</p>
<ol id=hits class=hits>%s</ol>
</main>%s""" % (masthead("%s &middot; library" % e(socket.gethostname().lower())), library_options(d), e(q.get("q") or ""),
                e(library_said(d)), "".join(library_hit(d, h) for h in d["hits"]), LIBRARY_JS)
    return shell("Library", body, LIBRARY_CSS)


def library_read(q):
    import urllib.parse
    where, path = q.get("where") or ("shed:" + q["shed"] if q.get("shed") else ""), q.get("path", "")
    tree = q.get("tree") or q.get("wt", "")
    try:
        text = shed().read(tree, path)
    except shed().Wrong as exc:
        return shell("Library", "%s<main><p>%s</p></main>" % (masthead("library"), e(str(exc))), LIBRARY_CSS)
    def find(v):
        return "/library/?" + urllib.parse.urlencode({"where": where, "q": v})
    things = path.endswith(".scopes") or "." not in path.rsplit("/", 1)[-1]
    out = []
    for line in text.splitlines()[:3000]:
        m = re.match(r"^(\s*(?:-\s+|[A-Za-z][\w ]*:\s+))(.+)$", line)
        if things and line.strip() and not line.startswith("#"):
            p = machines_module("scopes").parts(line.strip())
            ask = " ".join(p[-2:]) if len(p) > 1 else p[0]
            href = p[-1] if re.match(r"https?://", p[-1]) else find(ask)                 # an address goes there
            out.append('<a href="%s">%s</a>' % (e(href), e(line)))
        elif path.endswith((".yml", ".yaml")) and m:
            v = m.group(2).strip().strip('"')
            link = ('<a href="%s" rel=noopener>%s</a>' % (e(v), e(v)) if re.match(r"https?://", v)
                    else '<a href="%s">%s</a>' % (e(find(v)), e(m.group(2))))
            out.append(e(m.group(1)) + link)
        else:
            out.append(e(line))
    branch = tree.split("@", 1)[-1].replace("~", "/")
    head = '<p class=dim><a href="/library/?%s">%s</a> &middot; %s:%s</p>' % (
        e(urllib.parse.urlencode({"where": where})), e(where.partition(":")[2] or "library"), e(branch), e(path))
    return shell(path.rsplit("/", 1)[-1], "%s<main>%s<pre class=read>%s</pre></main>" % (
        masthead("library"), head, "\n".join(out)), LIBRARY_CSS)


LIBRARY_CSS = BOARD_CSS + """
main { gap:.8rem; }
.ask { display:flex; gap:.5rem; position:sticky; top:0; background:var(--ink); padding:.6rem 0; }
.ask input, .ask select { font:inherit; padding:.45rem .6rem; background:var(--slate); color:var(--paper); border:0; }
.ask input { flex:1; min-width:0; font-size:1.1rem; }
#said { margin:0; min-height:1.2em; font-size:.85rem; font-variant-numeric:tabular-nums; }
.hits { list-style:none; margin:0; padding:0; background:var(--slate); }
.hits li { padding:.4rem .8rem; } .hits li + li { border-top:1px solid var(--ink); }
.hits a { color:var(--paper); font-weight:650; text-decoration:none; } .hits a:hover { text-decoration:underline; }
.hits .at { color:var(--dim); font-size:.78rem; margin-left:.5rem; overflow-wrap:anywhere; }
.hits .ln { display:block; color:var(--soft); font-size:.82rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.hits mark { background:none; color:var(--signal); font-weight:700; } .hits i { color:var(--dim); font-style:normal; }
.read { margin:0; padding:1rem; background:var(--slate); color:var(--soft); white-space:pre-wrap; font-size:.9rem;
  overflow-wrap:anywhere; } .read a { color:var(--paper); }
.dim a { color:var(--paper); }
"""


LIBRARY_JS = """<script>
(function () {
  var form = document.getElementById('ask'), hits = document.getElementById('hits'), said = document.getElementById('said');
  var params = new URLSearchParams(location.search), timer = null, asked = 0;
  function el(tag, cls, text) { var x = document.createElement(tag); if (cls) x.className = cls; if (text != null) x.textContent = text; return x; }
  function lit(span, line, words) {
    var low = line.toLowerCase(), at = 0, marks = [];
    words.forEach(function (w) { var i = low.indexOf(w); if (i >= 0) marks.push([i, i + w.length]); });
    marks.sort(function (a, b) { return a[0] - b[0]; }).forEach(function (m) {
      if (m[0] < at) return;
      span.append(line.slice(at, m[0]), el('mark', null, line.slice(m[0], m[1]))); at = m[1];
    });
    span.append(line.slice(at));
  }
  function draw(d) {
    var opt = form.where.options[form.where.selectedIndex];
    said.textContent = d.said || (d.total + ' of ' + d.files + ' in ' + (opt ? opt.textContent : d.where) + (d.total > d.hits.length ? ', the first ' + d.hits.length : '') + ', ' + d.ms + ' ms');
    hits.replaceChildren.apply(hits, d.hits.map(function (h) {
      var li = el('li'), a = el('a', null, h.title);
      a.href = '/library/read?' + new URLSearchParams({where: d.where, tree: h.tree, path: h.path});
      var n = (h.also || []).length;
      li.append(a, el('span', 'at', h.branch + ' \u00b7 ' + h.object + (n ? ' (and ' + n + ' other branch' + (n === 1 ? '' : 'es') + ')' : '')));
      if (h.lines.length) {
        var ln = el('span', 'ln');
        h.lines.forEach(function (l, i) { if (i) ln.append(' \u00b7 '); lit(ln, l, d.words); });
        if (h.more) ln.append(' ', el('i', null, '+' + h.more));
        li.append(ln);
      }
      return li;
    }));
  }
  function ask() {
    var n = ++asked, q = {where: form.where.value, q: form.q.value};
    history.replaceState(null, '', '?' + new URLSearchParams(q));
    fetch('/library/search?' + new URLSearchParams(q), {cache: 'no-store'}).then(function (r) { return r.json(); })
      .then(function (d) { if (n === asked) draw(d); }).catch(function () { said.textContent = 'This machine is not answering'; });
  }
  form.onsubmit = function (ev) { ev.preventDefault(); ask(); };
  form.q.oninput = function () { clearTimeout(timer); timer = setTimeout(ask, 120); };
  form.where.onchange = ask;
})();
</script>"""


# ---------------------------------------------------------------------- deploy --
# THE SITE's DEPLOY: what fcpublicmedia.org serves, our origin's main, this checkout, and one button that names
# our origin's main. The button is a reply, wizard:site+deploy, set down here like any other: the helm whose job
# holds it runs machines/deploy-site on that commit, only if its checkout is our origin's main when it asks; any other
# helm passes it there (replies.py, route). Nothing here asks GitHub. docs/site.md, Deploy.
LIVE_AT = os.environ.get("FCPM_LIVE_AT", "https://fcpublicmedia.org/")
_origin = {"at": 0.0, "seen": None, "lock": threading.Lock()}


def origin_seen():
    """Our origin's main and the branches waiting on it, asked at most every 15 seconds: by the origin door's
    `look` where this checkout's origin is that door (host:/srv/origin/<owner>/<repo>), else main alone."""
    import replies
    with _origin["lock"]:
        if time.time() - _origin["at"] < 15:
            return _origin["seen"]
        url = replies.origin_url()
        seen = {"url": url, "asked": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "main": None}
        door = re.fullmatch(r"([^/:]+):/srv/origin/([^/]+/[^/]+?)(?:\.git)?", url or "")
        if door:
            try:
                r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", door.group(1), "look",
                                    door.group(2)], capture_output=True, text=True, timeout=30)
                d = json.loads(r.stdout)
                repo = d["repos"][0]
                seen.update(main=repo.get("main"), github=repo.get("github"), next_beat=d.get("next_beat"),
                            waiting=[{"name": b["name"], "by": b.get("author"), "said": b.get("said"),
                                      "ahead": b.get("ahead"), "behind": b.get("behind"), "lands": b.get("lands")}
                                     for b in repo.get("branches") or []
                                     if not b.get("library") and b.get("lands") != "unrelated"])
            except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, IndexError):
                pass
        if not seen["main"]:
            seen["main"] = replies.origin_main()
        _origin["at"], _origin["seen"] = time.time(), seen
        return seen


def against(full, main):
    """This checkout beside our origin's main: same, behind (n), missing (not fetched yet), ahead (n), apart."""
    import replies
    git = lambda *a: subprocess.run(["git", "-C", str(replies.ROOT)] + list(a), capture_output=True, text=True)
    if not main:
        return {"state": "unknown"}
    if main == full:
        return {"state": "same"}
    if git("cat-file", "-e", main + "^{commit}").returncode != 0:
        return {"state": "missing"}
    if git("merge-base", "--is-ancestor", full, main).returncode == 0:
        return {"state": "behind", "n": int(git("rev-list", "--count", full + ".." + main).stdout or 0)}
    if git("merge-base", "--is-ancestor", main, full).returncode == 0:
        return {"state": "ahead", "n": int(git("rev-list", "--count", main + ".." + full).stdout or 0)}
    return {"state": "apart"}


def deploy_now(ask_origin=True):
    """The live site's revision, our origin's main, this checkout beside it, who holds the deploy, and, where it
    runs here, its log. The board's lamp leaves the origin unasked."""
    import urllib.request
    import replies
    try:
        with urllib.request.urlopen(urllib.request.Request(LIVE_AT, headers={"User-Agent": "fcpm-helm"}), timeout=4) as r:   # Cloudflare refuses urllib's own
            m = re.search(rb'name="fcpm-revision" content="([^"]*)"', r.read(65536))
        live = m.group(1).decode() if m else None
    except OSError:
        live = None
    full, subject = replies.head()
    holder = replies.holder("wizard:site+deploy")
    here = bool(holder) and holder[0] in replies.wears()
    tail = []
    if here:
        try:
            tail = (replies.STATE / replies.DEPLOY_LOG).read_text(encoding="utf-8", errors="replace").splitlines()[-14:]
        except OSError:
            pass
    out = {"live": live, "head": full[:7], "full": full, "subject": subject,
           "checkout": str(replies.ROOT).replace(str(pathlib.Path.home()), "~", 1), "host": socket.gethostname().lower(),
           "holder": holder[0] if holder else None, "here": here, "running": here and replies.deploying(), "log": tail}
    if ask_origin:
        out["origin"] = origin_seen()
        out["against"] = against(full, out["origin"]["main"])
    return out


def deploy_page():
    body = """%s<main>
<h2>Deploy the site</h2>
<p class=dim>fcpublicmedia.org is a Cloudflare Pages bucket. Deploy builds our origin's main, exactly the commit
named on the button, checks it and uploads it, in a few minutes. It fetches nothing, from GitHub or anywhere: the
site's data is already on main. It runs on the machine whose helm holds the deploy, with that machine's own key.</p>
<section class=here id=state></section>
<p id=verdict></p>
<p class=dim id=relay></p>
<p><button id=go disabled>Deploy</button></p>
<p class=dim id=said></p><pre id=log></pre>
<section id=waiting hidden><h3>Waiting on our origin</h3><p class=dim>Branches not in main, so not in a deploy.
<a href="/origin/">Land them</a> first.</p><ul></ul></section></main>%s""" % (
        masthead("%s &middot; deploy" % e(socket.gethostname().lower())), DEPLOY_JS)
    return shell("Deploy the site", body, DEPLOY_CSS)


DEPLOY_CSS = BOARD_CSS + """
#state { display:grid; grid-template-columns:max-content 1fr; gap:.4rem 1.2rem; margin:1.2rem 0; }
#state b { color:var(--paper); } #state i { color:var(--dim); font-style:normal; }
#verdict { color:var(--paper); max-width:44rem; } #relay { max-width:44rem; }
#log { font-size:.8rem; color:var(--dim); white-space:pre-wrap; }
#waiting ul { list-style:none; margin:.4rem 0 1.2rem; padding:0; } #waiting li { margin:.5rem 0; }
#waiting b { color:var(--paper); font-weight:normal; } #waiting .dim { display:block; font-size:.85rem; }
#waiting a { color:var(--paper); } #said { min-height:1.4em; }
"""


DEPLOY_JS = """<script>
(function () {
  var state = document.getElementById('state'), go = document.getElementById('go'), said = document.getElementById('said'),
      verdict = document.getElementById('verdict'), relay = document.getElementById('relay'),
      logs = document.getElementById('log'), rev = null;
  function row(k, v, small) {
    var a = document.createElement('span'), b = document.createElement('b'); a.textContent = k; b.textContent = v;
    if (small) { var i = document.createElement('i'); i.textContent = ' ' + small; b.append(i); }
    state.append(a, b);
  }
  function clock(iso) { var d = new Date(iso); return isNaN(d) ? '' : d.toLocaleTimeString([], {hour: 'numeric', minute: '2-digit'}); }
  function plural(n, one) { return n + ' ' + one + (n === 1 ? '' : 's'); }
  function draw(d) {
    var o = d.origin || {}, main = o.main ? o.main.slice(0, 7) : null, s = (d.against || {}).state;
    state.textContent = '';
    row('Live now', d.live || 'not answering', 'at fcpublicmedia.org');
    row("Our origin's main", main || 'not answering', (o.url || 'no origin') + (o.asked ? ', asked at ' + clock(o.asked) : ''));
    row('This checkout', d.head + ', ' + d.subject, d.checkout + ' on ' + d.host);
    row('Deploys', d.holder ? d.holder + "'s helm" + (d.here ? ' (this one)' : '') : 'no helm holds it');
    var n = (d.against || {}).n;
    verdict.textContent = !main ? "Our origin isn't answering, so nothing says which commit main is. Nothing deploys until it does." :
      !d.here ? 'The deploy runs on ' + (d.holder || 'no') + "'s helm. It builds " + main + " only if its own checkout is our origin's main when it asks." :
      s === 'same' ? "This checkout is our origin's main. Deploy builds " + main + ' and uploads it.' :
      s === 'behind' ? 'This checkout is ' + plural(n, 'commit') + " behind our origin's main. It catches up by itself within seconds of main moving (follow), five minutes at most; the button waits for it." :
      s === 'missing' ? "This checkout hasn't fetched our origin's main yet. It does by itself within seconds (follow), five minutes at most; the button waits for it." :
      s === 'ahead' ? 'This checkout has ' + plural(n, 'commit') + " our origin's main doesn't. Only our origin's main is ever deployed." :
      "This checkout and our origin's main have gone apart. Only our origin's main is ever deployed.";
    var g = o.github, beat = o.next_beat ? ' at ' + clock(o.next_beat) : ' on its next beat';
    relay.textContent = !g ? '' : [
      g.theirs_ahead ? "GitHub's main has " + plural(g.theirs_ahead, 'commit') + " our origin hasn't taken. Our origin takes them" + beat + ' if they merge clean; until then they are not in a deploy.' : '',
      g.ours_ahead ? plural(g.ours_ahead, 'commit') + ' on our main ' + (g.ours_ahead === 1 ? "isn't" : "aren't") + ' on GitHub yet; the relay carries them' + beat + '.' : '',
      !g.theirs_ahead && !g.ours_ahead ? "GitHub's main is the same as ours, as our origin last saw it. GitHub is a copy; it never decides what deploys." : ''
    ].filter(Boolean).join(' ');
    rev = o.main || null;
    go.textContent = !main ? 'Deploy' : d.live === main ? 'Deploy ' + main + ' again' : 'Deploy ' + main;
    go.disabled = !d.holder || !rev || d.running || !!said.dataset.busy || (d.here && s !== 'same');
    if (d.running) said.textContent = 'Deploying...';
    logs.textContent = d.log.join('\\n');
    waiting(o.waiting);
  }
  function waiting(list) {
    var box = document.getElementById('waiting'), ul = box.querySelector('ul');
    box.hidden = !list || !list.length; if (box.hidden) return;
    ul.textContent = '';
    list.forEach(function (w) {
      var li = document.createElement('li'), b = document.createElement('b'), s = document.createElement('span');
      b.textContent = w.name + (w.said ? ': ' + w.said : '');
      s.className = 'dim';
      s.textContent = [w.by ? 'by ' + w.by : null, w.ahead != null ? plural(w.ahead, 'commit') + ' ahead' : null,
                       w.behind ? plural(w.behind, 'commit') + ' behind' : null,
                       w.lands ? 'lands ' + w.lands : null].filter(Boolean).join(' · ');
      li.append(b, s); ul.append(li);
    });
  }
  function now() { fetch('/deploy/now', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(draw).catch(function () {}); }
  function hex(n) { var a = new Uint8Array(n); crypto.getRandomValues(a); return Array.from(a, function (x) { return ('0' + x.toString(16)).slice(-2); }).join(''); }
  function iso(d) {
    var o = -d.getTimezoneOffset(), p = function (n) { return ('0' + Math.floor(Math.abs(n))).slice(-2); };
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate()) + 'T' + p(d.getHours()) + ':' + p(d.getMinutes()) + ':' +
      p(d.getSeconds()) + (o >= 0 ? '+' : '-') + p(o / 60) + ':' + p(o % 60);
  }
  function follow(name, tries) {
    fetch('/drop/' + name, {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (w) {
      var s = w.state;
      said.textContent = s === 'applied' ? w.why : s === 'routed' ? 'Passed on ' + w.why + '.' :
        s === 'held' ? 'Held: ' + w.why : s === 'inbox' && w.why ? 'Waiting ' + w.why + '; it goes when that helm answers.' :
        'Set down; read within 20 seconds...';
      if ((s === 'inbox' || !s) && tries > 0) setTimeout(function () { follow(name, tries - 1); }, 3000);
      else delete said.dataset.busy;
    });
  }
  go.onclick = function () {
    var reply = {schema: 'fcpm.reply/v0', wizard: 'wizard:site+deploy', at: rev, issued: iso(new Date()), nonce: hex(16), rev: rev};
    said.dataset.busy = 1; go.disabled = true; said.textContent = 'Deploying ' + rev.slice(0, 7) + '...';
    fetch('/drop', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(reply)})
      .then(function (r) { return r.json(); }).then(function (k) { follow(k.kept, 20); })
      .catch(function () { said.textContent = 'This machine is not answering'; delete said.dataset.busy; });
  };
  now(); setInterval(now, 5000);
})();
</script>"""


def broadcast_page():
    """Channel 97, out: each network stream destination in Cablecast, streaming or not, with its switch."""
    body = """%s<main>
<h2>Channel 97, out</h2>
<p class=dim>The Live 350 pushes the channel to each destination that is on. Stopping one is an outage there.
YouTube is ours, the channel to YouTube's primary: Restart ends the push and starts it again, a few seconds dark.
Standby is ours, on YouTube's backup: stopped, nothing but the 350 reaches YouTube, until it is started again.</p>
<section class=here id=dests></section>
<p class=dim id=said></p></main>%s""" % (masthead("%s &middot; broadcast" % e(socket.gethostname().lower())), BROADCAST_JS)
    return shell("Channel 97, out", body, BROADCAST_CSS)


# ---------------------------------------------------------------------- helo --
# THE HELO's CLOCK: it forgets the time without power; set from ours (FC-Public-Media/aja-helo).
HELO_DRIFT = 90


def helo_host():
    return (node().get("helo") or {}).get("host")


_helo_addr = {"name": None, "ip": None, "at": 0}


def helo_addr(fresh=False):
    """The HELO's address by mDNS, kept ten minutes (a lookup costs a second; the preview asks each)."""
    name = helo_host()
    if fresh or _helo_addr["name"] != name or time.time() - _helo_addr["at"] > 600:
        _helo_addr.update(name=name, ip=socket.getaddrinfo(name, 80, socket.AF_INET)[0][4][0], at=time.time())
    return _helo_addr["ip"]


def helo_fetch(path, timeout=5):
    """Bytes from the HELO; looks its name up again once if the kept address fails."""
    import urllib.request
    for fresh in (False, True):
        try:
            with urllib.request.urlopen("http://%s%s" % (helo_addr(fresh), path), timeout=timeout) as r:
                return r.read()
        except OSError:
            if fresh:
                raise


def helo_get(path, timeout=5):
    return helo_fetch(path, timeout).decode("utf-8", "replace")


def helo_clock():
    """The HELO's clock as epoch seconds, or None if it cannot be asked."""
    try:
        return float(json.loads(helo_get("/clock"))["epoch"])
    except Exception:
        return None


def helo_recording():
    try:
        v = json.loads(helo_get("/config?action=get&paramid=eParamID_ReplicatorRecordState"))
        return "record" in str(v.get("value_name", "")).lower() and "idle" not in str(v.get("value_name", "")).lower()
    except Exception:
        return False


def helo_set_clock():
    """Set the HELO's clock to ours on a minute boundary, as AJA's page does (eParamID_DateSet)."""
    import urllib.request, urllib.parse
    while datetime.datetime.now().second != 0:
        time.sleep(0.2)
    value = datetime.datetime.now().strftime("%m/%d/%Y %H:%M")
    data = urllib.parse.urlencode({"paramName": "eParamID_DateSet", "newValue": value}).encode()
    req = urllib.request.Request("http://%s/values?eParamID_DateSet" % helo_addr(), data=data, method="POST")
    with urllib.request.urlopen(req, timeout=5) as r:
        r.read()
    return value



def helo_state():
    """The HELO's detected format, stream, record and free space; None if it cannot be asked."""
    if not helo_host():
        return None
    out = {}
    try:
        for key, pid in (("input", "DetectInputFormat"), ("select", "VideoInSelect"),
                         ("stream", "ReplicatorStreamState"), ("record", "ReplicatorRecordState"),
                         ("free", "CurrentMediaUnusedBytes")):
            v = json.loads(helo_get("/config?action=get&paramid=eParamID_" + pid, timeout=3))
            out[key] = v.get("value_name") or v.get("value")
    except Exception:
        return None
    return out


def helo_feed():
    """The HELO's 240x135 preview JPEG (a test pattern without input; the page says "no signal")."""
    return helo_fetch("/wall/videofeed.jpg", timeout=3)


PREVIEW_CSS = """
html, body { height:100%; overflow:hidden; }
body { display:grid; grid-template-rows:auto 1fr auto; }
header { background:var(--slate); padding:5vh 6vw 4vh; display:flex; align-items:center; gap:4vw; }
header .mark { width:7vh; height:7vh; flex:none; }
header h1 { margin:0; font-size:5.2vh; line-height:1; font-weight:750; letter-spacing:-.01em; }
header p { margin:1vh 0 0; font-size:1.7vh; color:var(--soft); }
main { display:flex; align-items:center; justify-content:center; padding:0 3vw; }
.frame { position:relative; width:100%; aspect-ratio:16 / 9; background:#000; }
.frame img { display:block; width:100%; height:100%; object-fit:contain; }
.frame .none { position:absolute; inset:0; display:flex; align-items:center; justify-content:center;
  font-size:2.6vh; color:var(--soft); background:#000; }
.frame .none[hidden] { display:none; }
footer { background:var(--slate); padding:2.4vh 6vw; display:flex; gap:4vw; font-size:1.8vh; }
footer b { display:block; font-size:1.3vh; letter-spacing:.12em; text-transform:uppercase; color:var(--signal); margin-bottom:.4vh; }
footer span { font-variant-numeric:tabular-nums; }
"""

PREVIEW_JS = """<script>
(function () {
  var img = document.getElementById('feed'), none = document.getElementById('none'), W = @WORDS@;
  // The next picture loads off-screen and is swapped in whole: no flicker.
  function next() {
    var n = new Image();
    n.onload = function () { img.src = n.src; setTimeout(next, 1000); };
    n.onerror = function () { none.textContent = W.gone; none.hidden = false; setTimeout(next, 5000); };
    n.src = '/helo/feed.jpg?t=' + Date.now();
  }
  function says(id, t) { document.getElementById(id).textContent = t; }
  function state() {
    fetch('/helo/state', {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (d) {
      if (!d) { none.textContent = W.gone; none.hidden = false; return; }
      var signal = d.select === 'Test Pattern' || !/no input|unknown|none/i.test(d.input || '');
      none.textContent = W.nosignal; none.hidden = signal;
      says('input', signal ? d.input : W.nosignal);
      says('stream', /stream/i.test(d.stream) && !/idle|fail/i.test(d.stream) ? W.on : W.off);
      says('record', /record/i.test(d.record) && !/idle|fail/i.test(d.record) ? W.on : W.off);
      says('free', d.free ? (d.free / 1e9).toFixed(1) + ' GB' : '');
    }).catch(function () {});
  }
  next(); state(); setInterval(state, 5000);
})();
</script>"""


def preview_page():
    """The studio's cameras: the ATEM's multiview as the HELO receives it, once a second."""
    words = (node().get("wording") or {}).get("preview") or {}
    w = {"gone": words.get("gone", "The recorder is not answering"),
         "nosignal": words.get("nosignal", "No signal"), "on": words.get("on", "On"), "off": words.get("off", "Off")}
    body = """<header>%s<div><h1>%s</h1><p>%s</p></div></header>
<main><div class=frame><img id=feed alt="%s"><div class=none id=none hidden></div></div></main>
<footer><div><b>%s</b><span id=input></span></div><div><b>%s</b><span id=stream></span></div>
<div><b>%s</b><span id=record></span></div><div><b>%s</b><span id=free></span></div></footer>%s""" % (
        clock_mark(), e(words.get("head", "Cameras")), e(words.get("sub", "The studio, as the recorder sees it")),
        html.escape(words.get("alt", "The studio's cameras, as the recorder receives them"), quote=True),
        e(words.get("input", "Input")), e(words.get("stream", "Streaming")), e(words.get("record", "Recording")),
        e(words.get("free", "Card free")), PREVIEW_JS.replace("@WORDS@", json.dumps(w)))
    return shell(words.get("head", "Cameras"), body, PREVIEW_CSS)


def keep_helo_clock():
    said = None
    while True:
        try:
            if helo_host():
                t = helo_clock()
                if t is None:
                    note = "helo: not answering at %s" % helo_host()
                elif abs(t - time.time()) <= HELO_DRIFT:
                    note = None
                elif helo_recording():
                    note = "helo: clock is out (%s) but it is recording; leaving it" % \
                        time.strftime("%Y-%m-%d %H:%M", time.localtime(t))
                else:
                    was = time.strftime("%Y-%m-%d %H:%M", time.localtime(t))
                    log("helo: clock read %s; set to %s" % (was, helo_set_clock()))
                    note = None
                if note != said and note:
                    log(note)
                said = note
        except Exception as exc:
            log("helo: %r" % exc)
        time.sleep(60)


# ------------------------------------------------------------------- dropbox --
# THE DROPBOX QUEUE: an eviction, not a sync. Settled files go up; removed once content_hash matches.
DROPBOX_API, DROPBOX_CONTENT = "https://api.dropboxapi.com", "https://content.dropboxapi.com"
DROPBOX_SECRET = "fcpm-dropbox:refresh"
DROPBOX_CHUNK = 8 * 1024 * 1024
DROPBOX_JUNK = re.compile(r"^(\..*|Thumbs\.db|desktop\.ini)$", re.I)
_dropbox = {"token": None, "until": 0, "seen": {}}


def dropbox_cfg():
    return node().get("dropbox") or {}


def dropbox_hash(path):
    """Dropbox's content_hash: SHA-256 over the SHA-256 of each 4 MB block."""
    import hashlib
    outer = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            block = fh.read(4 * 1024 * 1024)
            if not block:
                break
            outer.update(hashlib.sha256(block).digest())
    return outer.hexdigest()


def dropbox_post(url, body=None, arg=None, data=None, token=True, form=None):
    """One call: JSON (body), bytes (data, arg in the header) or form in; JSON out, or {"error_409": ...}."""
    import urllib.request, urllib.parse, urllib.error
    headers = {}
    if token:
        headers["Authorization"] = "Bearer " + dropbox_token()
    if form is not None:
        payload = urllib.parse.urlencode(form).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    elif data is not None:
        payload = data
        headers["Content-Type"] = "application/octet-stream"
        headers["Dropbox-API-Arg"] = json.dumps(arg)          # ASCII-escaped, as the header needs
    elif body is not None:
        payload = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    else:
        payload = None
    req = urllib.request.Request(url, data=payload if payload is not None else b"", headers=headers, method="POST")
    if payload is None:
        req.data = None
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        if err.code == 409:
            return {"error_409": json.loads(err.read() or b"{}")}
        raise RuntimeError("dropbox %s: %s %s" % (url.rsplit("/", 2)[-2:], err.code, err.read()[:200]))


def dropbox_token():
    """A short-lived access token, from the refresh token in Credential Manager."""
    if _dropbox["token"] and time.time() < _dropbox["until"] - 60:
        return _dropbox["token"]
    refresh, key = secret(DROPBOX_SECRET), dropbox_cfg().get("app_key")
    if not (refresh and key):
        raise RuntimeError("not linked: run door.py dropbox link")
    d = dropbox_post(DROPBOX_API + "/oauth2/token", token=False,
                     form={"grant_type": "refresh_token", "refresh_token": refresh, "client_id": key})
    _dropbox.update(token=d["access_token"], until=time.time() + int(d.get("expires_in", 3600)))
    return _dropbox["token"]


def dropbox_meta(path):
    d = dropbox_post(DROPBOX_API + "/2/files/get_metadata", {"path": path})
    return None if "error_409" in d else d


def dropbox_upload(local, remote):
    """Upload whole, or in 8 MB pieces past 150 MB; metadata, or {"error_409": ...} if the path is taken."""
    size = os.path.getsize(local)
    commit = {"path": remote, "mode": "add", "autorename": False, "mute": True}
    with open(local, "rb") as fh:
        if size <= 150 * 1024 * 1024:
            return dropbox_post(DROPBOX_CONTENT + "/2/files/upload", arg=commit, data=fh.read())
        sid = dropbox_post(DROPBOX_CONTENT + "/2/files/upload_session/start", arg={"close": False},
                           data=fh.read(DROPBOX_CHUNK))["session_id"]
        while True:
            offset = fh.tell()
            chunk = fh.read(DROPBOX_CHUNK)
            cursor = {"session_id": sid, "offset": offset}
            if fh.tell() >= size:
                return dropbox_post(DROPBOX_CONTENT + "/2/files/upload_session/finish",
                                    arg={"cursor": cursor, "commit": commit}, data=chunk)
            dropbox_post(DROPBOX_CONTENT + "/2/files/upload_session/append_v2",
                         arg={"cursor": cursor, "close": False}, data=chunk)


def dropbox_queue_root():
    server = (node().get("depot") or {}).get("server")
    share = dropbox_cfg().get("share", "TO DROPBOX")
    return pathlib.Path(share_root(server, share)) if server else None


def dropbox_waiting(root):
    """Files in the queue, skipping Mac leftovers and hidden folders."""
    for dirpath, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if not DROPBOX_JUNK.match(d)]
        for n in names:
            if not DROPBOX_JUNK.match(n):
                yield pathlib.Path(dirpath) / n


def dropbox_pass(dry=False, say=log):
    """One look at the queue: send what has settled, remove what Dropbox holds."""
    cfg, root = dropbox_cfg(), dropbox_queue_root()
    to = (cfg.get("to") or "").rstrip("/")
    if not (to and root):
        return
    now, seen, sent = time.time(), _dropbox["seen"], 0
    for f in list(dropbox_waiting(root)):
        try:
            st = f.stat()
        except OSError:
            continue
        mark = (st.st_size, st.st_mtime)
        settled = seen.get(str(f)) == mark and now - st.st_mtime > 120
        seen[str(f)] = mark
        if not settled:
            continue
        rel = f.relative_to(root).as_posix()
        remote = to + "/" + rel
        ours = dropbox_hash(f)
        if dry:
            say("dropbox: would send %s (%d bytes) -> %s" % (rel, st.st_size, remote))
            continue
        there = dropbox_meta(remote)
        if there is None:
            there = dropbox_upload(f, remote)
            if "error_409" in there:
                say("dropbox: %s is already taken in Dropbox; leaving %s" % (remote, rel))
                continue
        if there.get("content_hash") != ours:
            say("dropbox: %s in Dropbox is not these bytes; leaving %s" % (remote, rel))
            continue
        os.remove(f)
        seen.pop(str(f), None)
        parent = f.parent
        while parent != root:
            try:
                parent.rmdir()                           # only if empty
            except OSError:
                break
            parent = parent.parent
        sent += 1
        say("dropbox: sent %s (%d bytes) -> %s; removed from %s" % (rel, st.st_size, remote, root.name))
    return sent


def keep_dropbox():
    said = None
    while True:
        try:
            if dropbox_cfg().get("to") and secret(DROPBOX_SECRET):
                dropbox_pass()
                said = None
        except Exception as exc:
            note = "dropbox: %s" % exc
            if note != said:
                log(note)
            said = note
        time.sleep(60)


DROPBOX_PENDING = STATE / "dropbox-link.json"


def dropbox(argv):
    """door.py dropbox link           print the link to approve the app (once)
    door.py dropbox link <code>    finish: trade the code Dropbox shows for a refresh token
    door.py dropbox status         who it is signed in as, and whether the folder is there
    door.py dropbox pass [--dry]   look at the queue once, now"""
    import base64 as b64, hashlib, secrets, urllib.parse
    key = dropbox_cfg().get("app_key")
    if argv[:1] == ["link"] and len(argv) == 1:
        if not key:
            print("no app_key in node.yml's dropbox block yet")
            return 2
        verifier = b64.urlsafe_b64encode(secrets.token_bytes(48)).decode().rstrip("=")
        challenge = b64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        STATE.mkdir(parents=True, exist_ok=True)
        DROPBOX_PENDING.write_text(json.dumps({"verifier": verifier}), encoding="utf-8")
        print("Open this, approve, then run: door.py dropbox link <the code it shows>\n")
        print("https://www.dropbox.com/oauth2/authorize?" + urllib.parse.urlencode({
            "client_id": key, "response_type": "code", "token_access_type": "offline",
            "code_challenge": challenge, "code_challenge_method": "S256"}))
        return 0
    if argv[:1] == ["link"] and len(argv) == 2:
        try:
            verifier = json.loads(DROPBOX_PENDING.read_text(encoding="utf-8"))["verifier"]
        except (OSError, ValueError, KeyError):
            print("run door.py dropbox link first")
            return 2
        d = dropbox_post(DROPBOX_API + "/oauth2/token", token=False, form={
            "grant_type": "authorization_code", "code": argv[1].strip(), "client_id": key,
            "code_verifier": verifier})
        set_secret(DROPBOX_SECRET, "dropbox", d["refresh_token"])
        DROPBOX_PENDING.unlink()
        print("linked; the refresh token is in Credential Manager as %s" % DROPBOX_SECRET)
        return 0
    if argv[:1] == ["status"]:
        me = dropbox_post(DROPBOX_API + "/2/users/get_current_account")
        print("signed in as  %s" % me.get("email"))
        to = dropbox_cfg().get("to")
        print("lands in      %s  (%s)" % (to or "(not set)", "there" if to and dropbox_meta(to) else "not found"))
        print("queue         %s" % dropbox_queue_root())
        return 0
    if argv[:1] == ["pass"]:
        dropbox_pass(dry="--dry" in argv, say=print)
        dropbox_pass(dry="--dry" in argv, say=print)      # a file must look the same twice
        return 0
    print(dropbox.__doc__)
    return 2


# ------------------------------------------------------------------- startup --
TASK = "media-node door"
VENV_PYTHONW = STATE / "venv" / "Scripts" / "pythonw.exe"
SHORTCUT = (pathlib.Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" /
            "Start Menu" / "Programs" / "Startup" / "media-node door.lnk")


def whoami():
    return "%s\\%s" % (os.environ.get("USERDOMAIN", ""), os.environ.get("USERNAME", ""))


def task_xml(here=HERE):
    """The logon task for this checkout; `-X utf8` because a task action cannot set PYTHONUTF8."""
    esc = html.escape
    user = esc(whoami())
    return """<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>The media node's door and screens. Generated by machines\\kiosk\\door.py startup --xml; regenerate rather than edit.</Description>
  </RegistrationInfo>
  <Triggers>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>%(user)s</UserId>
    </LogonTrigger>
    <!-- The keep-alive. Not a repetition on the logon trigger: that one only
         arms at a logon, so a task registered mid-session would have none
         until the next one. A time trigger in the past repeats from now. -->
    <TimeTrigger>
      <Enabled>true</Enabled>
      <StartBoundary>2026-01-01T00:00:00</StartBoundary>
      <Repetition>
        <Interval>PT5M</Interval>
        <StopAtDurationEnd>false</StopAtDurationEnd>
      </Repetition>
    </TimeTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>%(user)s</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>%(py)s</Command>
      <Arguments>-X utf8 "%(door)s" supervise</Arguments>
      <WorkingDirectory>%(root)s</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
""" % {"user": user, "py": esc(str(VENV_PYTHONW)),
       "door": esc(str(here / "door.py")), "root": esc(str(here.parents[1]))}


def installed_task():
    """The registered task's XML from Task Scheduler, or None."""
    out = subprocess.run(["schtasks", "/Query", "/TN", TASK, "/XML"],
                         capture_output=True, text=True, creationflags=NO_WINDOW)
    return out.stdout if out.returncode == 0 else None


def startup(argv):
    if "--xml" in argv:
        print(task_xml(), end="")
        return 0
    if "--install" in argv:
        path = STATE / "door-task.xml"
        STATE.mkdir(parents=True, exist_ok=True)
        path.write_text(task_xml(), encoding="utf-16")
        out = subprocess.run(["schtasks", "/Create", "/TN", TASK, "/XML", str(path), "/F"],
                             capture_output=True, text=True, creationflags=NO_WINDOW)
        path.unlink()
        if out.returncode != 0:
            print("could not register the task: %s" % (out.stderr or out.stdout).strip())
            return 1
        print("registered  task %r -> %s" % (TASK, HERE / "door.py"))
        if SHORTCUT.exists():
            # Two things starting supervise at logon would be two pullers.
            SHORTCUT.unlink()
            print("removed     the Startup shortcut, which the task replaces")
        print("\nA door already running from before keeps running. The task will not")
        print("start another while it lives. To hand over now: stop it, then")
        print('  schtasks /Run /TN "%s"' % TASK)
        return 0

    bad = 0
    xml = installed_task()
    want = str(HERE / "door.py")
    if xml is None:
        bad += 1
        print("task      %r is not registered.  door.py startup --install" % TASK)
    elif want.lower() in xml.lower():
        print("task      %r starts %s at logon" % (TASK, want))
    else:
        bad += 1
        print("task      %r points elsewhere; regenerate from the checkout the door runs from" % TASK)
    if SHORTCUT.exists():
        print("shortcut  %s still exists%s" % (SHORTCUT.name, "; --install removes it" if xml else ""))
    rev = door_answers()
    print("door      %s" % ("up, revision " + rev if rev else "not answering"))
    print("logon     manual. Signing in automatically needs an administrator (PROFILE.md)")
    return 1 if bad else 0


if __name__ == "__main__":
    verb = sys.argv[1] if len(sys.argv) > 1 else "status"
    if verb == "screens":
        sys.exit(screens(launch="--launch" in sys.argv, reset="--reset" in sys.argv))
    if verb == "startup":
        sys.exit(startup(sys.argv[2:]))
    if verb == "sessions":
        sys.exit(sessions(sys.argv[2:]))
    if verb == "server":
        sys.exit(server_status())
    if verb == "dropbox":
        sys.exit(dropbox(sys.argv[2:]))
    if verb == "tell":
        sys.exit(tell(sys.argv[2:]))
    if verb == "camera":
        sys.exit(camera(sys.argv[2:]))
    if verb == "wifi-password" and len(sys.argv) > 2:
        sys.exit(wifi_password(sys.argv[2]))
    sys.exit({"serve": serve, "supervise": supervise, "status": status}.get(verb, status)())
