# Residency

What a machine writes outside its repositories is declared in [`machines/residency.yml`](../machines/residency.yml),
in the library engine's vocabulary (`.library-engine/RESIDENCY.md`): a **label** for each kind of thing kept, what it
`holds`, its `lifecycle` (`durable`, `transient`) and its `disposition` (`private`, `on-request`, `public`). The file
names no directories.

The machine binds every label to `~/code/residency/<label>`: `machines/residency.py place LABEL` answers the path,
making it if need be (`private` is made 700). A script asks for its label and has no path of its own, and no
variable that moves it.

    python3 machines/residency.py              each label, where it is, and any old path not yet carried
    python3 machines/residency.py place LABEL  the label's path
    python3 machines/residency.py carry        every label made, and carried from where it was

**Crew lines.** A service in a menu names the labels it writes: `writes: [answers]`. The crew does not start a line
that names a label `residency.yml` does not declare; its log says which.

**Carrying.** A label's `was:` lists where it lived before it was declared. The first ask moves it into its label and
leaves a link at the old path, so anything still holding that path keeps working. Each Linux `follow` carries every
label right after it pulls. When the old path and the label both hold things, the old one is left where it is and
`residency.py` says so.

**The check.** `machines/test_residency.py` (in `.checks`) fails a tree with a label missing its terms, a crew line
writing an undeclared label, or a script spelling a path a label replaced (or `XDG_*_HOME`, or one made up under
`~/.local/state`, `~/.cache`, `~/fcpm`).

**Not yet declared.** Windows machines keep their places under `%LOCALAPPDATA%` as their scripts put them. Secrets
stay where each profile's `keys.yml` says (`~/.config/fcpm/keys`). System places (`/srv`, `/var/lib/fcpm`,
`/var/log/fcpm`) are their installs'.
