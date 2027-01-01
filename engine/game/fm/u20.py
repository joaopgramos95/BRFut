"""U20 sides: every club fields an under-20 team from its academy juniors and its professionals under 20.

Squads. A club's U20 pool is its academy (fm/academy.py) plus the players of its professional squad who are not
yet 20. Juniors are records on the club, not players of the world: for a match each one is turned into a Player
(built from his rating, line and position by the attribute estimator, and cached); his energy and injuries live
on the junior record. Professionals who play for the U20 side spend energy, gain match sharpness and can be
injured like in any match, so a U20 match the day before a professional one costs the first team. A
professional never plays a U20 match on a day he played for the first team, or when he is tired (energy under 70).
Who of the professionals the U20 side may use: the user decides (never / only those outside the first team's
regulars / anyone); AI clubs use the ones outside their 14 best.

Competitions (built each season from the professional ones, with their trophies; Copa São Paulo is not here):
  * a national U20 league per country with a top division in the game: its clubs (and the user's club, wherever
    it plays in that country); up to 12 clubs a double round robin, else a single round robin and a knockout
    of the best 8 (two legs, as in the Brasileirão Sub-20);
  * the U20 state championships of the Brazilian states' first divisions (round robin, then semi-finals and a
    final of two legs);
  * a national U20 cup per country that has a cup: 16 (or 8) clubs of its U20 league, single matches;
  * continental U20 cups mirroring the top continental cups (UEFA Youth League, Libertadores Sub-20, ...): the
    best clubs of the previous season's U20 leagues of the region, champions first; groups, then knockout;
  * the U20 Intercontinental Cup: the Libertadores Sub-20 champion against the UEFA Youth League champion;
  * the Copa São Paulo de Futebol Júnior (the "Copinha"), in January: 128 Brazilian clubs (Séries A-C, the best
    two of every state championship, more from São Paulo, then the strongest), 32 groups of four, the best two
    into a single-match knockout, the final on 25 January, the city's anniversary, at the Pacaembu.
Each U20 competition keeps the id of the professional one it mirrors (`parent`), whose trophy it lifts; the
Copinha has its own (COPINHA).

Matches. A U20 match of the user's club is played by the match engine: live by the user (when he chooses to
manage the U20 matches; the next-match button then stops on them, except on days his first team plays) or by
the U20 coach. Matches between two AI clubs are decided quickly from the two sides' strength (Poisson goals with
scorers), which keeps a season of some 6,000 U20 matches cheap.

Development. U20 matches feed development as first-team matches do. A junior's monthly growth (fm/academy.monthly)
depends on his U20 minutes and form that month, like a professional's (fm/development.monthly): one who does not
play grows at 0.6 of the base pace, a regular at 1.4, times his form (1 + 1.5 x (average rating - 6.4), within
0.6..1.6), and a regular in great form may grow past his potential, which follows him. At the end of the season
his potential is revised from his U20 season (potential_verdict). A professional's U20 minutes and ratings count
for his monthly growth too, at 60% of the minutes.

Goals. U20 football is open: matches average 4.6 goals (GOAL_MULT on the engine's expected goals, QUICK_BASE for
quick results).
"""
from __future__ import annotations

import math
import random
import re
from datetime import date, timedelta

from . import energy, intl, sharpness
from .competition import Competition, Fixture, KnockoutStage, RoundRobinStage, chunk_groups
from .engine import Match

PREFIX = "U20-"
MAX_AGE = 19                     # eligible while under 20
PRO_MIN_ENERGY = 70.0
AI_REGULARS = 14                 # AI clubs keep their 14 best professionals out of the U20 side
POLICIES = ("never", "fringe", "any")
AI_ACADEMY_TARGET = 20           # juniors per AI academy (enough, with the under-20 pros, for a U20 side)
USER_ACADEMY_START = 18          # the user's academy is topped up to this once, when U20 football begins
QUICK_BASE = 2.14                # goals a side scores against an equal side (quick results; 4.6 a match)
QUICK_SLOPE = 0.06               # per rating point of difference
GOAL_MULT = 1.19                 # U20 football is open: the engine's expected goals times this (4.6 goals a match)
U20_MEDIAN = 6.4                 # the median U20 match rating (development: form above or below it)
PRO_U20_MINUTES = 0.6            # a first-team player's U20 minutes count this much for his development
U20_CROWD = 0.25                 # a U20 ground is a quarter full: a small home advantage

# windows ((month, day) from, (month, day) to, primary weekdays, secondary weekdays); Monday is 0
W_STATE = ((3, 1), (7, 31), {2}, {3})
W_LEAGUE = ((4, 1), (11, 22), {5}, {6})
W_CUP = ((5, 1), (10, 31), {1}, {0})
W_CONT = ((2, 10), (5, 31), {3}, {4})
W_INTER = ((9, 1), (9, 30), {2}, {3})

SUB20 = {"Brazil", "Portugal", "Argentina", "Uruguay", "Paraguay", "Chile", "Peru", "Bolivia", "Colombia",
         "Venezuela", "Ecuador", "Mexico", "Spain"}
NAMES = {"BRA-A": "Brasileirão Sub-20", "ENG-1": "Premier League 2", "ITA-1": "Campionato Primavera 1",
         "ESP-1": "LaLiga Sub-20", "GER-1": "A-Junioren-Bundesliga", "FRA-1": "Championnat National U19",
         "CUP-Brazil": "Copa do Brasil Sub-20", "CUP-England": "FA Youth Cup", "CUP-Spain": "Copa del Rey Juvenil",
         "CUP-Germany": "DFB-Junioren-Pokal", "CUP-France": "Coupe Gambardella", "CUP-Italy": "Coppa Italia Primavera",
         "CHAMPIONS": "UEFA Youth League", "LIBERTADORES": "Copa Libertadores Sub-20",
         "CONCACAF": "CONCACAF U20 Champions Cup", "AFC": "AFC U20 Champions League", "CAF": "CAF U20 Champions League",
         "INTERCONTINENTAL": "U20 Intercontinental Cup"}
COPINHA = "COPINHA"
COPINHA_DAYS = ((1, 3), (1, 5), (1, 7), (1, 10), (1, 13), (1, 16), (1, 19), (1, 22), (1, 25))   # groups x3, 64 ... final
COPINHA_SP = 32                  # São Paulo's own clubs: up to a quarter of the field
CONTINENTAL = {"LIBERTADORES": (16, 1), "CHAMPIONS": (32, 2), "CONCACAF": (8, 1), "AFC": (8, 1), "CAF": (8, 1)}
STATE_FIRST = re.compile(r"^BRA-[A-Z]{2}-1$")


# ---------------------------------------------------------------------------------------------- state
def state(g) -> dict:
    s = getattr(g, "u20", None)
    if s is None:
        s = g.u20 = {}
    for k, v in (("year", None), ("comps", {}), ("parent", {}), ("manage", False), ("use_pros", "fringe"),
                 ("lineup", None), ("tactic", {}), ("takers", {}), ("stats", {}), ("susp", {}), ("archive", {}),
                 ("honours", []), ("prev", {}), ("coach", None), ("coach_club", None)):
        if k not in s:
            s[k] = v if not isinstance(v, (dict, list)) else type(v)()
    return s


def ensure(g):
    """U20 football for older saves and new games: bigger academies, a U20 coach, this season's competitions."""
    s = state(g)
    if not s.get("topped"):
        from . import academy
        academy.ensure(g)
        rng = random.Random(f"u20-topup|{g.year}")
        ages = [19, 18, 18, 17, 17, 16, 16, 15]
        for c in g.w.clubs.values():
            if not academy._is_club(c.id):
                continue
            want = USER_ACADEMY_START if c.id == g.user else AI_ACADEMY_TARGET
            while len(c.academy) < want:
                c.academy.append(academy.new_junior(g, c, rng, age=rng.choice(ages)))
        s["topped"] = True
        if g.user:
            from . import messages
            messages.note(g, "academy", "the club now fields a U20 side: the academy has room for 30 juniors and "
                          "takes part in this season's U20 competitions (U20 tab).", subject="U20 football begins")
    coach(g)
    if s.get("year") != g.year and getattr(g, "comps", None):
        build(g, mid_season=g.date > date(g.year, 1, 1))


def coach(g) -> str:
    """The U20 coach of the user's club (a name, so that delegating has a face)."""
    s = state(g)
    if g.user and (s.get("coach_club") != g.user or not s.get("coach")):
        from . import academy
        c = g.w.clubs[g.user]
        rng = random.Random(f"u20-coach|{g.user}|{g.year}")
        s["coach"] = academy.junior_name(g, academy._nation_of(g, c), rng)
        s["coach_club"] = g.user
    return s.get("coach") or ""


def is_u20(cid) -> bool:
    return isinstance(cid, str) and cid.startswith(PREFIX)


def comps(g) -> dict:
    return state(g)["comps"]


def comp_any(g, cid: str, year=None):
    """A U20 competition of this season or of an archived one."""
    s = state(g)
    if year and int(year) != g.year:
        return s["archive"].get(int(year), {}).get("comps", {}).get(cid)
    return s["comps"].get(cid)


def parent_of(g, cid: str, year=None) -> str:
    s = state(g)
    if year and int(year) != g.year:
        return s["archive"].get(int(year), {}).get("parent", {}).get(cid, "")
    return s["parent"].get(cid, "")


def comp_name(g, cid: str) -> str:
    c = comps(g).get(cid)
    return c.name if c else cid


def suffix(country: str) -> str:
    return "Sub-20" if country in SUB20 else "U20"


# ---------------------------------------------------------------------------------------------- building
def _window(g, w, mid_season: bool):
    (sm, sd), (em, ed), pri, sec = w
    start, end = date(g.year, sm, sd), date(g.year, em, ed)
    if mid_season:
        start = max(start, g.date + timedelta(1))
    return start, end, pri, sec


def _dated(g, comp: Competition, w, mid_season: bool) -> bool:
    from .structure import pick_dates
    start, end, pri, sec = _window(g, w, mid_season)
    n = sum(comp.slots())
    if n == 0 or (end - start).days + 1 < n:
        return False
    comp.assign_dates(pick_dates(g.year, n, ((start.month, start.day), (end.month, end.day), pri, sec)))
    return True


def _ko(name: str, n: int, legs: int, final_legs: int, hosted: bool = True) -> KnockoutStage:
    k = KnockoutStage(name, n, legs, final_legs)
    k.hosted_final = hosted
    return k


def _league(cid, name, country, clubs) -> Competition:
    if len(clubs) <= 12:
        stages = [RoundRobinStage("League", [list(clubs)], 2)]
    else:
        stages = [RoundRobinStage("First stage", [list(clubs)], 1, advance=8), _ko("Knockout", 8, 2, 2)]
    return Competition(cid, name, country, list(clubs), stages, "league")


def _state_champ(cid, name, country, clubs) -> Competition:
    if len(clubs) < 6:
        stages = [RoundRobinStage("League", [list(clubs)], 2)]
    else:
        stages = [RoundRobinStage("First stage", [list(clubs)], 1, advance=4), _ko("Knockout", 4, 2, 2)]
    return Competition(cid, name, country, list(clubs), stages, "state")


def _seeded(g, clubs):
    return sorted(clubs, key=lambda c: -strength_hint(g, c))


def strength_hint(g, cid) -> float:
    c = g.w.clubs.get(cid)
    acad = sorted((j["rating"] for j in getattr(c, "academy", None) or ()), reverse=True)[:14] if c else []
    return sum(acad) / len(acad) if acad else 40.0


def build(g, mid_season: bool = False):
    """This season's U20 competitions, from the professional ones (g.comps)."""
    s = state(g)
    rng = random.Random(f"u20-build|{g.year}")
    out, parent = {}, {}
    user_c = g.w.clubs.get(g.user) if g.user else None

    def add(comp, par, w):
        if len(comp.clubs) >= 2 and _dated(g, comp, w, mid_season):
            out[comp.id] = comp
            parent[comp.id] = par

    leagues = {}                       # country -> U20 league id
    for cid, comp in g.comps.items():
        info = g.w.comps.get(cid)
        if comp.kind != "league" or not info or info.tier != 1 or comp.country in leagues:
            continue
        clubs = [c for c in comp.clubs if c in g.w.clubs]
        if user_c and user_c.country == comp.country and user_c.id not in clubs:
            clubs.append(user_c.id)
        name = NAMES.get(cid) or f"{comp.name} {suffix(comp.country)}"
        add(_league(PREFIX + cid, name, comp.country, _seeded(g, clubs)), cid, W_LEAGUE)
        if PREFIX + cid in out:
            leagues[comp.country] = PREFIX + cid
    for cid, comp in g.comps.items():
        if comp.kind != "state" or not STATE_FIRST.match(cid):
            continue
        clubs = [c for c in comp.clubs if c in g.w.clubs]
        st = cid.split("-")[1]
        if user_c and user_c.country == "Brazil" and (user_c.state or "") == st and user_c.id not in clubs:
            clubs.append(user_c.id)
        name = re.sub(r"\s+Série A1$", "", comp.name) + " Sub-20"
        add(_state_champ(PREFIX + cid, name, comp.country, _seeded(g, clubs)), cid, W_STATE)
    cop = _copinha(g, rng, mid_season)
    if cop is not None:
        out[cop.id] = cop
        parent[cop.id] = COPINHA
    for country, lid in leagues.items():
        cups = [c for c in g.comps.values() if c.kind == "cup" and c.country == country and len(c.clubs) >= 8]
        if not cups:
            continue
        main = max(cups, key=lambda c: len(c.clubs))
        pool = _seeded(g, out[lid].clubs)
        n = 16 if len(pool) >= 16 else 8 if len(pool) >= 8 else 0
        if not n:
            continue
        field_ = pool[:n]
        if user_c and user_c.id in pool and user_c.id not in field_:
            field_[-1] = user_c.id
        name = NAMES.get(f"CUP-{country}") or f"{main.name} {suffix(country)}"
        comp = Competition(PREFIX + "CUP-" + main.id, name, country, field_, [_ko("Cup", n, 1, 1)], "cup")
        add(comp, main.id, W_CUP)
    from . import structure
    from .women import women
    for cup_id, (size, legs) in ({} if women(g) else CONTINENTAL).items():
        spec = structure.CONTINENTAL.get(cup_id)
        if not spec:
            continue
        clubs = _continental_field(g, spec, size, leagues, out)
        if len(clubs) < 4:
            continue
        clubs = clubs[:len(clubs) - len(clubs) % 4]
        groups = chunk_groups(_seeded(g, clubs), 4, rng)
        n_ko = 2 * len(groups)
        stages = [RoundRobinStage("Group stage", groups, legs, advance=2), _ko("Knockout", n_ko, 1, 1, hosted=False)]
        comp = Competition(PREFIX + cup_id, NAMES.get(cup_id) or f"{spec['name']} U20", spec["region"], clubs,
                           stages, "continental")
        add(comp, cup_id, W_CONT)
    if PREFIX + "LIBERTADORES" in out and PREFIX + "CHAMPIONS" in out:
        comp = Competition(PREFIX + "INTERCONTINENTAL", NAMES["INTERCONTINENTAL"], "FIFA", [],
                           [_ko("Final", 2, 1, 1, hosted=False)], "continental")
        start, end, pri, sec = _window(g, W_INTER, mid_season)
        from .structure import pick_dates
        comp.dates = [pick_dates(g.year, 1, ((start.month, start.day), (end.month, end.day), pri, sec))]
        out[comp.id] = comp
        parent[comp.id] = "INTERCONTINENTAL"
    from . import regional
    if not women(g) and "BRA-RJ-1" in g.members:
        opg = regional.knockout(g, regional.OPG, regional.rio_field(g, youth=True))
        if opg:
            add(opg, "OPG", ((8, 4), (11, 26), {2}, {3}))
    s["comps"], s["parent"], s["year"] = out, parent, g.year
    if regional.OPG in out:
        regional.space(g)
    s["stats"], s["susp"] = {}, {}
    for c in g.w.clubs.values():
        for j in getattr(c, "academy", None) or ():      # cards in the first team's competitions (fm/extras.py)
            j.pop("bans", None)
            j.pop("cards", None)


def _copinha(g, rng, mid_season: bool):
    """The Copa São Paulo de Futebol Júnior: 128 Brazilian clubs (64 or 32 in a smaller world)."""
    from . import reserves
    days = [date(g.year, m, d) for m, d in COPINHA_DAYS]
    if mid_season and days[0] <= g.date:
        return None
    br = [c for c in g.w.clubs.values() if c.country == "Brazil" and not reserves.is_reserve(g.w, c.id)]
    size = next((n for n in (128, 64, 32) if len(br) >= n), 0)
    if not size:
        return None
    clubs = []

    def take(cid):
        if cid in g.w.clubs and cid not in clubs and len(clubs) < size and not reserves.is_reserve(g.w, cid):
            clubs.append(cid)
    if g.user and g.w.clubs[g.user].country == "Brazil":
        take(g.user)
    for cid in ("BRA-A", "BRA-B", "BRA-C"):
        for c in g.ranking(cid) if cid in g.comps else ():
            if c in g.comps[cid].clubs:
                take(c)
    for cid in sorted(k for k in g.comps if STATE_FIRST.match(k)):
        for c in [c for c in g.ranking(cid) if c in g.comps[cid].clubs][:2]:
            take(c)
    by_rep = sorted(br, key=lambda c: -c.reputation)
    for c in by_rep:
        if sum(1 for x in clubs if g.w.clubs[x].state == "SP") >= COPINHA_SP:
            break
        if c.state == "SP":
            take(c.id)
    for c in by_rep:
        take(c.id)
    if len(clubs) < size:
        return None
    groups = chunk_groups(_seeded(g, clubs), 4, rng)
    comp = Competition(PREFIX + COPINHA, "Copa São Paulo de Futebol Júnior", "Brazil", clubs,
                       [RoundRobinStage("Group stage", groups, 1, advance=2), _ko("Knockout", size // 2, 1, 1, hosted=False)],
                       "cup")
    n_ko = comp.stages[1].slots()
    comp.assign_dates(days[:3] + days[-n_ko:])
    return comp


def _continental_field(g, spec, size, leagues, out) -> list:
    """The best of each region's U20 leagues last season, champions first, then runners-up, ...; each league at
    most as many places as it has in the professional cup. In the first U20 season the professional tables."""
    s = state(g)
    places = {}
    for slot in spec["slots"]:
        src = slot[0]
        if src.startswith("CUP"):
            continue
        places[src] = places.get(src, 0) + slot[1]
    order = []
    for src, n in places.items():
        lid = PREFIX + src
        if lid not in out:
            continue
        ranking = s["prev"].get(lid) or g.prev_rankings.get(src) or out[lid].clubs
        ranking = [c for c in ranking if c in g.w.clubs]
        order.append((ranking, n))
    clubs, k = [], 0
    while len(clubs) < size and any(k < n for _, n in order):
        for ranking, n in order:
            if k < n and k < len(ranking) and ranking[k] not in clubs and len(clubs) < size:
                clubs.append(ranking[k])
        k += 1
    return clubs


# ---------------------------------------------------------------------------------------------- squads
_CACHE: dict = {}


def junior_player(g, c, j: dict):
    """The junior as a Player for a match (cached; rebuilt when his rating or age moves)."""
    from . import academy, attributes
    from .model import Player
    key = (round(j["rating"], 1), j["age"], j.get("trait"), j["name"], j["pos"])
    hit = _CACHE.get(j["id"])
    if hit and hit[0] == key:
        p = hit[1]
    else:
        p = Player(j["id"], j["name"], j["line"], j["age"], j["nat"], round(j["rating"], 1), "academy", c.id)
        est = academy._estimator()
        if est.ok:
            p.ea = est.estimate(j["line"], p.rating, p.age, j["id"], [j["pos"]])
            p.attrs = attributes.engine_attrs(p.ea)
        else:
            p.attrs = attributes.estimate(j["line"], p.rating, j["id"])
        if j.get("trait") and j["trait"] in p.attrs:
            from .scouting import TRAIT_BOOST
            p.attrs[j["trait"]] = min(99.0, p.attrs[j["trait"]] + TRAIT_BOOST)
        attributes.finish(p)
        p.potential = max(p.rating, j["potential"])
        p.value_eur = None
        _CACHE[j["id"]] = (key, p)
    p.club_id = c.id
    p.energy = float(j.get("en", 100.0))
    p.injured_days = int(j.get("inj", 0))
    p.suspended_matches = 0
    if j.get("num") is None:
        used = {x.get("num") for x in c.academy}
        j["num"] = next((n for n in range(1, 100) if n not in used), None)
    p.number = j["num"]
    lo, hi = academy.potential_range(j)
    p.junior_range = f"{lo}–{hi}" if lo < hi else lo
    return p


def lookup(g, pid: str):
    """A junior of any academy as a Player (for the player card and the live match), or None."""
    if not isinstance(pid, str) or not pid.startswith("Y"):
        return None
    for c in g.w.clubs.values():
        for j in getattr(c, "academy", None) or ():
            if j["id"] == pid:
                return junior_player(g, c, j)
    return None


def pros(g, cid: str) -> list:
    """The club's professionals under 20 (not away with a national team)."""
    return [p for p in g.w.squad(cid) if p.age is not None and p.age <= MAX_AGE and not p.retired
            and not intl.on_duty(g, p.id, g.date)]


def regulars(g, cid: str) -> set:
    """The first team's regulars: the 14 best (AI); for the user also his eleven and bench."""
    sq = sorted(g.w.squad(cid), key=lambda p: -p.rating)
    out = {p.id for p in sq[:AI_REGULARS]}
    if cid == g.user:
        ul = getattr(g, "user_lineup", None) or getattr(g, "fixed_lineup", None) or {}
        out |= {i for i in (ul.get("slots") or []) + (ul.get("bench") or []) if i}
    return out


def allowed_pros(g, cid: str) -> list:
    """The professionals the U20 side may field: by the user's choice, or (AI) those outside the regulars."""
    pol = state(g)["use_pros"] if cid == g.user else "fringe"
    if pol == "never":
        return []
    ps = pros(g, cid)
    if pol == "fringe":
        reg = regulars(g, cid)
        ps = [p for p in ps if p.id not in reg]
    return ps


def ok(g, comp=None, juniors=()):
    """Who can play a U20 match today; with comp, a first-team competition the U20 side plays (fm/extras.py): its own
    suspensions count there, the professionals' and the juniors' (juniors: the academy records)."""
    susp = state(g)["susp"] if comp is None else {j["id"]: (j.get("bans") or {}).get(comp, 0) for j in juniors}

    from . import u20nat

    def f(p):
        if p.injured_days or susp.get(p.id, 0) or u20nat.away(g, p.id):
            return False
        if comp is not None and p.id in g.w.players and p.ban_in(comp):
            return False
        if p.rating_source != "academy" or p.id in g.w.players:
            return p.energy >= PRO_MIN_ENERGY and p.last_played != g.date
        return True
    return f


def squad_players(g, cid=None) -> list:
    """The whole U20 pool of a club (the user's by default): juniors, then every professional under 20."""
    cid = cid or g.user
    c = g.w.clubs[cid]
    return [junior_player(g, c, j) for j in c.academy] + pros(g, cid)


def tactic(g, pool=None):
    from .model import Tactic
    from .season import auto_tactic
    t = state(g)["tactic"] or {}
    if t.get("formation") and t.get("style"):
        return Tactic(t["formation"], t["style"], t.get("marking", 50), t.get("board"))
    auto = auto_tactic(pool if pool is not None else squad_players(g))
    return Tactic(t.get("formation") or auto.formation, t.get("style") or auto.style, t.get("marking", 50), t.get("board"))


def set_formation(g, formation: str):
    state(g)["tactic"]["formation"] = formation


def side_lineup(g, cid: str, squad=None, comp=None):
    """The line-up of a club's U20 side (comp: for a match of that first-team competition):
    the U20 coach's choice (juniors and the professionals allowed), or the user's own U20 line-up (fm/web/live.py:
    set_lineup with nat="u20"). Juniors who played for the club today already rest, when enough others can play."""
    from .engine import pick_lineup
    from .season import auto_tactic, user_lineup
    c = g.w.clubs[cid]
    juniors = [junior_player(g, c, j) for j in c.academy]
    auto_pool = juniors + allowed_pros(g, cid)
    good = ok(g, comp, c.academy)
    today = {j["id"] for j in c.academy if j.get("day") == g.date.isoformat()}
    if today:
        fresh = [p for p in auto_pool if p.id not in today and good(p)]
        if len(fresh) >= 13 and any(p.position == "GK" for p in fresh):
            can = good
            good = lambda p: p.id not in today and can(p)
    if cid == g.user:
        tac = tactic(g, auto_pool)
    else:
        tac = auto_tactic(auto_pool)
    lu = pick_lineup(auto_pool, tac, bench_size=9, familiarity=0.75, available=good)
    if cid == g.user:
        ul = state(g)["lineup"]
        if ul:
            full = squad if squad is not None else juniors + pros(g, cid)
            lu = user_lineup(lu, full, ul, ok=good)
        lu.takers = dict(state(g)["takers"])
    return lu


def lineup(g, squad):
    """The user's U20 line-up as its screen shows it; before a first-team match given to the U20 side, for that one."""
    given = given_today(g)
    return side_lineup(g, g.user, squad, comp=given.comp if given else None)


def given_today(g):
    """Today's first-team match, when the user gave its competition to the U20 side (fm/extras.py), or None."""
    from . import secondteam
    f = secondteam.next_fixture(g)
    return f if f is not None and f.date == g.date and secondteam.u20_plays(g, f) else None


# ---------------------------------------------------------------------------------------------- matches
def _stats(g, pid):
    st = state(g)["stats"]
    if pid not in st:
        st[pid] = {"apps": 0, "goals": 0, "assists": 0, "yellow": 0, "red": 0, "minutes": 0, "rating_sum": 0.0}
    return st[pid]


def _junior_index(g, *cids):
    return {j["id"]: j for cid in cids if cid in g.w.clubs for j in g.w.clubs[cid].academy}


class U20Match(Match):
    """The engine's match with the open, high-scoring U20 game (GOAL_MULT on the expected goals)."""
    def _recompute(self):
        super()._recompute()
        self.xg_rate = [x * GOAL_MULT for x in self.xg_rate]
        if self.tick == 1:
            self.kickoff_xg = [x * 90.0 for x in self.xg_rate]


def start(g, comp, f, live: bool = False):
    from . import matchmodel
    stage = comp.stage_for(f)
    neutral = isinstance(stage, KnockoutStage) and stage.is_neutral(f)
    lh, la = side_lineup(g, f.home), side_lineup(g, f.away)
    auto = getattr(g, "assistant_subs", False)
    subs = (not (live and f.home == g.user and not auto), not (live and f.away == g.user and not auto))
    m = U20Match(f.home, f.away, lh, la, g.rng, neutral=neutral, auto_subs=subs,
              crowd=matchmodel.crowd_factor(U20_CROWD), freestyle=__import__("fm.freestyle", fromlist=["x"]).career_rules(g))
    m.var = m.rules["calls"] == "var"
    from . import referees
    m.set_referee(referees.appoint(g, comp, f))
    m.hold_ht = live
    from . import rivalry as _riv          # the clubs' rivalry, for their U20 sides too
    if f.home in g.w.clubs and f.away in g.w.clubs:
        m.set_rivalry(_riv.rating(g.w, f.home, f.away))
    return m


def record(g, comp, f, m):
    """A U20 match played by the engine: the score, the shoot-out a knockout tie needs, the players' minutes,
    energy, sharpness, injuries, cards and U20 statistics."""
    m.hold_ht = False
    m.hold_et = False
    m.run()
    res = m.result()
    f.home_goals, f.away_goals = res.home_goals, res.away_goals
    f.events = [e for e in res.events if e[2] in ("goal", "yellow", "blue", "back", "red", "injury", "sub", "pens", "penmiss", "somiss")]
    lh, la = m.sides[0].lineup, m.sides[1].lineup
    f.stats = {"possession": round(res.possession, 3), "xg": res.xg, "styles": (lh.tactic.style, la.tactic.style),
               "shots": list(m.shots), "on_target": list(m.on_target), "fouls": list(m.fouls),
               "corners": list(m.corners), "added": list(m.added)}
    stage = comp.stage_for(f)
    from . import matchrules
    if (isinstance(stage, KnockoutStage) and f.decisive and stage.needs_pens(f)) or \
            (matchrules.decides(m.rules, stage) and f.home_goals == f.away_goals):
        f.pens = m.pens_result or m.shootout()
        f.stats["kicks"] = m.kicks
        f.events.append((120, "", "pens", f"{f.pens[0]}-{f.pens[1]}", ""))
    matchrules.points(m.rules, stage, f)
    J = _junior_index(g, f.home, f.away)
    susp = state(g)["susp"]
    on_side = {}
    for s in m.sides:
        for p in list(s.lineup.bench) + [p for p, _ in s.lineup.starters]:
            on_side[p.id] = (s.club, p)
    for pid, mins in res.player_minutes.items():
        club, p = on_side.get(pid, (None, None))
        if p is None:
            continue
        st = _stats(g, pid)
        st["apps"] += 1
        st["minutes"] += mins
        st["rating_sum"] += res.ratings.get(pid, 6.0)
        _played(J.get(pid) or p, mins, res.ratings.get(pid, 6.0))
        energy.spend(p, mins * res.pace)
        if pid in J:
            J[pid]["en"] = round(p.energy, 1)
            J[pid]["mins"] = J[pid].get("mins", 0) + mins
        else:
            sharpness.gain(p, mins)
        if susp.get(pid):
            susp[pid] -= 1
    for pid in res.scorers:
        _stats(g, pid)["goals"] += 1
    for pid in res.assists:
        _stats(g, pid)["assists"] += 1
    for pid in res.yellows:
        _stats(g, pid)["yellow"] += 1
    for pid in res.reds:
        _stats(g, pid)["red"] += 1
        susp[pid] = susp.get(pid, 0) + 1
    for pid, days in res.injuries.items():
        if pid in J:
            J[pid]["inj"] = max(J[pid].get("inj", 0), days)
        elif pid in g.w.players:
            g.w.players[pid].hurt(days, g.year)
    _news(g, comp, f)


def _side_quick(g, cid):
    """(strength, eleven) of an AI U20 side for a quick result: the best keeper, four defenders, four
    midfielders and two forwards among the juniors and allowed professionals who can play."""
    from . import u20nat
    c = g.w.clubs[cid]
    susp = state(g)["susp"]
    cands = []
    for j in c.academy:
        if j.get("inj", 0) or susp.get(j["id"], 0) or c.id == g.user and u20nat.away(g, j["id"]):
            continue
        cands.append((j["rating"] * energy.skill_factor(j.get("en", 100.0)), j["line"], j))
    good = ok(g)
    for p in allowed_pros(g, cid):
        if good(p):
            cands.append((p.rating * energy.skill_factor(p.energy), p.position, p))
    cands.sort(key=lambda x: -x[0])
    need = {"GK": 1, "DF": 4, "MF": 4, "FW": 2}
    xi, used = [], set()
    for r, line, x in cands:
        if need.get(line, 0) > 0:
            need[line] -= 1
            xi.append((r, line, x))
            used.add(id(x))
    rest = [t for t in cands if id(t[2]) not in used]
    while len(xi) < 11 and rest:
        r, line, x = rest.pop(0)
        xi.append((r * (0.6 if need.get("GK") else 0.85), line, x))
        if need.get("GK"):
            need["GK"] = 0
    if not xi:
        return 30.0, []
    return sum(r for r, _, _ in xi) / 11.0, xi


def _poisson(rng, lam):
    n, p, lim = 0, rng.random(), math.exp(-lam)
    while p > lim:
        n += 1
        p *= rng.random()
    return n


def _pick(rng, xi, weight):
    ws = [weight(t) for t in xi]
    tot = sum(ws)
    if tot <= 0:
        return None
    x = rng.random() * tot
    for t, w in zip(xi, ws):
        x -= w
        if x <= 0:
            return t
    return xi[-1]


GOAL_W = {"FW": 1.0, "MF": 0.45, "DF": 0.12, "GK": 0.0}
ASSIST_W = {"FW": 0.6, "MF": 1.0, "DF": 0.35, "GK": 0.02}


def quick(g, comp, f):
    """An AI v AI U20 match decided from the sides' strength."""
    rng = g.rng
    stage = comp.stage_for(f)
    neutral = isinstance(stage, KnockoutStage) and stage.is_neutral(f)
    (sh, xh), (sa, xa) = _side_quick(g, f.home), _side_quick(g, f.away)
    hf = 1.0 if neutral else 1.08
    lam = (QUICK_BASE * math.exp(QUICK_SLOPE * (sh - sa)) * hf, QUICK_BASE * math.exp(QUICK_SLOPE * (sa - sh)) / hf)
    goals = [_poisson(rng, lam[0]), _poisson(rng, lam[1])]
    f.home_goals, f.away_goals = goals
    events = []
    for side, (club, xi) in enumerate(((f.home, xh), (f.away, xa))):
        bonus = {}
        for _ in range(goals[side]):
            sc = _pick(rng, xi, lambda t: GOAL_W.get(t[1], 0.3) * t[0])
            if sc is None:
                continue
            others = [t for t in xi if t is not sc]
            asg = _pick(rng, others, lambda t: ASSIST_W.get(t[1], 0.3) * t[0]) if others and rng.random() < 0.7 else None
            events.append((rng.randint(1, 90), club, "goal", _name(sc[2]), _name(asg[2]) if asg else "", ""))
            bonus[id(sc[2])] = bonus.get(id(sc[2]), 0.0) + 1.0
            if asg:
                bonus[id(asg[2])] = bonus.get(id(asg[2]), 0.0) + 0.5
        diff = goals[side] - goals[1 - side]
        for r, line, x in xi:           # a match rating as the engine gives one: the result, goals, assists
            _played(x, 90, max(3.0, min(10.0, 6.3 + 0.25 * max(-2, min(2, diff)) + bonus.get(id(x), 0.0)
                                        + rng.gauss(0, 0.45))))
            if isinstance(x, dict):
                x["en"] = round(max(energy.FLOOR, x.get("en", 100.0) - 26.0), 1)
                x["mins"] = x.get("mins", 0) + 90
                if rng.random() < 0.012:
                    x["inj"] = rng.randint(3, 28)
                    events.append((rng.randint(1, 90), club, "injury", x["name"], ""))
            else:
                energy.spend(x, 90)
                sharpness.gain(x, 90)
                if rng.random() < 0.012:
                    days = rng.randint(3, 28)
                    x.hurt(days, g.year)
                    events.append((rng.randint(1, 90), club, "injury", x.name, ""))
    events.sort(key=lambda e: e[0])
    f.events = events
    f.stats = {"xg": (round(lam[0], 2), round(lam[1], 2)), "quick": True}
    from . import freestyle, matchrules
    rules = freestyle.career_rules(g)
    if (isinstance(stage, KnockoutStage) and f.decisive and stage.needs_pens(f)) or \
            (matchrules.decides(rules, stage) and f.home_goals == f.away_goals):
        p_home = max(0.3, min(0.7, 0.5 + 0.01 * (sh - sa)))
        a, b = rng.choice([(5, 4), (4, 3), (3, 2), (5, 3), (6, 5), (4, 2), (7, 6)])
        f.pens = (a, b) if rng.random() < p_home else (b, a)
        f.events.append((120, "", "pens", f"{f.pens[0]}-{f.pens[1]}", ""))
    matchrules.points(rules, stage, f)


def _name(x):
    return x["name"] if isinstance(x, dict) else x.name


def _played(x, mins, rating):
    """A U20 match for development: a junior keeps this month's and this season's minutes, matches and rating sum
    (fm/academy.monthly, season_end below); a professional this month's, which fm/development.monthly adds to
    his first-team minutes at PRO_U20_MINUTES."""
    if isinstance(x, dict):
        for k, v in (("m_mins", mins), ("m_apps", 1), ("m_rs", rating), ("s_mins", mins), ("s_apps", 1), ("s_rs", rating)):
            x[k] = round(x.get(k, 0) + v, 2)
    else:
        d = getattr(x, "u20_dev", None) or [0.0, 0, 0.0]
        x.u20_dev = [d[0] + mins, d[1] + 1, d[2] + rating]


def potential_verdict(g):
    """End of season: every junior's potential is revised from his U20 season, as development.season_end does for
    professionals: a regular (6+ matches, 450+ minutes) moves by 6 x (average rating - median) plus up to 1.5 for
    playing time, within -3..+4; a junior of 17 or more who hardly played (< 180 minutes) loses 1."""
    rng = random.Random(f"u20-verdict|{g.year}")
    notes = []
    for c in g.w.clubs.values():
        for j in getattr(c, "academy", None) or ():
            apps, mins, rs = j.pop("s_apps", 0), j.pop("s_mins", 0), j.pop("s_rs", 0.0)
            if apps >= 6 and mins >= 450:
                ch = max(-3.0, min(4.0, 6.0 * (rs / apps - U20_MEDIAN) + 1.5 * min(1.0, mins / 1800.0)))
            elif j["age"] >= 17 and mins < 180:
                ch = -1.0
            else:
                continue
            ch += rng.gauss(0.0, 0.4)
            old = j["potential"]
            j["potential"] = round(max(j["rating"], min(95.0, old + ch)), 1)
            if c.id == g.user and abs(j["potential"] - old) >= 1.5:
                why = f"average {rs / apps:.2f} in {apps} U20 matches" if apps >= 6 else f"only {mins} U20 minutes"
                notes.append(f"{j['name']} {'+' if j['potential'] > old else '−'}{abs(j['potential'] - old):.0f} ({why})")
    if notes and g.user:
        from . import messages
        messages.note(g, "academy", "the U20 season's verdict on the juniors' potential: " + "; ".join(notes) + ".",
                      subject="Juniors' potential after the U20 season")


def _news(g, comp, f):
    if g.user not in (f.home, f.away):
        return
    h, a = g.w.clubs[f.home].name, g.w.clubs[f.away].name
    pens = f" ({f.pens[0]}–{f.pens[1]} pens)" if f.pens else ""
    g.news.append(f"{g.date}: U20 · {comp.name}: {h} {f.home_goals}–{f.away_goals} {a}{pens}.")


def play_day(g, skip=()):
    """Every U20 match of today not yet played (the user's by the engine, the others quickly)."""
    s = state(g)
    for cid, comp in s["comps"].items():
        todo = [f for f in comp.on(g.date) if id(f) not in skip]
        s.setdefault("tired", set()).update(x for f in todo for x in (f.home, f.away))
        for f in todo:
            if g.user in (f.home, f.away):
                record(g, comp, f, start(g, comp, f))
            else:
                quick(g, comp, f)
        if todo:
            comp.after_matches()
            _title(g, cid, comp)
    _draw_intercontinental(g)
    if any(f.date == g.date for c in s["comps"].values() if c.country == "Brazil" for f in c.fixtures):
        from . import regional
        regional.space(g)


def _draw_intercontinental(g):
    s = state(g)
    ic = s["comps"].get(PREFIX + "INTERCONTINENTAL")
    if ic is None or ic.clubs:
        return
    a, b = s["comps"].get(PREFIX + "LIBERTADORES"), s["comps"].get(PREFIX + "CHAMPIONS")
    if not (a and b and a.champion() and b.champion()):
        return
    if not ic.dates[0] or ic.dates[0][0] <= g.date:
        return
    ic.clubs = [b.champion(), a.champion()]
    ic.stages[0].draw(ic.id, 0, ic.dates[0], ic.clubs)


def _title(g, cid, comp):
    """A U20 title for the user's club: the news and the inbox."""
    w = comp.champion()
    s = state(g)
    if not w or cid in s.setdefault("announced", {}).setdefault(g.year, []):
        return
    s["announced"][g.year].append(cid)
    if w == g.user:
        from . import messages
        messages.note(g, "academy", f"the U20 side wins the {comp.name}!", subject=f"U20 champions: {comp.name}")


def next_fixture(g, any_mode: bool = False):
    """The user's next U20 match he plays himself (manage on): never on a day his first team plays."""
    s = state(g)
    if not g.user or not (s["manage"] or any_mode):
        return None
    fx = [f for comp in s["comps"].values() for f in comp.fixtures
          if g.user in (f.home, f.away) and not f.played and f.date >= g.date]
    if not fx:
        return None
    if any_mode:
        return min(fx, key=lambda f: f.date)
    pro_days = {f.date for f in g.user_fixtures() if not f.played}
    fx = [f for f in fx if f.date not in pro_days]
    return min(fx, key=lambda f: f.date, default=None)


def live_games(g, target) -> list:
    comp = comps(g)[target.comp]
    return [{"comp": comp.id, "f": f, "m": start(g, comp, f, live=True)} for f in comp.on(g.date)]


def record_live(g):
    lv = g.live
    done = set()
    state(g).setdefault("tired", set()).update(x for y in lv["games"] for x in (y["f"].home, y["f"].away))
    for x in lv["games"]:
        comp = comps(g)[x["comp"]]
        record(g, comp, x["f"], x["m"])
        done.add(x["comp"])
    for cid in done:
        comps(g)[cid].after_matches()
        _title(g, cid, comps(g)[cid])
    return lv["games"][lv["user"]]["f"]


# ---------------------------------------------------------------------------------------------- calendar
def daily(g):
    """Juniors recover energy (like players: a little faster when young) and heal: those of the clubs whose U20
    side has played since its juniors were last all fresh."""
    s = state(g)
    for cid in list(s.setdefault("tired", set())):
        c = g.w.clubs.get(cid)
        busy = False
        for j in getattr(c, "academy", None) or ():
            en = j.get("en")
            if en is not None and en < 100.0:
                j["en"] = round(min(100.0, en + (energy.RECOVERY_BASE + energy.RECOVERY_RATE * (100.0 - en)) * 1.1), 1)
                busy = busy or j["en"] < 100.0
            if j.get("inj"):
                j["inj"] -= 1
                busy = True
        if not busy:
            s["tired"].discard(cid)


def rekey(g, old: str, new: str):
    """A junior promoted to the squad keeps his U20 record."""
    s = state(g)
    if old in s["stats"]:
        s["stats"][new] = s["stats"].pop(old)
    if old in s["susp"]:
        s["susp"][new] = s["susp"].pop(old)
    _CACHE.pop(old, None)
    from . import secondteam
    secondteam.rekey(g, old, new)
    ul = s.get("lineup")
    if ul:
        ul["slots"] = [new if x == old else x for x in ul.get("slots") or []]
        ul["bench"] = [new if x == old else x for x in ul.get("bench") or []]


def season_end(g):
    """Champions into the honours, the leagues' final tables kept for next season's continental places, the
    juniors' potential revised from their U20 season, the season archived."""
    s = state(g)
    potential_verdict(g)
    for cid, comp in s["comps"].items():
        w = comp.champion()
        if w:
            r = comp.ranking()
            s["honours"].append({"year": g.year, "cid": cid, "name": comp.name, "parent": s["parent"].get(cid, ""),
                                 "winner": w, "runner_up": r[1] if len(r) > 1 else None, "kind": comp.kind})
        if comp.kind == "league":
            s["prev"][cid] = comp.ranking()
        for f in comp.fixtures:
            f.events = [e for e in f.events if e[2] in ("goal", "yellow", "blue", "red", "injury", "pens")]
    s["archive"][g.year] = {"comps": dict(s["comps"]), "parent": dict(s["parent"]), "user": g.user,
                            "stats": dict(s["stats"])}
    s["comps"], s["parent"] = {}, {}
    for c in g.w.clubs.values():
        for j in getattr(c, "academy", None) or ():
            j.pop("en", None)
            j.pop("inj", None)


# ---------------------------------------------------------------------------------------------- json
def where(comp, club) -> str:
    """Where a club stands in a U20 competition: '3rd of 20, 31 pts', 'Semi-finals', 'Champions', 'Out'."""
    if club not in comp.clubs:
        return ""
    if comp.champion() == club:
        return "Champions"
    for st in reversed(comp.stages):
        if isinstance(st, KnockoutStage) and st.clubs and club in st.clubs:
            if any(club in r for r in st.eliminated):
                return "Out"
            from .web.server import round_name
            try:
                return round_name(st, len(st.rounds) - 1)
            except Exception:
                return st.name
        if isinstance(st, RoundRobinStage) and st.fixtures:
            if not any(f.played for f in st.fixtures):
                first = min(f.date for f in st.fixtures)
                return f"Starts {first.day} {first.strftime('%b')}"
            for t in st.tables():
                for i, r in enumerate(t):
                    if r.club == club:
                        if st.complete() and len(st.groups) >= 1 and comp.stages[-1] is not st \
                                and club not in (comp.stages[comp.stages.index(st) + 1].clubs or [club]):
                            return f"Out ({_ord(i + 1)} in the {st.name.lower()})"
                        return f"{_ord(i + 1)} of {len(t)}, {r.pts} pts in {r.p}"
    return "Not started"


def _ord(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def u20_json(g, server) -> dict:
    from . import academy, scouting
    from .positions import LINE, detail
    s = state(g)
    c = g.w.clubs[g.user]
    reg = regulars(g, g.user)
    allowed = {p.id for p in allowed_pros(g, g.user)}
    good = ok(g)
    rows = []
    for p in squad_players(g):
        junior = p.id not in g.w.players
        st = s["stats"].get(p.id, {})
        why = "" if good(p) else ("injured" if p.injured_days else "suspended" if s["susp"].get(p.id) else
                                  "tired" if p.energy < PRO_MIN_ENERGY else "played today")
        if not junior and p.id not in allowed:
            why = why or ("first-team regular" if s["use_pros"] == "fringe" and p.id in reg else "kept out")
        rows.append({"id": p.id, "name": p.name, "pos": detail(p), "line": LINE[detail(p)], "age": p.age,
                     "rating": round(p.rating), "potential": scouting.potential_view(g, p),
                     "src": "academy" if junior else "pro", "energy": round(p.energy), "injured": p.injured_days,
                     "susp": s["susp"].get(p.id, 0), "why": why, "num": p.number,
                     "apps": st.get("apps", 0), "goals": st.get("goals", 0), "assists": st.get("assists", 0),
                     "avg": round(st["rating_sum"] / st["apps"], 2) if st.get("apps") else None})
    from . import secondteam
    pro = secondteam.status(g)
    nxt = next_fixture(g, any_mode=True)
    pro_days = {f.date for f in g.user_fixtures() if not f.played}
    mine = []
    for cid, comp in s["comps"].items():
        if g.user in comp.clubs:
            ch = comp.champion()
            mine.append({"id": cid, "name": comp.name, "parent": s["parent"].get(cid, ""), "kind": comp.kind,
                         "where": where(comp, g.user), "champion": server.club_json(ch) if ch else None})
    fixtures = sorted((f for comp in s["comps"].values() for f in comp.fixtures if g.user in (f.home, f.away)),
                      key=lambda f: f.date)
    honours = [dict(h, shape=_shape(h)) for h in s["honours"] if h["winner"] == g.user]
    return {"club": server.club_json(g.user), "coach": coach(g), "manage": s["manage"], "use_pros": s["use_pros"],
            "policies": list(POLICIES), "academy": len(c.academy), "academy_max": academy.ACADEMY_MAX["user"],
            "next": dict(server.fixture_json(nxt), clash=nxt.date in pro_days,
                         i_play=bool(s["manage"] and nxt.date not in pro_days)) if nxt else None,
            "pro_comps": pro["second_comps"], "pro_next": pro["next_match"] if pro["u20_next"] else None,
            "comps": mine, "squad": rows, "fixtures": [server.fixture_json(f) for f in fixtures],
            "honours": sorted(honours, key=lambda h: -h["year"]),
            "seasons": sorted(s["archive"], reverse=True), "custom": bool(s["lineup"])}


def _shape(h) -> str:
    par = h.get("parent", "")
    if par == COPINHA:
        return "big"
    if par == "INTERCONTINENTAL":
        return "globe"
    if h.get("kind") == "continental":
        return "big"
    return {"league": "plate", "state": "shield"}.get(h.get("kind"), "cup")


def honours_json(g, server) -> dict:
    """The U20 trophy cabinet: the user's club's U20 titles and every U20 competition's champions."""
    s = state(g)
    champs = {}
    hist = list(s["honours"])
    for cid, comp in s["comps"].items():          # this season's titles already decided
        w = comp.champion()
        if w:
            r = comp.ranking()
            hist.append({"year": g.year, "cid": cid, "name": comp.name, "parent": s["parent"].get(cid, ""),
                         "winner": w, "runner_up": r[1] if len(r) > 1 else None, "kind": comp.kind})
    for h in hist:
        e = champs.setdefault(h["cid"], {"id": h["cid"], "name": h["name"], "parent": h["parent"], "shape": _shape(h),
                                         "winners": []})
        e["winners"].append({"year": h["year"], "winner": server.club_json(h["winner"]) if h["winner"] in g.w.clubs else None,
                             "runner_up": server.club_json(h["runner_up"]) if h.get("runner_up") in g.w.clubs else None})
    for e in champs.values():
        e["winners"].sort(key=lambda x: -x["year"])
    club = [{"year": h["year"], "comp": h["name"], "parent": h["parent"], "shape": _shape(h)}
            for h in hist if g.user and h["winner"] == g.user]
    return {"club": sorted(club, key=lambda t: -t["year"]), "comps": sorted(champs.values(), key=lambda e: e["name"])}
