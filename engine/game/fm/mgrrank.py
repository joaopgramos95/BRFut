"""The managers' ranking (Brasfoot's points system) and every managerial rivalry in the world (History > Managers).

Ranking (the Brasfoot manual: "o ranking dos técnicos combina a pontuação por vitórias nos jogos mais pontuações
extras por conquista de campeonato"; ties broken by the number of titles):

  title bonus   world (Intercontinental, Club World Cup) 35; continental (Libertadores, Champions League and the
                other confederations' first cups) 30; continental second cup (Sul-Americana, Europa League, the
                old continental cups of the optional tournaments) 25; national league (any division) 25;
                national cup 20 (the Conference League and the national optional tournaments too); state 15
                (first divisions); the manager's own additions: supercups and Recopas 15, the Intertoto 13 for its overall
                winner (the best placed of the 11) and 2 for each of the others, city cups 10 for Rio de Janeiro,
                Brasília, Buenos Aires, London, Asunción and Montevideo, 9 for Madrid, 6 for the others, 4 for
                one group then a final, state second divisions 5, the stage titles of a season 3 to 5 by
                prestige (Taça Guanabara, an Apertura or Clausura 5; Taça Rio, a Shield, the Premiers' Plate 4;
                the Intermedio, the interior titles 3; one less in a second division, never below 3).
  match points  1 to 5 from the result, the competition and its division, and home or away (the manual gives
                the range and what counts, not the table; this one is BRFut's):
                  a win: 4 in a continental or world competition, 3 in a first division or a national cup,
                  2 in a second division, 1 in lower divisions, state championships and other tournaments;
                  one more away from home (at most 5). An away draw: 1 where a win is worth 2 or more.
  world ranking the same without the state championships (titles and matches), as in Brasfoot.

Every result since the save began counts for the manager in charge that day (fm/managers.py spells; the user's
own spells from fm/jobs.py); a title goes to the manager in charge on the competition's last match day.

Rivalries: the heat of fm/managers.py (every meeting, a knockout tie more, a final most, a title race decided by
three points or fewer, a dramatic result; cooling by a fifth a year) for every pair of managers who have met.
The user's own pairs are taken from fm/managers.py, so they agree with the manager cards.
"""
from __future__ import annotations

import math
import re
import traceback

from . import managers as M

TITLE_PTS = {"world": 35, "continental": 30, "second": 25, "league": 25, "cup": 20, "state": 15, "super": 15,
             "intertoto": 13, "intertoto2": 2, "city": 10, "state2": 5}
TITLE_WORD = {"world": "world title", "continental": "continental cup", "second": "continental second cup",
              "league": "national league", "cup": "national cup", "state": "state championship",
              "super": "supercup", "intertoto": "Intertoto (overall winner)", "intertoto2": "Intertoto (one of its winners)", "city": "city cup", "state2": "state second division",
              "stage": "stage title"}
STAGE_PTS = {"tg": 5, "apertura": 5, "clausura": 5, "taca-rio": 4, "shield": 4, "premiers": 4, "intermedio": 3,
             "interior": 3, "inconfidencia": 3}
STAGE_DEFAULT = 3
BIG_CITY = {"X-CITY-RIO-DE-JANEIRO": 10, "X-CITY-BRASÍLIA": 10, "X-CITY-BUENOS-AIRES": 10, "X-CITY-LONDON": 10,
            "X-CITY-ASUNCIÓN": 10, "X-CITY-MONTEVIDEO": 10, "X-CITY-MADRID": 9}
CITY_OTHER, CITY_FINAL = 6, 4
SECOND = {"SUDAMERICANA", "EUROPA", "W-EUROPACUP"}
THIRD = {"CONFERENCE"}
CONTINENTAL_EXTRA = {"CONMEBOL", "UEFA", "CONCACAF", "AFC", "CAF", "OFC"}
ME = "me"
_CACHE = {}


# ------------------------------------------------------------------------------------------------ the rules
def division(cid: str) -> int:
    """1 for a first division: "BRA-A" -> 1, "BRA-C" -> 3, "ENG-2" -> 2."""
    tail = str(cid).split("#")[0].split("-")[-1]
    if tail.isdigit():
        return int(tail)
    if len(tail) == 1 and tail.isalpha():
        return ord(tail.upper()) - 64
    return 1


def _is_world(name: str) -> bool:
    n = (name or "").lower()
    return "intercontinental" in n or "club world cup" in n


def _is_super(name: str) -> bool:
    from .history import SUPER
    n = (name or "").lower()
    return any(x in n for x in SUPER)


def tier(comp) -> tuple[int, bool]:
    """(the points of a home win, whether it is a state championship) for a competition."""
    cid, kind = str(getattr(comp, "id", "")), getattr(comp, "kind", "")
    name, region = getattr(comp, "name", "") or "", getattr(comp, "country", "") or ""
    if kind == "state":
        return 1, True
    if kind == "continental" or _is_world(name) or (kind == "extra" and region in CONTINENTAL_EXTRA):
        return 4, False
    if kind in ("league", "playoff"):
        d = division(cid)
        return (3 if d == 1 else 2 if d == 2 else 1), False
    if kind == "cup":
        return 3, False
    return 1, False


def match_points(gf: int, ga: int, away: bool, win_pts: int) -> int:
    if gf > ga:
        return min(5, win_pts + (1 if away else 0))
    if gf == ga and away and win_pts >= 2:
        return 1
    return 0


def city_points(cid: str, comp=None) -> int:
    """A city cup: Rio de Janeiro, Brasília, Buenos Aires, London, Asunción and Montevideo 10, Madrid 9; the
    others 6, or 4 for one group then a final."""
    if cid in BIG_CITY:
        return BIG_CITY[cid]
    stages = getattr(comp, "stages", None) or []
    groups = getattr(stages[0], "groups", None) if stages else None
    rounds = getattr(stages[-1], "n_rounds", None) if len(stages) > 1 else None
    if groups is not None and len(groups) == 1 and rounds == 1:
        return CITY_FINAL
    return CITY_OTHER


def title_kind(cid: str, kind: str, name: str, region: str = "", comp=None) -> tuple | None:
    """(kind, points, a state title?) of a title, or None if it earns nothing."""
    cid = str(cid)
    base, _, stage = cid.partition("#")
    if cid.startswith("U20-") or kind == "national":
        return None
    if base == "X-INTERTOTO":                          # 11 winners: the overall one (the best placed) and the rest
        return ("intertoto", TITLE_PTS["intertoto"], False) if not stage else ("intertoto2", TITLE_PTS["intertoto2"], False)
    if stage:
        pts = STAGE_PTS.get(stage, STAGE_DEFAULT)
        if kind in ("league", "state") and division(base) >= 2:
            pts = max(STAGE_DEFAULT, pts - 1)
        return "stage", pts, kind == "state"
    if _is_world(name):
        return "world", TITLE_PTS["world"], False
    if kind in ("league", "pool"):
        return "league", TITLE_PTS["league"], False
    if kind == "state":
        return ("state", TITLE_PTS["state"], True) if division(cid) == 1 else ("state2", TITLE_PTS["state2"], True)
    if kind == "extra":
        if cid.startswith("X-CITY-"):
            return "city", city_points(cid, comp), False
        k = "second" if region in CONTINENTAL_EXTRA else "cup"
        return k, TITLE_PTS[k], False
    if _is_super(name):
        return "super", TITLE_PTS["super"], False
    if kind == "continental":
        k = "second" if cid in SECOND else "cup" if cid in THIRD else "continental"
        return k, TITLE_PTS[k], False
    if kind == "cup":
        return "cup", TITLE_PTS["cup"], False
    return None


# ------------------------------------------------------------------------------------------------ the count
def _user_spells(g) -> list:
    from . import history as H
    return [(s["from"][:10], (s.get("to") or "9999")[:10], s["club"]) for s in H._spells(g)]


def _seasons(g) -> list:
    """(year, comps, finished) of every archived season, then this one."""
    out = [(y, (g.archive.get(y) or {}).get("comps", {}), True) for y in sorted(getattr(g, "archive", {}) or {})]
    return out + [(g.year, g.comps, False)]


def _key(g) -> tuple:
    played = sum(1 for c in g.comps.values() for f in (getattr(c, "fixtures", None) or []) if f.played)
    return id(g), str(g.date), len(getattr(g, "history", []) or []), played, g.user


def compute(g) -> dict:
    k = _key(g)
    hit = _CACHE.get("k")
    if hit == k:
        return _CACHE["v"]
    v = _compute(g)
    _CACHE.clear()
    _CACHE.update(k=k, v=v)
    return v


def _compute(g) -> dict:
    M.ensure(g)
    mine = _user_spells(g)

    def who(club, day):
        for a, b, c in mine:
            if c == club and a <= day < b:
                return ME
        p = M.at(g, club, day)
        return p["id"] if p else None

    rows = {}

    def row(k):
        r = rows.get(k)
        if r is None:
            r = rows[k] = {"match": 0, "state": 0, "titles": [], "rec": [0, 0, 0]}
        return r

    pairs = {}
    y0 = g.year
    from .grudges import drama
    for y, comps, finished in _seasons(g):
        for cid, comp in comps.items():
            if str(cid).startswith("U20-"):
                continue
            win_pts, is_state = tier(comp)
            last_day = None
            for f in getattr(comp, "fixtures", None) or []:
                if not f.played or f.home_goals is None or not f.date:
                    continue
                day = f.date.isoformat()
                last_day = max(last_day or day, day)
                a, b = who(f.home, day), who(f.away, day)
                for m, gf, ga, away in ((a, f.home_goals, f.away_goals, False), (b, f.away_goals, f.home_goals, True)):
                    if not m:
                        continue
                    r = row(m)
                    pts = match_points(gf, ga, away, win_pts)
                    r["match"] += pts
                    if is_state:
                        r["state"] += pts
                    r["rec"][0 if gf > ga else 1 if gf == ga else 2] += 1
                if a and b and a != b and ME not in (a, b):
                    _pair(pairs, comp, f, a, b, y0, drama)
            if finished and getattr(comp, "kind", "") == "league":
                _race(g, pairs, comp, y, y0, who, last_day)
    for y, hy, comps in _title_years(g):
        names, kinds = hy.get("names", {}), hy.get("kinds", {})
        for cid, club in (hy.get("champions") or {}).items():
            comp = comps.get(cid.split("#")[0])
            region = getattr(comp, "country", "") if comp is not None else ""
            tk = title_kind(cid, kinds.get(cid, getattr(comp, "kind", "")), names.get(cid, ""), region, comp)
            if not tk or not club:
                continue
            tk, tpts, tstate = tk
            day = _last_day(comp) or f"{y}-12-15"
            m = who(club, day)
            if not m:
                continue
            r = row(m)
            from .web import trophies
            try:
                nm = trophies._strip_year(names.get(cid) or cid)
            except Exception:
                nm = names.get(cid) or cid
            r["titles"].append({"year": y, "comp": nm, "kind": tk, "pts": tpts, "state": tstate, "club": club})
    return {"rows": rows, "pairs": pairs}


def _title_years(g):
    """(year, {champions, names, kinds}, comps) of every finished season, then the titles decided this one."""
    from .season import all_titles, base_id
    arch = getattr(g, "archive", {}) or {}
    for hy in getattr(g, "history", []) or []:
        y = hy.get("year")
        yield y, hy, (arch.get(y) or {}).get("comps", {}) if y != g.year else g.comps
    if not any(h.get("year") == g.year for h in getattr(g, "history", []) or []):
        try:
            t = all_titles(g.comps)
        except Exception:
            traceback.print_exc()
            t = []
        yield g.year, {"champions": {k: w for k, _, w in t}, "names": {k: n for k, n, _ in t},
                       "kinds": {k: g.comps[base_id(k)].kind for k, _, _ in t}}, g.comps


def _last_day(comp):
    days = [f.date for f in (getattr(comp, "fixtures", None) or []) if f.played and f.date]
    return max(days).isoformat() if days else None


def _pair(pairs, comp, f, a, b, y0, drama):
    k = (a, b) if a < b else (b, a)
    p = pairs.get(k)
    if p is None:
        p = pairs[k] = {"heat": 0.0, "n": 0, "w": [0, 0], "finals": 0, "races": 0, "last": None, "clubs": [None, None]}
    lab, kind = M._label(comp, f)
    w = M.W_FINAL if kind == "final" else M.W_TIE if kind == "tie" else M.W_MEET
    d = drama(f)
    if d:
        w += min(M.DRAMA_MAX, sum(M.W_DRAMA.get(x[0], 0.0) for x in d))
    p["heat"] += w * M.COOL ** max(0, y0 - f.date.year)
    p["n"] += 1
    p["finals"] += kind == "final"
    ha, hb = (f.home_goals, f.away_goals) if k[0] == a else (f.away_goals, f.home_goals)
    pens = getattr(f, "pens", None)
    if pens and ha == hb:
        pa, pb = pens if k[0] == a else (pens[1], pens[0])
        ha, hb = (1, 0) if pa > pb else (0, 1)
    if ha > hb:
        p["w"][0] += 1
    elif hb > ha:
        p["w"][1] += 1
    p["clubs"] = [f.home, f.away] if k[0] == a else [f.away, f.home]
    p["last"] = f.date.isoformat()


def _race(g, pairs, comp, y, y0, who, last_day):
    try:
        tabs = comp.tables()
    except Exception:
        return
    if len(tabs) != 1 or len(tabs[0]) < 2 or not last_day:
        return
    one, two = tabs[0][:2]
    if abs(one.pts - two.pts) > 3:
        return
    a, b = who(one.club, last_day), who(two.club, last_day)
    if a and b and a != b and ME not in (a, b):
        k = (a, b) if a < b else (b, a)
        p = pairs.setdefault(k, {"heat": 0.0, "n": 0, "w": [0, 0], "finals": 0, "races": 0, "last": None,
                                 "clubs": [None, None]})
        p["heat"] += M.W_RACE * M.COOL ** max(0, y0 - y)
        p["races"] += 1


# ------------------------------------------------------------------------------------------------ pages
def _person(g, k):
    """(name, nat, club id, country, retired) of a ranking key."""
    if k == ME:
        from . import story
        c = g.w.clubs.get(g.user) if g.user else None
        nat = None
        try:
            from . import jobs
            nat = jobs.career(g).get("nat")
        except Exception:
            pass
        return story.manager_name(g), nat, g.user, (c.country if c else None), None
    p = M.state(g)["people"].get(k)
    if not p:
        return None
    club = p["club"] or (p["career"][-1]["club"] if p["career"] else None)
    c = g.w.clubs.get(club) if club else None
    return p["name"], p.get("nat"), p["club"], (c.country if c else None), p.get("retired")


def ranking_json(g, country: str | None = None) -> dict:
    """The ranking of one country's managers (by the country of their club; out of work, their last one), or the
    world ranking (country "world": without the state championships)."""
    d = compute(g)
    world = country in (None, "", "world")
    out, countries = [], {}
    for k, r in d["rows"].items():
        who = _person(g, k)
        if not who:
            continue
        name, nat, club, ctry, retired = who
        if retired:
            continue
        if ctry:
            countries[ctry] = countries.get(ctry, 0) + 1
        if not world and ctry != country:
            continue
        titles = [t for t in r["titles"] if not (world and t.get("state"))]
        tpts = sum(t["pts"] for t in titles)
        mpts = r["match"] - (r["state"] if world else 0)
        if not (tpts or mpts):
            continue
        c = g.w.clubs.get(club) if club else None
        out.append({"id": k if k != ME else None, "me": k == ME, "name": name, "nat": nat, "club": club,
                    "club_name": c.name if c else None, "pts": tpts + mpts, "match": mpts, "title_pts": tpts,
                    "titles": len(titles), "rec": r["rec"],
                    "list": sorted(titles, key=lambda t: (-t["year"], -t["pts"]))})
    out.sort(key=lambda x: (-x["pts"], -x["titles"], x["name"]))
    for i, x in enumerate(out):
        x["rank"] = i + 1
    mine = g.w.clubs.get(g.user) if g.user else None
    clubs = {x["club"] for x in out}
    for x in out:
        x["list"] = [dict(t, club_name=g.w.clubs[t["club"]].name if t["club"] in g.w.clubs else "") for t in x["list"]]
    return {"country": "world" if world else country, "mine": mine.country if mine else None,
            "countries": sorted(countries, key=lambda c: (-countries[c], c)), "rows": out[:300],
            "total": len(out), "me": next((x for x in out if x["me"]), None),
            "points": {"titles": TITLE_PTS, "stage": STAGE_PTS, "words": TITLE_WORD}}


def rivalries_json(g, country: str | None = None, n: int = 150) -> dict:
    """Every managerial rivalry (rating 4 or more, three meetings or more), the user's included."""
    d = compute(g)
    people = M.state(g)["people"]
    out = []
    for (a, b), p in d["pairs"].items():
        if p["n"] < 3:
            continue
        r = round(10 * (1 - math.exp(-p["heat"] / 5)), 1)
        if r < M.RIVAL:
            continue
        out.append((r, a, b, p))
    for mid, r in M.rivals(g, 10 ** 6):                       # the user's, as fm/managers.py tells them
        rec = M.record(g, mid)
        if r >= M.RIVAL and rec["played"] >= 3:
            out.append((r, ME, mid, {"n": rec["played"], "w": [rec["won"], rec["lost"]], "finals": rec["finals"],
                                     "races": rec["races"], "last": rec["last"][0] if rec["last"] else None}))
    rows, countries = [], {}
    for r, a, b, p in sorted(out, key=lambda x: -x[0]):
        sides = []
        for k in (a, b):
            who = _person(g, k)
            if not who:
                break
            name, nat, club, ctry, retired = who
            c = g.w.clubs.get(club) if club else None
            sides.append({"id": None if k == ME else k, "me": k == ME, "name": name, "nat": nat,
                          "club": club, "club_name": c.name if c else None, "country": ctry, "retired": retired})
        if len(sides) < 2:
            continue
        cs = {s["country"] for s in sides if s["country"]}
        for c in cs:
            countries[c] = countries.get(c, 0) + 1
        if country and country != "world" and country not in cs:
            continue
        rows.append({"a": sides[0], "b": sides[1], "rating": r, "played": p["n"], "won": p["w"][0],
                     "lost": p["w"][1], "drawn": p["n"] - p["w"][0] - p["w"][1], "finals": p["finals"],
                     "races": p["races"], "last": p["last"]})
    mine = g.w.clubs.get(g.user) if g.user else None
    return {"country": country or "world", "mine": mine.country if mine else None,
            "countries": sorted(countries, key=lambda c: (-countries[c], c)), "rows": rows[:n], "total": len(rows)}
