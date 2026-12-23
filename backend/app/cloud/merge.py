"""What happens when two computers changed the same record while they were apart.

"base" is the record as both computers last knew it, or None if they never agreed on it.
Nothing here reads a database, so every rule can be tested by itself.
"""

from dataclasses import dataclass, field
from typing import Any

Data = dict[str, Any]

# Words that a person wrote. SautiNexa never chooses between two versions of these.
ASK = {
    "church": ("name", "location"),
    "record": ("title", "preacher", "summary", "topics", "key_points"),
}


@dataclass
class Merged:
    here: Data | None  # what this computer should have
    online: Data | None  # what the online copy should have
    # Fields for a person to decide, with the value from the other computer.
    ask: dict[str, Any] = field(default_factory=dict)


def merge(
    kind: str,
    base: Data | None,
    here: Data | None,
    online: Data | None,
    already_asking: frozenset[str] = frozenset(),
) -> Merged:
    """Both sides changed. Usually one of them changed something that the other did not."""
    if here is None or online is None:
        # A deleted line stays deleted, because it may have been private. Anything else comes back,
        # because somebody worked on it after the other person deleted it.
        kept = None if kind == "line" else here or online
        return Merged(kept, kept)
    if kind == "passage":
        # Its parts belong together, so the latest decision wins as a whole.
        newest = here if (here["decided_at"] or "") > (online["decided_at"] or "") else online
        return Merged(newest, newest)

    mine, theirs, ask = dict(online), dict(online), {}
    for name, there in online.items():
        ours = here.get(name)
        before = base.get(name) if base else None
        if ours == there:
            continue
        if name in ASK.get(kind, ()):
            if name in already_asking:
                clash = True
            elif base:
                clash = before not in (ours, there)
            else:
                clash = bool(ours and there)
            if clash:
                mine[name], ask[name] = ours, there
                continue
            if not base:
                mine[name] = theirs[name] = ours or there
                continue
        if name == "ended_at":
            mine[name] = theirs[name] = max(ours or "", there or "")
        elif base and there == before:
            mine[name] = theirs[name] = ours
        # Otherwise the online copy wins, for things such as the colours of the slides.
    return Merged(mine, theirs, ask)
