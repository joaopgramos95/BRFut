"""The Calendar page (in the manner of InfiniChess's career calendar): the next days one by one, each with the
user's match or what else happens that day (training, the transfer window, international breaks, the monthly
accounts, the end of the season), and advancing the calendar a single day at a time."""
from __future__ import annotations

from datetime import date, timedelta

from .. import intl, market
from ..training import FOCUS_LABELS, TARGETS, target

WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _training(g) -> str:
    plan = g.w.clubs[g.user].training
    f = plan.get("focus", "balanced")
    t = target(plan)
    extra = ""
    if f == "tactical" and t:
        from ..styles import STYLES
        extra = " · drilling " + STYLES.get(t, {}).get("en", t)
    elif t and f in TARGETS and t in TARGETS[f] and t != "all":
        extra = " · " + TARGETS[f][t][0].lower()
    return f"Weekly training: {FOCUS_LABELS.get(f, f)}{extra} ({plan.get('intensity', 'normal')})"


def _match(app, g, f) -> dict:
    home = f.home in g.my_teams()
    opp = f.away if home else f.home
    comp = g.comps.get(f.comp)
    t = getattr(g, "intl", {}).get(f.comp)
    o = g.w.clubs.get(opp)
    d = {"kind": "match", "comp": f.comp, "comp_name": "Friendly" if f.comp == "FRIENDLY" else comp.name if comp else t.name if t else f.comp,
         "national": bool(t),
         "home": home, "opp": app.club_json(opp), "opp_strength": round(o.reputation, 1) if o else None,
         "played": f.played}
    if f.played:
        gf, ga = (f.home_goals, f.away_goals) if home else (f.away_goals, f.home_goals)
        d["score"] = f"{gf}–{ga}" + (f" (pens {f.pens[0 if home else 1]}–{f.pens[1 if home else 0]})" if f.pens else "")
        d["res"] = "W" if gf > ga or (f.pens and f.pens[0 if home else 1] > f.pens[1 if home else 0] and gf == ga) else \
            "D" if gf == ga else "L"
    return d


def calendar_json(app, g, days: int = 15, month: int | None = None) -> dict:
    days = max(1, min(60, days))
    start = g.date
    if month is not None and 1 <= month <= 12:
        from calendar import monthrange
        start = date(g.date.year, month, 1)
        days = monthrange(start.year, month)[1]
    end = start + timedelta(days - 1)
    fx = {}
    if g.user:
        team = (getattr(g, "natjob", None) or {}).get("team")
        nat = [f for t in getattr(g, "intl", {}).values() if team and team in t.comp.clubs
               for f in t.comp.fixtures if team in (f.home, f.away)]
        for f in g.user_fixtures() + nat:
            if start <= f.date <= end:
                fx.setdefault(f.date, []).append(f)
    conf = None
    if g.user:
        from .. import jobs
        lg = jobs.league_of(g, g.user)
        conf = intl.comp_conf(g, lg.id, lg) if lg else None
    out = []
    land = g.w.clubs[g.user].country if g.user else None
    for k in range(days):
        d = start + timedelta(k)
        ev = [_match(app, g, f) for f in fx.get(d, [])]
        notes = []
        if d.weekday() == 0 and g.user and d >= g.date:
            notes.append(("training", _training(g)))
        if land and market.window_open(d, land) and not market.window_open(d - timedelta(1), land):
            notes.append(("window", "The transfer window opens"))
        if land and market.window_end(d, land) == d:
            notes.append(("window", "Transfer deadline day"))
        if land and not market.window_open(d, land) and market.window_open(d - timedelta(1), land):
            notes.append(("window", "The transfer window has closed"))
        if d.day == 1:
            notes.append(("money", "Month's accounts: wages paid, income in; the juniors grow"))
        for t in g.intl.values():
            if t.done:
                continue
            mine = [pid for pid, x in getattr(g, "duty", {}).items() if x["t"] == t.id and pid in g.w.players
                    and g.w.players[pid].club_id == g.user]
            if not (mine or "ALL" in t.confs or (conf and conf in t.confs)):
                continue                       # a break that neither stops your league nor takes your players
            for a, b in t.windows:
                if d == a - timedelta(intl.CAMP_DAYS):
                    notes.append(("intl", f"International break: {t.name}" + (f" ({len(mine)} of your players called up)" if mine else "")))
                elif d == b + timedelta(1):
                    notes.append(("intl", f"International break over ({t.name})"))
        if d == date(d.year, 12, 30):
            notes.append(("season", "Season break: contracts, loans and the academy tryouts before the new season"))
        out.append({"date": d.isoformat(), "weekday": WEEKDAYS[d.weekday()], "today": d == g.date,
                    "events": ev, "notes": [{"kind": a, "text": b} for a, b in notes]})
    nxt = g.next_user_fixture() if g.user else None
    today_match = bool(nxt and nxt.date == g.date and not nxt.played)
    return {"date": g.date.isoformat(), "days": out, "match_today": today_match,
            "next": _match(app, g, nxt) | {"date": nxt.date.isoformat()} if nxt else None,
            "days_to_next": (nxt.date - g.date).days if nxt else None,
            "live": bool(getattr(g, "live", None)), "replay": bool(getattr(g, "replay", None))}


def advance_one_day(g) -> dict:
    """One day passes, unless the user's match is today (that is played from the match screen)."""
    if getattr(g, "live", None):
        return {"ok": False, "msg": "A match is in progress."}
    if getattr(g, "replay", None):
        return {"ok": False, "msg": "Finish the replay first."}
    nxt = g.next_user_fixture() if g.user else None
    if nxt and nxt.date == g.date and not nxt.played:
        return {"ok": False, "match_today": True, "msg": "Match day: play your match first."}
    if g.season_over() and g.date >= date(g.year, 12, 30):
        return {"ok": False, "season_break": True, "msg": "The season is over: start the next one."}
    g.advance_day()
    if g.user is None:
        return {"ok": True, "sacked": True, "msg": "You have been sacked."}
    return {"ok": True, "date": g.date.isoformat()}
