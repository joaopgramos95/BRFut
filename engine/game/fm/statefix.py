"""Corrections to state divisions (data/scope/state_fixes.json): who plays in a state's first and second
division. Applied when a world is built, and to older saves at their next season roll-over (a league never
changes in the middle of a season)."""
from __future__ import annotations
import json
from pathlib import Path

FIXES = Path(__file__).resolve().parents[2] / "data" / "scope" / "state_fixes.json"
VERSION = 1


def load() -> dict:
    if not FIXES.exists():
        return {}
    return {k: v for k, v in json.load(open(FIXES, encoding="utf-8")).items() if not k.startswith("_")}


def apply(members: dict, known_clubs) -> None:
    for prefix, fx in load().items():
        first = [c for c in fx["first"] if c in known_clubs]
        old = members.get(prefix + "-1", []) + members.get(prefix + "-2", [])
        rest = []
        for c in old:
            if c not in first and c not in rest:
                rest.append(c)
        members[prefix + "-1"] = first
        members[prefix + "-2"] = rest


def migrate(g) -> None:
    """Older saves: called right after the roll-over has built next season's divisions."""
    if getattr(g, "state_fix_version", 0) >= VERSION:
        return
    apply(g.members, g.w.clubs)
    g.state_fix_version = VERSION
