"""Morale (0-100, 50 = settled) of clubs and players.

A club's morale moves with every competitive match, measured against what was expected (fm/confidence.py's
expected score: the stronger side, at home a little more, is expected to win), plus the way it happened:
  up:   a win (more for a win over a stronger side), a big win (3 goals or more), a comeback, a late winner or
        equaliser, a shoot-out won, a draw away at a much stronger side;
  down: a defeat (more for an upset at home), a heavy defeat ("goleada", 3 or more), a lead thrown away, a late
        goal conceded that cost points, a shoot-out lost.
Players feel their club's result (fully if they played, a third if not) and their own match: goals, a fine or a
poor match rating. Every week morale drifts back towards 50; good players left out for three weeks grow restless.
Titles, promotion and relegation move a whole club at the season's end.

Morale raises or lowers market values and wage demands (fm/economy.py), and how players perform (performance):

  * players: self-confidence and sport performance correlate at about r = 0.25 (Woodman & Hardy 2003, 48
    studies, r = 0.24; Lochbaum et al. 2022, r = 0.25, CI 0.19-0.30): a real but small share of performance
    (about 6% of its variance), and partly performance causing confidence rather than the reverse;
  * teams: collective efficacy and team performance, about 0.35 (Gully et al. 2002, 67 studies; larger when the
    task needs coordination), but team efficacy follows results more than it leads them (longitudinal studies of
    American college football teams);
  * football results: once the teams' strength is known, the previous result says next to nothing about the
    next one (Monte Carlo studies of European leagues find no streak beyond chance, even a slight reversal).

So the effect is small and capped: at the extremes (5 or 95) a player plays at about 2% above or below his level
and the team's morale adds 1.5% more; one result (a few morale points) is worth a fifth of a rating point, so
winning does not by itself breed winning, while a long good or bad spell is felt.
"""
from __future__ import annotations

from datetime import timedelta

LO, HI = 5.0, 95.0
RESULT = 8.0                       # points of team morale for a full point above or below expectation
WEEKLY_DRIFT = {"team": 0.08, "player": 0.07}
FRIENDLY = 0.3
DERBY_WIN = 6.0                    # rivalry matches: on top of the rest, a win adds DERBY_WIN * rating/10 ...
DERBY_LOSS = 7.0                   # ... and a defeat takes DERBY_LOSS * rating/10 (a draw: nothing more)
KNOCKOUT = 1.2


def team(g, club_id) -> float:
    c = g.w.clubs.get(club_id) if club_id else None
    return getattr(c, "morale", 50.0) if c is not None else 50.0


def player(p) -> float:
    return getattr(p, "morale", 50.0)


PLAYER_EFFECT = 0.02          # share of a player's level at morale 95 (and minus at 5)
TEAM_EFFECT = 0.015


def performance(player_morale: float, team_morale: float = 50.0) -> float:
    """Factor on a player's level in a match."""
    return 1.0 + PLAYER_EFFECT * (player_morale - 50.0) / 45.0 + TEAM_EFFECT * (team_morale - 50.0) / 45.0


def _clamp(x: float) -> float:
    return max(LO, min(HI, x))


def _move(m: float, d: float) -> float:
    """Diminishing returns: a rise counts less the nearer morale is to the top, a fall the nearer the bottom."""
    room = (HI - m) if d > 0 else (m - LO)
    return _clamp(m + d * min(1.0, room / 45.0))


def describe(v: float) -> str:
    return "Euphoric" if v >= 80 else "High" if v >= 62 else "Settled" if v >= 40 else "Low" if v >= 22 else "Very low"


def _minute(label) -> int:
    if isinstance(label, (int, float)):
        return int(label)
    s = str(label)
    if "+" in s:
        a, b = s.split("+", 1)
        return int(a or 0) + int(b or 0)
    try:
        return int(s)
    except ValueError:
        return 0


def _story(f, club: str) -> dict:
    """What happened to `club` along the match: was it ever behind or ahead, and the last goal's minute and
    effect on the result."""
    goals = sorted(((_minute(e[0]), e[1]) for e in (f.events or []) if len(e) > 2 and e[2] == "goal"),
                   key=lambda x: x[0])
    us = them = 0
    behind = ahead = False
    last = None
    for minute, side in goals:
        before = (us > them) - (us < them)
        if side == club:
            us += 1
        else:
            them += 1
        after = (us > them) - (us < them)
        behind |= us < them
        ahead |= us > them
        last = (minute, after - before)
    return {"behind": behind, "ahead": ahead, "last": last}


def team_delta(g, f, club: str, opp: str, home: bool, neutral: bool, knockout: bool) -> float:
    from . import confidence
    gf, ga = (f.home_goals, f.away_goals) if home else (f.away_goals, f.home_goals)
    exp = confidence.expected_score(g, club, opp, home, neutral)
    if gf > ga:
        got = 1.0
    elif gf < ga:
        got = 0.0
    else:
        got = 0.5
        if getattr(f, "pens", None):
            mine, theirs = f.pens if home else f.pens[::-1]
            got = 0.75 if mine > theirs else 0.25
    d = RESULT * (got - exp)
    margin = gf - ga
    if margin >= 3:
        d += 2.0 + 1.0 * (margin - 3)
    elif margin <= -3:
        d -= 3.0 + 1.5 * (-margin - 3)
    st = _story(f, club)
    if gf > ga and st["behind"]:
        d += 3.0                                    # came from behind to win
    elif gf == ga and st["behind"]:
        d += 1.5
    elif gf < ga and st["ahead"]:
        d -= 3.0                                    # threw a lead away
    elif gf == ga and st["ahead"]:
        d -= 1.5
    if st["last"] and st["last"][0] >= 85 and abs(gf - ga) <= 1:
        d += 2.0 * st["last"][1]                    # a late goal that changed the result
    if got == 1.0 and exp <= 0.35:
        d += 2.0                                    # a difficult match won
    if home and not neutral and gf < ga and exp >= 0.65:
        d -= 3.0                                    # an upset at home
    from . import rivalry
    riv = rivalry.rating(g.w, club, opp) if club in g.w.clubs and opp in g.w.clubs else 0.0
    if riv:                                         # beating a rival is a feast whatever was expected
        won = got > 0.5
        lost = got < 0.5
        d += riv / 10.0 * (DERBY_WIN if won else -DERBY_LOSS if lost else 0.0)
    return d * (KNOCKOUT if knockout else 1.0) * (1.0 + 0.05 * riv)     # beating (or losing to) a rival counts more


def after_match(g, comp, f, res, neutral: bool = False):
    """Both clubs and their players, after a match (comp None: a friendly)."""
    from .competition import KnockoutStage
    knockout = False
    if comp is not None:
        stage = comp.stage_for(f)
        knockout = isinstance(stage, KnockoutStage)
    played = res.player_minutes if res is not None else {}
    rating = res.ratings if res is not None else {}
    goals: dict = {}
    for pid in (res.scorers if res is not None else []):
        goals[pid] = goals.get(pid, 0) + 1
    for club, opp, home in ((f.home, f.away, True), (f.away, f.home, False)):
        c = g.w.clubs.get(club)
        if c is None or club.startswith("NAT:"):
            continue
        d = team_delta(g, f, club, opp, home, neutral, knockout)
        if comp is None:
            d *= FRIENDLY
        c.morale = _move(team(g, club), d)
        for pid in c.player_ids:
            p = g.w.players[pid]
            if pid in played:
                own = 1.5 * min(3, goals.get(pid, 0))
                r = rating.get(pid)
                if r is not None:
                    own += 2.0 if r >= 8.0 else 0.7 if r >= 7.0 else -2.0 if r <= 5.5 else 0.0
                if comp is None:
                    own *= FRIENDLY
                p.morale = _move(player(p), 0.8 * d + own)
                p.last_played = g.date
            else:
                p.morale = _move(player(p), 0.3 * d)


def weekly(g):
    """Drift back towards 50; regulars-to-be left out grow restless."""
    for c in g.w.clubs.values():
        if c.id.startswith("NAT:"):
            continue
        m = team(g, c.id)
        c.morale = m + (50.0 - m) * WEEKLY_DRIFT["team"]
        squad = [g.w.players[i] for i in c.player_ids]
        top = sorted((p.rating for p in squad), reverse=True)
        cut = top[10] if len(top) > 10 else 0.0
        long_ago = g.date - timedelta(days=21)
        for p in squad:
            m = player(p)
            m += (50.0 - m) * WEEKLY_DRIFT["player"]
            last = getattr(p, "last_played", None)
            if p.rating >= cut and p.available and (last is None or last < long_ago) and g.date.month not in (1,):
                m -= 2.0
            p.morale = _clamp(m)


def season_end(g, champions: dict, relegated: set, promoted: set):
    winners = set(champions.values())
    for c in g.w.clubs.values():
        if c.id.startswith("NAT:"):
            continue
        d = (12.0 if c.id in winners else 0.0) + (10.0 if c.id in promoted else 0.0) - (12.0 if c.id in relegated else 0.0)
        if d:
            c.morale = _move(team(g, c.id), d)
            for pid in c.player_ids:
                p = g.w.players[pid]
                p.morale = _move(player(p), 0.8 * d)
