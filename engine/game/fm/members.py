"""Season tickets and club members (sócio torcedor) of the user's club: how many there are and what they pay.

Season tickets are sold once a season (January, or July in countries that play from August), at a price for the whole
season; new buyers through the season pay their part of it. Members pay by the month, in three plans:

  0 supporter   no ticket: discounts, a card, a vote; from a third of a ticket a month
  1 half-price  half price on any home ticket
  2 all in      every home match included

How many join follows the size of the club's support (fm/fans.py), what the country is used to (CULTURE: members in
Brazil, Argentina, Portugal, Spain, Germany; season tickets in England, Germany, Netherlands...), the supporters' trust in the
manager, the season so far, and the prices, against the usual ones. They come and go by the week, not in a day.

Holders of a season ticket and "all in" members have paid already: their seats bring nothing at the gate, but the
ground is never empty.
"""
from __future__ import annotations

PLANS = ("Supporter", "Half-price", "All in")
PLAN_WHAT = ("Discounts, the club's card and a vote in the elections", "Half price at every home match", "Every home match included")
PLAN_USUAL = (.33, .85, 2.3)               # of the club's suggested ticket, a month
SHARE = (.55, .28, .17)                    # how the members split at the usual prices
SEASON_USUAL = 13.5                        # tickets: the usual price of a season ticket (17 to 19 home league matches)
# country -> (members, season tickets), of a usual full crowd of the club
CULTURE = {"Brazil": (1.25, .06), "Argentina": (1.6, .15), "Uruguay": (1.3, .10), "Chile": (.5, .15), "Paraguay": (.7, .10), "Portugal": (1.3, .38),
           "Spain": (.6, .62), "Germany": (1.4, .55), "England": (.45, .62), "Italy": (.15, .52), "France": (.12, .50), "Netherlands": (.35, .62),
           "Belgium": (.2, .55), "Scotland": (.25, .60), "Turkey": (.6, .40), "Mexico": (.15, .35), "USA": (.1, .50), "Japan": (.4, .35)}
PRESENT = .72                              # of the holders come to a given match
SUMMER = ("Brazil", "Argentina", "Uruguay", "Chile", "Paraguay", "Peru", "Colombia", "Ecuador", "Bolivia", "Venezuela", "USA", "Japan",
        "Norway", "Sweden", "Finland", "Ireland", "China", "South Korea", "Canada", "Greenland", "Madagascar")     # the countries that play from January


def state(g) -> dict:
    s = getattr(g, "club_members", None)
    if not isinstance(s, dict) or s.get("club") != g.user:
        s = g.club_members = {"club": g.user, "season": None, "plans": [None, None, None], "n": [0.0, 0.0, 0.0], "holders": 0.0,
                              "log": [], "paid": 0.0, "sold": None}
        t = targets(g, s)
        s["holders"], s["n"] = t[0], list(t[1:])
    return s


def usual(g) -> dict:
    from . import stadium
    t = stadium.suggested_price(g, g.user)
    r = lambda x: round(x, 1) if x < 10 else round(x)
    return {"season": r(t * SEASON_USUAL), "plans": [max(.5, r(t * k)) for k in PLAN_USUAL]}


def prices(g, s=None) -> dict:
    s = s or state(g)
    u = usual(g)
    return {"season": s["season"] or u["season"], "plans": [a or b for a, b in zip(s["plans"], u["plans"])]}


def _pull(price: float, ref: float) -> float:
    r = max(.05, price / max(.01, ref))
    return r ** -1.35 if r >= 1 else min(1.7, r ** -.55)


def _interest(g) -> float:
    """The trust and the season, about 1 for an ordinary year."""
    from . import confidence
    x = .45 + .0105 * confidence.state(g)["fans"]
    for o in confidence.state(g)["objectives"]:
        comp = g.comps.get(o["comp"])
        if comp is not None and comp.kind == "league" and "target" in o and confidence.progress(comp) > .15:
            place = confidence.position(g, o["comp"], g.user) or o["target"]
            x *= 1 + max(-.18, min(.18, .02 * (o["target"] - place)))
            break
    return x


def base(g) -> tuple:
    """(members, season tickets) at the usual prices in an ordinary year."""
    from . import fans, stadium
    c = g.w.clubs[g.user]
    m, t = CULTURE.get(c.country, (.25, .35))
    full = fans.crowd(fans.of(c)["size"]) * getattr(c, "crowd_k", 1.0)
    if getattr(c, "women", False):
        full = min(full, stadium.capacity_of(c))
        m *= .5
    return full * m, min(.75 * stadium.capacity_of(c), full * t)


def targets(g, s=None) -> list:
    """[season tickets, plan 0, plan 1, plan 2] the prices of today would settle at."""
    m, t = base(g)
    p, u, x = prices(g, s), usual(g), _interest(g)
    out = [t * x * _pull(p["season"], u["season"])] + [m * x * k * _pull(a, b) for k, a, b in zip(SHARE, p["plans"], u["plans"])]
    from . import stadium
    seats = .85 * stadium.capacity_of(g.w.clubs[g.user])
    if out[0] + out[3] > seats:                    # there are only so many seats
        k = seats / (out[0] + out[3])
        out[0], out[3] = out[0] * k, out[3] * k
    return out


def _season_month(g) -> int:
    return 1 if g.w.clubs[g.user].country in SUMMER else 7


def weekly(g):
    """People join and leave: a tenth of the way to where the prices and the season would settle."""
    if not g.user or getattr(g.w.clubs[g.user], "legend", ""):
        return
    s = state(g)
    t = targets(g, s)
    for i in range(3):
        s["n"][i] += .10 * (t[1 + i] - s["n"][i])
    left = _season_left(g)
    if t[0] > s["holders"] and left > .25:         # season tickets are only given up when the season ends
        new = .12 * (t[0] - s["holders"])
        s["holders"] += new
        _cash(g, new * prices(g, s)["season"] * left)


def _season_left(g) -> float:
    m = (g.date.month - _season_month(g)) % 12
    return max(0.0, 1.0 - (m + g.date.day / 31.0) / 11.0)


def _cash(g, x: float):
    g.w.clubs[g.user].money += x
    s = state(g)
    s["paid"] = s.get("paid", 0.0) + x


def monthly_dues(g):
    s = state(g)
    return sum(n * x for n, x in zip(s["n"], prices(g, s)["plans"]))


def monthly(g) -> float:
    """The first of the month: the members pay; in the month the season opens, the season tickets are renewed.
    Returns what has come in since the last time, for the accounts."""
    s = state(g)
    p = prices(g, s)
    _cash(g, monthly_dues(g))
    if g.date.month == _season_month(g) and s["sold"] != g.year:
        s["sold"] = g.year
        s["holders"] = .25 * s["holders"] + .75 * targets(g, s)[0]
        _cash(g, s["holders"] * p["season"])
        from . import messages
        from .transfers import eur
        messages.post(g, "finance", "Season tickets are on sale",
                      f"{round(s['holders']):,} supporters have bought their season ticket ({eur(s['holders'] * p['season'])}), and the club has "
                      f"{round(sum(s['n'])):,} members. Prices are set in Management › Members.")
    s["log"].append({"date": g.date.isoformat(), "holders": round(s["holders"]), "n": [round(x) for x in s["n"]],
                     "income": round(s["paid"])})
    del s["log"][:-36]
    paid, s["paid"] = s["paid"], 0.0
    return paid


def yearly(g) -> float:
    """What members and season tickets bring in a year, less the gates they do not pay."""
    if not g.user or getattr(g.w.clubs[g.user], "legend", ""):
        return 0.0
    from . import stadium
    s, p = state(g), prices(g)
    gate = PRESENT * (s["holders"] + s["n"][2]) * stadium.price_of(g, g.user) * 22
    return max(0.0, 12 * sum(n * x for n, x in zip(s["n"], p["plans"])) + s["holders"] * p["season"] - gate)


def present(g) -> float:
    """Those who have paid already and come to a home match."""
    s = getattr(g, "club_members", None)
    if not s or s.get("club") != g.user:
        return 0.0
    return PRESENT * (s["holders"] + s["n"][2])


def unpaid(g, crowd: int) -> float:
    """Seats of a home crowd that bring nothing at the gate (half-price members count half)."""
    s = getattr(g, "club_members", None)
    if not s or s.get("club") != g.user:
        return 0.0
    return min(.92 * crowd, present(g) + .5 * .45 * s["n"][1])


def set_prices(g, body: dict) -> dict:
    s, u = state(g), usual(g)

    def ok(v, ref):
        v = float(v or 0)
        if not v:
            return None
        if not .1 * ref <= v <= 8 * ref:
            raise ValueError
        return round(v, 1)
    try:
        season = ok(body.get("season"), u["season"])
        plans = [ok(v, r) for v, r in zip((list(body.get("plans") or []) + [0, 0, 0])[:3], u["plans"])]
    except (TypeError, ValueError):
        return {"ok": False, "msg": "Those prices are out of the question: stay between a tenth of the usual price and eight times it."}
    s["season"], s["plans"] = season, plans
    return {"ok": True, "msg": "Prices changed. The members come and go over the next weeks."}


def to_json(g) -> dict:
    s, p, u = state(g), prices(g), usual(g)
    t = targets(g, s)
    from . import stadium
    return {"holders": round(s["holders"]), "n": [round(x) for x in s["n"]], "total": round(sum(s["n"])), "prices": p, "usual": u,
            "custom": {"season": s["season"], "plans": s["plans"]}, "targets": [round(x) for x in t], "plans": list(PLANS), "what": list(PLAN_WHAT),
            "monthly": round(sum(n * x for n, x in zip(s["n"], p["plans"]))), "season_income": round(s["holders"] * p["season"]),
            "log": s["log"][-24:], "capacity": stadium.capacity_of(g.w.clubs[g.user]), "sale": _season_month(g)}
