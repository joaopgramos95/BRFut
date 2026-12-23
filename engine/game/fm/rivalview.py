"""The Rivalries tab (Around the world): any two clubs, face to face.

For a pair of clubs it gives
  * the rivalry, if there is one (fm/rivalry.py, data/rivalries.txt): its strength nowadays (0-10), how it feels,
    the derby's name, and a short paragraph on its story from data/rivalry-summaries.txt;
  * the highlights of the rivalry in this save, from every first-team competitive match between them (this season's
    competitions and every archived season): the record, goals, the biggest win of each side, the highest-scoring
    meeting, the finals and other knockout ties, the league seasons in which both played (who finished above), the
    leading scorers in the fixture, the last meetings;
  * each club's own strongest rivals, to jump to.

data/rivalry-summaries.txt has the format of data/rivalries.txt: "## Country" sections (the clubs are named as the
game names them, resolved within the country) and "## International" with "Country: Club" on each side, then
    Club A | Club B | the paragraph (one line)
Lines starting "# " are comments. A pair is found either way round.
"""
from __future__ import annotations

from pathlib import Path

from . import rivalry
from .competition import KnockoutStage, RoundRobinStage

SUMMARIES = Path(__file__).resolve().parents[2] / "data" / "rivalry-summaries.txt"
_SUM: dict = {}
LANGS = ("pt", "es")         # rivalry-summaries.pt.txt, .es.txt: the same paragraphs in Portuguese and Spanish
LAST_MEETINGS = 8


def _parse_summaries(text: str) -> list:
    out, country = [], None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("# "):
            continue
        if line.startswith("## "):
            country = line[3:].strip()
            continue
        parts = [p.strip() for p in line.split("|", 2)]
        if len(parts) < 3 or not parts[2]:
            continue
        a, b = parts[0], parts[1]
        if country == "International":
            if ":" not in a or ":" not in b:
                continue
            ca, a = [x.strip() for x in a.split(":", 1)]
            cb, b = [x.strip() for x in b.split(":", 1)]
        else:
            ca = cb = country
        out.append((ca, a, cb, b, parts[2]))
    return out


def summaries(world, lang: str = "") -> dict:
    """{(club id, club id): paragraph}, both ways; re-read when the file changes."""
    file = SUMMARIES.with_suffix(f".{lang}.txt") if lang else SUMMARIES
    try:
        mtime = file.stat().st_mtime
    except OSError:
        return {}
    key = (id(world), mtime)
    cache = _SUM.setdefault(lang, {})
    if cache.get("key") != key:
        idx = rivalry._index(world)
        table = {}
        for ca, a, cb, b, text in _parse_summaries(file.read_text(encoding="utf-8")):
            ia = idx.get(ca, {}).get(rivalry._norm(a))
            ib = idx.get(cb, {}).get(rivalry._norm(b))
            if ia and ib:
                table[(ia, ib)] = table[(ib, ia)] = text
        cache["key"], cache["table"] = key, table
    return cache["table"]


def _seasons(g):
    """(year, {comp id: competition}) for every archived season and the current one."""
    arc = getattr(g, "archive", {}) or {}
    for y in sorted(arc):
        if y != g.year:
            yield y, arc[y]["comps"]
    yield g.year, g.comps


def _label(comp, f) -> tuple[str, str]:
    """(stage name, round label) of a fixture."""
    try:
        st = comp.stage_for(f)
    except Exception:
        return "", ""
    if isinstance(st, KnockoutStage):
        from .history import round_label
        return st.name, round_label(st, f.round)
    return ("" if len(comp.stages) == 1 else getattr(st, "name", "")), ""


def meetings(g, a: str, b: str) -> list:
    """Every played first-team competitive match between a and b: (year, comp, fixture), oldest first."""
    out = []
    for y, comps in _seasons(g):
        for comp in comps.values():
            if a not in comp.clubs or b not in comp.clubs:
                continue
            for f in comp.fixtures:
                if f.played and {f.home, f.away} == {a, b} and f.home_goals is not None:
                    out.append((y, comp, f))
    out.sort(key=lambda t: t[2].date)
    return out


def _ties(g, a, b, ms) -> list:
    """The knockout ties between them: the decisive leg decides who went through."""
    out = []
    for y, comp, f in ms:
        stage, rnd = _label(comp, f)
        if not rnd or not f.decisive:
            continue
        st = comp.stage_for(f)
        legs = [x for x in st.fixtures if x.round == f.round and {x.home, x.away} == {a, b} and x.played]
        ga = sum((x.home_goals if x.home == a else x.away_goals) or 0 for x in legs)
        gb = sum((x.away_goals if x.home == a else x.home_goals) or 0 for x in legs)
        if f.pens:
            pa, pb = (f.pens if f.home == a else (f.pens[1], f.pens[0]))
            winner = a if pa > pb else b
        else:
            winner = a if ga > gb else b if gb > ga else None
        out.append({"year": y, "comp": comp.name, "round": rnd, "agg": [ga, gb], "legs": len(legs),
                    "pens": list(f.pens if f.home == a else (f.pens[1], f.pens[0])) if f.pens else None,
                    "winner": winner, "final": rnd == "Final"})
    return out


def _league_duels(g, a, b) -> list:
    """The league seasons both played: positions."""
    out = []
    for y, comps in _seasons(g):
        for comp in comps.values():
            if comp.kind != "league" or a not in comp.clubs or b not in comp.clubs:
                continue
            if not any(isinstance(s, RoundRobinStage) for s in comp.stages):
                continue
            if not any(f.played for f in comp.fixtures):
                continue
            try:
                r = comp.ranking()
            except Exception:
                continue
            if a in r and b in r:
                out.append({"year": y, "comp": comp.name, "pos": [r.index(a) + 1, r.index(b) + 1],
                            "done": all(f.played for f in comp.fixtures)})
    return out


def rivalry_json(server, a: str, b: str = None) -> dict:
    g = server.g()
    w = g.w

    def rivals(c):
        out = []
        for o, r, n in rivalry.rivals_of(w, c)[:8]:
            r = rivalry.rating(w, c, o)         # with what the save added (fm/grudges.py)
            out.append({"club": server.club_json(o), "rating": round(r, 1), "name": n, "feel": rivalry.describe(r)})
        return sorted(out, key=lambda x: -x["rating"])
    from . import grudges
    grudges.ensure(g)                           # a save just loaded: count the archive before showing it

    def born(club=None, n=8):                   # rivalries born in the save (fm/grudges.py)
        return [{"a": server.club_json(x["a"]), "b": server.club_json(x["b"]), "rating": x["rating"],
                 "summary": x["summary"], "last": x["last"]} for x in grudges.top(g, n, club, new_only=True)]
    if not b or b == a:                         # one club: its rivals, to pick from
        return {"a": server.club_json(a), "rivals": [rivals(a), []], "born": born(a), "born_world": born(None, 12)}
    d = rivalry.derby(w, a, b)
    grudge = grudges.pair(g, a, b)
    now = rivalry.rating(w, a, b)
    if d:
        d = dict(d, rating=now)                 # derby() already gives the rating now and the hand-made "base"
    elif grudge:
        d = {"rating": now, "name": None, "base": 0.0}
    ms = meetings(g, a, b)
    rec = {"played": len(ms), "won": [0, 0], "drawn": 0, "goals": [0, 0]}
    best = [None, None]
    top = None
    scorers: dict = {}
    for y, comp, f in ms:
        ga, gb = (f.home_goals, f.away_goals) if f.home == a else (f.away_goals, f.home_goals)
        rec["goals"][0] += ga
        rec["goals"][1] += gb
        if ga > gb:
            rec["won"][0] += 1
        elif gb > ga:
            rec["won"][1] += 1
        else:
            rec["drawn"] += 1
        for i, (x, yy) in enumerate(((ga, gb), (gb, ga))):
            if x > yy and (best[i] is None or (x - yy, x) > (best[i][0] - best[i][1], best[i][0])):
                best[i] = (x, yy, y, comp, f)
        if top is None or ga + gb > top[0]:
            top = (ga + gb, y, comp, f)
        for e in f.events or ():
            if len(e) >= 4 and e[2] == "goal" and e[1] in (a, b) and (len(e) < 6 or e[5] != "OG"):
                k = (e[3], e[1])
                scorers[k] = scorers.get(k, 0) + 1

    def fx(y, comp, f):
        j = server.fixture_json(f, comp.name)
        stage, rnd = _label(comp, f)
        j["year"], j["round"] = y, rnd or stage
        return j

    duels = _league_duels(g, a, b)
    done = [x for x in duels if x["done"]]
    return {
        "a": server.club_json(a), "b": server.club_json(b),
        "rivalry": dict(d, feel=rivalry.describe(d["rating"])) if d else None,
        "summary": summaries(w).get((a, b)),
        "summary_by": {l: t for l in LANGS if (t := summaries(w, l).get((a, b)))},
        "born": grudge,
        "same_country": w.clubs[a].country == w.clubs[b].country,
        "record": rec,
        "biggest": [{"score": [x[0], x[1]], "year": x[2], "match": fx(x[2], x[3], x[4])} if x else None for x in best],
        "highest": ({"goals": top[0], "match": fx(top[1], top[2], top[3])}
                    if top and top[0] >= 5 and all(x is None or x[4] is not top[3] for x in best) else None),
        "ties": _ties(g, a, b, ms),
        "leagues": duels,
        "above": [sum(1 for x in done if x["pos"][0] < x["pos"][1]), sum(1 for x in done if x["pos"][1] < x["pos"][0])],
        "scorers": [{"name": n, "club": c, "goals": k} for (n, c), k in
                    sorted(scorers.items(), key=lambda kv: -kv[1])[:6]],
        "last": [fx(*t) for t in reversed(ms[-LAST_MEETINGS:])],
        "first": fx(*ms[0]) if ms else None,
        "rivals": [rivals(a), rivals(b)],
        "since": min((y for y, _ in _seasons(g)), default=g.year),
    }
