"""JSON for the My Career tab: every club the manager has led, with dates, record, goals, each season's finishes
and the titles won there, how the spell ended, and the career totals."""
from __future__ import annotations

from datetime import date

from .. import jobs
from ..competition import KnockoutStage
from .trophies import _club, comp_name, shape

LEAGUE_KINDS = ("league", "state", "pool", "playoff")


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _round_name(s, r: int) -> str:
    from .server import round_name
    return round_name(s, r)


def _finish(comp, club: str, finished: bool) -> str:
    """Where the club ended (or stands) in one competition."""
    mine = [f for f in comp.fixtures if club in (f.home, f.away)]
    if comp.kind in LEAGUE_KINDS:
        r = comp.ranking() if finished else []
        if club in r:
            return f"{_ordinal(r.index(club) + 1)} of {len(r)}"
        st = next((s for s in comp.stages if hasattr(s, "tables") and club in getattr(s, "clubs", comp.clubs)), None)
        if st is not None:
            for t in st.tables():
                for i, row in enumerate(t):
                    if row.club == club:
                        return f"{_ordinal(i + 1)} so far"
        return ""
    played = [f for f in mine if f.played]
    if not played:
        return "not played yet" if mine else ""
    last = max(played, key=lambda f: (f.stage, f.round, f.date or date.min))
    stage = comp.stages[last.stage] if last.stage < len(comp.stages) else None
    if not isinstance(stage, KnockoutStage):
        return "group stage" if finished or not any(not f.played for f in mine) else "group stage, still in"
    name = _round_name(stage, last.round)
    if getattr(stage, "winner", None) == club:
        return "winners"
    alive = not finished and (getattr(stage, "winner", None) is None) and \
        not any(club in losers for losers in getattr(stage, "eliminated", []))
    if alive:
        return f"{name}, still in"
    return "runners-up" if name == "Final" or last.round == stage.n_rounds - 1 else f"out in the {name.lower()}"


def _season(g, year: int, comps: dict, club: str, finished: bool, h: dict, start: date, end: date) -> dict:
    """One season of a spell: only the matches between the manager's first and last day count."""
    rows, gf, ga, wdl = [], 0, 0, [0, 0, 0]
    best = None
    for cid, comp in comps.items():
        if not any(club in (f.home, f.away) and f.date and start <= f.date <= end for f in comp.fixtures) and \
                not (club in getattr(comp, "clubs", []) and not finished):
            continue
        for f in comp.fixtures:
            if club in (f.home, f.away) and f.played and f.date and start <= f.date <= end:
                a, b = (f.home_goals, f.away_goals) if f.home == club else (f.away_goals, f.home_goals)
                gf, ga = gf + a, ga + b
                wdl[0 if a > b else 1 if a == b else 2] += 1
                if a > b and (best is None or (a - b, a) > (best[0] - best[1], best[0])):
                    opp = f.away if f.home == club else f.home
                    best = (a, b, g.w.clubs[opp].name if opp in g.w.clubs else opp, f.home == club)
        res = _finish(comp, club, finished)
        if res:
            rows.append({"cid": cid, "comp": comp_name(g, cid, h) if h else comp.name, "result": res,
                         "kind": comp.kind, "league": comp.kind in LEAGUE_KINDS})
    rows.sort(key=lambda r: (not r["league"], r["comp"]))
    return {"year": year, "comps": rows, "partial": bool(finished and (start > date(year, 1, 1) or end < date(year, 12, 31)
                                                                     and end.year == year)), "wdl": wdl, "gf": gf, "ga": ga,
            "best_win": {"score": f"{best[0]}–{best[1]}", "opp": best[2], "home": best[3]} if best else None}


def career_json(g) -> dict:
    m = jobs.career(g)
    spells = [dict(s) for s in m["career"]]
    if g.user:
        c = g.w.clubs[g.user]
        spells.append({"club": g.user, "name": c.name, "country": c.country, "from": m["club_since"].isoformat(),
                       "to": None, "reason": "", "record": list(m["record"]), "current": True})
    hist = {h["year"]: h for h in g.history}
    out = []
    for s in spells:
        start = date.fromisoformat(s["from"])
        end = date.fromisoformat(s["to"]) if s.get("to") else g.date
        seasons = []
        for y in range(start.year, end.year + 1):
            arch = g.archive.get(y)
            if arch:
                se = _season(g, y, arch["comps"], s["club"], True, hist.get(y, {}), start, end)
            elif y == g.year and s.get("current"):
                se = _season(g, y, g.comps, s["club"], False, {}, start, end)
            else:
                continue
            if sum(se["wdl"]):
                seasons.append(se)
        titles = [t for t in m["titles"] if t.get("club_id", None) == s["club"] or
                  (t.get("club_id") is None and t.get("club") == s["name"]) and start.year <= t["year"] <= end.year]
        titles = [dict(t, shape=shape(g, t["cid"], {"kinds": {t["cid"]: t.get("kind")}}) if t.get("cid") else "cup")
                  for t in titles if start.year <= t["year"] <= end.year]
        w, d, l = s.get("record", [0, 0, 0])          # the game's own record of the spell (every match he led)
        games = w + d + l
        out.append({"club": _club(g, s["club"]) or {"id": s["club"], "name": s["name"]}, "name": s["name"],
                    "country": s.get("country"), "from": s["from"], "to": s.get("to"), "current": bool(s.get("current")),
                    "days": (end - start).days, "reason": s.get("reason", ""), "record": [w, d, l], "games": games,
                    "win_pct": round(100 * w / games) if games else None, "board": s.get("board"), "fans": s.get("fans"),
                    "gf": sum(x["gf"] for x in seasons), "ga": sum(x["ga"] for x in seasons),
                    "seasons": seasons, "titles": titles})
    tot = [sum(x["record"][i] for x in out) for i in range(3)]
    return {"prestige": m["prestige"], "spells": out[::-1], "totals": {
        "clubs": len({x["club"]["id"] for x in out}), "record": tot, "games": sum(tot),
        "win_pct": round(100 * tot[0] / sum(tot)) if sum(tot) else None, "titles": len(m["titles"]),
        "since": out[0]["from"] if out else None}}
