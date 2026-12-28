"""Women's football (asked for by the user, 2026-12-22), in two ways.

1. A career of its own. load() builds a world with women's clubs only (data/ledger_women, written by
   scripts/women_ledger.py): fifteen leagues of fourteen countries, and a few top clubs of other countries for the
   continental cups. World.women is True there, and women(x) says so for a game or a world. Its competitions have ids
   beginning with "W-"; its national teams keep the ids of the men's tournaments (a world has only one kind).

2. Women's clubs in the men's leagues (no realism, just fun). inject() puts the clubs ticked on the New game screen
   into the top division of their country (England's second division clubs into the Championship) the way the legendary
   sides join (fm/legends.py): the weakest clubs go down a division to make room. Their ratings are EA's own, on the same
   scale as the men's. They age, move and retire like anyone, and get the men's money.

Ratings: EA FC 27 where it has the player, else an estimate from her club's level (scripts/women_ledger.py).

Money in the women's career is at its real, smaller scale. ECON is each league's size against the men's formulas for
sponsors, kit makers and shirt sales; GATE the average crowd of a league's matches, to which calibrate() fits the clubs'
drawing power; PRICE the ticket against the men's; CENTRAL the money a club gets a year from its league and from the men's
club behind it. All of these are estimates (rounded, from memory of 2024-26 reports), as are VALUE_AT_70 and WAGE_AT_70
for these leagues in fm/economy.py.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "data" / "ledger_women"
SCOPE_FILE = "leagues_women.json"
CRESTS = ROOT / "data" / "badges" / "women"
SUFFIX = " W"                      # a women's club among the men's: "Corinthians W" ...
OWN_NAME = {"Racing Louisville", "Houston Dash", "Orlando Pride", "Portland Thorns", "Utah Royals", "OL Lyonnes",
            "Tokyo Verdy Beleza", "Servette Chênois", "Libertad Limpeño", "Costa Adeje Tenerife"}     # ... but these as they are

ECON = {"W-ENG-1": .035, "W-USA-1": .03, "W-ESP-1": .02, "W-GER-1": .02, "W-FRA-1": .025, "W-ITA-1": .035, "W-JPN-1": .05,
        "W-MEX-1": .05, "W-SWE-1": .04, "W-NED-1": .04, "W-BRA-1": .04, "W-AUS-1": .04, "W-ENG-2": .04, "W-NOR-1": .03,
        "W-ARG-1": .02}
ECON_DEFAULT = .03
GATE = {"W-USA-1": 10500, "W-ENG-1": 6700, "W-MEX-1": 3000, "W-GER-1": 2700, "W-SWE-1": 1900, "W-JPN-1": 1800,
        "W-AUS-1": 1700, "W-ENG-2": 1500, "W-ESP-1": 1300, "W-FRA-1": 1100, "W-NED-1": 900, "W-BRA-1": 900,
        "W-ITA-1": 800, "W-NOR-1": 600, "W-ARG-1": 500}
GATE_DEFAULT = 600
PRICE = {"USA": .42, "England": .22, "Brazil": .35, "Argentina": .35, "Mexico": .4}
PRICE_DEFAULT = .28
CAPACITY = {"USA": 11000, "England": 7000}          # a ground nobody lists (an estimate)
CAPACITY_DEFAULT = 3000
CENTRAL = {"W-USA-1": 1.6e6, "W-ENG-1": 1.6e6, "W-ESP-1": 0.7e6, "W-GER-1": 0.8e6, "W-FRA-1": 0.7e6, "W-ITA-1": 0.6e6,
           "W-MEX-1": 0.7e6, "W-JPN-1": 0.6e6, "W-ENG-2": 0.6e6, "W-SWE-1": 0.4e6, "W-NED-1": 0.4e6, "W-BRA-1": 0.45e6,
           "W-AUS-1": 0.4e6, "W-NOR-1": 0.3e6, "W-ARG-1": 0.15e6}
SMALL = 0.1                        # the game's fixed sums (scouts, least fees) in the women's career, against the men's


def women(x) -> bool:
    """Is this game (or world) a women's career?"""
    return bool(getattr(x, "women", False) or getattr(getattr(x, "w", None), "women", False))


def scale(g) -> float:
    return SMALL if women(g) else 1.0


def is_club(c) -> bool:
    return bool(c is not None and getattr(c, "women", False))


def is_woman(x, p) -> bool:
    """A player of a women's career, or of a women's club in the men's leagues (wherever she plays now)."""
    return women(x) or bool(getattr(p, "woman", False))


def wording(g):
    """For the page's texts: "all" in a women's career; how many women there are among the men; 0 without any."""
    return "all" if women(g) else sum(1 for p in g.w.players.values() if getattr(p, "woman", False))


def names(g) -> list:
    """The women's names no man of the game shares: a text with one of them is about a woman."""
    her = {p.name for p in g.w.players.values() if getattr(p, "woman", False)}
    return sorted(her - {p.name for p in g.w.players.values() if not getattr(p, "woman", False)})


# ------------------------------------------------------------------------------------------------ the world
def _rows() -> list:
    return list(csv.DictReader(open(LEDGER / "clubs.csv", encoding="utf-8")))


_CRESTS = None


def crests() -> dict:
    """club key -> crest file (data/badges/women/<Sofascore id>.*, scripts/women_crests.py)."""
    global _CRESTS
    if _CRESTS is None:
        _CRESTS = _crests()
    return _CRESTS


def _crests() -> dict:
    files = {f.stem: str(f) for f in CRESTS.iterdir()} if CRESTS.exists() else {}
    return {r["key"]: files[r["sofascore"]] for r in _rows() if r["sofascore"] in files}


def load():
    """A fresh world of women's clubs."""
    from . import world
    w = world.load(LEDGER, women=True)
    return w


def dress(w, rows):
    """What the women's list of clubs adds to a freshly made club: the men's club behind it, the ground, the money
    scale of its league (used in the women's career only)."""
    for r in rows:
        c = w.clubs[r["key"]]
        c.women, c.base = True, r["base"] or None
        c.stadium = r["ss_venue"] or None
        cap = r["ss_capacity"]
        c.capacity = int(float(cap)) if cap else CAPACITY.get(c.country, CAPACITY_DEFAULT)
        lid = r["competitions"].split(";")[0]
        c.econ = ECON.get(lid, ECON_DEFAULT)
        c.price_k = PRICE.get(c.country, PRICE_DEFAULT)


def managers() -> dict:
    """club key -> {"name", "nat", "age", "src"} (Sofascore), for fm/managers.py."""
    return {r["key"]: {"name": r["ss_manager"], "src": "Sofascore"} for r in _rows() if r["ss_manager"]}


def econ(club) -> float:
    return getattr(club, "econ", None) or 1.0


def calibrate(g):
    """Each league's clubs draw, on average, the crowds of GATE: one factor per league (club.gate_k)."""
    from . import fans
    for cid, clubs in g.members.items():
        cs = [g.w.clubs[c] for c in clubs if c in g.w.clubs]
        want = GATE.get(cid, GATE_DEFAULT)
        lo, hi = 0.0, 1.0
        for _ in range(14):
            k = (lo + hi) / 2
            for c in cs:
                c.gate_k = k
            got = sum(fans.ordinary_crowd(g, c) for c in cs) / max(1, len(cs))
            lo, hi = (lo, k) if got > want else (k, hi)
        for c in cs:
            c.gate_k = round((lo + hi) / 2, 4)


# ------------------------------------------------------------------------------------------------ among the men
_WORLD = None


def _women_world():
    global _WORLD
    if _WORLD is None:
        _WORLD = load()
    return _WORLD


def _home(w, r) -> str | None:
    """The men's competition a women's club joins: its country's top division (the second for the WSL2's clubs)."""
    from .legends import _league_chain
    chain = _league_chain(w, r["country"])
    if not chain:
        return None
    return chain[min(len(chain) - 1, 1 if "W-ENG-2" in r["competitions"] else 0)]


def mixed_name(w, c) -> str:
    """Her club's name among the men's: with a W when a men's club goes by it too."""
    if c.name in OWN_NAME:
        return c.name
    n = c.name.lower()
    same = c.base or any(x.country == c.country and n in x.name.lower() for x in w.clubs.values() if x is not c)
    return c.name + SUFFIX if same else c.name


def available(w) -> list:
    """What New game offers: [{"id", "name", "country", "flag", "into", "clubs": [...]}], one entry per women's league;
    clubs strongest first."""
    from . import nations as N
    ww = _women_world()
    rows = {r["key"]: r for r in _rows()}
    out = []
    order = ["W-BRA-1", "W-ARG-1", "W-ENG-1", "W-ENG-2", "W-USA-1", "W-GER-1", "W-FRA-1", "W-ESP-1", "W-ITA-1", "W-NED-1",
             "W-SWE-1", "W-NOR-1", "W-MEX-1", "W-JPN-1", "W-AUS-1"]
    other = sorted(c for c in ww.comps if c not in order)
    for lid in order + other:
        clubs = sorted(ww.members.get(lid, []), key=lambda c: -ww.clubs[c].reputation)
        into = _home(w, rows[clubs[0]]) if clubs else None
        if not into:
            continue
        info = ww.comps[lid]
        flag = N.flag(info.country) if info.country in N.NATIONS else ""
        out.append({"id": lid, "name": info.name, "country": info.country, "flag": flag, "into": w.comps[into].name,
                    "size": len(w.members[into]),
                    "clubs": [{"id": c, "name": mixed_name(w, ww.clubs[c]), "city": ww.clubs[c].city, "country": info.country,
                               "strength": round(ww.clubs[c].reputation, 1),
                               "badge": f"/img/badge?club={c}" if ww.clubs[c].badge else None} for c in clubs]})
    return out


def inject(w, keys, user=None, stay=()) -> list:
    """Put the chosen women's clubs into world w (before the Game is made). Returns their ids. stay: clubs that do
    not go down to make room (fm/leagueswap.py)."""
    import copy
    from .legends import insert
    keys = [k for k in dict.fromkeys(keys or [])]
    if not keys:
        return []
    ww = copy.deepcopy(_women_world())
    rows = {r["key"]: r for r in _rows()}
    made = []
    for k in keys:
        if k not in ww.clubs or k in w.clubs or not _home(w, rows[k]):
            continue
        c = ww.clubs[k]
        c.name = mixed_name(w, c)
        for a in ("econ", "price_k", "gate_k"):       # among the men, the men's money
            if hasattr(c, a):
                delattr(c, a)
        w.clubs[k] = c
        for pid in c.player_ids:
            w.players[pid] = ww.players[pid]
        c.money = round(_money(c), -3)
        made.append(k)
    protect = set(made) | set(stay) | ({user} if user else set())
    for k in sorted(made, key=lambda x: -w.clubs[x].reputation):
        insert(w, k, _home(w, rows[k]), protect)
        c = w.clubs[k]
        base = w.clubs.get(c.base or "")
        if base is not None and base.state and f"BRA-{base.state}-1" in w.members:      # Brazil: the state's too
            insert(w, k, f"BRA-{base.state}-1", protect)
    return made


def pad(g):
    """After the Game is made: a women's club with fewer than 18 players, or two goalkeepers, gets juniors like any AI
    club's top-up (fm/renewal.py). A few clubs have short published squads."""
    import random
    from . import academy, renewal
    for c in list(g.w.clubs.values()):
        if not is_club(c):
            continue
        rng = random.Random(f"women-pad|{c.id}")
        while sum(1 for p in c.player_ids if g.w.players[p].position == "GK") < 2:
            j = academy.new_junior(g, c, rng, age=rng.choice([18, 19, 20]), line="GK")
            c.academy.append(j)
            academy.promote(g, c.id, j["id"])
        while len(c.player_ids) < 18:
            renewal._sign_youth(g, c, rng, rng.choice([18, 19, 19, 20]))


def _money(c) -> float:
    from . import ratings
    return ratings.wage_from_rating(c.reputation) * 30


# ------------------------------------------------------------------------------------------------ national teams
NATIONAL = [
    {"id": "WORLDCUP", "name": "FIFA Women's World Cup", "first": 2027, "every": 4, "window": ((6, 24), (7, 25)),
     "slots": {"UEFA": 12, "CONMEBOL": 6, "CONCACAF": 5, "CAF": 4, "AFC": 4, "OFC": 1}, "k": 60,
     "hosts": {2027: ["Brazil"], 2031: ["USA", "Mexico", "Costa Rica", "Jamaica"], 2035: ["England", "Scotland", "Wales"]},
     "host_label": {2027: "Brazil", 2031: "USA, Mexico, Costa Rica & Jamaica", 2035: "the United Kingdom"}},
    {"id": "OLYMPICS", "name": "Olympic Football Tournament", "first": 2028, "every": 4, "window": ((7, 11), (7, 29)),
     "slots": {"UEFA": 6, "CONMEBOL": 3, "CONCACAF": 3, "AFC": 2, "CAF": 1, "OFC": 1}, "k": 50,
     "hosts": {2028: ["USA"], 2032: ["Australia"]}, "host_label": {2028: "Los Angeles", 2032: "Brisbane"}},
    {"id": "EURO", "name": "UEFA Women's Euro", "first": 2029, "every": 4, "window": ((7, 1), (7, 26)),
     "slots": {"UEFA": 16}, "k": 50, "hosts": {2029: ["Germany"]}, "host_label": {2029: "Germany"}},
    {"id": "COPA", "name": "Copa América Femenina", "first": 2029, "every": 4, "window": ((7, 1), (7, 26)),
     "slots": {"CONMEBOL": 10}, "k": 50},
    {"id": "AFCON", "name": "Women's Africa Cup of Nations", "first": 2028, "every": 2, "window": ((3, 1), (3, 21)),
     "slots": {"CAF": 12}, "k": 45},
    {"id": "GOLDCUP", "name": "CONCACAF W Gold Cup", "first": 2028, "every": 4, "window": ((2, 18), (3, 8)),
     "slots": {"CONCACAF": 8}, "k": 40},
]
MIN_PLAYERS = 11                   # a national team needs this many players in the world (15 in the men's)
CLUB_WORLD_CUP = {"id": "CLUBWC", "name": "FIFA Women's Club World Cup", "first": 2028, "every": 4,
                  "window": ((1, 5), (1, 30)), "slots": {"UEFA": 6, "CONMEBOL": 4, "CONCACAF": 3, "AFC": 3}}
INTERCONTINENTAL = {"id": "INTERCONTINENTAL", "name": "FIFA Women's Champions Cup",
                    "from": ["W-CHAMPIONS", "W-LIBERTADORES", "W-CONCACAF", "W-AFC"], "days": [(12, 10), (12, 14), (12, 18)]}
CONTINENTAL_CHAMPIONS = {"UEFA": "W-CHAMPIONS", "CONMEBOL": "W-LIBERTADORES", "CONCACAF": "W-CONCACAF", "AFC": "W-AFC"}
