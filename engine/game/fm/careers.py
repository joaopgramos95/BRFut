"""Every player's career: season by season and club by club, the matches, goals, assists, cards and injuries, and the
titles won (the Career page of a player's card, as Brasfoot's "Histórico da carreira" and "Títulos na carreira").

player.seasons = [[year, club, apps, goals, assists, yellow, red, injuries, minutes, rating_sum,
                 flags], ...]  (oldest first)
                 one row per club and calendar year; apps is None where the save no longer knows it
                 flags: ESTIMATED (matches rebuilt from the season's share of minutes), LOAN
player.honours = [[year, club or national team, competition], ...]

Official club matches count, as in the season's statistics (no friendlies, no U20 matches); international matches are
in g.caps. A title belongs to every player who is at the club on the day it is decided and has played in the
competition for it; an international title to the squad of the final tournament.

A save from before this record existed is given one once (backfill): goals, assists and cards from the archived
matches, matches from each season's share of minutes (so "about"), titles from the season's champions for players who
played at least TITLE_SHARE of the season. Seasons older than the players' records (fm/exposure.py keeps seven) have
goals and cards but no number of matches.
"""
from __future__ import annotations

import gc
import traceback

ESTIMATED, LOAN = 1, 2
YEAR, CLUB, APPS, GOALS, ASSISTS, YELLOW, RED, INJURIES, MINUTES, RATING, FLAGS = range(11)
COUNTS = (("goals", GOALS), ("assists", ASSISTS), ("yellow", YELLOW), ("red", RED), ("injuries", INJURIES))
TITLE_SHARE = 0.3
SKIP = ("U20-", "REPLAY", "FRIENDLY")
VERSION = 1


def ensure(g):
    if getattr(g, "careers_v", 0) >= VERSION:
        return
    g.careers_v = VERSION
    g.careers_from = g.year                 # the seasons before this one are rebuilt, not counted
    if not getattr(g, "archive", None) and not any(f.played for c in g.comps.values() for f in getattr(c, "fixtures", ())):
        return                              # a new career: nothing to rebuild
    collecting = gc.isenabled()
    gc.disable()                            # hundreds of thousands of small lists: twice as fast without it
    try:
        _backfill(g)
    except Exception:
        traceback.print_exc()
    finally:
        if collecting:
            gc.enable()


def row(p, year: int, club: str) -> list:
    if p.seasons is None:
        p.seasons = []
    for r in reversed(p.seasons):
        if r[YEAR] < year:
            break
        if r[YEAR] == year and r[CLUB] == club:
            return r
    r = [year, club, 0, 0, 0, 0, 0, 0, 0, 0.0, 0]
    p.seasons.append(r)
    return r


def award(p, year: int, club: str, name: str):
    if p.honours is None:
        p.honours = []
    if [year, club, name] not in p.honours:
        p.honours.append([year, club, name])


# ------------------------------------------------------------------------------------------------ as it happens
def on_match(g, comp, f, res):
    """An official club match, once its statistics are in (fm/season.finish_match)."""
    try:
        _on_match(g, comp, f, res)
    except Exception:
        traceback.print_exc()


def _on_match(g, comp, f, res):
    ensure_before(g, res)
    P, here = g.w.players, {}
    apps = getattr(comp, "career_apps", None)
    if apps is None:
        apps = comp.career_apps = {"since": f.date, "clubs": {}}
    for pid, mins in res.player_minutes.items():
        p = P.get(pid)
        if p is None or p.club_id not in (f.home, f.away):      # a junior of a U20 side
            continue
        r = here[pid] = row(p, g.year, p.club_id)
        r[APPS] = (r[APPS] or 0) + 1
        r[MINUTES] += mins
        r[RATING] = round(r[RATING] + res.ratings.get(pid, 0.0), 1)
        if p.loan:
            r[FLAGS] |= LOAN
        side = apps["clubs"].setdefault(p.club_id, {})
        side[pid] = side.get(pid, 0) + 1
    for pids, k in ((res.scorers, GOALS), (res.assists, ASSISTS), (res.yellows, YELLOW), (res.reds, RED),
                    (res.injuries, INJURIES)):
        for pid in pids:
            if pid in here:
                here[pid][k] += 1


def ensure_before(g, res):
    """The backfill reads this season's statistics: it must run before the match in hand is added to them. Loading a
    save does it (Game.load); this is for a game that never was loaded."""
    if getattr(g, "careers_v", 0) < VERSION:
        g.careers_v, g.careers_from = VERSION, g.year


def on_title(g, key: str, name: str, comp, club: str):
    """A title decided today (fm/jobs.bank_titles)."""
    try:
        from .web import trophies
        name = trophies._strip_year(name)
        c = g.w.clubs.get(club)
        if c is None:
            return
        apps = getattr(comp, "career_apps", None) or {"since": None, "clubs": {}}
        played = apps["clubs"].get(club, {})
        before = any(f.played and club in (f.home, f.away) and (apps["since"] is None or f.date < apps["since"])
                     for f in getattr(comp, "fixtures", ()))    # it began before the record did: a regular counts
        for pid in c.player_ids:
            p = g.w.players.get(pid)
            if p is None:
                continue
            if pid in played or before and any(r[YEAR] == g.year and r[CLUB] == club and (r[APPS] or 0) >= 5
                                               for r in p.seasons or ()):
                award(p, g.year, club, name)
    except Exception:
        traceback.print_exc()


def on_international_title(g, t, nation):
    """The squad that won an international tournament (fm/intl.finish)."""
    from .web import trophies
    name = trophies._strip_year(t.name)
    for pid in t.squads.get(nation.name) or ():
        p = g.w.players.get(pid)
        if p is not None:
            award(p, t.year, nation.id, name)


def season_end(g):
    """The season is over and its titles are given: who played in which competition is no longer needed."""
    for comp in (getattr(g, "archive", {}).get(g.year) or {}).get("comps", {}).values():
        if getattr(comp, "career_apps", None) is not None:
            comp.career_apps = None
    for p in g.w.players.values():                # a year at a club without a match is part of the career too
        if p.club_id in g.w.clubs and not p.retired:
            row(p, g.year, p.club_id)


# ------------------------------------------------------------------------------------------------ older saves
def _fixtures(g):
    """(comp, fixture) of every official club match kept, once each (a European season spans two archives)."""
    seen = set()
    for comps in [a["comps"] for _, a in sorted(getattr(g, "archive", {}).items())] + [g.comps]:
        for comp in comps.values():
            if str(comp.id).startswith(SKIP):
                continue
            for f in getattr(comp, "fixtures", None) or ():
                k = (comp.id, f.date, f.home, f.away)
                if f.played and f.date and k not in seen:
                    seen.add(k)
                    yield comp, f


def _spells(moves: list, year: int, last: str, end: str) -> list:
    """[(club, from day, to day)] of a player in a year, from his moves; `last` is his club at its end."""
    out, start = [], f"{year}-01-01"
    for day, src, dst in moves:
        if day[:4] != str(year) or not src:
            continue
        if day > start:
            out.append((src, start, day))
        start = day
    out.append((last, start, end))
    return out


def _backfill(g):
    from . import history as H
    from .season import all_titles, base_id
    from .web import trophies
    P, now = g.w.players, g.date.isoformat()
    events, matches, last_day = {}, {}, {}
    for comp, f in _fixtures(g):
        y = f.date.year
        for c in (f.home, f.away):
            matches[(y, c)] = matches.get((y, c), 0) + 1
        k = (y, comp.id)
        last_day[k] = max(last_day.get(k, ""), f.date.isoformat())
        for e in f.events:
            kind = e[2]
            if kind == "goal":
                if len(e) > 5 and e[5] == "OG":
                    continue
                names = ((e[3], 0), (e[4] if len(e) > 4 else "", 1))
            elif kind in ("yellow", "red", "injury"):
                names = ((e[3], {"yellow": 2, "red": 3, "injury": 4}[kind]),)
            else:
                continue
            for name, i in names:
                if name:
                    events.setdefault((e[1], name), {}).setdefault(y, [0, 0, 0, 0, 0])[i] += 1
    moves, known = {}, set()
    for t in list(H.state(g).get("transfers") or ()) + list(getattr(g, "transfer_log", None) or ()):
        k = (t.get("pid"), t.get("date"), t.get("to"))
        if t.get("pid") in P and k not in known and t.get("from") != t.get("to"):
            known.add(k)
            moves.setdefault(t["pid"], []).append((t["date"], t.get("from"), t.get("to")))
    clubs_of, spells_of = {}, {}
    rows = {}                                         # (year, club) -> players, for the titles
    for pid, p in P.items():
        mv = sorted(moves.get(pid, ()), key=lambda x: x[0])
        out = []
        for r in p.record or ():
            y, club, share = r.get("year"), r.get("club"), r.get("share") or 0.0
            if not club or y is None or y >= g.year or (y, club) not in matches:
                continue
            total = matches[(y, club)] * min(1.0, share * 0.75)
            sp = _spells(mv, y, club, f"{y}-12-31")
            spells_of[(pid, y)] = (sp, share)
            days = max(1, sum(_days(a, b) for _, a, b in sp))
            for c, a, b in sp:
                ev = events.get((c, p.name), {}).pop(y, None) or [0, 0, 0, 0, 0]
                n = max(round(total * _days(a, b) / days), 1 if any(ev) else 0)
                if n:
                    out.append([y, c, n, *ev, 0, 0.0, ESTIMATED])
        st = p.season_stats or {}
        if p.club_id and (st.get("apps") or 0):
            sp = _spells(mv, g.year, p.club_id, now)
            spells_of[(pid, g.year)] = (sp, 1.0)
            hurt = (events.get((p.club_id, p.name), {}).pop(g.year, None) or [0, 0, 0, 0, 0])[4]
            left = [st.get(k, 0) for k in ("apps", "goals", "assists", "yellow", "red")]
            days = max(1, sum(_days(a, b) for _, a, b in sp))
            gone = []
            for c, a, b in sp[:-1]:
                ev = events.get((c, p.name), {}).pop(g.year, None) or [0, 0, 0, 0, 0]
                n = min(left[0], max(round(st["apps"] * _days(a, b) / days), 1 if any(ev) else 0))
                if c == p.club_id or not n:
                    continue
                gone.append([g.year, c, n, *ev, 0, 0.0, ESTIMATED])
                left = [max(0, x - v) for x, v in zip(left, [n, *ev[:4]])]
            out += gone
            if any(left):
                out.append([g.year, p.club_id, *left, hurt, 0 if gone else st.get("minutes", 0),
                            0.0 if gone else round(st.get("rating_sum", 0.0), 1), ESTIMATED if gone else 0])
        p.seasons = _merge(out) or None
        clubs_of[pid] = {r[CLUB] for r in out} | {p.club_id, p.youth_club} | {c for _, a, b in mv for c in (a, b)}
    # seasons older than the players' records: goals and cards by name, when the name points to one player
    by_name = {}
    for p in P.values():
        by_name.setdefault(p.name, []).append(p)
    for (club, name), years in events.items():
        c = [p for p in by_name.get(name, ()) if club in clubs_of[p.id]] or by_name.get(name, ())
        if len(c) != 1:
            continue
        p = c[0]
        first = min((r["year"] for r in p.record or () if r.get("year")), default=g.year)
        for y, ev in years.items():
            if y < first and (p.age is None or p.age - (g.year - y) >= 15):
                p.seasons = _merge((p.seasons or []) + [[y, club, None, *ev, 0, 0.0, ESTIMATED]])
    _tallies(g, H.state(g).get("clubs") or {})
    for p in P.values():
        for r in p.seasons or ():
            rows.setdefault((r[YEAR], r[CLUB]), []).append(p)

    def give(year, key, name, club, day):
        for p in rows.get((year, club), ()):
            known_spells = spells_of.get((p.id, year))
            if known_spells:
                sp, share = known_spells
                if share < TITLE_SHARE or not any(c == club and a <= day <= b for c, a, b in sp):
                    continue
            if year == g.year and not any(r[YEAR] == year and r[CLUB] == club and (r[APPS] or 0) >= 5 for r in p.seasons):
                continue
            award(p, year, club, name)

    for hy in getattr(g, "history", None) or ():
        y = hy["year"]
        for key, club in (hy.get("champions") or {}).items():
            give(y, key, trophies._strip_year(trophies.comp_name(g, key, hy)), club,
                 last_day.get((y, base_id(key)), f"{y}-12-01"))
    for key, name, club in all_titles(g.comps):
        if key != "REPLAY":
            give(g.year, key, trophies._strip_year(name), club, last_day.get((g.year, base_id(key)), now))
    from . import intl
    for t in getattr(g, "intl", {}).values():
        if t.done and t.comp.champion():
            n = intl.by_id(g, t.comp.champion())
            if n is not None:
                on_international_title(g, t, n)


def _days(a: str, b: str) -> int:
    from datetime import date
    return max(0, (date.fromisoformat(b[:10]) - date.fromisoformat(a[:10])).days)


def _merge(rows: list) -> list:
    """One row per year and club, oldest first."""
    out = {}
    for r in sorted(rows, key=lambda r: r[YEAR]):
        o = out.get((r[YEAR], r[CLUB]))
        if o is None:
            out[(r[YEAR], r[CLUB])] = r
            continue
        o[APPS] = None if o[APPS] is None and r[APPS] is None else (o[APPS] or 0) + (r[APPS] or 0)
        for k in range(GOALS, FLAGS):
            o[k] += r[k]
        o[FLAGS] |= r[FLAGS]
    return list(out.values())


def _tallies(g, clubs: dict):
    """The club historians (fm/legacy.py) counted some of these seasons as they happened: a player's estimated
    matches for a club are brought to their total."""
    for club, t in clubs.items():
        for pid, e in t.items():
            p = g.w.players.get(pid)
            if p is None:
                continue
            est = [r for r in p.seasons or () if r[CLUB] == club and e[4] <= r[YEAR] <= e[5] and r[YEAR] < g.year
                   and r[APPS]]
            have = sum(r[APPS] for r in est)
            if not have or have == e[0]:
                continue
            for r in est:
                r[APPS] = max(1, round(r[APPS] * e[0] / have))


# ------------------------------------------------------------------------------------------------ reading
def json(g, p) -> dict:
    """The Career page: seasons (newest first), clubs, totals, titles, the national team."""
    ensure(g)
    from . import managers, intl
    nations = getattr(g, "nations", None) or {}
    nat_ids = {n.id for n in nations.values()}
    titles = [{"year": y, "club": c, "comp": n} for y, c, n in getattr(p, "honours", None) or ()]
    rows = list(getattr(p, "seasons", None) or ())
    here = getattr(p, "club_id", None)
    if here in g.w.clubs and not getattr(p, "retired", False) and not any(r[CLUB] == here for r in rows):
        rows.append([g.year, here, 0, 0, 0, 0, 0, 0, 0, 0.0, 0])           # signed, not played yet
    from . import realcareers
    real = realcareers.early(p, g.w.clubs)        # a real player: his clubs before the game began
    idle, lost = _empty_years(g, p, rows, realcareers.FIRST if real else None)
    rows = sorted(rows + idle, key=lambda r: r[YEAR])
    seasons, clubs = [], {}
    for r in rows:
        mine = [t["comp"] for t in titles if t["year"] == r[YEAR] and t["club"] == r[CLUB]]
        est = bool(r[FLAGS] & ESTIMATED)
        seasons.append({"year": r[YEAR], "club": r[CLUB], "apps": r[APPS], "goals": r[GOALS], "assists": r[ASSISTS],
                        "yellow": r[YELLOW], "red": r[RED], "injuries": r[INJURIES], "est": est, "loan": bool(r[FLAGS] & LOAN),
                        "rating": round(r[RATING] / r[APPS], 2) if not est and r[APPS] and r[RATING] else None,
                        "titles": mine})
        c = clubs.setdefault(r[CLUB], {"club": r[CLUB], "from": r[YEAR], "to": r[YEAR], "apps": None, "goals": 0,
                                       "assists": 0, "yellow": 0, "red": 0, "injuries": 0, "est": False,
                                       "part": False, "titles": 0})
        c["to"], c["est"] = r[YEAR], c["est"] or est
        _add(c, r)
    for t in titles:
        if t["club"] in clubs:
            clubs[t["club"]]["titles"] += 1
    total = {"apps": None, "goals": 0, "assists": 0, "yellow": 0, "red": 0, "injuries": 0, "part": False,
             "est": any(s["est"] for s in seasons)}
    for r in rows:
        _add(total, r)
    total["titles"] = len(titles)
    before = _before(real["rows"], clubs, total) if real else []
    cap = (getattr(g, "caps", None) or {}).get(p.id)
    from . import nations as N
    nation = nations.get(N.canonical(p.nationality)) if p.nationality else None
    if cap and nation:                            # the career total has his international matches in it
        total["apps"], total["goals"] = (total["apps"] or 0) + cap["caps"], total["goals"] + cap["goals"]
    if lost:                                      # years of the game the save knows nothing about
        seasons = sorted(seasons + [{"year": b, "unknown": True, "from": a, "to": b} for a, b in lost], key=lambda s: s["year"])
        total["part"] = True
        c = clubs.setdefault("?", {"club": None, "unknown": [], "from": 0, "to": 0})
        for a, b in lost:
            if c["unknown"] and c["unknown"][0][1] == a - 1:
                c["unknown"][0][1] = b
            else:
                c["unknown"].insert(0, [a, b])
    was = real and real["nation"]
    if was and was["name"] in nations:
        n = nations[was["name"]]
        if nation is None or n.id == nation.id or not cap:
            nation, cap = n, {"caps": (cap["caps"] if cap else 0) + (was["caps"] or 0),
                              "goals": (cap["goals"] if cap else 0) + (was["goals"] or 0)}
            total["apps"], total["goals"] = (total["apps"] or 0) + (was["caps"] or 0), total["goals"] + (was["goals"] or 0)
    man = next((m["id"] for m in managers.state(g)["people"].values() if m.get("pid") == p.id), None)
    ids = {r[CLUB] for r in rows} | {t["club"] for t in titles} | {r["club"] for r in before if r.get("club")}
    return {"id": p.id, "seasons": seasons[::-1], "before": before[::-1], "clubs": sorted(clubs.values(), key=lambda c: (-(c["to"] or 0), -(c["from"] or 0))),
            "total": total, "titles": titles[::-1], "now": here, "retired": bool(getattr(p, "retired", False)),
            "nation": {"id": nation.id, "name": nation.name, "more": bool(was), **cap} if cap and nation else None,
            "youth": getattr(p, "youth_club", "") or None, "from": getattr(g, "careers_from", g.year), "manager": man,
            "ids": sorted(i for i in ids if i in g.w.clubs), "nations": sorted((ids | ({nation.id} if cap and nation else set())) & nat_ids)}


def _empty_years(g, p, rows: list, first) -> tuple:
    """The years of the game without a row: ([a row without matches where the player's record names his club],
    [[from, to], ...] the years nothing is known about). first: the game's first year for a player who was there then."""
    have = {r[YEAR] for r in rows}
    first = first or min(have, default=g.year)
    gone = getattr(p, "retired", False)
    record = {r.get("year"): r.get("club") for r in getattr(p, "record", None) or () if r.get("club")}
    end = max([*have, *record], default=first - 1) if gone else g.year - 1
    idle, lost = [], []
    for y in range(first, end + 1):
        if y in have:
            continue
        if record.get(y) in g.w.clubs:
            idle.append([y, record[y], 0, 0, 0, 0, 0, 0, 0, 0.0, 0])
        elif lost and lost[-1][1] == y - 1:
            lost[-1][1] = y
        else:
            lost.append([y, y])
    return idle, lost


def _before(early: list, clubs: dict, total: dict) -> list:
    """The clubs before the game, added to the rows by club and to the total. Only matches, goals and sometimes assists are
    known there, so the other counts of those rows are "at least" (more; apart for the assists). Years in a youth team
    count no matches."""
    for r in early:
        total["more"] = True
        if r.get("unknown"):
            total["part"] = True
            c = clubs.setdefault("?", {"club": None, "unknown": [], "from": 0, "to": 0})
            c["unknown"].insert(0, [r["from"], r["to"]])
            continue
        years = [y for y in (r["from"], r["to"]) if y]
        key = r["club"] or r["name"]
        c = clubs.setdefault(key, {"club": r["club"], "name": r["name"], "from": None, "to": None, "apps": None, "goals": None,
                                   "est": False, "part": False, "titles": 0})
        c["more"] = True
        c["from"] = min([y for y in (c["from"], *years) if y], default=None)
        c["to"] = max([y for y in (c["to"], *years) if y], default=None)
        c["open"] = c.get("open") or r["open"] and bool(years)
        if r.get("youth"):
            c.setdefault("youth", True)
            continue
        c["youth"] = False
        for t in (c, total):
            if r["apps"] is None:
                t["part"] = True
            else:
                t["apps"] = (t["apps"] or 0) + r["apps"]
            if r["goals"] is None:
                t["gpart"] = True
            else:
                t["goals"] = (t["goals"] or 0) + r["goals"]
            if r.get("assists") is None:
                t["apart"] = True
            else:
                t["assists"] = (t.get("assists") or 0) + r["assists"]
    return early


def _add(total: dict, r: list):
    if r[APPS] is not None:
        total["apps"] = (total["apps"] or 0) + r[APPS]
    else:
        total["part"] = True                      # some of his matches there are no longer known
    for k, i in COUNTS:
        total[k] += r[i]
