"""Keeping the world's population young enough to last (the academies are the only source of new players).

Three repairs, all deterministic:
  * ages: players loaded without an age (lower-division data with no birth date, about a fifth of the world) get
    one from a realistic spread (centred on 26), so that they age and retire like everyone else;
  * backfill: careers played before the academies existed (2027 to 2035 in the oldest saves) have no players
    under about 23. Once per save, every AI club receives the young players those missing seasons would have
    produced: 3 to 8 aged 17 to 22, more where the squad has thinned (never leaving one below SQUAD_FLOOR); the user's club gets juniors in its
    academy instead (its squad is the user's business);
  * top-up: at each season end an AI club whose squad has fallen below SQUAD_FLOOR first promotes any junior of
    17 or more, then signs young players (18 to 20) until it is back at the floor, so retirements never empty
    a squad. (The academy tryouts also grow with the need: fm/academy.py.)
"""
from __future__ import annotations

import random

from . import academy

SQUAD_FLOOR = 22          # an AI squad below this is topped up at the season end
BACKFILL_TARGET = 26      # the backfill brings a squad towards this size...
BACKFILL_MIN, BACKFILL_MAX = 3, 8   # ...with at least 3 and at most 8 young players per club
LINE_TARGET = {"GK": 3, "DF": 8, "MF": 8, "FW": 5}   # a squad of about 24, line by line


def _age_for(pid: str) -> int:
    """A realistic professional age (mean 26, sd 4.2, 18 to 35), fixed per player."""
    import math
    u1, u2 = max(1e-9, academy._h(pid, "age1")), academy._h(pid, "age2")
    z = math.sqrt(-2 * math.log(u1)) * math.cos(2 * math.pi * u2)
    return int(round(max(18.0, min(35.0, 26.0 + 4.2 * z))))


def assign_ages(players) -> int:
    """Give every active player without an age one; returns how many."""
    from .attributes import headroom
    n = 0
    for p in players:
        if p.age is None and not p.retired:
            p.age = _age_for(p.id)
            if p.potential <= p.rating:
                p.potential = round(p.rating + headroom(p.age) * (0.6 + 0.7 * academy._h(p.id, "pot")), 1)
            n += 1
    return n


def _needed_line(g, c) -> str:
    have = {k: 0 for k in LINE_TARGET}
    for pid in c.player_ids:
        p = g.w.players.get(pid)
        if p and p.position in have:
            have[p.position] += 1
    return max(LINE_TARGET, key=lambda k: (LINE_TARGET[k] - have[k], -list(LINE_TARGET).index(k)))


def _sign_youth(g, c, rng, age: int) -> None:
    """A young player for club c's squad, made like an academy graduate of that age (fm/academy.py)."""
    j = academy.new_junior(g, c, rng, age=age, line=_needed_line(g, c))
    c.academy.append(j)
    academy.promote(g, c.id, j["id"])


def backfill(g) -> int:
    """Once per save: the generations a career without academies never produced."""
    if getattr(g, "youth_backfill", False):
        return 0
    academy.ensure(g)
    young = sum(1 for p in g.w.players.values() if p.club_id and p.age is not None and p.age < 23)
    active = sum(1 for p in g.w.players.values() if p.club_id)
    g.youth_backfill = True
    if active and young / active >= 0.12:           # a world that still has its young players: nothing to do
        return 0
    n = 0
    for c in list(g.w.clubs.values()):
        if not academy._is_club(c.id):
            continue
        rng = random.Random(f"backfill|{c.id}")
        if c.id == g.user:
            room = academy.ACADEMY_MAX["user"] - len(c.academy)
            for k in range(max(0, room)):
                c.academy.append(academy.new_junior(g, c, rng, age=16 + k % 4))
            if room > 0:
                g.news.append(f"{g.date}: {room} young players join your academy.")
            continue
        k = max(BACKFILL_MIN, min(BACKFILL_MAX, BACKFILL_TARGET - len(c.player_ids)), SQUAD_FLOOR - len(c.player_ids))
        for i in range(k):
            _sign_youth(g, c, rng, 17 + (i * 5 + rng.randrange(6)) % 6)
            n += 1
    g.news.append(f"{g.date}: {n} young players have come through the world's academies.")
    return n


def top_up(g) -> int:
    """Season end (after the academy's own promotions): AI squads below the floor are refilled with youth."""
    n = 0
    for c in list(g.w.clubs.values()):
        if not academy._is_club(c.id) or c.id == g.user:
            continue
        for j in sorted((x for x in c.academy if x["age"] >= 17), key=lambda x: -x["rating"]):
            if len(c.player_ids) >= SQUAD_FLOOR:
                break
            academy.promote(g, c.id, j["id"])
            n += 1
        rng = random.Random(f"topup|{g.year}|{c.id}")
        while len(c.player_ids) < SQUAD_FLOOR:
            _sign_youth(g, c, rng, rng.choice([18, 19, 19, 20]))
            n += 1
    return n


OPENING_FLOOR = 18        # a career begins, or a league joins one, with at least this many players a club


def open_short(g, keys=None) -> int:
    """At a career's start (and for the clubs that join a save later: fm/newleagues.py): the smallest clubs, of whose squads the data
    knows little or nothing, call up juniors until they have two goalkeepers and OPENING_FLOOR players. The user's too."""
    import statistics
    league = {}
    for cid, members in g.w.members.items():
        for c in members:
            league.setdefault(c, cid)
    level, n = {}, 0
    for k in (list(g.w.clubs) if keys is None else keys):
        c = g.w.clubs.get(k)
        if c is None or not academy._is_club(k) or getattr(c, "dormant", False) or k not in league:
            continue
        keepers = sum(g.w.players[p].position == "GK" for p in c.player_ids)
        if len(c.player_ids) >= OPENING_FLOOR and keepers:
            continue
        lid = league[k]
        if len(c.player_ids) < 11:                       # a club known by a handful of players: the level of its league
            if lid not in level:
                known = [g.w.clubs[x].reputation for x in g.w.members[lid] if x in g.w.clubs and len(g.w.clubs[x].player_ids) >= 11]
                known = known or [g.w.clubs[x].reputation for x in g.w.members[lid] if x in g.w.clubs and g.w.clubs[x].player_ids]
                level[lid] = statistics.median(known) if known else 35.0
            c.reputation = min(c.reputation, level[lid]) if len(c.player_ids) >= 5 else level[lid]
        rng = random.Random(f"opening|{k}")
        while keepers < 2:
            j = academy.new_junior(g, c, rng, age=rng.choice([18, 19, 20]), line="GK")
            c.academy.append(j)
            academy.promote(g, k, j["id"])
            keepers, n = keepers + 1, n + 1
        while len(c.player_ids) < OPENING_FLOOR:
            _sign_youth(g, c, rng, rng.choice([18, 19, 19, 20]))
            n += 1
    return n


def migrate(g):
    assign_ages(g.w.players.values())
    backfill(g)
