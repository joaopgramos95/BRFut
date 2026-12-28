"""Brazilian federation cups. Draws use the previous standings and current membership."""
from collections import defaultdict
from datetime import date, timedelta
import random

from .competition import ConferenceSeason, CupCompetition, CupStage, cross_schedule, normalise_cup

RIO, SP, RS, SOUTH, OPEN, OPG = "BRA-RIO", "BRA-PAULISTA", "BRA-FGF", "BRA-SSE", "X-INICIO", "U20-OPG"
NAMES = {RIO: "Copa Rio", SP: "Copa Paulista", RS: "Copa FGF", SOUTH: "Copa Sul-Sudeste",
         OPEN: "Torneio Início", OPG: "Torneio Otávio Pinto Guimarães"}
PRIZES = {RIO: 36000, SP: 70000, RS: 35000, SOUTH: 300000, OPEN: 6000}


def division(g, state, tier):
    from . import cups, reserves
    return [c for c in cups._ordered(g, f"BRA-{state}-{tier}") if not reserves.is_reserve(g.w, c)]


def field(g, state, exclude=()):
    return list(dict.fromkeys(c for i in range(1, 6) for c in division(g, state, i) if c not in exclude))


def rio_field(g, youth=False):
    # Eight seeds enter in the round of 16. Use the U20 result within each division when available.
    pos = {c: i for i, c in enumerate((getattr(g, 'u20', None) or {}).get('prev', {}).get('U20-BRA-RJ-1', []))}
    blocked = set() if youth else set(g.members.get("BRA-A", []) + g.members.get("BRA-B", []))
    clubs, spare = [], []
    for i, count in enumerate((8, 8, 4, 4), 1):
        pool = [c for c in division(g, "RJ", i) if c not in blocked]
        if youth:
            pool.sort(key=lambda c: pos.get(c, 999))
        clubs += pool[:count]
        spare += pool[count:]
        blocked.update(pool)
    return (clubs + spare)[:24]


def knockout(g, key, clubs):
    from . import extras
    if len(clubs) < 2:
        return
    rules = extras._rounds(len(clubs), [2], draw="open")
    bye = 2 ** len(rules) - len(clubs)
    entries = [clubs[bye:]] + [[] for _ in rules[1:]]
    if bye:
        entries[1] = clubs[:bye]
    seed = {c: i for i,c in enumerate(clubs)}
    rules, entries, ties, need = normalise_cup(rules, entries, seed.get)
    rules[0]["name"] = "First round"
    stage = CupStage("Knockout", rules, entries, dict.fromkeys(clubs, 1), seed, ties, need, key=str(g.year))
    return CupCompetition(key, NAMES[key], "Brazil", clubs, [stage])


def dates(g, comp, start, end):
    from . import extras
    comp.kind = "cup"
    extras._date(g, comp, extras._spread(date(g.year, *start), date(g.year, *end), sum(comp.slots())), conf="CONMEBOL")
    return comp


def build(g):
    from . import extras, women
    if women.women(g) or "BRA-RJ-1" not in g.members:
        return
    def add(comp, start, end):
        if comp:
            g.comps[comp.id] = dates(g, comp, start, end)

    add(knockout(g, RIO, rio_field(g)), (6, 24), (10, 22))
    blocked = set(g.members.get("BRA-A", []) + g.members.get("BRA-B", []))
    sp = field(g, "SP", blocked)[:23]
    if len(sp) >= 16:
        # West to coast. Keep neighbouring towns together as the field changes with promotion.
        corridors = [
            "Presidente Prudente|Araçatuba|Votuporanga|São José do Rio Preto|Marília|Lins|Bauru|Monte Azul Paulista",
            "Catanduva|Sertãozinho|Ribeirão Preto|Franca|Araraquara|São Carlos|Rio Claro|Piracicaba|Limeira",
            "Capivari|Santa Bárbara d'Oeste|Americana|Campinas|Indaiatuba|Itu|Sorocaba|Jundiaí|Bragança Paulista",
            "Taubaté|São José dos Campos|Guarulhos|Osasco|São Paulo|Santo André|Diadema|São Bernardo do Campo|Santos"]
        order = {x:i for i,x in enumerate("|".join(corridors).split("|"))}
        towns = sorted(sp, key=lambda c: order.get(g.w.clubs[c].city, len(order)))
        groups = [towns[i*len(sp)//4:(i+1)*len(sp)//4] for i in range(4)]
        add(extras._groups_cup(g, SP, NAMES[SP], "Brazil", sp, 6, 2, 4, [2], groups=groups),
            (5, 28), (11, 8))
    rs = field(g, "RS", blocked)[:8]
    if len(rs) >= 4:
        add(extras._groups_cup(g, RS, NAMES[RS], "Brazil", rs, len(rs), 1, 4, [2]), (9, 1), (12, 5))
    # One representative of each state in either pool. All six matches are inter-pool.
    skip = extras._continental(g)
    pairs = [field(g, uf, skip)[:2] for uf in ("RJ", "SP", "MG", "RS", "SC", "PR")]
    if all(len(pair) == 2 for pair in pairs):
        pools = [list(x) for x in zip(*pairs)]
        comp = extras._groups_cup(g, SOUTH, NAMES[SOUTH], "Brazil", sum(pools, []), 6, 1, 2, [2], groups=pools)
        schedule = cross_schedule(pools, None, random.Random(f"sse-{g.year}"))
        comp.stages[0] = ConferenceSeason("Group stage", pools, schedule, 2)
        add(comp, (3, 24), (6, 10))


def opening(g):
    from . import extras, women
    if women.women(g):
        return
    skip = {c for k in ("BRA-A", "BRA-B", "BRA-C", "BRA-D", "BRA-E") for c in g.members.get(k, [])}
    pool = field(g, "RJ", skip)
    if len(pool) < 8:
        return
    rng = random.Random(f"inicio-{g.year}")
    rng.shuffle(pool)
    n = 16 if len(pool) >= 16 else 8
    if g.user in pool[n:]:
        pool.remove(g.user)
        pool.insert(0, g.user)
    comp = extras._ko_cup(g, OPEN, NAMES[OPEN], "Brazil", pool[:n], [1], draw="open")
    comp.kind = "cup"
    comp.host = max(pool[:n], key=lambda c: getattr(g.w.clubs[c], "capacity", 0) or 0)
    for rule in comp.stages[0].rules:
        rule['neutral'] = True
    comp.assign_dates([date(g.year, 4, 21)] * sum(comp.slots()))
    return comp


def preferences(g):
    return [k for k in (RIO, SP) if k in g.comps and g.comps[k].champion() == g.user]


def places(g, rankings):
    """Freeze qualifiers before membership changes. The champion chooses, the runner-up gets the other berth."""
    choice = getattr(g, "regional_choice", {})
    out = {"D": [], "cup": [], "third": list(rankings.get(SOUTH, [])[:1])}
    for key in (RIO, SP):
        pair = rankings.get(key, [])[:2]
        if len(pair) == 2:
            if choice.get((g.year, pair[0])) == "cup" or any(pair[0] in g.members.get(x, []) for x in ("BRA-A","BRA-B","BRA-C")):
                pair = pair[::-1]
            out["D"].append(pair[0])
            out["cup"].append(pair[1])
    out["D"].extend(rankings.get(RS, [])[:1])
    g.regional_places = out
    return out["D"]


def space(g):
    """Final pass after regular and optional draws. Only move the federation events.
    Keep the Início bracket together, including the rounds that have yet to be drawn."""
    from . import intl, spacing
    junior = (getattr(g, 'u20', None) or {}).get('comps', {})
    comps = {k:c for k,c in g.comps.items() if k in NAMES}
    if OPG in junior:
        comps[OPG] = junior[OPG]
    if not comps:
        return
    busy, junior_busy = defaultdict(set), defaultdict(set)
    clubs = {x for c in comps.values() for x in c.clubs}
    def mark(f):
        for x in (f.home, f.away):
            if x in clubs and f.date:
                (junior_busy if f.comp.startswith("U20-") else busy)[x].add(f.date.toordinal())
    for c in list(g.comps.values()) + list(junior.values()):
        if c.id not in comps:
            if not clubs.intersection(c.clubs):
                continue
            for f in c.fixtures:
                mark(f)
        else:
            for f in c.fixtures:
                if f.played or f.date <= g.date:
                    mark(f)
    for f in getattr(g, 'friendlies', []):
        mark(f)
    for key in (OPEN, SOUTH, RIO, SP, RS, OPG):
        c = comps.get(key)
        if not c:
            continue
        off = intl.club_exclude(g, key, "cup", "CONMEBOL")
        def fits(ids, day, gap):
            n = day.toordinal()
            own, other = (junior_busy, busy) if key == OPG else (busy, junior_busy)
            return day not in off and all(n not in other[x] and
                not any(n+i in own[x] for i in range(1-gap, gap)) for x in ids)
        def find(ids, target, lo, hi):
            days = [lo+timedelta(i) for i in range((hi-lo).days+1)]
            days.sort(key=lambda d: abs((d-target).days))
            for gap in (3,):
                for day in days:
                    if fits(ids, day, gap):
                        return day
            return None
        if key == OPEN:
            if c.fixtures[0].date > g.date:
                d = find(c.clubs, c.dates[0][0], max(g.date+timedelta(1),date(g.year,4,1)), date(g.year,6,15))
                if d:
                    c.dates[0][:] = [d]*len(c.dates[0])
                    for f in c.fixtures:
                        f.date = d
            for f in c.fixtures:
                f.venue = c.host
                mark(f)
            continue
        # A postponed group or knockout leg may push back later, undrawn rounds.
        # Keep the stage dates and its private draw calendar pointing at the same list.
        ko = c.stages[-1]
        last = date(g.year,12,28)
        def delay(index, earliest):
            slots = c.dates[-1]
            for j in range(index, len(slots)):
                if slots[j] >= earliest:
                    break
                slots[j] = earliest
                earliest += timedelta(4)
        returns = {}
        for f in sorted(c.fixtures, key=lambda x:(x.date, x.decisive)):

            if f.played or f.date <= g.date:
                continue
            ids = (f.home, f.away)
            knockout_leg = c.stages[f.stage] is ko
            next_slot = sum(ko.round_legs(k) for k in range(f.round+1)) if knockout_leg else 0
            pair = (f.round, f.tie)
            lo = max(g.date + timedelta(1), f.date-timedelta(28))
            if f.decisive and pair in returns:
                lo = max(lo, returns[pair]+timedelta(3))
            if not fits(ids, f.date, 3) or f.date < lo:
                left = ko.slots()-next_slot + int(knockout_leg and not f.decisive)
                hi = last-timedelta(4*left)
                day = find(ids, f.date, lo, hi)
                if day is not None:
                    f.date = day
            if knockout_leg and not f.decisive:
                returns[pair] = f.date
            delay(next_slot, f.date+timedelta(3))
            mark(f)
