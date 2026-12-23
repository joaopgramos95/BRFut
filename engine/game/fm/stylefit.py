"""How well a player's attribute profile suits each style of play.

Two players of the same position and overall can be very different: an 80-rated right-back who is strong in the
air and in the tackle, one who is very fast, and one who crosses, passes and shoots well. The first suits a deep
block or long balls, the second counter-attacks and fast transitions, the third possession and the high press.

For each sub-attribute we know what a typical player of the same position, overall rating and age has (the
regression in data/model/attribute_profiles.json: value = a + b * overall + c * years under 24 + d * years past
29, with residual spread sd). A player's standardised residuals z = (value - typical) / sd describe his profile
with the overall level taken out. Each style weighs groups of sub-attributes ("traits"); the player's fit to a
style is the weighted mean of his trait residuals, turned into rating points (STYLE_GAIN per sd, capped at
MAX_BONUS). The balanced style asks for nothing in particular: fit 0.

Negative trait weights mark what a style has no use for (a target man in tiki-taka). Goalkeepers are neutral to
the style, except that styles which need them to play with their feet (FEET_DEMAND) cost a keeper who is poor with
the ball at his feet up to GK_FEET_CAP points.

In a match, a player's contribution to his team's metrics is scaled by (1 + bonus / 100), times how well the team
knows the style (0.4 + 0.6 * familiarity), so an eleven picked for the style plays visibly better in it.
"""
from __future__ import annotations

import json
from pathlib import Path

from .attributes import age_terms
from .positions import LINE, detail

PROFILES = Path(__file__).resolve().parents[2] / "data" / "model" / "attribute_profiles.json"
STYLE_GAIN = 5.5      # rating points per sd of profile residual
MAX_BONUS = 10.0

TRAITS = {
    "aerial":    ("attacking_heading_accuracy", "power_jumping"),
    "tackling":  ("defending_awareness", "defending_standing_tackle", "defending_sliding_tackle", "mentality_interceptions"),
    "strength":  ("power_strength", "mentality_aggression"),
    "pace":      ("movement_acceleration", "movement_sprint_speed"),
    "agility":   ("movement_agility", "movement_balance"),
    "technique": ("skill_dribbling", "skill_ball_control"),
    "passing":   ("attacking_short_passing", "mentality_vision"),
    "long_ball": ("skill_long_passing", "attacking_crossing"),
    "crossing":  ("attacking_crossing", "skill_curve"),
    "shooting":  ("attacking_finishing", "power_shot_power", "power_long_shots", "mentality_positioning"),
    "engine":    ("power_stamina", "movement_reactions"),
    "composure": ("mentality_composure",),
    "dribbling": ("skill_dribbling", "movement_agility", "movement_balance"),
    "dead_ball": ("skill_fk_accuracy", "attacking_crossing", "skill_curve"),
}
TRAIT_LABEL = {"aerial": "aerial play", "tackling": "tackling", "strength": "strength", "pace": "pace",
               "agility": "agility", "technique": "technique", "passing": "passing", "long_ball": "long passing",
               "crossing": "crossing", "shooting": "shooting", "engine": "stamina", "composure": "composure",
               "dribbling": "dribbling", "dead_ball": "set pieces"}

STYLE_TRAITS = {
    "equilibrado": {},
    "retranca": {"tackling": 3, "aerial": 2, "strength": 1.5, "composure": .5},
    "jogo_direto": {"aerial": 3, "strength": 2, "long_ball": 2, "tackling": .5, "shooting": .5},
    "contra_ataque": {"pace": 3, "technique": 1, "shooting": 1, "long_ball": .5},
    "transicao_rapida": {"pace": 2.5, "passing": 1.5, "engine": 1, "technique": 1},
    "posse_de_bola": {"passing": 3, "technique": 2, "composure": 1.5, "agility": 1, "crossing": 1},
    "pressao_alta": {"engine": 2.5, "strength": .8, "pace": 1, "passing": 1, "crossing": 1, "shooting": .7},
    "ataque_total": {"shooting": 2, "technique": 1.5, "crossing": 1, "passing": 1, "pace": .5},
    # negative weights: traits the style has no use for, which cost the player (a target man in tiki-taka)
    "cruzamentos": {"crossing": 3, "aerial": 2.5, "strength": 1.5, "long_ball": .5, "agility": -.7, "passing": -.4},
    "tiki_taka": {"passing": 3.5, "technique": 2.5, "composure": 2, "agility": 1.5, "engine": .5,
                  "strength": -.8, "aerial": -.8, "long_ball": -.3},
    "futebol_arte": {"dribbling": 3.5, "technique": 2, "shooting": 1.2, "agility": 1, "tackling": -.8, "strength": -.6},
    "bola_parada": {"aerial": 3, "dead_ball": 2.5, "strength": 2, "tackling": .5, "agility": -.7, "pace": -.3},
    "relacionismo": {"passing": 3, "technique": 2.5, "composure": 2, "agility": 1.5, "dribbling": 1, "engine": .5,
                     "long_ball": -.8, "aerial": -.6, "strength": -.4},
}
# where on the pitch a trait counts: wide players deliver, central ones head (by detailed position)
_WIDE = ("LB", "RB", "LWB", "RWB", "LM", "RM", "LW", "RW")
DETAIL_SCALE = {
    "cruzamentos": {**{d: {"aerial": .35, "strength": .5} for d in _WIDE},
                    **{d: {"crossing": .15, "long_ball": .3} for d in ("CB", "ST", "CF")}},
    "bola_parada": {**{d: {"aerial": .4} for d in _WIDE}, **{d: {"dead_ball": .3} for d in ("CB", "ST", "CF")}},
}
# what a line does with a trait: defenders' shooting and forwards' tackling count for little
LINE_SCALE = {"DF": {"shooting": .3}, "FW": {"tackling": .3}, "MF": {}}

# Goalkeepers are not affected by the style of play, except where it asks them to play with their feet:
# there a keeper who is poor with the ball at his feet (for a keeper of his level) loses up to GK_FEET_CAP
# points, scaled by how much the style relies on him (FEET_DEMAND, 0..1). A good passer gains nothing.
GK_FEET = ("goalkeeping_kicking", "attacking_short_passing", "skill_ball_control", "skill_long_passing")
GK_FEET_CAP = 5.0
FEET_DEMAND = {"relacionismo": 1.0, "tiki_taka": 1.0, "posse_de_bola": .8, "pressao_alta": .6, "ataque_total": .5, "futebol_arte": .3,
               "transicao_rapida": .25}

_PROF = None


def _profiles() -> dict:
    global _PROF
    if _PROF is None:
        _PROF = json.load(open(PROFILES))["positions"] if PROFILES.exists() else {}
    return _PROF


def residuals(p) -> dict:
    """Standardised sub-attribute residuals against a typical player of the same position, overall and age."""
    full = getattr(p, "ea", None) or {}
    sub = full.get("sub")
    prof = _profiles().get(detail(p))
    if not sub or not prof:
        return {}
    y, o = age_terms(p.age)
    out = {}
    for s, v in sub.items():
        c = prof.get(s)
        if c:
            a, b, cy, co, sd = c[:5]
            out[s] = (v - (a + b * p.rating + cy * y + co * o)) / max(1.0, sd)
    return out


def trait_scores(p) -> dict:
    z = residuals(p)
    if not z:
        return {}
    return {t: sum(z.get(s, 0.0) for s in subs) / len(subs) for t, subs in TRAITS.items()}


_CACHE: dict = {}


def bonus(p, style: str, profiles=None) -> float:
    """Rating points the player gains (or loses) in this style, -MAX_BONUS..MAX_BONUS."""
    pos = detail(p)
    if pos == "GK":
        return gk_feet_penalty(p, style)
    if profiles is None:
        # Keep only the most recent match rating per player, even over long careers.
        key = (style, round(p.rating, 1), pos, p.age)
        hit = _CACHE.get(p.id)
        if hit and hit[0] == key:
            return hit[1]
        t = trait_scores(p)
    else:
        if p.id not in profiles:
            profiles[p.id] = trait_scores(p)
        t = profiles[p.id]
    ws = STYLE_TRAITS.get(style, {})
    scale = {**LINE_SCALE[LINE[pos]], **DETAIL_SCALE.get(style, {}).get(pos, {})}
    ws = {k: w * scale.get(k, 1.0) for k, w in ws.items()}
    norm = sum(abs(w) for w in ws.values())
    x = sum(w * t.get(k, 0.0) for k, w in ws.items()) / norm if ws and t else 0.0
    v = round(max(-MAX_BONUS, min(MAX_BONUS, STYLE_GAIN * x)), 1)
    if profiles is None:
        _CACHE[p.id] = (key, v)
    return v


def gk_feet(p) -> float:
    """How good the keeper is with the ball at his feet against a typical keeper of his level (sd units)."""
    z = residuals(p)
    vals = [z[s] for s in GK_FEET if s in z]
    return sum(vals) / len(vals) if vals else 0.0


def gk_feet_penalty(p, style: str) -> float:
    demand = FEET_DEMAND.get(style, 0.0)
    if not demand:
        return 0.0
    return round(demand * max(-GK_FEET_CAP, min(0.0, STYLE_GAIN * gk_feet(p))), 1)


def all_styles(p) -> dict:
    return {s: bonus(p, s) for s in STYLE_TRAITS}


def strengths(p, n: int = 3) -> list:
    """The player's most marked traits relative to a typical player of his position and level."""
    t = trait_scores(p)
    return [(TRAIT_LABEL[k], round(v, 2)) for k, v in sorted(t.items(), key=lambda kv: -abs(kv[1]))[:n]]
