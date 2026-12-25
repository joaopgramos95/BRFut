"""Transfer deadline day, hour by hour (as in FIFA): on the last day of the window of the user's country the calendar
stops, and the day runs by the hour from FIRST to midnight. Every hour the world's clubs do business (fm/aimarket.py),
bids for the user's players come far more often than on any other day, some of them well over the odds, and what happens
scrolls by on a ticker. The user buys and sells as always. Then the window shuts."""
from __future__ import annotations

from . import aimarket, transfers as T
from .market import window_end

FIRST, LAST = 12, 24
BUSY = 3.0                    # an hour's chance of a bid, against an ordinary whole day's
WORLD = 2.2                   # the day's AI business, in ordinary days' worth


def _key(g) -> str:
    return g.date.isoformat()


def today(g) -> bool:
    return bool(g.user) and g.user in g.w.clubs and window_end(g.date, g.w.clubs[g.user].country) == g.date


def state(g):
    s = getattr(g, "deadline", None)
    return s if isinstance(s, dict) and s["day"] == _key(g) and s["club"] == g.user else None


def pending(g) -> bool:
    """It is deadline day and the user has not lived it yet."""
    if not today(g) or getattr(g, "replay", None):
        return False
    s = state(g)
    return s is None or s["hour"] < LAST


def open_(g) -> dict:
    s = state(g)
    if s is None:
        s = g.deadline = {"day": _key(g), "club": g.user, "hour": FIRST, "ticker": [], "seen": len(g.transfer_log)}
        for e in g.transfer_log[-400:]:                    # the morning's deals
            if e["date"] == _key(g):
                _tick(g, s, e, FIRST - 1)
    return s


def _tick(g, s, e, hour):
    if e["kind"] in ("released", "contract ended", "academy") or not e["to"]:
        return
    s["ticker"].append({"h": hour, "pid": e["pid"], "name": e["name"], "from": e["from_name"], "to": e["to_name"], "to_id": e["to"], "from_id": e["from"],
                        "fee": e["fee"], "rating": round(e["rating"]), "kind": e["kind"], "mine": g.user in (e["from"], e["to"])})


def hour(g) -> dict:
    """The next hour passes."""
    s = open_(g)
    if s["hour"] >= LAST:
        return {"ok": False, "msg": "The window has closed."}
    before, offers = len(g.transfer_log), {o["id"] for o in g.inbox}
    last = g.transfer_log[-1] if g.transfer_log else None
    k = 1.6 if s["hour"] >= LAST - 3 else 1.0               # the last hours are the busiest
    st = aimarket.state(g)
    land = g.w.clubs[g.user].country
    clubs = [c for c in aimarket._buyers(g) if T.window_open(g.date, c.country)]
    share = aimarket.SUMMER_SHARE / 60.0 * WORLD / (LAST - FIRST) * k
    g.rng.shuffle(clubs)
    for c in clubs:
        if g.rng.random() < aimarket.rate(c.reputation) * share * (2.5 if c.country == land else 1.0):
            aimarket.shop(g, c, st)
    T.offers(g, BUSY * k / 2.0)
    s["hour"] += 1
    new = g.transfer_log[before:] if len(g.transfer_log) >= before else g.transfer_log[g.transfer_log.index(last) + 1:] if last in g.transfer_log else []
    for e in new:
        _tick(g, s, e, s["hour"])
    s["ticker"] = s["ticker"][-120:]
    got = [o for o in g.inbox if o["id"] not in offers]
    for o in got:                                            # they do not have a week to think about it
        o["expires"] = _key(g)
        if o["kind"] == "bid" and g.rng.random() < .35:
            x = g.rng.uniform(1.05, 1.30)
            o["fee"], o["max"] = round(o["fee"] * x, -3), round(o["max"] * x, -3)
    if s["hour"] >= LAST:
        g.inbox = [o for o in g.inbox if o["kind"] == "option" or o["expires"] > _key(g)]
        g.news.append(f"{g.date}: The transfer window has closed.")
    return {"ok": True, "msg": "", "new": len(got)}


def finish(g):
    """The user lets the day go by."""
    open_(g)
    while state(g)["hour"] < LAST:
        hour(g)


def to_json(g) -> dict:
    s = open_(g)
    names = lambda c: g.w.clubs[c].name if c in g.w.clubs else ""
    spent = sum(t["fee"] or 0 for t in s["ticker"])
    offers = []
    for o in g.inbox:
        p = g.w.players.get(o["pid"])
        if p is not None:
            offers.append({k: o.get(k) for k in ("id", "kind", "pid", "fee", "share", "option", "obligation")} | {"name": p.name, "club": names(o.get("club"))})
    talks = [{"pid": k, "name": g.w.players[k].name, "stage": d["stage"], "kind": d["kind"]} for k, d in g.deals.items() if k in g.w.players and d["stage"] in ("club", "player")]
    return {"hour": s["hour"], "first": FIRST, "last": LAST, "over": s["hour"] >= LAST, "ticker": list(reversed(s["ticker"])), "spent": round(spent), "offers": offers, "talks": talks,
            "country": g.w.clubs[g.user].country}
