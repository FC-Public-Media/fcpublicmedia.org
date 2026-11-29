# The keystore

**Built since: [`machines/keychain`](../machines/keychain/PROFILE.md), FCPM's one keychain for operations (public-run projects keep theirs apart, beside it), on the
origin's box.** Every key held anywhere ends up in it. The keychain's ledgers: `machines/<job>/keys.yml`, read by `machines/keys`.

## Birth

`fcpm keys birth` makes a machine's own key, once, and its private half never leaves it. On Windows the
OpenSSH agent holds the private half and no file does. On Linux it is `~/.ssh/fcpm-<job>`, mode 600. The
public half, `~/.ssh/fcpm-<job>.pub`, is shown as text and as a QR code.

The same verb puts the public half in the keychain, as `birth <job>`. It goes as `wizard:keys+birth`
(docs/kiosk.md) through the machine's own helm to the keystore's, digitization's, which puts it through
the keychain's door. The verb follows it there and ends only when the keychain has it, saying so, or
says plainly where it stopped. Once there, `~/.ssh/fcpm-<job>.keychain` says so and a rerun sends nothing.

A machine our main expects is let in by it. The keystore's helm takes a birth only from a computer its job's
`names` lists, and the keychain keeps the public half in `/srv/births/<job>.pub` too. Within a minute the
keychain's door and the origin's both take that key as `machine <job>`, beside HOLDERS and KEYHOLDERS.
That is a job's first birth. A job whose key KEYHOLDERS already holds on main is born as that key, so nothing else can be born first in its name. Another key for a job already born is a change of identity, which is asked
for, never made: the keystore's helm pushes a branch `keys/<job>-<when>` to the origin changing the job's
KEYHOLDERS line, and opens its pull request once the relay carries it. The merge is the consent. Then the origin's
door takes the new key within a minute, and the keychain's born key follows main. Until then the first key stands.

On a bay nobody runs it: `fcpm install` holds [`machines/bay-keys.ps1`](../machines/bay-keys.ps1), which writes
`~/.ssh/config`'s `fcpm-origin` and `fcpm-keychain` by this key, pins origin.local's host key
([`machines/origin/known_hosts`](../machines/origin/known_hosts)), and runs birth until the keychain has it.

The first agent-held key on Windows asks an administrator once to turn the agent service on.
Git's own ssh does not talk to that agent, so a checkout that fetches by this key sets
`core.sshCommand` to `C:/Windows/System32/OpenSSH/ssh.exe`.

## The keystore (design)

The secrets FCPM holds (`keys.yml`: Stripe, Cloudflare, Cablecast, YouTube, Microsoft 365) live today
as files on the machine that uses them. The keystore is where they go instead, as a job of its own:

- **Inert at rest.** Every value is sealed with age. What the keystore keeps is ciphertext, safe to
  back up and to move to a new profile, which is how a move is proved. The identity that opens it is
  the one live thing, and it stays locked.
- **Not the origin.** The keys do not sit beside the source. The keystore is its own name on the LAN,
  `keystore.local`, whose only page asks for an unlock. It may start on digitization, but as a
  job that can be moved.
- **Unlock is an escalation.** A request comes in through the QR inbox, and a board wizard signs it,
  by passkey, the way a publishing device approves another (docs/identity.md). It can take two
  steps. First the wizard says "I am here", so the keystore knows an answer will be timely. Then the
  real request comes while the phone is still in the cradle. The store opens for that one request
  and closes again.
- **Delivery is sealed to the one who asked.** A value is sealed to the asking machine's own key, the
  one from its birth. So it can travel by any road (the inbox, the repository, the share) and only that
  machine opens it. A secret can be lodged to be delivered once and then gone, like `keys offer`'s
  one-time page.
- **Act rather than hand over.** Where the keystore can do the thing itself, it does, for example
  registering a newborn's signing key on GitHub. The secret then never leaves it.

Open: what holds the keystore's own identity while it is locked. Also open: a Windows bay's age
identity. The agent signs with an ed25519 key but will not decrypt with one, so a bay needs a second
key, which Windows protects (DPAPI). And the talk-back screen: a reply to the phone that is still in the cradle.
