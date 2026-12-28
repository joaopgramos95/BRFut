"""The world map of the club picker (static/map.js): which leagues each country and each Brazilian state has, and
where the clubs of a league are.

The towns' coordinates are in data/scope/map_cities.json, "country|state|city" -> [latitude, longitude] (GeoNames,
CC BY 4.0, scripts/worldmap; a few by hand), with the state after them for the Brazilian clubs that lack
one. The borders are in static/map/ (Natural Earth, public domain; scripts/worldmap). The leagues' badges: fm/leaguelogos.py."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from .. import leaguelogos, stadium, world

_TOWNS = None


def _norm(s) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()).split())


def towns() -> dict:
    """{"at": (country, state, city) -> [lat, lon(, state)], "any": (country, city) -> the same, "names": ...}"""
    global _TOWNS
    if _TOWNS is None:
        f = world.SCOPE / "map_cities.json"
        d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"towns": {}, "names": {}}
        at, some = {}, {}
        for k, v in d["towns"].items():
            country, state, city = k.split("|")
            at[country, state, _norm(city)] = v
            some.setdefault((country, _norm(city)), v)
        _TOWNS = {"at": at, "any": some, "names": d.get("names", {})}
    return _TOWNS


def state_of(c):
    """The state of a Brazilian club: its own, or its town's."""
    if c.state or c.country != "Brazil":
        return c.state
    v = towns()["at"].get(("Brazil", "", _norm(c.city)))
    return v[2] if v and len(v) > 2 else None


def place(c):
    """(lat, lon) of the club's town; for a town that is not in the list (a club the user made), its ground; else None."""
    t = towns()
    v = t["at"].get((c.country, c.state or "", _norm(c.city))) or t["any"].get((c.country, _norm(c.city)))
    v = v or stadium.coords(c.id) or stadium._places().get(c.id)
    return (v[0], v[1]) if v else None


def leagues(w, members) -> list:
    """[{country, comps: [{id, name, kind, clubs, badge}], states (Brazil): {UF: [{id, clubs}]}}]"""
    out = {}
    for c in sorted(w.comps.values(), key=lambda c: (c.country, c.kind != "league", c.tier or 9, c.id if c.kind == "state" else c.name)):
        ids = [k for k in members.get(c.id) or () if k in w.clubs]
        if not ids or c.kind == "pool":                  # (a pool: a few clubs of a country without a league in the game; none can be managed)
            continue
        row = out.setdefault(c.country, {"country": c.country, "comps": []})
        row["comps"].append({"id": c.id, "name": c.name, "kind": c.kind, "clubs": len(ids),
                             "badge": f"/img/league?comp={c.id}" if leaguelogos.path(c.id) else None})
        if c.country != "Brazil":
            continue
        m = re.fullmatch(r"BRA-([A-Z]{2})-\d+", c.id)
        count = {m.group(1): len(ids)} if m else {}
        if not m:                                        # a national league: in each state, the clubs it has there
            for k in ids:
                u = state_of(w.clubs[k])
                if u:
                    count[u] = count.get(u, 0) + 1
        for u, n in count.items():
            row.setdefault("states", {}).setdefault(u, []).append({"id": c.id, "clubs": n})
    return sorted(out.values(), key=lambda r: r["country"])


def clubs(w, members, cid: str, state: str = "") -> list:
    """The towns of a league's clubs (in a state, of a national league: only the clubs from there), each with its
    clubs, the strongest first: [{city, state, lat, lon, clubs: [{id, name, badge, strength}]}]"""
    own = bool(re.fullmatch(r"BRA-[A-Z]{2}-\d+", cid))
    out = {}
    for k in members.get(cid) or ():
        c = w.clubs.get(k)
        if c is None or (state and not own and state_of(c) != state):
            continue
        at = place(c)
        key = (_norm(c.city), at and (round(at[0], 1), round(at[1], 1)))
        name = towns()["names"].get(f"{c.country}|{c.city}", c.city) or c.name
        row = out.setdefault(key, {"city": name, "state": state_of(c), "lat": at and at[0], "lon": at and at[1], "clubs": []})
        row["clubs"].append({"id": c.id, "name": c.name, "badge": f"/img/badge?club={c.id}" if c.badge else None,
                             "city": c.city, "state": c.state, "country": c.country, "strength": round(world.strength(w, c.id), 1)})
    for r in out.values():
        r["clubs"].sort(key=lambda x: (-x["strength"], x["name"]))
    return sorted(out.values(), key=lambda r: r["city"])
