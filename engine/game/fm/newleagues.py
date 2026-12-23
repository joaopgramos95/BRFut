"""Whole leagues added to the world after a career began.

On 2026-12-21 thirteen leagues became whole leagues (data/scope/leagues.json, mode "fill"): Austria, Denmark,
Poland, Norway, Sweden, South Korea, Romania, Greece, Czechia, Croatia, Ukraine, Morocco and Ecuador. Before,
most were "pools" of a few top clubs, with no league of their own; Romania was absent.

Once per save (migrate, called by Game.load):
  * the clubs the save lacks are read from the ledger (world.load) and added with their squads as the data has
    them (the squads and ages of the data, as in a new game); a player who is already in the save (the same
    Sofascore id, or the same name and an age that fits) is not created twice;
  * the clubs already in the save keep everything (squads, history, fans, manager);
  * each new club gets what a new game gives it: a manager, its fan base (fans.ensure, later in Game.load), its
    real sponsors and kit maker, an academy, contracts and wages at its league's prices, a seeded history;
  * the competitions stop being pools: from the next draw (1 July for the European ones, 1 January for Morocco,
    South Korea and Ecuador) they are leagues, with their cups and continental places. The season under way is
    not touched.
"""
from __future__ import annotations

import json
import random
import unicodedata

VERSION = 1


def _norm(s: str) -> str:
    return " ".join(unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().split())


def fill_leagues() -> dict:
    from .world import SCOPE
    return {l["id"]: l for l in json.load(open(SCOPE / "leagues.json"))["leagues"] if l.get("mode") == "fill"}


def migrate(g) -> int:
    """Returns the number of clubs added."""
    if getattr(g, "newleagues_version", 0) >= VERSION or not getattr(g, "w", None):
        return 0
    leagues = fill_leagues()
    pools = [lid for lid in leagues if lid in g.w.comps and g.w.comps[lid].kind == "pool"]
    need = pools + [lid for lid in leagues if lid not in g.w.comps]
    if not pools:              # a world built after the change, or not from the real data (tests): nothing to add
        g.newleagues_version = VERSION
        return 0
    from . import world as _world
    fresh = _world.load()
    return add_leagues(g, fresh, need)


def add_leagues(g, fresh, lids) -> int:
    from .season import FIRST_YEAR
    w = g.w
    shift = max(0, g.year - FIRST_YEAR)          # years the save's players have aged since the data
    by_face = {p.face_id: p for p in w.players.values() if getattr(p, "face_id", None)}
    by_name: dict[str, list] = {}
    for p in w.players.values():
        by_name.setdefault(_norm(p.name), []).append(p)

    def already(p) -> bool:
        if getattr(p, "face_id", None) and p.face_id in by_face:
            return True
        for q in by_name.get(_norm(p.name), []):
            if p.age is None or q.age is None or abs(q.age - (p.age + shift)) <= 1:
                return True
        return False

    added, dropped = [], 0
    for lid in lids:
        info = fresh.comps.get(lid)
        if info is None:
            continue
        for key in fresh.members.get(lid, []):
            if key in w.clubs:
                continue
            c = fresh.clubs[key]
            keep = []
            for pid in c.player_ids:
                p = fresh.players[pid]
                if pid in w.players or already(p):
                    dropped += 1
                    continue
                w.players[pid] = p
                keep.append(pid)
            c.player_ids = keep
            w.clubs[key] = c
            added.append(key)
        old = [k for k in w.members.get(lid, []) if k in w.clubs]
        members = list(dict.fromkeys([k for k in fresh.members[lid] if k in w.clubs] + old))
        w.members[lid] = members
        g.members[lid] = list(members)
        w.comps[lid] = info

    if added:
        _set_up(g, added)
    g.newleagues_version = VERSION
    names = ", ".join(w.comps[l].name for l in lids if l in w.comps)
    g.news.append(f"New leagues in the world from their next season: {names} ({len(added)} clubs join).")
    print(f"newleagues: {len(added)} clubs added for {len(lids)} leagues; {dropped} players already in the save")
    return len(added)


def _set_up(g, keys):
    """What a new game gives each club (Game.__init__ / start_season(first=True)), for the clubs just added."""
    import json as _json
    from . import academy, commercial, economy, exposure, managers, transfers
    from .season import DEFAULT_FAMILIARITY
    rng = random.Random(f"newleagues|{g.year}")
    w = g.w
    views = {}
    if exposure.PAGEVIEWS.exists():
        with open(exposure.PAGEVIEWS) as fh:
            views = _json.load(fh)
    for k in keys:
        c = w.clubs[k]
        # exposure: five seasons of history from today's level and fame, player records (exposure.initialise)
        lvl = exposure.season_level(g, k) or exposure.league_prestige(
            next((l for l, m in w.members.items() if k in m), ""), None) or 30.0
        g.levels[k] = lvl
        fame = exposure.fame_from_views((views.get(k) or {}).get("views"))
        h0 = lvl if fame is None else 0.6 * lvl + 0.4 * fame
        c.exposure_history = [{"year": g.year - j, "level": lvl, "score": h0}
                              for j in range(exposure.HISTORY_SEASONS, 0, -1)]
        g.history_value[k] = h0
        squad = sorted((w.players[p] for p in c.player_ids), key=lambda p: -p.rating)
        for rank, p in enumerate(squad):
            share = 1.0 if rank < 14 else 0.4 if rank < 22 else 0.1
            perf = max(0.0, min(100.0, 2.5 * (p.rating - 50)))
            first_pro = (p.age or 26) - 17
            p.record = [{"year": g.year - j, "club": k, "club_exposure": h0, "share": share, "perf": perf,
                         "titles": 0.0} for j in range(exposure.RENOWN_SEASONS, 0, -1) if j <= first_pro]
            p.renown = exposure.renown_of(p, g.year)
        exposure.recompute(g, c)
        c.familiarity.setdefault(g.tactic(k).style, DEFAULT_FAMILIARITY)
        # sponsors and kit maker
        commercial.real_deals(g.market, c, g.year, g.division_factor(k), g.rng, g.uid)
        commercial.ai_fill(g.market, c, g.year, g.division_factor(k), g.rng, g.uid)
        # academy
        if getattr(g, "academy_ready", False) and not getattr(c, "academy", None):
            c.academy = [academy.new_junior(g, c, rng, age=rng.choice([15, 16, 16, 17, 17, 18, 19]))
                         for _ in range(3)]
        # contracts and wages at the league's prices
        for pid in c.player_ids:
            p = w.players[pid]
            p.wage = economy.market_wage(g, p)
        # a manager
        if managers.ready(g):
            managers.appoint(g, k, g.date, rng, quiet=True)
    transfers.ensure(g)
    economy.refresh_values(g)
