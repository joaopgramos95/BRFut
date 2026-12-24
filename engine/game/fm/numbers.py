"""Shirt numbers: the user gives his players any number from 1 to 99 (the Squad page and the player's card); a number a
team-mate wears is swapped with him. Whoever joins a club keeps his number when it is free there, else he gets one.
"""
from __future__ import annotations

from . import positions

LOW, HIGH = 1, 99
USUAL = {"GK": (1, 12), "DF": (2, 3, 4, 5, 6), "MF": (8, 5, 10, 6, 7, 11), "FW": (9, 10, 11, 7)}   # tried first, by line


def wearers(g, club_id: str) -> dict:
    """number -> player, of a club's squad."""
    out = {}
    for pid in g.w.clubs[club_id].player_ids:
        p = g.w.players.get(pid)
        if p is not None and p.number:
            out.setdefault(p.number, p)
    return out


def free(taken, p) -> int | None:
    for n in (*USUAL.get(positions.LINE.get(positions.detail(p)), ()), *range(13, HIGH + 1), *range(LOW, 13)):
        if n not in taken:
            return n
    return None


def on_join(g, club_id: str, p):
    """He has just joined the club: his number stays his only when nobody there wears it."""
    c = g.w.clubs.get(club_id)
    if c is None:
        return
    taken = {q.number for x in c.player_ids if x != p.id and (q := g.w.players.get(x)) is not None and q.number}
    if not p.number or p.number in taken:
        p.number = free(taken, p)


def ensure(g):
    """Once per game: nobody without a number and no two team-mates with the same (the better player keeps it)."""
    if getattr(g, "numbers_v", 0) >= 1:
        return
    g.numbers_v = 1
    for c in g.w.clubs.values():
        taken, left = set(), []
        for p in sorted((g.w.players[x] for x in c.player_ids if x in g.w.players), key=lambda p: -p.rating):
            if p.number and p.number not in taken:
                taken.add(p.number)
            else:
                left.append(p)
        for p in left:
            p.number = free(taken, p)
            taken.add(p.number)


def json(g) -> dict:
    return {"taken": {n: {"id": p.id, "name": p.name} for n, p in wearers(g, g.user).items()}}


def choose(g, pid: str, number) -> dict:
    p = g.w.players.get(pid)
    if p is None or p.club_id != g.user:
        return {"ok": False, "msg": "Not one of your players."}
    if getattr(g, "live", None):
        return {"ok": False, "msg": "Not during a match."}
    try:
        n = int(number)
    except (TypeError, ValueError):
        n = 0
    if not LOW <= n <= HIGH:
        return {"ok": False, "msg": "Shirt number must be between 1 and 99."}
    if n == p.number:
        return {"ok": True, "number": n, "msg": ""}
    worn = wearers(g, g.user)
    other, old = worn.get(n), p.number
    p.number = n
    if other is None:
        return {"ok": True, "number": n, "msg": f"{p.name} now wears number {n}."}
    taken = {q.number for x in g.w.clubs[g.user].player_ids if x != other.id and (q := g.w.players.get(x)) is not None}
    other.number = old if old and old not in taken else free(taken, other)
    return {"ok": True, "number": n, "msg": f"{p.name} now wears number {n} and {other.name} number {other.number}."}
