# Kiosk and studio screens

A kiosk is a screen in the studio. This repository owns what it says (`machines/kiosk/welcome/`) and the dim
every studio screen shares (`brand/idle/`). The kiosk's door draws the pages.

## Content

| file | |
|---|---|
| `welcome/content.yml` | hand-written: the room, the greeting, the panels' wording |
| `welcome/welcome.yml` | generated, committed, canonical |
| `welcome/welcome.js` | generated, committed: the same content as `window.FCPM_KIOSK`, for `file://` pages |
| `machines/kiosk/build-kiosk.py` | joins `content.yml` to `site/_data/` and writes both artifacts |

```sh
python3 machines/kiosk/build-kiosk.py           # write both
python3 machines/kiosk/build-kiosk.py --check   # fail if either is stale (CI runs this)
python3 machines/kiosk/build-kiosk.py --print   # write nothing, show both
python3 machines/kiosk/test_build_kiosk.py
```

Edit `content.yml` (or the facts in `site/_data/`), regenerate, commit all three. The root
reads down into `site/_data/`; nothing in `site/` reads `welcome/`.

The artifact never contains:

- **the Wi-Fi password, or a QR encoding it.** `wifi-qr.svg` is gitignored; the generator
  refuses to name it, and refuses any `password:`, `passphrase:`, `secret:` or `psk:` key, in
  YAML or JSON. The printed poster at `/wifi/poster/` is how the password reaches a guest.
- **a host, port or address for itself.** `encodes:` is the one URL: where the check-in QR
  points, shown as text character for character as the printed poster shows it.
- **a timestamp.** `--check` answers whether it is current.

An SSID with `confirmed: false` in `site/_data/wifi.yml` refuses to build.

## Panels

```yaml
- panel: Checking in     # the heading
  say: …                 # the short answer
  note: …                # a smaller line (optional)
  qr: {image, encodes, alt}   # generated, never hand-written
```

In `content.yml` a panel is either `from: <source>` (facts from `site/_data/`; `say` and
`note` still override) or a literal `say:` / `note:`. Sources: `wifi`, `checkin`, `classes`.
An unknown `from:` is an error.

- **Guest Wi-Fi** names the SSID and takes its note from `content.yml` only: the poster's note
  tells a guest to scan a code the kiosk does not have.
- **Checking in** carries `site/assets/img/check-in-qr.svg`. A kiosk browser never opens
  `/check-in/`: that page keeps name, reason and email in `localStorage` (`fcpm.profile`,
  `fcpm.checkins`), so a shared browser would prefill one guest's details for the next.
  The guest scans the code with their own phone.

## Revision

`revision:` is the first field: twelve hex characters of SHA-256 over the YAML body. It
changes when the content changes and never otherwise. A renderer polls it and reloads when it
differs. `welcome.js` carries the same revision, copied, not recomputed.

## Transport

A `file://` page has an opaque origin: `fetch` and XHR of `welcome.yml` fail. A
`<script src="welcome.js?t=N">` works repeatedly, so a panel injects it with a cache-buster,
reads `window.FCPM_KIOSK`, and drops the tag. `welcome.js` is one assignment: no logic, no
fetch. Read `welcome.yml` when you can.

## The class on now

| | owes | never |
|---|---|---|
| `site/bin/sync-calendar.py` | `site/_data/calendar.json`, committed periodically | a live pipe to the screens |
| `machines/kiosk/build-kiosk.py` | the `classes` panel: the schedule and the two windows | a verdict on what is on now |
| a renderer | the verdict, from its own clock, with `pickSession` | a second rule for "now" |

The schedule is `calendar.json`, as the website's (`site/_includes/class-config.html`). Each session carries `title`, `starts`,
`ends`, `room`, `summary`, and may carry `cancelled: true` (kept in the file, off every screen).
Every time carries its UTC offset or the build refuses; sessions sort by instant. Nothing about
people is copied, whatever the file holds. `leadMinutes` (90) and `lateMinutes` (45) come from
`site/_config.yml` (`fcpm.classes.lead_minutes`, `fcpm.classes.late_minutes`).

The panel is exactly the config `pickSession` in `site/assets/js/classes.js` takes. Import it
or copy it byte for byte.

| phase | the screen |
|---|---|
| `soon` | takes over: *Starting soon*, title, room, start time |
| `late` | takes over: *Happening now*, title, room, *until* the end, *join until* start + `lateMinutes`, with the check-in code |
| `now` | takes over: *Happening now*, title, room, *until* the end |
| none | the next session, one line |

`takeover: false` in `content.yml` makes it an ordinary panel. The kiosk's door copies
`pickSession` out of `classes.js` on every page it draws: on the wall the card takes the stage
under the check-in header; on the desk it takes the check-in words. `?at=<ISO time>` on either
page pretends it is then. `classes: sample` in `machines/kiosk/node.yml` invents three
sessions, marked as samples.

## Hosts

`site/_data/hosts.yml` is who is on: the welcome screen's footer (on now, next), the room pages,
the host wizard's one-tap names and, with classes, the awake windows (`hosts()` in `door.py`).
Each person's day keys are their standing shift, `[from, to]`, local and 24-hour. A day key is a
letter (`M T W R F S U`), a three-letter name (`Mon`…`Sun`, any case) or a range of either
(`Sun-M`); a shift that starts and ends at the same time is none. `scheduled: false` keeps a
person off the schedule but among the host picks. Names show as their first word. The top-level
`days` is the studio's hours, which the site's footer prints; the kiosk does not read it.

`supports` tags people with activities (`node.yml` `facilities` and `stations`); a station with nothing booked this week lists up to three who can help, at their next
shift. `orientation`, or no tags, helps with anything.

## Dim

Every page on a studio screen falls to the same dim, in any orientation: the welcome screen, the depot, classes,
files, class mode and the wall. Helm's own pages (the board, jobs, the scanner, models, deploy, broadcast, the
hallway tablet, ask and the loop) are for people, not rooms, and never dim (`shell()` in `door.py`).

| | owes | never |
|---|---|---|
| the door (`awake_windows()` in `door.py`) | the awake windows for the next week | a verdict on whether a screen is awake now |
| `brand/idle/dim.js`, `dim.css` | the verdict from the page's own clock, and the dim | an idle timer |
| the page | nothing (`page()` inlines both); it may hold the screen awake | its own rule for "awake" |

**Awake windows.** Each host shift and each class (by `pickSession`'s sessions), from 60
minutes before it starts to its end, merged, for 7 days, plus the camera's lights window. Not
bookings: a booking is always inside host hours. Delivered three ways: baked into every page,
in the `awake` field of `/kiosk/now` (60 s) and `/depot/now` (10 s), and baked into the wall's
files (rewritten every 60 s). No list, an empty list, or past its last end: awake.

**Dim, drawn.** Pure black over the page, the page at 10%, and over it the three squares: the
lit one walking the column, a split clock (hour hand top, seconds middle, minute hand bottom),
on a landscape screen a row (hour, seconds, minute, left to right), and the column gliding at a calm speed and bouncing off the edges, against burn-in. Fade in
over 30 s, wake in under a second. Reduced motion: no fade, no glide, the middle square lit,
and the column moves once an hour. The page dims, not the backlight: the kiosk has no DDC/CI
tooling and no administrator.

**Waking.** One mark per computer is the lock (Autumn, 2026-10-13): `awake` in the door's state
folder. Present and under an hour old, every clock is off; missing, every clock is on. Any input on
the computer writes it: Windows' last input, X's idle clock on a Linux desktop, or a page's own touch,
key, wheel or real pointer movement (POST `/input`). It is written at once when missing, and at most
once a minute while fresh. The first look that finds it an hour old removes it, so every screen dims
together. Pages ask `/input` twice a second and take its answer whole. The first touch on a dim screen
only wakes: the layer swallows it. The roller, read over `file://`, reads `input.js`, kept by the
kiosk-screen trove's watcher. A page holds the screen awake with
`<html class="fcpm-awake">`: the wall while held or during a class takeover, the desk during a takeover or while the camera is up. A
check-in does not wake it; it happens on the visitor's phone. `?at=HH:MM` or `?at=<ISO>`,
`?awake` and `?dim` on the top page's URL show either state.

| contract | |
|---|---|
| `window.FCPM_AWAKE` | `[[startMs, endMs], ...]`, epoch ms, merged; baked into `<head>` before any body script |
| `window.fcpmAwake(list)` | fresh windows from the kiosk and depot pages; replaces the list, fires `fcpm:awake` |
| `<html class="fcpm-awake">` | awake whatever the schedule |
| `window.FCPMDim` | `isDim()` (the wall asks every frame and stops its turn), `tally(el)` (draws the mark; the idle screen uses it), `wake([at])` (the hour runs from `at`, never shortened) |
| `window !== window.top` | `dim.js` does nothing, so a module's iframe draws no second layer |

While dim the wall's turn is paused, and its ten-minute shell reload waits for the turn to
resume. Screen supervision still relaunches a stuck panel, which works out dim again.

**Monitors.** A monitor attached but off is not an emergency. The kiosk's panels never sleep
(*Never* on AC); both are DisplayPort, so one switched off drops out of Windows, and the door
relaunches its window in place when it returns. Editing bay 1 sleeps its displays after 2 hours
idle. The roller's Vizio is on an HDMI-to-DisplayPort adapter; suspect the long blue-cored HDMI
cables first.

## kiosk-screen trove

[`troves/kiosk-screen/`](../troves/kiosk-screen/README.md) keeps a studio page on a screen a
host finds plugged in, by EDID product code, for a host that does not run the door. Editing bay
1's pool runs `screen.ps1 keep roller-tv` every minute: the depot's copy of the wall if the
share answers, else a wall rendered locally from `door.py` `wall_files()`.

## The kiosk's door

`machines/kiosk/door.py` on `[::]:8080` serves the welcome screen (`/kiosk/`: the check-in
code, the studio map, Wi-Fi codes built in memory from Credential Manager, the host footer),
the depot, the cameras, the turn and the idle screen, and writes the wall (no Wi-Fi codes) to
`\\10.209.1.1\DIGISTATION\.wall\` for the rolling TV. Every page reloads when `/revision` moves.
Layout: `machines/kiosk/node.yml`; the rest: [`PROFILE.md`](../machines/kiosk/PROFILE.md).

## Rooms

A room's hallway door is a tablet in a holder showing `/room/<room>/` from the door, any shape, landscape
first (an iPad Air 2 at the podcast studio, on `digitization.local`). `machines/kiosk/rooms/<room>.yml` is
the room: its title, two sentences for somebody passing, the code (the site, not check-in), its name in the
classes list, and its gear (`id`, `name`, `say`, `count`, `trove`, `usually`). The page never dims: the
tablet is put away when nobody is in. It shows who is hosting (the last host reply, while its `until`
holds), else who is at the desk or next (hosts.yml), this room's next classes, and the gear lit as the last
reply left it, or as `usually:` says while no reply has spoken. The small `Staff` link opens the wizard.

## Replies

A wizard is a page that helps one person form one reply, and only that: the form's checks exist to make
the shape, never to refuse. `fcpm.reply/v0` names the wizard (`wizard:kiosk+lights`, `wizard:kiosk+host`,
`wizard:kiosk+checkin`)
and the wizard's commit (`at`, the form's version), and carries `issued`, a `nonce` and `sig: null`. The
reply travels in a bottle: a signed transfer (the scanner trove's composer; Ed25519, the phone's own key,
its fingerprint the pseudonym), poured as AC1 fountain frames at 48 bytes a frame, so every bottle is a
video from the first byte and a dented, shuffled or lossy catch heals; or the same bytes set down over the
LAN (`POST /drop`). Either way it is kept first, as the file it arrived as, and read on the door's next pass
(`replies.py take`, every 20 s): applied to the room's state, or held with the reason (`held/`,
`log.ndjson`). Nothing is refused at the door and nothing is applied on arrival. Held: not JSON, a payload
whose hash does not match, an unknown wizard or room, `issued` more than a day from now (for a form's
answers, `wizard:site+answers`, only a day ahead: answers are good however long they were kept), a nonce
seen before, an `until` already passed. The signature is read by the composer under Node (`verify-bottle.mjs`);
without Node the payload's hash is still checked and the reply applies as `unverified`. A phone without
Ed25519 (Safari before 17) pours the same frames with no signature: the hash alone is checked and the
reply applies as `unsigned`. A signature that is there and wrong is held. For `kiosk+host`,
unsigned and unknown-key replies apply too: being on the studio's network is the staff's authority for
this. `trust` is recorded (`friend`, `signed`, `unsigned`, `unverified`), and `replies.py trust
<fingerprint> <name>` names a phone. The eyes' path (`troves/scanner` `page.py` handing a catch to
`replies.drop_frames`) is not wired yet; the reader is.

### wizard:kiosk+checkin

The public `/check-in/` (docs/identity.md#check-in), the first wizard the site itself serves. The tap
keeps a reply on the visitor's phone; `#show` pours it (`site/assets/js/bottle.js`, the composer vendored
in `site/assets/js/composer/`) whenever they hold it up, and the camera's catch lands here. Applied, it is
one line in `visits.ndjson`: `seen` (when we read it: the arrival), `issued` (when they made it), name,
email, reason, `by`, `trust`. Every field may be empty, and unsigned replies apply. The same reply shown
twice is held the second time (its nonce). `replies.py status` counts today's visits.

```json
{"schema": "fcpm.reply/v0", "wizard": "wizard:kiosk+checkin", "at": "4a33627", "name": "Sam Rivera",
 "email": null, "reason": "Class", "issued": "2026-10-28T21:31:38-06:00", "nonce": "…", "sig": null}
```

### wizard:site+answers

Any form on the site (`/submit/`, `/learn/`, `/join/`, `/reserve/`): its reply, kept on the phone before it
was sent (docs/identity.md#yours), shown from `/you/`. It goes where the tanks' replies go, the drain's
archive (`<tank>/` in the `answers` label ([residency](residency.md))), one file per reply in the site-worker's record
shape, `origin: "camera"`, with `issued`, `by` and `trust` beside. The tier picked on `/join/` rides in the
answers as `sku` and is lifted out to the record's `sku`. A reference the archive already holds (it went
by the tank too) is noted and not written twice. Fields are kept as they came: the tank's schema is the
site-worker's to apply.

```json
{"schema": "fcpm.reply/v0", "wizard": "wizard:site+answers", "at": "5321690", "tank": "program",
 "reference": "68ea9429-…", "answers": {"first_name": "Ada", "email": "ada@example.org", "copyright": true},
 "issued": "2026-10-28T23:29:02-06:00", "nonce": "…", "sig": null}
```

`python3 machines/kiosk/test_replies.py` feeds `replies.py` real bottles made by the site's composer, signed and unsigned.

### wizard:kiosk+host

`/host/?room=<room>` on a staff phone: your name (hosts.yml's people as one-tap picks, remembered on the
phone), Hosting or Left, until (23:59 by default), and what is in the room.

```json
{"schema": "fcpm.reply/v0", "wizard": "wizard:kiosk+host", "at": "64b194e", "room": "podcast",
 "hosting": true, "host": "Autumn", "until": "2026-10-17T23:59:00-06:00",
 "present": ["rodecaster", "mics", "headphones", "camera-6k"],
 "issued": "2026-10-17T14:02:11-06:00", "nonce": "…", "sig": null}
```

`hosting: false` is leaving. `present` is the whole list each time; gear the room does not list is
ignored and noted in the verdict. The public check-in's pass offers *Hosting a room? Check in as
staff*: the wizard on the board's LAN name (`_data/lan.yml`, at the root), the typed name carried in `?name=`.

### wizard:model+up

`/models/` on any helm: bay 1's models (`machines/production/models/`), each with its state on bay 1's
server, and a tick for each. *Keep this line-up* sets this down at that helm:

```json
{"schema": "fcpm.reply/v0", "wizard": "wizard:model+up", "at": "ee44cc3",
 "up": ["qwen3.5-9b", "gpt-oss-20b"], "issued": "2026-11-06T20:46:29-07:00", "nonce": "…"}
```

`up` is the whole line-up each time; there is no default model, and `[]` is none up. A bay's helm applies
it, by its own job's `model.ps1 pick`. Production's is the one by default; `"job": "editing-bay-2"` in the reply
sends it to bay 2's helm instead (both hold the wizard in `helms.yml`). The `/models/` page does not offer
that choice yet. The pick is started and left to run (a model it lacks takes minutes to fetch; its words go
to `model-pick.log` beside the replies). A name the spread does not have is held. On the studio's
network, like `kiosk+host`, being there is the authority.

### wizard:keys+birth

A machine's own reply, not a person's: `fcpm keys birth` sets it down at the machine's own helm,
which passes it to the keystore's (digitization's, in `helms.yml`):

```json
{"schema": "fcpm.reply/v0", "wizard": "wizard:keys+birth", "at": "6b2b5b7", "job": "editing-bay-2",
 "host": "BAY2", "key": "ssh-ed25519 AAAA… fcpm editing-bay-2 BAY2 2026-11-10",
 "issued": "2026-11-10T01:12:00-07:00", "nonce": "…", "sig": null}
```

Applying it is putting the key in the keychain as `birth <job>`, through its door by the helm's own
holder key. While the keychain does not take it, it waits in the inbox and is tried each pass. Held: a
`key` that is not one ssh-ed25519 public line, a `job` with no profile in `machines/`, or a `host` its `names` lacks.

### wizard:library+ask, wizard:library+urgent

`/library/ask/` on the site (`site/studio/library.md`): an ask of the library's receptionist. Ticking *This is urgent* makes it
`wizard:library+urgent` instead. The asker picks the lane, so nothing behind the camera has to guess:

```json
{"schema": "fcpm.reply/v0", "wizard": "wizard:library+ask", "at": "7fa8e20", "to": "receptionist",
 "words": "Which holding has the most video?", "issued": "2026-11-16T03:10:00-07:00", "nonce": "…"}
```

Production's helm holds both (`helms.yml`), so a reply caught anywhere is passed there. Applying it is
setting it down in the library's inbox, `~/code/library/inbox/<lane>/`, one file per ask. A seat takes
it from there on its round (docs/library.md, The receptionist's inbox). Held: no `words`, more than 2000
characters, a `to` that is not a seat's name, or a `holding` that `library.yml` does not declare.

## The board

Helm's board, at the bare name (`fcpublicmedia.local`), is our index: a menu of nouns (Jobs, Sites, Library, Streams, Screens,
Rooms, Asks, Seats, Models, Machine), each a section of rows, one row a page here or a name on the LAN. Every row
shows however the board was reached (by name or by tailnet number); a LAN name may not resolve from away.

**Jobs** is every profile in `machines/`, with its first line and its state: where this machine wears it, its crew's
lines (a kept line down is said, in red); elsewhere, whether its helm (`helms.yml`) answers, or which machines wear
it. **Spend** is what this helm has paid the API, from the seats' own records (`seats/runs/<nonce>/run.json`): the month's
total on the board, and `/spend/` every call: when, which seat, who called it and how far it was trusted, the call's
number, what it read, the tokens the API counted and their price at `seats.yml`'s. `/spend/now` is the same as JSON,
and `machines/digitization/seats status` says the month's total. Nothing here asks the vendor.

`/jobs/<job>/` is one job: who wears it, its helm and what that holds, its crew's lines here, and its PROFILE.md.
`/qr/` is the scanner as a page. Opened on this machine's own screen (localhost, a secure page, so the browser may
open a camera) it is the camera itself: the BRIO's picture, and under it every frame hit as a mark, yellow when the
frame is new and muted when already seen. Every frame names its bottle, so each bottle in view is a row at the top
of the inbox while it is built: a bar of chunks, one per block it needs, lit as they are recovered (`catch.mjs`), the
row lit again by every hit, repeats too (a phone left showing it, or the same bottle shown twice). It is set down at
`/drop`, as its frames, once: the moment it is whole, or once nothing new came for 8 seconds, as the scanner's
`page.py` does. Its row then follows the drop (`GET /drop/<name>`) to applied or held, with the door's reason. Anywhere it shows the Pi's
eyes, the door's inbox, and what the scanner last heard (its own `events.log`), asked again every 10 seconds. It is the
admin side of the public site and speaks its language: the masthead band, the yellow rule, a menu that is data.
`machines/kiosk/board.yml` is that data (title, href, one line, `staff`, `live`), with `from:` rows made from what
the machine knows (rooms, seats, wallpapers), so a static site can fill the same menu later.

Two things stand out on a row. **In action**: a row whose `live` state is happening gets a yellow state on the
right and a yellow edge (red when it is on air), and its noun is underlined in the menu. **Staff**: a host's or
keeper's function carries a blue edge and the word, marked rather than hidden. The states come from `/board/now`,
asked after the page is up and every 30 seconds, each on its own, so a slow box never holds the page: the deploy,
the relay's own `relay.json` and Cablecast's destinations, the loop, the asks, bay 1's models, each room's host,
each seat's last run. Blue is the board's own until the brand carries a staff colour.

## Helms

A helm is a door: the board and its pages, and the intake (Replies). Every machine may run one, and
running one is that machine's consent to take what a peer helm passes it. Helms are peers: none is in
charge, so losing one (digitization's power, 2026-11-06) leaves the others whole. Nothing else commands
one machine from another; other crews coordinate through helms.

`machines/helms.yml` says where each job's helm answers and which wizards only it can apply. A reply set
down at a helm whose job does not hold its wizard is not read for its meaning there: on the next pass it is
passed as it came, byte for byte with its signature, to the holding helm's `POST /drop`, and kept in
`routed/` with the name it was kept by there (`GET /drop/<name>` says `routed`). While that helm does not
answer, or has no address yet, the reply waits in the inbox, said once in the log, and goes on a later
pass. When several jobs hold a wizard, the reply's `job` says which, and else the first listed does. The
nonce is spent by the helm that applies it. Which jobs a machine wears is `machines/binding`'s answer.

Bay 1's helm is the production crew's `helm` line: `door.py serve` with `FCPM_DOOR_WATCH=commit,replies`,
so it keeps the intake and the pages but not the media node's depot, wall or camera, on 8080 for the
switched network (`fcpm helm grant` places its one rule). Bay 2's crew orders the same line from bay 1's
menu (`machines/editing-bay-2/services`). A guest's laptop on the guest network reaches
none of this; the same reply reaches a helm by the camera instead.

An **intake** (`helms.yml` `intakes:`, the qr job first) is a box that keeps what its camera and its /drop
catch and hands every reply on, applying none: a reply some helm holds goes to that helm, any other to its
`hands_to` helm. It joins rather than leashes: it runs on its own and only its replies cross. A box that wears
a helm's job too applies that helm's wizards itself. A helm's console lists the intakes after the helms, joined
while one answers and hands to it. Not built yet: helms finding each other rather than reading helms.yml.
