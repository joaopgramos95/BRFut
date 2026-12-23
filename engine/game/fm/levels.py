"""The level of the world's players, kept where a new game starts.

Development (fm/development.py) and new juniors (fm/academy.py) used to push the whole world up year after year: by 2035
the hundredth best player was a 99, against 84 in a new game. excess() says how far the best players stand above the
starting level, and both hold back by it. deflate() repairs a save the old rules inflated, once: every player outside
the user's club goes to the rating that his place in the world's order has in a new game, so the order stays as it is;
the user's own players and juniors keep theirs."""
from __future__ import annotations

import bisect
import math

RANKS = (1, 3, 10, 25, 50, 100, 200, 350, 500, 750, 1000, 1500, 2000, 3000, 4000, 6000, 8000, 12000, 16000)
RATING = (92.0, 90.5, 89.5, 88.0, 86.0, 84.0, 82.0, 81.0, 80.0, 78.0, 77.0, 76.0, 74.2, 73.0, 72.0, 70.0, 69.0, 67.0, 65.0)
POTENTIAL = (95.0, 94.0, 92.0, 90.4, 89.0, 87.3, 85.3, 83.6, 82.3, 81.0, 79.9, 78.2, 77.1, 75.4, 74.2, 72.7, 71.3, 69.4, 67.8)
LEVEL = {False: (1000, 80.3), True: (200, 83.8)}       # women's career?: the mean of the best n in a new game
INFLATED = 2.0                                          # a save this far above it is repaired


def _active(g):
    clubs = g.w.clubs
    return [p for p in g.w.players.values() if p.club_id in clubs and not p.retired and not getattr(p, "frozen", False)]


def excess(g) -> float:
    """Points the best players of the world stand above the level of a new game (0 if they do not)."""
    from .women import women
    n, ref = LEVEL[women(g)]
    top = sorted((p.rating for p in _active(g) if p.club_id != g.user), reverse=True)[:n]
    return max(0.0, sum(top) / len(top) - ref) if len(top) == n else 0.0


def _at(curve, rank: float) -> float:
    if rank >= RANKS[-1]:
        return curve[-1]
    k = max(0, bisect.bisect_right(RANKS, rank) - 1)
    a, b = RANKS[k], RANKS[k + 1]
    t = (math.log(rank) - math.log(a)) / (math.log(b) - math.log(a))
    return curve[k] + t * (curve[k + 1] - curve[k])


def _map(values: list, curve):
    """value -> the value its place has in a new game, never higher, in the same order."""
    vals = sorted(values, reverse=True)
    pts, i = [], 0
    while i < len(vals) and i < RANKS[-1]:
        j = bisect.bisect_right(vals, -vals[i], key=lambda v: -v)
        pts.append((vals[i], min(vals[i], _at(curve, (i + 1 + j) / 2))))
        i = j
    pts.reverse()
    xs = [x for x, _ in pts]

    def f(v):
        if not xs or v <= xs[0]:
            return v
        k = min(bisect.bisect_left(xs, v), len(xs) - 1)
        if xs[k] == v or k == 0:
            return min(v, pts[k][1])
        (x0, y0), (x1, y1) = pts[k - 1], pts[k]
        return min(v, y0 + (y1 - y0) * min(1.0, (v - x0) / (x1 - x0)))
    return f


def deflate(g) -> int:
    from . import economy, ratings
    from .editor import _clear_caches, set_rating
    from .model import weighted_rating
    mine = {p.id for p in g.w.players.values() if g.user and (p.club_id == g.user or (p.loan or {}).get("from") == g.user)}
    others = [p for p in _active(g) if p.id not in mine]
    # many stand at the 99 cap: told apart by what their attributes are worth
    true = lambda p: p.rating if p.rating < 99.0 else 99.0 + max(0.0, weighted_rating(p.position, p.attrs) + p.rating_offset - 99.0) \
        + 0.001 * p.potential - 0.0001 * (p.age or 26) + 1e-9 * (sum(p.attrs.values()))
    f, fp = _map([true(p) for p in others], RATING), _map([p.potential for p in others], POTENTIAL)
    clubs = {c.id: c for c in g.w.clubs.values()}
    was = {c: _top16(g, x) for c, x in clubs.items()}
    n = 0
    for p in g.w.players.values():
        if p.id in mine or p.retired or getattr(p, "frozen", False):
            continue
        old, new, pot = p.rating, round(f(true(p)), 1), fp(p.potential)
        if new < old:
            wage = economy.market_wage(g, p) if p.club_id in clubs and p.wage else 0.0
            set_rating(p, new)
            if wage:
                p.wage = max(ratings.WAGE_FLOOR, round(p.wage * min(1.0, economy.market_wage(g, p) / wage), -2))
            n += 1
        p.potential = round(max(p.rating, pot), 1)
    for cid, c in clubs.items():
        c.reputation = _top16(g, c)
        drop = was[cid] - c.reputation
        if cid == g.user or drop <= 0:
            continue
        for j in getattr(c, "academy", None) or ():             # their juniors come down with the club
            j["potential"] = round(max(42.0, min(fp(j["potential"]), j["potential"] - drop)), 1)
            j["rating"] = round(max(25.0, min(j["rating"], j["potential"] - 2.0, max(j["rating"] - drop, 25.0))), 2)
    _clear_caches()
    economy.refresh_values(g)
    return n


def _top16(g, c) -> float:
    top = sorted((g.w.players[p].rating for p in c.player_ids if p in g.w.players), reverse=True)[:16]
    return sum(top) / len(top) if top else 35.0


def migrate(g):
    """Once per save, outside a live match."""
    from .women import women
    if getattr(g, "levels_v", 0) >= 1:
        return
    g.levels_v = 1
    if not women(g) and excess(g) > INFLATED:
        deflate(g)
