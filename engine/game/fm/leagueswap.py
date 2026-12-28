"""Clubs that change leagues before a career starts (New game > Optional items > Clubs in other leagues).

Two clubs trade places, so every league keeps its size. Each swap is [club, its competition, other club, its competition], the
competitions being the ones they were picked from:

  * two countries: each takes all the places of the other (Flamengo for Arsenal: the Premier League for one, the
    Brasileirão and the Campeonato Carioca for the other);
  * one country, a national league on either side: the national leagues only; in Brazil both stay in their state
    championships, and a club that has only its state championship takes the other's national place;
  * two state championships: those only.

A club keeps its country, city, players and money; it only plays somewhere else. The swaps are made on the fresh world, before
anything else changes it (server /api/new), and promotion and relegation go on from there."""
from __future__ import annotations

KINDS = ("league", "state")


def _places(w, a: str, ca: str, b: str, cb: str) -> list:
    """The competitions in which a and b trade places."""
    ia, ib = w.comps[ca], w.comps[cb]
    if ia.country != ib.country:
        return [k for k in w.members if w.comps[k].kind in KINDS]
    kind = "league" if "league" in (ia.kind, ib.kind) else "state"
    return [k for k in w.members if w.comps[k].kind == kind and w.comps[k].country == ia.country]


def _trouble(w, members: dict, clubs) -> str:
    """Why these clubs cannot be where they are now: a reserve side in a top division, beside its first team, or above it."""
    from . import reserves
    parents = reserves.parents(w)

    def at(c):
        ks = [k for k, v in members.items() if c in v and w.comps[k].kind == "league"]
        return min(ks, key=lambda k: w.comps[k].tier or 99, default=None)
    for r, p in parents.items():
        if r not in clubs and p not in clubs:
            continue
        kr, kp = at(r), at(p)
        if kr is None:
            continue
        name = w.clubs[r].name
        if reserves.top_flight(w, kr):
            return f"{name} is a reserve side: it cannot play in a top division."
        if kp is not None and w.comps[kr].country == w.comps[kp].country and (w.comps[kr].tier or 99) <= (w.comps[kp].tier or 99):
            return f"{name} is a reserve side: it must play below {w.clubs[p].name}."
    return ""


def check(w, members: dict, swap) -> str:
    """What is wrong with a swap ("" when nothing is), with the clubs where `members` has them."""
    try:
        a, ca, b, cb = swap
    except (TypeError, ValueError):
        return "Pick two clubs."
    if a not in w.clubs or b not in w.clubs or a == b:
        return "Pick two clubs."
    if any(c not in w.comps or w.comps[c].kind not in KINDS or c not in members for c in (ca, cb)):
        return "Pick two clubs."
    if a not in members[ca] or b not in members[cb]:
        return "One of the clubs is no longer in that league."
    if ca == cb:
        return "The two clubs already play in the same league."
    new = _swapped(w, members, swap)
    return _trouble(w, new, {a, b})


def _swapped(w, members: dict, swap) -> dict:
    a, ca, b, cb = swap
    trade = {a: b, b: a}
    out = dict(members)
    for k in _places(w, a, ca, b, cb):
        if a in members[k] or b in members[k]:
            out[k] = [trade.get(c, c) for c in members[k]]
    return out


def after(w, swaps) -> tuple:
    """(the members of every competition after the swaps, the swaps that could be made, the first problem or "").
    The world itself is not touched."""
    members, done, problem = dict(w.members), [], ""
    for s in swaps or []:
        no = check(w, members, s)
        if no:
            problem = problem or no
            continue
        members = _swapped(w, members, s)
        done.append(list(s))
    return members, done, problem


def apply(w, swaps) -> set:
    """Make the swaps on a fresh world. Returns the clubs that changed places."""
    members, done, _ = after(w, swaps)
    for k, v in members.items():
        w.members[k] = list(v)
    return {c for a, _, b, _ in done for c in (a, b)}


def page(w, swaps) -> dict:
    """For the New game screen: the swaps that hold, with the names, and why the last one cannot be made."""
    members, done, problem = after(w, swaps)
    side = lambda c, k: {"id": c, "name": w.clubs[c].name, "badge": f"/img/badge?club={c}" if w.clubs[c].badge else None,
                         "comp": w.comps[k].name}
    return {"swaps": done, "error": problem,
            "rows": [{"a": side(a, cb), "b": side(b, ca)} for a, ca, b, cb in done]}       # each with the league it goes to


def find(w, members: dict, clubs) -> list:
    """The clubs found by name, each with the competition it is listed under (its national league, or its state's)."""
    out = []
    for c in clubs:
        ks = [k for k, v in members.items() if c.id in v and w.comps[k].kind in KINDS]
        if ks:
            k = min(ks, key=lambda k: (w.comps[k].kind != "league", w.comps[k].tier or 99))
            out.append({"id": c.id, "name": c.name, "comp": k, "comp_name": w.comps[k].name, "country": w.comps[k].country,
                        "badge": f"/img/badge?club={c.id}" if c.badge else None})
    return out
