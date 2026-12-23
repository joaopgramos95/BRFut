"""Fixture spacing: a club never plays two competitive matches less than MIN_GAP days apart (a match on day 1, the
next one on day 4 at the earliest). Friendlies do not count.

Every competition picks its own dates (structure.pick_dates), so a club in several of them can be booked twice in
a few days. `resolve` looks at every club's matches; where two are too close, the one of the competition with less
say over the calendar is moved (as federations do: the continental cups keep their dates, then the national cups,
then the leagues, then the state championships), to the nearest day that keeps both its clubs MIN_GAP days from
any other match. A moved match stays inside its competition's schedule: never before tomorrow, never past the
competition's last date, never so late that it would hold up a later stage or knockout round (which is drawn only
when this one is complete), never on an international break the competition stops for, and the legs of a tie
keep their order. A match with no such day keeps its date.

Run when the season's competitions are drawn, whenever new matches appear (knockout rounds, later stages, play-offs),
and once on loading an older save.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, timedelta

MIN_GAP = 3
PRIORITY = {"continental": 4, "playoff": 3, "cup": 3, "league": 2, "state": 1}
SEARCH = 120         # days either way (a big club's next free midweek can be two months off)
LEAGUE_EXTRA = 21    # days a league match may be put back beyond the league's last round


def _count(g) -> int:
    return sum(len(c.fixtures) for k, c in g.comps.items() if k != "REPLAY")


def _exclude(g, cid, comp, cache):
    if cid not in cache:
        from . import intl
        try:
            cache[cid] = intl.club_exclude(g, cid, comp.kind, intl.comp_conf(g, cid, comp))
        except Exception:
            cache[cid] = set()
    return cache[cid]


def _bounds(g, comp, f, today: date):
    """The days a match may move to: (first, last)."""
    from .competition import Barrage, KnockoutStage, RoundRobinStage
    flat = [d for ds in comp.dates for d in ds if d]
    hi = max(flat + [f.date])
    st = comp.stages[f.stage] if f.stage < len(comp.stages) else None
    if comp.kind in ("league", "state") and f.stage == len(comp.stages) - 1 and isinstance(st, RoundRobinStage):
        # a league's postponed matches may follow its last round (as clubs in the late cup rounds do), up to
        # LEAGUE_EXTRA days, by 28 December, and before any play-off that waits for this league
        hi = max(hi, min(hi + timedelta(LEAGUE_EXTRA), date(hi.year, 12, 28)))
        for b in g.comps.values():
            if isinstance(b, Barrage) and comp.id in (b.upper, b.lower) and b.dates and b.dates[0]:
                hi = min(hi, min(b.dates[0]) - timedelta(MIN_GAP))
        hi = max(hi, f.date)
    # a later stage still to be drawn needs this one complete
    for j in range(f.stage + 1, len(comp.stages)):
        if not comp.stages[j].fixtures and j < len(comp.dates) and comp.dates[j]:
            hi = min(hi, min(comp.dates[j]) - timedelta(MIN_GAP))
    siblings = []
    if isinstance(st, KnockoutStage):
        dates = getattr(st, "_dates", []) or []
        nxt = sum(st.round_legs(k) for k in range(f.round + 1))
        if nxt < len(dates) and f.round + 1 < st.n_rounds:
            hi = min(hi, dates[nxt] - timedelta(MIN_GAP))
        if f.tie is not None:
            siblings = sorted((m for m in st.fixtures if m.round == f.round and m.tie == f.tie), key=lambda m: m.date)
    lo = today + timedelta(1)
    if siblings:
        k = next(i for i, m in enumerate(siblings) if m is f)
        if k > 0:
            lo = max(lo, siblings[k - 1].date + timedelta(1))
        if k + 1 < len(siblings):
            hi = min(hi, siblings[k + 1].date - timedelta(1))
    return lo, hi


def _reserved(g) -> dict:
    """club -> the days of a knockout round not drawn yet that the club may still play (the clubs through, those
    entering then and those of the round being played that are not out): a match moved elsewhere keeps off them."""
    from .competition import KnockoutStage
    out = defaultdict(set)
    for cid, comp in g.comps.items():
        if cid == "REPLAY" or getattr(comp, "kind", None) == "extra":       # the optional tournaments fit in around the rest (fm/extraspacing.py)
            continue
        for st in comp.stages:
            if not isinstance(st, KnockoutStage) or getattr(st, "winner", None) or not st.fixtures:
                continue
            r = max(f.round for f in st.fixtures) + 1
            if r >= st.n_rounds:
                continue
            dates = getattr(st, "_dates", []) or []
            k = sum(st.round_legs(j) for j in range(r))
            days = [d for d in dates[k:k + st.round_legs(r)] if d]
            if not days:
                continue
            clubs = {c for f in st.fixtures if f.round == r - 1 for c in (f.home, f.away)}
            clubs |= set(getattr(st, "alive", None) or [])
            entries = getattr(st, "entries", None)
            if entries and r < len(entries):
                clubs |= {c for c in entries[r] if not c.startswith("?")}
            if len(st.eliminated) >= r > 0:
                clubs -= set(st.eliminated[r - 1])
            for c in clubs:
                out[c].update(days)
    return out


def resolve(g, news: bool = True) -> int:
    """Move matches until no club plays twice within MIN_GAP days (where a day can be found). Returns the moves."""
    today = g.date
    where = {}                                    # id(fixture) -> (cid, comp)
    days = defaultdict(Counter)                   # club -> match days
    mine = defaultdict(list)                      # club -> its fixtures
    for cid, comp in g.comps.items():
        if cid == "REPLAY" or getattr(comp, "kind", None) == "extra":       # the optional tournaments fit in around the rest (fm/extraspacing.py)
            continue
        for f in comp.fixtures:
            if f.date is None:
                continue
            # A self-fixture appears twice on one calendar. Moving it can never
            # separate the entries, so fail before entering the rescheduling loop.
            if f.home == f.away:
                raise ValueError(f"Invalid fixture in {cid}: {f.home} is on both sides.")
            where[id(f)] = (cid, comp)
            for c in (f.home, f.away):
                days[c][f.date] += 1
                mine[c].append(f)
    if not where:
        return 0
    cache: dict = {}
    held = _reserved(g)

    def blockers(c, d, f) -> list:
        """c's other matches within MIN_GAP days of day d."""
        return [m for m in mine[c] if m is not f and abs((m.date - d).days) < MIN_GAP]

    def free(c, d, f) -> bool:
        if any(abs((x - d).days) < MIN_GAP for x in held.get(c, ())):
            return False
        for k in range(-(MIN_GAP - 1), MIN_GAP):
            dd = d + timedelta(k)
            n = days[c].get(dd, 0) - (1 if dd == f.date else 0)
            if n > 0:
                return False
        return True

    def movable(f) -> bool:
        return not f.played and f.date > today

    def put(f, d):
        for c in (f.home, f.away):
            days[c][f.date] -= 1
            days[c][d] += 1
        f.date = d

    def candidates(f):
        cid, comp = where[id(f)]
        lo, hi = _bounds(g, comp, f, today)
        skip = _exclude(g, cid, comp, cache)
        for k in range(1, SEARCH + 1):
            for d in (f.date + timedelta(k), f.date - timedelta(k)):     # postpone first, then bring forward
                if lo <= d <= hi and d not in skip:
                    yield d

    def note(f, old):
        if news and g.user in (f.home, f.away) and old != f.date:
            cid, comp = where[id(f)]
            cl = g.w.clubs
            from . import messages
            messages.note(g, "competitions", f"{comp.name}: {cl[f.home].name} v {cl[f.away].name} moved from "
                          f"{old:%d %b} to {f.date:%d %b} (no club plays twice in {MIN_GAP} days).",
                          subject=f"Match moved: {cl[f.home].name} v {cl[f.away].name}")

    def move(f, bump: bool = True) -> bool:
        """To the nearest free day; failing that (bump), to the nearest day where only matches of lesser
        competitions are in the way, if those can all be moved to free days themselves."""
        old = f.date
        for d in candidates(f):
            if free(f.home, d, f) and free(f.away, d, f):
                put(f, d)
                if bump:                         # a match pushed aside is reported by the one that pushed it
                    note(f, old)
                return True
        if not bump:
            return False
        mine_rank = PRIORITY.get(where[id(f)][1].kind, 2)
        for d in candidates(f):
            bl = {id(m): m for c in (f.home, f.away) for m in blockers(c, d, f)}
            if not bl or any(not movable(m) or PRIORITY.get(where[id(m)][1].kind, 2) >= mine_rank for m in bl.values()):
                continue
            undo = [(m, m.date) for m in bl.values()]
            put(f, d)
            if all(move(m, bump=False) for m in bl.values()):
                note(f, old)
                for m, was in undo:
                    note(m, was)
                return True
            for m, was in undo:                  # put everything back
                if m.date != was:
                    put(m, was)
            put(f, old)
        return False

    def rank(f):
        cid, comp = where[id(f)]
        return (PRIORITY.get(comp.kind, 2), -f.date.toordinal())       # the lesser and later match gives way

    moves = 0
    for c in list(mine):
        fs = mine[c]
        changed = True
        while changed:
            changed = False
            fs.sort(key=lambda f: f.date)
            for a, b in zip(fs, fs[1:]):
                if (b.date - a.date).days >= MIN_GAP:
                    continue
                for f in sorted((x for x in (a, b) if movable(x)), key=rank):
                    if move(f):
                        moves += 1
                        changed = True
                        break
                if changed:
                    break
    _drop_clashing_friendlies(g, days, news)
    from . import extraspacing
    extraspacing.space(g, news)                   # the optional tournaments, around the matches just placed
    g.spacing_count = _count(g)
    return moves


def _drop_clashing_friendlies(g, days, news):
    keep = []
    for f in getattr(g, "friendlies", []):
        if not f.played and f.date > g.date and any(days[c].get(f.date, 0) for c in (f.home, f.away)):
            if news:
                g.news.append(f"{g.date}: the friendly on {f.date:%d %b} is called off (a competitive match that day).")
            continue
        keep.append(f)
    if getattr(g, "friendlies", None) is not None and len(keep) != len(g.friendlies):
        g.friendlies[:] = keep


def after_day(g):
    """New matches since the last pass (knockout draws, later stages, play-offs): space them out too."""
    if _count(g) != getattr(g, "spacing_count", None):
        resolve(g)
