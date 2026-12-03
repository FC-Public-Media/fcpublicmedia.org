# Cards

A card boots known-good FCPM code on any machine. It is not a job: its type says what it carries,
and the checkout on it holds every job's profile. Every card boots through Ventoy, whose key is
enrolled where Secure Boot is on.

    machines/cards/build TYPE /dev/sdX sdX       erases the card; a window on this screen asks first
    machines/cards/extend TYPE /dev/sdX sdX      adds the partitions and boot images its type names and it lacks; erases nothing
    fcpm card [sync /dev/sdX]                    the cards plugged in here, how far behind; sync brings one current, the same steps every time
    fcpm provision [JOB [DISK]]                  at a box booted from a card: puts JOB on its own disk from what the card carries

| type | boots | carries | |
|---|---|---|---|
| [`steward`](steward/card) | Debian XFCE live, 4G persistence; SystemRescue; Alpine, reachable as `steward.local` | origin (origin.local's), toolbox, kit, code, home | brings FCPM back with nothing else around; the card that provisions. Fits any card or drive of 24 GB or more |
| [`lan`](lan/card) | Alpine, diskless | kit, code, home | leans on the LAN: code from digitization, packages from the internet |

A type is a folder: `card` (its partitions, `name:fs:size`), and `fill`, which `build` runs on each
one. A size is fixed (`2G`), `fit` (what goes there, and room), or `rest`. Building a card erases it: Ventoy's boot partitions
have to come first on the disk. The home is encrypted under its holder's passphrase, asked in a window, and belongs to account
`user` on every type, so a home moves between cards unchanged.

## lan

- **kit** (FAT, readable anywhere) at `/media/lan-kit`: Alpine's package cache (`cache/`, signed by
  Alpine), the saved settings (`card.apkovl.tar.gz`, written by `lbu commit`), `bin/claude`.
- **reachable**: sshd at boot, keys only, root by key for whoever [`lan/keys`](lan/keys) names, with the card's own
  host keys kept in its settings. So a workstation can drive the card, and install a job from it onto a
  fresh box's own disk (`machines/<job>/install root@card.local DISK SERIAL`). `kit` makes every card so,
  including one built before this. `shutdown` turns it off (`-r` reboots), as a person expects.
  [`lan/kit DIR`](lan/kit) makes or refreshes one on any Linux; saved settings already there are kept.
- **code** (ext4) at `/srv/code`: the checkout that built the card, outside the home so a job can
  start before anyone unlocks it.
- **home** (LUKS) at `/home/user`: tty1 ([`lan/seat`](lan/seat)) asks its passphrase, then logs in;
  logging out locks it.
