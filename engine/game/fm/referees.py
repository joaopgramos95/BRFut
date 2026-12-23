"""The referees: who takes charge of each match, and how strict he is.

data/referees.txt lists real referees by country (scripts/build_referees.py), each with a strictness from 1 (lenient)
to 5 (very strict). It is measured from the cards he showed in real matches of 2025 and 2026; a referee without
enough card data gets a level of the game's own, always the same one, and the screens mark it as an estimate.

A national match has a referee of the country, the best known in the top division; a continental or national teams'
match has a FIFA referee of the confederation from neither side's country. Nobody takes charge of two matches on a
day, unless the country has more matches that day than referees. What strictness does to fouls and cards is
matchmodel.STRICTNESS (wider than in reality: see there).
The list stays as it is through a career: its referees do not age or retire.
"""
from __future__ import annotations

import functools
import random
from pathlib import Path
from typing import Optional

from . import nations as N

FILE = Path(__file__).resolve().parents[2] / "data" / "referees.txt"
NAMES = {1: "lenient", 2: "fairly lenient", 3: "average", 4: "strict", 5: "very strict"}
EST_WEIGHTS = (1, 2, 3, 2, 1)           # levels 1-5 of a referee without card data


_ISO = {"Bhutan": "BT", "Brunei": "BN", "Cambodia": "KH", "Kyrgyzstan": "KG", "Kuwait": "KW", "Laos": "LA", "Macau": "MO",
        "Maldives": "MV", "Mongolia": "MN", "Myanmar": "MM", "North Korea": "KP", "Oman": "OM", "Timor-Leste": "TL",
        "Singapore": "SG", "Vietnam": "VN", "Djibouti": "DJ", "Seychelles": "SC", "Papua New Guinea": "PG",
        "Solomon Islands": "SB", "Tahiti": "PF", "Samoa": "WS", "Tonga": "TO", "San Marino": "SM", "Anguilla": "AI",
        "Aruba": "AW", "Bahamas": "BS", "British Virgin Islands": "VG", "Saint Kitts and Nevis": "KN", "Saint Lucia": "LC",
        "Saint Vincent and the Grenadines": "VC"}
_OUTSIDE: dict = {}                     # country -> confederation, for countries the game itself does not know


def _conf(country: str) -> Optional[str]:
    return _OUTSIDE.get(country) or N.conf_of_country(country)


@functools.lru_cache(maxsize=1)
def lists() -> dict:
    """country -> {name: referee}, a referee being {"name", "country", "strict", "est", "fifa", "div", "n"}."""
    out, country = {}, None
    try:
        text = FILE.read_text(encoding="utf-8")
    except OSError:
        return {}
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("## "):
            country, _, conf = (x.strip() for x in line[3:].partition("|"))
            if conf:                                     # a country outside the game's world
                _OUTSIDE[country] = conf
        elif line and not line.startswith("#") and country:
            name, level, n, fifa, div = ([x.strip() for x in line.split("|")] + [""] * 5)[:5]
            if not name:
                continue
            est = level not in ("1", "2", "3", "4", "5")
            strict = random.Random(f"strict|{country}|{name}").choices((1, 2, 3, 4, 5), EST_WEIGHTS)[0] if est else int(level)
            out.setdefault(country, {})[name] = {
                "name": name, "country": country, "strict": strict, "est": est, "fifa": fifa.upper() == "FIFA",
                "div": int(div) if div.isdigit() else None, "n": int(n) if n.isdigit() else 0}
    return out


@functools.lru_cache(maxsize=None)
def _fifa(conf: Optional[str]) -> tuple:
    """The FIFA referees of a confederation (None: of the world)."""
    return tuple(r for c, rs in lists().items() if conf is None or _conf(c) == conf
                 for r in rs.values() if r["fifa"])


def _side_country(g, cid: str) -> str:
    club = g.w.clubs.get(cid)
    if club is not None:
        return club.country or ""
    return N.canonical(cid[4:]) or "" if cid.startswith("NAT:") else ""


def _key(country: str) -> str:
    """One spelling for a country, whether a league's or a nation's (Turkey, Türkiye)."""
    return N.canonical(N.COUNTRY_ALIASES.get(country, country)) or country


def _candidates(g, comp, f) -> tuple:
    """(referees, weights) for a match."""
    a, b = _side_country(g, f.home), _side_country(g, f.away)
    cid = getattr(comp, "id", "") or f.comp or ""
    info = g.w.comps.get(cid)
    country = info.country if info is not None else getattr(comp, "country", "") or ""
    national = "NAT:" in f.home or f.comp in getattr(g, "intl", {})
    if not national and country not in lists() and _key(a) == _key(b):
        country = a                                      # a national cup, an optional tournament, a friendly
    if not national and country in lists() and N.conf_of_country(country) and not (a != b and comp is None):
        tier = info.tier if info is not None and info.kind == "league" else 2 if info is not None and info.kind == "state" else 1
        from . import u20
        if u20.is_u20(cid):
            tier = 3
        seen = any(r["div"] for r in lists()[country].values())      # whose real divisions are known
        def weight(r):
            div = r["div"] or (1 if r["fifa"] else None)
            if div is None:
                return (0.02 if seen else 0.4) if tier == 1 else 0.04 if tier == 2 and seen else 1.0
            w = {0: 4.0, 1: 1.5}.get(abs(div - tier), 0.4)
            return w * (2.0 if r["fifa"] and tier == 1 else 1.0) * (0.5 + min(r["n"], 40) / 40.0)
        rs = list(lists()[country].values())
        return rs, [weight(r) for r in rs]
    ca, cb = N.conf_of_country(a), N.conf_of_country(b)
    world = national and any(x in cid for x in ("WORLD", "CONFED", "FINALISSIMA")) or ca != cb
    for conf in ((None,) if world else (ca, None)):
        rs = [r for r in _fifa(conf) if _key(r["country"]) not in (_key(a), _key(b))]
        if rs:
            return rs, [3.0 if r["div"] == 1 else 1.0 for r in rs]
    return [], []


def flag(country: str) -> str:
    iso = _ISO.get(country)
    return iso or N.flag(_key(country))


def appoint(g, comp, f) -> Optional[dict]:
    """The match's referee, chosen once and kept on the fixture. The game's own random numbers are not touched."""
    have = getattr(f, "ref", None)
    if have:
        return lists().get(have[0], {}).get(have[1]) or \
            {"name": have[1], "country": have[0], "strict": 3, "est": True, "fifa": False, "div": None, "n": 0}
    rs, ws = _candidates(g, comp, f)
    if not rs:
        return None
    day = getattr(g, "ref_day", None)
    if not day or day["date"] != f.date:
        day = g.ref_day = {"date": f.date, "busy": set()}
    free = [(r, w) for r, w in zip(rs, ws) if (r["country"], r["name"]) not in day["busy"]] or list(zip(rs, ws))
    rng = random.Random(f"ref|{g.year}|{f.comp}|{f.date}|{f.home}|{f.away}")
    r = rng.choices([x for x, _ in free], [w for _, w in free])[0]
    f.ref = (r["country"], r["name"])
    day["busy"].add(f.ref)
    return r


def to_json(r: Optional[dict]) -> Optional[dict]:
    if not r:
        return None
    return {"name": r["name"], "country": r["country"], "flag": flag(r["country"]), "strict": r["strict"],
            "level": NAMES[r["strict"]], "est": r["est"], "fifa": r["fifa"], "matches": r["n"]}


def json_for(g, comp, f) -> Optional[dict]:
    return to_json(appoint(g, comp, f))


def page(country: Optional[str], mine: str = "") -> dict:
    """The Referees page: every country with its number of referees, and one country's list."""
    L = lists()
    pick = country if country in L else mine if mine in L else "Brazil" if "Brazil" in L else next(iter(L), "")
    return {"countries": [{"name": c, "flag": flag(c), "n": len(L[c])} for c in sorted(L)],
            "total": sum(map(len, L.values())), "country": pick,
            "referees": [dict(to_json(r), div=r["div"]) for r in L.get(pick, {}).values()]}
