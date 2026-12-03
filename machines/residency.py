#!/usr/bin/env python3
"""residency.py -- this machine's answer to residency.yml: each label bound to ~/code/residency/<label>.

    residency.py [status]      each label: where it is, and any old path not yet carried
    residency.py place LABEL   LABEL's path, made (and carried from where it was) if need be
    residency.py carry         every label made, and carried from where it was
"""
import os
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
DECLARED = HERE / "residency.yml"


class NotProvided(LookupError):
    pass


def places():
    wants = (yaml.safe_load(DECLARED.read_text(encoding="utf-8")) or {}).get("wants") or []
    return {w["label"]: w for w in wants}


def root():
    return Path.home() / "code" / "residency"


def _was(entry):
    return [Path(os.path.expanduser(w)) for w in entry.get("was") or []]


def carry(name, entry, at):
    """Each old path still real is moved into the place, and left as a link to where it went."""
    for old in sorted(_was(entry), key=lambda p: not p.is_dir()):
        if old.is_symlink() or not old.exists():
            continue
        if old.is_dir():
            if at.exists():
                print(f"residency: {name}: {old} and {at} both hold things; {old} left where it is", file=sys.stderr)
                continue
            at.parent.mkdir(parents=True, exist_ok=True)
            os.rename(old, at)
            old.symlink_to(at, target_is_directory=True)
        else:
            at.mkdir(parents=True, exist_ok=True)
            to = at / old.name
            if to.exists():
                print(f"residency: {name}: {old} and {to} both exist; {old} left where it is", file=sys.stderr)
                continue
            os.rename(old, to)
            old.symlink_to(to)


def place(name):
    entry = places().get(name)
    if entry is None:
        raise NotProvided(f"{name}: not a label residency.yml declares")
    at = root() / name
    carry(name, entry, at)
    at.mkdir(parents=True, exist_ok=True, mode=0o700 if entry.get("disposition") == "private" else 0o777)
    return at


def status():
    for name, entry in places().items():
        at = root() / name
        left = [str(w) for w in _was(entry) if w.exists() and not w.is_symlink()]
        print(f"{name:16} {at}{'' if at.exists() else '  (not made yet)'}" + (f"  still at {', '.join(left)}" if left else ""))


def main(argv):
    try:
        if argv[:1] in ([], ["status"]):
            status()
        elif argv[0] == "place" and len(argv) == 2:
            print(place(argv[1]))
        elif argv == ["carry"]:
            for name in places():
                place(name)
        else:
            sys.exit(__doc__.strip())
    except NotProvided as e:
        sys.exit(f"residency: {e}")


if __name__ == "__main__":
    main(sys.argv[1:])
