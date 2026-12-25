"""The team's chemistry (entrosamento) and its captain.

Chemistry works as in FIFA's Ultimate Team: every starter in his position has 0-3 points, the eleven at most 33, from
what he has in common with the other starters. Ultimate Team counts players of the same club (2 / 4 / 7 of them: 1 / 2 /
3 points), of the same nation (2 / 5 / 8) and league (3 / 5 / 8). Here everybody is at the same club, so what counts is

  matches together   the starters he has played TOGETHER matches or more with, for this club: 3 / 6 / 9 of them
  nation             2 / 5 / 8 starters of his nationality
  background         2 / 3 / 5 starters he knew before: the same academy, or the same former club in the same season

and, as there, a player out of position has none, the captain's nation counts double, and the coach adds a point for
the players he gets on with best. New signings need time: that is the point of it.

In a match the side plays up to EFFECT better or worse than one with the usual chemistry (USUAL points). Only the
user's club has it worked out; the other clubs play at the usual.

The captain: his leadership lifts the side a little, more when it is losing. Who has not been named one gets the
assistant's choice, the best leader among the regulars.
"""
from __future__ import annotations

from . import mind

TOGETHER = 8
STEPS = {"together": (3, 6, 9), "nation": (2, 5, 8), "past": (2, 3, 5)}
USUAL, FULL = 18, 33
EFFECT = 0.014
CAPTAIN = 0.007


def _pts(n: int, steps: tuple) -> int:
    return sum(1 for s in steps if n >= s)


def store(g) -> dict:
    """Matches started together for the user's club: {"id-a|id-b": n} (a < b)."""
    c = getattr(g, "together", None)
    if not isinstance(c, dict) or c.get("club") != g.user:
        c = g.together = {"club": g.user, "n": {}}
        _backfill(g, c["n"])
    return c["n"]


def _key(a: str, b: str) -> str:
    return f"{a}|{b}" if a < b else f"{b}|{a}"


def _backfill(g, n: dict):
    """The first time: players who were here together last season (and before) already know each other."""
    squad = g.w.squad(g.user) if g.user else []
    been = {}
    for p in squad:
        s = {r[0]: (r[2] if r[2] is not None else 15) for r in (p.seasons or ()) if r[1] == g.user and r[0] >= g.year - 2}
        s[g.year] = max(s.get(g.year, 0), p.season_stats.get("apps", 0)) if s or p.season_stats.get("apps") else 0
        been[p.id] = s
    if squad and not any(any(v.values()) for v in been.values()):
        been = {p.id: {g.year: 12} for p in squad if not p.loan}      # a new career: the squad it starts with
    ids = list(been)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            k = sum(min(x, been[b].get(y, 0)) for y, x in been[a].items()) // 2
            if k:
                n[_key(a, b)] = min(60, k)


def after_match(g, starters: list):
    """The user's eleven has played another match together."""
    n = store(g)
    ids = [p.id for p, _ in starters]
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            k = _key(a, b)
            n[k] = min(99, n.get(k, 0) + 1)


def bond(g, x: float):
    """A day together away from the pitch (fm/camp.py) counts as part of a match."""
    n = store(g)
    ids = [p.id for p in regulars(g)]
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            k = _key(a, b)
            if n.get(k, 0) < TOGETHER:
                n[k] = n.get(k, 0) + x


def _past(p, club) -> set:
    out = {("academy", p.youth_club)} if getattr(p, "youth_club", "") else set()
    for r in (p.seasons or ())[-10:]:
        if r[1] and r[1] != club:
            out.add((r[0], r[1]))
    return out


def of_eleven(g, starters: list, captain=None) -> dict:
    """{"total", "players": {id: {"pts", "together", "nation", "past", "place"}}} for [(player, slot)]."""
    from .positions import fit
    n = store(g)
    on = [(p, r) for p, r in starters if p is not None]
    past = {p.id: _past(p, g.user) for p, _ in on}
    rel = getattr(g, "relations", None) or {}
    out, total = {}, 0
    for p, r in on:
        rest = [q for q, _ in on if q is not p]
        tog = sum(1 for q in rest if n.get(_key(p.id, q.id), 0) >= TOGETHER)
        nat = 1 + sum(2 if q.id == captain else 1 for q in rest if q.nationality and q.nationality == p.nationality)
        old = 1 + sum(1 for q in rest if past[p.id] & past[q.id])
        a, b, c = _pts(tog, STEPS["together"]), _pts(nat, STEPS["nation"]), _pts(old, STEPS["past"])
        placed = fit(p, r) >= .94
        coach = rel.get(p.id, 50) >= 78
        pts = min(3, a + b + c + coach) if placed else 0
        total += pts
        out[p.id] = {"pts": pts, "together": tog, "nation": nat, "past": old if old > 1 else 0, "place": placed, "coach": coach}
    return {"total": total, "players": out}


def factor(total: int) -> float:
    x = (total - USUAL) / (FULL - USUAL) if total >= USUAL else (total - USUAL) / USUAL
    return 1.0 + EFFECT * x


# ------------------------------------------------------------------------------------------------ the captain
def regulars(g) -> list:
    squad = [p for p in g.w.squad(g.user)] if g.user else []
    return sorted(squad, key=lambda p: -(p.rating + .15 * p.season_stats.get("apps", 0)))[:14]


def suggestion(g):
    r = regulars(g)
    return max(r, key=lambda p: mind.get(p, "leadership") + .3 * (p.rating - 60) + .6 * min(8, _years(g, p)), default=None)


def _years(g, p) -> int:
    return len({r[0] for r in (p.seasons or ()) if r[1] == p.club_id})


def armband(g) -> dict:
    a = getattr(g, "armband", None)
    if not isinstance(a, dict) or a.get("club") != g.user:
        a = g.armband = {"club": g.user, "captain": None, "vice": None}
    ids = set(g.w.clubs[g.user].player_ids) if g.user in g.w.clubs else set()
    for k in ("captain", "vice"):
        if a.get(k) and a[k] not in ids:
            a[k] = None
    return a


def captain_of(g, starters: list):
    """Who wears it in this eleven: the captain, the vice-captain, else the best leader on the pitch."""
    a = armband(g)
    on = {p.id: p for p, _ in starters if p is not None}
    for k in ("captain", "vice"):
        if a.get(k) in on:
            return on[a[k]]
    return max(on.values(), key=lambda p: mind.get(p, "leadership"), default=None)


def name(g, pid: str, what: str = "captain") -> dict:
    """The user names his captain or vice-captain. The one who loses the armband does not like it."""
    a = armband(g)
    p = g.w.players.get(pid)
    if p is None or p.club_id != g.user or what not in ("captain", "vice"):
        return {"ok": False, "msg": "Pick one of your players."}
    old = a.get(what)
    if old == pid:
        return {"ok": True, "msg": ""}
    other = "vice" if what == "captain" else "captain"
    if a.get(other) == pid:
        a[other] = old if what == "captain" else None
    a[what] = pid
    msg = ""
    from . import room
    if what == "captain":
        room.move(g, p, 8, "captain")
        p.morale = min(95.0, p.morale + 8)
        q = g.w.players.get(old) if old else None
        if q is not None and q.club_id == g.user:
            hurt = 14 if mind.get(q, "temperament") < 45 else 9
            room.move(g, q, -hurt, "armband")
            q.morale = max(5.0, q.morale - hurt)
            msg = f"{p.name} is the new captain. {q.name} did not take it well."
        else:
            msg = f"{p.name} is the new captain."
    else:
        msg = f"{p.name} is the new vice-captain."
    return {"ok": True, "msg": msg}


def lift(g, starters: list) -> float:
    """Factor on the side's level from its chemistry and its captain."""
    cap = captain_of(g, starters)
    chem = of_eleven(g, starters, cap.id if cap else None)
    lead = (mind.get(cap, "leadership") - 60) / 40.0 if cap else -1.0
    return factor(chem["total"]) * (1.0 + CAPTAIN * max(-1.0, min(1.0, lead)))


def to_json(g, starters: list) -> dict:
    cap = captain_of(g, starters)
    a = armband(g)
    chem = of_eleven(g, starters, cap.id if cap else None)
    s = suggestion(g)
    return {"total": chem["total"], "max": FULL, "players": chem["players"], "effect": round(100 * (factor(chem["total"]) - 1), 1),
            "captain": a.get("captain"), "vice": a.get("vice"), "wears": cap.id if cap else None,
            "suggest": s.id if s else None}
