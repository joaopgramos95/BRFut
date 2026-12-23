"""Match sharpness (0-100), EA FC career-mode style: how match-ready a player is, apart from his energy.

Playing raises it, fastest when he is rusty (a full match takes him SHARP_GAIN of the way to 100); without matches it
drifts, day by day, towards the level training keeps him at (light 45, normal 55, hard 65; the Recovery focus 5
less; injured players towards 30). EA publishes no numbers; these make a regular who plays once a week sit at about
82-88, twice a week about 89-93, and a squad player who never plays drift most of the way to the training level within a month (about 60% of the gap; 90% in two and a half months).
Friendlies count for less (pre-season builds it back up). Over the summer everyone loses about half his distance
from 50.

A sharp player plays above his rating, a rusty one below (factor: +3.6% at 100, 0 at 70, -3.6% at 40).
"""
from __future__ import annotations

NEUTRAL = 70.0
SHARP_GAIN = 0.35        # share of the way to 100 a full 90 minutes brings
DRIFT = 0.03             # daily share of the way to the training level
TRAINING_LEVEL = {"light": 45.0, "normal": 55.0, "hard": 65.0}
INJURED_LEVEL = 30.0


def of(p) -> float:
    return getattr(p, "sharpness", NEUTRAL)


def factor(s: float) -> float:
    """Multiplier on the player's quality: 1.036 at 100, 1 at 70, 0.964 at 40, 0.94 at 20."""
    return 1.0 + 0.0012 * (max(0.0, min(100.0, s)) - NEUTRAL)


def gain(p, minutes: float, scale: float = 1.0):
    """After a match: `minutes` played (scale 0.7 in friendlies)."""
    s = of(p)
    p.sharpness = min(100.0, s + scale * SHARP_GAIN * min(1.35, minutes / 90.0) * (100.0 - s))


def training_level(plan: dict) -> float:
    lvl = TRAINING_LEVEL.get((plan or {}).get("intensity", "normal"), 55.0)
    if (plan or {}).get("focus") == "recovery":
        lvl -= 5.0
    return lvl


def day(p, level: float):
    """One day: drift towards the training level (or the injured level)."""
    s = of(p)
    target = INJURED_LEVEL if p.injured_days else level
    p.sharpness = s + DRIFT * (target - s)


def new_season(p):
    """The summer break: halfway back to 50."""
    p.sharpness = 50.0 + 0.5 * (of(p) - 50.0)


def migrate(game):
    """Older saves: sharpness from each player's share of his club's minutes this season (regulars about 88,
    players who never play the training level)."""
    from collections import defaultdict
    squads = defaultdict(list)
    for p in game.w.players.values():
        if "sharpness" not in p.__dict__:
            squads[p.club_id].append(p)
    for cid, ps in squads.items():
        club = game.w.clubs.get(cid)
        lvl = training_level(club.training) if club else 55.0
        top = max((p.season_stats.get("minutes", 0) for p in ps), default=0) or 1
        for p in ps:
            share = p.season_stats.get("minutes", 0) / top
            p.sharpness = INJURED_LEVEL if p.injured_days > 14 else lvl + (88.0 - lvl) * share
