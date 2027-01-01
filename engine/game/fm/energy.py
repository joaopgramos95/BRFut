"""Energy (0-100), EA FC career-mode style: fitness that a match takes and the following days give back.

EA does not publish its numbers; the model follows how FC career mode plays (and what its players report): a full
match leaves a player at about 70-75%, he recovers day by day (fastest when he is most tired), so after a week he
is fresh again, while the same eleven every three or four days slides to about 75% within a month and the manager
has to rotate. Rest helps: light training and the Recovery focus ("Rest & Recovery" days) speed recovery up, hard
training slows it down (fm/training.py: recovery_mult).

A match costs MATCH_FULL for 90 minutes, less for a player with high stamina and more for older players, and more in
extra time; friendlies cost less (season.py). Every day a player recovers RECOVERY_BASE + RECOVERY_RATE * (100 -
energy) points, a little more when young, less when older. Everyone is back to 100 for the new season.

Below FRESH the player is weaker (skill_factor), and below CAREFUL he is more likely to get injured and to
commit fouls that are booked; in the match itself a tired player's condition also falls faster.
"""
from __future__ import annotations

FLOOR = 10.0
FRESH = 90.0            # at or above: no penalty
CAREFUL = 80.0          # Brasfoot's line: below it injuries and cards grow


MATCH_FULL = 28.0       # energy a full 90 minutes costs a player of average stamina and age
RECOVERY_BASE = 3.0     # points a day...
RECOVERY_RATE = 0.12    # ...plus this share of what is missing


def match_cost(p, minutes: float) -> float:
    """Energy a player loses for `minutes` in a competitive match."""
    a = p.age or 26
    age = 1.0 if a <= 30 else 1.08 if a <= 32 else 1.16 if a <= 34 else 1.25
    stamina = p.attrs.get("stamina", 60) if p.attrs else 60
    # (never more than a match with extra time and a little, however much play the stopped clock brings)
    return MATCH_FULL * (1.2 - 0.4 * stamina / 100.0) * age * min(1.35, minutes / 90.0)


def daily_recovery(p, mult: float = 1.0) -> float:
    a = p.age or 26
    age = 1.1 if a <= 23 else 1.0 if a <= 29 else 0.92 if a <= 32 else 0.85
    return (RECOVERY_BASE + RECOVERY_RATE * (100.0 - p.energy)) * age * mult


def spend(p, minutes: float, scale: float = 1.0):
    p.energy = max(FLOOR, p.energy - scale * match_cost(p, minutes))


def recover_day(p, mult: float = 1.0):
    """One day's recovery; mult from the club's training (fm/training.py: recovery_mult)."""
    if p.energy < 100.0:
        p.energy = min(100.0, p.energy + daily_recovery(p, mult))


def skill_factor(e: float) -> float:
    """1 at FRESH and above; 0.96 at 80, 0.88 at 70, 0.80 at 60, 0.72 at 50."""
    return max(0.5, 1.0 - 0.004 * max(0.0, FRESH - e) - 0.004 * max(0.0, CAREFUL - e))


def rest_weight(e: float) -> float:
    """Picking a line-up (the AI and the assistant): a tired player is worth less than his quality on the day, so
    the fresher squad player gets the place (rotation, as the AI does in EA FC): 1 at 85 and above, 0.88 at 75,
    0.76 at 65. It weighs the choice only; how well he plays is skill_factor."""
    return max(0.5, 1.0 - 0.012 * max(0.0, 85.0 - e))


def injury_weight(e: float) -> float:
    """Relative chance of an injury: 1 at CAREFUL and above, 2 at 60, 3 at 40."""
    return 1.0 + 0.05 * max(0.0, CAREFUL - e)


def foul_weight(e: float) -> float:
    """Relative chance of a (booked) foul: 1 at CAREFUL and above, 1.5 at 60."""
    return 1.0 + 0.025 * max(0.0, CAREFUL - e)


def fatigue_factor(e: float) -> float:
    """In-match condition falls faster for a tired player: x1.25 at 60."""
    return 1.0 + 0.0125 * max(0.0, CAREFUL - e)
