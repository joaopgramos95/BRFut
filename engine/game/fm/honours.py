"""The trophies of a club, for the Trophies tab of its page: its real titles until the career began (data/honours.json, built
by scripts/honours.py), and those won since, read from the save each time, so a title shows as soon as it is decided."""
from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "honours.json"
GROUPS = ("world", "continental", "national", "regional")
_REAL = None


def real() -> dict:
    """{"comps": [{name, game, shape, group, also, women}], "clubs": {club key: [[competition, [seasons]]]}}"""
    global _REAL
    if _REAL is None:
        _REAL = json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else {"comps": [], "clubs": {}}
    return _REAL


def _line_of(women: bool) -> dict:
    """The game's title key -> its line in the list, for this world (some keys are in both: INTERCONTINENTAL)."""
    out: dict = {}
    for n, c in enumerate(real()["comps"]):
        for key in c.get("game", ()):
            if key not in out or bool(c.get("women")) == women:
                out[key] = n
    return out


def _group(cid: str, category: str) -> str:
    """Where a competition of the game that is in no real list goes."""
    if category != "domestic":
        return category
    from .regional import NAMES
    base = cid.split("#")[0]
    return "regional" if base in NAMES or base.startswith("X-CITY") or (base.startswith("BRA-") and len(base.split("-")) == 3) else "national"


def club(g, cid: str) -> dict:
    """{"total", "career", "groups": [{"id", "count", "items": [{"id", "name", "also", "shape", "count", "years", "won"}]}]}:
    years: the seasons before the career; won: the years of the career."""
    from . import women
    from .web import trophies
    comps, items = real()["comps"], {}
    for n, years in real()["clubs"].get(cid, []):
        c = comps[n]
        items[n] = {"id": (c.get("game") or [""])[0], "name": c["name"], "also": c.get("also", ""), "shape": c["shape"],
                    "group": c["group"], "years": years, "won": [], "at": n}
    cur, line = trophies.current_season(g), _line_of(women.women(g))
    seasons = list(g.history) + ([cur] if all(h["year"] != g.year for h in g.history) else [])
    for h in seasons:
        for key, winner in h["champions"].items():
            if winner != cid or key.startswith("U20-"):
                continue
            base = "X-INTERTOTO" if key.startswith("X-INTERTOTO") else key
            n = line.get(base)
            e = items.get(n if n is not None else base)
            if e is None:
                if n is not None:
                    c = comps[n]
                    e = {"id": base, "name": c["name"], "also": "", "shape": c["shape"], "group": c["group"]}
                else:
                    e = {"id": base, "name": trophies._strip_year(trophies.comp_name(g, key, h)), "also": "",
                         "shape": trophies.shape(g, key, h), "group": _group(base, trophies.category(g, key, h))}
                e.update(years=[], won=[], at=n if n is not None else len(comps))
                items[n if n is not None else base] = e
            e["won"].append(h["year"])
    groups = []
    for k in GROUPS:
        rows = sorted((e for e in items.values() if e["group"] == k), key=lambda e: e["at"])
        for e in rows:
            e["count"] = len(e["years"]) + len(e["won"])
        if rows:
            groups.append({"id": k, "count": sum(e["count"] for e in rows),
                           "items": [{x: y for x, y in e.items() if x not in ("group", "at")} for e in rows]})
    return {"total": sum(x["count"] for x in groups), "career": sum(len(e["won"]) for e in items.values()), "groups": groups}
