"""Stadiums: capacity, ticket prices, crowds, the fans' mood, and expansions (with a rented ground meanwhile).

Crowd. A club's fans (the demand for a home match) come from its fan base (fm/fans.py: size and loyalty, out of 5),
not from its seats, so a bigger ground (rented, or after an expansion) fills as far as the fans reach. Each match scales it by the opponent's pull, the competition (cups and knockouts
draw more), the fans' mood and the ticket price. The crowd is the demand up to the capacity of the ground used.
Loyalty fills the ground: while the supporters trust the club (the fans' confidence for the user's club, the team's
morale for the others: 70 and 60 or more), a share of the ground is taken whatever the match, all of it at loyalty 5
(fm/fans.loyal_fill); less trust, less of it in proportion; dearer tickets than suggested keep some away.

Ticket price. Every club has a suggested price (its country's price, scaled by its division). Above it the fans
react strongly (elasticity 1.3: higher prices only pay when the ground would be full anyway); below it mildly
(0.5: cheap tickets fill some seats, at a cost). So the suggested price is about the best for gate money unless the
ground sells out. High prices also cost the fans' mood after every home match, and the mood moves the demand; a
crowd helps the home side (fm/matchmodel.crowd_factor: about 10% more goals with a crowd than without).
The board does not weigh the fans' mood (only results and money, as before).

Expansion. Costs and building times interpolate between real projects and the classic Brazilian manager games:
  * cost per seat: the geometric mean of a real figure (about EUR 9,000 a seat in the big European leagues, 4,000
    elsewhere in Europe and Asia, 1,800 in South America and Africa: recent stand extensions such as Anfield Road,
    the Allianz Parque or Mineirão works) and the genre's ~65 ticket prices a seat;
  * time: the mean of a real build (12 months plus 12 for doubling the ground, at most 30) and the genre's ~2.3
    weeks per thousand seats.
While building, the club plays its home matches at a ground it rents: every club's ground has a standard rent per
match (8% of a full house at the suggested price there), and the owner must agree (a city rival rarely does).
"""
from __future__ import annotations

import hashlib
import math
import re
from datetime import timedelta
from typing import Optional

TICKET_PRICE = {"Brazil": 15.0, "England": 60.0, "Spain": 45.0, "Germany": 35.0, "Italy": 35.0, "France": 30.0,
                "Portugal": 20.0, "Netherlands": 30.0, "USA": 40.0, "Argentina": 12.0, "Saudi Arabia": 15.0,
                "Japan": 30.0, "Mexico": 15.0, "Scotland": 30.0, "Belgium": 25.0, "Turkey": 15.0}
DEFAULT_PRICE = 15.0
TICKET_PRICE.update({"Madagascar": 2.0, "Greenland": 5.0})
BIG_EUROPE = {"England", "Spain", "Germany", "Italy", "France"}
EUROPE_ASIA = {"Portugal", "Netherlands", "Belgium", "Turkey", "Scotland", "Switzerland", "Austria", "Greece",
               "Russia", "Ukraine", "Croatia", "Serbia", "Poland", "Czechia", "Denmark", "Norway", "Sweden", "Finland",
               "Hungary", "Slovakia", "Slovenia", "Japan", "South Korea", "China", "Saudi Arabia", "Qatar", "USA",
               "Australia", "Canada", "Ireland", "Wales", "Bosnia", "Iran", "Israel", "United Arab Emirates", "Iceland", "Faroe Islands"}
ELASTIC_ABOVE, ELASTIC_BELOW = 1.3, 0.5
RENT_SHARE = 0.08


def fill_rule(exposure: float, cup: bool) -> float:
    """The share of its own (original) ground a club's fans fill on an ordinary day."""
    return min(1.0, 0.25 + 0.009 * exposure + (0.15 if cup else 0.0))


def estimated_capacity(club) -> int:
    return int(2000 + 700 * max(0.0, club.exposure - 10))


def capacity_of(club) -> int:
    return club.capacity or estimated_capacity(club)


def division_price_factor(game, club_id: str) -> float:
    try:
        f = game.division_factor(club_id)
    except Exception:  # noqa: BLE001
        f = 1.0
    return max(0.35, min(1.0, f))


def suggested_price(game, club_id: str) -> float:
    club = game.w.clubs[club_id]
    base = TICKET_PRICE.get(club.country, DEFAULT_PRICE) * getattr(club, "price_k", 1.0)
    return round(base * division_price_factor(game, club_id) * (0.85 + 0.3 * min(1.0, club.exposure / 70.0)), 1)


def price_of(game, club_id: str) -> float:
    club = game.w.clubs[club_id]
    p = getattr(club, "ticket_price", None)
    return p if p else suggested_price(game, club_id)


def fan_base(club) -> float:
    """The supporters a match could draw: the club's original ground, or what its exposure would fill, whichever is
    more, so that a club with a small ground draws more at a bigger one (a rented ground, an expansion)."""
    base = getattr(club, "base_capacity", None) or capacity_of(club)
    return max(base, estimated_capacity(club))


def mood(club) -> float:
    return getattr(club, "fan_mood", None) if getattr(club, "fan_mood", None) is not None else 60.0


def price_factor(price: float, suggested: float) -> float:
    r = max(0.05, price / max(0.1, suggested))
    return r ** (-ELASTIC_ABOVE) if r >= 1 else r ** (-ELASTIC_BELOW)


def venue(game, club_id: str):
    """The ground a club plays its home matches at: its own, or the one it rents while building."""
    club = game.w.clubs[club_id]
    w = getattr(club, "works", None)
    if w and w.get("venue") in game.w.clubs:
        return game.w.clubs[w["venue"]]
    return club


_COORDS = None


def coords(club_id: str):
    """(lat, lon) of a club's ground (data/raw/wiki/stadium_coords.json, scripts/wiki_stadium_coords.py), or None."""
    global _COORDS
    if _COORDS is None:
        import json
        from pathlib import Path
        fn = Path(__file__).resolve().parents[2] / "data" / "raw" / "wiki" / "stadium_coords.json"
        try:
            _COORDS = {k: (v[0], v[1]) for k, v in json.loads(fn.read_text()).items()}
        except (OSError, ValueError):
            _COORDS = {}
    return _COORDS.get(club_id) or _EXTRA_COORDS.get(club_id)


_GROUPS = None


def real_groups() -> dict:
    """club id -> (league, group) of the divisions played by region, as in 2026-27 (data/fm/groups.json)."""
    global _GROUPS
    if _GROUPS is None:
        import json
        from pathlib import Path
        try:
            _GROUPS = {k: tuple(v) for k, v in json.loads((Path(__file__).resolve().parents[2] / "data" / "fm" / "groups.json").read_text()).items()}
        except (OSError, ValueError):
            _GROUPS = {}
    return _GROUPS


_PLACES = None


def _places() -> dict:
    global _PLACES
    if _PLACES is None:
        import json
        from pathlib import Path
        try:
            _PLACES = {k: v for k, v in json.loads((Path(__file__).resolve().parents[2] / "data" / "scope" / "club_places.json").read_text()).items() if k[0] != "_"}
        except (OSError, ValueError):
            _PLACES = {}
    return _PLACES


def latitude(club_id: str, league: str = "") -> float:
    """How far north the club is, to put it in a regional group (structure.regional_groups). A club without
    coordinates counts as the middle of its real group, else as the middle of the country."""
    here = coords(club_id) or _places().get(club_id)
    lid, i = real_groups().get(club_id, (None, 0))
    if here and not (league.startswith("POR") and here[1] < -12):           # (Madeira and the Azores play in the mainland's series)
        return here[0]
    middle = {"ITA-3": (45.4, 43.0, 40.8), "ENG-6": (53.4, 51.2), "POR-3": (41.0, 39.0), "POR-4": (41.5, 41.0, 39.9, 38.5)}
    m = middle.get(league) or middle.get(lid) or (0.0,)
    return m[i] if lid in middle and len(m) > i else sum(m) / len(m)


def distance_km(a: str, b: str) -> Optional[float]:
    pa, pb = coords(a), coords(b)
    if not pa or not pb:
        return None
    la1, lo1, la2, lo2 = map(math.radians, (pa[0], pa[1], pb[0], pb[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(min(1.0, math.sqrt(h)))


def travel_factor(km: float) -> float:
    """The share of the fans who follow the club to a ground this far away: all of them within the city (30 km),
    about 0.6 at 150 km, 0.35 from about 500 km on."""
    if km <= 30:
        return 1.0
    if km <= 150:
        return 1.0 - 0.4 * (km - 30) / 120
    return max(0.35, 0.6 - 0.25 * (km - 150) / 350)


_EXTRA_COORDS = {"ESPN:1068": (40.4362, -3.5995)}      # the Metropolitano, missing from stadium_coords.json


def _stem(name: str) -> str:
    """A club's name without the reserve-side marks: 'Atlético de Madrid (B)' -> 'atletico madrid'."""
    import re
    import unicodedata
    n = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    n = re.sub(r"\((b|ii|2|reserves?)\)|\b(b|ii|reserves?|de|del|la|cf|fc|sad)\b", " ", n)
    return " ".join(n.split())


def same_place(a, b) -> bool:
    """Same city: the same city in the data, the same ground, or one is the other's reserve side."""
    if a.city and b.city and a.city == b.city:
        return True
    if a.stadium and b.stadium and a.stadium == b.stadium:
        return True
    return _stem(a.name) == _stem(b.name) or a.id.split("/")[2:3] == b.id.split("/")[2:3] != []


def own_side(a, b) -> bool:
    """b is a's own reserve side (or parent), or plays at a's own ground."""
    if a.stadium and b.stadium and a.stadium == b.stadium:
        return True
    return _stem(a.name) == _stem(b.name) or a.id.split("/")[2:3] == b.id.split("/")[2:3] != []


def follow_factor(game, club_id: str, ground_id: str) -> float:
    """Fans who follow the club to another ground: all of them in its own city, fewer further away."""
    club, v = game.w.clubs[club_id], game.w.clubs[ground_id]
    if v is club or same_place(club, v):
        return 1.0
    km = distance_km(club_id, v.id)
    if km is not None:
        return travel_factor(km)
    if v.state and v.state == club.state and v.country == club.country:
        return 0.6
    return 0.35


def venue_factor(game, club_id: str) -> float:
    """Fans who follow the club to its rented ground (follow_factor)."""
    return follow_factor(game, club_id, venue(game, club_id).id)


def demand(game, comp, f) -> float:
    home, away = game.w.clubs[f.home], game.w.clubs.get(f.away)
    cup = comp is not None and comp.kind != "league"
    from . import fans
    d = fans.demand_base(home)                # the club's supporters (fm/fans.py), not its seats
    if comp is not None and comp.kind == "extra":
        d *= 0.85                             # an optional tournament (fm/extras.py) draws less than the season's
    elif cup:
        d *= 1.15
    if away is not None:                      # a small visitor draws fewer, a big one more
        d *= max(0.6, min(1.4, 1.0 + 0.008 * (away.exposure - home.exposure)))
    d *= 0.75 + 0.5 * mood(home) / 100.0
    d *= price_factor(price_of(game, f.home), suggested_price(game, f.home))
    d *= venue_factor(game, f.home)
    if away is not None:                      # a derby, or a rivalry born in the save, fills the ground
        from . import rivalry
        d *= 1.0 + 0.035 * rivalry.rating(game.w, f.home, f.away)
    if comp is not None:                      # the loyal: their share of the ground, whoever comes (fm/fans.py)
        cap = capacity_of(venue(game, f.home))
        loyal = min(cap * fans.loyal_fill(game, home), fans.LOYAL_REACH * fans.demand_base(home))
        p = price_factor(price_of(game, f.home), suggested_price(game, f.home))
        d = max(d, loyal * min(1.0, p))     # dearer tickets keep some of them away too
    if f.home == game.user:
        from . import members
        d = max(d, members.present(game))
    d *= getattr(home, "site_k", 1.0)         # where a new ground was built
    return d


def attendance(game, comp, f) -> int:
    return int(min(capacity_of(venue(game, f.home)), demand(game, comp, f)))


def capacity(game, f) -> int:
    return capacity_of(venue(game, f.home))


def after_home_match(game, comp, f, crowd: int):
    """Gate money (less the rent at a rented ground), the fans' mood, the user's gate log."""
    home = game.w.clubs[f.home]
    price = price_of(game, f.home)
    gross = crowd * price
    if f.home == game.user:                   # season tickets and members have paid already (fm/members.py)
        from . import members
        gross = (crowd - members.unpaid(game, crowd)) * price
    gross *= getattr(home, "box_k", 1.0)      # boxes and lounges of a new ground
    rent = 0.0
    w = getattr(home, "works", None)
    if w and w.get("venue"):
        rent = w.get("rent", 0.0)
        if w["venue"] in game.w.clubs:
            game.w.clubs[w["venue"]].money += rent
    home.money += gross - rent
    if f.home != game.user:
        return
    sug = suggested_price(game, f.home)
    m = mood(home)
    r = price / max(0.1, sug)
    m += -4.0 * (r - 1.0) if r > 1 else 1.5 * (1.0 - r)
    m += {1: 2.0, 0: -0.5, -1: -2.5}[(f.home_goals > f.away_goals) - (f.home_goals < f.away_goals)]
    home.fan_mood = max(5.0, min(100.0, m))
    log = getattr(home, "gate_log", None)
    if log is None:
        log = home.gate_log = []
    log.append({"date": f.date.isoformat(), "opp": f.away, "comp": comp.name if comp is not None else "Friendly",
                "crowd": crowd, "capacity": capacity(game, f), "price": price, "gross": round(gross),
                "rent": round(rent), "venue": venue(game, f.home).id})
    del log[:-40]


def neutral_match(game, comp, f, crowd: int, share: float):
    """A match at a neutral venue: no rent and no gate of its own for the nominal home club; both clubs get a share
    of the organisers' gate, and the user's fans react to the result as to an away match."""
    gross = crowd * price_of(game, f.home)
    for cid in (f.home, f.away):
        c = game.w.clubs.get(cid)
        if c is not None:
            c.money += gross * share
    if game.user in (f.home, f.away):
        club = game.w.clubs[game.user]
        mine, theirs = (f.home_goals, f.away_goals) if f.home == game.user else (f.away_goals, f.home_goals)
        if f.pens and mine == theirs:
            p = f.pens if f.home == game.user else f.pens[::-1]
            mine, theirs = p
        d = (mine > theirs) - (mine < theirs)
        club.fan_mood = max(5.0, min(100.0, mood(club) + {1: 2.0, 0: -0.5, -1: -2.5}[d]))


def away_result_mood(game, f):
    """Results away from home move the mood too (the user's club)."""
    if not game.user or f.away != game.user:      # unemployed, or not the user's away game
        return
    club = game.w.clubs[game.user]
    d = (f.away_goals > f.home_goals) - (f.away_goals < f.home_goals)
    club.fan_mood = max(5.0, min(100.0, mood(club) + {1: 2.0, 0: -0.5, -1: -2.5}[d]))


# ---------------------------------------------------------------- expansion
def real_cost_per_seat(country: str) -> float:
    if country in BIG_EUROPE:
        return 9000.0
    if country in EUROPE_ASIA:
        return 4000.0
    return 1800.0


def cost_per_seat(game, club_id: str) -> float:
    club = game.w.clubs[club_id]
    k = getattr(club, "price_k", 1.0)       # (a women's club: smaller, simpler stands)
    genre = 65.0 * TICKET_PRICE.get(club.country, DEFAULT_PRICE) * k
    return math.sqrt(real_cost_per_seat(club.country) * k * genre)


def expansion_quote(game, club_id: str, seats: int) -> dict:
    club = game.w.clubs[club_id]
    cap = capacity_of(club)
    share = seats / max(1, cap)
    cost = seats * cost_per_seat(game, club_id) * (1.0 + 0.25 * min(1.0, share)) + 250_000 * getattr(club, "price_k", 1.0)
    real_months = min(30.0, 12.0 + 12.0 * min(1.5, share))
    genre_months = 0.53 * seats / 1000.0          # ~2.3 weeks per thousand seats
    months = max(2.0, (real_months + genre_months) / 2.0)
    return {"seats": seats, "cost": round(cost, -3), "months": round(months, 1),
            "days": int(round(months * 30.4)), "new_capacity": cap + seats}


def expansion_options(game, club_id: str) -> list:
    cap = capacity_of(game.w.clubs[club_id])
    out, seen = [], set()
    for share in (0.1, 0.25, 0.5, 1.0):
        seats = max(1000, int(round(cap * share / 500.0)) * 500)
        if seats not in seen:
            seen.add(seats)
            out.append(expansion_quote(game, club_id, seats))
    return out


def rent_per_match(game, owner_id: str) -> float:
    return round(max(1500.0, RENT_SHARE * capacity_of(game.w.clubs[owner_id]) * suggested_price(game, owner_id)), -2)


def rental_options(game, club_id: str, limit: int = 40) -> list:
    """Grounds the club could rent while building: same country, nearest first (city, state, the rest)."""
    club = game.w.clubs[club_id]
    rows = []
    shared = {}                     # a ground several clubs list (a reserve side's parent ground): the main club's
    for c in game.w.clubs.values():
        if c.stadium and c.country == club.country:
            shared.setdefault(c.stadium, []).append(c)
    for c in game.w.clubs.values():
        if c.id == club_id or c.country != club.country or getattr(c, "works", None):
            continue
        if own_side(club, c):       # its own ground (under works) or its own reserve side's
            continue
        if c.stadium and any(o is not c and o.exposure > c.exposure for o in shared.get(c.stadium, [])):
            continue                # the ground is someone else's: its owner is offered instead
        cap = capacity_of(c)
        if cap < 2000:
            continue
        km = distance_km(club_id, c.id)
        same = same_place(club, c)
        near = 0 if same else 1 if (c.state and c.state == club.state) else 2
        rows.append((0 if same else km if km is not None else 10000 + 1000 * near, -cap, km, same, c))
    rows.sort(key=lambda x: (x[0], x[1]))
    return [{"club": c.id, "name": c.name, "stadium": c.stadium or f"{c.name}'s ground", "city": c.city,
             "capacity": capacity_of(c), "rent": rent_per_match(game, c.id),
             "km": round(km) if km is not None else None,
             "fans": round(100 * follow_factor(game, club_id, c.id)),
             "where": "same city" if same or (km is not None and km <= 30) else f"{km:,.0f} km away" if km is not None
             else "same state" if (c.state and c.state == club.state) else "elsewhere"}
            for _, _, km, same, c in rows[:limit]]


def rivals(game, a: str, b: str) -> bool:
    ca, cb = game.w.clubs[a], game.w.clubs[b]
    km = distance_km(a, b)
    same = (ca.city and ca.city == cb.city) or (km is not None and km <= 30)
    from . import rivalry
    if rivalry.rating(game.w, a, b) >= 5.0:
        return True
    if not same:
        return False
    return any(a in comp.clubs and b in comp.clubs for comp in game.comps.values()
               if comp.kind in ("league", "state", "regional"))


def owner_answer(game, club_id: str, owner_id: str) -> tuple[bool, str]:
    """Does the ground's owner agree to rent it? Settled once per pair and season (asking again changes nothing)."""
    owner = game.w.clubs[owner_id]
    h = int(hashlib.sha1(f"{club_id}|{owner_id}|{game.year}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    if rivals(game, club_id, owner_id):
        p, why = 0.15, f"{owner.name} will not share their ground with a city rival."
    else:
        p, why = 0.85, f"{owner.name} turn the offer down: their own fixtures come first."
    if owner_id == game.user:
        return False, "That is your own ground."
    return (h < p), ("" if h < p else why)


def start_expansion(game, club_id: str, seats: int, owner_id: str) -> str:
    club = game.w.clubs[club_id]
    if getattr(club, "works", None):
        return "The ground is already being expanded."
    if seats < 500:
        return "Pick an expansion."
    if owner_id not in game.w.clubs:
        return "Pick a ground to rent while the works go on."
    q = expansion_quote(game, club_id, seats)
    if club.money < q["cost"]:
        return f"Not enough money: the works cost €{q['cost']:,.0f}."
    if own_side(club, game.w.clubs[owner_id]):
        return "That is your own ground: rent another one while the works go on."
    ok, why = owner_answer(game, club_id, owner_id)
    if not ok:
        return why
    if getattr(club, "base_capacity", None) is None:
        club.base_capacity = capacity_of(club)
    club.money -= q["cost"]
    end = game.date + timedelta(days=q["days"])
    club.works = {"seats": seats, "cost": q["cost"], "start": game.date.isoformat(), "end": end.isoformat(),
                  "venue": owner_id, "rent": rent_per_match(game, owner_id)}
    owner = game.w.clubs[owner_id]
    game.news.append(f"{game.date}: Works to add {seats:,} seats to {club.stadium or 'the ground'} begin (€{q['cost']:,.0f},"
                     f" ready about {end}). Home matches meanwhile at {owner.stadium or owner.name}"
                     f" (€{club.works['rent']:,.0f} a match).")
    return ""


def daily(game):
    """Works that are done today."""
    today = game.date.isoformat()
    for c in game.w.clubs.values():
        pr = getattr(c, "project", None)
        if pr and today >= pr["end"]:
            _open_ground(game, c, pr)
    for c in game.w.clubs.values():           # every club's: works go on after a manager leaves
        w = getattr(c, "works", None)
        if w and today >= w["end"]:
            c.capacity = capacity_of(c) + w["seats"]
            c.works = None
            if c.id == game.user:
                from . import messages
                messages.note(game, "club", f"The works are done: {c.stadium or 'the ground'} now holds {c.capacity:,}.",
                              subject="Stadium works finished")


# ---------------------------------------------------------------- a new ground
# Built on another site while the club goes on playing at the old one. A seat costs a quarter more than one added to the old
# ground (land, access, everything around it), and it takes two to three and a half years. SITES: cost, crowd.
SITES = {"old": ("Next to the old ground", 1.0, 1.0), "centre": ("In the city centre", 1.30, 1.06), "outskirts": ("On the outskirts", .85, .93)}
BOXES = {"none": ("Plain", 1.0, 1.0), "some": ("Boxes and lounges", 1.12, 1.08), "many": ("Premium: boxes everywhere", 1.30, 1.16)}
DOWN = .15                   # paid when the works begin; the rest month by month until they end
NEW_SEAT, NEW_MIN, NEW_MAX = 1.25, 3000, 100_000


def ground_quote(game, club_id: str, seats: int, site: str = "old", boxes: str = "none") -> dict:
    c = game.w.clubs[club_id]
    seats = max(NEW_MIN, min(NEW_MAX, int(round(float(seats or 0) / 500.0)) * 500))
    s, b = SITES.get(site, SITES["old"]), BOXES.get(boxes, BOXES["none"])
    cost = seats * cost_per_seat(game, club_id) * NEW_SEAT * (1 + .25 * min(1.0, seats / 60_000)) * s[1] * b[1]
    months = int(round(max(20.0, min(42.0, 20 + seats / 2800.0))))
    old = .10 * capacity_of(c) * cost_per_seat(game, club_id)
    return {"seats": seats, "site": site, "boxes": boxes, "cost": round(cost, -4), "months": months, "down": round(DOWN * cost, -4),
            "monthly": round((1 - DOWN) * cost / months, -3), "old": round(old, -4), "crowd": s[2], "gate": b[2]}


def start_ground(game, seats, site: str, boxes: str, name: str, loan: float = 0, years: int = 15) -> str:
    from . import budgets
    c = game.w.clubs[game.user]
    if getattr(c, "project", None):
        return "A new ground is already being built."
    if getattr(c, "works", None):
        return "Finish the works on the old ground first."
    if site not in SITES or boxes not in BOXES:
        return "Pick a site."
    q = ground_quote(game, c.id, seats, site, boxes)
    if q["seats"] <= 1.05 * capacity_of(c) and boxes == "none" and site != "centre":
        return "A new ground has to be better than the old one."
    loan = max(0.0, min(q["cost"], float(loan or 0)))
    if c.money + loan < q["down"]:
        return f"You need {budgets._eur(q['down'])} to begin."
    if c.money + loan + 1.2 * budgets.income(game) * q["months"] / 12.0 * .35 < q["cost"]:
        return "The board will not sign this: the club cannot pay for it. Borrow more, or build smaller."
    if loan:
        r = budgets.borrow(game, loan, int(years or 15), "stadium")
        if not r["ok"]:
            return r["msg"]
    c.money -= q["down"]
    end = game.date + timedelta(days=int(q["months"] * 30.4))
    name = " ".join(str(name or "").split())[:40] or f"New {c.stadium or c.name}"
    c.project = {**q, "name": name, "start": game.date.isoformat(), "end": end.isoformat(), "left": q["cost"] - q["down"]}
    from . import confidence, messages
    confidence._move(confidence.state(game), "fans", 4.0)
    messages.note(game, "club", f"Work begins on {name}: {q['seats']:,} seats, ready about {end.strftime('%b %Y')}. Until then we play where we always have.",
                  subject="A new ground")
    return ""


def ground_monthly(game):
    c = game.w.clubs[game.user]
    pr = getattr(c, "project", None)
    if pr and pr["left"] > 0:
        x = min(pr["left"], pr["monthly"])
        c.money -= x
        pr["left"] -= x


def _open_ground(game, c, pr):
    old = c.stadium
    c.money -= pr["left"] - pr["old"]
    if getattr(c, "base_capacity", None) is None:
        c.base_capacity = capacity_of(c)
    c.capacity, c.stadium, c.project = pr["seats"], pr["name"], None
    c.site_k, c.box_k = pr["crowd"], pr["gate"]
    c.fan_mood = min(100.0, mood(c) + 15)
    if isinstance(getattr(game, "pitches", None), dict):
        game.pitches.pop(c.id, None)
    if c.id == game.user:
        from . import confidence, messages
        confidence._move(confidence.state(game), "fans", 8.0)
        confidence._move(confidence.state(game), "board", 5.0)
        messages.note(game, "club", f"{c.stadium} opens its gates: {c.capacity:,} seats. Goodbye, {old or 'old ground'}.", subject=f"Welcome to {c.stadium}")


def ground_json(game) -> dict:
    from . import budgets
    c = game.w.clubs[game.user]
    lo = int(round(capacity_of(c) / 1000.0)) * 1000
    return {"project": getattr(c, "project", None), "sites": [[k, *v] for k, v in SITES.items()], "boxes": [[k, *v] for k, v in BOXES.items()],
            "suggest": max(5000, int(round(1.5 * lo / 500.0)) * 500), "min": NEW_MIN, "max": NEW_MAX, "years": list(budgets.LONG),
            "bank": round(budgets.limit(game) * budgets.STADIUM_X), "works": bool(getattr(c, "works", None)), "money": round(c.money)}


def plain_place(name):
    """A city or stadium as it should read: no wiki markup ("{{nowrap|Maceió}}"), one ground when two were listed (the current
    one, the last), and no address after a Brazilian ground ("Barretão, Lagarto, Sergipe state, Brazil")."""
    if not name:
        return name
    n = re.sub(r"\{\{\s*\w+\s*\|\s*([^{}|]*)\}\}", r"\1", name)
    if "\n" in n:
        n = n.strip().split("\n")[-1].split(",")[0]
    if n.endswith("Brazil") and "," in n:
        n = n.split(",")[0]
    return n.strip()


def migrate(game):
    """Older saves: cities, stadium names and capacities from the data (world.load), the fans' mood."""
    from . import world
    data, cities = world.stadium_data(), world.club_cities()
    for cid, c in game.w.clubs.items():
        c.city, c.stadium = plain_place(c.city) or cities.get(cid), plain_place(c.stadium)
        if not c.stadium or not c.capacity:
            st = data.get(cid)
            if st:
                guessed = estimated_capacity(c)
                c.stadium = c.stadium or st.get("name")
                if not c.capacity and st.get("capacity"):
                    c.capacity = st["capacity"]
                    # a fan base set from the estimate (before the real capacity was known) follows the real one
                    if getattr(c, "base_capacity", None) and not getattr(c, "works", None) \
                            and abs(c.base_capacity - guessed) <= 0.25 * guessed:
                        c.base_capacity = c.capacity
        if getattr(c, "base_capacity", None) is None:
            c.base_capacity = capacity_of(c)
        if getattr(c, "fan_mood", None) is None:
            c.fan_mood = 60.0


# ---------------------------------------------------------------- the Stadium tab
class _Fix:            # a stand-in fixture for projections
    def __init__(self, home, away, date):
        self.home, self.away, self.date = home, away, date
        self.home_goals = self.away_goals = 0


def projection(game, club_id: str, price: float) -> dict:
    """An ordinary league match at this price: the crowd, the share of the ground and the gate."""
    club = game.w.clubs[club_id]
    league = next((c for c in game.comps.values() if c.kind == "league" and club_id in c.clubs), None)
    opps = [o for o in (league.clubs if league else []) if o != club_id and o in game.w.clubs]
    old = getattr(club, "ticket_price", None)
    club.ticket_price = price
    try:
        crowds = [attendance(game, league, _Fix(club_id, o, game.date)) for o in opps] or \
                 [attendance(game, None, _Fix(club_id, club_id, game.date))]
    finally:
        club.ticket_price = old
    crowd = sum(crowds) / len(crowds)
    cap = capacity_of(venue(game, club_id))
    from . import matchmodel
    return {"price": round(price, 1), "crowd": int(crowd), "fill": round(crowd / cap, 3) if cap else 0,
            "gate": round(crowd * price), "home_edge": round(100 * (matchmodel.crowd_factor(crowd / cap if cap else 0)
                                                                   - 1), 1)}


def tab_json(game) -> dict:
    cid = game.user
    club = game.w.clubs[cid]
    sug = suggested_price(game, cid)
    price = price_of(game, cid)
    w = getattr(club, "works", None)
    names = lambda i: game.w.clubs[i].name if i in game.w.clubs else i
    curve = [projection(game, cid, round(sug * r, 1)) for r in (0.4, 0.6, 0.8, 1.0, 1.25, 1.5, 2.0, 3.0)]
    return {"club": club.name, "stadium": club.stadium or f"{club.name}'s ground", "capacity": capacity_of(club),
            "estimated": not club.capacity, "city": club.city, "money": round(club.money),
            "price": price, "suggested": sug, "custom_price": bool(getattr(club, "ticket_price", None)),
            "mood": round(mood(club)), "now": projection(game, cid, price), "curve": curve,
            "fans": __import__("fm.fans", fromlist=["club_json"]).club_json(game, club),
            "works": dict(w, venue_name=names(w["venue"]),
                          venue_stadium=game.w.clubs[w["venue"]].stadium if w.get("venue") in game.w.clubs else "")
            if w else None,
            "options": [] if w else expansion_options(game, cid), "cost_per_seat": round(cost_per_seat(game, cid)),
            "log": [dict(x, opp_name=names(x["opp"])) for x in reversed(getattr(club, "gate_log", None) or [])][:15]}


def set_price(game, price) -> str:
    club = game.w.clubs[game.user]
    if price in (None, "", 0):
        club.ticket_price = None
        return ""
    try:
        p = float(price)
    except (TypeError, ValueError):
        return "Give a price in euros."
    sug = suggested_price(game, game.user)
    if not 0.2 * sug <= p <= 5 * sug:
        return f"Pick a price between €{0.2 * sug:.1f} and €{5 * sug:.1f}."
    club.ticket_price = round(p, 1)
    return ""


# ------------------------------------------------------------------------------------------------ neutral grounds
NEUTRAL_MIN = 30000          # a final's ground holds at least this many (else the biggest there is)


def neutral_ground(game, comp, f):
    """The club whose ground hosts a final at a neutral venue (chosen once, kept on the fixture): a continental or
    world final goes to one of the biggest grounds of a third country of the competition's confederation (neither
    finalist's), a national cup final to one of the country's biggest grounds that is neither finalist's own.
    None when no such ground is known."""
    have = getattr(f, "venue", None)
    if have and have in game.w.clubs:
        return have
    import random
    from . import intl, nations as N
    clubs = game.w.clubs
    sides = [clubs[c] for c in (f.home, f.away) if c in clubs]
    own = {(c.stadium or "").strip().lower() for c in sides} - {""}
    region = intl.comp_conf(game, comp.id, comp) if comp is not None else None
    national = comp is not None and comp.kind in ("cup", "league", "state", "playoff") and \
        getattr(comp, "country", None) in {c.country for c in sides}
    if national:
        pool = [c for c in clubs.values() if c.country == sides[0].country]
    else:
        away = {c.country for c in sides}
        pool = [c for c in clubs.values() if c.country not in away
                and (region in (None, "FIFA") or N.conf_of_country(c.country) == region)]
    pool = [c for c in pool if c.stadium and c.stadium.strip().lower() not in own and not getattr(c, "works", None)]
    best = {}
    for c in sorted(pool, key=lambda c: -capacity_of(c)):           # one club per ground (shared stadiums)
        best.setdefault(c.stadium.strip().lower(), c)
    grounds = list(best.values())
    big = [c for c in grounds if capacity_of(c) >= NEUTRAL_MIN][:12] or grounds[:3]
    if not big:
        return None
    rng = random.Random(f"venue|{comp.id if comp is not None else ''}|{f.date}|{f.home}|{f.away}")
    pick = rng.choices(big, [capacity_of(c) for c in big])[0]
    f.venue = pick.id
    return pick.id


def neutral_crowd(game, comp, f) -> int:
    """A final at a neutral ground is (nearly) full."""
    v = neutral_ground(game, comp, f)
    if v is None:
        return attendance(game, comp, f)
    import random
    rng = random.Random(f"crowd|{f.date}|{f.home}|{f.away}")
    return int(capacity_of(game.w.clubs[v]) * rng.uniform(0.88, 1.0))
