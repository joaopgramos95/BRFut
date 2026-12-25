"""Player development in the season, as in EA FC's Career Mode: monthly growth and decline, dynamic potential.

EA does not publish its formulas; what it says, and what the community measures, is that
  * the overall moves during the season (monthly updates), not once a year;
  * the speed depends on age, the room left below the potential, form (match ratings) and playing time: a young
    player with great potential who plays and plays well grows fastest, one who sits on the bench much slower;
  * the potential itself is dynamic: at the end of every season it is revised from the season's average match rating
    and appearances, up for those who did better than expected, down for the young who hardly played or played
    badly (FIFA 20 onwards); it matters less with age;
  * the decline starts around 30-32 and accelerates (here the same curve starts about 35, fm/attributes.finish).

Monthly growth (the 1st of each month, every active player): the rating points of a season (BASE by age, calibrated
so that a regular starter in average form gains about what EA FC gives: +5 at 17-18, +4 at 19-20, +3 at 21-22, +2 at
23, about +1 at 24-26) / 12, times
  room       min(1, (potential - overall) / 3 + overachieving), overachieving up to 0.1 for a regular (half the
             month's minutes) in good form: he may grow past his potential, which then follows him
  playing    0.35 + 0.65 * share, share = minutes in the month / 300 (a starter's month)
  form       1 + 1.5 * (average match rating in the month - 6.4) * share, kept within 0.6..1.6 (6.4 is the median)
  level      1 up to an overall of 78, falling to next to nothing at 93: world class is rare (top_factor)
  training   the club's intensity (light 0.6, normal 1, hard 1.45)
The points are shared over the attributes by the club's training focus (fm/training.py), so the focus still decides
what grows. Past the personal decline age (fm/attributes.finish) the yearly decline of fm/training is applied a
twelfth at a time; good form softens it by up to a quarter.

Dynamic potential (season end, players up to 30): from the season's minutes and average match rating,
  played (>= 8 matches and 1000 minutes): change = 10 * (average - his club's average) + 2.5 * min(1, minutes/2500) - 3
             - 1.5 * how far the world stands above its starting level (fm/levels.py), within -4..+5, rises also times
             the level factor above (a regular in his team's average form about keeps his potential)
  young (up to 21) who hardly played (< 300 minutes): -1
times an age weight (1 up to 21, 0.8 to 24, 0.6 to 27, 0.3 to 30) plus a little noise; never below the overall.
"""
from __future__ import annotations

import random

from .model import ATTRIBUTES, RATING_WEIGHTS

BASE = {17: 8.0, 18: 7.6, 19: 7.6, 20: 7.0, 21: 5.8, 22: 4.8, 23: 3.6, 24: 2.6, 25: 1.8, 26: 1.2, 27: 0.8, 28: 0.4, 29: 0.15}
MEDIAN_RATING = 6.4
MONTH_MINUTES = 300.0
BENCH_SHARE = 0.35
OVER = 0.1                       # growth past the potential, for a regular in good form
DRIFT = 3.0                      # taken off a regular's change of potential: without it everybody's rises every year
TOP_FROM, TOP_TO = 78.0, 93.0


def top_factor(r: float) -> float:
    """How fast ratings and potentials still rise at this level: 1 up to TOP_FROM, next to nothing at TOP_TO."""
    return max(0.03, min(1.0, (TOP_TO - r) / (TOP_TO - TOP_FROM)))


def season_rate(age) -> float:
    if age is None:
        age = 26
    return BASE[17] if age <= 17 else BASE.get(age, 0.0)


def _month(p) -> tuple:
    """Minutes, matches and rating sum since the last monthly update (the season's totals less the mark)."""
    s = p.season_stats
    mark = getattr(p, "dev_mark", None) or (0, 0, 0.0)
    if s.get("minutes", 0) < mark[0]:                   # a new season reset the totals
        mark = (0, 0, 0.0)
    out = (s.get("minutes", 0) - mark[0], s.get("apps", 0) - mark[1], s.get("rating_sum", 0.0) - mark[2])
    p.dev_mark = (s.get("minutes", 0), s.get("apps", 0), s.get("rating_sum", 0.0))
    young = getattr(p, "u20_dev", None)         # his U20 matches this month (fm/u20.py), minutes at 60%
    if young:
        from .u20 import PRO_U20_MINUTES
        out = (out[0] + PRO_U20_MINUTES * young[0], out[1] + young[1], out[2] + young[2])
        p.u20_dev = None
    return out


def form_factor(minutes, apps, rating_sum) -> tuple:
    share = min(1.0, minutes / MONTH_MINUTES)
    if apps <= 0:
        return share, 1.0
    f = max(0.6, min(1.6, 1.0 + 1.5 * (rating_sum / apps - MEDIAN_RATING)))
    return share, 1.0 + (f - 1.0) * share


def _grow(p, points: float, focus: dict, rng: random.Random):
    """Raise the attributes so that the overall goes up by about `points`, more where the focus points."""
    from .training import FOCUS_DEFAULT
    attrs = [a for a in ATTRIBUTES if p.position == "GK" or a != "goalkeeping"]
    inc = {a: focus.get(a, FOCUS_DEFAULT) * rng.uniform(0.5, 1.5) for a in attrs}
    w = RATING_WEIGHTS[p.position]
    per_unit = sum(w.get(a, 0.0) * inc[a] for a in attrs)
    if per_unit <= 0:
        return
    k = points / per_unit
    for a in attrs:
        p.attrs[a] = min(99.0, p.attrs[a] + k * inc[a])


def _decline(p, months: float, soften: float, rng: random.Random, physical_training_share: float = 0.0):
    """The yearly decline of fm/training.age_one_year, for a fraction of a year."""
    over = (p.age or 0) - p.decline_age
    if over <= 0:
        return
    k = (over if over < 1 else 1.0 + 0.6 * (over - 1)) * months / 12.0 * soften
    phys = 1.0 - 0.3 * physical_training_share
    for a, base in (("pace", 2.2), ("stamina", 1.8), ("physical", 1.2), ("aerial", 0.9)):
        p.attrs[a] = max(10.0, p.attrs[a] - base * k * phys * rng.uniform(0.7, 1.3))
    for a, base in (("technique", 0.6), ("shooting", 0.7), ("passing", 0.4), ("defending", 0.7)):
        p.attrs[a] = max(10.0, p.attrs[a] - base * k * rng.uniform(0.6, 1.4))
    if p.position == "GK":
        p.attrs["goalkeeping"] = max(10.0, p.attrs["goalkeeping"] - 1.4 * k * rng.uniform(0.7, 1.3))


def monthly(g):
    """The 1st of each month: growth and decline of every player with a club."""
    from . import training
    rng = random.Random(f"dev|{g.date}")
    for c in g.w.clubs.values():
        plan = getattr(c, "training", None) or {}
        fname = plan.get("focus", "balanced")
        focus = training.FOCUS.get(fname, training.FOCUS["balanced"]) or {}
        tgt = training.target(plan)
        if fname in training.TARGETS and tgt in training.TARGETS[fname] and training.TARGETS[fname][tgt][1]:
            focus = training.TARGETS[fname][tgt][1]
        mult = training.INTENSITY.get(plan.get("intensity", "normal"), training.INTENSITY["normal"])[0]
        phys = 1.0 if fname == "physical" else 0.0
        custom = plan.get("custom")               # the user's day-by-day programme (fm/camp.py)
        if custom:
            focus, mult, phys = custom["weights"], custom["mult"], 0.5
        mine = c.id == g.user
        if mine:
            from . import camp
        for pid in c.player_ids:
            p = g.w.players.get(pid)
            if not p or p.retired or getattr(p, "frozen", False):
                continue
            share, form = form_factor(*_month(p))
            before = p.rating
            rate = season_rate(p.age)
            room = max(0.0, p.potential - p.rating)
            # a regular in good form may overachieve: he keeps growing past his potential, at up to half pace
            over = OVER * min(1.0, (form - 1.0) / 0.3) if form > 1.0 and share >= 0.5 else 0.0
            room_f = min(1.0, room / 3.0 + over)
            if rate > 0 and room_f > 0:
                pts = rate / 12.0 * room_f * (BENCH_SHARE + (1 - BENCH_SHARE) * share) * form * mult * top_factor(p.rating)
                pts *= rng.uniform(0.7, 1.3)
                if p.injured_days and p.injured_days > 20:      # a long injury stops the clock
                    pts *= 0.3
                if mine:                           # his own work and the coaches (fm/camp.py, fm/staff.py)
                    his, k = camp.own_focus(g, p, focus)
                    pts *= k
                else:
                    his = focus
                _grow(p, pts if over else min(pts, room), his, rng)
            if p.age is not None and p.age > p.decline_age:
                _decline(p, 1.0, max(0.75, min(1.0, 1.0 - 0.6 * (form - 1.0))), rng, phys)
            p.recompute_rating()
            if p.rating > before and p.rating > p.potential:
                p.potential = p.rating
            if p.age is not None and p.age > p.decline_age:
                p.potential = min(p.potential, max(p.rating, p.potential - (before - p.rating)))


def potential_change(p, rng: random.Random, team_avg: float = MEDIAN_RATING, excess: float = 0.0) -> float:
    """Form against the team (his average match rating less his club's) and playing time itself; the young who
    hardly played lose a little."""
    s = p.season_stats
    age = p.age if p.age is not None else 26
    if age > 30 or getattr(p, "frozen", False):
        return 0.0
    weight = 1.0 if age <= 21 else 0.8 if age <= 24 else 0.6 if age <= 27 else 0.3
    apps, mins = s.get("apps", 0), s.get("minutes", 0)
    if apps >= 8 and mins >= 1000:
        d = 10.0 * (s.get("rating_sum", 0.0) / apps - team_avg) + 2.5 * min(1.0, mins / 2500.0)
        d = max(-4.0, min(5.0, d - DRIFT - 1.5 * excess))
        if d > 0:
            d *= top_factor(p.potential)
    elif age <= 21 and mins < 300:
        d = -1.0
    else:
        return 0.0
    return round(weight * d + rng.uniform(-0.5, 0.5), 1)


def team_averages(g) -> dict:
    """Club -> the average match rating of its players with 8 or more matches this season."""
    acc = {}
    for p in g.w.players.values():
        s = p.season_stats
        if p.club_id and not p.retired and s.get("apps", 0) >= 8:
            t = acc.setdefault(p.club_id, [0.0, 0])
            t[0] += s["rating_sum"] / s["apps"]
            t[1] += 1
    return {c: v[0] / v[1] for c, v in acc.items() if v[1] >= 5}


def season_end(g) -> list[str]:
    """Dynamic potential, before the season's statistics are cleared. Returns news for the user's players."""
    rng = random.Random(f"pot|{g.year}")
    news = []
    teams = team_averages(g)
    from . import levels
    above = g.level_excess = levels.excess(g)
    for p in g.w.players.values():
        if p.retired or not p.club_id:
            continue
        d = potential_change(p, rng, teams.get(p.club_id, MEDIAN_RATING), above)
        if not d:
            continue
        old = p.potential
        p.potential = round(max(p.rating, min(99.0, p.potential + d)), 1)
        p.dev_mark = None
        if p.club_id == g.user and abs(round(p.potential) - round(old)) >= 1:
            s = p.season_stats
            avg = s["rating_sum"] / s["apps"] if s.get("apps") else 0.0
            why = (f"average {avg:.2f} in {s['apps']} matches" if s.get("apps", 0) >= 8 and s.get("minutes", 0) >= 1000
                   else f"only {s.get('minutes', 0)} minutes played")
            news.append(f"{g.date}: {p.name}'s potential {'rises' if p.potential > old else 'falls'} "
                        f"from {round(old)} to {round(p.potential)} ({why}).")
    for p in g.w.players.values():
        p.dev_mark = None
    return news
