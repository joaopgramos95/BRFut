"""Whole leagues added to the world after a career began.

On 2026-12-21 thirteen leagues became whole leagues (data/scope/leagues.json, mode "fill"): Austria, Denmark,
Poland, Norway, Sweden, South Korea, Romania, Greece, Czechia, Croatia, Ukraine, Morocco and Ecuador. Before,
most were "pools" of a few top clubs, with no league of their own; Romania was absent.

On 2026-12-25 fifteen more followed (scripts/add_leagues.py): the second divisions of Chile, Colombia, the
Netherlands and Turkey, the third of Italy and France, the sixth of England (National League North and South), the
third and fourth of Portugal, and the top flights of Serbia, Hungary, Finland and Qatar (pools before), Israel and
the United Arab Emirates.

On 2026-12-27 (scripts/add_leagues.py, scripts/add_states.py): Iceland's two divisions, the Faroe Islands, Greenland and
Madagascar, and the state divisions Brazil lacked: the third of Minas Gerais and Rio Grande do Sul, the fourth of Rio, the
fifth of São Paulo, and the second of eleven more states.

Once per version and save (migrate, called by Game.load):
  * the clubs the save lacks are read from the ledger (world.load) and added with their squads as the data has
    them (the squads and ages of the data, as in a new game); a player who is already in the save (the same
    Sofascore id, or the same name and an age that fits) is not created twice;
  * the clubs already in the save keep everything (squads, history, fans, manager);
  * each new club gets what a new game gives it: a manager, its fan base (fans.ensure, later in Game.load), its
    real sponsors and kit maker, an academy, contracts and wages at its league's prices, a seeded history;
  * the competitions stop being pools: from the next draw (1 July for the European ones, 1 January for Morocco,
    South Korea and Ecuador) they are leagues, with their cups and continental places. The season under way is
    not touched, and clubs go up and down between an old division and a new one from the first season both play.
"""
from __future__ import annotations

import json
import random
import unicodedata

VERSION = 3


NEW_STATES = ["BRA-AC-2", "BRA-AP-2", "BRA-DF-2", "BRA-ES-2", "BRA-MA-2", "BRA-MS-2", "BRA-PB-2", "BRA-PI-2", "BRA-RN-2", "BRA-SE-2",
              "BRA-TO-2", "BRA-MG-3", "BRA-RS-3", "BRA-RJ-4", "BRA-SP-5"]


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
    # a pool of a few clubs, by its kind or (saves in which only the kind had changed) by its size: a league has ten or more
    pools = [lid for lid in leagues if lid in g.w.comps and (g.w.comps[lid].kind == "pool" or len(g.members.get(lid, ())) < 8)
             and lid != "GRL-1"]
    need = pools + [lid for lid in leagues if lid not in g.w.comps] + [lid for lid in NEW_STATES if lid not in g.w.comps]
    from . import women
    if not need or women.women(g) or not {"BRA-A", "BRA-SP-4", "BRA-RJ-3"} <= set(g.w.comps):
        g.newleagues_version = VERSION          # a world built after the change, or not from the real data (tests): nothing to add
        return 0
    from . import world as _world
    fresh = _world.load()
    return add_leagues(g, fresh, need)


def add_leagues(g, fresh, lids) -> int:
    from . import nations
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
            a, b = nations.canonical(p.nationality or ""), nations.canonical(q.nationality or "")
            if a and b and a != b:
                continue                                # a namesake from another country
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
            w._reserve_parents = None              # (fm/reserves.py works its list out again)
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
    from . import academy, coaching, commercial, economy, exposure, managers, transfers
    from .season import DEFAULT_FAMILIARITY
    rng = random.Random(f"newleagues|{g.year}")
    w = g.w
    real = _json.loads(managers.DATA.read_text())["clubs"] if managers.DATA.exists() else {}
    known = {managers._norm(p["name"]) for p in managers.state(g)["people"].values()} if managers.ready(g) else set()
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
        # a manager: the club's real one, unless the save knows him already or he would be too old by now
        if managers.ready(g):
            d = real.get(k)
            born = managers.DATA_YEAR - (d.get("age") or rng.randint(42, 58)) if d else None
            if d and managers._norm(d["name"]) not in known and g.year - born < 68:
                known.add(managers._norm(d["name"]))
                managers._take(g, managers._new(g, d["name"], d.get("nat") or c.country, born, c.reputation - 2 + rng.uniform(-3, 3),
                                                d.get("src", "data")), k, g.date)
                coaching.appointed(g, k, quiet=True)
            else:
                managers.appoint(g, k, g.date, rng, quiet=True)
    from . import renewal
    renewal.open_short(g, keys)          # the smallest clubs, known by few players or none
    transfers.ensure(g)
    economy.refresh_values(g)
