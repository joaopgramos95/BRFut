"""The week and the month in the leagues: the team of the week, the player, the young player, the goalkeeper and the
manager of the month. The first division of every country, and the user's own league whatever its level.

g.roundup = {"week": {league: {player id: [mark, club, goals, assists]}}, "month": {league: {player id: [club, matches, sum of
marks, goals, assists, without conceding]}}, "clubs": {league: {club: [matches, points]}}, "teams": {league: [{"date", "xi"}]}, "won": {league: [...]}}
The running accounts are cleared when their week or month closes, so the save stays small.
"""
from __future__ import annotations

import traceback
from datetime import date

KEEP_WEEKS, KEEP_MONTHS = 12, 24
AWARDS = {"player": "Player of the month", "young": "Young player of the month", "keeper": "Goalkeeper of the month", "coach": "Manager of the month"}


def state(g) -> dict:
    s = getattr(g, "roundup", None)
    if not isinstance(s, dict):
        s = g.roundup = {"week": {}, "month": {}, "clubs": {}, "teams": {}, "won": {}}
    return s


def _covered(g, comp) -> bool:
    if comp is None or comp.kind != "league":
        return False
    info = g.w.comps.get(comp.id)
    return bool(info and info.tier == 1) or bool(g.user) and g.user in comp.clubs


def on_match(g, comp, f, res):
    try:
        if not _covered(g, comp):
            return
        s = state(g)
        wk, mo = s["week"].setdefault(comp.id, {}), s["month"].setdefault(comp.id, {})
        cl = s["clubs"].setdefault(comp.id, {})
        for club, mine, theirs in ((f.home, f.home_goals, f.away_goals), (f.away, f.away_goals, f.home_goals)):
            c = cl.setdefault(club, [0, 0])
            c[0] += 1
            c[1] += 3 if mine > theirs else 1 if mine == theirs else 0
        P = g.w.players
        for pid, mins in res.player_minutes.items():
            p = P.get(pid)
            if p is None or mins < 20:
                continue
            mark = round(res.ratings.get(pid, 6.0), 1)
            goals, assists = res.scorers.count(pid), res.assists.count(pid)
            against = f.away_goals if p.club_id == f.home else f.home_goals
            m = mo.setdefault(pid, [p.club_id, 0, 0.0, 0, 0, 0])
            m[1] += 1
            m[2] = round(m[2] + mark, 1)
            m[3] += goals
            m[4] += assists
            m[5] += p.position == "GK" and not against
            if mark >= 6.6 or p.position == "GK":
                old = wk.get(pid)
                if not old or old[0] < mark:
                    wk[pid] = [mark, p.club_id, goals, assists]
    except Exception:
        traceback.print_exc()


def _name(g, cid) -> str:
    return g.comps[cid].name if cid in g.comps else getattr(g.w.comps.get(cid), "name", cid)


def weekly(g):
    """Monday: the teams of the week."""
    from . import awards
    s = state(g)
    for cid, d in s["week"].items():
        c = [(v[0] + awards.POS.get(p.position, 0) / 2, p, pid, v[1]) for pid, v in d.items() if (p := g.w.players.get(pid)) is not None]
        if len(c) < 30:
            continue
        xi = [[pid, nm, club, pos] + [d[pid][0], d[pid][2], d[pid][3]] for pid, nm, club, pos in awards._eleven(c, (3, 3))]
        t = s["teams"].setdefault(cid, [])
        t.append({"date": g.date.isoformat(), "xi": xi})
        del t[:-KEEP_WEEKS]
        mine = [x for x in xi if x[2] == g.user]
        if mine and g.user and g.user in getattr(g.comps.get(cid), "clubs", ()):
            from . import messages
            who = ", ".join(x[1] for x in mine)
            for x in mine:
                p = g.w.players[x[0]]
                p.morale = min(95.0, p.morale + 1.5)
            messages.post(g, "competitions", f"Team of the week: {who}", f"The team of the week of the {_name(g, cid)} has your {who}.",
                          {"kind": "totw", "ref": cid, "pid": mine[0][0]})
    s["week"] = {}


def monthly(g):
    """The first of the month: the awards of the month that ended."""
    from . import awards, messages
    s = state(g)
    y, m = (g.date.year, g.date.month - 1) if g.date.month > 1 else (g.date.year - 1, 12)
    for cid, d in s["month"].items():
        clubs = s["clubs"].get(cid) or {}
        most = max((c[0] for c in clubs.values()), default=0)
        if most < 2:
            continue
        P, need = g.w.players, max(2, round(.6 * most))
        def score(p, e):
            ppg = clubs.get(e[0], [1, 1])
            return e[2] / e[1] + .10 * min(8, e[3] * (1.0 if p.position == "FW" else 1.2)) + .05 * e[4] + awards.POS.get(p.position, 0) + .10 * ppg[1] / max(1, ppg[0])
        rows = sorted(((score(P[k], e), k, e) for k, e in d.items() if k in P and e[1] >= need), key=lambda x: -x[0])
        won = {}
        first = lambda ok: next(([k, P[k].name, e[0], round(e[2] / e[1], 2), e[3], e[4], e[5]] for _, k, e in rows if ok(P[k])), None)
        won["player"] = first(lambda p: True)
        won["young"] = first(lambda p: (p.age or 30) <= 21)
        won["keeper"] = first(lambda p: p.position == "GK")
        best = sorted(((c[1] / c[0] + .015 * _rank_gap(g, cid, k), k) for k, c in clubs.items() if c[0] >= need), reverse=True)
        if best:
            who = awards.coach(g, best[0][1])
            c = clubs[best[0][1]]
            if who:
                won["coach"] = [who[0], who[1], best[0][1], c[1], c[0]]
        t = s["won"].setdefault(cid, [])
        t.append({"year": y, "month": m, **won})
        del t[:-KEEP_MONTHS]
        if g.user and g.user in clubs:
            mine = [(k, v) for k, v in won.items() if v and v[2] == g.user]
            text = "; ".join(f"{AWARDS[k]}: {v[1]}" for k, v in won.items() if v)
            for k, v in mine:
                if k == "coach":
                    from . import confidence, jobs
                    confidence._move(confidence.state(g), "board", 2.0)
                    c = jobs.career(g)
                    c["months"] = c.get("months", 0) + 1
                else:
                    P[v[0]].morale = min(95.0, P[v[0]].morale + 4)
            messages.post(g, "competitions", f"{_name(g, cid)}: the awards of the month" if not mine else f"An award of the month for {', '.join(dict.fromkeys(v[1] for _, v in mine))}",
                          f"{text}.", {"kind": "totw", "ref": cid})
    s["month"], s["clubs"] = {}, {}


def _rank_gap(g, cid, club) -> float:
    """A small club's good month is worth more."""
    comp = g.comps.get(cid)
    if comp is None:
        return 0.0
    reps = sorted((g.w.clubs[c].reputation for c in comp.clubs if c in g.w.clubs), reverse=True)
    return reps.index(g.w.clubs[club].reputation) if club in g.w.clubs and g.w.clubs[club].reputation in reps else 0.0


def to_json(g, cid: str | None, club_json) -> dict:
    s = state(g)
    ids = sorted(set(s["teams"]) | set(s["won"]), key=lambda c: (g.user not in getattr(g.comps.get(c), "clubs", ()), _name(g, c)))
    if cid not in ids:
        cid = ids[0] if ids else None
    cl = lambda c: club_json(c) if c in g.w.clubs else {"id": c, "name": "?"}
    teams = [{"date": t["date"], "xi": [{"id": x[0], "name": x[1], "club": cl(x[2]), "pos": x[3], "mark": x[4], "goals": x[5], "assists": x[6]} for x in t["xi"]]}
             for t in reversed(s["teams"].get(cid, []))]
    won = [{"year": w["year"], "month": w["month"], "rows": [{"kind": k, "label": AWARDS[k], "id": w[k][0], "name": w[k][1], "club": cl(w[k][2]), "x": w[k][3:]}
                                                             for k in AWARDS if w.get(k)]} for w in reversed(s["won"].get(cid, []))]
    return {"comp": cid, "comps": [{"id": c, "name": _name(g, c), "country": getattr(g.w.comps.get(c), "country", "")} for c in ids], "teams": teams, "won": won}


# ------------------------------------------------------------------------------------------------ draws
def _key(comp, i, r) -> str:
    return f"{comp.id}|{i}|{r}"


def draws(g, first: bool = False):
    """Rounds drawn since the last look, of the competitions the user's club is in: a message with the ceremony."""
    if not g.user or getattr(g, "replay", None):
        return
    from . import messages
    from .competition import KnockoutStage, RoundRobinStage
    seen = getattr(g, "draws_seen", None)
    fresh = seen is None or seen.get("year") != g.year or seen.get("club") != g.user
    if fresh:
        first = first or seen is None or seen.get("club") != g.user
        seen = g.draws_seen = {"year": g.year, "club": g.user, "keys": (seen or {}).get("keys", [])[-60:]}
    for comp in list(g.comps.values()):
        if g.user not in comp.clubs or comp.kind in ("friendly", "extra", "supercup"):
            continue
        # (the year this edition began: next season's draws are other draws)
        year = min((f.date.year for st in comp.stages for f in st.fixtures), default=g.year)
        for i, st in enumerate(comp.stages):
            if isinstance(st, KnockoutStage):
                for r, ties in enumerate(st.rounds):
                    k = _key(comp, i, r)
                    if f"{year}|{k}" in seen["keys"] or len(ties) < 2 or not any(g.user in t for t in ties) and not (r == 0 and g.user in getattr(st, "_byes", ())):
                        continue
                    seen["keys"].append(f"{year}|{k}")
                    if first or any(f.played for f in st.fixtures if f.round == r):
                        continue
                    mine = next((t for t in ties if g.user in t), None)
                    if mine is None:
                        continue
                    opp = g.w.clubs[mine[0] if mine[1] == g.user else mine[1]].name
                    messages.post(g, "competitions", f"{comp.name}: the draw", f"You will play {opp}. Watch the draw to see the other ties.",
                                  {"kind": "draw", "ref": k})
            elif isinstance(st, RoundRobinStage) and len(st.groups) > 1 and st.fixtures:
                k = _key(comp, i, "g")
                if f"{year}|{k}" in seen["keys"]:
                    continue
                seen["keys"].append(f"{year}|{k}")
                if first or any(f.played for f in st.fixtures) or comp.kind == "league":
                    continue
                grp = next((x for x in st.groups if g.user in x), None)
                if grp:
                    opp = ", ".join(g.w.clubs[c].name for c in grp if c != g.user and c in g.w.clubs)
                    messages.post(g, "competitions", f"{comp.name}: the draw", f"Your group: {opp}. Watch the draw to see the other groups.", {"kind": "draw", "ref": k})


def draw_json(g, key: str, club_json) -> dict:
    """The ceremony: the balls in the order they come out."""
    try:
        cid, i, r = key.split("|")
        comp = g.comps[cid]
        st = comp.stages[int(i)]
    except (ValueError, KeyError, IndexError):
        return {"ok": False, "msg": "That draw is over."}
    cl = lambda c: {**club_json(c), "mine": c == g.user, "country": g.w.clubs[c].country, "strength": round(g.w.clubs[c].reputation)}
    if r == "g":
        order = [[cl(c) for c in grp if c in g.w.clubs] for grp in st.groups]
        return {"ok": True, "name": comp.name, "round": "", "groups": order}
    r = int(r)
    if r >= len(st.rounds):
        return {"ok": False, "msg": "That draw is over."}
    ties = []
    for t, (a, b) in enumerate(st.rounds[r]):
        fx = [f for f in st.fixtures if f.round == r and f.tie == t]
        home = fx[0].home if fx else a                        # who hosts the first (or only) match
        a, b = (home, b if home == a else a)
        ties.append({"home": cl(a), "away": cl(b), "dates": [f.date.isoformat() for f in fx]})
    n = 2 * len(st.rounds[r])
    return {"ok": True, "name": comp.name, "round": {2: "Final", 4: "Semi-finals", 8: "Quarter-finals", 16: "Round of 16", 32: "Round of 32", 64: "Round of 64"}.get(n, f"Round {r + 1}"),
            "ties": ties, "legs": st.round_legs(r), "neutral": len(st.rounds[r]) == 1}
