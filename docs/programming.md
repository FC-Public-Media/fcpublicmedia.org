# Programming

## Cablecast

The Cablecast API (`https://reflect-fcpublicmedia.cablecast.tv/cablecastapi/v1`) needs no key and
allows any origin. The site snapshots it at build time into plain, indexable HTML. The one live call
is the "on now" strip (`site/assets/js/onair.js`), which stays hidden if the request fails.
Changing anything on the box (our show fields, the schedule) takes a token: [machines/broadcast/PROFILE.md](../machines/broadcast/PROFILE.md).

## The bulletin board

What channel 97 shows between programs is `FC-Public-Media/bulletin-board`, a repository of its own on the
origin: one page and `board.yml`, the words on it. Its README says how to change it and the addresses OBS
and Cablecast use. DJ proves it by its `.checks`; the static side serves the newest commit on its main with a
passed proof at `bulletin.fcpublicmedia.local` (`proved: true` in `machines/static/sites.yml`), and
`deploy-site` puts the same commit at `/bulletin-board/` on the site, which is where Cablecast's CG,
on the building's network, can reach it.

The CG has an API of its own, `/CablecastCGAPI/` (the Carousel API), separate from the one above, and it takes
a FrontDoor login (Basic auth), not the token: keychain group `cablecast-login`. Its model: a CG channel is
the whole screen; zones are boxes on it; each zone plays a list of bulletins (picture, video, clock,
weather, RSS, schedule, crawl, or *interactive*, a web page by its address). Reads of zones and
bulletins need no login (`/CablecastCGAPI/public/zones`).

## Sync jobs

| script in `site/bin/` | reads | writes | run by |
|---|---|---|---|
| `sync-cablecast.py` | Cablecast catalog | `site/_data/cablecast.json` | digitization's `refresh`, weekly |
| `sync-schedule.py` | Cablecast schedule, 365 days | `site/_data/airings.json` | the same |
| `sync-nonprofits.py` | IRS master file, region 3 | `site/assets/nonprofits.json` | the same |
| `sync-feeds.py` | `site/_data/feeds.yml` | `site/_data/member_programs.json` | by hand (no `feeds.yml` today) |
| `sync-calendar.py` | a published ICS calendar | `site/_data/calendar.json` | by hand |
| `propose-shows.py` | `cablecast.json`, `_shows/` | `_shows/<slug>.md` | `propose-shows.yml`, monthly (GitHub; opens pull requests) |

Standard-library Python except `sync-feeds.py` (PyYAML). The data lives on main: digitization's crew line
`refresh` ([`machines/digitization/refresh`](../machines/digitization/refresh)) runs the first three in a clone
of origin.local's main once a week (the crew asks daily at 03:53; it refreshes when main's last
"Refresh the site's data" commit is a week old) and pushes what changed to main. A source that fails keeps
main's copy. `refresh now` does it at once. The push wakes every follower, so the LAN's site has it
within the minute, and `machines/deploy-site` fetches nothing: it uploads what main has.

- **cablecast.json**: titled programs, newest first; untitled records are only counted
  (`untitled_omitted`); programs without a VOD stay as `watchable: false`. `local` marks categories
  in `LOCAL_PREFIXES` or `LOCAL_EXTRA`, the one judgement call: syndication dominates the raw list,
  so `recent_local` sits beside `recent` (24 each).
- **airings.json**: airings and first and last date, keyed by show id as a string, without filler or
  deleted slots; if nothing can be read, the old file stays. The run lists titles on several catalog records
  (untitled series, or duplicates splitting airing history) for the catalog's owner to merge.

## Feeds and podcasts

`site/_data/feeds.yml` lists member feeds under `sources:` (`name`, `url`, `kind`: podcast, video or
writing, optional `owner`), with `per_source` (6), `total` (24) and `months` (18). Any RSS 2.0 or
Atom feed works. Items show on `/meet/` under "made by members".

- Feed text is untrusted: the script strips markup (entities decoded first), drops non-http(s)
  links and caps lengths, and `site/meet.md` escapes every field again. Keep both halves.
- Each feed is retried five times, 404 included (YouTube sends spurious ones). A feed that still
  fails keeps its last items, unmarked. The job fails only if every feed failed and none was kept.
- The file is rewritten only when items change. `enclosure` is the media file, `image` a thumbnail.

## Shows

A show is `_shows/<slug>.md` at the repository root (no pages since 2026-10-25): `title`, `slug`, `kind`, `match.prefixes`,
`match.producers`, `producer`, `local`, and optionally `proposed`, `catalog_first`/`catalog_last`
(Cablecast record dates, not airings), `repository` (its own repository) and `pipeline`
(per-episode steps, see [troves/pools/README.md](../troves/pools/README.md)). Its episodes are
`cablecast.json` filtered by title prefix, case and punctuation ignored; there are no episode pages.

Cablecast titles are episode titles, so a person names each show. `propose-shows.py` groups
unclaimed titles by first word, names a group by the longest word prefix 80% of it shares (less
`ep`, `part`…), and needs 3 episodes; `propose-shows.yml` opens one pull request each, up to `limit`
(5) a run. Fix `title` or close it; delete `proposed: true`, which flags the page, once checked.

## Class mode

`site/_includes/class-config.html`, in `site/index.html` and `site/check-in.md`, bakes the schedule
in as JSON: the sessions in `site/_data/calendar.json`, the windows in `site/_config.yml`.
`pickSession` (`site/assets/js/classes.js`) checks it against the clock, without a request, every
minute while the page is visible. Windows: `soon` (`fcpm.classes.lead_minutes`, 90, before the start),
`late` (the first `fcpm.classes.late_minutes`, 45), `now` (the rest).

- Homepage (`classmode.js`): the class panel appears.
- Check-in (`checkin.js`): a class banner; the reason is `Class` unless the URL's `?reason=` names
  another listed reason; the button reads "I'm here for the class". Before the start, "I'm planning
  to come" stores the session in `fcpm.rsvp`, on the device only.
- The QR on the door always links to `/check-in/`; the page works out the class on arrival.

A session is `title`, `starts`, `ends`, `room`, `summary`, and optionally `signup` (default
`/learn/`), as `sync-calendar.py` writes them; nobody edits `calendar.json` by hand. A new class
appears at the next build after the calendar is synced. No calendar, no class mode: there is no
hand-kept fallback. On the roller TV: [roller-tv/README.md](../machines/kiosk/roller-tv/README.md#class-mode).

## Calendar

`python3 site/bin/sync-calendar.py --ics "$FCPM_CALENDAR_ICS" --weeks 12` reads a calendar published
from Outlook on the web (Settings, Calendar, Shared calendars, Publish a calendar); anyone with the
link can read it, so publish a dedicated public programming calendar. It keeps events not yet ended,
skips and lists repeating events (`RRULE`), and refuses time zones it cannot map.

Until that calendar is published, `calendar.json` is the same script's reading of the Wix site's
classes, frozen: `--file wix/events.ics` (the `wix` submodule's `bin/events.py`).

## Homepage

- The check-in panel with its QR and the class panel, then the on-air strip.
- `site/_data/featured.yml`: entries (`kind`: class, event, show or notice; `title`, `blurb`, `when`,
  `url`, `cta`, `starts`, `ends`) shown between `starts` and `ends` as of the build. The first is
  the large card; an empty list renders nothing.
- The live stream, the carriage list (`site/_data/watch.yml`), the latest eight airings, one per producer.
