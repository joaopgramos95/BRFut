"""How a career starts: the manager's name and the level of play, both chosen on the New game screen.

  realism          the club as it is (every club starts with cash of about one year of wages).
  billionaire      new owners have just bought the club and put in a fortune: 60% of it now, the rest when the next
                   season begins. How much: a multiple of the club's yearly income, 3 for a club with an income of
                   EUR 20m or less, falling (log-linearly) to 1.5 for one of EUR 300m or more, and never less than a year and
                   a half of wages, nor (for a very small club) less than EUR 2m or fifteen years of wages, whichever is
                   less. Real takeovers put in about this much early on: Chelsea (2003), Manchester
                   City (2008), Paris Saint-Germain (2011) and Newcastle (2021) about 1.5 to 2 years of income;
                   smaller clubs with rich owners proportionally more. Vasco: about EUR 126m; Atletico Madrid
                   about EUR 360m; Newcastle about EUR 400m; Real Madrid about EUR 425m. The board expects more: its league targets are a
                   quarter of the table higher while the manager stays at that club.
  rags             the club is broke: it owes one year of its income (at least seven months of wages), its shirt
                   sponsors have walked away, and the dressing room is low (team morale 30). A club in debt cannot
                   pay a transfer fee (transfers.offer_fee), so the way out is to sell and sign free agents. The board
                   knows what the manager inherited: it judges him on the debt going down, not on the debt itself, and
                   sets league targets a fifth of the table lower, until the club is out of the red; from then on the
                   usual rules apply (confidence.monthly).
The yearly income is estimated from the season's TV money, the club's sponsor and kit deals, and the gate (three
quarters of the ground at the suggested price, for its home league matches).
"""
from __future__ import annotations

import math

MODES = ("realism", "billionaire", "rags")
LABEL = {"realism": "Realism", "billionaire": "Billionaire", "rags": "Rags to riches"}
FIRST_SHARE = 0.6
TARGET_SHIFT = 0.25
RAGS_SHIFT = 0.2
RAGS_MORALE = 30.0


def state(g) -> dict:
    return getattr(g, "start_mode", None) or {"mode": "realism"}


def income(g, cid: str, crowd: float | None = None) -> float:
    """The club's yearly income, estimated (TV, sponsors and kit, gate). crowd: what a home match draws, where that is known
    (a small club in a big ground does not fill it)."""
    from . import finance, stadium
    c = g.w.clubs[cid]
    tv = gate = 0.0
    for k, comp in g.comps.items():
        if cid not in comp.clubs:
            continue
        if k.startswith("BRA-") and k.count("-") == 2 and k.split("-")[2].isdigit():
            tv += finance.STATE_TV.get(int(k.split("-")[2]), 0.0)
        elif comp.kind == "league":
            info = g.w.comps.get(k)
            tv += finance.central_money(k, info)
        else:
            continue
        n = sum(1 for f in comp.fixtures if cid in (f.home, f.away))      # (a division may be split into groups)
        home = n / 2 if n else max(1, min(19, len(comp.clubs) - 1))
        gate += min(stadium.capacity_of(c) * 0.75, crowd or 1e9) * stadium.suggested_price(g, cid) * home
    deals = sum(x.annual for x in c.contracts if x.status == "active")
    return tv + gate + deals


def injection(g, cid: str) -> float:
    from .transfers import wage_bill
    r = income(g, cid)
    x = min(1.0, max(0.0, math.log(max(r, 1.0) / 20e6) / math.log(15.0)))
    mult = 3.0 - 1.5 * x
    bill = wage_bill(g, cid)
    total = max(mult * r, 1.5 * bill, min(2e6, 15.0 * bill))
    return round(total, -6 if total >= 20e6 else -5)


def setup(g, mode: str, name: str):
    """A new game's choices (server /api/new, after the Game is built)."""
    from . import jobs, messages
    from .transfers import eur, wage_bill
    name = " ".join((name or "").split())[:40]
    if name:
        jobs.career(g)["name"] = name
    mode = mode if mode in MODES else "realism"
    c = g.w.clubs[g.user]
    g.start_mode = {"mode": mode, "club": g.user, "year": g.year}
    if mode == "billionaire":
        total = injection(g, g.user)
        now = round(total * FIRST_SHARE, -5)
        c.money += now
        g.start_mode.update(total=total, later=total - now, paid=False)
        messages.note(g, "board",
                      f"The takeover is done. The new owners are putting {eur(total)} into {c.name}: {eur(now)} is in the "
                      f"bank today, the other {eur(total - now)} arrives when next season begins. They did not buy the club "
                      f"to stand still: the board's targets are higher than anyone here is used to. Build something that "
                      f"lasts.", subject="A new era: the takeover", news=False, sender="The new owners")
    elif mode == "rags":
        bill = wage_bill(g, g.user)
        debt = round(max(income(g, g.user), 0.6 * bill), -5)
        c.money = -debt
        gone = list(dict.fromkeys(k.partner for k in c.contracts if k.status == "active" and k.kind == "sponsor"))
        for k in c.contracts:
            if k.status == "active" and k.kind == "sponsor":
                k.status = "broken_by_partner"
        c.morale = RAGS_MORALE
        g.refresh_offers()
        g.start_mode.update(debt=-debt, cleared=False)
        names = gone[0] if len(gone) == 1 else ", ".join(gone[:-1]) + " and " + gone[-1] if gone else ""
        lost = f" {names} {'has' if len(gone) == 1 else 'have'} walked away from the shirt." if gone else ""
        messages.note(g, "board",
                      f"We will not hide it: {c.name} owe {eur(debt)}, with {eur(bill)} a year of wages still to "
                      f"pay.{lost} No bank will lend to us, so there is no money for transfer fees until "
                      f"the debt is paid: sell what you must, sign free agents, and find new sponsors. We will judge you "
                      f"on the debt going down and the club standing on its feet again, not on miracles.",
                      subject="The state of the club", news=False, sender="The board")
    if mode != "realism":
        from . import confidence
        confidence.state(g)["objectives"] = confidence.objectives(g, g.user)
        from . import cupgoals
        cupgoals.sync(g)


def season_start(g):
    """The billionaire's second payment, when the season after the takeover begins."""
    s = getattr(g, "start_mode", None)
    if not s or s.get("mode") != "billionaire" or s.get("paid") or g.year <= s["year"]:
        return
    s["paid"] = True
    c = g.w.clubs.get(s["club"])
    if c is None:
        return
    c.money += s["later"]
    if g.user == s["club"]:
        from . import messages
        from .transfers import eur
        messages.note(g, "board", f"As promised, the owners have put the other {eur(s['later'])} into the club.",
                      subject="The owners' second payment", news=False, sender="The new owners")


def target(g, club: str, expected: int, n: int) -> int:
    """The board's expected place, raised by a quarter of the table at a billionaire's club."""
    s = state(g)
    if club != s.get("club") or club != g.user:
        return expected
    if s["mode"] == "billionaire":
        return max(1, expected - max(1, round(n * TARGET_SHIFT)))
    if s["mode"] == "rags" and not s.get("cleared"):
        return min(n, expected + max(1, round(n * RAGS_SHIFT)))
    return expected


def board_on_debt(g, money: float, bill: float):
    """Rags to riches: the board's monthly view of the money, judged against the debt inherited. Returns None when
    the usual rules apply, else the change to the board's confidence."""
    s = state(g)
    if s["mode"] != "rags" or s.get("cleared") or g.user != s.get("club"):
        return None
    if money >= 0:
        s["cleared"] = True
        from . import messages
        messages.note(g, "board", "The last of the debt is paid. The club is standing on its own feet again: from "
                      "now on, it is a football club like any other, and we will judge it as one.",
                      subject="Out of the red", news=False, sender="The board")
        return 6.0
    start = s["debt"]
    if money < start - 0.25 * bill:
        return -6.0
    if money < start:
        return -2.0
    if money > start + 0.25 * bill:
        return 1.0
    return 0.0
