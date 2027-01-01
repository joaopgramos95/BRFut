"""Prize money: every round of a cup, group matches won and drawn, and the final position in a league.

due() says what a club has earned in a competition so far; sweep() pays the difference to what it has had, once a day
and at the end of a season, so nothing is paid twice and an older save gets what this season has already earned.
Amounts in EUR. Copa do Brasil, Libertadores and Sul-Americana follow the 2026 tables, the UEFA cups those of 2025/26,
the Brasileirão the 2024 estimates and the Premier League its merit payments of 2024/25; the rest are estimates."""
from __future__ import annotations

from . import finance
from .competition import KnockoutStage, RoundRobinStage

BRL, USD = 1 / 6.0, 1 / 1.16

# round by round: "group" for being in it, "win"/"draw" for each match of that phase, then by the clubs left (a club is
# paid for each round it plays, 2 is the final) and 1 for the trophy, on top of the final's
ROUNDS = {
    "BRA-CUP": {k: v * BRL for k, v in {512: 0.4e6, 256: 0.83e6, 128: 0.95e6, 64: 1.07e6, 32: 2e6, 16: 3e6, 8: 4e6,
                                        4: 9e6, 2: 34e6, 1: 44e6}.items()},
    "BRA-VERDE": {2: 0.25e6 * BRL, 1: 0.15e6 * BRL},          # R$ 400,000 for the champion, 250,000 for the runner-up
    "LIBERTADORES": {k: v * USD for k, v in {"group": 3e6, "win": 0.34e6, 16: 1.25e6, 8: 1.7e6, 4: 2.3e6, 2: 7e6,
                                             1: 18e6}.items()},
    "SUDAMERICANA": {k: v * USD for k, v in {"group": 0.9e6, "win": 0.125e6, 32: 0.5e6, 16: 0.6e6, 8: 0.7e6, 4: 0.8e6,
                                             2: 2.5e6, 1: 7.5e6}.items()},
    "CHAMPIONS": {"group": 18.62e6, "win": 2.1e6, "draw": 0.7e6, 32: 1e6, 16: 11e6, 8: 12.5e6, 4: 15e6, 2: 18.5e6, 1: 6.5e6},
    "EUROPA": {"group": 4.31e6, "win": 0.45e6, "draw": 0.15e6, 32: 0.3e6, 16: 1.75e6, 8: 2.5e6, 4: 4.2e6, 2: 7e6, 1: 6e6},
    "CONFERENCE": {"group": 3.17e6, "win": 0.4e6, "draw": 0.133e6, 32: 0.2e6, 16: 0.8e6, 8: 1.3e6, 4: 2.5e6, 2: 4e6, 1: 3e6},
    "SUPERCUP-UEFA": {2: 4e6, 1: 1e6},
}
# leagues: the champion's and the last club's share, the others in even steps between them
LEAGUE = {"BRA-A": (48.1e6 * BRL, 6.6e6 * BRL), "ENG-1": (62e6, 3e6)}
LEAGUE_SHARE = (0.25, 0.02)              # elsewhere, of the year's central money (finance.PRIZES: the champion's, if listed)
# the optional tournaments: what the winner takes in all
EXTRA = {"X-CWC": 3e6, "X-MERCOSUL": 1.5e6, "X-SUPERCOPA": 1.5e6, "X-CONMEBOL": 1e6, "X-RIOSP": 0.6e6, "X-SULMINAS": 0.5e6,
         "X-STATES": 0.4e6}
EXTRA_OTHER = 60e3                       # a city's cup and the like
KINDS = ("league", "cup", "continental", "extra")


def total(g, comp) -> float:
    """What the winner takes in all, where no table of rounds is known: each round doubles what a club has had."""
    from .regional import PRIZES
    if comp.id in PRIZES:
        return PRIZES[comp.id]
    from .cups import prize
    from .women import scale, women
    if comp.kind == "extra":
        return EXTRA.get(comp.id, EXTRA_OTHER) * scale(g)
    return (finance.W_PRIZES if women(g) else finance.PRIZES).get(comp.id) or prize(comp.id)


def _played_from(comp, club: str) -> int:
    """The first knockout round the club plays (a bye is not paid)."""
    ko = comp.stages[-1]
    for r, ties in enumerate(getattr(ko, "rounds", [])):
        if any(club in t for t in ties):
            return r
    return next((r for r, e in enumerate(getattr(ko, "entries", [])) if club in e), 0)


def _results(comp, club: str) -> tuple[int, int]:
    st, w, d = comp.stages[0], 0, 0
    for f in st.fixtures:
        if f.played and club in (f.home, f.away):
            w += (f.home_goals > f.away_goals) == (f.home == club) and f.home_goals != f.away_goals
            d += f.home_goals == f.away_goals
    return w, d


def cup_due(g, comp, club: str) -> float:
    from . import cupgoals
    at = cupgoals.run(comp, club)[0]
    grouped = isinstance(comp.stages[0], RoundRobinStage)
    table = None
    if comp.id in ROUNDS and isinstance(comp.stages[-1], KnockoutStage):
        from .women import women
        table = None if women(g) else ROUNDS[comp.id]
    if table is None:
        t = total(g, comp)
        first = next((s for s in cupgoals.ladder(comp, club) if s), 2)
        return t / at if at else t / (2 * first)
    out = 0.0
    if grouped:
        w, d = _results(comp, club)
        out += table.get("group", 0.0) + w * table.get("win", 0.0) + d * table.get("draw", 0.0)
    if at:
        n = comp.stages[-1].n_rounds
        left = 2 ** (n - _played_from(comp, club))
        while left >= max(at, 2):
            out += table.get(left, 0.0)
            left //= 2
        if at == 1:
            out += table.get(1, 0.0)
    return out


def league_due(g, comp) -> dict:
    """club -> its money for the final position."""
    order = [c for c in comp.ranking() if c in g.w.clubs]
    if len(order) < 2:
        return {}
    first, last = LEAGUE.get(comp.id, (None, None))
    if first is None:
        year = finance.central_money(comp.id, g.w.comps.get(comp.id))
        from .women import women
        first = (finance.W_PRIZES if women(g) else finance.PRIZES).get(comp.id) or LEAGUE_SHARE[0] * year
        last = min(first, LEAGUE_SHARE[1] * year)
    return {c: first + (last - first) * i / (len(order) - 1) for i, c in enumerate(order)}


def _pay(g, comp, club: str, amount: float, reason: str, paid: dict, silent: bool = False):
    d = round(amount - paid.get(club, 0.0), -2)
    if d < 100:
        return
    paid[club] = paid.get(club, 0.0) + d
    g.w.clubs[club].money += d
    if club == g.user and not silent:
        from . import messages
        messages.note(g, "finance", f"{comp.name}: the club receives €{d:,.0f} in prize money. {reason}.", subject="Prize money")


def _sweep(g, comp):
    if comp.kind not in KINDS or not comp.stages:
        return
    done = sum(1 for f in comp.fixtures if f.played)
    sign = (done, len(comp.fixtures))
    if getattr(comp, "prize_sign", None) == sign:           # nothing played or drawn since
        return
    comp.prize_sign = sign
    paid = getattr(comp, "prize_paid", None)
    if paid is None:
        paid = comp.prize_paid = {}
    if comp.kind == "league":
        if done and comp.finished():
            for k, (c, x) in enumerate(league_due(g, comp).items()):
                _pay(g, comp, c, x, f"Final position: {k + 1}", paid)
        return
    from . import cupgoals
    if not comp.clubs or not cupgoals.ladder(comp, comp.clubs[0]):
        return
    for c in comp.clubs:
        if c in g.w.clubs:
            _pay(g, comp, c, cup_due(g, comp, c), cupgoals.where(comp, c), paid)


def sweep(g, comps: dict | None = None):
    for comp in list((g.comps if comps is None else comps).values()):
        _sweep(g, comp)


def migrate(g):
    """Once per save. This season's money comes with the next sweep; the user's club also gets what last
    season would have paid it (its champions were paid a lump sum then)."""
    if getattr(g, "prizes_v", 0) >= 1:
        return
    g.prizes_v = 1
    last = getattr(g, "archive", {}).get(g.year - 1)
    if not g.user or not last or last.get("user") != g.user:
        return
    for comp in last["comps"].values():
        if comp.kind not in KINDS or not comp.stages or g.user not in comp.clubs or hasattr(comp, "prize_paid"):
            continue
        from . import cupgoals
        if comp.kind == "league":
            due, why = league_due(g, comp).get(g.user, 0.0), f"Final position: {comp.ranking().index(g.user) + 1}"
        elif cupgoals.ladder(comp, g.user):
            due, why = cup_due(g, comp, g.user), cupgoals.where(comp, g.user)
        else:
            continue
        had = total(g, comp) if comp.champion() == g.user and comp.kind != "extra" else 0.0
        comp.prize_paid = {g.user: had}
        _pay(g, comp, g.user, due, why, comp.prize_paid)
