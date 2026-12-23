"""Fan and board confidence in the manager (0-100), the board's objectives for the season, and the sack.

Fans react to results measured against what was expected (the stronger side is expected to win, a home side a
little more), to heavy wins and defeats, titles, promotion and relegation. The board judges the league positions
against its objectives, the money, and keeps an eye on the fans. Below SACK_LEVEL the board dismisses the
manager (not during his first GRACE_MATCHES matches).
"""
from __future__ import annotations

import math

from . import structure

START = {"board": 60.0, "fans": 55.0}
SACK_LEVEL = 12.0
SEASON_END_SACK = 25.0          # at the end of a season the board is less patient
WARN_LEVEL = 30.0
GRACE_MATCHES = 6
HOME_EDGE = 2.5                 # rating points
SCALE = 4.5                     # rating points: a gap this large makes the favourite's expected score 0.73
WEIGHT = {"league": 1.0, "state": 0.75, "cup": 1.2, "continental": 1.3, "pool": 1.0}
# optional tournaments (fm/extras.py) matter little to the board and the fans, less when the manager sends his second
# team and hardly at all with the U20 side
EXTRA_WEIGHT = {"first": 0.3, "second": 0.1, "u20": 0.02}
EXTRA_TITLE = {"fans": 4.0, "board": 2.0}           # an optional tournament won (the U20 side's: a fifth of it)
DESCRIBE = [(80, "Excellent"), (62, "Good"), (45, "Steady"), (30, "Worried"), (0, "Critical")]


def describe(v: float) -> str:
    return next(label for lim, label in DESCRIBE if v >= lim)


def state(g) -> dict:
    """The user's confidence record (created on first use, so older saves load)."""
    c = getattr(g, "conf", None)
    if c is None:
        c = g.conf = new_record(g)
    return c


def refresh_unstarted(g):
    """Reset the objectives of leagues that have not kicked off (a save from before the rule changed)."""
    if not g.user:
        return
    c = state(g)
    fresh = {o["comp"]: o for o in objectives(g, g.user)}
    c["objectives"] = [fresh.get(o["comp"], o) if (g.comps.get(o["comp"]) is not None
                                                    and progress(g.comps[o["comp"]]) == 0) else o
                       for o in c["objectives"]]


def fix_midseason_objectives(g):
    """Saves from before projected_rank: a manager who took over mid-season this year gets the objectives the
    table on his first day called for (once per save)."""
    c = getattr(g, "conf", None)
    if not g.user or not c or c.get("objectives_v", 1) >= 2:
        return
    c["objectives_v"] = 2
    since = c.get("since")
    if since is None or since.year != g.year or not c.get("objectives"):
        return
    fresh = {o["comp"]: o for o in objectives(g, g.user, as_of=since)}
    c["objectives"] = [fresh[o["comp"]] if o["comp"] in fresh else o for o in c["objectives"]
                       if "final" in o or o["comp"] in fresh or o["comp"] not in g.comps]


def new_record(g) -> dict:
    return {"board": START["board"], "fans": START["fans"], "objectives": objectives(g, g.user) if g.user else [],
            "since": g.date, "matches": 0, "history": [], "warned": False, "streak": 0, "objectives_v": 2}


def _clamp(x):
    return max(0.0, min(100.0, x))


def _move(c: dict, key: str, delta: float):
    """Apply a change; gains slow down near the top and losses near the bottom, so the gauges rarely pin."""
    v = c[key]
    if delta > 0:
        delta *= 0.35 + 0.65 * (100 - v) / 100
    else:
        delta *= 0.35 + 0.65 * v / 100
    c[key] = _clamp(v + delta)


def expected_score_xg(xg_for: float, xg_against: float) -> float:
    """Expected points share (win 1, draw 1/2) when the goals of each side are Poisson with these means."""
    def pmf(lam):
        out, p = [], math.exp(-lam)
        for k in range(15):
            out.append(p)
            p *= lam / (k + 1)
        return out
    a, b = pmf(xg_for), pmf(xg_against)
    win = sum(a[i] * b[j] for i in range(15) for j in range(i))
    draw = sum(a[i] * b[i] for i in range(15))
    return win + 0.5 * draw


def expected_score(g, club: str, opp: str, home: bool, neutral: bool = False) -> float:
    """Expected points share (win 1, draw 1/2) from the squads' strength (used when the match's own expected
    goals are not known)."""
    gap = g.w.clubs[club].reputation - g.w.clubs[opp].reputation
    if not neutral:
        gap += HOME_EDGE if home else -HOME_EDGE
    return 1.0 / (1.0 + math.exp(-gap / SCALE))


# ------------------------------------------------------------------------------------------------ objectives
def _spots(comp_id: str, comps: set) -> tuple[int, int]:
    """(relegation places, promotion places) of a league."""
    down = up = 0
    for upper, lower, n in structure.promotion_rules(comps):
        if upper == comp_id:
            down = n
        if lower == comp_id:
            up = n
    return down, up


TITLE_LEAD = 2.0        # exposure lead over the next club for the board to demand the title


def expected_rank(g, comp, club: str) -> int:
    """Where the board expects the club to finish: its place in the competition ordered by exposure (a bigger
    club, by exposure.py's measure, is expected to finish higher); squad strength breaks exact ties."""
    key = lambda c: (g.w.clubs[c].exposure, g.w.clubs[c].reputation)
    return sorted(comp.clubs, key=key, reverse=True).index(club) + 1


def projected_rank(g, comp, club: str, expected: int, as_of=None):
    """Where the club would finish from the table on as_of (default: today), or None before any match: every
    other club keeps its points per game so far; this club plays the rest at the mean of its own rate and that of
    the club now at its expected place (a new manager lifts a side towards what its size promises, not at once).
    A manager who arrives at a side 20th by a long way is not asked for the top four."""
    from .competition import table
    day = as_of or g.date
    clubs = set(comp.clubs)
    league = [f for f in comp.fixtures if f.home in clubs and f.away in clubs]
    done = [f for f in league if f.played and f.date < day]
    if not done:
        return None
    rows = {r.club: r for r in table(list(comp.clubs), done)}
    left = {c: 0 for c in comp.clubs}
    for f in league:
        if not (f.played and f.date < day):
            left[f.home] += 1
            left[f.away] += 1
    mean = sum(r.pts for r in rows.values()) / max(1, sum(r.p for r in rows.values()))
    rate = {c: (r.pts / r.p if r.p else mean) for c, r in rows.items()}
    ladder = sorted(rate.values(), reverse=True)
    mine = 0.5 * rate[club] + 0.5 * ladder[min(len(ladder), expected) - 1]
    proj = {c: rows[c].pts + left[c] * rate[c] for c in comp.clubs}
    proj[club] = rows[club].pts + left[club] * mine
    return 1 + sum(1 for c in comp.clubs if c != club and proj[c] > proj[club])


def objectives(g, club: str, as_of=None) -> list[dict]:
    """The board's target in each league the club plays this season, set by the club's exposure: the more
    exposure it has against the rest of the league, the higher the target. Once the league is under way (a
    manager arriving mid-season) the table counts too: the target follows the place the club can still reach
    (projected_rank)."""
    out = []
    ids = set(g.comps)
    for cid, comp in g.comps.items():
        if comp.kind not in ("league", "state") or club not in comp.clubs:
            continue
        n, exp = len(comp.clubs), expected_rank(g, comp, club)
        day = as_of or g.date
        if comp.fixtures and all(f.played and f.date < day for f in comp.fixtures):
            continue                                     # over before the manager arrived: not his to judge
        proj = projected_rank(g, comp, club, exp, as_of)
        if proj is not None:
            exp = proj
        from . import startmode
        raised = startmode.target(g, club, exp, n)       # a billionaire's board expects more, a broke club's less
        title = raised < exp and raised <= 1             # (raised to the top: the owners want the title)
        exp = raised
        down, up = _spots(cid, ids)
        mine = g.w.clubs[club].exposure
        lead = mine - max((g.w.clubs[c].exposure for c in comp.clubs if c != club), default=0.0)
        if (lead >= TITLE_LEAD or title) and (proj is None or proj <= 2):
            target, label = 1, "Win the title"
        elif up and exp <= up + 2:
            target, label = up, "Win promotion"
        elif exp <= max(2, n // 5):
            target = max(2, n // 5)
            label = f"Finish in the top {target}"
        elif exp <= n // 2:
            target = n // 2
            label = f"Finish in the top half (top {target})"
        elif down:
            target = n - down
            label = f"Avoid relegation (finish {target}th or better)"
        else:
            target = min(n, exp + 2)
            label = f"Finish {target}th or better"
        out.append({"comp": cid, "name": comp.name, "target": target, "label": label, "expected": exp, "n": n,
                    "exposure": round(mine, 1)})
    return out


def position(g, comp_id: str, club: str) -> int | None:
    comp = g.comps.get(comp_id)
    if comp is None or club not in comp.clubs:
        return None
    return comp.ranking().index(club) + 1


def progress(comp) -> float:
    fx = comp.fixtures
    return sum(1 for f in fx if f.played) / len(fx) if fx else 0.0


# ------------------------------------------------------------------------------------------------ events
TIE_WON = {"fans": 2.0, "board": 1.0}     # a knockout tie won (x1 in the first round, up to x3 in the final)


def advanced(comp, f, club):
    """The number of legs of the knockout tie this match settled, if `club` went through; else None."""
    from .competition import KnockoutStage
    try:
        stage = comp.stage_for(f)
        if not isinstance(stage, KnockoutStage) or f.tie is None or not f.decisive:
            return None
        if stage.tie_winner(f.round, f.tie) != club:
            return None
        return stage.round_legs(f.round)
    except Exception:                            # (formats that settle ties another way)
        return None


def _round_share(comp, f) -> float:
    """0 for a knockout's first round, 1 for its final."""
    try:
        n = comp.stage_for(f).n_rounds
        return f.round / max(1, n - 1)
    except Exception:
        return 0.0


def after_match(g, comp, f, kickoff_xg=None, side: str = "first"):
    """After each of the user's competitive matches. kickoff_xg: the match's expected goals (home, away) at
    kick-off, which gives the fairest expectation."""
    if g.user not in (f.home, f.away) or comp is None:
        return
    c = state(g)
    home = f.home == g.user
    opp = f.away if home else f.home
    gf, ga = (f.home_goals, f.away_goals) if home else (f.away_goals, f.home_goals)
    if f.pens and gf == ga:
        won_pens = (f.pens[0] > f.pens[1]) == home
        s = 0.6 if won_pens else 0.4
    else:
        s = 1.0 if gf > ga else 0.5 if gf == ga else 0.0
    if kickoff_xg:
        mine, theirs = (kickoff_xg[0], kickoff_xg[1]) if home else (kickoff_xg[1], kickoff_xg[0])
        e = expected_score_xg(mine, theirs)
    else:
        e = expected_score(g, g.user, opp, home)
    w = EXTRA_WEIGHT.get(side, 0.3) if comp.kind == "extra" else WEIGHT.get(comp.kind, 1.0)
    margin = gf - ga
    through = advanced(comp, f, g.user)         # a knockout tie won: this match settled it
    if through == 2:
        s = max(s, 0.8)                          # through on aggregate: a defeat in the second leg is forgotten
    fan = 10.0 * (s - e) + (2.0 if margin >= 3 else 0.0) - (3.0 if margin <= -3 else 0.0)
    if not (comp.kind == "extra" and side != "first"):  # the reserves' and juniors' results are no streak of the first team
        c["streak"] = (max(0, c["streak"]) + 1) if s >= 0.6 else (min(0, c["streak"]) - 1) if s <= 0.4 else 0
        if c["streak"] <= -3:
            fan -= 1.5 * min(4, -c["streak"] - 2)
        if c["streak"] >= 3:
            fan += 1.0
    if through is not None:                      # and the further the round, the happier
        frac = _round_share(comp, f)
        fan += TIE_WON["fans"] * (1.0 + 2.0 * frac)
    _move(c, "fans", w * fan)
    board = 5.0 * (s - e)
    if through is not None:
        board += TIE_WON["board"] * (1.0 + 2.0 * _round_share(comp, f))
    # league position against the objective, once the table means something
    for ob in c["objectives"]:
        if ob["comp"] == comp.id and progress(comp) >= 0.35:
            pos = position(g, comp.id, g.user)
            if pos is not None:
                board += 0.6 if pos <= ob["target"] else -min(1.5, 0.15 * (pos - ob["target"]))
    _move(c, "board", w * (board + 0.04 * (c["fans"] - c["board"])) if comp.kind == "extra"
          else w * board + 0.04 * (c["fans"] - c["board"]))
    c["matches"] += 1
    c["history"].append((f.date.isoformat(), round(c["board"], 1), round(c["fans"], 1)))
    c["history"] = c["history"][-120:]
    check(g)


def monthly(g):
    """Money: the board does not like debt."""
    if not g.user:
        return
    c = state(g)
    from .finance import wage_bill
    money = g.w.clubs[g.user].money
    bill = wage_bill(g, g.user)
    from . import startmode
    d = startmode.board_on_debt(g, money, bill)        # a rescue job: judged on the debt going down
    if d is not None:
        _move(c, "board", d)
        if d <= -6.0:
            from . import messages
            messages.note(g, "board", "The debt is growing again. That is the one thing we cannot allow.",
                          subject="The club's debts")
        check(g)
        return
    if money < -0.5 * bill:
        _move(c, "board", -9.0)
        from . import messages
        messages.note(g, "board", "The board is alarmed by the club's debts.", subject="The club's debts")
    elif money < 0:
        _move(c, "board", -4.0)
    elif money > bill:
        _move(c, "board", 1.0)
    check(g)


def player_sold(g, player):
    """Selling one of the fans' favourites hurts; how much depends on his renown in the squad."""
    if not g.user:
        return
    squad = g.w.squad(g.user) + [player]
    top = sorted(squad, key=lambda p: -p.renown)[:3]
    if player in top:
        _move(state(g), "fans", -6.0 - 2.0 * (2 - top.index(player)))


def player_signed(g, player):
    squad = g.w.squad(g.user)
    if squad and player.rating >= max(p.rating for p in squad if p is not player) - 1:
        _move(state(g), "fans", 5.0)


def season_end(g, rankings: dict, champions: dict, relegated: set, promoted: set) -> list[str]:
    """Judge the season. Returns news lines."""
    if not g.user:
        return []
    c = state(g)
    news = []
    for ob in c["objectives"]:
        r = rankings.get(ob["comp"])
        if not r or g.user not in r:
            continue
        pos = r.index(g.user) + 1
        ob["final"] = pos
        if pos <= ob["target"]:
            _move(c, "board", 12.0 + 2.0 * (ob["target"] - pos))
            news.append(f"{ob['name']}: objective met ({ob['label'].lower()}; finished {pos}).")
        else:
            _move(c, "board", -8.0 - min(22.0, 2.5 * (pos - ob["target"])))
            news.append(f"{ob['name']}: objective missed ({ob['label'].lower()}; finished {pos}).")
    def kind(cid):                    # (Europe's competitions closed in July are kept aside: fm/eurosplit.py)
        base = cid.split("#")[0]
        comp = g.comps.get(base) or getattr(g, "euro_closed", {}).get(base)
        return getattr(comp, "kind", None)
    for cid, club in champions.items():
        if club == g.user and kind(cid) == "extra":
            from . import extras
            k = 0.2 if cid.split("#")[0] in extras.state(g)["u20"] else 1.0
            _move(c, "fans", k * EXTRA_TITLE["fans"])
            _move(c, "board", k * EXTRA_TITLE["board"])
            continue
        if club == g.user:
            big = kind(cid) in ("league", "cup", "continental")
            _move(c, "fans", 25.0 if big else 12.0)
            _move(c, "board", 20.0 if big else 8.0)
    if g.user in relegated:
        _move(c, "fans", -30.0)
        _move(c, "board", -40.0)
    if g.user in promoted:
        _move(c, "fans", 25.0)
        _move(c, "board", 20.0)
    c["history"].append((g.date.isoformat(), round(c["board"], 1), round(c["fans"], 1)))
    return news


def season_start(g):
    if not g.user:
        return
    c = state(g)
    from . import eurosplit                       # a European season under way keeps the targets set in July
    keep = [o for o in c["objectives"] if eurosplit.carried(g.comps.get(o["comp"])) and "final" not in o]
    kept = {o["comp"] for o in keep}
    c["objectives"] = keep + [o for o in objectives(g, g.user) if o["comp"] not in kept]
    c["warned"] = False
    # a new season softens the extremes a little
    c["board"] = _clamp(c["board"] + 0.15 * (55 - c["board"]))
    c["fans"] = _clamp(c["fans"] + 0.15 * (55 - c["fans"]))


def check(g, season_end_: bool = False):
    """Warnings and the sack."""
    c = state(g)
    if c["board"] < WARN_LEVEL and not c["warned"]:
        c["warned"] = True
        from . import messages
        messages.note(g, "board", "The board is unhappy and wants better results soon.", subject="A warning from the board")
    elif c["board"] >= WARN_LEVEL + 10:
        c["warned"] = False
    limit = SEASON_END_SACK if season_end_ else SACK_LEVEL
    if c["board"] < limit and c["matches"] >= GRACE_MATCHES:
        g.pending_sack = True           # carried out at the end of the day (jobs.daily), never mid-matchday
