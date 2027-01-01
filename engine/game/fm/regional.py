"""Brazilian federation cups. Draws use the previous standings and current membership.

The four regional cups of the CBF (Copa do Nordeste, Copa Norte, Copa Centro-Oeste, Copa Sul-Sudeste) follow their 2026
editions, places by state included. No club with an international competition that year plays in them: the next club of its
state takes the place. The champions of the Copa Norte and the Copa Centro-Oeste then meet for the Copa Verde, over two matches
(final, called every day)."""
from collections import defaultdict
from datetime import date, timedelta
import random

from .competition import ConferenceSeason, CupCompetition, CupStage, cross_schedule, normalise_cup

RIO, SP, RS, SOUTH, OPEN, OPG = "BRA-RIO", "BRA-PAULISTA", "BRA-FGF", "BRA-SSE", "X-INICIO", "U20-OPG"
NORTHEAST, NORTH, MIDWEST = "BRA-NE", "BRA-NORTE", "BRA-COESTE"
VERDE = "BRA-VERDE"
NAMES = {RIO: "Copa Rio", SP: "Copa Paulista", RS: "Copa FGF", SOUTH: "Copa Sul-Sudeste",
         NORTHEAST: "Copa do Nordeste", NORTH: "Copa Norte", MIDWEST: "Copa Centro-Oeste", VERDE: "Copa Verde",
         OPEN: "Torneio Início", OPG: "Torneio Otávio Pinto Guimarães"}
PRIZES = {RIO: 36000, SP: 70000, RS: 35000, SOUTH: 300000, NORTHEAST: 700000, NORTH: 85000, MIDWEST: 85000, VERDE: 67000, OPEN: 6000}
STATES = {NORTHEAST: ("AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"), NORTH: ("AC", "AM", "AP", "PA", "RO", "RR"),
          MIDWEST: ("DF", "ES", "GO", "MS", "MT", "TO"), SOUTH: ("RJ", "SP", "MG", "RS", "SC", "PR")}
# first and last day: the group matches and the knockout in between, off the international breaks
WHEN = {NORTHEAST: ((3, 24), (6, 6)), NORTH: ((3, 24), (5, 28)), MIDWEST: ((3, 25), (5, 27)), SOUTH: ((3, 24), (6, 10))}
CHAMPIONS_2026 = {NORTHEAST: ("Vitória", "BA"), NORTH: ("Paysandu", "PA"), MIDWEST: ("Anápolis", "GO"), SOUTH: ("Avaí", "SC")}
WORLD = ("CONMEBOL", "UEFA", "CONCACAF", "AFC", "CAF", "OFC", "FIFA")      # an international competition's "country"


def division(g, state, tier):
    from . import cups, reserves
    return [c for c in cups._ordered(g, f"BRA-{state}-{tier}") if not reserves.is_reserve(g.w, c)]


def field(g, state, exclude=()):
    return list(dict.fromkeys(c for i in range(1, 6) for c in division(g, state, i) if c not in exclude))


def rio_field(g, youth=False, away=()):
    # Eight seeds enter in the round of 16. Use the U20 result within each division when available.
    pos = {c: i for i, c in enumerate((getattr(g, 'u20', None) or {}).get('prev', {}).get('U20-BRA-RJ-1', []))}
    blocked = set() if youth else set(g.members.get("BRA-A", []) + g.members.get("BRA-B", []))
    clubs, spare = [], []
    for i, count in enumerate((8, 8, 4, 4), 1):
        pool = [c for c in division(g, "RJ", i) if c not in blocked and c not in away]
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


def abroad(g) -> set:
    """The clubs with an international competition this year: Libertadores, Sul-Americana, Recopa, Club World Cup and the
    optional ones (Copa CONMEBOL, Mercosul, Supercopa, ...)."""
    return {c for k, comp in g.comps.items() if k not in NAMES and comp.country in WORLD for c in comp.clubs}


def strongest(g, states) -> list:
    """The states by their clubs' national divisions, as the CBF ranks its federations."""
    points = dict.fromkeys(states, 0)
    for cid, p in (("BRA-A", 16), ("BRA-B", 8), ("BRA-C", 4), ("BRA-D", 2), ("BRA-E", 1)):
        for c in g.members.get(cid, []):
            uf = getattr(g.w.clubs.get(c), "state", None)
            if uf in points:
                points[uf] += p
    return sorted(states, key=lambda uf: (-points[uf], uf))


def entrants(g, key) -> dict:
    """state -> its clubs: the best of the last state championship. The Northeast's two strongest states and the North's and
    Centre-West's strongest send a third, their best club in the national divisions; the weakest of those two regions, one."""
    from . import cups, entries, reserves
    skip = abroad(g) | entries.out(g, key)
    order = strongest(g, STATES[key])
    third = {NORTHEAST: 2, SOUTH: 0}.get(key, 1)
    out = {}
    for i, uf in enumerate(order):
        pool = field(g, uf, skip)
        out[uf] = pool[:1 if key in (NORTH, MIDWEST) and i == len(order) - 1 else 2]
        if i < third:
            ranked = [c for cid in ("BRA-A", "BRA-B", "BRA-C", "BRA-D", "BRA-E") for c in cups._ordered(g, cid)
                      if g.w.clubs[c].state == uf and c not in skip and not reserves.is_reserve(g.w, c)]
            out[uf] += [c for c in ranked + pool if c not in out[uf]][:1]
    return out


def draw(teams: dict, n: int, rng) -> list:
    """n groups of the same size, the clubs of a state spread over them."""
    groups, home = [[] for _ in range(n)], {c: uf for uf, clubs in teams.items() for c in clubs}
    for uf, clubs in sorted(teams.items(), key=lambda x: (-(len(x[1]) % n), -len(x[1]), rng.random())):
        for c in rng.sample(clubs, len(clubs)):
            min(groups, key=lambda x: (sum(home[k] == uf for k in x), len(x), rng.random())).append(c)
    return groups


def regional_cup(g, key):
    """Nordeste: four groups of five, A against B and C against D, one-match quarter-finals. Norte and Centro-Oeste: two groups of
    six, one-match semi-finals. Sul-Sudeste: two groups of six, one against the other. All the rest over two matches."""
    from . import extras
    teams = entrants(g, key)
    clubs = [c for x in teams.values() for c in x]
    if len(clubs) != (20 if key == NORTHEAST else 12):
        return None
    rng = random.Random(f"{key}-{g.year}")
    if key == SOUTH:
        groups = [list(x) for x in zip(*teams.values())]          # one club of each state in either group
    else:
        groups = draw(teams, 4 if key == NORTHEAST else 2, rng)
    if len({len(x) for x in groups}) != 1:
        return None
    legs = {NORTHEAST: [1, 2, 2], SOUTH: [2]}.get(key, [1, 2])
    comp = extras._groups_cup(g, key, NAMES[key], "Brazil", clubs, len(groups[0]), 1, 2, legs, groups=groups)
    if key in (NORTHEAST, SOUTH):
        halves = [cross_schedule(groups[i:i + 2], None, rng) for i in range(0, len(groups), 2)]
        comp.stages[0] = ConferenceSeason("Group stage", groups, [sum(day, []) for day in zip(*halves)], 2)
        comp.stages[0].group_names = [f"Group {x}" for x in "ABCD"[:len(groups)]]
    return dates(g, comp, *WHEN[key])


def record(comp, club) -> tuple:
    """(points, goal difference, goals) of a club over a whole cup; a shoot-out is a draw."""
    pts = diff = goals = 0
    for f in comp.fixtures:
        if f.played and club in (f.home, f.away):
            a, b = (f.home_goals, f.away_goals) if f.home == club else (f.away_goals, f.home_goals)
            pts, diff, goals = pts + (3 if a > b else a == b), diff + a - b, goals + a
    return pts, diff, goals


def final(g):
    """The Copa Verde: once the Copa Norte and the Copa Centro-Oeste have a champion, the two meet a week later, home and
    away, straight to penalties if level. The better record of the two cups hosts the second match."""
    from . import cupgoals, extras, messages
    cups = [g.comps.get(NORTH), g.comps.get(MIDWEST)]
    if VERDE in g.comps or not all(cups) or g.date >= date(g.year, 12, 1) or getattr(g, "replay", None):
        return
    pair = [(record(c, c.champion()), c.champion()) for c in cups if c.champion()]
    if len(pair) < 2:
        return
    clubs = [c for _, c in sorted(pair, reverse=True)]
    comp = extras._ko_cup(g, VERDE, NAMES[VERDE], "Brazil", clubs, [2], draw="open")
    comp.stages[0].rules[0]["host"] = "higher"
    first = g.date + timedelta(7)
    comp.kind = "cup"
    extras._date(g, comp, [(first, False), (first + timedelta(3), True)], conf="CONMEBOL")
    g.comps[VERDE] = comp
    space(g)
    cupgoals.sync(g)
    home, away = (g.w.clubs[c].name for c in clubs)
    g.news.append(f"{g.date}: {home} and {away} will play the final of the Copa Verde.")
    if g.user in clubs:
        messages.note(g, "history", f"The champions of the Copa Norte and the Copa Centro-Oeste meet for the Copa Verde: "
                      f"{away} at home first, {home} at home in the second match. If it is level, penalties decide.",
                      subject="Copa Verde: you are in the final", news=False)


def redraw(g) -> list:
    """After the optional tournaments changed, or in a season drawn before these cups existed: the regional cups that have not
    begun are drawn (again) when one is missing or has a club with an international competition. Returns their ids."""
    from . import women
    out = []
    if women.women(g) or "BRA-RJ-1" not in g.members or getattr(g, "live", None):
        return out
    skip = abroad(g)
    for key in STATES:
        old = g.comps.get(key)
        if g.date >= date(g.year, 3, 15) or (old and (any(f.played for f in old.fixtures) or not skip.intersection(old.clubs))):
            continue
        new = regional_cup(g, key)
        if new:
            g.comps[key] = new
            out.append(key)
    return out


def dates(g, comp, start, end):
    from . import extras
    comp.kind = "cup"
    extras._date(g, comp, extras._spread(date(g.year, *start), date(g.year, *end), sum(comp.slots())), conf="CONMEBOL")
    return comp


def federation(g, key):
    """A state or regional cup of the federations, drawn and dated, without the clubs that stay out (fm/entries.py), or None."""
    from . import entries, extras
    if key in STATES:
        return regional_cup(g, key)
    away = entries.out(g, key)
    if key == RIO:
        comp = knockout(g, RIO, rio_field(g, away=away))
        return comp and dates(g, comp, (6, 24), (10, 22))
    blocked = set(g.members.get("BRA-A", []) + g.members.get("BRA-B", [])) | away
    if key == SP:
        sp = field(g, "SP", blocked)[:23]
        if len(sp) < 16:
            return None
        # West to coast. Keep neighbouring towns together as the field changes with promotion.
        corridors = [
            "Presidente Prudente|Araçatuba|Votuporanga|São José do Rio Preto|Marília|Lins|Bauru|Monte Azul Paulista",
            "Catanduva|Sertãozinho|Ribeirão Preto|Franca|Araraquara|São Carlos|Rio Claro|Piracicaba|Limeira",
            "Capivari|Santa Bárbara d'Oeste|Americana|Campinas|Indaiatuba|Itu|Sorocaba|Jundiaí|Bragança Paulista",
            "Taubaté|São José dos Campos|Guarulhos|Osasco|São Paulo|Santo André|Diadema|São Bernardo do Campo|Santos"]
        order = {x:i for i,x in enumerate("|".join(corridors).split("|"))}
        towns = sorted(sp, key=lambda c: order.get(g.w.clubs[c].city, len(order)))
        groups = [towns[i*len(sp)//4:(i+1)*len(sp)//4] for i in range(4)]
        return dates(g, extras._groups_cup(g, SP, NAMES[SP], "Brazil", sp, 6, 2, 4, [2], groups=groups), (5, 28), (11, 8))
    if key == RS:
        rs = field(g, "RS", blocked)[:8]
        if len(rs) >= 4:
            return dates(g, extras._groups_cup(g, RS, NAMES[RS], "Brazil", rs, len(rs), 1, 4, [2]), (9, 1), (12, 5))
    return None


def build(g):
    from . import women
    if women.women(g) or "BRA-RJ-1" not in g.members:
        return
    for key in (RIO, SP, RS, *STATES):
        comp = federation(g, key)
        if comp:
            g.comps[key] = comp


def opening(g):
    from . import entries, extras, women
    if women.women(g):
        return
    skip = entries.out(g, OPEN) | {c for k in ("BRA-A", "BRA-B", "BRA-C", "BRA-D", "BRA-E") for c in g.members.get(k, [])}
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


def champions(g) -> dict:
    """cup -> the last champion of each regional cup, for the Copa do Brasil's third round: in a career's first season the real
    ones of 2026. A cup nobody has won yet (older saves) is not there."""
    berths = getattr(g, "regional_places", None)
    if berths:
        return dict(berths.get("won") or {SOUTH: c for c in berths.get("third", [])[:1]})
    if g.history:
        return {}
    named = {(c.name, c.state): c.id for c in g.w.clubs.values() if c.country == "Brazil"}
    return {k: named[x] for k, x in CHAMPIONS_2026.items() if x in named}


def places(g, rankings):
    """Freeze qualifiers before membership changes. The champion chooses, the runner-up gets the other berth."""
    choice = getattr(g, "regional_choice", {})
    won = {k: rankings[k][0] for k in STATES if rankings.get(k)}
    out = {"D": [], "cup": [], "third": list(won.values()), "won": won}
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


def space(g, first: bool = False):
    """Final pass after regular and optional draws. Only move the federation events.
    Keep the Início bracket together, including the rounds that have yet to be drawn.
    first: before the optional tournaments are placed (fm/extraspacing.py); their matches still to play are not in the way
    then, they fit in around these."""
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
                if not (first and getattr(c, "kind", None) == "extra" and not f.played and f.date and f.date > g.date):
                    mark(f)
        else:
            for f in c.fixtures:
                if f.played or f.date <= g.date:
                    mark(f)
    for f in getattr(g, 'friendlies', []):
        mark(f)
    for key in (OPEN, NORTHEAST, NORTH, MIDWEST, SOUTH, VERDE, RIO, SP, RS, OPG):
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
