"""Shirt sales: replica jerseys bring the club money every month.

Units a season (rough real figures: the biggest clubs sell 2-3 million replica shirts a year, Flamengo about a
million, Benfica a couple of hundred thousand, a small Brazilian Série B club a few thousand):

    units = 250,000 * 10**(0.04 * (X - 50))   for exposure X >= 50
          = 250,000 * 10**(0.07 * (X - 50))   below 50 (small clubs sell few)
    times  fans      0.6 + 0.4 * the market multiplier of the country (commercial.MARKET: how much fans spend)
           maker     the kit maker's tier: 1.10 (tier 5) ... 0.80 (tier 1), 0.75 with no kit deal (distribution)
           hype      1 + the club's shirt hype (big names, below)
           clutter   the extra sponsor spots on the shirt (below)
    a season: X = 75: about 2.5 million; X = 65: 1 million; X = 50: 250,000; X = 37: 30,000; X = 25: 4,000.

Revenue: units * the retail price in the country (PRICE, EUR) * CLUB_SHARE (what reaches the club: the royalty on
the kit maker's sales and the club's own shops), paid monthly with the year's rhythm (MONTH_WEIGHT: the new kits in
July and August, Christmas in December). The biggest clubs take some 60M EUR a year, Flamengo about 13M, a club
of exposure 37 about 0.4M.

Big names. A player whose renown is at least 1.5 times his club's exposure is a big name there (a star the
club's fans did not expect). Signing one (a transfer, a free signing or a loan) raises the club's shirt hype by
    gain = min(1.5, 0.25 * (renown / exposure - 1) + 0.015 * (renown - exposure))
(Messi at Inter Miami, renown 80 against 45: +73%; a 40-renown veteran at a 24-exposure club: +40%). The hype
fades 6% a month above a floor: while big names are at the club, the floor is 0.6 of the gain each would bring
now. Selling one removes only the floor he held up: the shirts already bought stay bought and the hype fades as
it would, so a sale does not drop sales at once.

Price (the user's rules, 2026-12-22). Making and licensing a shirt costs COST_SHARE of the country's usual price
(PRICE): that is the lowest price allowed. Above it the user sets his club's price freely (club.shirt_price; None
= the usual price), the club earns price - cost on each shirt, and the price moves sales:
    units  times  exp(-ELASTICITY * (price / usual - 1)),   ELASTICITY = 1 / CLUB_SHARE
so at the usual price nothing changes (the club keeps CLUB_SHARE of it, as before) and the usual price is the one
that earns the most. 10% dearer: 36% fewer shirts, 8% less money; 10% cheaper: 58% more shirts, 14% less money.
Cheaper shirts please the fans (the user's rule): below the usual price their trust (fm/confidence.py) gains up to
FANS_TRUST a season, FANS_TRUST * sqrt(share of the way down from the usual price to the cost) (+2 about halfway,
+3 at cost), paid with the monthly sales (MONTH_WEIGHT), so a price cut only for a month brings that month's part.

Extra sponsor spots (fm/commercial.EXTRA_SLOTS: lower back, shoulder, side, hem, nape, shorts back, socks), beyond the usual
four (front, back, sleeve, shorts), clutter the shirt: with 1 extra sales are as they were, 2 cost 8%, 3 cost
13%, 4 cost 20%, 5 cost 22.5%, 6 cost 25% and 7 cost 27.5% (CLUTTER).
"""
from __future__ import annotations

PRICE = {"England": 95, "Spain": 90, "Germany": 90, "Italy": 90, "France": 85, "Netherlands": 85, "Portugal": 75,
         "USA": 90, "Saudi Arabia": 75, "Japan": 85, "Qatar": 80, "Switzerland": 90, "Belgium": 80, "Scotland": 80,
         "Turkey": 55, "Mexico": 60, "Brazil": 60, "Argentina": 45, "China": 55, "South Korea": 70, "Australia": 75,
         "Russia": 50}
CLUB_SHARE = 0.22
UNITS_AT_50 = 250_000
SLOPE_HIGH, SLOPE_LOW = 0.04, 0.07
MAKER = {5: 1.10, 4: 1.0, 3: 0.92, 2: 0.86, 1: 0.80}
NO_MAKER = 0.75
CLUTTER = {0: 1.0, 1: 1.0, 2: 0.92, 3: 0.87, 4: 0.80, 5: 0.775, 6: 0.75, 7: 0.725}
MONTH_WEIGHT = (0.07, 0.06, 0.06, 0.06, 0.07, 0.07, 0.12, 0.11, 0.09, 0.08, 0.08, 0.13)   # January ... December
BIG_RATIO = 1.5
HYPE_FADE = 0.06
HYPE_FLOOR = 0.6
HYPE_CAP = 2.0
COST_SHARE = 1 - CLUB_SHARE          # making and licensing a shirt, as a share of the usual price: the lowest price
ELASTICITY = 1 / CLUB_SHARE          # how strongly the price moves sales: the usual price earns the most
PRICE_MAX_X = 5                      # the dearest a shirt may be, times the usual price
FANS_TRUST = 3.0                     # the fans' trust a season from shirts sold at cost (less for a smaller cut)


def price(country: str) -> float:
    from .commercial import MARKET, MARKET_DEFAULT
    return PRICE.get(country, 30 + 40 * MARKET.get(country, MARKET_DEFAULT))


def unit_cost(club) -> float:
    """Making and licensing one shirt: the lowest price the club may charge."""
    return round(COST_SHARE * price(club.country))


def club_price(club) -> float:
    """What the club charges for a shirt: its own price if the user set one, else the country's usual price."""
    own = getattr(club, "shirt_price", None)
    return float(own) if own else price(club.country)


def margin(club) -> float:
    """What the club earns on each shirt sold."""
    own = getattr(club, "shirt_price", None)
    return own - unit_cost(club) if own else CLUB_SHARE * price(club.country)


def demand(club) -> float:
    """How the price moves sales: 1 at the country's usual price."""
    import math
    return math.exp(-ELASTICITY * (club_price(club) / price(club.country) - 1))


def fans_trust(club) -> float:
    """What a season of cheaper shirts adds to the fans' trust: 0 at the usual price or dearer."""
    usual, p = price(club.country), club_price(club)
    if p >= usual:
        return 0.0
    return FANS_TRUST * ((usual - p) / (usual - unit_cost(club))) ** 0.5


def set_price(g, value) -> dict:
    club = g.w.clubs[g.user]
    usual = round(price(club.country))
    if value in (None, ""):
        club.shirt_price = None
        return {"ok": True, "msg": f"Shirts back at the usual price, €{usual:,}."}
    try:
        v = round(float(value))
    except (TypeError, ValueError):
        return {"ok": False, "msg": "Give a price in euros."}
    lo, hi = unit_cost(club), PRICE_MAX_X * usual
    if v < lo:
        return {"ok": False, "msg": f"A shirt costs €{lo:,} to make and license: the price cannot be lower."}
    if v > hi:
        return {"ok": False, "msg": f"The price can be at most €{hi:,}."}
    club.shirt_price = None if v == usual else v
    return {"ok": True, "msg": f"Shirts now cost €{v:,}."}


def base_units(exposure: float) -> float:
    x = max(0.0, exposure)
    return UNITS_AT_50 * 10 ** ((SLOPE_HIGH if x >= 50 else SLOPE_LOW) * (x - 50))


def is_big(p, club) -> bool:
    return bool(p and club and club.exposure > 0 and p.renown >= BIG_RATIO * club.exposure)


def gain(p, club) -> float:
    """The shirt hype a big name's arrival brings (0 for anyone else)."""
    if not is_big(p, club):
        return 0.0
    return min(1.5, 0.25 * (p.renown / club.exposure - 1) + 0.015 * (p.renown - club.exposure))


def big_names(g, club) -> list:
    return [p for p in (g.w.players.get(pid) for pid in club.player_ids) if p and is_big(p, club)]


def floor(g, club) -> float:
    return min(HYPE_CAP, sum(HYPE_FLOOR * gain(p, club) for p in big_names(g, club)))


def extras(club) -> int:
    from .commercial import EXTRA_SLOTS
    return sum(1 for k in club.contracts if k.status == "active" and k.slot in EXTRA_SLOTS)


def clutter(n: int) -> float:
    return CLUTTER.get(n, CLUTTER[max(CLUTTER)])


def maker_factor(g, club) -> float:
    from . import commercial
    k = commercial.active(club, "kit")
    if not k:
        return NO_MAKER
    return MAKER[commercial.kit_tier(g.market.kit_reputation(k.partner))]


def season_units(g, club, n_extras: int = None) -> float:
    """The units a full season would sell at the club's present state."""
    from .commercial import MARKET, MARKET_DEFAULT
    fans = 0.6 + 0.4 * MARKET.get(club.country, MARKET_DEFAULT)
    hype = max(getattr(club, "shirt_hype", 0.0) or 0.0, floor(g, club))    # big names at the club hold it up
    n = extras(club) if n_extras is None else n_extras
    from .women import econ
    return base_units(club.exposure) * econ(club) * fans * maker_factor(g, club) * (1 + hype) * clutter(n) * demand(club)


def season_revenue(g, club, n_extras: int = None) -> float:
    return season_units(g, club, n_extras) * margin(club)


def on_signing(g, p, club_id: str):
    """A player joined club_id: a big name lifts its shirt sales (and the user hears of it)."""
    club = g.w.clubs.get(club_id)
    if club is None:
        return
    x = gain(p, club)
    if x <= 0:
        return
    club.shirt_hype = min(HYPE_CAP, (getattr(club, "shirt_hype", 0.0) or 0.0) + x)
    if club_id == getattr(g, "user", None):
        g.news.append(f"{g.date}: shirt sales jump: fans queue for {p.name}'s shirt (+{x * 100:.0f}% on the "
                      f"season's pace).")


def monthly(g):
    """The 1st of each month: every club is paid the month's shirt sales; the hype fades towards its floor."""
    m = g.date.month
    w = MONTH_WEIGHT[m - 1]
    for c in g.w.clubs.values():
        if not c.player_ids:
            continue
        units = season_units(g, c) * w
        money = units * margin(c)
        c.money += money
        if c.id == getattr(g, "user", None) and fans_trust(c) > 0:
            from . import confidence
            confidence._move(confidence.state(g), "fans", fans_trust(c) * w)
        log = getattr(c, "shirt_sales", None)
        if not log or log.get("year") != g.year:
            log = c.shirt_sales = {"year": g.year, "units": 0, "revenue": 0.0, "months": []}
        log["units"] += int(units)
        log["revenue"] += money
        log["months"].append([m, int(units), round(money)])
        hype = getattr(c, "shirt_hype", 0.0) or 0.0
        fl = floor(g, c)
        c.shirt_hype = round(max(fl, hype - HYPE_FADE * (hype - fl)), 4) if hype > fl else fl


def json(g, club) -> dict:
    """For the Sponsors page."""
    from .commercial import EXTRA_SLOTS
    n = extras(club)
    log = getattr(club, "shirt_sales", None) or {}
    this = log if log.get("year") == g.year else {"units": 0, "revenue": 0.0, "months": []}
    return {"units": this["units"], "revenue": round(this["revenue"]),
            "season_units": round(season_units(g, club)), "season_revenue": round(season_revenue(g, club)),
            "price": round(club_price(club)), "usual_price": round(price(club.country)), "cost": unit_cost(club),
            "margin": round(margin(club), 2), "demand": round(demand(club), 3), "fans_trust": round(fans_trust(club), 1),
            "price_max": PRICE_MAX_X * round(price(club.country)), "share": CLUB_SHARE,
            "hype": round(max(getattr(club, "shirt_hype", 0.0) or 0.0, floor(g, club)), 3), "maker": maker_factor(g, club),
            "started": bool(this["months"]),
            "extras": n, "clutter": clutter(n),
            "next_clutter": clutter(n + 1) if n < len(EXTRA_SLOTS) else None,
            "next_cost": round(season_revenue(g, club) - season_revenue(g, club, n + 1)) if n < len(EXTRA_SLOTS) else 0,
            "big_names": [{"id": p.id, "name": p.name, "renown": round(p.renown, 1),
                           "boost": round(HYPE_FLOOR * gain(p, club), 3)} for p in big_names(g, club)],
            "exposure": round(club.exposure, 1)}
