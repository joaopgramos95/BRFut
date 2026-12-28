"""The club's daily life: one place that calls, on its day, everything that is neither a match nor a transfer: training by the
day (fm/camp.py), the dressing room (fm/room.py), members (fm/members.py), staff, budgets and loans (fm/budgets.py), the owners'
vision, partners, pitches, the awards of the week and the month and the draws (fm/roundup.py), the U20 national teams and
the reserve league. A fault in one of them is printed and never stops the calendar."""
from __future__ import annotations

import traceback


def _do(f, *a):
    try:
        return f(*a)
    except Exception:
        traceback.print_exc()


def _on(g) -> bool:
    return bool(g.user) and g.user in g.w.clubs and not getattr(g, "replay", None)


def mark(g, what: str | None = None):
    """The first of the month: how much each thing has just moved the user's money (what=None: start counting)."""
    if not _on(g):
        return
    now = g.w.clubs[g.user].money
    m = getattr(g, "_mgr_paid", None)
    if what is None or m is None:
        g._mgr_paid = {"at": now}
        return
    m[what] = m.get(what, 0.0) + now - m["at"]
    m["at"] = now


def daily(g):
    if getattr(g, "replay", None):
        return
    from . import budgets, camp, deadline, members, resleague, roundup, staff, stadium, u20nat, vision, weather
    first = g.date.day == 1
    if first:
        _do(weather.monthly, g)
        _do(roundup.monthly, g)
    _do(u20nat.daily, g)
    if not _on(g):
        return
    from datetime import timedelta
    from .market import window_end
    land = g.w.clubs[g.user].country
    if window_end(g.date + timedelta(1), land) == g.date + timedelta(1):          # tomorrow the calendar stops for it
        from . import messages
        d = (g.date + timedelta(1)).isoformat()
        messages.post(g, "transfers", "Transfer deadline day", "The window closes at midnight. You can follow the last day hour by hour.", {"kind": "deadline", "ref": d}, day=d)
    if deadline.pending(g):                      # the calendar went past it (the season played out alone)
        _do(deadline.finish, g)
    _do(vision.state, g)
    _do(budgets.state, g)
    _do(camp.daily, g)
    _do(resleague.daily, g)
    _do(roundup.draws, g)
    if first:
        paid = dict(getattr(g, "_mgr_paid", None) or {})
        paid.pop("at", None)
        mark(g)
        paid["members"] = _do(members.monthly, g) or 0.0
        # Member dues only. Season tickets, including mid-season sales, are gate income.
        from . import economy
        if paid["members"] > 0:
            c = g.w.clubs[g.user]
            cost = economy.operating_cost(c, members.monthly_dues(g))
            c.money -= cost
            paid["overhead"] = paid.get("overhead", 0.0) - cost
        mark(g, "x")
        before = g.w.clubs[g.user].money
        _do(staff.monthly, g)
        paid["wages"] = paid.get("wages", 0.0) + g.w.clubs[g.user].money - before
        _do(stadium.ground_monthly, g)
        _do(budgets.monthly, g, paid)
        g._mgr_paid = None


def weekly(g):
    if getattr(g, "replay", None):
        return
    from . import camp, members, room, roundup, staff
    _do(roundup.weekly, g)
    if _on(g):
        for m in (camp, members, room, staff):
            _do(m.weekly, g)


def after_match(g, comp, f, m, res, i: int):
    """The user's match is over (fm/bigday.after)."""
    from . import clauses, press
    mine, theirs = (f.home_goals, f.away_goals) if i == 0 else (f.away_goals, f.home_goals)
    _do(press.result, g, mine > theirs, mine < theirs)
    _do(press.after, g, f, m, res)
    _do(clauses.after_match, g, comp, f, res)


def season_end(g, rankings, champions, relegated, promoted):
    from . import budgets, clauses, vision
    for club in set(champions.values()):
        _do(clauses.title_won, g, club)
    if _on(g):
        _do(vision.season_end, g, rankings, champions, relegated, promoted)
        _do(budgets.season_end, g)


def season_start(g):
    from . import budgets, clauses, partners, u20nat, vision
    _do(u20nat.season_start, g)
    if _on(g):
        for f in (partners.season_start, clauses.season_start, budgets.half, vision.season_start):
            _do(f, g)


def begin(g):
    """A new career: what the owners expect, the season's budgets, the members."""
    from . import budgets, members, vision
    if not g.user:
        return
    for f in (vision.state, budgets.state, members.state):
        try:
            f(g)
        except Exception:                                    # noqa: BLE001
            traceback.print_exc()
