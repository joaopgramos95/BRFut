"""Club exposure and player renown.

Club exposure (0-100) replaces the old reputation meter as what the outside world sees:

    exposure = 0.7 * history + 0.3 * (mean renown of the squad's 25 best players)

history. Each season has a level L (prestige of the club's league plus a bonus for the continental cup it
plays) and a score S = L + G, where G collects match gains: every official match against a club with more
exposure adds ALPHA * (their exposure - ours) (a friendly counts FRIENDLY_WEIGHT of that). Matches against
less exposed clubs neither add nor remove anything.
history is the mean of S over the last 5 seasons, with one rule: if this season's level is not below the mean
level of the previous seasons, history cannot go down. So exposure falls only when a club regresses (relegation,
Sul-Americana instead of Libertadores, ...), and by how much depends on the 5-season average: a club that played
the Libertadores every year loses a fifth of the gap in one bad year, not the whole gap.

Player renown (0-100) is the weighted mean of his last 7 season records (most recent weighs most):
    record = 0.55 * exposure of his club that season * share of minutes + 0.25 * performance + 0.20 * titles
The club's exposure is frozen in the record when the season ends, so later falls of that club do not touch it.
Seasons without a record count as zero, so renown fades when a player falls from grace.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import structure

ALPHA = 0.025
FRIENDLY_WEIGHT = 0.3
HISTORY_SEASONS = 5
RENOWN_SEASONS = 7
RENOWN_WEIGHTS = (1.0, 0.85, 0.7, 0.55, 0.4, 0.3, 0.2)
PAGEVIEWS = Path(__file__).resolve().parents[2] / "data" / "raw" / "wiki" / "pageviews.json"

TOP_LEAGUE_PRESTIGE = {
    "England": 85, "Spain": 80, "Germany": 78, "Italy": 78, "France": 70, "Brazil": 68, "Portugal": 62,
    "Argentina": 62, "Netherlands": 60, "Turkey": 58, "Mexico": 58, "USA": 56, "Saudi Arabia": 56,
    "Belgium": 55, "Scotland": 50, "Japan": 50, "Russia": 50, "Colombia": 50, "Uruguay": 48, "Chile": 46,
    "Switzerland": 48, "China": 45, "Paraguay": 44, "Australia": 44, "Peru": 42, "South Africa": 42,
    "Ecuador": 44, "Bolivia": 38, "Venezuela": 38,
    # whole leagues added 2026-12-21 (before: pools at POOL_PRESTIGE)
    "Greece": 46, "Austria": 44, "Ukraine": 44, "Czechia": 42, "Croatia": 42, "Denmark": 42, "Poland": 42,
    "South Korea": 42, "Norway": 40, "Sweden": 40, "Morocco": 40, "Romania": 38,
    # added 2026-12-25
    "Israel": 42, "Serbia": 42, "United Arab Emirates": 42, "Qatar": 42, "Hungary": 40, "Finland": 34,
    # added 2026-12-27
    "Iceland": 28, "Faroe Islands": 18, "Madagascar": 12, "Greenland": 5,
}
# the women's leagues among themselves (fm/women.py)
W_PRESTIGE = {"W-ENG-1": 85, "W-USA-1": 82, "W-ESP-1": 76, "W-GER-1": 74, "W-FRA-1": 72, "W-ITA-1": 62, "W-JPN-1": 58,
              "W-BRA-1": 58, "W-SWE-1": 55, "W-MEX-1": 54, "W-NED-1": 52, "W-AUS-1": 50, "W-NOR-1": 48, "W-ENG-2": 46,
              "W-ARG-1": 44}
POOL_PRESTIGE = 40          # countries present only with their top clubs
BRA_NATIONAL = {"BRA-A": 68, "BRA-B": 46, "BRA-C": 32, "BRA-D": 22, "BRA-E": 17}
BRA_STATE_ONLY = {1: 13, 2: 8, 3: 5, 4: 3, 5: 2}
CONTINENTAL_BONUS = {"CHAMPIONS": 15, "LIBERTADORES": 12, "EUROPA": 8, "AFC": 6, "CONCACAF": 6, "SUDAMERICANA": 5,
                     "CAF": 5, "CONFERENCE": 4, "CLUBWC": 10,
                     "W-CHAMPIONS": 13, "W-EUROPACUP": 5, "W-LIBERTADORES": 9, "W-CONCACAF": 6, "W-AFC": 5}
TIER_DECAY = 0.68
TITLE_POINTS = {"CHAMPIONS": 100, "LIBERTADORES": 90, "SUDAMERICANA": 55, "BRA-CUP": 55, "EUROPA": 70,
                "CONFERENCE": 45, "CONCACAF": 50, "AFC": 50, "CAF": 45, "CLUBWC": 100, "INTERCONTINENTAL": 90,
                "SUPERCUP-UEFA": 30, "RECOPA": 25, "W-CHAMPIONS": 100, "W-EUROPACUP": 50, "W-LIBERTADORES": 75,
                "W-CONCACAF": 60, "W-AFC": 50}


def league_prestige(cid: str, info) -> float:
    if cid in BRA_NATIONAL:
        return BRA_NATIONAL[cid]
    if cid in W_PRESTIGE:
        return W_PRESTIGE[cid]
    if info is None:
        return 0.0
    if info.kind == "state":
        return BRA_STATE_ONLY.get(int(cid.split("-")[2]), 3)
    if info.kind == "pool":
        return POOL_PRESTIGE
    base = TOP_LEAGUE_PRESTIGE.get(info.country, 40)
    return base * TIER_DECAY ** ((info.tier or 1) - 1)


def season_level(game, club_id: str) -> float:
    """Prestige of the club's main league this season plus its continental bonus."""
    best, cont = 0.0, 0.0
    for cid, comp in game.comps.items():
        if club_id not in comp.clubs:
            continue
        if cid in CONTINENTAL_BONUS:
            cont = max(cont, CONTINENTAL_BONUS[cid])
        elif cid not in ("BRA-CUP", "SUPERCUP-UEFA", "RECOPA", "INTERCONTINENTAL") and comp.kind != "cup":
            info = game.w.comps.get(cid)
            p = league_prestige(cid, info)
            # a Brazilian club in a national division ignores its state league here
            best = max(best, p)
    return min(100.0, best + cont)


def fame_from_views(views) -> float | None:
    if not views:
        return None
    return max(0.0, min(100.0, 25.0 * (math.log10(views) - 4.0)))


def squad_renown(w, club) -> float:
    best = sorted((w.players[p] for p in club.player_ids), key=lambda p: -p.rating)[:25]
    return sum(p.renown for p in best) / len(best) if best else 0.0


def history_value(club, current_level: float, current_score: float, previous_history: float) -> float:
    past = club.exposure_history[-(HISTORY_SEASONS - 1):]
    scores = [h["score"] for h in past] + [current_score]
    mean5 = sum(scores) / len(scores)
    past_levels = [h["level"] for h in club.exposure_history[-HISTORY_SEASONS:]]
    regressed = bool(past_levels) and current_level < sum(past_levels) / len(past_levels) - 1e-9
    return mean5 if regressed else max(previous_history, mean5)


def recompute(game, club):
    """Live exposure of one club (called after matches, transfers and at season start)."""
    lvl = game.levels.get(club.id, 0.0)
    h = history_value(club, lvl, lvl + club.season_gain, game.history_value.get(club.id, lvl))
    club.exposure = round(0.7 * h + 0.3 * squad_renown(game.w, club), 2)
    game.live_history[club.id] = h


def match_gain(game, home: str, away: str, friendly: bool = False):
    w = FRIENDLY_WEIGHT if friendly else 1.0
    a, b = game.w.clubs[home], game.w.clubs[away]
    ea, eb = a.exposure, b.exposure
    if eb > ea:
        a.season_gain += w * ALPHA * (eb - ea)
        recompute(game, a)
    elif ea > eb:
        b.season_gain += w * ALPHA * (ea - eb)
        recompute(game, b)


# ----------------------------------------------------------------- season boundaries
def initialise(game):
    """First season: seed 5 seasons of history from today's level and real-world fame (Wikipedia page views),
    and 7 seasons of player records from the club and the player's rating."""
    views = json.load(open(PAGEVIEWS)) if PAGEVIEWS.exists() else {}
    w = game.w
    game.levels = {c: season_level(game, c) for c in w.clubs}
    game.history_value, game.live_history = {}, {}
    seed_history = {}
    for c in w.clubs.values():
        lvl = game.levels[c.id]
        fame = fame_from_views((views.get(c.id) or {}).get("views"))
        h0 = lvl if fame is None else 0.6 * lvl + 0.4 * fame
        c.exposure_history = [{"year": game.year - k, "level": lvl, "score": h0} for k in range(HISTORY_SEASONS, 0, -1)]
        game.history_value[c.id] = h0
        seed_history[c.id] = h0
    for c in w.clubs.values():
        squad = sorted((w.players[p] for p in c.player_ids), key=lambda p: -p.rating)
        for rank, p in enumerate(squad):
            share = 1.0 if rank < 14 else 0.4 if rank < 22 else 0.1
            perf = max(0.0, min(100.0, 2.5 * (p.rating - 50)))
            first_pro = (p.age or 26) - 17
            p.record = [{"year": game.year - k, "club": c.id, "club_exposure": seed_history[c.id], "share": share,
                         "perf": perf, "titles": 0.0}
                        for k in range(RENOWN_SEASONS, 0, -1) if k <= first_pro]
            p.renown = renown_of(p, game.year)
    for c in w.clubs.values():
        recompute(game, c)


def renown_of(p, current_year: int) -> float:
    total = 0.0
    for k, wgt in enumerate(RENOWN_WEIGHTS):
        year = current_year - 1 - k
        rec = next((r for r in p.record if r["year"] == year), None)
        if rec:
            total += wgt * (0.55 * rec["club_exposure"] * rec["share"] + 0.25 * rec["perf"]
                            + 0.20 * min(100.0, rec["titles"]))
    return round(total / sum(RENOWN_WEIGHTS), 2)


def close_season(game, champions: dict):
    """End of season: write player records and club history; then the caller starts the next season."""
    from . import awards
    w = game.w
    titles_by_club: dict[str, float] = {}
    for cid, club_id in champions.items():
        base = cid.split("#")[0]               # a second title of the same league (Apertura, Premiers' Plate)
        info = w.comps.get(base)
        from .cups import title_points
        pts = TITLE_POINTS.get(base) or title_points(base) or (league_prestige(base, info) if info else 0.0)
        if base != cid:
            pts *= 0.5
        titles_by_club[club_id] = titles_by_club.get(club_id, 0.0) + pts
    for c in w.clubs.values():
        lvl = game.levels.get(c.id, 0.0)
        score = lvl + c.season_gain
        game.history_value[c.id] = history_value(c, lvl, score, game.history_value.get(c.id, lvl))
        c.exposure_history.append({"year": game.year, "level": lvl, "score": round(score, 2)})
        c.exposure_history = c.exposure_history[-HISTORY_SEASONS:]
        c.season_gain = 0.0
        squad = [w.players[p] for p in c.player_ids]
        from . import legends
        if legends.dormant(c.id):           # a legendary national side's players keep their fame (fm/legends.py)
            recs = legends.fame_records(game, c, game.year)
            for p in squad:
                p.record = (p.record + [recs[p.id]])[-RENOWN_SEASONS:]
                p.renown = renown_of(p, game.year + 1)
            continue
        club_minutes = max((p.season_stats["minutes"] for p in squad), default=0) or 1
        for p in squad:
            st = p.season_stats
            share = min(1.0, st["minutes"] / (0.6 * club_minutes)) if st["minutes"] else 0.0
            if st["apps"] >= 5:
                avg = st["rating_sum"] / st["apps"]
                perf = max(0.0, min(100.0, 20 * (avg - 5.5) + 2 * st["goals"] + st["assists"]))
            else:
                perf = 0.0
            p.record.append({"year": game.year, "club": c.id, "club_exposure": round(c.exposure, 2),
                             "share": round(share, 3), "perf": round(perf, 1),
                             "titles": titles_by_club.get(c.id, 0.0) * share + awards.fame(p, game.year)})
            p.record = p.record[-RENOWN_SEASONS:]
            p.renown = renown_of(p, game.year + 1)


def open_season(game):
    game.levels = {c: season_level(game, c) for c in game.w.clubs}
    for c in game.w.clubs.values():
        recompute(game, c)
