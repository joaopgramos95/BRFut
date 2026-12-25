"""Partner clubs: an understanding between the user's club and a bigger or a smaller one.

With a bigger club (a "parent") the user's side gets a yearly sum, first call on the bigger one's surplus players (their
loans ask for no fee and a smaller share of the wage), and gives in return first refusal on its own talents: they may buy
them a tenth cheaper. With a smaller club it is the user who pays the yearly sum, lends his young players there (they are
taken at once, and they play), and buys that club's talents a tenth cheaper.

At most two of each. The other side accepts according to the distance between the clubs, the country, and how they get on
(rivals never do); a partnership runs for three seasons and either side may end it, at a price.
"""
from __future__ import annotations

import random

YEARS, MAX_EACH = 3, 2
DISCOUNT = .10


def state(g) -> dict:
    s = getattr(g, "partners", None)
    if not isinstance(s, dict) or s.get("club") != g.user:
        s = g.partners = {"club": g.user, "list": [], "asked": {}}
    return s


def kind_of(g, cid: str):
    return next((x["kind"] for x in state(g)["list"] if x["club"] == cid), None) if g.user else None


def _gap(g, cid) -> float:
    return g.w.clubs[cid].reputation - g.w.clubs[g.user].reputation


def yearly(g, cid: str) -> float:
    from .transfers import wage_bill
    small = min(cid, g.user, key=lambda c: g.w.clubs[c].reputation)
    return round(max(5000.0, .04 * wage_bill(g, small)), -3)


def chance(g, cid: str) -> tuple:
    """(how likely they are to accept, why not)"""
    from . import reserves, rivalry
    c, me = g.w.clubs.get(cid), g.w.clubs[g.user]
    if c is None or cid == g.user or cid.startswith("NAT:") or getattr(c, "legend", "") or c.women != me.women:
        return 0.0, "Not a club to have a partnership with."
    if reserves.is_reserve(g.w, cid):
        return 0.0, f"{c.name} are another club's reserve side."
    if rivalry.rating(g.w, g.user, cid) >= 4:
        return 0.0, f"{c.name} are rivals: neither side's supporters would stand for it."
    if any(comp.kind == "league" and cid in comp.clubs and g.user in comp.clubs for comp in g.comps.values()):
        return 0.0, f"{c.name} play in your own league: the rules do not allow it."
    d = _gap(g, cid)
    if abs(d) < 3:
        return 0.0, f"{c.name} are a club of your own size: there is little to win for either side."
    p = .75 if 4 <= abs(d) <= 14 else .5 if abs(d) <= 20 else .2
    if c.country != me.country:
        p *= .75 if d > 0 else .85
    if d > 0:
        young = sum(1 for q in g.w.squad(g.user) if (q.age or 30) <= 21 and (q.potential or 0) >= c.reputation - 1)
        p *= .6 + .12 * min(5, young)
    return min(.92, p), ""


def propose(g, cid: str) -> dict:
    s = state(g)
    if kind_of(g, cid):
        return {"ok": False, "msg": "You already work with that club."}
    if s["asked"].get(cid) == g.year:
        return {"ok": False, "msg": "They have already given you their answer this season."}
    p, why = chance(g, cid)
    if why:
        return {"ok": False, "msg": why}
    kind = "big" if _gap(g, cid) > 0 else "small"
    if sum(1 for x in s["list"] if x["kind"] == kind) >= MAX_EACH:
        return {"ok": False, "msg": f"You already have {MAX_EACH} partners of that kind."}
    s["asked"][cid] = g.year
    c = g.w.clubs[cid]
    if random.Random(f"partner|{g.user}|{cid}|{g.year}").random() >= p:
        return {"ok": True, "msg": f"{c.name} thank you for the interest, and decline."}
    s["list"].append({"club": cid, "kind": kind, "since": g.date.isoformat(), "until": g.year + YEARS, "sum": yearly(g, cid)})
    from . import messages
    from .transfers import eur
    x = s["list"][-1]
    text = (f"{c.name} pay you {eur(x['sum'])} a year, lend you players on good terms, and may buy your talents a little cheaper." if kind == "big" else
            f"You pay {c.name} {eur(x['sum'])} a year. They take your young players on loan and play them, and sell you their talents a little cheaper.")
    messages.note(g, "club", f"{c.name} are our partners until the end of {x['until']}. {text}", subject=f"New partner: {c.name}")
    return {"ok": True, "msg": f"{c.name} accept: partners until the end of {x['until']}."}


def end(g, cid: str) -> dict:
    s = state(g)
    x = next((x for x in s["list"] if x["club"] == cid), None)
    if not x:
        return {"ok": False, "msg": "You have no agreement with that club."}
    s["list"].remove(x)
    g.w.clubs[g.user].money -= x["sum"]
    from .transfers import eur
    return {"ok": True, "msg": f"The partnership with {g.w.clubs[cid].name} is over. It cost you a year's sum, {eur(x['sum'])}."}


def season_start(g):
    if not g.user:
        return
    s = state(g)
    keep = []
    for x in s["list"]:
        if x["until"] < g.year or x["club"] not in g.w.clubs:
            continue
        k = 1 if x["kind"] == "big" else -1
        g.w.clubs[g.user].money += k * x["sum"]
        g.w.clubs[x["club"]].money -= k * x["sum"]
        keep.append(x)
    s["list"] = keep


def price_factor(g, p, buyer: str) -> float:
    """A partner's discount on a talent (24 or younger)."""
    if not g.user or (p.age or 30) > 24:
        return 1.0
    if buyer == g.user and kind_of(g, p.club_id) == "small" or p.club_id == g.user and kind_of(g, buyer) == "big":
        return 1.0 - DISCOUNT
    return 1.0


def lends(g, cid: str) -> bool:
    """A bigger partner: its loans are easier."""
    return kind_of(g, cid) == "big"


def offers(g, p) -> list:
    """Smaller partners who would take one of the user's young players on loan at once."""
    return [x["club"] for x in state(g)["list"] if x["kind"] == "small" and (p.age or 30) <= 23
            and p.rating >= g.w.clubs[x["club"]].reputation - 12 and len(g.w.clubs[x["club"]].player_ids) < 36]


def lend(g, pid: str, cid: str) -> dict:
    from . import transfers as T
    from .market import window_open
    p = g.w.players.get(pid)
    if p is None or p.club_id != g.user or p.loan or cid not in offers(g, p):
        return {"ok": False, "msg": "That loan is not possible."}
    if not window_open(g.date, g.w.clubs[cid].country):
        return {"ok": False, "msg": "The transfer window is closed."}
    if len(g.w.clubs[g.user].player_ids) <= T.SQUAD_MIN:
        return {"ok": False, "msg": f"You cannot go below {T.SQUAD_MIN} players."}
    share = min(1.0, max(.2, round(20 * T.market_wage(g, p, cid) / max(1.0, p.wage)) / 20))
    T.start_loan(g, pid, cid, T.loan_ends(g)[-1], share, 0.0)
    return {"ok": True, "msg": f"{p.name} goes to {g.w.clubs[cid].name}, who pay {round(100 * share)}% of his wage."}


def suggestions(g) -> dict:
    """Clubs worth asking, nearest in size first."""
    me = g.w.clubs[g.user]
    out = {"big": [], "small": []}
    mates = {x for comp in g.comps.values() if comp.kind == "league" and g.user in comp.clubs for x in comp.clubs}   # rivals in the league: never
    for c in g.w.clubs.values():
        if c.id == g.user or c.id in mates or c.id.startswith("NAT:"):
            continue
        d = c.reputation - me.reputation
        if not 4 <= abs(d) <= 16 or (c.country != me.country and abs(d) > 12):
            continue
        out["big" if d > 0 else "small"].append((0 if c.country == me.country else 1, abs(abs(d) - 8), c.id))
    res = {}
    for k, v in out.items():
        res[k] = []
        for _, _, cid in sorted(v)[:60]:
            p, why = chance(g, cid)
            if p:
                c = g.w.clubs[cid]
                res[k].append({"club": cid, "name": c.name, "country": c.country, "strength": round(c.reputation), "odds": "good" if p >= .55 else "fair" if p >= .35 else "poor",
                               "asked": state(g)["asked"].get(cid) == g.year, "sum": yearly(g, cid)})
            if len(res[k]) >= 12:
                break
    return res


def to_json(g) -> dict:
    s = state(g)
    rows = []
    for x in s["list"]:
        c = g.w.clubs[x["club"]]
        rows.append({**x, "name": c.name, "country": c.country, "strength": round(c.reputation),
                     "talents": [{"id": p.id, "name": p.name, "age": p.age, "pos": p.position, "rating": round(p.rating)} for p in
                                 sorted((p for p in g.w.squad(c.id) if (p.age or 30) <= 23), key=lambda p: -(p.potential or 0))[:5]]})
    kids = [{"id": p.id, "name": p.name, "age": p.age, "pos": p.position, "rating": round(p.rating),
             "to": [[c, g.w.clubs[c].name] for c in offers(g, p)]} for p in sorted(g.w.squad(g.user), key=lambda p: -(p.potential or 0)) if (p.age or 30) <= 23 and not p.loan]
    return {"list": rows, "suggest": suggestions(g), "kids": [k for k in kids if k["to"]][:20], "years": YEARS, "max": MAX_EACH}
