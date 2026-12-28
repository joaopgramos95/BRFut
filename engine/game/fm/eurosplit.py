"""Europe's season runs from August to May, the rest of the world's from January to December.

The game year stays the calendar year: ages, contracts, budgets, sponsors and the year-end review all turn over
on 31 December, as before. European competitions (the leagues, national cups and play-offs of the UEFA countries,
the Champions League, Europa League and Conference League, the UEFA Super Cup) are drawn instead on 1 July
(CLOSE_DAY) for the season from August to the next May, and carry over New Year (`euro_split` on the
competition). On the next 1 July they close: their tables settle promotion, relegation and next season's UEFA
places at once, the board judges a European club's season, and the new European season is drawn. The closed
competitions are kept (g.euro_closed) and join the year-end review of 31 December, which archives them and counts
their titles with the year's others.

A career switches over in g.euro_split_from: the European competitions of the season before still run from
January to December; that year there are none from January to July, and the first August-May season starts that
August. (Saves from before this module, and new games, switch the year after the one they are in.)
"""
from __future__ import annotations

from datetime import date, timedelta

from . import nations as N

CLOSE_DAY = (7, 1)
UEFA_CUPS = ("CHAMPIONS", "EUROPA", "CONFERENCE")
SUPER_CUP = "SUPERCUP-UEFA"
# (start month-day, end month-day of the next year, primary weekdays, secondary weekdays); Monday = 0
LEAGUE_WINDOW = ((8, 9), (5, 24), {5}, {2})
CONT_WINDOW = ((9, 15), (5, 31), {1}, {2})
BARRAGE_WINDOW = ((5, 27), (6, 10), {2, 6}, {3, 5})
SUPER_CUP_DAYS = ((8, 11), (8, 14))
MARCH_WINDOW = ((3, 19), (3, 31))      # the next year's March international window (not drawn yet in July)


def active(g, year: int = None) -> bool:
    y = g.year if year is None else year
    start = getattr(g, "euro_split_from", None)
    return start is not None and y >= start


def ensure(g):
    """Older saves and new games: Europe switches over the year after the current one."""
    if getattr(g, "euro_split_from", None) is None:
        g.euro_split_from = g.year + 1
    if not hasattr(g, "euro_closed"):
        g.euro_closed = {}
        g.euro_moves = {"relegated": set(), "promoted": set()}


def carried(comp) -> bool:
    return bool(comp is not None and getattr(comp, "euro_split", False))


def uefa_country(country: str) -> bool:
    return bool(country) and N.conf_of_country(country) == "UEFA"


def euro_league(g, cid: str) -> bool:
    info = g.w.comps.get(cid)
    return bool(info and info.kind in ("league", "state") and uefa_country(info.country))


def is_euro(g, cid: str, comp=None) -> bool:
    """A competition that plays Europe's August-May season."""
    from . import cups, structure
    base = cid.split("#")[0]
    if base in UEFA_CUPS or base == SUPER_CUP or base in ("W-CHAMPIONS", "W-EUROPACUP"):
        return True
    if base.startswith("PO-"):
        return base[3:] in structure.BARRAGES
    if base in cups.CUPS:
        return uefa_country(cups.CUPS[base]["country"])
    if base in g.w.comps:
        return euro_league(g, base)
    return False


def season_champion(g, cid: str):
    """(known, club) for the latest finished edition of a competition: this year's; while a new European season
    is under way, the one that closed in July; in the switch-over year, last year's (g.history). known=False: the
    competition is still being played (or is not in this world)."""
    comp = g.comps.get(cid)
    if comp is not None and not carried(comp):
        return (True, comp.champion()) if comp.finished() else (False, None)
    done = getattr(g, "euro_closed", {}).get(cid)
    if done is not None:
        return True, done.champion()
    if comp is None and active(g) and is_euro(g, cid) and g.history:
        return True, g.history[-1]["champions"].get(cid)
    return False, None


def exclude(g, cid: str, comp) -> set:
    """The days a European competition drawn in July avoids: this year's international windows (intl.py) and the
    next March's, and next June's Confederations Cup (fm/extras.py), if there is one."""
    from . import extras, intl
    out = set(intl.club_exclude(g, cid, comp.kind, intl.comp_conf(g, cid, comp)))
    out.add(date(g.year, 12, 31))           # the year turns over that day (Game.end_season)
    a = date(g.year + 1, *MARCH_WINDOW[0])
    out |= {a + timedelta(k) for k in range((date(g.year + 1, *MARCH_WINDOW[1]) - a).days + 1)}
    if extras.confed_due(g, g.year + 1):
        a = date(g.year + 1, *extras.CONFED_WINDOW[0]) - timedelta(intl.CAMP_DAYS)
        out |= {a + timedelta(k) for k in range((date(g.year + 1, *extras.CONFED_WINDOW[1]) - a).days + 1)}
    return out


# ------------------------------------------------------------------------------------------------ 1 July
def midyear(g):
    """Close the European season that ends now, then draw the next one."""
    ensure(g)
    closed = {cid: c for cid, c in g.comps.items() if carried(c)}
    if closed:
        close(g, closed)
    draw(g)


def close(g, closed: dict):
    from . import confidence, jobs, messages, morale, structure, season as S
    from .competition import Barrage
    for cid in closed:
        del g.comps[cid]
        closed[cid].euro_split = False
    rankings = {cid: comp.ranking() for cid, comp in closed.items()}
    titles = S.all_titles(closed)
    champions = {k: w for k, _, w in titles}
    g.prev_rankings.update(rankings)
    swaps = [c.swap() for c in closed.values() if isinstance(c, Barrage) and c.swap()]
    old = g.members
    g.members = S.next_members(g.members, rankings, g.w, swaps)
    relegated = S.relegated_clubs(old, g.members)
    promoted = {c for upper, lower, _ in structure.promotion_rules(set(old))
                for c in (set(old.get(lower, [])) & set(g.members.get(upper, []))) - set(old.get(upper, []))}
    g.euro_closed.update(closed)
    g.euro_moves["relegated"] |= relegated
    g.euro_moves["promoted"] |= promoted
    names = {k: n for k, n, _ in titles}
    for key, club in champions.items():
        c = g.w.clubs.get(club)
        if c:
            g.news.append(f"{g.date}: {c.name} win the {names.get(key, key)}.")
    morale.season_end(g, champions, relegated, promoted)
    from . import challenges
    challenges.on_season(g, closed, rankings, f"{g.year - 1}/{str(g.year)[2:]}")
    if g.user:
        verdict = confidence.season_end(g, rankings, champions, relegated, promoted)
        c = confidence.state(g)
        c["objectives"] = [o for o in c["objectives"] if o["comp"] not in rankings]
        g.news += verdict
        if verdict:
            messages.post(g, "board", f"The board's verdict on the European season {g.year - 1}/{str(g.year)[2:]}",
                          " ".join(x.split(": ", 1)[1] if x[:4].isdigit() else x for x in verdict))
            confidence.check(g, season_end_=True)
            if getattr(g, "pending_sack", False):
                g.pending_sack = False
                jobs.sacked(g)


def draw(g):
    """The European competitions of the season from August to next May."""
    from . import cups, intl, leaguemodes, spacing, structure
    from .competition import Barrage, Competition, KnockoutStage
    from .world import seeded
    new = {}
    state_of = {c.id: c.state for c in g.w.clubs.values()}
    for cid, clubs in g.members.items():
        if not euro_league(g, cid):
            continue
        info = g.w.comps[cid]
        playable = [c for c in clubs if c in g.w.clubs]
        new[cid] = structure.build(cid, info.name, info.country, seeded(g.w, playable), info.kind, g.rng, state_of,
                                   name_of=g._club_name, playoffs=leaguemodes.on(g.w, "playoffs"))
    before = set(g.comps)
    g._add_continental(region="UEFA")
    for cid in [k for k in g.comps if k not in before]:
        new[cid] = g.comps.pop(cid)
    # the cups see this season's leagues and continental entrants (cups.select reads g.comps)
    g.comps.update(new)
    national = {}
    with cups.real_dates():
        for cup_id, spec in cups.mine(g).items():
            if not uefa_country(spec["country"]) or \
                    not any(i.country == spec["country"] and i.kind == "league" for i in g.w.comps.values()):
                continue
            comp = cups.build(g, cup_id, spec)
            if comp is not None:
                national[cup_id] = comp
    for cid in new:
        del g.comps[cid]
    champs = {}
    for cid in ("CHAMPIONS", "EUROPA"):
        done = g.euro_closed.get(cid) or (g.history[-1]["champions"].get(cid) if g.history else None)
        champs[cid] = done.champion() if hasattr(done, "champion") else done
    a, b = champs["CHAMPIONS"], champs["EUROPA"]
    if a and b and a != b and a in g.w.clubs and b in g.w.clubs:
        new[SUPER_CUP] = Competition(SUPER_CUP, intl.CLUB_CUPS[SUPER_CUP]["name"], "UEFA", [a, b],
                                     [KnockoutStage("Final", 2, legs=1, final_legs=1)], "cup")
    for cid, comp in new.items():
        if cid == SUPER_CUP:
            window = (SUPER_CUP_DAYS[0], SUPER_CUP_DAYS[1], {1, 2}, {3})
        elif comp.kind == "continental":
            window = CONT_WINDOW
        else:
            window = LEAGUE_WINDOW
        comp.assign_dates(structure.pick_dates(g.year, sum(comp.slots()), window, exclude(g, cid, comp)))
    with cups.real_dates():
        for cid, comp in national.items():
            g.comps.update(new)                 # the cups keep off their leagues' matchdays (cups._busy)
            cups.assign(g, comp, exclude(g, cid, comp))
            for k in new:
                g.comps.pop(k, None)
            new[cid] = comp
    rules = {(u, l): n for u, l, n in structure.promotion_rules(set(g.members))}
    for upper, (name, lower, lower_home) in structure.BARRAGES.items():
        key = "PO-" + upper
        if (upper, lower) not in rules or upper not in new or lower not in new or leaguemodes.on(g.w, "playoffs"):
            continue
        b = Barrage(key, name, new[upper].country, upper, lower, rules[upper, lower], lower_home)
        b.candidates = list(new[upper].clubs) + list(new[lower].clubs)
        b.assign_dates(structure.pick_dates(g.year + 1, 2, BARRAGE_WINDOW, exclude(g, upper, new[upper])))  # next May
        new[key] = b
    for comp in new.values():
        comp.euro_split = True
    g.comps.update(new)
    spacing.resolve(g, news=False)
    if g.user:
        from . import confidence
        c = confidence.state(g)
        c["objectives"] = [o for o in c["objectives"] if "steps" not in o or o["comp"] not in new]
        have = {o["comp"] for o in c["objectives"]}
        c["objectives"] += [o for o in confidence.objectives(g, g.user) if o["comp"] in new and o["comp"] not in have]
        from . import cupgoals
        cupgoals.sync(g)
    g.news.append(f"{g.date}: the European season {g.year}/{str(g.year + 1)[2:]} is drawn: it starts in August.")


# ------------------------------------------------------------------------------------------------ 31 December
def play_leftovers(g):
    """Matches of this year that a European competition still has on 31 December (a match moved there, a day the
    calendar skipped) are played before the year turns over: they would never be played afterwards."""
    for comp in list(g.comps.values()):
        if not carried(comp):
            continue
        todo = [f for f in comp.fixtures if not f.played and f.date.year <= g.year]
        for f in sorted(todo, key=lambda f: f.date):
            g.play(comp, f)
        if todo:
            comp.after_matches()


def year_end_view(g) -> tuple[dict, dict]:
    """(the competitions the year-end review sees: the year's own plus the European ones closed in July, the
    European competitions under way that carry over New Year)."""
    carry = {cid: c for cid, c in g.comps.items() if carried(c)}
    view = {**getattr(g, "euro_closed", {}), **{cid: c for cid, c in g.comps.items() if cid not in carry}}
    return view, carry


def after_year_end(g, carry: dict):
    g.comps = dict(carry)
    g.euro_closed = {}
    g.euro_moves = {"relegated": set(), "promoted": set()}
