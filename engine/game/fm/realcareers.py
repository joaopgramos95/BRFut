"""The real careers of the real players before the game begins (data/careers/real.json, made by
scripts/careers_build.py from Wikidata and, for players at Brazilian clubs, ogol.com.br): the clubs and years, matches and goals.

What nobody knows is said to be unknown: the whole time before the game for a player with nothing at all, else only the
years between two clubs (or between the last one and the game) that nothing covers. Nothing here is kept in the saves.
"""
from __future__ import annotations

import json as _json
import re
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "data" / "careers" / "real.json"
FIRST = 2027                                     # the game begins
LATE_START = 21                                  # a first known club at this age or later: the years before are unknown too
LOAN, OPEN, YOUTH, SECOND = 1, 2, 4, 8
_data = None


def data() -> dict:
    global _data
    if _data is None:
        try:
            _data = _json.loads(FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _data = {"clubs": {}, "players": {}}
    return _data


def _by_name() -> dict:
    """(club, name) -> entry, where only one player of the club has that name."""
    d = data()
    if "by_name" not in d:
        d["by_name"] = out = {}
        for pid, e in d["players"].items():
            k = (pid.rsplit("#", 1)[0], e[0])
            out[k] = None if k in out else e
    return d["by_name"]


def early(p, clubs=None) -> dict | None:
    """{"rows": [...] oldest first, "nation": {...} | None}, or None for a player who is not of the real data (juniors,
    legends). A row: from, to (None: unknown), open (no end known), club (a game club's id) or name, apps, goals, assists, loan,
    youth (in a youth team: no matches are given), second (in the second team);
    or {"unknown": True, "from", "to"}, from None meaning everything up to `to`. clubs: the clubs of this save."""
    if not re.search(r"#\d+$", p.id):
        return None
    e = data()["players"].get(p.id)
    if e is None or e[0] != p.name:              # numbered otherwise when the save began, or no longer in the data
        if getattr(p, "rating_source", None) == "legend":
            return None
        e = _by_name().get((p.id.rsplit("#", 1)[0], p.name)) or [p.name, None, []]
    birth, spells = e[1], e[2]
    rows, caps = [], None
    for a, b, club, apps, goals, flags, *more in spells:
        if club.startswith("N:"):
            caps = caps or {"name": club[2:], "caps": None, "goals": None}
            if club[2:] == caps["name"] and apps is not None:
                caps["caps"], caps["goals"] = (caps["caps"] or 0) + apps, (caps["goals"] or 0) + (goals or 0)
            continue
        named = data()["clubs"].get(club) or (None if clubs is None or club in clubs else data().get("ours", {}).get(club, "?"))
        rows.append({"from": a, "to": b, "open": bool(flags & OPEN), "loan": bool(flags & LOAN), "apps": apps, "goals": goals,
                     "assists": more[0] if more else None, "youth": bool(flags & YOUTH), "second": bool(flags & SECOND), "ogol": bool(more),
                     "club": None if named else club, "name": named})
    for r in rows:                               # still there when the game began
        if r["open"] and r["from"] and r["club"] and r["club"] == p.id.rsplit("#", 1)[0]:
            r["to"], r["open"] = FIRST - 1, False
    return {"rows": _with_unknown(rows, birth), "nation": caps}


def _with_unknown(rows: list, birth) -> list:
    dated = sorted((r for r in rows if r["from"] or r["to"]), key=lambda r: (r["from"] or r["to"], r["to"] or 9999))
    undated = [r for r in rows if not (r["from"] or r["to"])]
    if not dated:
        return undated or [{"unknown": True, "from": None, "to": FIRST - 1}]
    out = list(undated)
    first = dated[0]["from"] or dated[0]["to"]
    if dated[0]["from"] and birth and first - birth >= LATE_START and not undated:
        out.append({"unknown": True, "from": None, "to": first - 1})
    covered = None
    for i, r in enumerate(dated):
        start = r["from"] or r["to"]
        if covered is not None and start > covered + 1 and r["from"]:      # no first year given: the row itself says so
            out.append({"unknown": True, "from": covered + 1, "to": start - 1})
        out.append(r)
        # an end nobody gave: until his next club it is unknown, which the row itself says
        after = dated[i + 1] if i + 1 < len(dated) else None
        end = r["to"] or ((after["from"] or after["to"]) - 1 if after else FIRST - 1)
        covered = max(covered or 0, end)
    if covered < FIRST - 1:
        out.append({"unknown": True, "from": covered + 1, "to": FIRST - 1})
    return out
