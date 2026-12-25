"""Training (weekly) and ageing (yearly).

Training. Every Monday each club's plan is applied to its players:
  focus      which attributes grow faster (or, for "tactical", familiarity with a style of play; for
             "set_pieces", the squad's penalties, free kicks and deliveries; for "recovery", energy or faster
             healing instead of growth);
  target     the emphasis inside the focus (TARGETS): e.g. speed or endurance for physical work, or the style
             the tactical sessions drill (to have a second style ready to switch to during a match);
  intensity  light / normal / hard: scales growth, energy cost and the risk of a training injury.
Growth and decline themselves are monthly, from age, potential, playing time and form (fm/development.py); the
focus and intensity set here decide which attributes grow and how fast.

Ageing. At the end of each season every player is one year older. From his personal decline age
(about 35 for outfield players, about 38.5 for goalkeepers, with a small individual spread: EA FC's
scheme, which starts about 32, three years later) his attributes
fall, physical ones first, a month at a time (fm/development.py); the fall grows with each year past that age.
Physical training softens the physical decline a little.
"""
from __future__ import annotations

import random

from .model import ATTRIBUTES

FOCUS = {
    "balanced": {a: 1.0 for a in ATTRIBUTES},
    "physical": {"pace": 1.6, "physical": 2.0, "stamina": 2.0},
    "technical": {"technique": 2.0, "passing": 1.8, "shooting": 1.2},
    "attacking": {"shooting": 2.2, "technique": 1.3, "aerial": 1.2, "pace": 1.1},
    "defending": {"defending": 2.2, "aerial": 1.4, "physical": 1.2},
    "goalkeeping": {"goalkeeping": 2.5},
    "tactical": {},          # no individual growth to speak of; raises familiarity with the club's style
    "recovery": {},          # no growth; players recover energy faster
}
FOCUS["set_pieces"] = {}     # no general growth; the set-piece skills (EA sub-attributes) of the squad improve
FOCUS_LABELS = {"balanced": "Equilibrado", "physical": "Físico", "technical": "Técnico", "attacking": "Ataque",
                "defending": "Defesa", "goalkeeping": "Goleiros", "tactical": "Tático", "set_pieces": "Bola parada",
                "recovery": "Recuperação"}
# The emphasis inside a focus (the plan's "target" for that focus). For the attribute focuses: growth weights that
# replace the focus's own; "all" keeps them. Tactical: the style to drill (any style; default the one in use).
TARGETS = {
    "physical": {"all": ("All-round", None),
                 "speed": ("Speed", {"pace": 2.6, "physical": 0.8, "stamina": 0.8}),
                 "endurance": ("Endurance", {"stamina": 2.8, "pace": 0.8, "physical": 1.0}),
                 "strength": ("Strength and jumping", {"physical": 2.4, "aerial": 1.6, "stamina": 0.8})},
    "technical": {"all": ("All-round", None),
                  "passing": ("Passing and vision", {"passing": 2.8, "technique": 1.0}),
                  "control": ("Dribbling and ball control", {"technique": 2.8, "passing": 0.9}),
                  "shooting": ("Shooting technique", {"shooting": 2.4, "technique": 1.2})},
    "attacking": {"all": ("All-round", None),
                  "finishing": ("Finishing", {"shooting": 3.0, "technique": 0.9}),
                  "crossing": ("Crossing and heading", {"aerial": 2.4, "passing": 1.4}),
                  "runs": ("Runs in behind", {"pace": 2.0, "technique": 1.3, "shooting": 1.0})},
    "defending": {"all": ("All-round", None),
                  "tackling": ("Marking and tackling", {"defending": 3.0}),
                  "aerial": ("Aerial duels", {"aerial": 2.4, "physical": 1.4, "defending": 0.9}),
                  "recovery_pace": ("Recovery runs", {"pace": 1.8, "stamina": 1.2, "defending": 1.3})},
    "goalkeeping": {"all": ("All-round", None),
                    "stopping": ("Shot-stopping", {"goalkeeping": 3.0}),
                    "distribution": ("Distribution", {"goalkeeping": 1.6, "passing": 2.0})},
    "set_pieces": {"all": ("All set pieces", None),
                   "penalties": ("Penalties", None), "free_kicks": ("Free kicks", None), "corners": ("Corners and crosses", None)},
    "recovery": {"rest": ("Rest (energy)", None), "rehab": ("Rehabilitation (injuries heal faster)", None)},
}
# set pieces: the EA sub-attributes each drill raises (fm/matchmodel.py pen_skill / fk_skill / delivery_skill)
SET_PIECE_SUBS = {"penalties": ("mentality_penalties",), "free_kicks": ("skill_fk_accuracy", "skill_curve"),
                  "corners": ("attacking_crossing", "skill_curve")}
SET_PIECE_WEEKLY = 0.35      # expected sub-attribute points a week for a designated taker at normal intensity
TACTICAL_DRILL = 0.04        # familiarity a week for the drilled style (tactical focus, normal intensity)
MATCH_FAMILIARITY = 0.015    # familiarity a week for the style the team plays its matches in
ROUTINE = 0.012              # familiarity a week for the style in use under any other focus


def target(plan: dict, focus: str = None):
    focus = focus or plan.get("focus", "balanced")
    return (plan.get("targets") or {}).get(focus)


def targets_json(styles: dict) -> dict:
    out = {f: [{"id": k, "label": v[0]} for k, v in opts.items()] for f, opts in TARGETS.items()}
    out["tactical"] = [{"id": "", "label": "The style in use"}] + [{"id": k, "label": v["en"]} for k, v in styles.items()]
    return out
INTENSITY = {  # growth multiplier, daily energy recovery multiplier (fm/energy.py), weekly training-injury chance
    "light": (0.6, 1.2, 0.0015),
    "normal": (1.0, 1.0, 0.003),
    "hard": (1.45, 0.85, 0.007),
}


def recovery_mult(plan: dict) -> float:
    """How fast the club's players get their energy back, day by day: light training and the Recovery focus (rest,
    as FC's Rest & Recovery days) speed it up, hard training slows it down."""
    if plan.get("custom"):                     # the day-by-day programme (fm/camp.py)
        return plan["custom"]["recovery"]
    rec = INTENSITY.get(plan.get("intensity", "normal"), INTENSITY["normal"])[1]
    if plan.get("focus") == "recovery":
        rec *= 1.1 if target(plan) == "rehab" else 1.3
    return rec
WEEKLY_BASE = 0.075          # attribute points per week for a fully growing player in a non-focus attribute
FOCUS_DEFAULT = 0.45         # multiplier for attributes the focus does not name


def growth_factor(age, rating: float, potential: float) -> float:
    if age is None:
        age = 26
    by_age = 1.0 if age <= 18 else 0.85 if age <= 20 else 0.6 if age <= 22 else 0.35 if age <= 24 else \
        0.15 if age <= 27 else 0.05
    room = max(0.0, potential - rating)
    return by_age * min(1.0, room / 3.0)


def weekly(club, players: list, style: str, rng: random.Random, takers: dict = None, learn: float = 1.0) -> list:
    """Apply one week of training to a club. Returns news lines (training injuries).
    takers: the club's chosen set-piece takers ("pen"/"fk"/"corner" -> player id), who drill set pieces most.
    learn: how fast the players pick up the style in use (an AI club's manager: fm/coaching.learn_rate)."""
    plan = club.training
    fname = plan.get("focus", "balanced")
    focus = FOCUS.get(fname, FOCUS["balanced"])
    tgt = target(plan)
    if fname in TARGETS and tgt in TARGETS[fname] and TARGETS[fname][tgt][1]:
        focus = TARGETS[fname][tgt][1]
    mult, energy, injury = INTENSITY.get(plan.get("intensity", "normal"), INTENSITY["normal"])
    custom = plan.get("custom")
    if custom:
        fname, mult, injury = "balanced", custom["mult"], custom["injury"]
    injury *= plan.get("care", 1.0)                 # the fitness coach (fm/staff.py)
    news = []
    rehab = fname == "recovery" and tgt == "rehab"
    for p in players:
        if p.injured_days:
            if rehab and p.injured_days > 1:
                p.injured_days = max(1, p.injured_days - 2)     # the medical staff's week: two days less out
            continue
        if fname == "set_pieces":
            _set_pieces(p, tgt or "all", takers or {}, mult, rng)
        g = 0.0           # growth is monthly now, from playing time and form as well (fm/development.py)
        if g > 0 and focus:
            for a in ATTRIBUTES:
                if p.position != "GK" and a == "goalkeeping":
                    continue
                w = focus.get(a, FOCUS_DEFAULT)
                p.attrs[a] = min(99.0, p.attrs[a] + WEEKLY_BASE * w * g * rng.uniform(0.5, 1.5))
            p.recompute_rating()
        # energy: the training sets how fast it comes back each day (recovery_mult, used in season._daily)
        if rng.random() < injury:
            p.injured_days = rng.choice([2, 3, 5, 7, 10, 14])
            news.append(f"{p.name} was injured in training ({p.injured_days} days).")
    # familiarity: the style the team plays in grows from its matches; the tactical focus drills one style (the
    # one in use, or another to switch to during a match); any other focus still rehearses the style in use a
    # little. The styles neither played nor drilled fade slowly.
    fam = club.familiarity
    drilled = (tgt or style) if fname == "tactical" else None
    fam[style] = min(1.0, fam.get(style, 0.5) + (MATCH_FAMILIARITY + (0.0 if drilled else ROUTINE * mult)
                                          + (0.008 * custom["style"] if custom else 0.0)) * learn)
    if drilled:
        fam[drilled] = min(1.0, fam.get(drilled, 0.5) + TACTICAL_DRILL * mult)
    for s in list(fam):
        if s not in (style, drilled):
            fam[s] = max(0.3, fam[s] - 0.004)
    return news


def _set_pieces(p, drill: str, takers: dict, mult: float, rng: random.Random):
    """One week of set-piece practice: the drilled skills go up by whole points at random (EA sub-attributes are
    integers), three times as fast for the designated taker of that kind; experience helps, so the older keep
    learning (unlike general growth), up to 95."""
    sub = (getattr(p, "ea", None) or {}).get("sub")
    if not sub or p.position == "GK":
        return
    kinds = list(SET_PIECE_SUBS) if drill == "all" else [drill]
    who = {"penalties": "pen", "free_kicks": "fk", "corners": "corner"}
    age = p.age or 26
    learn = 1.0 if age <= 23 else 0.8 if age <= 29 else 0.6
    for k in kinds:
        rate = SET_PIECE_WEEKLY * mult * learn * (1.0 if takers.get(who[k]) == p.id else 1 / 3) / (len(kinds) ** 0.5)
        for key in SET_PIECE_SUBS[k]:
            v = sub.get(key)
            if v is None:
                continue
            room = max(0.0, min(1.0, (95 - v) / 15.0))
            if rng.random() < min(1.0, rate * room):
                sub[key] = int(v) + 1


def age_one_year(p, rng: random.Random, physical_training_share: float = 0.0):
    """Birthday at season end: decline past the personal decline age; small natural growth for the young."""
    if p.age is None or getattr(p, "frozen", False):        # fm/legends.py: frozen in time
        return
    p.age += 1
    over = p.age - p.decline_age
    if over > 0:
        p.potential = min(p.potential, p.rating)
        p.recompute_rating()
        return                    # the decline itself comes a month at a time (fm/development.monthly)
    if over > 0:
        k = over if over < 1 else 1.0 + 0.6 * (over - 1)       # partial first year, then accelerating
        soften = 1.0 - 0.3 * physical_training_share
        for a, base in (("pace", 2.2), ("stamina", 1.8), ("physical", 1.2), ("aerial", 0.9)):
            p.attrs[a] = max(10.0, p.attrs[a] - base * k * soften * rng.uniform(0.7, 1.3))
        for a, base in (("technique", 0.6), ("shooting", 0.7), ("passing", 0.4), ("defending", 0.7)):
            p.attrs[a] = max(10.0, p.attrs[a] - base * k * rng.uniform(0.6, 1.4))
        if p.position == "GK":
            p.attrs["goalkeeping"] = max(10.0, p.attrs["goalkeeping"] - 1.4 * k * rng.uniform(0.7, 1.3))
        p.potential = min(p.potential, p.rating)
    p.recompute_rating()
