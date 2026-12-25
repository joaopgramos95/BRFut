"""The second team: a second line-up of the user's club (Second team tab), for the matches the first eleven should
miss: the next match only, or every match of the competitions the user ticks (a state championship, a cup).

g.second = {"lineup": {slots, bench, pos, slot_roles} or None (the assistant's: the best of those not in the first
            eleven), "formation": str, "next": bool, "comps": [competition ids],
            "auto": bool (the user asked for the assistant's team, bench included),
            "active": None or {"fixture": key, "first": the first team's user_lineup, "formation": its formation,
                               "avoid": the first eleven's ids}}

When the next club match is one for the second team, its line-up is swapped in as the user's line-up (so the
Lineup tab, the pre-match screen and the match all show it) and the first team's is kept aside; after the match the
first team comes back (Game.finish_match), and "next" is cleared. Players of the first eleven are not called in to
fill a gap left by an injury or a suspension unless no one else can play there (season.user_lineup's "avoid").
"""
from __future__ import annotations

import copy


def state(g) -> dict:
    s = getattr(g, "second", None)
    if s is None or s.get("club") != g.user:      # a new club: a new second team
        s = g.second = {"club": g.user, "lineup": None, "formation": None, "next": False, "comps": [], "active": None}
    return s


def next_fixture(g):
    """The user's next club match (not a national team's, not the U20 side's)."""
    from . import u20
    if not g.user or getattr(g, "replay", None):
        return None
    intl = getattr(g, "intl", {})
    return next((f for f in g.user_fixtures() if not f.played and f.date >= g.date and g.user in (f.home, f.away)
                 and f.comp not in intl and not (f.comp and u20.is_u20(f.comp))), None)


def _key(f) -> str:
    return f"{f.comp}|{f.date.isoformat()}|{f.home}|{f.away}"


def plays(g, f) -> bool:
    s = state(g)
    return f is not None and (s["next"] or (f.comp is not None and f.comp in s["comps"] and not u20_plays(g, f)))


def u20_plays(g, f) -> bool:
    """The U20 side plays this match instead (fm/extras.py: the competitions the user gave it)."""
    from . import extras
    return f is not None and f.comp in g.comps and extras.plays_u20(g, g.comps[f.comp], g.user)


def first_eleven(g) -> list:
    """The first team's eleven as the Lineup tab has it (the assistant's when the user has none)."""
    s = state(g)
    if s.get("active"):
        return list(s["active"]["avoid"])
    g._second_busy = True                 # the eleven the first team fields (injured choices replaced), as the Lineup tab shows it
    try:
        return [p.id for p, _ in g.lineup(g.user).starters]
    finally:
        del g._second_busy


def formation(g) -> str:
    s = state(g)
    if s.get("formation"):
        return s["formation"]
    if s.get("active"):
        return s["active"]["formation"]
    return g.tactic(g.user).formation


def tactic(g):
    from .model import Tactic
    t = g.tactic(g.user)
    return Tactic(formation(g), t.style, getattr(t, "marking", 50), getattr(t, "board", None))


def lineup(g, day=None):
    """The second team's Lineup (engine.Lineup): the user's choice, or the assistant's from the players outside the
    first eleven."""
    from . import intl
    from .engine import pick_lineup
    from .season import BENCH_MAX, user_lineup
    squad = [p for p in g.w.squad(g.user) if not intl.on_duty(g, p.id, day or g.date)]
    first = set(first_eleven(g))
    tac = tactic(g)
    fam = g.w.clubs[g.user].familiarity.get(tac.style, 0.5)
    rest = [p for p in squad if p.id not in first]
    auto = pick_lineup(rest if len(rest) >= 11 else squad, tac, bench_size=BENCH_MAX, familiarity=fam)
    on = {p.id for p, _ in auto.starters} | {p.id for p in auto.bench}
    for q in sorted((q for q in squad if q.available and q.id not in on), key=lambda q: -q.rating):
        if len(auto.bench) >= BENCH_MAX:          # a short squad: the first eleven on the bench, after everyone else
            break
        auto.bench.append(q)
    ul = state(g).get("lineup")
    if ul:
        auto = user_lineup(auto, squad, dict(ul, avoid=list(first)))
    return auto


def lineup_dict(g) -> dict:
    """The second team as a user line-up (what gets swapped in)."""
    ul = state(g).get("lineup")
    if ul:
        return copy.deepcopy(ul)
    lu = lineup(g)                        # the assistant's, slot by slot as the Second team tab draws it
    return {"slots": [p.id for p, _ in lu.starters] + [None] * (11 - len(lu.starters)), "bench": [p.id for p in lu.bench],
            "auto": True}


def sync(g):
    """Swap the second team in before one of its matches, and the first team back otherwise."""
    if not g.user or getattr(g, "_second_busy", False):
        return
    s = state(g)
    f = next_fixture(g)
    want = plays(g, f)
    act = s.get("active")
    if act and (not want or act["fixture"] != _key(f)):
        back(g)
        act = None
    if want and not act:
        first_ul = copy.deepcopy(getattr(g, "user_lineup", None))
        avoid = first_eleven(g)
        s["active"] = {"fixture": _key(f), "first": first_ul, "formation": g.tactic(g.user).formation,
                       "avoid": avoid}
        ul = lineup_dict(g)
        ul["avoid"] = avoid
        g.user_lineup = ul
        g.tactic(g.user).formation = formation(g)


def back(g):
    """The first team again (after the match, or when the second team no longer plays the next one)."""
    s = state(g)
    act = s.get("active")
    if not act:
        return False
    g.user_lineup = act["first"]
    g.tactic(g.user).formation = act["formation"]
    s["active"] = None
    return True


def after_match(g):
    if back(g):
        state(g)["next"] = False


def refresh_active(g):
    """After the second team is edited while it is swapped in: the match gets the new version."""
    s = state(g)
    act = s.get("active")
    if act:
        ul = lineup_dict(g)
        ul["avoid"] = act["avoid"]
        g.user_lineup = ul
        g.tactic(g.user).formation = formation(g)


def competitions(g) -> list:
    """The competitions the club plays this season, for 'every match of …'."""
    from . import extras, u20
    out = []
    for k, comp in g.comps.items():
        if g.user in comp.clubs and not u20.is_u20(k):
            info = g.w.comps.get(k)
            extra = getattr(comp, "kind", None) == "extra"
            youth = extras.user_u20(g, k)
            out.append({"id": k, "name": getattr(info, "name", None) or getattr(comp, "name", k),
                        "on": k in state(g)["comps"] and not youth, "extra": extra, "u20": youth})
    return out


def status(g) -> dict:
    s = state(g)
    f = next_fixture(g)
    comps = {c["id"]: c["name"] for c in competitions(g)}
    nxt = {"date": f.date.isoformat(), "comp": comps.get(f.comp, "Friendly" if f.comp is None else f.comp),
           "second": plays(g, f)} if f else None
    return {"second_next": s["next"], "second_comps": competitions(g), "second_active": bool(s.get("active")),
            "second_set": bool(s.get("lineup")), "next_match": nxt, "u20_next": u20_plays(g, f)}
