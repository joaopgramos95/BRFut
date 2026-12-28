"""Contracts, wage talks, transfer and loan negotiations, offers for the user's players, loans and free agents.

Every player has a yearly wage and a contract that runs to the end of a season (seasons are calendar years).
The user negotiates in two stages: first the fee (or the loan terms) with the selling club, then wage and
contract length with the player. Clubs and players have limited patience: lowball them too often and talks
break down for a few weeks. During the windows other clubs bid for the user's listed players (and now and then
for the ones that are not listed), and ask to borrow the ones put up for loan. Loans can carry an option or an
obligation to buy. Contracts that run out make players free agents; from 1 July a player in the last year of
his contract can sign a pre-contract and join on 1 January for free.
"""
from __future__ import annotations

import hashlib
from datetime import date, timedelta

from . import academy, ratings, women
from .market import SQUAD_MAX, SQUAD_MIN, window_open, window_text

PATIENCE = 4            # rounds a club or a player will sit through before walking away
BLOCK_DAYS = 21         # after talks break down
DEAL_DAYS = 14          # an agreed fee waits this long for the player's terms
OFFER_DAYS = 7          # offers for the user's players expire after this
LOAN_MIN_DAYS = 90
MAX_YEARS = 5


def _h(s: str) -> int:
    return int(hashlib.md5(s.encode()).hexdigest()[:8], 16)


def _noise(key: str, lo: float, hi: float) -> float:
    return lo + (hi - lo) * (_h(key) % 1000) / 999.0


def eur(x: float) -> str:
    x = float(x or 0)
    if x >= 1e6:
        return f"€{x / 1e6:.1f}M".replace(".0M", "M")
    if x >= 1e3:
        return f"€{x / 1e3:.0f}k"
    return f"€{x:.0f}"


def is_nat(cid) -> bool:
    return isinstance(cid, str) and cid.startswith("NAT:")


# ---------------------------------------------------------------------------------------------- set-up
def ensure(g, players: bool = True):
    """Contracts for everybody (older saves and new games) and the state this module keeps on the game."""
    for attr, v in (("inbox", []), ("deals", {}), ("talk_block", {}), ("precontracts", {}),
                    ("transfer_log", []), ("deals_user", None)):
        if not hasattr(g, attr):
            setattr(g, attr, v)
    if not players:
        return
    for p in g.w.players.values():
        if not p.wage:
            p.wage = ratings.wage_from_rating(p.rating)
        if not p.contract_until:
            h = _h(p.id)                  # about one in eight ends this season; the rest run 1-4 more, by age
            p.contract_until = g.year if h % 8 == 0 else g.year + 1 + (h >> 3) % max(1, wanted_years(p) - 1)


def value(p) -> float:
    return float(p.value_eur or ratings.value_from_rating(p.rating, p.age))


def market_wage(g, p, club_id=None) -> float:
    """What he would earn at club_id (default his own): by league, overall, age, renown and morale
    (fm/economy.py)."""
    from . import economy
    return economy.market_wage(g, p, club_id)


def wanted_years(p) -> int:
    a = p.age or 26
    return 5 if a <= 23 else 4 if a <= 28 else 3 if a <= 31 else 2 if a <= 33 else 1


def until_for(g, years: int) -> int:
    """Last season of a contract of `years` seasons signed today (a signing after June counts from next year)."""
    return g.year + years - (0 if g.date.month >= 7 else 1)


def years_of(g, until: int) -> int:
    return until - g.year + (0 if g.date.month >= 7 else 1)


def asking_price(g, pid: str, buyer: str | None = None, key: bool | None = None) -> float:
    """What his club asks (of the user, or of `buyer`): more for a key player, less in his last years, and more
    from a rival (fm/rivalry.py: up to 30%). `key`: whether he is one of his club's best five, when known."""
    p = g.w.players[pid]
    if key is None:
        key = p in sorted(g.w.squad(p.club_id), key=lambda q: -q.rating)[:5]
    ask = value(p) * (1.6 if key else 1.2)
    left = p.contract_until - g.year
    if left <= 0:
        ask *= 0.55          # last year: sell now or lose him for nothing
    elif left == 1:
        ask *= 0.85
    buyer = buyer or g.user
    if buyer and p.club_id and buyer in g.w.clubs and p.club_id in g.w.clubs:
        from . import rivalry
        r = rivalry.rating(g.w, buyer, p.club_id)
        if r >= 5:
            ask *= 1.0 + 0.03 * r
        if g.user in (buyer, p.club_id):
            from . import partners
            ask *= partners.price_factor(g, p, buyer)
    return max(25_000.0 * women.scale(g), round(ask, -3))


def gap(g, p, club_id: str) -> float:
    """How much better the player is than the club (positive: he steps down to join)."""
    return p.rating - g.w.clubs[club_id].reputation


def wage_demand(g, p, club_id: str, renew: bool = False) -> float:
    base = market_wage(g, p, club_id)
    if renew:
        base = max(base, p.wage * (1.05 if (p.age or 26) < 30 else 0.9))
    d = gap(g, p, club_id) * (0.4 if renew else 1.0)     # staying put needs a smaller premium than moving down
    base *= 1 + 0.05 * d if d > 0 else max(0.75, 1 + 0.015 * d)
    base *= _noise(f"{p.id}|{club_id}|{g.year}", 0.94, 1.1)
    return round(base, -3)


def my_window(g) -> bool:
    return bool(g.user) and window_open(g.date, g.w.clubs[g.user].country)


def refusal(g, p, club_id: str, loan: bool = False) -> str | None:
    if club_id == g.user:
        from . import room
        if room.relations(g).get(p.id, 50) < 15:
            return f"{p.name} has worked with you before, and will not do it again."
    d = gap(g, p, club_id)
    if (loan and d > 12) or (not loan and d > 14 and (p.age or 26) < 32):
        return f"{p.name} is not interested in joining a club at {g.w.clubs[club_id].name}'s level."
    return None


def loan_ends(g) -> list:
    """The two nearest loan end dates (30 June or 31 December) at least three months away."""
    out, y = [], g.year
    while len(out) < 2:
        for d in (date(y, 6, 30), date(y, 12, 31)):
            if d >= g.date + timedelta(LOAN_MIN_DAYS) and len(out) < 2:
                out.append(d)
        y += 1
    return out


# ---------------------------------------------------------------------------------------------- moves
def _left(g, club_id: str, pid: str):
    c = g.w.clubs.get(club_id)
    if c and pid in c.player_ids:
        c.player_ids.remove(pid)
    if club_id == g.user:
        if pid in g.user_starters:
            g.user_starters.remove(pid)
        lu = getattr(g, "user_lineup", None)
        if lu:
            lu["slots"] = [x if x != pid else None for x in lu.get("slots", [])]
            lu["bench"] = [x for x in lu.get("bench", []) if x != pid]
        fx = getattr(g, "fixed_lineup", None)
        if fx:
            fx["slots"] = [x if x != pid else None for x in fx.get("slots", [])]
            fx["bench"] = [x for x in fx.get("bench", []) if x != pid]


def _joined(g, club_id: str, pid: str):
    c = g.w.clubs[club_id]
    if pid not in c.player_ids:
        c.player_ids.append(pid)
    g.w.players[pid].club_id = club_id
    from . import numbers
    numbers.on_join(g, club_id, g.w.players[pid])


def _log(g, p, src, dst, fee, kind):
    names = lambda c: g.w.clubs[c].name if c in g.w.clubs else "free agency"
    g.transfer_log.append({"date": g.date.isoformat(), "pid": p.id, "name": p.name, "from": src, "to": dst,
                           "from_name": names(src), "to_name": names(dst), "fee": fee, "kind": kind,
                           "rating": round(p.rating, 1), "age": p.age})
    if len(g.transfer_log) > 1400:                    # AI clubs trade too (fm/aimarket.py): keep the user's own
        cut = len(g.transfer_log) - 800
        g.transfer_log = [e for i, e in enumerate(g.transfer_log) if i >= cut or g.user in (e["from"], e["to"])]
    from . import history
    history.on_transfer(g, g.transfer_log[-1])         # the full record (fm/history.py)
    from . import challenges
    challenges.on_transfer(g, g.transfer_log[-1])
    if dst in g.w.clubs and kind not in ("loan → transfer", "loan recall"):   # a big name lifts shirt sales (fm/merch.py)
        from . import merch
        merch.on_signing(g, p, dst)


def _drop_offers(g, pid):
    g.inbox = [o for o in g.inbox if o["pid"] != pid]


def transfer(g, pid: str, to: str, fee: float, wage: float | None = None, until: int | None = None, kind="transfer"):
    """A permanent move (also a free signing when the player has no club)."""
    p = g.w.players[pid]
    src = p.club_id
    from . import budgets, clauses
    clauses.on_transfer(g, p, src, to, fee)
    p.clauses, p.squad_role = None, ""
    if src:
        _left(g, src, pid)
        g.w.clubs[src].money += fee
    g.w.clubs[to].money -= fee
    _joined(g, to, pid)
    p.loan = None
    p.listed, p.list_price = "", 0.0
    p.wage = wage if wage is not None else max(p.wage, market_wage(g, p, to))
    p.contract_until = until if until is not None else until_for(g, wanted_years(p))
    _drop_offers(g, pid)
    g.deals.pop(pid, None)
    _log(g, p, src, to, fee, kind)
    budgets.on_move(g, p, src, to, fee, kind)
    if g.user in (src, to) or fee >= 30e6:
        from . import messages
        if src:
            price = f" for {eur(fee)}" if fee else ""
            text = f"{p.name} joins {g.w.clubs[to].name} from {g.w.clubs[src].name}{price}."
        else:
            text = f"{p.name} signs for {g.w.clubs[to].name} as a free agent."
        if g.user in (src, to):
            messages.note(g, "transfers", text, subject=f"{'Signed' if to == g.user else 'Sold'}: {p.name}")
        else:
            g.news.append(f"{g.date}: {text}")


def start_loan(g, pid: str, to: str, until: date, share: float, fee: float, option=None, obligation=False):
    p = g.w.players[pid]
    src = p.club_id
    _left(g, src, pid)
    g.w.clubs[src].money += fee
    g.w.clubs[to].money -= fee
    _joined(g, to, pid)
    p.loan = {"from": src, "until": until.isoformat(), "share": share, "fee": fee,
              "option": option, "obligation": bool(obligation), "start": g.date.isoformat()}
    p.listed, p.list_price = "", 0.0
    _drop_offers(g, pid)
    g.deals.pop(pid, None)
    _log(g, p, src, to, fee, "loan")
    extra = ""
    if option:
        extra = f", {'obligation' if obligation else 'option'} to buy for {eur(option)}"
    g.news.append(f"{g.date}: {p.name} goes on loan from {g.w.clubs[src].name} to {g.w.clubs[to].name} "
                  f"until {until.strftime('%d %b %Y')}{extra}.")


def end_loan(g, p, buy: bool | None = None):
    L, borrower = p.loan, p.club_id
    parent = L["from"]
    if buy is None:
        if L.get("option") and L.get("obligation"):
            buy = True
        elif L.get("option") and borrower != g.user:
            c = g.w.clubs[borrower]
            buy = c.money >= L["option"] and p.rating >= c.reputation - 4 and g.rng.random() < 0.6
        else:
            buy = False
    p.loan = None
    if buy:
        from . import budgets, clauses
        clauses.on_transfer(g, p, parent, borrower, L["option"])
        p.clauses, p.squad_role = None, p.squad_role if borrower == g.user else ""
        _left(g, borrower, p.id)
        g.w.clubs[borrower].money -= L["option"]
        g.w.clubs[parent].money += L["option"]
        _joined(g, borrower, p.id)
        p.contract_until = max(p.contract_until, until_for(g, wanted_years(p)))
        _log(g, p, parent, borrower, L["option"], "loan → transfer")
        budgets.on_move(g, p, parent, borrower, L["option"], "loan → transfer")
        if borrower == g.user:
            budgets.spent(g, L["option"])
        if g.user in (parent, borrower):
            from . import messages
            messages.note(g, "transfers", f"{g.w.clubs[borrower].name} make {p.name}'s loan permanent "
                          f"({eur(L['option'])} to {g.w.clubs[parent].name}).", subject=f"Loan made permanent: {p.name}")
    else:
        _left(g, borrower, p.id)
        _joined(g, parent, p.id)
        if g.user in (parent, borrower):
            from . import messages
            messages.note(g, "transfers", f"{p.name}'s loan at {g.w.clubs[borrower].name} ends; "
                          f"he returns to {g.w.clubs[parent].name}.", subject=f"Loan over: {p.name}")
    _drop_offers(g, p.id)


def release(g, pid: str) -> str:
    p = g.w.players[pid]
    if p.club_id != g.user or p.loan:
        return "You can only release players under contract with you."
    if len(g.w.clubs[g.user].player_ids) <= SQUAD_MIN:
        return f"You cannot go below {SQUAD_MIN} players."
    comp = release_cost(g, p)
    _left(g, g.user, pid)
    g.w.clubs[g.user].money -= comp
    p.club_id, p.listed = None, ""
    _drop_offers(g, pid)
    _log(g, p, g.user, None, -comp, "released")
    g.news.append(f"{g.date}: {p.name} is released; his contract is settled for {eur(comp)}.")
    return f"{p.name} released. Settlement: {eur(comp)}."


def release_cost(g, p) -> float:
    left = max(0.0, p.contract_until + 1 - (g.year + (g.date.month - 1) / 12))
    return round(0.5 * p.wage * left, -3)


# ---------------------------------------------------------------------------------------------- wages
def wage_bill(g, club_id: str) -> float:
    """Yearly wages a club pays: its own players, its share of borrowed ones, the rest of lent ones."""
    total = 0.0
    for p in g.w.squad(club_id):
        total += p.wage * (p.loan["share"] if p.loan and p.loan["from"] != club_id else 1.0)
    if club_id == g.user:
        for p in lent_out(g):
            total += p.wage * (1 - p.loan["share"])
    return total


def lent_out(g) -> list:
    return [p for p in g.w.players.values() if p.loan and p.loan["from"] == g.user]


# ---------------------------------------------------------------------------------------------- recalling a loan
RECALL_VALUE = 0.08          # of his value, for a whole loan still to run (EA FC: a fee scaled to overall and value)
RECALL_KEY = 1.5             # the borrower loses a starter: they ask half as much again
RECALL_MIN = 25_000


def recall_terms(g, p) -> dict:
    """Bringing back a player you lent out before his loan ends. The borrower is compensated: the part of the loan
    fee they paid for the time they lose, plus RECALL_VALUE of his value scaled by the share of the loan still to run,
    half as much again when he is one of their eleven best. A loan with an obligation to buy is a sale already
    agreed and cannot be undone."""
    L = p.loan
    if not L or L["from"] != g.user:
        return {"ok": False, "why": "He is not one of your players on loan."}
    if L.get("obligation"):
        return {"ok": False, "why": f"{g.w.clubs[p.club_id].name} are obliged to buy him: the move is already agreed."}
    end = date.fromisoformat(L["until"])
    start = date.fromisoformat(L["start"]) if L.get("start") else \
        (date(end.year - 1, 7, 1) if end.month >= 6 else date(end.year - 1, 1, 1))     # older loans: the window it began in
    total, left = max(1, (end - start).days), max(0, (end - g.date).days)
    if left <= 0:
        return {"ok": False, "why": "His loan is ending anyway."}
    frac = left / total
    squad = sorted(g.w.squad(p.club_id), key=lambda q: -q.rating)
    key = p in squad[:11]
    fee = frac * ((L.get("fee") or 0.0) + RECALL_VALUE * value(p)) * (RECALL_KEY if key else 1.0)
    fee = max(RECALL_MIN * women.scale(g), round(fee, -3))
    return {"ok": True, "fee": fee, "left_days": left, "frac": round(frac, 2), "key": key,
            "club": g.w.clubs[p.club_id].name}


def recall(g, pid: str) -> str:
    p = g.w.players.get(pid)
    t = recall_terms(g, p) if p else {"ok": False, "why": "No such player."}
    if not t["ok"]:
        return t["why"]
    me = g.w.clubs[g.user]
    if me.money < t["fee"]:
        return f"You need {eur(t['fee'])} to recall him; you have {eur(me.money)}."
    if len(me.player_ids) >= SQUAD_MAX:
        return f"Your squad is full ({SQUAD_MAX}). Free a place first."
    borrower = p.club_id
    me.money -= t["fee"]
    g.w.clubs[borrower].money += t["fee"]
    p.loan = None
    _left(g, borrower, p.id)
    _joined(g, g.user, p.id)
    _drop_offers(g, p.id)
    _log(g, p, borrower, g.user, t["fee"], "loan recall")
    from . import messages
    messages.note(g, "transfers", f"{p.name} is recalled from his loan at {t['club']}; you pay them {eur(t['fee'])}.",
                  subject=f"Recalled: {p.name}")
    return f"{p.name} is back from {t['club']}. You paid {eur(t['fee'])}."


# ---------------------------------------------------------------------------------------------- talks
def options_for(g, pid: str) -> dict:
    """Which deals are possible for a player right now, and why not if none."""
    p = g.w.players[pid]
    win = my_window(g)
    if p.retired:
        return {"kinds": [], "why": f"{p.name} has retired."}
    if p.club_id == g.user:
        if p.loan and p.loan["from"] != g.user:
            return {"kinds": [], "why": "He is on loan with you; his contract belongs to his club."}
        return {"kinds": ["renew"], "why": None}
    block = g.talk_block.get(pid)
    if block and date.fromisoformat(block) > g.date:
        return {"kinds": [], "why": f"Talks broke down recently; try again after {block}."}
    if pid in g.precontracts:
        return {"kinds": [], "why": "He has already agreed to join you on 1 January."}
    if p.club_id is None:
        return {"kinds": ["free"], "why": None}
    if p.loan:
        return {"kinds": [], "why": f"He is on loan at {g.w.clubs[p.club_id].name} until {p.loan['until']}."}
    kinds = []
    if win:
        kinds += ["buy", "loan"]
    if p.contract_until <= g.year and g.date.month >= 7:
        kinds.append("pre")
    why = None if kinds else f"The transfer window is closed (open {window_text(g.w.clubs[g.user].country)})."
    return {"kinds": kinds, "why": why}


def open_talks(g, pid: str, kind: str) -> dict:
    opts = options_for(g, pid)
    if kind not in opts["kinds"]:
        return {"error": opts["why"] or "That deal is not possible now."}
    p = g.w.players[pid]
    d = g.deals.get(pid)
    if d and d["kind"] == kind and d["stage"] != "done":
        return d
    me = g.user
    d = {"pid": pid, "kind": kind, "club": p.club_id, "patience": PATIENCE, "club_patience": PATIENCE,
         "rounds": [], "started": g.date.isoformat(), "expires": (g.date + timedelta(DEAL_DAYS)).isoformat()}
    if kind == "loan":
        why = refusal(g, p, me, loan=True)
        if why:
            return {"error": why}
    if kind in ("buy", "loan"):
        d["stage"] = "club"
        d["ask"] = round(asking_price(g, pid) * _noise(f"ask|{pid}|{g.date}", 0.97, 1.08), -3)
        from . import clauses
        if kind == "buy" and clauses.release_of(g, p):
            d["clause"] = clauses.release_of(g, p)
    else:
        d["stage"] = "player"
    if kind != "loan":
        r = refusal(g, p, me)
        if r and kind != "renew":
            return {"error": r}
        d["demand"] = wage_demand(g, p, me, renew=(kind == "renew"))
    g.deals[pid] = d
    return d


def _fail(g, d, who: str):
    d["stage"] = "off"
    g.talk_block[d["pid"]] = (g.date + timedelta(BLOCK_DAYS)).isoformat()
    d["rounds"].append({"who": who, "text": "Talks have broken down. Try again in a few weeks."})


def _say(d, who, text):
    d["rounds"].append({"who": who, "text": text})


def pay_clause(g, pid: str) -> dict:
    """The user pays the release clause: his club has no say."""
    from . import budgets
    d = g.deals.get(pid)
    if not d or d["kind"] != "buy" or d["stage"] != "club" or not d.get("clause"):
        return {"error": "There is no release clause to pay."}
    p, fee = g.w.players[pid], d["clause"]
    if fee > budgets.transfer_left(g):
        return {"error": f"You need {eur(fee)} in the transfer budget; there is {eur(budgets.transfer_left(g))}."}
    d["fee"], d["stage"], d["extras"], d["by_clause"] = fee, "player", {}, True
    d["expires"] = (g.date + timedelta(DEAL_DAYS)).isoformat()
    _say(d, "you", f"You will pay his release clause, {eur(fee)}.")
    _say(d, "club", f"{g.w.clubs[p.club_id].name} have no say in it. Now agree personal terms with {p.name}.")
    return d


def offer_fee(g, pid: str, fee: float, extras: dict | None = None) -> dict:
    d = g.deals.get(pid)
    if not d or d["kind"] != "buy" or d["stage"] != "club":
        return {"error": "There are no fee talks for this player."}
    p = g.w.players[pid]
    seller = g.w.clubs[p.club_id]
    me = g.w.clubs[g.user]
    fee = round(float(fee), -3)
    from . import budgets, clauses
    x = clauses.clean_deal(g, extras, value(p), set(me.player_ids), set())
    if x.get("later", 0) > fee:
        x["later"] = fee
    _say(d, "you", f"You offer {eur(fee)}" + (f" ({clauses.text_of(g, x)})." if x else "."))
    now, left = fee - x.get("later", 0.0), budgets.transfer_left(g)
    if now > me.money:
        _say(d, "club", f"{seller.name} doubt you can pay: you have {eur(me.money)}.")
        return d
    if now > left:
        _say(d, "club", f"Your board stops you: there is {eur(left)} in the transfer budget (Office › Money).")
        return d
    trouble = clauses.swap_trouble(g, x, seller)
    if trouble:
        _say(d, "club", trouble)
        return d
    if len(seller.player_ids) <= SQUAD_MIN:
        _say(d, "club", f"{seller.name} will not sell: their squad is too short.")
        d["stage"] = "off"
        return d
    ask = d["ask"]
    cash, fee = fee, clauses.worth_to_seller(g, p, fee, x, g.user, seller) if x else fee      # from here: the whole offer
    if fee >= ask:
        fee = cash
        d["fee"], d["stage"], d["extras"] = fee, "player", x
        d["expires"] = (g.date + timedelta(DEAL_DAYS)).isoformat()
        _say(d, "club", f"{seller.name} accept {eur(fee)}. Now agree personal terms with {p.name}.")
        return d
    d["club_patience"] -= 1 if fee >= 0.6 * ask else 2
    if d["club_patience"] <= 0:
        _fail(g, d, "club")
        return d
    if fee >= 0.75 * ask:
        d["ask"] = ask = round(ask - 0.3 * (ask - fee), -3)
        _say(d, "club", f"Not enough. {seller.name} would take {eur(ask)}.")
    else:
        _say(d, "club", f"That is far too low. {seller.name} value him at around {eur(ask)}.")
    if x:
        _say(d, "club", f"They count your whole offer as {eur(fee)}.")
    d["alt"] = None
    if (p.age or 26) <= 24 and not x.get("sell_on"):          # a talent: they would rather share in his future
        y = dict(x, sell_on=20)
        less = clauses.worth_to_seller(g, p, cash, y, g.user, seller) - clauses.worth_to_seller(g, p, cash, x, g.user, seller)
        want = round(max(0.0, ask - (fee - cash) - less) * 1.01, -3)
        d["alt"] = {"fee": want, "sell_on": 20}
        _say(d, "club", f"Or {eur(want)} and 20% of his next transfer.")
    return d


def loan_terms_needed(g, p) -> dict:
    club = g.w.clubs[p.club_id]
    squad = sorted(g.w.squad(club.id), key=lambda q: -q.rating)
    rank = squad.index(p)
    young = (p.age or 26) <= 21
    reserve = rank >= 18 or p.listed == "loan"
    return {"rank": rank, "key": rank < 11 and p.listed != "loan", "short": len(squad) <= 18,
            "share": (0.65 if young else 0.75) if reserve else 0.85,
            "fee": 0.0 if reserve else max(1000.0, round(0.04 * value(p), -3))}


def offer_loan(g, pid: str, until: str, share: float, fee: float, option=None, obligation=False) -> dict:
    d = g.deals.get(pid)
    if not d or d["kind"] != "loan" or d["stage"] != "club":
        return {"error": "There are no loan talks for this player."}
    p = g.w.players[pid]
    from . import budgets
    if p.loan or p.club_id != d["club"] or p.retired:
        return {"error": "That loan is not possible."}
    club = g.w.clubs[p.club_id]
    me = g.w.clubs[g.user]
    end = date.fromisoformat(until)
    if end not in loan_ends(g):
        return {"error": "Pick one of the offered end dates."}
    fee, option = float(fee or 0), float(option or 0)
    if not (0 <= share <= 1 and fee >= 0 and option >= 0):
        return {"error": "That loan is not possible."}
    share = round(share, 2)
    fee = round(fee, -3)
    option = round(option, -3) or None
    obligation = bool(obligation and option)
    terms = f"until {end.strftime('%d %b %Y')}, you pay {round(share * 100)}% of his wage"
    terms += f", loan fee {eur(fee)}" if fee else ""
    terms += f", {'obligation' if obligation else 'option'} to buy at {eur(option)}" if option else ""
    _say(d, "you", f"You propose a loan {terms}.")
    if fee > me.money:
        _say(d, "club", f"You cannot afford that fee: you have {eur(me.money)}.")
        return d
    if fee > budgets.transfer_left(g):
        _say(d, "club", f"Your board stops you: there is {eur(budgets.transfer_left(g))} in the transfer budget (Office › Money).")
        return d
    room = max(0.0, budgets.wage_left(g))
    if share * p.wage > room + 1:
        _say(d, "club", f"Your board stops you: the wage budget has room for {eur(room)} more a year (Office › Money).")
        return d
    need = loan_terms_needed(g, p)
    from . import partners
    if partners.lends(g, club.id) and not need["key"]:         # a bigger partner: no fee, half the wage at most
        need["share"], need["fee"] = min(need["share"], 0.5), 0.0
    ask = d["ask"]
    if need["short"]:
        _say(d, "club", f"{club.name} cannot spare anyone: their squad is too short.")
        d["stage"] = "off"
        return d
    if need["key"] and not (obligation and option >= ask):
        _say(d, "club", f"{p.name} is a key player for {club.name}; they will not loan him out "
                        f"(only with an obligation to buy at {eur(ask)} or more).")
        d["club_patience"] -= 1
        if d["club_patience"] <= 0:
            _fail(g, d, "club")
        return d
    want = {"share": need["share"], "fee": need["fee"],
            "option": None if not option else round(ask * (0.85 if obligation else 0.95), -3)}
    if obligation and option >= ask:
        want["share"], want["fee"] = min(want["share"], 0.65), 0.0
    short = []
    if share < want["share"]:
        short.append(f"you cover at least {round(want['share'] * 100)}% of his wage")
    if fee < want["fee"]:
        short.append(f"a loan fee of {eur(want['fee'])}")
    if option and option < want["option"]:
        short.append(f"a buy {'obligation' if obligation else 'option'} of at least {eur(want['option'])}")
    if not short:
        why = refusal(g, p, g.user, loan=True)
        if why:
            _say(d, "player", why)
            d["stage"] = "off"
            return d
        if len(me.player_ids) >= SQUAD_MAX:
            _say(d, "club", f"Terms agreed, but your squad is full ({SQUAD_MAX}). Free a place and offer again.")
            return d
        if not my_window(g):
            _say(d, "club", "Terms agreed, but the transfer window is closed: the loan cannot be registered now.")
            d["stage"] = "off"
            return d
        start_loan(g, pid, g.user, end, share, fee, option, obligation)
        budgets.spent(g, fee)
        d["stage"] = "done"
        _say(d, "club", f"{club.name} agree, and {p.name} is happy to come. He joins you on loan.")
        return d
    d["club_patience"] -= 1
    if d["club_patience"] <= 0:
        _fail(g, d, "club")
        return d
    _say(d, "club", f"{club.name} want " + "; ".join(short) + ".")
    return d


def offer_terms(g, pid: str, wage: float, until: int, extras: dict | None = None) -> dict:
    d = g.deals.get(pid)
    if not d or d["stage"] != "player":
        return {"error": "There are no contract talks with this player."}
    p = g.w.players[pid]
    wage, until = round(float(wage), -3), int(until)
    years = years_of(g, until)
    if not 1 <= years <= MAX_YEARS:
        return {"error": f"Offer between 1 and {MAX_YEARS} seasons."}
    if d["kind"] == "renew" and until < p.contract_until:
        return {"error": f"His contract already runs until {p.contract_until}."}
    from . import budgets, clauses, room
    x = clauses.clean_terms(g, extras, value(p))
    say = clauses.terms_text(g, x)
    _say(d, "you", f"You offer {eur(wage)} a year until {until}" + (f" ({say})." if say else "."))
    trouble = clauses.role_trouble(g, p, x)
    if trouble:
        _say(d, "player", trouble)
        return d
    more = wage - (p.wage if d["kind"] == "renew" else 0.0)
    gone = sum(g.w.players[q].wage for q in (d.get("extras") or {}).get("swap", ()) if q in g.w.players)
    if more > 0 and more - gone > max(0.0, budgets.wage_left(g)) + 1:
        _say(d, "club", f"Your board stops you: the wage budget has room for {eur(max(0.0, budgets.wage_left(g)) + gone)} more a year "
                        "(Office › Money).")
        return d
    if x.get("signing", 0.0) > max(0.0, g.w.clubs[g.user].money - d.get("fee", 0.0)):
        _say(d, "club", "There is no money for that signing-on fee.")
        return d
    want_y = wanted_years(p)
    demand = d["demand"] * (1 + 0.06 * max(0, abs(years - want_y) - 1)) * clauses.demand_factor(g, p, x, d["kind"] == "renew")
    demand = round(demand, -3)
    cash, wage = wage, clauses.worth_to_player(g, p, wage, years, x)          # from here: the whole offer
    if wage >= demand:
        wage = cash
        msg = _complete(g, d, wage, until, x)
        _say(d, "player", msg)
        return d
    d["patience"] -= 1 if wage >= 0.65 * demand else 2
    if d["patience"] <= 0:
        _fail(g, d, "player")
        return d
    pref = f" He would rather sign until {until_for(g, want_y)}." if abs(years - want_y) > 1 else ""
    if wage >= 0.8 * demand:
        counter = round(demand - 0.2 * (demand - wage), -3)
        d["demand"] *= counter / demand          # he comes down a little each round
        ask_wage = max(0.0, round(counter - (wage - cash), -3))
        _say(d, "player", f"{p.name} asks for {eur(ask_wage)} a year.{pref}")
    else:
        _say(d, "player", f"{p.name} is unimpressed: he expects about {eur(demand)} a year.{pref}")
    if not x.get("role") and d["kind"] != "renew":
        _say(d, "player", f"He would also like to know his place: {room.ROLES[clauses.expects(g, p)][0]} is how he sees himself.")
    return d


def _complete(g, d, wage: float, until: int, x: dict | None = None) -> str:
    from . import budgets, clauses
    x = x or {}
    p = g.w.players[d["pid"]]
    me = g.w.clubs[g.user]
    kind = d["kind"]
    if kind == "renew":
        p.wage, p.contract_until = wage, until
        clauses.signed(g, p, x, True)
        d["stage"] = "done"
        g.news.append(f"{g.date}: {p.name} signs a new contract until {until} ({eur(wage)} a year).")
        return f"Agreed: {p.name} stays until {until} on {eur(wage)} a year."
    if kind == "pre":
        g.precontracts[p.id] = {"wage": wage, "until": until, "from": p.club_id, "to": g.user, "x": x}
        d["stage"] = "done"
        g.news.append(f"{g.date}: {p.name} agrees to join {me.name} on a free transfer on 1 January.")
        return f"Agreed: {p.name} joins you for free when his contract ends on 31 December."
    if len(me.player_ids) >= SQUAD_MAX:
        return f"Terms agreed, but your squad is full ({SQUAD_MAX}). Free a place and offer again."
    if kind == "buy":
        if not my_window(g):
            d["stage"] = "off"
            return "The window closed before the deal was done."
        fee, ex = d["fee"], d.get("extras") or {}
        if fee - ex.get("later", 0.0) > me.money:
            return f"Terms agreed, but you no longer have {eur(fee)}."
        if len(g.w.clubs[p.club_id].player_ids) <= SQUAD_MIN:
            d["stage"] = "off"
            return "His club can no longer spare him."
        trouble = clauses.swap_trouble(g, ex, g.w.clubs[p.club_id])
        if trouble or any(g.w.players[q].club_id != g.user for q in ex.get("swap", ())):
            d["stage"] = "off"
            return trouble or "One of those players cannot be part of the deal."
        src = p.club_id
        transfer(g, p.id, g.user, fee, wage, until, kind="release clause" if d.get("by_clause") else "transfer")
        budgets.spent(g, fee - ex.get("later", 0.0))
        clauses.settle(g, p, src, g.user, fee, ex)
    else:   # free agent
        transfer(g, p.id, g.user, 0.0, wage, until, kind="free")
    clauses.signed(g, p, x, False)
    d["stage"] = "done"
    from . import confidence
    confidence.player_signed(g, p)
    return f"Done: {p.name} signs until {until} on {eur(wage)} a year."


def cancel(g, pid: str):
    g.deals.pop(pid, None)


# ---------------------------------------------------------------------------------------------- the user's list
def set_listing(g, pid: str, mode: str, price: float = 0.0) -> str:
    p = g.w.players[pid]
    if p.club_id != g.user or (p.loan and p.loan["from"] != g.user):
        return "Only your own players can be listed."
    if mode not in ("", "sale", "loan"):
        return "Unknown listing."
    p.listed = mode
    p.list_price = round(float(price or value(p)), -3) if mode == "sale" else 0.0
    if not mode:
        g.inbox = [o for o in g.inbox if not (o["pid"] == pid and o["kind"] in ("bid", "loan"))]
        return f"{p.name} is no longer listed."
    if mode == "sale":
        return f"{p.name} is on the transfer list at {eur(p.list_price)}. Bids will come under Offers."
    if not my_window(g):
        return f"{p.name} is available for loan. Clubs can ask for him when the window opens."
    before = sum(1 for o in g.inbox if o["pid"] == pid and o["kind"] == "loan")
    for _ in range(g.rng.randint(1, 3)):          # clubs answer at once
        _new_loan_offer(g, p)
    got = sum(1 for o in g.inbox if o["pid"] == pid and o["kind"] == "loan") - before
    if got:
        names = ", ".join(g.w.clubs[o["club"]].name for o in g.inbox if o["pid"] == pid and o["kind"] == "loan")
        return f"{got} club{'s' if got > 1 else ''} want {p.name} on loan ({names}): see Offers."
    return f"No club wants {p.name} on loan right now. He stays available; offers may still come."


def _clubs_for(g, p, lo: float, hi: float, money: float = 0.0) -> list:
    out = []
    for c in g.w.clubs.values():
        if c.id == g.user or is_nat(c.id) or len(c.player_ids) >= 34 or c.money < money:
            continue
        if lo <= c.reputation - p.rating <= hi and window_open(g.date, c.country):
            out.append(c)
    return out


def _pick(g, clubs: list, p):
    me = g.w.clubs[g.user]
    weights = [(6.0 if c.country == me.country else 1.0) * (1 + max(0.0, c.reputation - 55) / 8) for c in clubs]
    return g.rng.choices(clubs, weights)[0]


def _new_bid(g, p, listed: bool):
    v = value(p)
    taken = {o["club"] for o in g.inbox if o["pid"] == p.id}
    clubs = [c for c in _clubs_for(g, p, -6, 14, money=0.6 * min(v, p.list_price or v)) if c.id not in taken]
    if not clubs:
        return
    c = _pick(g, clubs, p)
    top = v * g.rng.uniform(0.9, 1.35) * (1.15 if c.reputation > p.rating + 5 else 1.0)
    top = round(min(top, 0.6 * c.money if c.money > 0 else top), -3)
    if listed and p.list_price and p.list_price <= top:
        fee = p.list_price
    else:
        fee = round(min(top, v * g.rng.uniform(0.7, 0.95)), -3)
    if listed and p.list_price and fee < 0.5 * p.list_price:
        return
    if fee < 10_000 * women.scale(g):
        return
    from . import clauses
    x = clauses.bid_extras(g, p, c, fee, top)
    if x:
        fee, top = x.pop("fee"), x.pop("top")
    g.inbox.append({"id": g.uid(), "kind": "bid", "pid": p.id, "club": c.id, "fee": fee, "max": top, "round": 0, "extras": x,
                    "expires": (g.date + timedelta(OFFER_DAYS)).isoformat(), "date": g.date.isoformat()})


def _new_loan_offer(g, p):
    taken = {o["club"] for o in g.inbox if o["pid"] == p.id}
    clubs = [c for c in _clubs_for(g, p, -14, 3) if c.id not in taken]
    if not clubs:
        return
    c = _pick(g, clubs, p)
    share = round(g.rng.uniform(0.5, 1.0) * 20) / 20
    option = obligation = None
    if g.rng.random() < 0.3:
        option = round(value(p) * g.rng.uniform(1.0, 1.3), -3)
        obligation = g.rng.random() < 0.25
    g.inbox.append({"id": g.uid(), "kind": "loan", "pid": p.id, "club": c.id, "share": share,
                    "max_share": min(1.0, share + 0.25), "until": loan_ends(g)[-1].isoformat(),
                    "option": option, "obligation": bool(obligation), "round": 0,
                    "expires": (g.date + timedelta(OFFER_DAYS)).isoformat(), "date": g.date.isoformat()})


def answer(g, oid: str, action: str, amount: float | None = None, extras: dict | None = None, loan_only: bool = False) -> str:
    o = next((x for x in g.inbox if x["id"] == oid), None)
    if not o:
        return "That offer is no longer there."
    p = g.w.players[o["pid"]]
    club = g.w.clubs.get(o.get("club"))
    if action == "reject":
        g.inbox.remove(o)
        if o["kind"] == "bid" and club:
            from . import room
            room.bid_rejected(g, p, club, o["fee"])
        return f"You turn down {club.name if club else 'the offer'}."
    if o["kind"] == "option":
        g.inbox.remove(o)
        if action == "accept":
            if g.w.clubs[g.user].money < p.loan["option"]:
                g.inbox.append(o)
                return f"You need {eur(p.loan['option'])} to make the move permanent."
            end_loan(g, p, buy=True)
            return f"{p.name} is now yours for good."
        return "OK"
    if not window_open(g.date, club.country if club else None):
        g.inbox.remove(o)
        return "The window has closed."
    if p.club_id != g.user:
        g.inbox.remove(o)
        return "He is no longer your player."
    if len(g.w.clubs[g.user].player_ids) <= SQUAD_MIN:
        return f"You cannot go below {SQUAD_MIN} players."
    if o["kind"] == "bid":
        if action == "counter":
            want = cash = round(float(amount or 0), -3)
            from . import clauses
            if extras is not None:                      # what you ask for besides the money (nothing: a plain fee)
                x = clauses.clean_deal(g, extras, value(p), set(club.player_ids), set())
                trouble = clauses.swap_wanted(g, x, club)
                if trouble:
                    return trouble
            else:
                x = o.get("extras") or {}
            want = clauses.cost_to_buyer(g, p, cash, x, club)
            top = clauses.cost_to_buyer(g, p, o["max"], o.get("extras") or {}, club)
            if want <= top and cash - x.get("later", 0.0) <= max(0.0, club.money):
                o["fee"], o["extras"] = cash, x
                action = "accept"
            elif want <= top * 1.15 and o["round"] < 2:
                o["fee"], o["round"] = o["max"], o["round"] + 1
                o["expires"] = (g.date + timedelta(OFFER_DAYS)).isoformat()
                return f"{club.name} come back with {eur(o['max'])}: their final offer."
            else:
                g.inbox.remove(o)
                return f"{club.name} walk away."
        if action == "accept":
            from . import clauses, confidence
            x = o.get("extras") or {}
            if x.get("swap") and (clauses.swap_wanted(g, x, club) or len(g.w.clubs[g.user].player_ids) - 1 + len(x["swap"]) > SQUAD_MAX):
                g.inbox.remove(o)
                return "One of the players in the exchange is no longer free to come."
            transfer(g, p.id, club.id, o["fee"], kind="sale")
            clauses.settle(g, p, g.user, club.id, o["fee"], x)
            confidence.player_sold(g, p)
            return f"Sold: {p.name} to {club.name} for {eur(o['fee'])}."
    if o["kind"] == "loan":
        if action == "counter" and loan_only and o.get("option"):
            # a loan and nothing more: most clubs drop the option, those who meant to buy him mind more
            if g.rng.random() < (0.45 if o["obligation"] else 0.75) - 0.25 * o["round"]:
                o["option"], o["obligation"] = None, False
                if amount is None or float(amount) <= o["share"] + 1e-9:
                    action = "accept"
            elif o["round"] < 1 and g.rng.random() < 0.6:
                o["round"] += 1
                return f"{club.name} insist: without {'the obligation' if o['obligation'] else 'the option'} to buy they are not interested. The offer stands."
            else:
                g.inbox.remove(o)
                return f"{club.name} wanted him for good, and withdraw."
        if action == "counter":
            want = max(0.0, min(1.0, float(amount or 0)))
            if want <= o["max_share"]:
                o["share"] = want
                action = "accept"
            else:
                g.inbox.remove(o)
                return f"{club.name} will not pay that much of his wage and withdraw."
        if action == "accept":
            start_loan(g, p.id, club.id, date.fromisoformat(o["until"]), o["share"], 0.0, o["option"], o["obligation"])
            return f"{p.name} goes on loan to {club.name}."
    return "Unknown action."


# ---------------------------------------------------------------------------------------------- the calendar
def daily(g):
    ensure(g, players=False)
    if g.deals_user != g.user:            # a new job: talks and offers were for the old club
        for t in g.precontracts.values():  # players who signed a pre-contract still join that club
            t.setdefault("to", g.deals_user)
        g.deals, g.inbox, g.deals_user = {}, [], g.user
    today = g.date.isoformat()
    g.inbox = [o for o in g.inbox if o["expires"] >= today]
    for pid, d in list(g.deals.items()):
        if d["stage"] in ("done", "off") or d["expires"] < today:
            g.deals.pop(pid)
            p = g.w.players.get(pid)
            if d["stage"] not in ("done", "off") and p and d["rounds"]:   # you made an offer and let it lapse
                from . import messages
                who = g.w.clubs[d["club"]].name if d["stage"] == "club" and d.get("club") in g.w.clubs else p.name
                messages.post(g, "transfers", f"Talks lapsed: {p.name}",
                              f"Nothing was agreed with {who} in time, and the talks about {p.name} have lapsed. "
                              "You can open them again from his card.", {"kind": "talks", "pid": pid})
    for p in list(g.w.players.values()):
        if not p.loan:
            continue
        end = date.fromisoformat(p.loan["until"])
        if g.date >= end:
            end_loan(g, p)
        elif (p.club_id == g.user and p.loan.get("option") and not p.loan.get("obligation")
              and (end - g.date).days <= 30 and not any(o["pid"] == p.id and o["kind"] == "option" for o in g.inbox)):
            g.inbox.append({"id": g.uid(), "kind": "option", "pid": p.id, "club": p.loan["from"],
                            "fee": p.loan["option"], "expires": end.isoformat(), "date": today})
    from . import clauses
    clauses.daily(g)
    if not g.user:
        return
    offers(g)


def offers(g, k: float = 1.0):
    """Clubs ask for the user's players (a day's worth; k: how much busier than an ordinary day, fm/deadline.py)."""
    if not any(window_open(g.date, c) for c in {c.country for c in g.w.clubs.values()}):
        return
    for p in g.w.squad(g.user):
        if p.loan:
            continue
        mine = sum(1 for o in g.inbox if o["pid"] == p.id)
        if mine >= 3:
            continue
        r = g.rng.random() / k
        if p.listed == "sale" and r < 0.12:
            _new_bid(g, p, True)
        elif p.listed == "loan" and r < 0.12:
            _new_loan_offer(g, p)
        elif not p.listed and p.rating >= 70 and r < 0.002 * (1 + (p.renown or 0) / 25):
            _new_bid(g, p, False)


def weekly(g):
    """Clubs with short squads pick up free agents who fit them."""
    free = [p for p in g.w.players.values() if p.club_id is None and not p.retired and p.id not in g.precontracts]
    if not free:
        return
    short = [c for c in g.w.clubs.values() if c.id != g.user and not is_nat(c.id) and len(c.player_ids) < 24]
    for p in free:
        if g.rng.random() > 0.15:
            continue
        fits = [c for c in short if -4 <= c.reputation - p.rating <= 8 and len(c.player_ids) < 24]
        if fits:
            c = g.rng.choice(fits)
            transfer(g, p.id, c.id, 0.0, market_wage(g, p, c.id), until_for(g, min(2, wanted_years(p))), kind="free")


def season_end(g):
    """Loans that end with the season, then contracts that run out: renewals, free agents, retirements."""
    ensure(g)
    last = date(g.year, 12, 31)
    for p in list(g.w.players.values()):
        if p.loan and (date.fromisoformat(p.loan["until"]) <= last or p.contract_until <= g.year):
            end_loan(g, p)
    for p in list(g.w.players.values()):
        if p.retired or p.contract_until > g.year:
            continue
        club = p.club_id
        dest = (g.precontracts[p.id].get("to") or g.user) if p.id in g.precontracts else None
        if dest and dest in g.w.clubs:
            t = g.precontracts[p.id]
            src = p.club_id
            if src:
                _left(g, src, p.id)
            _joined(g, dest, p.id)
            p.wage, p.contract_until, p.listed = t["wage"], t["until"], ""
            p.clauses, p.squad_role = None, ""
            if dest == g.user:
                from . import clauses
                clauses.signed(g, p, t.get("x") or {}, False)
            _log(g, p, src, dest, 0.0, "pre-contract")
            from . import messages
            messages.note(g, "transfers", f"{p.name} arrives on a free transfer.", subject=f"Signed: {p.name}")
            continue
        if club is None:
            if (p.age or 30) >= 35 and not getattr(p, "frozen", False):
                p.retired = True
            continue
        if getattr(p, "frozen", False) and club != g.user:    # fm/legends.py: renews where he is, never retires
            p.contract_until = g.year + wanted_years(p)
            continue
        if club == g.user and academy.retire_at_season_end(g, p):
            continue
        if club == g.user:
            _left(g, club, p.id)
            p.club_id, p.listed = None, ""
            _log(g, p, club, None, 0.0, "contract ended")
            from . import messages
            messages.note(g, "transfers", f"{p.name}'s contract has ended and he leaves as a free agent.",
                          subject=f"Contract over: {p.name}")
            continue
        c = g.w.clubs[club]
        age = p.age or 28
        if age >= 36 or (age >= 34 and p.rating < c.reputation - 10):
            _left(g, club, p.id)
            p.club_id, p.retired = None, True
        elif age >= 33 and p.rating < c.reputation - 6 and len(c.player_ids) > 22:
            _left(g, club, p.id)
            p.club_id = None
        else:
            p.contract_until = g.year + wanted_years(p)
            p.wage = max(market_wage(g, p, club), p.wage * 0.9)
    g.precontracts = {}
    g.inbox = [o for o in g.inbox if o["kind"] == "option"]


# ---------------------------------------------------------------------------------------------- json
def contract_json(g, p) -> dict:
    L = p.loan
    return {"wage": p.wage, "until": p.contract_until, "expiring": p.contract_until <= g.year,
            "listed": p.listed, "list_price": p.list_price, "value": value(p),
            "loan": None if not L else {"from": L["from"], "from_name": g.w.clubs[L["from"]].name, "until": L["until"],
                                        "share": L["share"], "option": L.get("option"), "obligation": L.get("obligation")},
            "release_cost": release_cost(g, p) if p.club_id == g.user and not L else None,
            "clauses": __import__("fm.clauses", fromlist=["to_json"]).to_json(g, p)}


def deal_json(g, d: dict) -> dict:
    if "error" in d:
        return d
    p = g.w.players[d["pid"]]
    out = {k: v for k, v in d.items() if k not in ("demand", "ask", "patience", "club_patience")}
    out["mood"] = {"club": d["club_patience"], "player": d["patience"]}
    out["wants_until"] = until_for(g, wanted_years(p))
    out["current_wage"] = p.wage
    from . import budgets, clauses, room
    if d["stage"] in ("club", "player"):
        out["budget"] = {"transfer": round(budgets.transfer_left(g)), "wages": round(budgets.wage_left(g) + (p.wage if d["kind"] == "renew" else 0))}
        out["expects"] = clauses.expects(g, p)
        out["roles"] = [[k, v[0], v[2]] for k, v in room.ROLES.items()]
        out["value"] = round(value(p))
        mine = [q for q in g.w.squad(g.user) if q.id != p.id and not q.loan]
        out["swappable"] = [{"id": q.id, "name": q.name, "pos": q.position, "age": q.age, "rating": round(q.rating), "value": round(value(q))}
                            for q in sorted(mine, key=lambda q: -value(q))] if d["kind"] == "buy" and d["stage"] == "club" else []
    if d["kind"] == "loan":
        out["ends"] = [x.isoformat() for x in loan_ends(g)]
    return out
