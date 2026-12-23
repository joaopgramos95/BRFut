"""Brazil below the Série A: the model ratings sat too close to the top (state-league squads around 55-58).
Players rated by the model (not by EA or eFootball) at Brazilian clubs move down by their club's national level,
so a Tocantinense or a Carioca third-division squad sits around 39-43 and the ladder A > B > C > D > state-only
is clear. Applied when a world is built (new games) and once to older saves."""
from __future__ import annotations

NATIONAL = ("BRA-A", "BRA-B", "BRA-C", "BRA-D")
OFFSET = {"BRA-A": 0.0, "BRA-B": -2.0, "BRA-C": -6.0, "BRA-D": -9.0}
STATE_ONLY = -14.0
FLOOR = 30.0


def club_offset(members: dict, club) -> float:
    if club.country != "Brazil":
        return 0.0
    for cid in NATIONAL:
        if club.id in members.get(cid, ()):
            return OFFSET[cid]
    return STATE_ONLY


def apply(w, members: dict) -> int:
    from .editor import set_rating
    n = 0
    for c in w.clubs.values():
        d = club_offset(members, c)
        if not d:
            continue
        for pid in c.player_ids:
            p = w.players[pid]
            if p.rating_source in ("model", "provisional"):
                set_rating(p, max(FLOOR, p.rating + d))
                n += 1
        top = sorted((w.players[p].rating for p in c.player_ids), reverse=True)[:16]
        c.reputation = sum(top) / len(top) if top else 35.0
    return n


def migrate(g):
    """Older saves: rescale once with this season's divisions, then wages follow the new ratings."""
    if getattr(g, "br_rescaled", False):
        return
    from . import ratings
    old = {pid: p.rating for pid, p in g.w.players.items()}
    apply(g.w, g.members)
    for pid, p in g.w.players.items():
        if not p.wage:
            continue
        before = max(ratings.WAGE_FLOOR_OLD, ratings.wage_from_rating(old[pid]))
        if p.rating != old[pid] or p.wage <= ratings.WAGE_FLOOR_OLD:
            p.wage = round(max(ratings.WAGE_FLOOR, p.wage * ratings.wage_from_rating(p.rating) / before), -2)
    g.br_rescaled = True


def migrate_all(g):
    migrate(g)
    from .commercial import migrate_small_club_deals
    migrate_small_club_deals(g)
