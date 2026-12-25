"""Keep a user's own API sign-ins on their computer, outside their jobs folder.

Used by tools/bunnings.py and tools/xero.py. One JSON file only the user can
read (~/.australian_builders_brain/keys.json), never in the jobs folder,
which may sync to Dropbox or be shared. ABB_KEYS_FILE points it elsewhere.
Nothing here prints a key. Standard library only.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


def location() -> Path:
    return Path(os.environ.get("ABB_KEYS_FILE") or Path.home() / ".australian_builders_brain" / "keys.json")


def _all() -> dict:
    try:
        return json.loads(location().read_text())
    except FileNotFoundError:
        return {}


def load(service: str) -> dict:
    return _all().get(service) or {}


def save(service: str, values: dict | None) -> None:
    """Store a service's values, or forget the service when values is None."""
    data = _all()
    if values is None:
        data.pop(service, None)
    else:
        data[service] = values
    path = location()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    # mkstemp makes the file readable by its owner only, before anything is in it.
    # shortcut: Windows ignores that mode; there it relies on the user's own profile folder.
    fd, part = tempfile.mkstemp(dir=path.parent, prefix=".keys")
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(part, path)
