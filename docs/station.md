# Station

This repository is the website and the station: it owns what it means to be on an FCPM machine. It
is checked out on several machines at once, and every checkout is the same repository. station-node,
DiscoveryWritten's workstation in the studio, is the prototype; FCPM copies its shape, not its role.

## Public repository

- Only what works by the encrypted-by-specification path is built here; a capability that needs a
  secret in the repository stays out. So a clone on any machine is safe, and is a backup. Check
  every addition against that.
- Secrets live in Credential Manager or the certificate store (non-exportable). No personal data in
  commits, including names from bookings.
- station-node's private-client configurations do not come here. Splitting work and granting it
  securely to other workstations does.

## Rules

- The website builds and serves throughout; everything else is background to it. Its domain may change.
- We commit source; station-node builds and deploys. This repository is mounted in its library at
  `library/FCPM/fcpublicmedia.org`, and publishing stays there: no FCPM machine grows a publishing
  path. How the live site is built: [site.md](site.md).
- Station-like services move from station-node onto FCPM machines. One repository, one journal.
- There is no escalation system. Failed work that needs somebody told goes to the board president.
- Machines reach each other outward only: code by commit, media through the depot, talk by session.

## Machines

| called | profile | answers to | what it is |
|---|---|---|---|
| production | [`production`](../machines/production/PROFILE.md) | `BAY1` | sticker "editing bay 1"; Windows 11 Home, the strongest machine |
| kiosk | [`kiosk`](../machines/kiosk/PROFILE.md) | `200-FCPANEDIT2` | the old editing bay 2, now the media node: door and screens ([kiosk.md](kiosk.md)) |
| | [`editing-bay-2`](../machines/editing-bay-2/PROFILE.md) | `BAY2` | "bay 2"; Windows, the twin of editing bay 1 |
| | [`digitization`](../machines/digitization/PROFILE.md) | `digitization` | Debian: FCPM's git origin; takes the `digitization` crew from station-node |
| | [`dj`](../machines/dj/PROFILE.md) | `dj` | Debian, headless: the test server and static CI, and the streaming (was Editing Bay 3) |
| | [`thin-client`](../machines/thin-client/PROFILE.md) | unfilled | a donated HP t510 in the control rack: the kiosk's overflow console, beside the scanner; to be reformatted |
| | [`bounce`](../machines/bounce/PROFILE.md) | `bounce` | a Raspberry Pi 3 with a camera: the member-site box prototype; it wears [`qr`](../machines/qr/PROFILE.md) too, joined, at `qr.local` |

The bays answer to `BAY1` and `BAY2`; in conversation use the called name (`machines/<profile>/called`).
The bays share one account with a PIN; identity there is a browser profile. [Jobs](../machines/README.md).

## Profiles

A profile is a directory in `machines/` with a `PROFILE.md`. It describes its machine so an agent
arriving there does not have to work the environment out. It may also hold `names`, `called`,
`MANIFEST`, `GRANTS`, its own `gear.yml`, `crew.yml` or `toolkits`, a `check.ps1` or `check.sh`
(what files cannot say: tools, settings, tasks; changes nothing), `bay/` (payload records and
proofs), `code/` (the `~/code` root) and `home/` (files placed in the home). A file or folder is a
claim to have the thing it names; absence is a complete answer, so add one only when it is real.

`machines/binding` prints which profile this checkout wears. `names` is intent, one
`platform key value` line per platform; the machine is asked at run time: `darwin LocalHostName`
(`scutil --get LocalHostName`), `windows ComputerName` (`%COMPUTERNAME%`, else `hostname`), `linux
Hostname` (`hostname`). Which profile is worn is never committed, since that file would be copied
to every other machine. The key must be its platform's (macOS's `ComputerName` is not Windows'
`COMPUTERNAME`); a bad line is reported and ignored. Matching is case-insensitive. No match is the
clean state and exits 0; a host named by two profiles wears both, each with its own supervisor. Tests: `machines/test_binding.py`.

## Crew and gear

`machines/crew.yml` (who can be started on a machine, and how: a roster, not a startup script),
`machines/gear.yml` (software put there on purpose, and who may replace it) and `machines/toolkits`
(`<language> <tool> <arrives by>`) are the default, Windows and winget. A profile's own copy replaces
it whole, never merged. Why an agent runs here is [advocate.md](advocate.md)'s, not the crew's.

Gear on Windows is whatever winget owns. An entry has `gear`, `for`, `package` (winget id) or `at` (a
path), `provisioner` (`winget`, `bay`, `hand`), `updates`, `restart-tier` and `holds` (what an
upgrade must not lose). Presence is never written: `check.ps1` finds it, and an absent entry is
`WANTED`. A macOS profile's own `gear.yml` uses `bundle:` and `brew | mas | hand`; a Linux one,
`package:` (an apt name) or `at:`, and `apt | hand`, with `check.sh` asking dpkg.

`answers: [program, ...]` says which of the Tell's needs an entry meets ([`../tell.yml`](../tell.yml)
`needs:`, the programs that holding our lines takes). The Tell names what, never how: a machine's gear
is the how, and `check.ps1` says `WANTED` for a need no gear answers. A hosted runner is one more
machine, so a workflow that needs `age` should read the same list, not carry its own `apt-get install`.

## fcpm

`machines/fcpm` is the crew's one switch: every verb a person runs is `fcpm <verb>`, the same in cmd
and PowerShell (`fcpm help`). A step that needs a path, an interpreter or a choice of shell is a gap
in `fcpm`. Verbs are for people; a task names the tool itself, because a grant pins the tool's blob.
`fcpm`'s own blob is pinned by a proof, so change it only with a new one. On Windows,
`machines/fcpm.cmd` runs `machines/fcpm` beside it with Git's bash; the profile's MANIFEST puts the checkout's `machines` on PATH. `machines/fcpm.yml` says
what does each verb per platform. A verb this machine does not do (`not:` for its platform, or a profile's own
`.ps1` it does not carry) is no verb here, as a typo is: `fcpm help` lists only what is.

| verb | does |
|---|---|
| (none) | the watcher, `machines/watch` |
| `status`, `install [JOB]` | `sync`; `install` first brings this checkout from the origin's main ([`machines/pull`](../machines/pull)), then puts the profile on and the engines. A job named is put on by `sync -p` |
| `keep` | the branches the origin keeps current with main ([`origin/KEPT`](../machines/origin/KEPT)), as its last beat left them |
| `check`, `pool`, `runnables` | the profile's check; `machines/pool.ps1` where the profile holds it; `machines/runnables` |
| `dev on`, `dev off` | the origin's beat: origin.local asks GitHub every ten minutes, or weekly. The bays' crew `follow` line pulls from the origin every 5 minutes either way ([`machines/follow`](../machines/follow)) |
| `audition`, `drobo`, `share`, `audit`, `hosts` | the profile's own `.ps1` of that name |
| `recorder`, `screen`, `crew`, `pools`, `post`, `camera`, `ti89` | [troves](../troves/README.md) and [machines](../machines/README.md) |

`fcpm` alone shows the machine, how far this checkout is behind the origin's main, placed files that
differ, the root's server and the screen, and offers to bring in the latest and install it.

A bare Windows
machine starts from [`machines/start.ps1`](../machines/start.ps1), which needs winget and the machine's key
at the origin: Git (machine-wide), this repository cloned or pulled from the origin into `~/code/refs/`, every `provisioner: winget` package in the job's
`gear.yml` (else `machines/gear.yml`) not yet installed, then `fcpm install JOB`. A job whose `names`
does not list the computer yet is put on all the same, with a warning.

## Sync and MANIFEST

`machines/sync [-p PROFILE] [status | install | mirror]` is shell, for machines without Python. It
finds the profile the way `binding` does and reads its `MANIFEST`. `status` (default) says what
differs and runs the check (`SYNC_CHECK=0` skips it). `install` puts the profile on; a person runs it,
never a session, and the crew's `follow` line runs it again when the mirror moves and every 15 minutes, so what
the MANIFEST maps is what is there, whatever was put there by hand. It never destroys what only this
machine has, and keeps nothing else: a file it replaces goes to `<name>.pre-sync` only when it had
changes of its own (never over one already kept), and an aside that holds only what sync had placed,
as git or its record of the last compiled `settings` has it, is let go. An existing clone is left, and
a `gone` path that neither a commit nor sync's own record holds is named and left. A home path that starts `./` is in this checkout instead (the compiled GRANTS, the checkout's `machines` on PATH). A `system` line asks for an administrator only when `FCPM_DESK` is set, as `fcpm install`
sets it; the crew's `follow` line, unattended, leaves it differing for the next. `mirror` copies the machine's files back into a `work/` worktree for a PR.

Whatever runs here on its own is mapped: a file by `mirror`, a task by `held`, and a script it runs is
the committed file in the mirror, never a copy that could drift from it.

| `MANIFEST` mode | `mode  path in the profile  path under ~` |
|---|---|
| `mirror` | a carried file, copied, not linked |
| `clone` | a file of repository URLs; any missing is cloned. This repository and station-node's mirror are cloned by hand |
| `settings` | the named profile's GRANTS, compiled, written to the path. Never stored in the repository |
| `path` | a home folder put on the user's PATH |
| `system` | a script in the profile holding a file of the system's (`script check`, `script install`); the path is `-` |
| `held` | a script holding something of this machine's that is no file, a scheduled task (`script check`, `script install`), run from the repository; install runs it whenever check says differs, unattended too. The path is `-` |
| `gone` | a home path no longer mapped (the profile path is `-`): removed when a commit holds its contents (as text: line endings and trailing blank lines aside) or sync placed it as it is, else named `stray` and left; kept while a `held` line before it did not take |

## Sessions

- A machine's root is `~/code`: `refs/` and `work/` are sheds ([workshed.md](workshed.md)); the references
  anyone keeps are the library's `refs` branch. `work/` is one of the workshed's sheds, and a person's worktrees are in
  whichever shed they keep, each bound in `machines/<job>/workshed.yml` ([workshed.md](workshed.md)). What a bay runs is
  `~/code/fcpublicmedia.org`, from the origin's main, and sessions start there: their instructions are the repository's
  own `CLAUDE.md` and `AGENTS.md`, which send them to the profile's `code/AGENTS.md`.
- At sign-in the checkout runs an unnamed Remote Control server, `claude remote-control`, with its
  one home session. Only with that session does the server read its bookmark
  (`bridge-pointer.json`) and come back as the same environment, so the sessions listed under the
  machine still answer after a restart; production freshens the bookmark so a night off keeps
  it too. Nothing is revived: an old session waits for a message, a finished one stays finished.
  Other sessions start from zero at claude.ai or on the phone. A server is bounced when signed
  out, and when older than the installed `claude.exe` once calm for 15 minutes. Production does
  this in `machines/pool.ps1`; the kiosk's door still runs `--no-create-session-in-dir`, so its
  listed sessions lose their link at every restart until it adopts this.

## Runnables

| layer | says | where | written by |
|---|---|---|---|
| census | every runnable this checkout carries, and its blob | `machines/runnables`, printed | nobody |
| claim | per verb: its narrowest shape, and what it touches | `machines/CLAIMS` | the tool's author |
| proof | this holder, at this blob, does what it claims here | `runnables.proven` on the library's `retain/<profile>` | `machines/runnables prove` |
| answer | what this crew may run without asking | `machines/<profile>/GRANTS` | the crew, by merged PR |

A `CLAIMS` line is `holder | run | shape | class | says`; `run` is `sh` (Git Bash), `python` or
`powershell`; `shape` follows the holder on the command line (` *`: any further arguments, `-`:
none). Classes, with their default answer: `read` (changes nothing) and `inside` (writes only in the
checkout) allow; `outside` (the host, the depot) and `desk` (a person or an administrator) ask;
`secret` (a credential) and `service` (a job's own verb) deny.

- Being on the census grants nothing; a runnable with no claim is undeclared and matches no rule.
- In auto mode the harness honours narrow allow rules and suspends broad ones (`Bash(*)`, wildcarded
  interpreters). A compound command needs every part to match. Rules are read from the directory a
  session starts in (the checkout) and are relative to it. A rule names the script, never the interpreter.
- An unproven allow is left off, not made an ask (a background session cannot answer one).
  Admission is a merge to `main`; a profile may narrow an answer, never loosen one.

`machines/runnables prove <profile> <holder> --by <who> [--exercise]` needs the holder worn, committed and
unchanged; `prove <profile> --all --by <who>` proves every worn holder not yet proven at its blob, and the
bays' `follow` line runs it each time it moves, before the grants are compiled. It runs each `read` verb as the canonical Bash runner starts
it; nothing may change in the checkout or `%LOCALAPPDATA%\<profile>\bay` and `troves`. It appends
`holder blob date ran:... [exercised:...] [deps:<path>@<blob>;...] by:<who>`; `inside` verbs ride on
that line, and `--by` names who read the code (`follow`, when the machine proved it on its own). The line is a
commit on the machine's library branch `retain/<profile>`, handed to the LAN's origin. `--exercise` also runs
the GRANTS cycle, watched; follow never does, so an exercised verb waits for a person.

## GRANTS

`machines/runnables compile <profile>` turns GRANTS into harness settings; `sync install` places them at
`~/code/.claude/settings.json`.

| line | means |
|---|---|
| `checkout <path>` | where the admitted code is, relative to `~/code` |
| `runner <run> <tool> [prefix]` | how a `run` is typed. The first per run is the only allow form; every form gets the denies |
| `wears <holder>` | answer only for these holders; with none, for every claim |
| `narrow <answer> <holder> \| <shape>` | tighter than the class, never looser |
| `host <ask\|deny> <rule>` | a command not ours. Never an allow |
| `depends <holder> \| <path>` | a file the holder reads at run time; its blob is part of the proof |
| `exercise <holder> \| <shape> ; ...` | the cycle `prove --exercise` runs. `untouched <path>`: listed the same after it; `quiet <image>`: not running before or after; `expect <file> <text>`: text it must append |
| `admit allow <holder> \| <shape>` | an `outside` verb, allowed once proven and exercised at its blob |

`{LOCALAPPDATA}`, `{APPDATA}`, `{USERPROFILE}` expand on the host. A deny matches typed text, not
the act: it is a floor under the classifier, and a secret is walled by where it lives.

## Bay

The bay is how an FCPM machine takes in outside software on purpose: receive (from the vendor), verify
(the vendor's hash; Authenticode on every executable), stage (unpack where nothing running looks),
install (at its restart tier, keeping the previous copy), confirm (it runs, and touched nothing else).

- Every executable must be signed by its vendor. A vendor that ships no Authenticode may be accepted
  on a GitHub build attestation (`gh attestation verify <file> --repo <vendor>/<repo>`), recorded
  with its workflow, tag and commit.
- Install needs an administrator for its grants, so it is a desk step; nothing installs unattended.
  Restart tiers: `none`, `app`, `job` (a task's `End` then `Run`), `session` (sign out and in), `machine`.

| where | holds |
|---|---|
| `%LOCALAPPDATA%\<profile>\bay\`, `bay.ndjson` | `received\`, `staged\<payload>-<version>\`, `cellar\<payload>\<version>\` (the rollback); the run log, a line per step |
| `troves/<trove>/bay/` | a procedure, with a `check` that changes nothing |
| `machines/<profile>/bay/<payload>-<version>.yml` | the record; `status:` `staged`, `installed`, `rolled-back`, `installed-outside`, `held`, `refused` |
| `runnables.proven` on `retain/<profile>` | proofs of our own runnables, the machine's own record |

## Engines

An engine is a submodule at the node root; the submodule is the declaration. Mounting one or moving
a pin is its own pull request by whoever owns it. In order of arrival:

| engine | state |
|---|---|
| `.advocate-engine` | mounted first |
| `.contact-sheets-engine`, `.library-engine`, `.enhance-engine` | mounted together. contact-sheets and enhance are private, `update = none`; library's residency wants are unanswered |
| `.tell-engine`, `.atlas-engine` | mounted together. We are our own Atlas, and our Tell registers to it |
| `.journal-engine`, `.proofing-engine` | wanted. The journal is a second build at the node root, apart from `site/` |
| ablative, bottles | ablative's tooling does not come, its observation is wanted; bottles not yet |

FCPM's library is the `library` branch, not a folder on `main`. It holds what is relevant to the
station where it is deployed, not an archive of all media: `trade`, `city` and `voices`.

## Intermediates

An intermediate is what we hand station-node to deploy ([members.md](members.md)): per domain,
`_intermediates/<domain>/` at the repository root, outside `site/`, built by jekyll-enough in a
browser with no Ruby. Nothing builds one yet.

- It holds `INTERMEDIATE.yml` (the manifest), `_site/` (rendered, preferred when fresh), baked
  `_layouts/`, `_includes/` and pages (collection documents as plain pages at their URL), and
  `_data/` and `_config.yml` only if some file could not be baked.
- A file's degree is `rendered` (final HTML), `baked` (site data resolved, forwarding includes
  collapsed, Liquid only on `page.*` or `content`) or `source` (the original, with what it needs).
- The manifest has `domain`, `kind: source-distribution`, `prefers: _site`, `built_from` (sha256 over
  every source's sorted path and sha256), `builder`, `files` and their degrees, `gaps`, and a
  `signature` by FCPM's key. A stale or missing intermediate falls through to rendering from
  source, never a refusal or a blank. Liquid a consumer cannot run is shown visibly uninterpreted.
