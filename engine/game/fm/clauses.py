"""The small print: what a transfer and a contract may carry besides a fee and a wage.

A transfer (offers for players, and what the user asks when he sells):
  later      part of the fee paid a year from now
  addons     [{"kind": "apps" | "goals" | "title", "n", "amount"}]: paid when it happens, within ADDON_YEARS
  sell_on    a percentage of his next fee, for the selling club
  buyback    a fee for which the selling club may take him back, for BUYBACK_YEARS
  swap       players who go the other way
A contract (new signings and renewals):
  role       his place in the squad (fm/room.py: ROLES)
  release    a clause for which any club may take him
  signing    a signing-on fee, paid at once
  app, goal  a bonus for each match he starts or comes on in, for each goal
  rise       the wage goes up by this percentage every season
  option     the club may extend the contract by a year

Each side sees all of it as money: worth_to_seller() and worth_to_player() add it up, and the talks of fm/transfers.py
compare the sum with the price asked. What is still owed after a move waits in g.owed: money falls due by itself.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import mind

ADDON_YEARS, BUYBACK_YEARS = 3, 3
ADDON_KINDS = {"apps": "matches", "goals": "goals", "title": "a title"}
ORDER = ("star", "important", "regular", "rotation", "backup", "prospect")
# where contracts usually carry a release clause: country -> (share of the players, times their value)
RELEASE_COUNTRY = {"Spain": (1.0, 4.0), "Portugal": (.9, 4.0), "Brazil": (.8, 3.2), "Argentina": (.6, 2.6), "Uruguay": (.4, 2.6),
                   "Mexico": (.3, 3.0), "Colombia": (.3, 2.6), "Germany": (.18, 1.7), "Italy": (.18, 2.2), "Netherlands": (.12, 1.8)}
RELEASE_ELSEWHERE = (.10, 2.2)


def owed(g) -> list:
    if not isinstance(getattr(g, "owed", None), list):
        g.owed = []
    return g.owed


def of(p) -> dict:
    return getattr(p, "clauses", None) or {}


def _eur(x):
    from .transfers import eur
    return eur(x)


def _num(v, lo, hi) -> float:
    try:
        return max(lo, min(hi, float(v or 0)))
    except (TypeError, ValueError):
        return 0.0


# ------------------------------------------------------------------------------------------------ release clauses
def release_of(g, p) -> float:
    """The clause for which any club may take him now, or 0."""
    from .transfers import _h, value
    r = of(p).get("release")
    if r is not None:
        return float(r)
    if p.club_id == g.user or not p.club_id or p.club_id not in g.w.clubs or p.loan:
        return 0.0                                   # (your own players: only what you agreed with them)
    share, times = RELEASE_COUNTRY.get(g.w.clubs[p.club_id].country, RELEASE_ELSEWHERE)
    h = _h(f"clause|{p.id}|{p.contract_until}")
    if (h % 1000) / 1000.0 >= share:
        return 0.0
    return round(value(p) * times * (.7 + .8 * ((h >> 10) % 1000) / 1000.0), -5 if value(p) > 1e6 else -3)


# ------------------------------------------------------------------------------------------------ a transfer
def clean_deal(g, d: dict | None, value: float, mine: set, theirs: set) -> dict:
    """The extras of a transfer as the page sends them, made sensible. mine / theirs: whose players may be swapped."""
    d = d or {}
    out = {"later": round(_num(d.get("later"), 0, 1e10), -3), "sell_on": int(_num(d.get("sell_on"), 0, 50)),
           "buyback": round(_num(d.get("buyback"), 0, 1e10), -3), "addons": [], "swap": []}
    for a in (d.get("addons") or [])[:4]:
        if isinstance(a, dict) and a.get("kind") in ADDON_KINDS:
            amt, n = round(_num(a.get("amount"), 0, 1e10), -3), int(_num(a.get("n"), 1, 300))
            if amt:
                out["addons"].append({"kind": a["kind"], "n": 1 if a["kind"] == "title" else n, "amount": amt})
    for pid in (d.get("swap") or [])[:4]:
        if pid in mine and pid not in out["swap"]:
            out["swap"].append(pid)
    return {k: v for k, v in out.items() if v}


def addon_chance(g, p, a: dict, club_id: str) -> float:
    """How likely the selling club thinks it is that an add-on will be paid."""
    if a["kind"] == "title":
        return .25 if g.w.clubs[club_id].reputation > 74 else .15
    per = 28.0 if a["kind"] == "apps" else {"FW": 11.0, "MF": 5.0, "DF": 1.8}.get(p.position, .1)
    return max(.05, min(.9, 1.15 - .33 * a["n"] / max(.1, per)))


def swap_worth(g, q, club) -> float:
    """What a player offered in part exchange is worth to this club."""
    from .transfers import value
    d = q.rating - club.reputation
    f = .95 if d >= -2 else .75 if d >= -6 else .45 if d >= -11 else .15
    if (q.age or 26) >= 31:
        f *= .75
    return value(q) * f


def worth_to_seller(g, p, fee: float, x: dict, buyer: str, seller) -> float:
    """The whole offer in money, as the selling club sees it (the fee includes the part paid later)."""
    from .transfers import value
    v = value(p)
    total = fee - .06 * min(fee, x.get("later", 0.0))
    total += sum(a["amount"] * addon_chance(g, p, a, buyer) for a in x.get("addons", ()))
    if x.get("sell_on"):
        young = 1.5 if (p.age or 26) <= 21 else 1.1 if (p.age or 26) <= 24 else .7 if (p.age or 26) <= 27 else .2
        total += x["sell_on"] / 100.0 * v * .55 * young
    if x.get("buyback"):
        total += v * max(0.0, min(.12, .12 * (2.2 - x["buyback"] / max(1.0, v)))) * (1.0 if (p.age or 26) <= 24 else .3)
    total += sum(swap_worth(g, g.w.players[q], seller) for q in x.get("swap", ()))
    return total


def swap_trouble(g, x: dict, club) -> str:
    """Why a part exchange cannot be done, or ''."""
    from .transfers import refusal
    for pid in x.get("swap", ()):
        q = g.w.players.get(pid)
        if q is None or q.loan or q.retired or getattr(q, "frozen", False):
            return "One of those players cannot be part of the deal."
        r = refusal(g, q, club.id)
        if r:
            return r
    if len(club.player_ids) - 1 + len(x.get("swap", ())) > 38:
        return f"{club.name} have no room for that many players."
    return ""


def text_of(g, x: dict) -> str:
    """The extras in words, after the fee."""
    out = []
    if x.get("later"):
        out.append(f"{_eur(x['later'])} of it a year from now")
    for a in x.get("addons", ()):
        out.append(f"{_eur(a['amount'])} if he wins a title" if a["kind"] == "title" else f"{_eur(a['amount'])} after {a['n']} {ADDON_KINDS[a['kind']]}")
    if x.get("sell_on"):
        out.append(f"{x['sell_on']}% of his next transfer")
    if x.get("buyback"):
        out.append(f"a buy-back clause at {_eur(x['buyback'])}")
    if x.get("swap"):
        names = [g.w.players[q].name for q in x["swap"]]
        out.append("plus " + (names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]))
    return "; ".join(out)


def cost_to_buyer(g, p, fee: float, x: dict, buyer) -> float:
    """The whole deal in money, as the club that buys from the user sees it."""
    from .transfers import value
    v = value(p)
    total = fee - .06 * min(fee, x.get("later", 0.0))
    total += sum(a["amount"] * addon_chance(g, p, a, buyer.id) for a in x.get("addons", ()))
    if x.get("sell_on"):
        total += x["sell_on"] / 100.0 * v * (.55 if (p.age or 26) <= 23 else .3 if (p.age or 26) <= 27 else .08)
    if x.get("buyback"):
        total += v * max(.02, min(.30, .30 * (2.0 - x["buyback"] / max(1.0, v))))
    for q in x.get("swap", ()):
        q = g.w.players[q]
        rank = sum(1 for z in g.w.squad(buyer.id) if z.rating > q.rating)
        total += value(q) * (1.5 if rank < 5 else 1.15 if rank < 11 else .95 if rank < 18 else .75)
    return total


def swap_wanted(g, x: dict, club) -> str:
    """Why the players asked from a bidder cannot come, or ''."""
    from .transfers import refusal
    for pid in x.get("swap", ()):
        q = g.w.players.get(pid)
        if q is None or q.club_id != club.id or q.loan or q.retired or getattr(q, "frozen", False):
            return "One of those players cannot be part of the deal."
        r = refusal(g, q, g.user)
        if r:
            return r
    if len(club.player_ids) + 1 - len(x.get("swap", ())) < 18:
        return f"{club.name} cannot let that many players go."
    return ""


def bid_extras(g, p, c, fee: float, top: float) -> dict:
    """What an AI club's bid carries besides the money, now and then: part of it later, add-ons, or a player."""
    from .transfers import refusal, value
    r = g.rng.random()
    if r < .13 and top > 40_000:
        k = g.rng.choice((.2, .3, .4))
        return {"fee": fee, "top": top, "later": round(fee * k, -3)}
    if r < .24:
        kind = "goals" if p.position == "FW" and g.rng.random() < .6 else "title" if g.rng.random() < .25 else "apps"
        n = {"goals": 15, "title": 1, "apps": 30}[kind]
        x = {"kind": kind, "n": n, "amount": round(fee * g.rng.choice((.10, .15, .20)), -3)}
        return {"fee": round(fee * .95, -3), "top": round(top * .95, -3), "addons": [x]} if x["amount"] else {}
    if r < .36 and len(c.player_ids) >= 23:
        squad = sorted(g.w.squad(c.id), key=lambda q: -q.rating)
        me = g.w.clubs[g.user]
        ok = [q for q in squad[8:] if not q.loan and .12 * fee <= value(q) <= .65 * fee and q.rating >= me.reputation - 7 and (q.age or 40) <= 31
              and not getattr(q, "frozen", False) and not refusal(g, q, g.user)]
        if ok:
            q = g.rng.choice(ok[:12])
            cut = .9 * value(q)
            return {"fee": round(fee - cut, -3), "top": round(top - cut, -3), "swap": [q.id]}
    return {}


def _count(p, club, what: str) -> float:
    k = 2 if what == "apps" else 3
    old = sum((r[k] or 0) for r in (p.seasons or ()) if r[1] == club)
    return old + (p.season_stats.get(what, 0) if p.club_id == club else 0)


def settle(g, p, src: str, dst: str, fee: float, x: dict):
    """After the player has moved (fm/transfers.transfer paid the whole fee): the part that is paid later comes back for
    now, the exchanged players move, and what may fall due is written down."""
    from . import transfers as T
    book = owed(g)
    a, b = g.w.clubs[src], g.w.clubs[dst]
    later = min(fee, x.get("later", 0.0))
    if later:
        b.money += later
        a.money -= later
        book.append({"kind": "later", "from": dst, "to": src, "pid": p.id, "amount": later,
                     "date": (g.date + timedelta(365)).isoformat()})
    until = (g.date + timedelta(365 * ADDON_YEARS)).isoformat()
    for ad in x.get("addons", ()):
        base = 0 if ad["kind"] == "title" else _count(p, dst, ad["kind"])
        book.append({"kind": "addon", "what": ad["kind"], "n": ad["n"], "base": base, "from": dst, "to": src, "pid": p.id,
                     "amount": ad["amount"], "date": until})
    if x.get("sell_on"):
        book.append({"kind": "sell_on", "from": dst, "to": src, "pid": p.id, "pct": x["sell_on"]})
    if x.get("buyback"):
        book.append({"kind": "buyback", "from": dst, "to": src, "pid": p.id, "amount": x["buyback"],
                     "date": (g.date + timedelta(365 * BUYBACK_YEARS)).isoformat()})
    for pid in x.get("swap", ()):
        q = g.w.players.get(pid)
        if q is not None and q.club_id in (src, dst):
            T.transfer(g, pid, src if q.club_id == dst else dst, 0.0, kind="exchange")


def on_transfer(g, p, src, dst, fee: float):
    """He moves again: sell-on percentages are paid; a buy-back and what depended on the old club lapse."""
    if not getattr(g, "owed", None):
        return
    keep = []
    for o in g.owed:
        if o.get("pid") != p.id or o["kind"] == "later" or o["from"] != src:
            keep.append(o)
            continue
        if o["kind"] == "sell_on" and fee > 0 and o["to"] in g.w.clubs and o["to"] != dst:
            x = round(fee * o["pct"] / 100.0, -3)
            _pay(g, o, x, f"{o['pct']}% of {p.name}'s transfer")
    g.owed = keep


def _pay(g, o: dict, amount: float, why: str):
    a, b = g.w.clubs.get(o["from"]), g.w.clubs.get(o["to"])
    if a:
        a.money -= amount
    if b:
        b.money += amount
    if g.user in (o["from"], o["to"]) and a and b:
        from . import messages
        got = g.user == o["to"]
        messages.post(g, "finance", f"Received: {_eur(amount)}" if got else f"Paid: {_eur(amount)}",
                      f"{a.name} pay you {_eur(amount)}: {why}." if got else f"You pay {b.name} {_eur(amount)}: {why}.")


def daily(g):
    """What falls due, and buy-backs and release clauses other clubs use."""
    book = getattr(g, "owed", None)
    if book:
        today = g.date.isoformat()
        monday = g.date.weekday() == 0
        keep = []
        for o in book:
            p = g.w.players.get(o.get("pid"))
            if p is None:
                continue
            if o["kind"] == "later":
                if o["date"] <= today:
                    _pay(g, o, o["amount"], f"the second part of {p.name}'s fee")
                    if o["from"] == g.user:
                        from . import budgets
                        budgets.spent(g, o["amount"])
                    continue
            elif o["kind"] == "addon":
                if o["date"] <= today or p.retired:
                    continue
                if monday and o["what"] != "title" and p.club_id == o["from"] and _count(p, o["from"], o["what"]) - o["base"] >= o["n"]:
                    _pay(g, o, o["amount"], f"{p.name} has reached {o['n']} {ADDON_KINDS[o['what']]}")
                    continue
            elif o.get("date") and o["date"] <= today:
                continue
            keep.append(o)
        g.owed = keep
    if g.user and g.date.weekday() in (1, 4):
        _raids(g)


def _raids(g):
    """Other clubs pay a release clause, or use their buy-back, for one of the user's players."""
    from . import transfers as T
    from .market import window_open
    me = g.w.clubs[g.user]
    if len(me.player_ids) <= T.SQUAD_MIN:
        return
    for o in list(owed(g)):
        if o["kind"] == "buyback" and o["from"] == g.user and o["to"] in g.w.clubs:
            p, c = g.w.players.get(o["pid"]), g.w.clubs[o["to"]]
            if (p is not None and p.club_id == g.user and not p.loan and window_open(g.date, c.country) and c.money >= o["amount"]
                    and T.value(p) >= 1.25 * o["amount"] and p.rating >= c.reputation - 3 and g.rng.random() < .10):
                T.transfer(g, p.id, c.id, o["amount"], kind="buy-back")
                _note(g, p, f"{c.name} use their buy-back clause: {p.name} returns to them for {_eur(o['amount'])}.")
                return
    for p in g.w.squad(g.user):
        r = of(p).get("release")
        if not r or p.loan or getattr(p, "frozen", False):
            continue
        cheap = T.value(p) / r
        if cheap < .55 or g.rng.random() > .05 * min(2.0, cheap) ** 2:
            continue
        clubs = [c for c in T._clubs_for(g, p, -3, 14, money=r) if window_open(g.date, c.country) and c.reputation > me.reputation - 1]
        if not clubs:
            continue
        c = T._pick(g, clubs, p)
        from . import room
        stay = .15 + .5 * mind.get(p, "loyalty") / 100.0 + .3 * (room.rel(g, p) - 50) / 50.0 - .35 * max(0.0, (c.reputation - me.reputation) / 15.0)
        if g.rng.random() < stay:
            _note(g, p, f"{c.name} offered to pay {p.name}'s release clause ({_eur(r)}). “I am staying,” he told them.", f"{p.name} says no")
        else:
            T.transfer(g, p.id, c.id, r, kind="release clause")
            _note(g, p, f"{c.name} pay {p.name}'s release clause, {_eur(r)}. There was nothing we could do.")
            from . import confidence
            confidence.player_sold(g, p)
        return


def _note(g, p, text: str, subject: str = ""):
    from . import messages
    messages.note(g, "transfers", text, subject=subject or f"Gone: {p.name}")


def buyback_use(g, pid: str) -> str:
    """The user takes a player back."""
    from . import transfers as T, budgets
    from .market import SQUAD_MAX, window_open
    o = next((o for o in owed(g) if o["kind"] == "buyback" and o["to"] == g.user and o["pid"] == pid), None)
    p = g.w.players.get(pid)
    if not o or p is None or p.club_id != o["from"]:
        return "There is no buy-back clause for him any more."
    if not window_open(g.date, g.w.clubs[g.user].country):
        return "The transfer window is closed."
    if o["amount"] > budgets.transfer_left(g):
        return f"You need {_eur(o['amount'])} in the transfer budget."
    if len(g.w.clubs[g.user].player_ids) >= SQUAD_MAX:
        return f"Your squad is full ({SQUAD_MAX}). Free a place first."
    r = T.refusal(g, p, g.user)
    if r:
        return r
    T.transfer(g, pid, g.user, o["amount"], kind="buy-back")
    budgets.spent(g, o["amount"])
    return f"{p.name} is back, for {_eur(o['amount'])}."


def title_won(g, club: str):
    """The user's or any club has won a title: add-ons that hung on it."""
    if not getattr(g, "owed", None):
        return
    for o in [o for o in g.owed if o["kind"] == "addon" and o["what"] == "title" and o["from"] == club]:
        p = g.w.players.get(o["pid"])
        if p is not None and p.club_id == club:
            g.owed.remove(o)
            _pay(g, o, o["amount"], f"{p.name} has won a title")


# ------------------------------------------------------------------------------------------------ a contract
def clean_terms(g, d: dict | None, value: float) -> dict:
    d = d or {}
    out = {"role": d.get("role") if d.get("role") in ORDER else "", "release": round(_num(d.get("release"), 0, 1e10), -3),
           "signing": round(_num(d.get("signing"), 0, 1e9), -3), "app": round(_num(d.get("app"), 0, 1e7), -1),
           "goal": round(_num(d.get("goal"), 0, 1e7), -1), "rise": int(_num(d.get("rise"), 0, 20)), "option": bool(d.get("option"))}
    return {k: v for k, v in out.items() if v}


def expects(g, p) -> str:
    """The role he thinks he should have at the user's club."""
    from . import room
    squad = [q for q in g.w.squad(g.user) if q.id != p.id] + [p]
    return room.natural_role(g, p, squad)


def role_step(g, p, role: str) -> int:
    """How many steps above (+) or below (-) what he expects the role offered is."""
    if not role:
        return 0
    a, b = ORDER.index(expects(g, p)), ORDER.index(role)
    return a - b


def worth_to_player(g, p, wage: float, years: int, x: dict) -> float:
    """The offer as a yearly wage."""
    w = wage + x.get("signing", 0.0) / max(1, years)
    w += wage * x.get("rise", 0) / 100.0 * (years - 1) / 2.0 * .9
    apps = {"star": 38, "important": 34, "regular": 28, "rotation": 18, "backup": 7, "prospect": 6}.get(x.get("role") or expects(g, p), 20)
    w += .8 * apps * x.get("app", 0.0)
    w += .8 * x.get("goal", 0.0) * apps * {"FW": .33, "MF": .13, "DF": .05}.get(p.position, 0.0)
    return w


def demand_factor(g, p, x: dict, renew: bool = False) -> float:
    """How the small print and the manager move what he asks."""
    from . import room
    from .transfers import value
    f = 1.0
    k = role_step(g, p, x.get("role", ""))
    amb = mind.get(p, "ambition") / 100.0
    if k > 0:
        f *= 1 - .035 * min(2, k) * (.6 + .8 * amb)
    elif k < 0:
        f *= 1 + .08 * min(3, -k) * (.6 + .8 * amb)
    if x.get("release"):
        r = x["release"] / max(1.0, value(p))
        f *= .93 if r <= 1.3 else .96 if r <= 2.2 else .985
    if x.get("option"):
        f *= 1.03
    if p.id in room.relations(g):
        f *= 1 - .0014 * (room.rel(g, p) - 50)
    if renew:
        f *= 1 + .0006 * (50 - mind.get(p, "loyalty"))
    return f


def role_trouble(g, p, x: dict) -> str:
    """A role so far below him that he will not even discuss it."""
    if role_step(g, p, x.get("role", "")) <= -3 and mind.get(p, "ambition") >= 45:
        return f"{p.name} did not come to talk about that place in the squad, and expects another: {_role_label(expects(g, p))}."
    return ""


def _role_label(r: str) -> str:
    from .room import ROLES
    return ROLES[r][0]


def terms_text(g, x: dict) -> str:
    out = []
    if x.get("role"):
        out.append(f"place in the squad: {_role_label(x['role'])}")
    if x.get("signing"):
        out.append(f"{_eur(x['signing'])} on signing")
    if x.get("app"):
        out.append(f"{_eur(x['app'])} a match")
    if x.get("goal"):
        out.append(f"{_eur(x['goal'])} a goal")
    if x.get("rise"):
        out.append(f"{x['rise']}% more every season")
    if x.get("release"):
        out.append(f"a release clause of {_eur(x['release'])}")
    if x.get("option"):
        out.append("an option for one more year")
    return "; ".join(out)


def signed(g, p, x: dict, renew: bool):
    """The contract is signed: the clauses hold from today."""
    from . import room
    role = x.get("role")
    p.clauses = {k: v for k, v in x.items() if k in ("release", "app", "goal", "rise", "option")} or None
    if role:
        p.squad_role = role
    if x.get("signing"):
        g.w.clubs[g.user].money -= x["signing"]
    room.move(g, p, 6, "renewed" if renew else "signed")


def after_match(g, comp, f, res):
    """Appearance and goal bonuses of the user's players."""
    if comp is None or getattr(g, "replay", None):
        return
    total = 0.0
    for pid, mins in res.player_minutes.items():
        p = g.w.players.get(pid)
        c = of(p) if p is not None and p.club_id == g.user else None
        if c and mins:
            total += c.get("app", 0.0)
            if c.get("goal"):
                total += c["goal"] * sum(1 for s in res.scorers if s == pid)
    if total:
        g.w.clubs[g.user].money -= total


def season_start(g):
    """Yearly rises."""
    for p in g.w.squad(g.user) if g.user else ():
        r = of(p).get("rise")
        if r and not p.loan:
            p.wage = round(p.wage * (1 + r / 100.0), -2)


def extend(g, pid: str) -> str:
    """The user uses the option for another year."""
    p = g.w.players.get(pid)
    if p is None or p.club_id != g.user or not of(p).get("option"):
        return "There is no option in that contract."
    p.contract_until += 1
    p.clauses = {k: v for k, v in p.clauses.items() if k != "option"} or None
    from . import messages
    messages.note(g, "transfers", f"The club uses its option: {p.name}'s contract now runs until {p.contract_until}.", subject=f"Contract extended: {p.name}")
    return f"{p.name} stays until {p.contract_until} on the same wage."


def ask_cut(g, pid: str, pct: float) -> dict:
    """The user asks one of his players to earn less."""
    from . import room
    from .transfers import market_wage
    p = g.w.players.get(pid)
    if p is None or p.club_id != g.user or p.loan:
        return {"ok": False, "msg": "Pick one of your players."}
    s = room.state(g)
    asked = s.setdefault("cuts", {})
    if asked.get(pid) and (g.date - date.fromisoformat(asked[pid])).days < 180:
        return {"ok": False, "msg": f"You have already asked {p.name} this season."}
    pct = _num(pct, 5, 50)
    asked[pid] = g.date.isoformat()
    over = p.wage / max(1.0, market_wage(g, p, g.user)) - 1.0
    broke = g.w.clubs[g.user].money < 0
    yes = .10 + .5 * over + .004 * (room.rel(g, p) - 50) + .004 * (mind.get(p, "loyalty") - 50) + (.22 if broke else 0.0) - .018 * (pct - 10)
    if (p.age or 26) >= 32:
        yes += .10
    if g.rng.random() < yes:
        p.wage = round(p.wage * (1 - pct / 100.0), -2)
        room.move(g, p, -3, "cut")
        return {"ok": True, "msg": f"{p.name} accepts: {_eur(p.wage)} a year from now on."}
    room.move(g, p, -6 - .15 * pct, "cut")
    p.morale = max(5.0, p.morale - 4 - .1 * pct)
    return {"ok": True, "msg": f"{p.name} refuses, and did not enjoy being asked."}


def to_json(g, p) -> dict:
    from .room import ROLES
    c = of(p)
    r = release_of(g, p)
    return {"release": r or None, "app": c.get("app"), "goal": c.get("goal"), "rise": c.get("rise"), "option": bool(c.get("option")),
            "role": getattr(p, "squad_role", "") or None,
            "role_label": ROLES[p.squad_role][0] if getattr(p, "squad_role", "") in ROLES else None,
            "owed": [{k: o.get(k) for k in ("kind", "what", "n", "amount", "pct", "date")} | {"club": g.w.clubs[o["to"]].name if o["to"] in g.w.clubs else "",
                     "mine": o["to"] == g.user} for o in owed(g) if o.get("pid") == p.id and g.user in (o["from"], o["to"])]}


def book_json(g) -> list:
    """Everything still owed to or by the user's club."""
    out = []
    for o in owed(g):
        if g.user not in (o["from"], o["to"]):
            continue
        p = g.w.players.get(o["pid"])
        other = g.w.clubs.get(o["to"] if o["from"] == g.user else o["from"])
        if p is None or other is None:
            continue
        out.append({**{k: o.get(k) for k in ("kind", "what", "n", "amount", "pct", "date")}, "pid": p.id, "name": p.name, "club": other.name,
                    "mine": o["to"] == g.user,
                    "can": o["kind"] == "buyback" and o["to"] == g.user})
    return out
