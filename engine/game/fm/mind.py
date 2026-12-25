"""What a player is like in the head: mental attributes, hidden attributes and personality (1-99, as the rest).

EA's cards have vision, composure, reactions, aggression, interceptions and positioning. The attributes here are the
ones Football Manager has on top of those:

  mental       anticipation, bravery, concentration, decisions, determination, flair, leadership, off the ball,
               teamwork, work rate: how well a player uses what his feet can do;
  hidden       consistency (how much his level moves from match to match), big matches, injury proneness, dirtiness,
               versatility: shown only as what the staff has noticed;
  personality  ambition, professionalism, temperament, loyalty, pressure, sportsmanship, adaptability, controversy:
               they decide how he trains, what he asks for, how he takes a fine or a place on the bench.

Nobody publishes these figures for the 46,000 players of the game, so each player has his own, worked out from what
is known of him (his EA attributes, his age, his level) plus a part of his own that never changes (a hash of his id).
Where data/fm/attributes.csv has a player (figures read from Football Manager), those are used instead
(fm/fmdata.py). What happens in the career moves them: p.mind holds the points won or lost (mentoring, captaincy,
the training ground).

In a match (engine.py) the mental attributes count by how far a player is above or below what is usual for one of his
level, so the game as a whole scores as before: nobody gets better on average.
"""
from __future__ import annotations

import hashlib
import math

MENTAL = ("anticipation", "bravery", "concentration", "decisions", "determination", "flair", "leadership", "off_ball",
          "teamwork", "work_rate")
HIDDEN = ("consistency", "big_matches", "injury_proneness", "dirtiness", "versatility")
PERSONAL = ("ambition", "professionalism", "temperament", "loyalty", "pressure", "sportsmanship", "adaptability",
            "controversy")
KEYS = MENTAL + HIDDEN + PERSONAL
_I = {k: i for i, k in enumerate(KEYS)}
LABELS = {"anticipation": "Anticipation", "bravery": "Bravery", "concentration": "Concentration",
          "decisions": "Decisions", "determination": "Determination", "flair": "Flair", "leadership": "Leadership",
          "off_ball": "Off the ball", "teamwork": "Teamwork", "work_rate": "Work rate"}

# a table of the normal distribution, looked up with one byte of the player's hash (128 levels, sd 1)
_NORMAL = []
for _k in range(256):
    _u = (_k + 0.5) / 256.0
    _t = math.sqrt(-2.0 * math.log(min(_u, 1 - _u)))
    _z = _t - (2.515517 + 0.802853 * _t + 0.010328 * _t * _t) / (1 + 1.432788 * _t + 0.189269 * _t * _t + 0.001308 * _t ** 3)
    _NORMAL.append(-_z if _u < 0.5 else _z)

# attribute -> (what it leans on: EA sub-attributes and their weights, how much, how far players differ on their own)
LEAN = {
    "anticipation": ((("movement_reactions", .6), ("mentality_interceptions", .15), ("mentality_positioning", .25)), .75, 7),
    "bravery": ((("mentality_aggression", .7), ("power_strength", .3)), .45, 11),
    "concentration": ((("movement_reactions", .5), ("mentality_composure", .5)), .60, 9),
    "decisions": ((("mentality_vision", .35), ("movement_reactions", .35), ("mentality_composure", .3)), .75, 7),
    "determination": ((("mentality_aggression", .4), ("power_stamina", .6)), .25, 13),
    "flair": ((("skill_dribbling", .5), ("movement_agility", .3), ("skill_curve", .2)), .70, 9),
    "leadership": ((("mentality_composure", 1.0),), .25, 15),
    "off_ball": ((("mentality_positioning", .7), ("movement_acceleration", .3)), .75, 7),
    "teamwork": ((("attacking_short_passing", .5), ("power_stamina", .5)), .35, 12),
    "work_rate": ((("power_stamina", .8), ("mentality_aggression", .2)), .65, 9),
}
# hidden and personality: mean, spread, what age adds a year (from 25, to 33)
OWN = {"consistency": (60, 14, 1.2), "big_matches": (55, 15, 0.8), "injury_proneness": (40, 16, 0.4),
       "dirtiness": (42, 16, -0.5), "versatility": (50, 16, 0.3), "ambition": (56, 16, -1.2),
       "professionalism": (56, 15, 1.0), "temperament": (54, 16, 1.0), "loyalty": (52, 16, 0.8),
       "pressure": (54, 15, 0.8), "sportsmanship": (54, 15, 0.3), "adaptability": (54, 15, 0.0),
       "controversy": (32, 15, -0.6)}
AGE_LEADERSHIP = 1.9

_CACHE: dict = {}


def _hash(pid: str) -> bytes:
    return hashlib.blake2b(str(pid).encode(), digest_size=32, person=b"brfut-mind").digest()


def _real(p):
    from . import fmdata
    return fmdata.known(p)


def _cards(p) -> float:
    """From his record (fm/careers.py): a yellow card every five matches is the usual player's."""
    apps = shown = 0
    for r in (getattr(p, "seasons", None) or ())[-6:]:
        if r[2]:
            apps += r[2]
            shown += (r[5] or 0) + 2 * (r[6] or 0)
    return max(-12.0, min(18.0, 90.0 * (shown / apps - 0.18))) if apps >= 25 else 0.0


def usual_of(p, k: str, sub: dict, base: float, years: int) -> float:
    """A mental attribute as players of his level, with his EA figures, usually have it."""
    parts, share, _ = LEAN[k]
    if p.position == "GK":                       # his outfield figures say nothing about a keeper's head
        lean = 0.7 * base + 0.3 * sub.get("movement_reactions", base)
    else:
        lean = sum(w * sub.get(s, base) for s, w in parts)
    v = base + share * (lean - base)
    if k == "leadership":
        v = 0.55 * v + 0.45 * 56 - 4 + AGE_LEADERSHIP * years
    return v


def values(p) -> tuple:
    """The player's 23 figures, in the order of KEYS."""
    age = p.age or 26
    mind = getattr(p, "mind", None)
    stamp = (age, sum(mind.values()) if mind else 0, p.position)
    hit = _CACHE.get(p.id)
    if hit is not None and hit[0] == stamp:
        return hit[1]
    h = _hash(p.id)
    sub = (getattr(p, "ea", None) or {}).get("sub") or {}
    base = p.rating
    years = max(-8, min(8, age - 25))
    real = _real(p)
    out = []
    for i, k in enumerate(KEYS):
        if real is not None and real.get(k) is not None:
            v = real[k]
        elif k in LEAN:
            v = usual_of(p, k, sub, base, years)
            own = real.get("+" + k) if real is not None else None      # what Football Manager sees above or below that
            if own is None:
                own = LEAN[k][2] * _NORMAL[h[i]] * (0.55 if k == "leadership" else 1.0)
            v += own
        else:
            mean, sd, per_year = OWN[k]
            v = mean + sd * _NORMAL[h[i]] + per_year * years
            if k == "dirtiness":             # his aggression, and the cards he has really been shown
                v += 0.35 * (sub.get("mentality_aggression", 60) - 60) + _cards(p)
        if mind:
            v += mind.get(k, 0.0)
        out.append(int(max(1, min(99, round(v)))))
    out = tuple(out)
    _CACHE[p.id] = (stamp, out)
    return out


def get(p, key: str) -> int:
    return values(p)[_I[key]]


def of(p) -> dict:
    return dict(zip(KEYS, values(p)))


def shift(p, key: str, points: float):
    """The career moves an attribute: mentoring, a season as captain, a hard school. Never more than 25 points."""
    m = dict(getattr(p, "mind", None) or {})
    m[key] = round(max(-25.0, min(25.0, m.get(key, 0.0) + points)), 3)
    p.mind = m


# ------------------------------------------------------------------------------------------------ in a match
# what is usual for a player of his level: LEAN's own part has mean 0 around the player's rating, so the mean of the
# six below minus his expected value is about 0 over the players of the game
_BRAIN = ("anticipation", "concentration", "decisions", "off_ball", "teamwork", "work_rate")
_BI = [_I[k] for k in _BRAIN]
HEAD_EFFECT = 0.0011          # a point of the six's mean above what is usual: +0.11% (10 points: a rating point)
FORM_SD = (0.034, 0.008)      # how much his level moves from match to match: at consistency 1, and at 99
BIG_EFFECT = 0.025            # a final (weight 1): at big matches 99, and minus as much at 1


def head(p) -> float:
    """Factor on his level from the mental attributes."""
    v = values(p)
    sub = (getattr(p, "ea", None) or {}).get("sub") or {}
    if p.position == "GK":
        usual = 0.79 * p.rating + 0.21 * sub.get("movement_reactions", p.rating)
    else:
        usual = _usual(sub, p.rating)
    x = sum(v[i] for i in _BI) / len(_BI) - usual
    return 1.0 + HEAD_EFFECT * max(-15.0, min(15.0, x))


def _usual(sub: dict, base: float) -> float:
    s = 0.0
    for k in _BRAIN:
        parts, share, _ = LEAN[k]
        s += base + share * (sum(w * sub.get(a, base) for a, w in parts) - base)
    return s / len(_BRAIN)


def day_form(p, rng, big: float = 0.0) -> float:
    """His form on the day: near 1 for a consistent player, anywhere within a few points for one who is not; in a
    big match (0-1) also how he takes such days. The spread is even around his level."""
    k = pack(p)
    return max(0.88, min(1.12, 1.0 + rng.gauss(0.0, k[1]) + big * k[2]))


def foul_factor(p) -> float:
    """Relative chance that a foul is his: 1 for the usual player."""
    v = values(p)
    sub = (getattr(p, "ea", None) or {}).get("sub") or {}
    x = 0.75 * (v[_I["dirtiness"]] - 42) + 0.15 * (sub.get("mentality_aggression", 60) - 60)
    return math.exp(0.013 * max(-40.0, min(45.0, x)))


def card_factor(p) -> float:
    """Relative chance that his foul is booked: a hothead's more, a gentleman's less."""
    v = values(p)
    x = 0.6 * (54 - v[_I["temperament"]]) + 0.4 * (54 - v[_I["sportsmanship"]])
    return math.exp(0.010 * max(-40.0, min(40.0, x)))


def injury_factor(p) -> float:
    """Relative chance of an injury: about 0.6 for the hardest to hurt, 1.7 for the glass ones."""
    return math.exp(0.014 * (values(p)[_I["injury_proneness"]] - 42))


_PACKS: dict = {}


def pack(p) -> tuple:
    """What a match needs from him, worked out once: (head, spread of his form, nerve in a big match, fouls, cards,
    injuries, finishing, making, heading)."""
    v = values(p)
    hit = _PACKS.get(p.id)
    if hit is not None and hit[0] is v:
        return hit[1]
    c = v[_I["consistency"]] / 99.0
    nerve = 0.7 * (v[_I["big_matches"]] - 55) + 0.3 * (v[_I["pressure"]] - 54)
    out = (head(p), FORM_SD[0] + (FORM_SD[1] - FORM_SD[0]) * c, BIG_EFFECT * nerve / 45.0, foul_factor(p),
           card_factor(p), injury_factor(p), finishing(p), making(p), heading(p))
    _PACKS[p.id] = (v, out)
    return out


# ------------------------------------------------------------------------------------------------ personality
# a word for the whole, as the squad list shows it; the first that fits
TYPES = (
    ("leader", "Born leader", lambda v: v["leadership"] >= 78 and v["determination"] >= 68),
    ("model_pro", "Model professional", lambda v: v["professionalism"] >= 80 and v["temperament"] >= 60),
    ("driven", "Driven", lambda v: v["determination"] >= 80 and v["ambition"] >= 60),
    ("ambitious", "Ambitious", lambda v: v["ambition"] >= 78 and v["loyalty"] < 60),
    ("loyal", "Loyal", lambda v: v["loyalty"] >= 78),
    ("iron", "Iron nerves", lambda v: v["pressure"] >= 78),
    ("perfectionist", "Perfectionist", lambda v: v["professionalism"] >= 70 and v["ambition"] >= 68 and v["temperament"] < 50),
    ("troublemaker", "Troublemaker", lambda v: v["controversy"] >= 60 and v["professionalism"] < 50),
    ("hothead", "Hothead", lambda v: v["temperament"] <= 32),
    ("slack", "Casual", lambda v: v["professionalism"] <= 34),
    ("mercenary", "Mercenary", lambda v: v["loyalty"] <= 32 and v["ambition"] >= 60),
    ("fragile", "Fragile", lambda v: v["pressure"] <= 32),
    ("unambitious", "Unambitious", lambda v: v["ambition"] <= 32),
    ("professional", "Professional", lambda v: v["professionalism"] >= 66),
    ("determined", "Determined", lambda v: v["determination"] >= 70),
    ("light", "Light-hearted", lambda v: v["sportsmanship"] >= 66 and v["pressure"] >= 56),
    ("balanced", "Balanced", lambda v: True),
)
TYPE_DESC = {
    "leader": "The others follow this player: a captain, and a good mentor for the young ones.",
    "model_pro": "First to arrive and last to leave: grows faster, keeps the level longer, takes a fine without a word.",
    "driven": "Never gives a match up.", "ambitious": "Wants the biggest stage: a club that stops growing loses this player.",
    "loyal": "Happy to stay: asks for less to renew and rarely asks to leave.",
    "iron": "Plays the final as if it were a kickabout.",
    "perfectionist": "Demands as much from the others as from himself, and lets them know.",
    "troublemaker": "Late for training, in the papers, at war with someone: talent has its price.",
    "hothead": "One provocation away from a red card.", "slack": "Trains when in the mood: grows slower and is often late.",
    "mercenary": "Plays where the money is.", "fragile": "The big days weigh on these legs.",
    "unambitious": "Settled where he is.", "professional": "Does the job, every day.",
    "determined": "Works for everything.", "light": "Good for the dressing room.", "balanced": "No strong trait either way."}


def kind(p) -> tuple:
    v = of(p)
    for key, label, test in TYPES:
        if test(v):
            return key, label
    return "balanced", "Balanced"


def _level(x: float, words: tuple) -> str:
    return words[0] if x >= 75 else words[1] if x >= 60 else words[2] if x >= 42 else words[3] if x >= 28 else words[4]


def staff_view(p) -> list:
    """The hidden attributes as the staff would put them: only what stands out."""
    v = of(p)
    out = []
    say = lambda key, hi, lo, a=72, b=32: out.append(hi) if v[key] >= a else out.append(lo) if v[key] <= b else None
    say("consistency", "The same level every week", "Brilliant one week, missing the next", 75, 40)
    say("big_matches", "Grows in the big matches", "Shrinks in the big matches")
    say("injury_proneness", "Gets hurt easily", "Hardly ever gets hurt", 64, 22)
    say("dirtiness", "Leaves the foot in", "Rarely commits a foul", 68, 20)
    say("versatility", "Adapts to a new position quickly", "Lost outside the usual position", 74, 28)
    say("temperament", "Keeps cool", "Loses the temper easily")
    say("adaptability", "At home in any country", "Takes long to settle in a new country")
    say("controversy", "Likes a headline", "Keeps out of the papers", 62, 8)
    return out


def to_json(p, full: bool = True) -> dict:
    v = of(p)
    key, label = kind(p)
    from . import fmdata
    out = {"type": key, "label": label, "desc": TYPE_DESC.get(key, ""),
           "mental": [[LABELS[k], v[k]] for k in MENTAL], "notes": staff_view(p),
           "real": fmdata.known(p) is not None}
    if full:
        out["traits"] = [[n, _level(v[k], w)] for n, k, w in (
            ("Ambition", "ambition", ("very high", "high", "average", "low", "very low")),
            ("Professionalism", "professionalism", ("very high", "high", "average", "low", "very low")),
            ("Temperament", "temperament", ("very calm", "calm", "average", "short", "explosive")),
            ("Loyalty", "loyalty", ("very high", "high", "average", "low", "very low")))]
    return out


# ------------------------------------------------------------------------------------------------ playstyles that count
# EA's playstyles, weak foot and skill moves used to be shown only. What they change, each where it belongs:
SHOOT_PS = {"Finesse Shot": .04, "Power Shot": .04, "Low Driven Shot": .04, "Chip Shot": .02, "Acrobatic": .02,
            "Gamechanger": .04}
HEAD_PS = {"Precision Header": .10, "Aerial Fortress": .05}
MAKE_PS = {"Incisive Pass": .10, "Pinged Pass": .06, "Long Ball Pass": .04, "Tiki Taka": .06, "Whipped Pass": .08,
           "Inventive": .06, "Technical": .05, "Rapid": .05, "Trickster": .05, "First Touch": .04, "Quick Step": .05,
           "Press Proven": .03}
STOP_PS = {"Block": .008, "Intercept": .008, "Jockey": .007, "Slide Tackle": .006, "Anticipate": .008, "Bruiser": .005,
           "Aerial Fortress": .005, "Enforcer": .004}
KEEP_PS = {"Far Reach": .030, "Deflector": .025, "Footwork": .020, "Rush Out": .020, "Cross Claimer": .015,
           "Far Throw": .005}
DEAD_PS = {"Dead Ball": .14}


def _ps(p, table: dict) -> float:
    """The sum over his playstyles in the table; a Playstyle+ counts double."""
    ps = (getattr(p, "ea", None) or {}).get("playstyles") or ()
    x = 0.0
    for s in ps:
        plus = s.endswith("+")
        v = table.get(s[:-1] if plus else s)
        if v:
            x += v * (2.0 if plus else 1.0)
    return x


def finishing(p) -> float:
    """On the quality of his shots from open play: weak foot (3 is usual) and the shooting playstyles."""
    wf = (getattr(p, "ea", None) or {}).get("weak_foot") or 3
    return 1.0 + 0.025 * (wf - 3) + min(0.12, _ps(p, SHOOT_PS))


def making(p) -> float:
    """On how often the pass or the dribble before a goal is his: skill moves and the passing and dribbling playstyles."""
    sm = (getattr(p, "ea", None) or {}).get("skill_moves") or 2
    return 1.0 + 0.05 * (sm - 2) + min(0.35, _ps(p, MAKE_PS))


def heading(p) -> float:
    return 1.0 + _ps(p, HEAD_PS)


def dead_ball(p) -> float:
    return 1.0 + _ps(p, DEAD_PS)


def stopping(on: list) -> float:
    """On the quality of the shots a side concedes: its defensive and its keeper's playstyles."""
    x = 0.0
    for p, r in on:
        x += _ps(p, KEEP_PS) if r == "GK" else _ps(p, STOP_PS)
    return 1.0 - min(0.12, x)
