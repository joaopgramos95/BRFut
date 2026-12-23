"""Rivalries between clubs: how strong each one is nowadays (0-10), from data/rivalries.txt (written by hand, Dec 2026).

The file names clubs as the game does, inside a "## Country" section (or "Country: Club" in "## International"), so
they are resolved to club ids against the world once, at first use. A pair is stored both ways.

rating(world, a, b) -> 0.0 when the clubs are not rivals; derby(world, a, b) -> {"rating", "name", "base"} or None;
rivals_of(world, club) -> [(other id, rating, name)], strongest first. All three give the rating as it is now, with
what the save added (fm/grudges.py).
"""
from __future__ import annotations

import unicodedata
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "data" / "rivalries.txt"
_CACHE: dict = {}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(s.replace("'", "").replace("’", "").split())


def parse(text: str) -> list:
    """[(country A, name A, country B, name B, rating, derby name or "")]"""
    out, country = [], None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("# "):
            continue
        if line.startswith("## "):
            country = line[3:].strip()
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 3:
            continue
        a, b, r = parts[0], parts[1], float(parts[2])
        name = parts[3] if len(parts) > 3 else ""
        if country == "International":
            ca, a = [x.strip() for x in a.split(":", 1)]
            cb, b = [x.strip() for x in b.split(":", 1)]
        else:
            ca = cb = country
        out.append((ca, a, cb, b, r, name))
    return out


def _index(world) -> dict:
    """country -> {normalised name: club id}"""
    idx: dict = {}
    for c in world.clubs.values():
        idx.setdefault(c.country, {})[_norm(c.name)] = c.id
    return idx


def build(world, text: str = None) -> tuple[dict, list]:
    """({club id: {other id: (rating, name)}}, [unresolved entries])"""
    text = FILE.read_text(encoding="utf-8") if text is None else text
    idx = _index(world)
    table: dict = {}
    missing = []
    for ca, a, cb, b, r, name in parse(text):
        ia, ib = idx.get(ca, {}).get(_norm(a)), idx.get(cb, {}).get(_norm(b))
        if not ia or not ib:
            missing.append(f"{ca}: {a}" if not ia else f"{cb}: {b}")
            continue
        if ia == ib:
            continue
        r = max(0.0, min(10.0, r))
        table.setdefault(ia, {})[ib] = (r, name)
        table.setdefault(ib, {})[ia] = (r, name)
    return table, missing


def table(world) -> dict:
    key = id(world)
    if _CACHE.get("key") != key:
        _CACHE["key"], (_CACHE["table"], _CACHE["missing"]) = key, build(world)
    return _CACHE["table"]


def rating(world, a: str, b: str) -> float:
    """How strong the rivalry is now: the hand-made rating, heated by what happened in the save (fm/grudges.py):
    10 (1 - (1 - r/10)(1 - d/10)), so a born rivalry adds to an old one and never passes 10."""
    x = table(world).get(a, {}).get(b)
    r = x[0] if x else 0.0
    d = (getattr(world, "dyn_rivals", None) or {}).get(a, {}).get(b, 0.0)
    if not d:
        return r
    return round(10.0 * (1.0 - (1.0 - r / 10.0) * (1.0 - d / 10.0)), 1)


def derby(world, a: str, b: str):
    """The rivalry as it is now (the hand-made rating heated by the save, fm/grudges.py), or None. "base": the
    hand-made rating (0 for a rivalry born in the save, which has no name)."""
    x = table(world).get(a, {}).get(b)
    born = (getattr(world, "dyn_rivals", None) or {}).get(a, {}).get(b, 0.0)
    if not x and not born:
        return None
    return {"rating": rating(world, a, b), "name": x[1] if x else None, "base": x[0] if x else 0.0}


def rivals_of(world, club_id: str) -> list:
    """[(other id, rating now, name)], strongest first: the hand-made rivals and those born in the save."""
    others = set(table(world).get(club_id, {})) | set((getattr(world, "dyn_rivals", None) or {}).get(club_id, {}))
    names = table(world).get(club_id, {})
    return sorted(((o, rating(world, club_id, o), names[o][1] if o in names else None) for o in others),
                  key=lambda t: -t[1])


def describe(r: float) -> str:
    return ("fierce" if r >= 9 else "intense" if r >= 7.5 else "strong" if r >= 6 else "real" if r >= 4.5
            else "mild")
