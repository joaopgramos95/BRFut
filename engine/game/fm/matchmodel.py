"""Numbers the match engine draws from, measured on the Brazilian national leagues (analysis/match_study.py,
data/model/match_model.json). Every value has a fallback, so the engine also runs without the study's file.

* goal timing: goals per minute follow one smooth polynomial per half in the minute of that half (fitted to the
  empirical rate; each half starts slowly after its kick-off), else one polynomial in t/90;
  added time has its own rate per minute, first and second half;
* added time per half: a linear function of what stopped play in that half (goals, substitutions, cards, fouls,
  injury stoppages), fitted on 2023 onwards (FIFA's instruction to add the time actually lost);
* the share of goals by kind (penalty, direct free kick, corner, other set piece, own goal, open play), the
  rate and conversion of penalties, direct free kicks and corners, fouls and cards per match;
* the crowd: matches behind closed doors (2020-21) cost the home side about 9.5% of its goals (14,700 matches, 2010-2025) and did not change
  the away side's, so a full ground is worth that much to the home side; the effect saturates quickly (a fuller or
  emptier ground than usual for the same club shows no measurable difference).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

_FILE = Path(__file__).resolve().parents[2] / "data" / "model" / "match_model.json"
try:
    _M = json.loads(_FILE.read_text())
except (OSError, ValueError):
    _M = {}

_GT = _M.get("goal_timing", {})
POLY = _GT.get("poly_in_t_over_90") or [0.0125, 0.0, 0.0154]          # goals per match in minute t (t/90 powers)
_ADDED_RATE = {int(k): v for k, v in (_GT.get("added_time_rate_per_minute") or {"1": 0.0227, "2": 0.027}).items()}


# one curve per half where the study has them: goals per match in minute t of half h, a polynomial in
# s = (t - 45 (h - 1)) / 45 (each half starts slowly after its kick-off), plus a spike in the half's last minute
# (45, 90: the rush before the whistle)
HALF_POLY = {int(h): v["poly_in_s"] for h, v in (_GT.get("poly_by_half") or {}).items()}
HALF_SPIKE = {int(h): v.get("spike", 0.0) for h, v in (_GT.get("poly_by_half") or {}).items()}


def _poly(t: float) -> float:
    if HALF_POLY:
        h = 1 if t <= 45 else 2
        s = (t - 45 * (h - 1)) / 45.0
        spike = HALF_SPIKE.get(h, 0.0) if t == 45 * h else 0.0
        return max(1e-4, sum(c * s ** k for k, c in enumerate(HALF_POLY[h])) + spike)
    x = t / 90.0
    return max(1e-4, sum(c * x ** k for k, c in enumerate(POLY)))


_MEAN = sum(_poly(t) for t in range(1, 91)) / 90.0


_ADDED_MEAN = {int(k): v for k, v in (_GT.get("added_minutes_mean_modern") or {"1": 4.9, "2": 7.4}).items()}
# the expected goals of a side are for the whole match, added time included: per-minute weights are scaled so
# that a match of average length (90 minutes plus the average added time) carries exactly those goals
NORM = 90.0 / (90.0 + sum(_ADDED_MEAN.get(h, 5.0) * _ADDED_RATE.get(h, _MEAN) / _MEAN for h in (1, 2)))


def time_weight(minute: int, added: int, half: int) -> float:
    """Goal intensity of this minute: the measured rate relative to the average regular minute, times NORM (so a
    match of average length carries the side's expected goals)."""
    if added:
        return NORM * _ADDED_RATE.get(half, _MEAN) / _MEAN
    return NORM * _poly(minute) / _MEAN


_AT = _M.get("added_time_model", {})
_AT_DEFAULT = {"1": {"const": 2.96, "goal": 0.51, "substitution": 0.67, "card": 0.42, "foul": 0.031,
                     "injury_stoppage": 0.10},
               "2": {"const": 4.36, "goal": 0.13, "substitution": 0.14, "card": 0.47, "foul": 0.0,
                     "injury_stoppage": 0.05}}


def added_minutes(half: int, counts: dict, rng) -> int:
    """Added time at the end of a half from what stopped play in it; a little noise; 1-12 minutes."""
    c = (_AT.get(str(half)) or {}).get("coef") or _AT_DEFAULT[str(half)]
    mean = c["const"] + sum(c.get(k, 0.0) * counts.get(k, 0) for k in
                            ("goal", "substitution", "card", "foul", "injury_stoppage"))
    return int(max(1, min(12, round(mean + rng.gauss(0, 1.0)))))


MINOR_STOPPAGES_PER_HALF = 0.4      # treatment stoppages without an injury that keeps the player out

_SP = _M.get("set_pieces", {})
# The game plays a little more open than the Brazilian leagues (the user's choice: about 3.1 goals a match against
# the measured 2.3): every kind of goal is scaled alike, so their shares stay as measured; fouls, corners and
# free-kick attempts keep their measured counts.
GOAL_SCALE = 3.1 / (_M.get("goals_per_match") or 2.3)      # the game scores about 3.1 a match (the user's choice)
# A side well ahead eases off: its chances by the goals it leads by. It keeps the winners as they are and makes
# thrashings (won by three or more) about a quarter rarer (the user's wish; still more of them than in reality).
EASE = {2: 0.70, 3: 0.60, 4: 0.50}


def ease(lead: int) -> float:
    """What a side leading by `lead` goals still creates (1 = as usual)."""
    return EASE.get(min(lead, 4), 1.0)


GOALS_PER_TEAM = (_M.get("goals_per_match") or 2.3) / 2.0 * GOAL_SCALE
SHARE = {"pen": _SP.get("penalty_goal_share", 0.095), "fk": _SP.get("free_kick_goal_share", 0.023),
         "corner": _SP.get("corner_goal_share", 0.127), "setpiece": _SP.get("other_set_piece_goal_share", 0.058),
         "og": _SP.get("own_goal_share", 0.027)}
SHARE["open"] = 1.0 - sum(SHARE.values())
PEN_CONVERSION = _SP.get("penalty_conversion", 0.774)
FK_ATTEMPTS_PER_TEAM = _SP.get("direct_free_kick_attempts_per_team_match", 0.246)
FK_CONVERSION = _SP.get("direct_free_kick_conversion", 0.107)
CORNERS_PER_TEAM = _SP.get("corners_per_team_match", 5.25)
CORNER_CONVERSION = _SP.get("corner_conversion", 0.028)
FOULS_PER_TEAM = _SP.get("fouls_per_team_match", 13.9)
YELLOW_PER_FOUL = _SP.get("yellows_per_foul", 0.166)
STRAIGHT_RED_PER_FOUL = 0.045 / FOULS_PER_TEAM
BOOKED_FOUL_WEIGHT = 0.3        # a booked player is careful
ASSISTED_OPEN = _SP.get("open_play_assisted_share", 0.777)

# Marking intensity (Brasfoot's marcação: leve / pesada / muito pesada), here a continuum 0-100 with those three at
# 0, 50 and 100. The rule is the one of Brasfoot's manual: the heavier the marking, the fewer attacks the opponent
# gets (very heavy: up to 20% fewer), and the more fouls and cards, and more
# free kicks for the opponent, which count when he has a good taker. The manual gives no other figure: the sizes
# below for fouls and cards are this game's. 50 changes nothing: it is the measured football of the engine.
MARKING_DEFAULT = 50
MARKING_LEVELS = {"light": 0, "heavy": 50, "very heavy": 100}
MARKING_ATTACK = 0.80            # the opponent's attack at 100, relative to his attack at 0
MARKING_FOULS = 0.40             # log-change of the fouls from 50 to 100 (and, the other way, from 50 to 0)
MARKING_YELLOW = 0.35            # the same for yellow cards per foul ...
MARKING_RED = 0.05               # ... and straight reds per foul
# a booked player's share of the fouls: the harder his side marks, the more careful he is. With it a side marking at
# 100 sees 1.7 times the red cards of one at 50 (the user's figure), which sees as many as real sides do (0.13 a match
# in data/model/match_model.json); without it second yellows alone would make them five times as many.
MARKING_BOOKED = {"heavier": 1.24, "lighter": 0.70}   # log-changes from 50 to 100, and from 50 to 0


# The referee's strictness, 1 (lenient) to 5 (very strict), fm/referees.py: what it does to the fouls given and to
# the cards per foul. The order and the shape (hardly any difference in fouls, some in yellows, most in reds) are those
# of the real matches behind data/referees.txt; the size is not. There the strictest fifth of the referees shows about
# a tenth more cards than the average and the most lenient a tenth fewer, which nobody would notice in a career, so the
# game makes it about three times as large. Level 3 is the average referee: the engine as calibrated.
STRICTNESS = {1: {"fouls": 0.97, "yellow": 0.73, "red": 0.60}, 2: {"fouls": 0.985, "yellow": 0.87, "red": 0.80},
              3: {"fouls": 1.0, "yellow": 1.0, "red": 1.0}, 4: {"fouls": 1.015, "yellow": 1.13, "red": 1.20},
              5: {"fouls": 1.03, "yellow": 1.27, "red": 1.45}}


def marking_level(v) -> int:
    """A marking intensity from anywhere (an old save, the page): a whole number, 0-100."""
    try:
        return int(max(0, min(100, round(float(v)))))
    except (TypeError, ValueError, OverflowError):
        return MARKING_DEFAULT


def marking_effect(level) -> dict:
    """What a side's marking does: "attack" multiplies the opponent's expected goals, "fouls" its own fouls and the
    opponent's free kicks, "yellow" and "red" its cards per foul, "booked" how often a booked player fouls."""
    x = (marking_level(level) - 50) / 50.0
    return {"attack": MARKING_ATTACK ** (x / 2.0), "fouls": math.exp(MARKING_FOULS * x),
            "yellow": math.exp(MARKING_YELLOW * x), "red": math.exp(MARKING_RED * x),
            "booked": math.exp(-MARKING_BOOKED["heavier" if x > 0 else "lighter"] * x)}


_OGP = _SP.get("own_goal_scorer_position") or {"DF": 232, "MF": 41, "GK": 19, "FW": 16}
OG_LINE = {k: _OGP.get(k, 1) / sum(_OGP.get(x, 1) for x in ("GK", "DF", "MF", "FW")) for k in ("GK", "DF", "MF", "FW")}
_CGP = _SP.get("corner_goal_scorer_position") or {"DF": 629, "MF": 395, "FW": 315}
CORNER_LINE = {k: _CGP.get(k, 1) / sum(_CGP.get(x, 1) for x in ("DF", "MF", "FW")) for k in ("DF", "MF", "FW")}
CORNER_LINE["GK"] = 0.0

_GH = (_M.get("crowd") or {}).get("ghost_games") or {}
_HG = (_GH.get("home_goals") or {})
CROWD_BOOST = -(_HG.get("closed_doors_change", -0.103)) / (_HG.get("with_fans", 1.367) + _HG.get("closed_doors_change", -0.103))
FILL_SCALE = 0.2                     # the crowd's effect is mostly there by a fifth of the ground


def crowd_factor(fill: float) -> float:
    """Multiplier of the home side's scoring from its crowd, relative to an empty ground (1 + about 8% when the
    ground is well filled; most of it with any sizeable crowd)."""
    fill = max(0.0, min(1.0, fill))
    return 1.0 + CROWD_BOOST * (1.0 - math.exp(-fill / FILL_SCALE)) / (1.0 - math.exp(-1.0 / FILL_SCALE))


# ---------------------------------------------------------------- set-piece skills (EA sub-attributes, 1-99)
def sub(p, key: str, default: float = 50.0) -> float:
    s = (getattr(p, "ea", None) or {}).get("sub") or {}
    v = s.get(key)
    return float(v) if v is not None else default


def pen_skill(p) -> float:
    return 0.75 * sub(p, "mentality_penalties", p.attrs.get("shooting", 50)) + \
        0.25 * sub(p, "mentality_composure", 60)


def fk_skill(p) -> float:
    return 0.55 * sub(p, "skill_fk_accuracy", p.attrs.get("shooting", 50)) + 0.3 * sub(p, "skill_curve", 50) + \
        0.15 * sub(p, "power_shot_power", 60)


def delivery_skill(p) -> float:
    return 0.55 * sub(p, "attacking_crossing", p.attrs.get("passing", 50)) + 0.45 * sub(p, "skill_curve", 50)


def aerial_skill(p) -> float:
    return 0.55 * sub(p, "attacking_heading_accuracy", p.attrs.get("aerial", 50)) + \
        0.3 * sub(p, "power_jumping", 60) + 0.15 * sub(p, "power_strength", 60)


def keeper_skill(p) -> float:
    if p is None:
        return 30.0
    return (sub(p, "goalkeeping_diving", p.attrs.get("goalkeeping", 40)) +
            sub(p, "goalkeeping_reflexes", p.attrs.get("goalkeeping", 40)) +
            sub(p, "goalkeeping_positioning", p.attrs.get("goalkeeping", 40))) / 3.0


def pen_conversion(taker, keeper) -> float:
    return max(0.35, min(0.94, PEN_CONVERSION + 0.005 * (pen_skill(taker) - 72) - 0.004 * (keeper_skill(keeper) - 70)))


def fk_conversion(taker, keeper) -> float:
    mult = math.exp(0.04 * (fk_skill(taker) - 70)) * math.exp(-0.025 * (keeper_skill(keeper) - 70))
    return FK_CONVERSION * GOAL_SCALE * max(0.25, min(2.4, mult))


def shootout_skill(p) -> float:
    """Running at the keeper from 35 yards with five seconds: dribbling, finishing, close control, nerve, pace."""
    return (0.30 * sub(p, "skill_dribbling", p.attrs.get("dribbling", 50)) +
            0.25 * sub(p, "attacking_finishing", p.attrs.get("shooting", 50)) +
            0.15 * sub(p, "skill_ball_control", p.attrs.get("dribbling", 50)) +
            0.15 * sub(p, "mentality_composure", 60) +
            0.15 * sub(p, "movement_acceleration", p.attrs.get("pace", 60)))


def shootout_keeper(p) -> float:
    """A keeper one-on-one: coming off his line at the right moment, reflexes, diving at feet."""
    if p is None:
        return 30.0
    g = p.attrs.get("goalkeeping", 40)
    return (0.4 * sub(p, "goalkeeping_positioning", g) + 0.3 * sub(p, "goalkeeping_reflexes", g) +
            0.3 * sub(p, "goalkeeping_diving", g))


# the average levels in the game's first and second divisions (2026-12-22, 907 clubs): a side's best shootout
# player 72.5 (sd 4.7), its first-choice keeper 70.0 (sd 5.5). At those levels a shootout goes in SHOOTOUT_XG of the
# time; a keeper one sd better brings it to about 32% (MLS's Joe Cannon let in 8 of 26 by mid-1999).
SHOOTOUT_REF = (72.5, 70.0)
SHOOTOUT_SLOPE = 0.04


def shootout_conversion(taker, keeper) -> float:
    """Freestyle's tenth-foul shootout (fm/engine.py): the taker against the keeper."""
    from .engine import SHOOTOUT_XG
    mult = math.exp(SHOOTOUT_SLOPE * (shootout_skill(taker) - SHOOTOUT_REF[0])) * \
        math.exp(-SHOOTOUT_SLOPE * (shootout_keeper(keeper) - SHOOTOUT_REF[1]))
    return max(0.12, min(0.70, SHOOTOUT_XG * mult))


# How a shootout goes, once it is known whether it goes in: "way_end". The ways: far, a shot from outside the box
# before the keeper gets there; box, a shot from inside it; chip, over the keeper; round, past him first; run, no
# shot at all. The ends: goal, saved, wide, over, post, time (the five seconds gone), grab (the keeper comes out and
# takes the ball). The weights are estimates for average players (no figures are published).
SHOOTOUT_GOALS = {"far_goal": 0.20, "box_goal": 0.38, "chip_goal": 0.12, "round_goal": 0.30}
SHOOTOUT_MISSES = {"run_grab": 0.22, "run_time": 0.06, "far_saved": 0.10, "far_wide": 0.07, "far_over": 0.05,
                   "far_post": 0.02, "box_saved": 0.22, "box_wide": 0.07, "box_over": 0.03, "box_post": 0.04,
                   "chip_saved": 0.03, "chip_over": 0.03, "round_wide": 0.03, "round_post": 0.01, "round_time": 0.02}
SHOOTOUT_SHOT_ENDS = ("goal", "saved", "wide", "over", "post")


def shootout_outcome(taker, keeper, scored: bool, rng) -> str:
    """How the shootout went, leaning to what the two are good at: a dribbler goes round the keeper, a long shooter
    tries it early, a cool head chips, a quick player beats the clock; a keeper who reads the run gets to the ball
    first, one with reflexes saves the shot."""
    lean = lambda v, ref=70.0: math.exp(0.03 * (v - ref))
    g = keeper.attrs.get("goalkeeping", 40) if keeper is not None else 30.0
    gk = lambda key: sub(keeper, key, g) if keeper is not None else 30.0
    pace = sub(taker, "movement_acceleration", taker.attrs.get("pace", 60))
    way = {"far": lean(sub(taker, "power_long_shots", taker.attrs.get("shooting", 50)), 66.0),
           "box": lean(sub(taker, "attacking_finishing", taker.attrs.get("shooting", 50))),
           "chip": lean(0.5 * sub(taker, "mentality_composure", 60) + 0.5 * sub(taker, "skill_curve", 50)),
           "round": lean(sub(taker, "skill_dribbling", taker.attrs.get("dribbling", 50)), 74.0), "run": 1.0}
    end = {"saved": lean(gk("goalkeeping_reflexes")), "time": 1.0 / lean(pace, 74.0),
           "grab": lean(gk("goalkeeping_positioning"))}
    table = SHOOTOUT_GOALS if scored else SHOOTOUT_MISSES
    keys = list(table)
    w = [table[k] * way[k.split("_")[0]] * end.get(k.split("_")[1], 1.0) for k in keys]
    return rng.choices(keys, w)[0]


def corner_conversion(taker, attackers: list, defenders: list) -> float:
    def top3(ps):
        v = sorted((aerial_skill(p) for p in ps), reverse=True)[:3]
        return sum(v) / len(v) if v else 50.0
    mult = math.exp(0.03 * (delivery_skill(taker) - 70)) * math.exp(0.03 * (top3(attackers) - top3(defenders)))
    return CORNER_CONVERSION * GOAL_SCALE * max(0.3, min(2.5, mult))


TAKER_SKILL = {"pen": pen_skill, "fk": fk_skill, "corner": delivery_skill, "so": shootout_skill}
