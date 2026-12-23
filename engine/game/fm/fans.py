"""Fan bases: how many supporters a club has (size) and how faithfully they stay (loyalty), both out of 5.

Size. The supporters a home match can draw before the day's factors (opponent, competition, mood, price, a rented
ground's distance, a derby): CROWD(size) = 3,633 * e^(0.554 * size), so 1 star draws about 6,300, 2 stars 11,000,
3 stars 19,000, 4 stars 33,000, 4.5 stars 44,000 and 5 stars 58,000 (fitted to the crowds the old rule gave the
clubs set by hand, whose grounds did not cap them). The ground only caps the crowd: a club playing at a bigger
ground (rented while it builds, or after an expansion) draws what its fans would.

Starting values. Clubs listed in data/fan_bases.json (the big and the famous of each country, set by hand from
their known support: Vasco 4.5 for size and 5 for loyalty, say) take those values; every other club is estimated
from what the game already knew of it, the crowd its own ground and exposure gave (the old attendance rule), so
its home matches draw as before. data/fan_bases.csv lists every club's starting values.

Change. At the end of each season the size moves towards what the club's last five seasons support:
    performance = mean season score (fm/exposure.py: the level of its league and continental cup plus its gains
                  against bigger clubs) + TITLE_SCORE for each title a season (league 1, continental 1.5, ...)
    expected    = the performance the club had when its fan base was set, plus SLOPE points for each star
                  gained or lost since then (SLOPE: how much more a club of one more star achieves in its country)
    gap         = performance - expected
A positive gap grows the size by GROW per point (slower for big clubs, at most MAX_GROW a season); a negative
one shrinks it by SHRINK per point times (1 - 0.19 * loyalty) (so a 5-star loyalty keeps 95% of the fall away),
at most MAX_SHRINK a season, and never below 60% of the largest size the club ever had. Vasco, fifteen seasons
in the second division, still keep about 4.2 of their 4.5 stars.

Loyalty does not change (for now): it sets how fast the fans leave in bad times, and how much of the base turns up
on an ordinary day (LOYAL_TURNOUT: 85% at 0 to 100% at 5).
"""
from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"
SET_FILE = DATA / "fan_bases.json"

CROWD_A, CROWD_B = 3633.0, 0.554           # CROWD(size) = A * e^(B * size)
MIN_SIZE, MAX_SIZE = 0.5, 5.0
GROW, SHRINK = 0.012, 0.012                # stars per point of gap and season
MAX_GROW, MAX_SHRINK = 0.25, 0.08
FLOOR_OF_PEAK = 0.6
SEASONS = 5
TITLE_SCORE = {"league": 8.0, "continental": 12.0, "world": 12.0, "cup": 5.0, "state": 2.5, "super": 1.5,
               "extra": 1.0}


def crowd(size: float) -> float:
    return CROWD_A * math.exp(CROWD_B * size)


def size_for(crowd_: float) -> float:
    return max(MIN_SIZE, min(MAX_SIZE, math.log(max(1.0, crowd_) / CROWD_A) / CROWD_B))


def loyal_turnout(loyalty: float) -> float:
    return 0.85 + 0.03 * loyalty


def _set_values() -> dict:
    try:
        return json.loads(SET_FILE.read_text())
    except (OSError, ValueError):
        return {}


def default_loyalty(club, size: float) -> float:
    """Clubs not set by hand: a steady 3, more for the bigger clubs of football's traditional heartlands."""
    l = 3.0 + (0.5 if size >= 3.5 else 0.0)
    if club.country in ("Brazil", "Argentina", "Uruguay", "Turkey", "Greece", "Scotland", "Serbia", "Chile",
                        "Paraguay", "Peru", "Colombia", "Germany", "England"):
        l += 0.5
    if club.country in ("USA", "Saudi Arabia", "China", "Australia", "Japan", "Qatar", "UAE"):
        l -= 0.5
    return max(1.0, min(5.0, l))


def estimate(club) -> tuple[float, float]:
    """(size, loyalty) from what the game knew: the crowd the old rule gave at the club's own ground."""
    from . import stadium
    base = getattr(club, "base_capacity", None) or stadium.capacity_of(club)
    c0 = base * stadium.fill_rule(club.exposure, False)
    size = size_for(c0 / loyal_turnout(3.5))
    loyalty = default_loyalty(club, size)
    size = size_for(c0 / loyal_turnout(loyalty))
    size = min(size, 0.6 + club.exposure / 20.0)    # a big municipal ground does not make a small club big
    return round(max(MIN_SIZE, size), 2), loyalty


def _key(club) -> str:
    return f"{club.country}|{club.name}"


def starting(club, table=None) -> dict:
    table = _set_values() if table is None else table
    hit = table.get(club.id) or table.get(_key(club))
    est_size, est_loyalty = estimate(club)
    if hit:
        size, loyalty, src = float(hit[0]), float(hit[1]), "set"
    else:
        size, loyalty, src = est_size, est_loyalty, "estimated"
    return {"size": size, "loyalty": loyalty, "peak": size, "start": size, "src": src, "log": []}


def of(club) -> dict:
    f = getattr(club, "fans", None)
    if f is None:
        f = club.fans = starting(club)
    return f


def ensure(game):
    """Every club has a fan base (a new game, or an older save: set from today's values)."""
    table = _set_values()
    fresh = [c for c in game.w.clubs.values() if getattr(c, "fans", None) is None]
    for c in fresh:
        c.fans = starting(c, table)
    if fresh:
        for c in fresh:
            c.fans["expected"] = performance(game, c)
        slopes(game, refresh=True)


# ------------------------------------------------------------------------------------------- loyalty and the gate
# Loyalty is what fills the ground: while the supporters trust the club (the user's fans' confidence TRUST_FULL or
# more; an AI club's team morale MORALE_FULL or more), a share of the ground is taken whatever the match: all of it
# at loyalty 5, loyal_share(loyalty) below. Less trust, less of it, in proportion. A ground
# far too big for the club is not filled (at most LOYAL_REACH times its ordinary crowd).
TRUST_FULL = 70.0            # the user's club: the fans' confidence that fills it
MORALE_FULL = 60.0           # the AI clubs: the team's morale that fills it
LOYAL_REACH = 3.0


def loyal_share(loyalty: float) -> float:
    """The share of the ground the loyal take when trust is high: 1 at loyalty 5, 0.25 at 1, linear between."""
    return max(0.0, min(1.0, 0.25 + 0.75 * (loyalty - 1.0) / 4.0))


def trust(game, club) -> float:
    """How much the supporters trust the club (0-100): the user's fans' confidence (Office), else the team's
    morale (the AI clubs' results)."""
    if club.id == getattr(game, "user", None):
        from . import confidence
        return float(confidence.state(game).get("fans", 50.0))
    from . import morale
    return float(morale.team(game, club.id))


def loyal_fill(game, club) -> float:
    """The share of its ground the club's loyal supporters fill whatever the match (before price)."""
    full = TRUST_FULL if club.id == getattr(game, "user", None) else MORALE_FULL
    k = max(0.0, min(1.0, trust(game, club) / full))         # below it, in proportion (morale 50: 5/6)
    return loyal_share(of(club)["loyalty"]) * k


def ordinary_crowd(game, club) -> int:
    """An ordinary home match today: the supporters' pull or the loyal fans' share of the ground (with today's trust
    and ticket price), whichever is more, up to the ground the club plays at."""
    from . import stadium
    ground = stadium.capacity_of(stadium.venue(game, club.id))
    base = demand_base(club)
    p = stadium.price_factor(stadium.price_of(game, club.id), stadium.suggested_price(game, club.id))
    loyal = min(ground * loyal_fill(game, club), LOYAL_REACH * base) * min(1.0, p)
    return int(round(min(ground, max(base, loyal)), -2))


def demand_base(club) -> float:
    """The supporters an ordinary home match draws (before the day's factors)."""
    f = of(club)
    return crowd(f["size"]) * loyal_turnout(f["loyalty"]) * getattr(club, "gate_k", 1.0)


# ------------------------------------------------------------------------------------------- change
def _titles(game, club_id: str, years: set) -> float:
    pts = 0.0
    for h in getattr(game, "history", []) or []:
        if h.get("year") not in years:
            continue
        kinds, names = h.get("kinds", {}), h.get("names", {})
        for cid, winner in (h.get("champions") or {}).items():
            if winner == club_id:
                kind = "extra" if cid.startswith("X-") else _kind(names.get(cid, cid), kinds.get(cid))
                pts += TITLE_SCORE.get(kind, 2.0) * (0.5 if "#" in cid else 1.0)
    return pts


def _kind(name: str, kind) -> str:
    from .celebrate import _kind as k
    try:
        return k(name, kind or "")
    except Exception:  # noqa: BLE001
        return kind or "cup"


def performance(game, club) -> float:
    """Mean season score of the last five seasons, with the titles won in them."""
    hist = (getattr(club, "exposure_history", None) or [])[-SEASONS:]
    if not hist:
        return 0.0
    years = {h["year"] for h in hist}
    return statistics.fmean(h["score"] for h in hist) + _titles(game, club.id, years) / len(hist)


_SLOPES: dict = {}


def slopes(game, refresh: bool = False) -> dict:
    """Points of performance per star, by country (the regression of performance on size; 6 at the least)."""
    key = id(game)
    if not refresh and _SLOPES.get("key") == key:
        return _SLOPES["by"]
    by_country: dict = {}
    for c in game.w.clubs.values():
        f = getattr(c, "fans", None)
        if f and f.get("expected") is not None:
            by_country.setdefault(c.country, []).append((f["size"], f["expected"]))
    out = {}
    allpts = [p for v in by_country.values() for p in v]
    for country, pts in list(by_country.items()) + [("*", allpts)]:
        if len(pts) >= 6:
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            mx, my = statistics.fmean(xs), statistics.fmean(ys)
            sxx = sum((x - mx) ** 2 for x in xs)
            b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
            out[country] = max(6.0, b)
    _SLOPES.update(key=key, by=out)
    return out


def season_end(game):
    """After the season's records are written (fm/exposure.close_season): every fan base moves."""
    ensure(game)
    sl = slopes(game)
    for c in game.w.clubs.values():
        f = c.fans
        perf = performance(game, c)
        if f.get("expected") is None:
            f["expected"] = perf
        slope = sl.get(c.country) or sl.get("*", 10.0)
        expected = f["expected"] + slope * (f["size"] - f["start"])
        gap = perf - expected
        if gap >= 0:
            d = min(MAX_GROW, GROW * gap * max(0.2, 1.2 - f["size"] / MAX_SIZE))
        else:
            d = max(-MAX_SHRINK, SHRINK * gap * (1.0 - 0.19 * f["loyalty"]))
        new = max(MIN_SIZE, min(MAX_SIZE, f["size"] + d))
        new = max(new, min(f["size"], FLOOR_OF_PEAK * f["peak"]))
        f["log"] = (f.get("log") or [])[-19:] + [{"year": game.year, "size": round(f["size"], 3),
                                                   "perf": round(perf, 1), "expected": round(expected, 1)}]
        f["size"] = round(new, 3)
        f["peak"] = max(f["peak"], f["size"])


# ------------------------------------------------------------------------------------------- screens
def stars(x: float) -> float:
    return round(x * 2) / 2


def club_json(game, club) -> dict:
    f = of(club)
    log = f.get("log") or []
    prev = log[-1]["size"] if log else f["start"]
    order = sorted(game.w.clubs.values(), key=lambda c: (-supporters(game, c), c.name))  # as the lists
    world_rank = order.index(club) + 1
    rank = [c for c in order if c.country == club.country].index(club) + 1
    return {"size": round(f["size"], 2), "size_stars": stars(f["size"]), "loyalty": f["loyalty"],
            "loyalty_stars": stars(f["loyalty"]), "trend": round(f["size"] - prev, 3), "peak": round(f["peak"], 2),
            "crowd": ordinary_crowd(game, club), "rank": rank, "country": club.country,
            "world_rank": world_rank, "clubs": len(order),
            "src": f.get("src"), "history": [{"year": x["year"], "size": x["size"]} for x in log],
            "supporters": round(supporters(game, club) * 1e6)}


# ------------------------------------------------------------------------------------------- supporters
# How many people support each club, and where: Brazil's clubs by state (and abroad), the others in their country and
# abroad by region (data/fan_counts.json, all estimates). The count at the start of a career is fixed by the data; it
# grows and shrinks with the fan base's size, every region alike: e^(COUNT_B * (size - starting size)).
COUNT_FILE = DATA / "fan_counts.json"
COUNT_B = CROWD_B
STATE_CAP = 86.0             # % of a state's people who follow a club, at most
GENERIC_TOP = 0.30           # a club with no figures of its own: its share of its country's club supporters is
GENERIC_K = 1.2              #   GENERIC_TOP * e^(GENERIC_K * (size - 5))
_COUNTS: dict = {}


def _count_data() -> dict:
    if "data" not in _COUNTS:
        _COUNTS["data"] = json.loads(COUNT_FILE.read_text())
    return _COUNTS["data"]


def _generic_abroad(D, country: str, home: float, size: float) -> dict:
    cont = D["continents"].get(country, "Europe")
    n = home * min(0.08, 0.02 * math.exp(0.8 * (size - 3)))
    spread = {cont: .6, "Europe": .25, "North and Central America": .15} if cont != "Europe" else \
        {"Europe": .7, "North and Central America": .15, "Asia": .1, "Oceania": .05}
    tot = sum(spread.values())
    return {r: n * v / tot for r, v in spread.items()}


def _split(D, key: str, n: float, home_cont: str) -> dict:
    sp = D["splits"][key]
    return {r: n * v for r, v in sp.items() if v > 0}


def base_counts(game) -> dict:
    """club id -> {"home": {region: millions}, "abroad": {region: millions}} at the fan base's starting size."""
    w = game.w
    hit = _COUNTS.get("base")
    if hit and hit[0] is w and hit[1] == len(w.clubs):
        return hit[2]
    from . import reserves
    D = _count_data()
    B = D["brazil"]
    out: dict = {}
    start = {c.id: of(c)["start"] for c in w.clubs.values()}
    reserve = {cid for cid in w.clubs if reserves.is_reserve(w, cid)}
    # ---- Brazil, state by state
    br = [c for c in w.clubs.values() if c.country == "Brazil" and c.id not in reserve and not c.id.startswith("LEG:")]
    by_name = {c.name: c for c in br}
    state_of = {c.id: (c.state or B["no_state"].get(c.name)) for c in br}
    shares = {st: dict(v) for st, v in B["states"].items()}
    # the clubs of the surveys: scaled outside their home state to their national share, no state's clubs together
    # above STATE_CAP of its people (the scaling is repeated, so a capped state's supporters go to the others)
    home_of = {name: state_of[by_name[name].id] for name in B["survey"] if name in by_name}
    for _ in range(12):
        for name, pct in B["survey"].items():
            if name not in home_of:
                continue
            home_st = home_of[name]
            home = B["pop"].get(home_st, 0) * shares.get(home_st, {}).get(name, 0) / 100
            rest = sum(B["pop"][st] * v.get(name, 0) / 100 for st, v in shares.items() if st != home_st)
            target = sum(B["pop"].values()) * pct / 100
            if rest > 0 and target > home:
                k = (target - home) / rest
                for st, v in shares.items():
                    if st != home_st and name in v:
                        v[name] *= k
        for st, v in shares.items():
            tot = sum(v.values())
            if tot > STATE_CAP:
                away = [n for n in v if n in home_of and home_of[n] != st]
                fixed = tot - sum(v[n] for n in away)
                k = max(0.0, (STATE_CAP - fixed) / max(1e-9, tot - fixed))
                for n in away:
                    v[n] *= k
    for c in br:
        out[c.id] = {"home": {}, "abroad": {}}
    for st, v in shares.items():
        pop = B["pop"][st]
        listed = set()
        for name, pct in v.items():
            c = by_name.get(name)
            if c is not None:
                out[c.id]["home"][st] = pop * pct / 100
                listed.add(c.id)
        local = [c for c in br if state_of[c.id] == st and c.id not in listed]
        wts = [math.exp(GENERIC_K * start[c.id]) for c in local]
        tot = sum(wts) or 1
        for c, wt in zip(local, wts):
            out[c.id]["home"][st] = pop * v.get("local_other", 1.0) / 100 * wt / tot
    for c in br:
        n = sum(out[c.id]["home"].values())
        out[c.id]["abroad"] = _split(D, B["abroad_split"], n * B["abroad"], "South America")
    # ---- the other countries
    others: dict = {}
    for c in w.clubs.values():
        if c.id in out or c.id in reserve:
            continue
        others.setdefault(c.country, []).append(c)
    for country, cs in others.items():
        pop, share = D["countries"].get(country, [5.0, 0.2])
        pool = pop * share
        set_ = {c.id: D["clubs"].get(f"{country}|{c.name}") for c in cs}
        used = sum(v[0] for v in set_.values() if v)
        gen = {c.id: GENERIC_TOP * math.exp(GENERIC_K * (start[c.id] - 5)) for c in cs if not set_[c.id]}
        room = max(0.0, 0.95 - used)
        k = min(1.0, room / sum(gen.values())) if gen and sum(gen.values()) > 0 else 1.0
        for c in cs:
            v = set_[c.id]
            if v:
                home = pool * v[0]
                out[c.id] = {"home": {country: home}, "abroad": _split(D, v[2], v[1], D["continents"].get(country, ""))}
            else:
                home = pool * gen[c.id] * k
                out[c.id] = {"home": {country: home}, "abroad": _generic_abroad(D, country, home, start[c.id])}
    for cid in reserve:              # a reserve side's supporters are its club's
        out[cid] = {"home": {}, "abroad": {}}
    _COUNTS["base"] = (w, len(w.clubs), out)
    return out


def count_factor(club) -> float:
    f = of(club)
    return math.exp(COUNT_B * (f["size"] - f["start"]))


def supporters(game, club) -> float:
    """The club's supporters, in millions."""
    b = base_counts(game).get(club.id) or {"home": {}, "abroad": {}}
    return (sum(b["home"].values()) + sum(b["abroad"].values())) * count_factor(club)


def regions_json(game, club) -> dict:
    """Where the club's supporters are: its country (Brazil: state by state) and abroad, region by region."""
    D = _count_data()
    b = base_counts(game).get(club.id) or {"home": {}, "abroad": {}}
    k = count_factor(club)
    names = D["brazil"]["names"]
    home_cont = D["continents"].get(club.country, "")
    home = sorted(([names.get(r, r), r, v * k] for r, v in b["home"].items() if v > 0), key=lambda x: -x[2])
    abroad = sorted((["Rest of " + r if r == home_cont else r, r, v * k] for r, v in b["abroad"].items() if v > 0),
                    key=lambda x: -x[2])
    total = sum(x[2] for x in home) + sum(x[2] for x in abroad)
    row = lambda x: {"name": x[0], "code": x[1], "fans": round(x[2] * 1e6), "pct": round(100 * x[2] / total, 2) if total else 0}
    return {"total": round(total * 1e6), "country": club.country, "by_state": club.country == "Brazil",
            "home": [row(x) for x in home], "abroad": [row(x) for x in abroad],
            "home_total": round(sum(x[2] for x in home) * 1e6), "abroad_total": round(sum(x[2] for x in abroad) * 1e6)}


SORTS = {"fans": lambda r: (-r["fans"], r["name"]),
         "size": lambda r: (-r["size"], -r["loyalty"], r["name"]),
         "loyalty": lambda r: (-r["loyalty"], -r["size"], r["name"]),
         "crowd": lambda r: (-r["crowd"], r["name"]),
         "rising": lambda r: (-r["trend"], -r["size"], r["name"]),
         "falling": lambda r: (r["trend"], -r["size"], r["name"])}


def table_json(game, country: str | None = None, sort: str = "fans") -> list:
    """Every club's fan base (or one country's), ranked; "world" is the place by size among all clubs."""
    rows = []
    for c in game.w.clubs.values():
        if country and c.country != country:
            continue
        f = of(c)
        rows.append({"id": c.id, "name": c.name, "country": c.country, "size": round(f["size"], 2),
                     "loyalty": f["loyalty"], "crowd": ordinary_crowd(game, c),
                     "trend": round(f["size"] - ((f.get("log") or [{}])[-1].get("size", f["start"])), 3),
                     "fans": round(supporters(game, c) * 1e6)})
    rows.sort(key=SORTS["fans"])
    for k, r in enumerate(rows):
        r["place"] = k + 1                   # by supporters, in the list asked for (the world, or the country)
    return sorted(rows, key=SORTS.get(sort, SORTS["fans"]))
