"""Weather and pitches.

The weather of a match comes from where and when it is played: the country's climate (CLIMATE: mean temperature of
January and July, and the days of rain in those months; for Brazil, state by state), the kick-off (afternoon or
night) and the luck of the day, the same whenever it is asked (a hash of the date and the ground). Approximate climate
normals, good enough to tell Belém in January from Aberdeen in January.

A pitch has a quality, 0-100: what the club can pay for its grass (or an artificial one in a few countries), less what
the matches and the rain take from it, and what the groundsmen give back every day. The user chooses how much to spend.

What they change on the pitch (engine.py: Match.set_env): a wet or a poor pitch takes from the passing and dribbling
sides, not from the direct ones; wind spoils crosses and long balls; heat and mud tire; keepers drop wet balls; a bad
pitch hurts players. Both sides play on it, so it is an edge for whoever is built for it.
"""
from __future__ import annotations

import hashlib
from datetime import date

# country -> (January mean °C, July mean °C, rainy days in January, in July)
CLIMATE = {
    "Argentina": (24, 11, 9, 6), "Uruguay": (23, 11, 7, 8), "Paraguay": (28, 18, 9, 4), "Chile": (21, 9, 1, 6),
    "Bolivia": (17, 12, 18, 2), "Peru": (23, 17, 1, 1), "Ecuador": (19, 18, 13, 6), "Colombia": (21, 21, 9, 12),
    "Venezuela": (25, 26, 4, 14), "Mexico": (15, 20, 2, 18), "United States": (3, 25, 9, 9), "Canada": (-6, 21, 12, 11),
    "Costa Rica": (23, 23, 3, 20), "Honduras": (22, 25, 7, 14), "England": (5, 18, 13, 9), "Scotland": (4, 15, 17, 13),
    "Wales": (5, 16, 17, 12), "Northern Ireland": (5, 15, 17, 13), "Ireland": (6, 15, 16, 13), "Spain": (8, 25, 7, 2),
    "Portugal": (11, 23, 11, 1), "France": (5, 21, 11, 8), "Italy": (6, 25, 7, 4), "Germany": (1, 19, 11, 11),
    "Netherlands": (4, 18, 13, 11), "Belgium": (4, 18, 13, 11), "Luxembourg": (1, 18, 13, 11), "Switzerland": (1, 19, 10, 12),
    "Austria": (0, 21, 8, 10), "Poland": (-1, 19, 9, 10), "Czech Republic": (-1, 19, 8, 11), "Slovakia": (-1, 21, 8, 9),
    "Hungary": (0, 22, 7, 7), "Romania": (-2, 23, 6, 7), "Bulgaria": (0, 23, 7, 6), "Greece": (10, 28, 8, 1),
    "Turkey": (5, 25, 11, 2), "Türkiye": (5, 25, 11, 2), "Cyprus": (12, 28, 9, 0), "Croatia": (2, 23, 8, 8),
    "Serbia": (1, 23, 8, 7), "Slovenia": (0, 21, 7, 10), "Bosnia and Herzegovina": (0, 20, 9, 8), "Albania": (7, 25, 10, 3),
    "North Macedonia": (1, 24, 6, 5), "Montenegro": (6, 26, 11, 4), "Ukraine": (-4, 21, 9, 9), "Russia": (-7, 19, 11, 10),
    "Belarus": (-5, 18, 11, 11), "Denmark": (2, 18, 12, 10), "Sweden": (-2, 18, 10, 10), "Norway": (-3, 17, 10, 11),
    "Finland": (-6, 18, 10, 9), "Iceland": (0, 12, 14, 11), "Faroe Islands": (5, 11, 20, 6), "Greenland": (-8, 8, 8, 14), "Madagascar": (15, 21, 7, 0), "Israel": (13, 28, 9, 0), "Georgia": (3, 25, 5, 5),
    "Armenia": (-3, 26, 6, 3), "Azerbaijan": (4, 27, 6, 2), "Kazakhstan": (-10, 23, 7, 7), "Morocco": (13, 24, 7, 1),
    "Algeria": (11, 26, 10, 1), "Tunisia": (12, 28, 9, 1), "Egypt": (14, 29, 2, 0), "South Africa": (22, 12, 10, 3),
    "Nigeria": (27, 25, 1, 16), "Saudi Arabia": (15, 37, 2, 0), "United Arab Emirates": (19, 36, 2, 0), "Qatar": (18, 36, 2, 0),
    "Iran": (4, 30, 6, 1), "Japan": (6, 26, 6, 14), "South Korea": (-1, 26, 6, 16), "China": (-1, 27, 4, 13),
    "Australia": (23, 11, 8, 8), "New Zealand": (18, 9, 8, 15), "India": (17, 30, 2, 15), "Thailand": (28, 29, 2, 15),
    "Indonesia": (27, 27, 18, 7), "Malaysia": (27, 28, 12, 12),
}
STATES = {     # Brazil
    "AC": (26, 25, 21, 4), "AM": (27, 27, 20, 8), "RR": (28, 27, 4, 20), "AP": (26, 27, 23, 18), "PA": (26, 26, 24, 14),
    "RO": (26, 25, 20, 3), "TO": (26, 26, 18, 0), "MA": (27, 27, 17, 14), "PI": (28, 27, 13, 2), "CE": (28, 26, 11, 6),
    "RN": (28, 25, 7, 14), "PB": (28, 25, 8, 17), "PE": (28, 24, 10, 20), "AL": (27, 24, 7, 19), "SE": (28, 25, 5, 17),
    "BA": (27, 24, 9, 16), "MG": (24, 19, 17, 1), "ES": (27, 22, 12, 8), "RJ": (27, 22, 12, 5), "SP": (23, 16, 17, 5),
    "PR": (21, 13, 16, 9), "SC": (25, 16, 18, 9), "RS": (25, 14, 10, 11), "MS": (26, 21, 16, 4), "MT": (27, 24, 19, 1),
    "GO": (24, 22, 19, 0), "DF": (22, 20, 19, 0),
}
DEFAULT = (12, 20, 9, 8)
ARTIFICIAL = {"Norway": .5, "Finland": .5, "Iceland": .9, "Faroe Islands": .95, "Greenland": .95, "Sweden": .35, "Netherlands": .12, "Switzerland": .15,
              "Canada": .4, "United States": .15, "Kazakhstan": .5}      # share of the grounds with artificial turf

KINDS = {"sun": "Sunny", "cloud": "Cloudy", "night": "Clear night", "rain": "Rain", "storm": "Heavy rain", "snow": "Snow",
         "wind": "Strong wind", "heat": "Scorching heat", "cold": "Freezing cold", "fog": "Fog"}


def _u(*key) -> float:
    h = hashlib.blake2b("|".join(map(str, key)).encode(), digest_size=6).digest()
    return int.from_bytes(h, "big") / float(1 << 48)


def climate(country: str, state=None) -> tuple:
    if country in ("Brazil", "Brasil"):
        return STATES.get(state or "", (25, 20, 13, 8))
    return CLIMATE.get(country, DEFAULT)


def on(country: str, state, place: str, d: date) -> dict:
    """The weather at a ground on a day: {"kind", "temp", "wind", "wet"}."""
    import math
    a, b, ra, rb = climate(country, state)
    c = (1 + math.cos(2 * math.pi * (d.timetuple().tm_yday - 15) / 365.0)) / 2      # 1 in mid January, 0 in mid July
    mean, rain = b + (a - b) * c, (rb + (ra - rb) * c) / 31.0
    u, v, w, z = (_u(place, d.isoformat(), k) for k in "abcd")
    night = z < .55
    temp = mean + (u - .5) * 11 + (-1.5 if night else 3.5)
    wind = 4 + 26 * w ** 2.2
    if v < rain:
        heavy = v < rain * .28
        kind = "snow" if temp <= 1 else "storm" if heavy else "rain"
    elif wind > 24:
        kind = "wind"
    elif temp >= 31:
        kind = "heat"
    elif temp <= -2:
        kind = "cold"
    elif 1 < temp < 12 and u > .93:
        kind = "fog"
    else:
        kind = "night" if night else "cloud" if u < .35 else "sun"
    return {"kind": kind, "temp": round(temp), "wind": round(wind), "wet": kind in ("rain", "storm", "snow"), "night": night}


# ------------------------------------------------------------------------------------------------ pitches
CARE = {"low": ("Basic care", .55, 58), "normal": ("Normal care", 1.0, 72), "high": ("Top care", 1.8, 86),
        "elite": ("The best there is", 3.2, 97)}          # -> (label, share of the usual cost, what it can reach)
RECOVER = 1.1            # points a day towards what the care can reach
WEAR = 3.2               # points a match on a dry day
STATE_WORD = ((88, "Carpet"), (74, "Very good"), (58, "Good"), (42, "Worn"), (26, "Poor"), (0, "Terrible"))


def word(q: float) -> str:
    return next(w for lo, w in STATE_WORD if q >= lo)


def artificial(club) -> bool:
    x = getattr(club, "turf", None)
    if x is not None:
        return x == "artificial"
    share = ARTIFICIAL.get(getattr(club, "country", ""), 0.0)
    return bool(share) and _u("turf", club.id) < share


def usual(club) -> float:
    """The pitch a club of this size keeps."""
    return max(32.0, min(93.0, 34.0 + 0.62 * club.reputation + 14.0 * (_u("pitch", club.id) - .5)))


def pitches(g) -> dict:
    """The pitches that have something to tell: the user's, and those worn by matches. club id -> [quality, date]."""
    if not isinstance(getattr(g, "pitches", None), dict):
        g.pitches = {}
    return g.pitches


def target(g, club) -> float:
    if club.id == g.user:
        care = getattr(g, "pitch_care", "normal")
        return {"low": max(30.0, usual(club) - 16), "normal": usual(club), "high": max(86.0, usual(club) + 6),
                "elite": 97.0}.get(care, usual(club))
    return usual(club)


def quality(g, club) -> float:
    """The state of a club's pitch today."""
    if artificial(club):
        return 72.0
    row, top = pitches(g).get(club.id), target(g, club)
    if not row:
        return top
    q, since = row
    days = max(0, (g.date - since).days)
    step = RECOVER * days
    return min(top, q + step) if q < top else max(top, q - .5 * step)


def after_match(g, club, w: dict | None):
    """A match on it: the grass pays, more in the rain."""
    if club is None or artificial(club):
        return
    kind = (w or {}).get("kind")
    q = quality(g, club) - WEAR * (2.6 if kind == "storm" else 1.7 if kind in ("rain", "snow") else 1.0)
    pitches(g)[club.id] = [round(max(15.0, q), 1), g.date]


def care_cost(club, care: str) -> float:
    """A month's groundsmen, from the club's size."""
    r = max(20.0, club.reputation)
    return round(1500.0 * 1.085 ** (r - 30) * CARE.get(care, CARE["normal"])[1], -2)


def monthly(g):
    c = g.w.clubs.get(g.user) if g.user else None
    if c is not None and not getattr(c, "legend", ""):
        extra = care_cost(c, getattr(g, "pitch_care", "normal")) - care_cost(c, "normal")
        if extra:                                         # the usual care is in the running costs already
            c.money -= extra


# ------------------------------------------------------------------------------------------------ a match
def effects(w: dict | None, q: float = 70.0, turf: bool = False) -> dict:
    """What the day does to the football: factors on the sides' metrics (styles.team_metrics), on the legs, on the
    injuries and on the goals."""
    m, drain, injury, goals = {}, 1.0, 1.0, 1.0

    def f(keys, x):
        for k in keys:
            m[k] = m.get(k, 1.0) * x
    k = (w or {}).get("kind")
    if k == "rain":
        f(("build", "create", "flair"), .985); f(("gk",), .985); drain *= 1.04; injury *= 1.05
    elif k == "storm":
        f(("build", "create", "flair"), .960); f(("speed", "back_pace"), .975); f(("gk",), .970); drain *= 1.12; injury *= 1.15
    elif k == "snow":
        f(("build", "create", "flair"), .965); f(("speed", "back_pace"), .970); f(("gk",), .975); drain *= 1.10; injury *= 1.15
    elif k == "wind":
        f(("delivery", "air_att", "air_set"), .955); f(("build",), .985); goals *= .98
    elif k == "heat":
        f(("press",), .960); drain *= 1.22; goals *= .99
    elif k == "cold":
        f(("flair",), .985); injury *= 1.12
    elif k == "fog":
        f(("create",), .985)
    if (w or {}).get("temp", 20) >= 27 and k != "heat":
        drain *= 1.08
    if turf:
        f(("speed", "back_pace"), 1.008); injury *= 1.10
    elif q < 62:
        bad = min(1.0, (62 - q) / 40.0)
        f(("build", "create", "flair"), 1 - .045 * bad); f(("speed",), 1 - .015 * bad); drain *= 1 + .06 * bad; injury *= 1 + .30 * bad
        goals *= 1 - .015 * bad
    elif q > 84:
        f(("build", "create", "flair"), 1.006)
    return {"metrics": m, "drain": drain, "injury": injury, "goals": goals}


def ground(g, comp, f):
    """The club whose ground the match is played on (None: a national teams' tournament)."""
    from . import stadium
    st = comp.stage_for(f) if comp is not None else None
    if st is not None and getattr(st, "is_neutral", None) and st.is_neutral(f):
        try:
            v = stadium.neutral_ground(g, comp, f)
        except Exception:
            v = None
        if v in g.w.clubs:
            return g.w.clubs[v]
    return stadium.venue(g, f.home) if f.home in g.w.clubs else None


def of_match(g, comp, f, d=None) -> dict | None:
    """The day and the pitch of a fixture, for the screens and the engine."""
    c = ground(g, comp, f)
    if c is None:
        return None
    w = on(c.country, c.state, c.id, d or f.date)
    turf = artificial(c)
    q = quality(g, c)
    return {**w, "label": KINDS[w["kind"]], "pitch": round(q), "pitch_word": "Artificial turf" if turf else word(q), "turf": turf,
            "ground": c.id}


def advice(info: dict | None) -> str:
    """A line for the pre-match screen."""
    if not info:
        return ""
    k = info["kind"]
    if k in ("storm", "snow"):
        return "Heavy going: the short passing game suffers, strength and long balls do not."
    if k == "rain":
        return "A slippery ball: passing is a little harder, and keepers drop some."
    if k == "wind":
        return "The wind spoils crosses and long balls."
    if k == "heat":
        return "The heat drains the legs: pressing costs more."
    if not info["turf"] and info["pitch"] < 42:
        return "A bad pitch: dribblers and passers suffer, and players get hurt more easily."
    return ""
