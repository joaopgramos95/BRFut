"""Under-20 national teams: the continental championships, and the U20 World Cup in odd years.

Every nation with a side: its juniors of the academies and its professionals of 20 or younger (fm/academy.py: "nat"). The
tournaments, with the months they are played in: South America's (January, odd years: two groups of five, then a final
group of six), Asia's (February, odd), Africa's (April, odd), North and Central America's (July, even), Europe's (July, every
year: U19s there, U20s here), and the World Cup (late September and October, odd years: 24 sides, six groups of four). The
places at the World Cup come from the last championship of each confederation, topped up by strength.

The user's called-up juniors are away while their side is in the tournament (the U20 side plays without them), and so are his
young professionals if he lets them go (state["release"]: "all", "juniors" or "none"; the U20 calendar is not FIFA's, and a
club may say no). They come back with minutes, form and stories to tell.
"""
from __future__ import annotations

import math
import random
from datetime import date, timedelta

from . import nations as N
from .competition import Competition, KnockoutStage, RoundRobinStage

MAX_AGE, SQUAD = 20, 21
TOURNAMENTS = [
    {"id": "U20N-SAM", "name": "South American U20 Championship", "conf": "CONMEBOL", "size": 10, "start": (1, 22), "every": 2, "odd": 1},
    {"id": "U20N-ASIA", "name": "AFC U20 Asian Cup", "conf": "AFC", "size": 16, "start": (2, 12), "every": 2, "odd": 1},
    {"id": "U20N-AFR", "name": "U20 Africa Cup of Nations", "conf": "CAF", "size": 12, "start": (4, 27), "every": 2, "odd": 1},
    {"id": "U20N-CAC", "name": "CONCACAF U20 Championship", "conf": "CONCACAF", "size": 12, "start": (7, 19), "every": 2, "odd": 0},
    {"id": "U20N-EUR", "name": "European U20 Championship", "conf": "UEFA", "size": 8, "start": (7, 13), "every": 1, "odd": 0},
    {"id": "U20N-WC", "name": "U20 World Cup", "conf": None, "size": 24, "start": (9, 27), "every": 2, "odd": 1},
]
WC_PLACES = {"UEFA": 5, "CONMEBOL": 4, "AFC": 4, "CAF": 4, "CONCACAF": 4, "OFC": 2}
BASE, SLOPE = 1.35, .052
LINES = {"GK": 2, "DF": 7, "MF": 7, "FW": 5}
XI = {"GK": 1, "DF": 4, "MF": 3, "FW": 3}


def state(g) -> dict:
    s = getattr(g, "u20nat", None)
    if not isinstance(s, dict):
        s = g.u20nat = {"year": None, "live": {}, "past": [], "best": {}, "release": "juniors", "caps": {}, "away": {}}
    return s


def _pool(g) -> dict:
    """nation -> [(rating, line, id, name, club, age, junior?)] of 20 or younger."""
    out: dict = {}
    for c in g.w.clubs.values():
        for j in getattr(c, "academy", None) or ():
            n = N.canonical(j.get("nat"))
            if n and j["age"] >= 17:
                out.setdefault(n, []).append((j["rating"], j["line"], j["id"], j["name"], c.id, j["age"], True))
    for p in g.w.players.values():
        if (p.age or 99) <= MAX_AGE and not p.retired and p.club_id and not getattr(p, "frozen", False):
            n = N.canonical(p.nationality)
            if n:
                out.setdefault(n, []).append((p.rating, p.position, p.id, p.name, p.club_id, p.age, False))
    for v in out.values():
        v.sort(key=lambda x: (-x[0], x[2]))
    return out


def _squad(g, rows: list) -> list:
    rel = state(g)["release"]
    ok = [x for x in rows if x[4] != g.user or rel == "all" or rel == "juniors" and x[6]]
    out = []
    for ln, n in LINES.items():
        out += [x for x in ok if x[1] == ln][:n]
    return out


def _strength(sq: list) -> float:
    top = [x for ln, n in XI.items() for x in [y for y in sq if y[1] == ln][:n]]
    return sum(x[0] for x in top) / 11.0 if len(top) >= 9 else 25.0


def _conf(n: str):
    return N.conf_of_country(n) if hasattr(N, "conf_of_country") else None


def title(g, t: dict) -> str:
    from . import women
    return t["name"].replace("U20", "U20 Women's", 1) if women.women(g) else t["name"]


def _due(y: int, t: dict) -> bool:
    return t["every"] == 1 or y % 2 == t["odd"]


def season_start(g):
    s = state(g)
    s["year"], s["live"], s["away"] = g.year, {}, {}


def _comp(t: dict, name: str, teams: list, rng) -> Competition:
    n = len(teams)
    if n == 10:                                     # two groups of five, the best three of each to a last group of six
        a, b = [], []
        for i in range(0, 10, 2):
            x, y = rng.sample(teams[i:i + 2], 2)
            a.append(x)
            b.append(y)
        return Competition(t["id"], name, "", teams, [RoundRobinStage("First stage", [a, b], 1, advance=3), RoundRobinStage("Final stage", [[]], 1)], "national")
    k = n // 4
    groups = [[] for _ in range(k)]
    for i in range(0, 4 * k, k):
        pot = teams[i:i + k]
        rng.shuffle(pot)
        for j, x in enumerate(pot):
            groups[j].append(x)
    q = 2
    while q * 2 <= 3 * k:
        q *= 2
    per = min(2, q // k)
    return Competition(t["id"], name, "", teams[:4 * k], [RoundRobinStage("Group stage", groups, 1, per, q - per * k), KnockoutStage("Knockout", q, 1, 1)], "national")


def _open(g, t: dict):
    """The tournament starts in a week: who goes, the draw, the squads."""
    s = state(g)
    pool = {k: v for k, v in _pool(g).items() if len(v) >= 14 and k not in N.SUSPENDED and any(x[1] == "GK" for x in v)}
    power = {k: _strength(_squad(g, v)) for k, v in pool.items()}
    rng = random.Random(f"{t['id']}|{g.year}")
    if t["conf"]:
        teams = sorted((k for k in pool if _conf(k) == t["conf"]), key=lambda k: -power[k] - rng.gauss(0, 1.2))[:t["size"]]
    else:
        teams = []
        for conf, n in WC_PLACES.items():
            last = [x for x in s["best"].get(conf, []) if x in pool]
            rest = sorted((k for k in pool if _conf(k) == conf and k not in last), key=lambda k: -power[k])
            teams += (last + rest)[:n]
        rest = sorted((k for k in pool if k not in teams), key=lambda k: -power[k])
        teams = (teams + rest)[:t["size"]]
        teams.sort(key=lambda k: -power[k])
    if len(teams) not in (8, 10, 12, 16, 24):
        teams = teams[:next((n for n in (24, 16, 12, 8) if n <= len(teams)), 0)]
    if len(teams) < 8:
        return
    comp = _comp(t, f"{title(g, t)} {g.year}", teams, rng)
    d0 = date(g.year, *t["start"])
    n = sum(comp.slots()) if len(teams) != 10 else 10
    if len(teams) == 10:
        comp.assign_dates([d0 + timedelta(2 * i) for i in range(5)])
        comp.dates[1] = [d0 + timedelta(13 + 3 * i) for i in range(5)]
    else:
        gm = comp.stages[0].slots()
        days = [d0 + timedelta(3 * i) for i in range(gm)]
        days += [days[-1] + timedelta(4 + 4 * i) for i in range(n - gm)]
        comp.assign_dates(days)
    squads = {k: _squad(g, pool[k]) for k in teams}
    T = {"id": t["id"], "comp": comp, "squads": {k: [list(x[:6]) for x in v] for k, v in squads.items()}, "power": {k: round(power[k], 1) for k in teams},
         "goals": {}, "start": d0.isoformat(), "conf": t["conf"], "done": False}
    s["live"][t["id"]] = T
    mine = [x for v in squads.values() for x in v if x[4] == g.user]
    for k, v in squads.items():
        for x in v:
            if x[4] == g.user:
                s["away"][x[2]] = [t["id"], k]
                s["caps"].setdefault(x[2], [k, 0, 0])
    if mine:
        from . import messages
        who = "; ".join(f"{x[3]} ({k})" for k, v in squads.items() for x in v if x[4] == g.user)
        messages.post(g, "academy", f"{comp.name}: called up", f"They leave for the tournament until their side goes out: {who}.", {"kind": "u20nat", "ref": t["id"]})


def away(g, pid: str) -> bool:
    a = state(g)["away"].get(pid) if isinstance(getattr(g, "u20nat", None), dict) else None
    if not a:
        return False
    T = state(g)["live"].get(a[0])
    return bool(T) and not T["done"] and date.fromisoformat(T["start"]) - timedelta(5) <= g.date


def _poisson(rng, lam):
    from .u20 import _poisson as f
    return f(rng, lam)


def _match(g, T: dict, f):
    comp, rng = T["comp"], random.Random(f"{T['id']}|{g.year}|{f.home}|{f.away}|{f.date}")
    d = T["power"][f.home] - T["power"][f.away]
    f.home_goals, f.away_goals = _poisson(rng, BASE * math.exp(SLOPE * d)), _poisson(rng, BASE * math.exp(-SLOPE * d))
    f.events = []
    from .u20 import GOAL_W
    for side, n in ((f.home, f.home_goals), (f.away, f.away_goals)):
        sq = T["squads"][side]
        ws = [GOAL_W[x[1]] * math.exp(.06 * (x[0] - 60)) for x in sq]
        for _ in range(n):
            x = rng.choices(sq, ws)[0]
            f.events.append((rng.randint(1, 92), side, "goal", x[3], ""))
            e = T["goals"].setdefault(x[2], [x[3], side, 0])
            e[2] += 1
            if x[4] == g.user:
                state(g)["caps"].setdefault(x[2], [side, 0, 0])[2] += 1
        mine = [x for x in sq if x[4] == g.user]
        _minutes(g, mine, sq, rng, (f.home_goals - f.away_goals) * (1 if side == f.home else -1))
    f.events.sort(key=lambda e: e[0])
    st = comp.stage_for(f)
    if isinstance(st, KnockoutStage) and f.decisive and st.needs_pens(f):
        a = rng.randint(3, 5)
        f.pens = (a, a - 1) if rng.random() < .5 + .008 * d else (a - 1, a)


def _minutes(g, mine: list, sq: list, rng, diff: int):
    """The user's players in it: caps, and football that counts for their development."""
    from .u20 import _played
    rank = {x[2]: i for ln in LINES for i, x in enumerate([y for y in sq if y[1] == ln])}
    for x in mine:
        mins = 90 if rank[x[2]] < XI[x[1]] else 25 if rng.random() < .5 else 0
        if not mins:
            continue
        state(g)["caps"].setdefault(x[2], ["", 0, 0])[1] += 1
        who = g.w.players.get(x[2]) or next((j for j in g.w.clubs[g.user].academy if j["id"] == x[2]), None)
        if who is not None:
            _played(who, mins, max(5.0, min(8.5, 6.5 + .2 * max(-3, min(3, diff)) + rng.gauss(0, .5))))


def daily(g):
    if getattr(g, "replay", None):
        return
    s = state(g)
    if s["year"] != g.year:
        season_start(g)
    for t in TOURNAMENTS:
        if t["id"] in s["live"] or not _due(g.year, t):
            continue
        d0 = date(g.year, *t["start"])
        if d0 - timedelta(7) <= g.date < d0:
            _open(g, t)
    for T in s["live"].values():
        if T["done"]:
            continue
        comp = T["comp"]
        todo = [f for f in comp.on(g.date) if not f.played]
        for f in todo:
            _match(g, T, f)
        if todo:
            comp.after_matches()
            a, z = comp.stages[0], comp.stages[-1]
            if isinstance(z, RoundRobinStage) and z is not a and a.complete() and not z.fixtures:      # the last group of six
                last = RoundRobinStage(z.name, [a.qualified()], 1)
                comp.stages[-1] = last
                last.draw(comp.id, 1, comp.dates[1])
            _home(g, T)
        if comp.champion():
            _close(g, T)


def _home(g, T):
    """The user's players of a side that is out come home."""
    s = state(g)
    comp = T["comp"]
    left = {c for f in comp.fixtures if not f.played for c in (f.home, f.away)}
    if all(st.fixtures for st in comp.stages):
        for pid, a in list(s["away"].items()):
            if a[0] == T["id"] and a[1] not in left:
                del s["away"][pid]


def _close(g, T):
    s, comp = state(g), T["comp"]
    T["done"] = True
    r = comp.ranking()
    top = max(T["goals"].values(), key=lambda e: e[2], default=None)
    if T["conf"]:
        s["best"][T["conf"]] = r[:8]
    s["past"].append({"year": g.year, "id": T["id"], "name": comp.name, "winner": r[0], "runner_up": r[1] if len(r) > 1 else None, "third": r[2] if len(r) > 2 else None,
                      "top": top})
    s["past"] = s["past"][-120:]
    s["away"] = {k: v for k, v in s["away"].items() if v[0] != T["id"]}
    g.news.append(f"{g.date}: {r[0]} win the {comp.name}.")
    won = [x[3] for x in T["squads"][r[0]] if x[4] == g.user]
    if won:
        from . import messages
        messages.post(g, "academy", f"Champions with {r[0]}", f"{', '.join(won)} won the {comp.name} with {r[0]}.", {"kind": "u20nat", "ref": T["id"]})


def set_release(g, v: str) -> dict:
    if v not in ("all", "juniors", "none"):
        return {"ok": False, "msg": "Pick an answer."}
    state(g)["release"] = v
    return {"ok": True, "msg": "It counts from the next call-ups on."}


def to_json(g, club_json) -> dict:
    s = state(g)
    from .intl import by_id
    code = {n.name: n.code for n in getattr(g, "nations", {}).values()}
    nat = lambda n: {"name": n, "code": code.get(n)}
    out = []
    for t in TOURNAMENTS:
        T = s["live"].get(t["id"])
        if not T:
            if _due(g.year, t):
                d = date(g.year, *t["start"])
                if d > g.date:
                    out.append({"id": t["id"], "name": f"{title(g, t)} {g.year}", "start": d.isoformat(), "soon": True})
            continue
        comp = T["comp"]
        stages = []
        for i, st in enumerate(comp.stages):
            if isinstance(st, KnockoutStage):
                stages.append({"name": st.name, "rounds": [[{"home": nat(f.home), "away": nat(f.away), "date": f.date.isoformat(), "score": [f.home_goals, f.away_goals] if f.played else None,
                                                             "pens": f.pens} for f in st.fixtures if f.round == r] for r in range(len(st.rounds))]})
            elif st.fixtures:
                stages.append({"name": st.name, "groups": [[{**nat(r.club), "p": r.p, "pts": r.pts, "gd": r.gd, "gf": r.gf} for r in tb] for tb in st.tables()]})
        mine = [{"id": x[2], "name": x[3], "nation": nat(k), "pos": x[1], "rating": round(x[0]), "goals": T["goals"].get(x[2], [0, 0, 0])[2]}
                for k, v in T["squads"].items() for x in v if x[4] == g.user]
        out.append({"id": t["id"], "name": comp.name, "start": T["start"], "done": T["done"], "champion": nat(comp.champion()) if comp.champion() else None, "stages": stages,
                    "scorers": [{"id": k, "name": e[0], "nation": nat(e[1]), "goals": e[2]} for k, e in sorted(T["goals"].items(), key=lambda x: -x[1][2])[:10]], "mine": mine,
                    "squads": [{"nation": nat(k), "strength": T["power"][k], "players": [{"id": x[2], "name": x[3], "pos": x[1], "rating": round(x[0]), "age": x[5],
                                "club": club_json(x[4]) if x[4] in g.w.clubs else None} for x in v]} for k, v in T["squads"].items()]})
    names = {j["id"]: j["name"] for j in g.w.clubs[g.user].academy} if g.user else {}
    caps = [{"id": k, "name": names.get(k) or getattr(g.w.players.get(k), "name", None), "nation": nat(v[0]), "caps": v[1], "goals": v[2]} for k, v in s["caps"].items()
            if v[1] and (k in names or k in g.w.players and g.w.players[k].club_id == g.user)]
    return {"list": out, "past": list(reversed(s["past"])), "release": s["release"], "caps": sorted(caps, key=lambda x: -x["caps"])}
