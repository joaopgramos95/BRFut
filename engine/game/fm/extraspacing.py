"""The optional tournaments' dates (fm/extras.py), as far from the regular matches as the calendar allows.

fm/spacing.py places the regular matches first (never two of a club within MIN_GAP days); they never move for an
optional one. Then `space` looks at every optional match still to play and gives it the best day near its own:

  * never on the day of another match of either club, while any other day is open to it;
  * then the days that leave both clubs the longest rest before and after: every other match of theirs within
    REACH days costs, the closer the more (NEAR: a regular match, OTHER: another optional one or a friendly). The
    day of a regular cup round the club may still reach counts too, for less (MAYBE);
  * at equal rest, the day nearest the one it had.

A match stays inside its tournament's schedule: a group match between the group stage's first week and GAP days
before the knockout; a knockout match within WINDOW days of its round's own date, the legs in order and GAP days
apart, and GAP days before the next round; never on a break the clubs stop for (intl.club_exclude), nor after 20
December. A match already announced only moves for a real gain (WORTH) and with NOTICE days' notice, unless a
regular match has landed on its very day.

Run with every pass of spacing.resolve (the season's draw, and whenever new matches appear), and once on loading an
older save.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

GAP = 3
WINDOW = 21
NOTICE = 3
WORTH = 8.0
NEAR = {0: 1000.0, 1: 100.0, 2: 30.0, 3: 8.0, 4: 3.0, 5: 1.0}        # a regular match so many days away
OTHER = {0: 1000.0, 1: 60.0, 2: 15.0, 3: 3.0, 4: 1.0}                # another optional match, or a friendly
MINE = 2.0                                                            # the user's club counts double
MAYBE = 0.35                                                          # a round the club may still reach
DRIFT = 0.02                                                          # each day away from the date it had,
FAR, FAR_DRIFT = 10, 0.3                                              # and beyond ten days (the rounds keep their order)


def _drift(k: int) -> float:
    k = abs(k)
    return DRIFT * k + FAR_DRIFT * max(0, k - FAR)


def _extra(cid, comp) -> bool:
    return getattr(comp, "kind", None) == "extra"


def _possible(g) -> dict:
    """club -> the days of regular knockout rounds and later stages not drawn yet that it may still play."""
    from .competition import KnockoutStage
    out = defaultdict(set)
    for cid, comp in g.comps.items():
        if cid == "REPLAY" or _extra(cid, comp):
            continue
        for j, st in enumerate(comp.stages):
            days = comp.dates[j] if j < len(comp.dates) else []
            clubs = comp.clubs
            if st.fixtures:
                if not isinstance(st, KnockoutStage) or getattr(st, "winner", None):
                    continue
                r = max(f.round for f in st.fixtures) + 1
                days = (getattr(st, "_dates", None) or [])[sum(st.round_legs(k) for k in range(r)):]
                out_ = {c for lost in st.eliminated for c in lost}
                clubs = [c for c in (getattr(st, "clubs", None) or comp.clubs) if c not in out_]
            for c in clubs:
                out[c].update(d.toordinal() for d in days if d)
    return out


def _limits(comp, f, today: int, last: int, window: int = WINDOW):
    """The days the match may have (ordinals): (first, last)."""
    from .competition import KnockoutStage
    st = comp.stages[f.stage]
    own = [d.toordinal() for d in comp.dates[f.stage] if d]
    if not isinstance(st, KnockoutStage):
        lo = min(own) - 7
        nxt = [d for ds in comp.dates[f.stage + 1:] for d in ds if d]
        hi = min(nxt).toordinal() - GAP if nxt else max(own) + 14
        return max(lo, today), min(hi, last)
    slot = sum(st.round_legs(k) for k in range(f.round))
    legs = sorted((m for m in st.fixtures if m.round == f.round and m.tie == f.tie), key=lambda m: m.decisive)
    k = next(i for i, m in enumerate(legs) if m is f)
    dates = [d.toordinal() for d in st._dates]
    lo, hi = dates[slot + k] - window, dates[slot + k] + window
    if k:
        lo = max(lo, legs[k - 1].date.toordinal() + GAP)
    if k + 1 < len(legs):
        hi = min(hi, legs[k + 1].date.toordinal() - GAP)
    after = slot + st.round_legs(f.round)
    if after < len(dates):
        hi = min(hi, dates[after] - GAP)
    return max(lo, today), min(hi, last)


def space(g, news: bool = True) -> int:
    """Give the optional matches still to play their best days. Returns the moves."""
    from . import regional
    g.extras_spaced = True
    mine = [(cid, comp) for cid, comp in g.comps.items() if _extra(cid, comp)]
    today = g.date.toordinal()
    from . import intl, nations
    skip = {}                                                  # the days each competition's clubs stop
    for cid, comp in mine:
        conf = comp.country if comp.country in ("UEFA", "CONMEBOL") else nations.conf_of_country(comp.country)
        skip[cid] = {d.toordinal() for d in intl.club_exclude(g, cid, "extra", conf)}
    todo = []
    for cid, comp in mine:
        for f in comp.fixtures:
            if f.date and not f.played and (f.date.toordinal() > today or
                                            f.date.toordinal() == today and today in skip[cid]):
                todo.append((cid, comp, f))
    if not todo:
        regional.space(g)
        return 0
    regional.space(g, first=True)                              # the CBF's cups choose their days first
    concerned = {c for _, _, f in todo for c in (f.home, f.away)}
    fixed = {c: defaultdict(float) for c in concerned}         # club -> day -> what the regular matches cost
    other = {c: defaultdict(float) for c in concerned}         # the same for optional matches and friendlies

    def mark(table, c, d, costs, w=1.0):
        t = table.get(c)
        if t is not None:
            for k, x in costs.items():
                t[d + k] += w * x
                if k:
                    t[d - k] += w * x

    for cid, comp in g.comps.items():
        if cid != "REPLAY" and not _extra(cid, comp):
            for f in comp.fixtures:
                if f.date and f.date.toordinal() > today - 6:
                    for c in (f.home, f.away):
                        mark(fixed, c, f.date.toordinal(), NEAR)
    for c, days in _possible(g).items():
        for d in days:
            mark(fixed, c, d, NEAR, MAYBE)
    for f in [f for _, comp in mine for f in comp.fixtures] + list(getattr(g, "friendlies", None) or []):
        if f.date and f.date.toordinal() > today - 6:
            for c in (f.home, f.away):
                mark(other, c, f.date.toordinal(), OTHER)

    last = date(g.year, 12, 20).toordinal()
    was = {id(f): f.date for _, _, f in todo}
    known = {id(f) for _, _, f in todo if getattr(f, "announced", False)}

    def cost(f, d) -> float:
        return sum((fixed[c].get(d, 0.0) + other[c].get(d, 0.0)) * (MINE if c == g.user else 1.0)
                   for c in (f.home, f.away))

    for _ in range(4):
        moved = 0
        for cid, comp, f in todo:
            now = f.date.toordinal()
            told = id(f) in known
            soon = told and now < today + NOTICE
            for c in (f.home, f.away):                          # take the match itself off the calendar
                mark(other, c, now, OTHER, -1.0)
            here = cost(f, now) + (10 * NEAR[0] if now in skip[cid] else 0.0)     # on a break: it has to move
            best = now
            if soon and here < NEAR[0]:                         # too late to move it, but for a clash on the day
                pass
            elif here > (getattr(f, "settled", 0.0) + 1.0 if told and now == was[id(f)].toordinal() else 0.5):
                lo, hi = _limits(comp, f, today + (NOTICE if told and not soon else 2), last,
                                 WINDOW if now not in skip[cid] else 90)          # a break can last six weeks
                home = was[id(f)].toordinal()
                top = here + _drift(now - home) - (WORTH if told and now == home else 0.5)
                for d in range(lo, hi + 1):
                    if d != now and d not in skip[cid]:
                        x = cost(f, d) + _drift(d - home)
                        if x < top:
                            best, top = d, x
            for c in (f.home, f.away):
                mark(other, c, best, OTHER)
            if best != now:
                f.date = date.fromordinal(best)
                moved += 1
        if not moved:
            break
    moves = [(comp, f) for _, comp, f in todo if f.date != was[id(f)]]
    for _, _, f in todo:                          # looked at again only when its clubs' calendars get tighter
        f.announced = True
        d = f.date.toordinal()
        f.settled = cost(f, d) - 2 * OTHER[0] * (1 if g.user not in (f.home, f.away) else 1.5)
    if news:
        _tell(g, [(comp, f, was[id(f)]) for comp, f in moves if id(f) in known and g.user in (f.home, f.away)])
    regional.space(g)
    return len(moves)


def ensure(g):
    """A save from before the optional matches were spaced out: once, on loading it."""
    if getattr(g, "extras_spaced", False):
        return
    for cid, comp in g.comps.items():
        if _extra(cid, comp):
            for f in comp.fixtures:
                f.announced = True
    space(g)


def _tell(g, moves):
    from . import messages
    cl = g.w.clubs
    for comp, f, old in moves:
        messages.note(g, "competitions", f"{comp.name}: {cl[f.home].name} v {cl[f.away].name} moved from "
                      f"{old:%d %b} to {f.date:%d %b} (further from your other matches).",
                      subject=f"Match moved: {cl[f.home].name} v {cl[f.away].name}")
