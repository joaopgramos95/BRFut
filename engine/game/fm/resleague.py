"""The reserve league: the second elevens of the clubs in the user's league, one match a week from February to November.

The user's side is picked by the staff from those who did not start for the first team: the players short of matches first, or
the young ones first (state["who"]). They come out of it sharper, with minutes that count for their growth, and a little tired;
now and then with a knock. The other matches are decided from the strength of the squads behind their regulars.
"""
from __future__ import annotations

import math
import random
from datetime import date, timedelta

from . import energy, sharpness
from .competition import Competition, RoundRobinStage

NAMES = {"Brazil": "Brasileirão de Aspirantes", "Argentina": "Torneo de Reserva", "England": "Reserve League", "USA": "Reserve League",
         "Portugal": "Liga Revelação", "Uruguay": "Torneo de Reserva", "Chile": "Torneo de Reserva"}
BASE, SLOPE = 1.45, .055
NEED = {"GK": 1, "DF": 4, "MF": 3, "FW": 3}
MIN_ENERGY = 78.0


def state(g) -> dict:
    s = getattr(g, "resleague", None)
    if not isinstance(s, dict):
        s = g.resleague = {"year": None, "club": None, "comp": None, "on": True, "who": "short", "stats": {}, "last": None, "past": [], "power": {}}
    return s


def _build(g):
    from .economy import league_map
    s = state(g)
    s.update(year=g.year, club=g.user, comp=None, stats={}, last=None)
    lid = league_map(g).get(g.user) or ""
    lg = g.comps.get(lid)
    if lg is None or getattr(g.w.clubs[g.user], "legend", ""):
        return
    clubs = sorted((c for c in lg.clubs if c in g.w.clubs), key=lambda c: -g.w.clubs[c].reputation)
    if len(clubs) > 20:                                    # a long league: the clubs of the user's level
        i = clubs.index(g.user)
        a = max(0, min(len(clubs) - 20, i - 10))
        clubs = clubs[a:a + 20]
    country = g.w.clubs[g.user].country
    legs = 2 if len(clubs) <= 12 else 1
    comp = Competition("RES", f"{NAMES.get(country, 'Reserve League')} {g.year}", country, clubs, [RoundRobinStage("League", [clubs], legs)], "reserve")
    n = comp.stages[0].slots()
    start = max(date(g.year, 2, 10), g.date + timedelta(2))
    start += timedelta((0 - start.weekday()) % 7)          # Mondays
    room = (date(g.year, 11, 28) - start).days // 7 + 1
    if room < n:
        return                                             # too late in the year: next season
    step = min(2 if n <= room // 2 else 1, room // n)
    comp.assign_dates([start + timedelta(7 * step * i) for i in range(n)])
    s["comp"] = comp
    _powers(g)


def _powers(g):
    s = state(g)
    for c in s["comp"].clubs:
        r = sorted((p.rating for p in g.w.squad(c)), reverse=True)[11:24]
        s["power"][c] = sum(r) / len(r) if r else 40.0


def candidates(g) -> list:
    """[(player or junior, line, rating, first?)]: who may play for the user's reserves today."""
    lu = getattr(g, "user_lineup", None) or getattr(g, "fixed_lineup", None) or {}
    first = {x for x in lu.get("slots") or [] if x}
    from . import intl
    out = []
    for p in g.w.squad(g.user):
        if p.injured_days or p.id in first or p.energy < MIN_ENERGY or intl.on_duty(g, p.id, g.date) or p.last_played and (g.date - p.last_played).days < 2:
            continue
        out.append((p, p.position, p.rating))
    return out


def eleven(g) -> list:
    who = state(g)["who"]
    pool = candidates(g)
    if who == "young":
        pool.sort(key=lambda x: ((x[0].age or 30) > 23, x[0].age or 30, -x[2]))
    else:
        pool.sort(key=lambda x: (sharpness.of(x[0]), -x[2]))
    from . import u20
    good = u20.ok(g)
    kids = sorted((j for j in g.w.clubs[g.user].academy if not j.get("inj") and j["age"] >= 17), key=lambda j: -j["rating"])
    out, need = [], dict(NEED)
    for x in pool + [(j, j["line"], j["rating"]) for j in kids]:
        if need.get(x[1], 0) > 0:
            need[x[1]] -= 1
            out.append(x)
    return out


def _name(x) -> str:
    return x["name"] if isinstance(x, dict) else x.name


def _id(x) -> str:
    return x["id"] if isinstance(x, dict) else x.id


def _play(g, f):
    from .u20 import ASSIST_W, GOAL_W, _pick, _played, _poisson
    s, rng = state(g), g.rng
    pw = dict(s["power"])
    xi = None
    if g.user in (f.home, f.away):
        xi = eleven(g)
        pw[g.user] = sum(x[2] for x in xi) / 11.0 if xi else 35.0
    d = pw.get(f.home, 45) - pw.get(f.away, 45)
    f.home_goals, f.away_goals = _poisson(rng, BASE * 1.08 * math.exp(SLOPE * d)), _poisson(rng, BASE * math.exp(-SLOPE * d))
    f.events = []
    if not xi:
        return
    mine, theirs = (f.home_goals, f.away_goals) if f.home == g.user else (f.away_goals, f.home_goals)
    marks = {_id(x[0]): 6.4 + .22 * max(-3, min(3, mine - theirs)) + rng.gauss(0, .45) for x in xi}
    goals, assists = {}, {}
    for _ in range(mine):
        t = _pick(rng, xi, lambda x: GOAL_W[x[1]] * math.exp(.05 * (x[2] - 60)))
        if t is None:
            continue
        k = _id(t[0])
        goals[k] = goals.get(k, 0) + 1
        marks[k] += .8
        if rng.random() < .7:
            a = _pick(rng, [x for x in xi if x is not t], lambda x: ASSIST_W[x[1]])
            if a is not None:
                assists[_id(a[0])] = assists.get(_id(a[0]), 0) + 1
                marks[_id(a[0])] += .4
    hurt = []
    for x, line, r in xi:
        k = _id(x)
        mark = round(max(4.5, min(9.8, marks[k])), 1)
        e = s["stats"].setdefault(k, [_name(x), 0, 0, 0, 0.0])
        e[1] += 1
        e[2] += goals.get(k, 0)
        e[3] += assists.get(k, 0)
        e[4] = round(e[4] + mark, 1)
        _played(x, 80, mark)
        if isinstance(x, dict):
            x["en"] = round(max(45.0, x.get("en", 100.0) - 18), 1)
        else:
            energy.spend(x, 80, .8)
            sharpness.gain(x, 80, .75)
            if rng.random() < .012:
                x.hurt(rng.randint(4, 24), g.year)
                hurt.append(x.name)
        marks[k] = mark
    s["last"] = {"date": g.date.isoformat(), "home": f.home, "away": f.away, "score": [f.home_goals, f.away_goals],
                 "xi": [[_id(x[0]), _name(x[0]), x[1], marks[_id(x[0])], goals.get(_id(x[0]), 0), assists.get(_id(x[0]), 0)] for x in xi]}
    if hurt:
        from . import messages
        messages.post(g, "squad", f"Injured with the reserves: {', '.join(hurt)}", "He picked up a knock in the reserve league.")


def daily(g):
    if not g.user or getattr(g, "replay", None):
        return
    s = state(g)
    if s["year"] != g.year or s["club"] != g.user:
        _build(g)
    comp = s["comp"]
    if comp is None or not s["on"]:
        return
    todo = comp.on(g.date)
    if not todo:
        return
    if g.date.day <= 7:
        _powers(g)
    for f in todo:
        _play(g, f)
    if comp.finished():
        r = comp.ranking()
        s["past"].append({"year": g.year, "name": comp.name, "winner": r[0], "pos": r.index(g.user) + 1 if g.user in r else None, "club": g.user})
        if r[0] == g.user:
            from . import messages
            messages.post(g, "academy", f"The reserves win the {comp.name}", "Nobody will ask the first team to match it, but it is a good sign.")


def set_(g, body: dict) -> dict:
    s = state(g)
    if "on" in body:
        s["on"] = bool(body["on"])
        if s["on"] and s["comp"] is not None:              # matches missed meanwhile are not played later
            late = [f for f in s["comp"].fixtures if not f.played and f.date < g.date]
            if late:
                _build(g)
    if body.get("who") in ("short", "young"):
        s["who"] = body["who"]
    return {"ok": True, "msg": ""}


def to_json(g, club_json) -> dict:
    s = state(g)
    comp = s["comp"] if s["year"] == g.year and s["club"] == g.user else None
    out = {"on": s["on"], "who": s["who"], "name": comp.name if comp else None, "table": [], "next": None, "last": None, "stats": [], "past": list(reversed(s["past"])), "names": {x["winner"]: g.w.clubs[x["winner"]].name for x in s["past"] if x["winner"] in g.w.clubs}}
    if comp is None:
        return out
    out["table"] = [{"club": club_json(r.club), "p": r.p, "w": r.w, "d": r.d, "l": r.l, "gf": r.gf, "ga": r.ga, "pts": r.pts, "mine": r.club == g.user} for r in comp.stages[0].tables()[0]]
    nxt = min((f for f in comp.fixtures if not f.played and g.user in (f.home, f.away)), key=lambda f: f.date, default=None)
    if nxt:
        out["next"] = {"date": nxt.date.isoformat(), "home": club_json(nxt.home), "away": club_json(nxt.away)}
    if s["last"]:
        L = s["last"]
        out["last"] = {**L, "home": club_json(L["home"]), "away": club_json(L["away"])}
    out["stats"] = sorted(({"id": k, "name": v[0], "apps": v[1], "goals": v[2], "assists": v[3], "avg": round(v[4] / v[1], 2)} for k, v in s["stats"].items()), key=lambda x: (-x["apps"], -x["avg"]))[:30]
    return out
