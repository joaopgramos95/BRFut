"""Player ratings for the game, read from the ledger.

Order of preference:
  1. EA FC27 overall (the base the user chose);
  2. eFootball overall, shifted by -1 (on the 86 players rated by both, eFootball runs about one point higher);
  3. Football Manager 27, for the leagues added on 2026-12-25 (scripts/add_leagues.py: his ability there put on the EA
     scale, or an estimate from his club's level there; data/fm/ratings.json);
  4. the *model* rating (docs/RATINGS.md): club strength fitted to real results, players spread around it;
     read from data/model/player_ratings.json, built by analysis/club_strength.py + analysis/player_ratings.py;
  5. a *provisional* placeholder, only when the model file is missing or has no entry for the player.

The placeholder is not an extrapolation model: that model is still to be decided. It is a stand-in so that
unrated squads can play, and every player carrying it has rating_source == "provisional". It is the median EA
rating of the player's competition when that competition has EA-rated players, otherwise a per-tier default,
nudged by the ogol market value when one exists, plus a small deterministic spread so squads are not flat.
"""
from __future__ import annotations

import hashlib
import math
import statistics
from typing import Optional

# Default level of an unrated player by the tier of his main competition (used when no EA anchor exists).
TIER_DEFAULT = {1: 64.0, 2: 59.0, 3: 55.0, 4: 51.0, 5: 48.0}
STATE_DEFAULT = {1: 50.0, 2: 46.0, 3: 43.0, 4: 41.0}


def _num(x) -> Optional[float]:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


_MODEL = None
_FM = None


def restart_model():
    """A new world is about to be read: every model rating is there to be handed out again."""
    global _MODEL, _FM
    _MODEL = _FM = None


def model_rating(row: dict) -> Optional[float]:
    """Model rating for an unrated ledger row; namesakes in one club are served in file order."""
    global _MODEL
    if _MODEL is None:
        import json, os
        fn = os.path.join(os.path.dirname(__file__), "..", "..", "data", "model", "player_ratings.json")
        _MODEL = json.load(open(fn))["clubs"] if os.path.exists(fn) else {}
    lst = _MODEL.get(row.get("club_key"), {}).get(row.get("player"))
    return lst.pop(0) if lst else None


def fm_rating(row: dict) -> Optional[float]:
    """Rating from Football Manager's figures (data/fm/ratings.json); namesakes in one club in file order."""
    global _FM
    if _FM is None:
        import json, os
        fn = os.path.join(os.path.dirname(__file__), "..", "..", "data", "fm", "ratings.json")
        _FM = json.load(open(fn))["clubs"] if os.path.exists(fn) else {}
    lst = _FM.get(row.get("club_key"), {}).get(row.get("player"))
    return lst.pop(0) if lst else None


def known_rating(row: dict) -> tuple[Optional[float], str]:
    ea = _num(row.get("ea_fc27_overall"))
    if ea:
        return ea, "ea"
    ef = _num(row.get("efootball_ovr"))
    if ef:
        return ef - 1.0, "efootball"
    return None, ""


def _spread(key: str, width: float) -> float:
    """Deterministic value in [-width, width] from a string key."""
    h = int(hashlib.sha1(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return (2 * h - 1) * width


def competition_anchors(rows: list[dict]) -> dict:
    """Median known rating per competition id, from players whose club plays in it.

    Only competitions where at least half the players are rated get an anchor: a few rated clubs inside a
    mostly unrated league (e.g. clubs just relegated from an EA-covered league) are not representative.
    """
    rated: dict[str, list[float]] = {}
    total: dict[str, int] = {}
    for r in rows:
        val, _ = known_rating(r)
        for comp in (r.get("competitions") or "").split(";"):
            if comp and not _is_state(comp):
                total[comp] = total.get(comp, 0) + 1
                if val is not None:
                    rated.setdefault(comp, []).append(val)
    return {c: statistics.median(v) for c, v in rated.items() if len(v) >= 30 and len(v) >= 0.5 * total[c]}


def _is_state(comp_id: str) -> bool:
    return comp_id.startswith("BRA-") and len(comp_id.split("-")) == 3


def tier_default(comp_id: str, tier: Optional[int]) -> float:
    if _is_state(comp_id):                                     # state league BRA-UF-n
        return STATE_DEFAULT.get(int(comp_id.split("-")[2]), 41.0)
    return TIER_DEFAULT.get(tier or 1, 48.0)


def provisional_rating(row: dict, comp_ids: list[str], anchors: dict, tiers: dict) -> float:
    # a club's level is set by its national competition; state leagues only matter for clubs outside A-D,
    # since a state anchor is dominated by the few big clubs that also play there
    national = [c for c in comp_ids if c and not _is_state(c)]
    comp_ids = national or [c for c in comp_ids if c]
    levels = []
    for c in comp_ids:
        levels.append(anchors[c] - 2.0 if c in anchors else tier_default(c, tiers.get(c)))
    base = max(levels) if levels else 45.0
    value = _num(row.get("value_eur_ogol"))
    if value and value > 0:
        # value_from_rating() inverted (age ignored); blended half-and-half with the level anchor
        from_value = 45.0 + 10.0 * math.log10(value / 1e4)
        base = 0.5 * base + 0.5 * max(35.0, min(85.0, from_value))
    rating = base + _spread(row.get("club_key", "") + "|" + row.get("player", ""), 4.0)
    return round(max(30.0, min(90.0, rating)), 1)


def value_from_rating(rating: float, age: Optional[int]) -> float:
    """Rough market value in EUR: about 1e8 at 85, 3e6 at 70, 3e5 at 60, scaled down with age."""
    v = 1e4 * 10 ** ((rating - 45.0) / 10.0)
    if age:
        if age <= 21:
            v *= 1.5
        elif age >= 30:
            v *= max(0.15, 1.0 - 0.12 * (age - 29))
    return round(v, -3)


WAGE_FLOOR = 3_600.0          # about the Brazilian minimum wage for a year
WAGE_FLOOR_OLD = 12_000.0


def wage_from_rating(rating: float) -> float:
    """Yearly wage in EUR (about 15% of the age-neutral value, floor about a minimum wage)."""
    return max(WAGE_FLOOR, round(0.15 * 1e4 * 10 ** ((rating - 45.0) / 10.0), -2))


def age_progression(rating: float, age: int, noise: float) -> float:
    """Yearly change in rating: growth when young, decline after 30. `noise` is in [-1, 1]."""
    if age <= 20:
        delta = 3.0
    elif age <= 23:
        delta = 2.0
    elif age <= 27:
        delta = 0.5
    elif age <= 30:
        delta = -0.5
    elif age <= 33:
        delta = -2.0
    else:
        delta = -3.5
    return max(30.0, min(95.0, rating + delta + 1.5 * noise))
