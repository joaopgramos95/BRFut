"""The club's money, cut in two and looked after: a transfer budget and a wage budget, bank loans, the season's
accounts and financial fair play.

Budgets. The board opens a transfer budget at the start of the season and again on 1 July: what the club holds above a
reserve of three months of wages, times how much it trusts the manager (from half of it to all of it). Sales add to it
(the board keeps a part, less the more it trusts him). The wage budget is what the wage bill may reach. Money moves
between the two: a euro of transfers for a euro of yearly wages, and back.

Bank loans. The bank lends up to half a year of the club's income, less what is already owed, over 1 to 6 years, dearer
for a club in trouble and for longer loans. Instalments go out on the first of the month.

Accounts. Every first of the month the change in the club's money is split into what is known (wages, transfers, gates,
sponsors, members, shirts, loans) and the rest (television, prizes, works, scouts).

Fair play. Modelled on UEFA's squad cost rule (from 2025: 70% of the income), the Premier League's (85%) and the CBF's
(Brazil, from 2026: 70% by 2029): wages, plus a fifth of what was spent on players over the last five years, against the
season's income. Only leagues that have such rules (RULES); a small breach costs a fine, a big or a repeated one also
stops the club paying fees for a window.
"""
from __future__ import annotations

from datetime import date

RESERVE = .25                 # of a year's wages
YEARS = (1, 2, 3, 4, 6)
LONG = (10, 15, 20)           # for a new ground, up to STADIUM_X times the ordinary limit
STADIUM_X = 4.0
WAGE_ROOM = 1.12
RULES = {"England": .85, "Brazil": .80, "Spain": .70, "Italy": .80, "Germany": .75, "France": .75, "Portugal": .80, "Netherlands": .80,
         "Belgium": .80, "Turkey": .85, "Scotland": .80, "Switzerland": .80, "Austria": .80, "Greece": .85, "Denmark": .80}
RULES_TIER = 2                # the divisions they reach
FINE = (.02, .05)             # of the income: small breach, big one


def state(g) -> dict:
    b = getattr(g, "budget", None)
    if not isinstance(b, dict) or b.get("club") != g.user:
        b = g.budget = {"club": g.user, "season": None, "half": None, "transfer": 0.0, "wage": 0.0, "loans": [], "seq": 0,
                        "accounts": [], "snap": None, "spent": [], "breaches": 0, "ban": None}
        opening(g, first=True)
    elif b["wage"] <= 0 and bill(g) > 0:             # careers begun on 25 December 2026, drawn up before the wages were
        b["wage"] = round(bill(g) * WAGE_ROOM, -3)
        b["transfer"] = min(b["transfer"], max(0.0, round(money(g) - RESERVE * bill(g), -3)))
    return b


def money(g) -> float:
    return g.w.clubs[g.user].money


def bill(g) -> float:
    from .transfers import wage_bill
    return wage_bill(g, g.user)


def trust(g) -> float:
    from . import confidence
    return max(0.0, min(1.0, (confidence.state(g)["board"] - 20) / 55.0))


IN = ("tickets", "members", "sponsors", "shirts", "other_in")


def income(g) -> float:
    """The club's yearly income: what really came in over the last twelve months, or an estimate until that is known
    (players sold count for a third: they are not there every year)."""
    rows = state(g)["accounts"][-12:]
    if len(rows) >= 10:
        year = sum(sum(max(0.0, a.get(k, 0)) for k in IN) + max(0.0, a.get("sales", 0)) / 3 for a in rows)
        return max(year * 12 / len(rows), .3 * bill(g))
    day = getattr(g, "_mgr_income", None)
    if day and day[0] == (g.date, g.user):
        return day[1]
    x = _estimate(g)
    g._mgr_income = ((g.date, g.user), x)
    return x


def _estimate(g) -> float:
    from . import fans, startmode
    try:
        x = startmode.income(g, g.user, fans.ordinary_crowd(g, g.w.clubs[g.user]))
    except Exception:
        x = 0.0
    from . import members
    return max(x, .3 * bill(g)) + members.yearly(g)


def opening(g, first: bool = False):
    """The board's budgets for the half-season."""
    b = g.budget
    w = bill(g)
    free = max(0.0, money(g) - RESERVE * w)
    k = 1.0 if first else .5 + .5 * trust(g)
    b["transfer"] = round(free * k, -3)
    room = 1.06 + .12 * trust(g)
    b["wage"] = round(max(w * (WAGE_ROOM if first else room), b["wage"] if not first and money(g) > 0 and b["wage"] < 1.3 * w else 0.0), -3)
    b["season"], b["half"] = g.year, 2 if g.date.month >= 7 else 1


def transfer_left(g) -> float:
    """What the user may pay in fees now."""
    b = state(g)
    if fair_play(g) and b.get("ban") and b["ban"] >= g.date.isoformat():
        return 0.0
    return max(0.0, min(b["transfer"], money(g)))


def wage_left(g) -> float:
    return state(g)["wage"] - bill(g)


def spent(g, fee: float):
    state(g)["transfer"] -= fee


def sold(g, fee: float):
    """A sale: the part of it the board gives back to the manager."""
    b = state(g)
    share = .55 + .45 * trust(g) if money(g) > 0 else .35
    b["transfer"] = max(0.0, b["transfer"]) + round(share * fee, -3)


def on_move(g, p, src, dst, fee: float, kind: str):
    """Every permanent move of the user's club (transfers.transfer)."""
    if g.user not in (src, dst) or not isinstance(getattr(g, "budget", None), dict) or g.budget.get("club") != g.user:
        return
    b = g.budget
    if dst == g.user:
        b["spent"].append([g.year, fee])
    else:
        b["spent"].append([g.year, -fee])
        if fee:
            sold(g, fee)
    b["spent"] = [x for x in b["spent"] if x[0] > g.year - 5]


def shift(g, amount: float) -> dict:
    """Move money between the budgets: > 0 from transfers to wages."""
    b = state(g)
    amount = round(float(amount or 0), -3)
    if amount > 0:
        if amount > transfer_left(g):
            return {"ok": False, "msg": "There is not that much in the transfer budget."}
    elif -amount > wage_left(g):
        return {"ok": False, "msg": "The wage budget has no such room: the wages come first."}
    b["transfer"] -= amount
    b["wage"] += amount
    return {"ok": True, "msg": "Budgets changed."}


def ask_more(g) -> dict:
    """The manager asks the board for more money for players, once a half-season."""
    b = state(g)
    if b.get("asked") == [g.year, b["half"]]:
        return {"ok": False, "msg": "You have already asked the board this half-season."}
    b["asked"] = [g.year, b["half"]]
    from . import confidence
    spare = money(g) - .1 * bill(g) - max(0.0, b["transfer"])
    if trust(g) > .62 and spare > .03 * bill(g) and g.rng.random() < trust(g):
        x = round(.6 * spare, -3)
        b["transfer"] += x
        return {"ok": True, "msg": f"The board agrees: {_eur(x)} more for transfers."}
    confidence._move(confidence.state(g), "board", -1.5)
    return {"ok": True, "msg": "The board says no: “Work with what you have.”"}


def _eur(x):
    from .transfers import eur
    return ("−" if x < 0 else "") + eur(abs(x))


# ------------------------------------------------------------------------------------------------ the bank
def owed(g) -> float:
    return sum(x["left"] * (.25 if x.get("purpose") == "stadium" else 1.0) for x in state(g)["loans"])


def limit(g) -> float:
    c = money(g)
    top = .5 * income(g)
    if c < 0:
        top *= .5
    return max(0.0, round(top - owed(g), -4))


def rate(g, years: int) -> float:
    """Yearly interest: the country's money, the club's health and how long."""
    c = g.w.clubs[g.user]
    base = {"Brazil": .125, "Argentina": .22, "Turkey": .24, "Colombia": .11, "Mexico": .10, "Uruguay": .09}.get(c.country, .055)
    risk = .035 * min(1.0, owed(g) / max(1.0, .5 * income(g))) + (.03 if c.money < 0 else 0.0)
    return round(base + risk + .003 * (min(years, 8) - 1), 3)


def instalment(amount: float, r: float, years: int) -> float:
    m, n = r / 12.0, 12 * years
    return amount * m / (1 - (1 + m) ** -n) if m else amount / n


def quotes(g, amount: float, purpose: str = "") -> list:
    return [{"years": y, "rate": rate(g, y), "monthly": round(instalment(amount, rate(g, y), y)),
             "total": round(instalment(amount, rate(g, y), y) * 12 * y)} for y in (LONG if purpose == "stadium" else YEARS)]


def borrow(g, amount: float, years: int, purpose: str = "") -> dict:
    b = state(g)
    amount, years = round(float(amount or 0), -3), int(years or 0)
    if years not in (LONG if purpose == "stadium" else YEARS):
        return {"ok": False, "msg": "Pick one of the terms."}
    if amount < 10_000 or amount > limit(g) * (STADIUM_X if purpose == "stadium" else 1.0) + 1:
        return {"ok": False, "msg": f"The bank lends you at most {_eur(limit(g) * (STADIUM_X if purpose == 'stadium' else 1.0))}."}
    r = rate(g, years)
    b["seq"] += 1
    b["loans"].append({"id": b["seq"], "amount": amount, "left": amount, "rate": r, "pay": round(instalment(amount, r, years), 2),
                       "months": 12 * years, "start": g.date.isoformat(), "purpose": purpose})
    g.w.clubs[g.user].money += amount
    if not purpose:
        b["transfer"] += .7 * amount
    return {"ok": True, "msg": f"The bank pays in {_eur(amount)}: {_eur(b['loans'][-1]['pay'])} a month for {years} year{'s' if years > 1 else ''}."}


def repay(g, lid: int) -> dict:
    b = state(g)
    x = next((x for x in b["loans"] if x["id"] == lid), None)
    if not x:
        return {"ok": False, "msg": "That loan is paid."}
    if x["left"] > money(g):
        return {"ok": False, "msg": f"You need {_eur(x['left'])} to pay it off."}
    g.w.clubs[g.user].money -= x["left"]
    b["loans"].remove(x)
    return {"ok": True, "msg": f"The loan is paid off ({_eur(x['left'])})."}


def _instalments(g) -> float:
    b, paid = state(g), 0.0
    for x in list(b["loans"]):
        interest = x["left"] * x["rate"] / 12.0
        pay = min(x["pay"], x["left"] + interest)
        x["left"] -= pay - interest
        x["months"] -= 1
        paid += pay
        if x["left"] < 1:
            b["loans"].remove(x)
    g.w.clubs[g.user].money -= paid
    return paid


# ------------------------------------------------------------------------------------------------ the accounts
CATS = ("tickets", "members", "sponsors", "shirts", "sales", "other_in", "wages", "signings", "bank", "overhead", "other_out")


def _month(g, since: str) -> dict:
    """What is known of the month that ends today."""
    c = g.w.clubs[g.user]
    out = dict.fromkeys(CATS, 0.0)
    for x in getattr(c, "gate_log", None) or []:
        if x["date"] >= since:
            out["tickets"] += x["gross"] - x["rent"]
    for e in g.transfer_log[-200:]:
        if e["date"] >= since and g.user in (e["from"], e["to"]) and e["fee"]:
            if e["fee"] < 0:
                out["other_out"] += e["fee"]
            elif e["from"] == g.user:
                out["sales"] += e["fee"]
            else:
                out["signings"] -= e["fee"]
    return out


def monthly(g, paid: dict):
    """The first of the month. paid: what this day has just moved, by category (members, sponsors, wages...)."""
    if not g.user or getattr(g, "replay", None):
        return
    b = state(g)
    bank = _instalments(g)
    now = money(g)
    if b["snap"]:
        m = _month(g, b["snap"]["date"])
        for k, v in paid.items():
            m[k] = m.get(k, 0.0) + v
        m["bank"] -= bank
        m["bank"] += sum(x["amount"] for x in b["loans"] if x["start"] >= b["snap"]["date"])
        rest = now - b["snap"]["money"] - sum(m.values())
        m["other_in" if rest > 0 else "other_out"] += rest
        b["accounts"].append({"date": g.date.isoformat(), "money": round(now), **{k: round(v) for k, v in m.items()}})
        b["accounts"] = b["accounts"][-48:]
    b["snap"] = {"date": g.date.isoformat(), "money": now}
    half(g)


def half(g):
    """A new half-season: the board opens its budgets again."""
    if not isinstance(getattr(g, "budget", None), dict):
        return                  # a career being made: its players have no wages yet (life.begin draws the budgets up)
    b = state(g)
    if (g.year, 2 if g.date.month >= 7 else 1) != (b["season"], b["half"]):
        old = b["transfer"]
        opening(g)
        from . import messages
        messages.post(g, "finance", "The board's budgets", f"For the next half-season you have {_eur(b['transfer'])} for transfers, and the wages "
                      f"may reach {_eur(b['wage'])} a year (now {_eur(bill(g))})." + (" What was left over is in it." if old > 0 else ""))


def season_accounts(g, year: int) -> dict:
    rows = [a for a in state(g)["accounts"] if a["date"][:4] == str(year)]
    return {k: sum(a.get(k, 0) for a in rows) for k in CATS} | {"months": len(rows)}


# ------------------------------------------------------------------------------------------------ fair play
def fair_play(g) -> bool:
    """Is it played with financial fair play? The box ticked at the start of the career; careers from before it have none."""
    return bool(getattr(g, "fair_play", False))


def rule(g):
    """The share of the income the squad may cost here, or None where there is no such rule (or the career plays without)."""
    c = g.w.clubs[g.user]
    if not fair_play(g) or getattr(c, "women", False) or getattr(c, "legend", ""):
        return None
    from .economy import league_map
    lid = league_map(g).get(g.user) or ""
    info = g.w.comps.get(lid)
    tier = getattr(info, "tier", None) or 5
    if c.country not in RULES or tier > RULES_TIER:
        return None
    return RULES[c.country]


def squad_cost(g) -> dict:
    b = state(g)
    net = sum(x[1] for x in b["spent"])
    wages, players = bill(g), max(0.0, net / 5.0)
    inc = income(g)
    return {"wages": round(wages), "players": round(players), "income": round(inc), "share": round((wages + players) / max(1.0, inc), 3),
            "known": len(b["accounts"]) >= 10}


BETTER = .15            # a club over the limit that has come down this much in a year is not punished


def season_end(g):
    """The season's audit: a warning first, then punishments, unless the club is getting better."""
    if not g.user or getattr(g, "replay", None):
        return
    b, lim = state(g), rule(g)
    if lim is None or b["accounts"] == []:
        return
    from . import confidence, messages
    x = squad_cost(g)
    over = x["share"] - lim
    before = b.get("last")
    b["last"] = {"year": g.year, "share": x["share"], "limit": lim}
    if over <= .02:
        b["breaches"] = max(0, b["breaches"] - 1)
        return
    told = f"The squad cost {round(100 * x['share'])}% of the club's income; the rules allow {round(100 * lim)}%."
    if not b.get("warned"):                      # the first time is a warning: the squad may be from before the rule
        b["warned"] = g.year
        messages.note(g, "finance", told + " This time it is only a warning. Next year the club must be under the limit, or cost at least "
                      f"{round(100 * BETTER)} points less than now.", subject="Financial fair play: a warning")
        return
    if before and before["share"] - x["share"] >= BETTER:
        messages.note(g, "finance", told + " The club has cut enough since last year, and there is no punishment. The same is expected of it next year.",
                      subject="Financial fair play: on the right path")
        return
    b["breaches"] += 1
    big = over > .20 or b["breaches"] >= 2
    fine = round(FINE[1 if big else 0] * x["income"], -3)
    g.w.clubs[g.user].money -= fine
    confidence._move(confidence.state(g), "board", -9.0 if big else -4.0)
    text = (f"The squad cost {round(100 * x['share'])}% of the club's income; the rules allow {round(100 * lim)}%. "
            f"The fine is {_eur(fine)}.")
    if big:
        b["ban"] = date(g.year + 1, 6, 30).isoformat()
        text += f" No transfer fees may be paid until {date(g.year + 1, 6, 30).strftime('%-d %b %Y')}."
    messages.note(g, "finance", text, subject="Financial fair play: the club is punished")


def to_json(g) -> dict:
    b = state(g)
    lim = rule(g)
    y = season_accounts(g, g.year)
    from . import clauses
    return {"money": round(money(g)), "transfer": round(transfer_left(g)), "wage_budget": round(b["wage"]), "wages": round(bill(g)),
            "wage_left": round(wage_left(g)), "income": round(income(g)), "loans": [dict(x, left=round(x["left"]), pay=round(x["pay"])) for x in b["loans"]],
            "owed": round(owed(g)), "limit": limit(g), "accounts": b["accounts"][-24:], "season": y, "cats": list(CATS),
            "ffp": {"on": fair_play(g), "limit": lim, **squad_cost(g), "breaches": b["breaches"], "ban": b["ban"] if b.get("ban") and b["ban"] >= g.date.isoformat() else None,
                    "last": b.get("last")}, "asked": b.get("asked") == [g.year, b["half"]], "book": clauses.book_json(g), "years": list(YEARS)}
