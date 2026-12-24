"""The other managers: a real manager at every AI club, who is sacked, retires and moves between jobs, and the
user's head-to-head with each of them (managerial rivalries).

Where they come from (data/managers.json, scripts/managers.py): the clubs' managers of 2026 (ogol, Sofascore,
Flashscore), with their assistants and the coaches of clubs outside the game as the pool of managers out of work.
As the years pass, retired players of the save (real ones only) take up coaching: a club looking for a manager
may appoint one, above all one who played for it.

g.mgr = {
  people  {mid: {id, name, nat, born, rep, src, club, since, rec [w, d, l], career [...], titles [...], retired,
                 pid (the player he was)}}
  at      {club: mid}                       the manager in charge of each AI club
  spells  {club: [[from, to, mid], ...]}    who was in charge when (to None while in charge)
  h2h     {mid: {meet: [[day, comp, label, gf, ga, my club, his club, kind]], races: [[year, comp, mine, his, gap]]}}
  posted  {key: day}                        notes already sent
}

The job market (fm/jobs.py) drives the moves: a vacancy that opens takes the manager away (vacate), one that is
filled appoints a new one (appoint). A club that hires a manager in work leaves its own job open behind him.
At each season's end: titles, standing (rep) from results against what was expected, retirements.

A managerial rivalry is the heat of the meetings with the user: every meeting counts, a knockout tie more, a
final most, a title race decided by three points or fewer too; results count as well (a thrashing, a late winner,
a comeback, a shoot-out: fm/grudges.drama, at most 0.7 more for one meeting); it cools by a fifth each year
(rating 0-10).

An existing save is given its history once (replay): the managers of 2026 at their clubs, then season by season
the sackings, departures and retirements the archive suggests (bad seasons, relegations; the user's arrivals and
departures), with every archived result counted for the manager in charge that day.
"""
from __future__ import annotations

import json
import math
import random
import traceback
import unicodedata
from datetime import date, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data" / "managers.json"
DATA_YEAR = 2026
RETIRE_AGE = (66, 74)            # retirement becomes likely from the first, certain at the second
MIN_AGE, MAX_NEW_AGE = 34, 64     # a retired player may start coaching between these ages
LANGUAGE = {}
for _c in ("Argentina", "Uruguay", "Paraguay", "Chile", "Colombia", "Peru", "Ecuador", "Bolivia", "Venezuela",
           "Mexico", "Spain", "Costa Rica", "Honduras", "Panama", "Guatemala", "El Salvador"):
    LANGUAGE[_c] = "es"
for _c in ("Brazil", "Portugal"):
    LANGUAGE[_c] = "pt"
for _c in ("England", "Scotland", "Wales", "Ireland", "Northern Ireland", "USA", "Australia", "Canada"):
    LANGUAGE[_c] = "en"
W_MEET, W_TIE, W_FINAL, W_RACE = 0.35, 0.9, 2.6, 2.0
W_DRAMA = {"rout": 0.35, "late": 0.4, "comeback": 0.5, "pens": 0.3}
DRAMA_MAX = 0.7
COOL = 0.8
ME = "me"                        # the user, in the pages (as in fm/mgrrank.py)
RIVAL = 4.0                      # a rating from which the meetings are told as a rivalry


def _d(s) -> date:
    return s if isinstance(s, date) else date.fromisoformat(str(s)[:10])


def state(g) -> dict:
    m = getattr(g, "mgr", None)
    if m is None:
        m = g.mgr = {"people": {}, "at": {}, "spells": {}, "h2h": {}, "posted": {}, "next": 1}
    return m


def ready(g) -> bool:
    return bool(getattr(g, "mgr", None) and g.mgr.get("people"))


def ensure(g):
    """Managers for a save that has none yet (a new game, or one from before managers existed)."""
    if ready(g):
        if g.mgr.get("v", 1) < 2:
            _add_drama(g)
        if g.mgr.get("v", 1) < 3:              # 3: managers choose how their teams play (fm/coaching.py)
            from . import coaching
            coaching.settle(g)
            g.mgr["v"] = 3
        return
    try:
        build(g)
    except Exception:
        traceback.print_exc()


# ------------------------------------------------------------------------------------------------ people
def _norm(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().strip()


def _new(g, name, nat, born, rep, src, pid=None) -> dict:
    m = state(g)
    mid = f"M{m['next']}"
    m["next"] += 1
    p = {"id": mid, "name": name, "nat": nat, "born": born, "rep": round(rep, 1), "src": src, "club": None,
         "since": None, "rec": [0, 0, 0], "career": [], "titles": [], "retired": None}
    if pid:
        p["pid"] = pid
    m["people"][mid] = p
    return p


def age(g, p, year=None) -> int | None:
    return (year or g.year) - p["born"] if p.get("born") else None


def at(g, club: str, day=None):
    """The manager of an AI club, today or on a given day (None for the user's clubs and vacancies)."""
    m = state(g)
    if day is None:
        mid = m["at"].get(club)
        return m["people"].get(mid) if mid else None
    s = str(day)[:10]
    for f, t, mid in reversed(m["spells"].get(club, [])):
        if f <= s and (t is None or s < t):
            return m["people"].get(mid)
    return None


def _take(g, p, club: str, day: date):
    m = state(g)
    old = m["at"].get(club)
    if old:
        _leave(g, club, day, "replaced")
    p["club"], p["since"], p["rec"] = club, day.isoformat(), [0, 0, 0]
    m["at"][club] = p["id"]
    m["spells"].setdefault(club, []).append([day.isoformat(), None, p["id"]])


def _leave(g, club: str, day: date, reason: str):
    m = state(g)
    mid = m["at"].pop(club, None)
    if not mid:
        return None
    p = m["people"][mid]
    c = g.w.clubs.get(club)
    p["career"].append({"club": club, "name": c.name if c else club, "from": p["since"], "to": day.isoformat(),
                        "reason": reason, "rec": list(p["rec"])})
    p["club"], p["since"], p["rec"] = None, None, [0, 0, 0]
    for s in reversed(m["spells"].get(club, [])):
        if s[2] == mid and s[1] is None:
            s[1] = day.isoformat()
            break
    if reason == "sacked":
        p["rep"] = round(max(25.0, p["rep"] - 2.5), 1)
    return p


# ------------------------------------------------------------------------------------------------ the first managers
def build(g):
    """The managers of 2026 at their clubs; for a save already under way, its history replayed (see replay)."""
    m = state(g)
    data = json.loads(DATA.read_text()) if DATA.exists() else {"clubs": {}, "pool": []}
    from . import women
    if women.women(g):
        data = {"clubs": women.managers(), "pool": data.get("pool", [])}
    elif any(getattr(c, "women", False) for c in g.w.clubs.values()):
        data = dict(data, clubs={**data["clubs"], **women.managers()})
    years = sorted(y for y in getattr(g, "archive", {}) if y < g.year)
    first = date(years[0], 1, 1) if years else g.date
    rng = random.Random(f"managers|{first}")
    taken = set()
    for cid, c in g.w.clubs.items():
        if cid.startswith("NAT:"):
            continue
        d = data["clubs"].get(cid)
        if not d or _norm(d["name"]) in taken:
            continue
        taken.add(_norm(d["name"]))
        rep = c.reputation - 2 + rng.uniform(-3, 3)
        born = DATA_YEAR - d["age"] if d.get("age") else DATA_YEAR - rng.randint(42, 58)
        p = _new(g, d["name"], d.get("nat") or c.country, born, rep, d.get("src", "data"))
        _take(g, p, cid, first)
    for d in data.get("pool", []):
        if _norm(d["name"]) in taken or not d.get("name"):
            continue
        taken.add(_norm(d["name"]))
        rep = (45 if "assistant" in d.get("src", "") else 52) + rng.uniform(-6, 6)
        born = DATA_YEAR - d["age"] if d.get("age") else DATA_YEAR - rng.randint(38, 55)
        _new(g, d["name"], d.get("nat"), born, rep, d.get("src", "pool"))
    if years:
        replay(g, years, rng)
    else:
        if g.user and g.user in m["at"]:
            _leave(g, g.user, g.date, "replaced")          # the user takes his job
        for cid, c in g.w.clubs.items():
            if not cid.startswith("NAT:") and cid != g.user and cid not in m["at"]:
                appoint(g, cid, g.date, rng, quiet=True)
    m["built"] = g.date.isoformat()
    m["v"] = 3
    from . import coaching
    coaching.settle(g)
    for a in ("_mgr_retired", "_mgr_used", "_mgr_vacated"):
        if hasattr(g, a):
            delattr(g, a)


# ------------------------------------------------------------------------------------------------ appointments
def _retired_players(g, year: int) -> list:
    """Retired players who could be coaching in a given year: (player, age that year), the best first."""
    cache = getattr(g, "_mgr_retired", None)
    if cache and len(cache) == 3 and cache[0] == year:     # (an older save may hold a 2-tuple: rebuild it)
        return cache[1]
    used = {p.get("pid") for p in state(g)["people"].values()}
    out = []
    for pl in g.w.players.values():
        if not pl.retired or pl.id in used or pl.id.startswith("Y") or not pl.age:
            continue
        a = pl.age - (g.year - year)
        last = max((r["year"] for r in pl.record or []), default=None)
        if a < MIN_AGE or a > MAX_NEW_AGE or (last is not None and last > year - 2) or (last is None and a < 38):
            continue
        out.append((pl, a))
    out.sort(key=lambda x: -x[0].rating)
    rows = [(pl, a, 30 + 0.33 * pl.rating) for pl, a in out[:3000]]
    by_club = {}
    for row in rows:
        for c in {row[0].youth_club} | {r.get("club") for r in row[0].record or []}:
            if c:
                by_club.setdefault(c, []).append(row)
    g._mgr_retired = (year, rows, by_club)
    return rows


_CONT = {}


def _continent(country) -> str:
    k = country or ""
    if k not in _CONT:
        from .story import continent
        _CONT[k] = continent(k)
    return _CONT[k]


def _played_for(pl, club: str) -> bool:
    return pl.youth_club == club or any(r.get("club") == club for r in pl.record or [])


def appoint(g, club: str, day: date, rng=None, quiet: bool = False):
    """A club without a manager appoints one: out of work, a retired player starting out, or (one time in three)
    someone in work at a smaller club, whose own job then falls vacant."""
    rng = rng or g.rng
    m = state(g)
    c = g.w.clubs.get(club)
    if c is None or club == g.user or club in m["at"]:
        return None
    want = c.reputation - 2
    lang = LANGUAGE.get(c.country)
    cont = _continent(c.country)
    y = day.year
    lo, hi = want - 16, want + 12

    def fit(p_rep, nat):
        s = -abs(p_rep - want) * (1.0 if p_rep >= want - 8 else 1.6)
        if nat == c.country:
            s += 7
        elif lang and LANGUAGE.get(nat) == lang:
            s += 3
        elif _continent(nat) != cont:
            s -= 5
        return s + rng.uniform(0, 5)
    best, kind = None, None
    for p in m["people"].values():
        if p["retired"] or p["club"] or not lo <= p["rep"] <= hi or (p.get("born") and y - p["born"] >= RETIRE_AGE[1]):
            continue
        if any(x["club"] == club and x["reason"] == "sacked" and y - int(x["to"][:4]) < 4 for x in p["career"][-3:]):
            continue
        s = fit(p["rep"], p.get("nat"))
        if best is None or s > best[0]:
            best, kind = (s, p), "free"
    if rng.random() < 0.33:
        for oc, mid in m["at"].items():
            p = m["people"][mid]
            o = g.w.clubs.get(oc)
            if o is None or o.reputation > c.reputation - 4 or not want - 6 <= p["rep"] <= hi:
                continue
            s = fit(p["rep"], p.get("nat")) + 2
            if best is None or s > best[0]:
                best, kind = (s, p), "poached"
    rows = _retired_players(g, y)
    own = [r for r in g._mgr_retired[2].get(club, [])]
    window = [r for r in rows if lo <= r[2] <= hi]
    some = rng.sample(window, min(len(window), 80))
    seen = set(getattr(g, "_mgr_used", ()))
    for pl, a, rep in own + some:
        if pl.id in seen:
            continue
        seen.add(pl.id)
        mine = _played_for(pl, club)
        s = fit(rep + (4 if mine else 0), pl.nationality) + (8 if mine else 0) - 2
        if best is None or s > best[0]:
            best, kind = (s, pl), "player"
    if best is None:
        return None
    pick = best[1]
    if kind == "player":
        pl = pick
        pick = _new(g, pl.name, pl.nationality, y - (pl.age - (g.year - y)), 30 + 0.33 * pl.rating
                    + (4 if _played_for(pl, club) else 0), "former player", pid=pl.id)
        g._mgr_used = getattr(g, "_mgr_used", set()) | {pl.id}
    elif kind == "poached":
        old = pick["club"]
        _leave(g, old, day, "left for " + c.name)
        if quiet:
            g._mgr_vacated = getattr(g, "_mgr_vacated", []) + [old]
        else:
            from . import jobs
            jobs._open(g, old, "manager left")
    _take(g, pick, club, day)
    from . import coaching
    coaching.appointed(g, club, quiet=quiet)
    if not quiet:
        _told_appointed(g, pick, club, kind)
    return pick


def vacate(g, club: str, reason: str, day=None):
    """A club's job falls vacant (fm/jobs.py): its manager goes."""
    if not ready(g):
        return None
    p = _leave(g, club, day or g.date, {"manager left": "left", "manager resigned": "resigned"}.get(reason, reason))
    if p is not None and getattr(g, "date", None) and day is None:
        _told_left(g, p, club, reason)
    return p


def user_takes(g, club: str):
    """The user is appointed: whoever was in charge goes."""
    if ready(g):
        vacate(g, club, "replaced")


# ------------------------------------------------------------------------------------------------ results
def on_match(g, comp, f):
    """Every result counts for the managers in charge; the user's meetings with them are kept."""
    if not ready(g) or f.home_goals is None:
        return
    try:
        _count(g, comp, f, f.home, f.away, f.home_goals, f.away_goals, at(g, f.home), at(g, f.away))
        if g.user in (f.home, f.away):
            mine = f.home == g.user
            opp = f.away if mine else f.home
            p = at(g, opp)
            if p:
                gf, ga = (f.home_goals, f.away_goals) if mine else (f.away_goals, f.home_goals)
                _meet(g, p, comp, f, g.user, opp, gf, ga)
    except Exception:
        traceback.print_exc()


def _count(g, comp, f, home, away, hg, ag, ph, pa):
    for p, gf, ga in ((ph, hg, ag), (pa, ag, hg)):
        if p:
            p["rec"][0 if gf > ga else 1 if gf == ga else 2] += 1


def _label(comp, f) -> tuple[str, str]:
    """(round label, kind): kind "final", "tie" (a decisive knockout match) or ""."""
    from .competition import KnockoutStage
    try:
        st = comp.stage_for(f)
    except Exception:
        return "", ""
    if isinstance(st, KnockoutStage):
        from . import history as H
        lab = H.round_label(st, f.round)
        if lab == "Final":
            return lab, "final"
        return lab, "tie" if f.decisive else "leg"
    return "", ""


def _meet(g, p, comp, f, mine, his, gf, ga):
    h = state(g)["h2h"].setdefault(p["id"], {"meet": [], "races": []})
    lab, kind = _label(comp, f)
    name = getattr(comp, "name", "") or ""
    from .grudges import drama
    h["meet"].append([f.date.isoformat(), name, lab, gf, ga, mine, his, kind,
                      list(f.pens) if getattr(f, "pens", None) else None, [d[0] for d in drama(f)]])


# ------------------------------------------------------------------------------------------------ the season's end
def season_end(g):
    """Titles, standing, retirements (called once the season's history is written)."""
    if not ready(g):
        return
    try:
        _season_end(g, g.year, g.comps, g.date, g.rng, live=True)
        from . import coaching
        coaching.new_season(g)
    except Exception:
        traceback.print_exc()


def _season_end(g, year, comps, day, rng, live=False):
    m = state(g)
    hy = next((h for h in getattr(g, "history", []) or [] if h.get("year") == year), None)
    from .web import trophies
    if hy:
        for cid, club in (hy.get("champions") or {}).items():
            p = at(g, club, day.isoformat()) if not live else at(g, club)
            if p and club != g.user:
                name = trophies._strip_year(trophies.comp_name(g, cid, hy))
                p["titles"].append({"year": year, "comp": name, "club": club})
                c = g.w.clubs.get(club)
                level = max(0.15, min(1.0, ((c.reputation if c else 60) - 50) / 35))
                p["rep"] = round(min(97.0, p["rep"] + level * {"league": 3.0, "continental": 4.0}.get(
                    (hy.get("kinds") or {}).get(cid), 1.0)), 1)
    from . import confidence
    for cid, comp in comps.items():
        if getattr(comp, "kind", "") not in ("league",):
            continue
        try:
            rank = comp.ranking()
        except Exception:
            continue
        n = len(rank)
        for i, club in enumerate(rank):
            p = at(g, club)
            if not p:
                continue
            try:
                exp = confidence.expected_rank(g, comp, club)
            except Exception:
                exp = n / 2
            p["rep"] = round(max(25.0, min(97.0, p["rep"] + max(-3.0, min(3.0, (exp - (i + 1)) / n * 10)))), 1)
            c = g.w.clubs.get(club)
            if c:
                p["rep"] = round(min(0.85 * p["rep"] + 0.15 * c.reputation, c.reputation + 6), 1)
    for p in m["people"].values():
        if p["retired"] or not p.get("born"):
            continue
        a = year - p["born"]
        if a >= RETIRE_AGE[1] or (a >= RETIRE_AGE[0] and rng.random() < 0.18) or \
                (not p["club"] and a >= 58 and rng.random() < 0.08):
            club = p["club"]
            if club:
                _leave(g, club, day, "retired")
                if live:
                    from . import jobs
                    jobs._open(g, club, "manager retired")
            p["retired"] = year
    if live:
        _races(g, year, comps)


def _races(g, year, comps):
    """A title race with a manager: the user and he in the top two, three points or fewer apart."""
    if not g.user:
        return
    for cid, comp in comps.items():
        if getattr(comp, "kind", "") != "league" or g.user not in comp.clubs:
            continue
        try:
            rows = comp.tables()[0] if len(comp.tables()) == 1 else None
        except Exception:
            rows = None
        if not rows:
            continue
        top = rows[:2]
        if g.user not in (r.club for r in top):
            continue
        other = next(r for r in top if r.club != g.user)
        me = next(r for r in top if r.club == g.user)
        p = at(g, other.club)
        if p and abs(me.pts - other.pts) <= 3:
            h = state(g)["h2h"].setdefault(p["id"], {"meet": [], "races": []})
            h["races"].append([year, comp.name, 1 if me.pts >= other.pts else 2, 1 if other.pts > me.pts else 2,
                               abs(me.pts - other.pts)])


# ------------------------------------------------------------------------------------------------ replay (old saves)
def replay(g, years, rng):
    """Season by season since the first archived one: who would have been sacked, who left, who retired, from the
    archive's tables; the user's own arrivals and departures; every archived result for the man in charge."""
    from . import history as H
    from datetime import date as D
    m = state(g)
    spells = sorted(H._spells(g), key=lambda s: s["from"])
    events = []                                    # (day, order, kind, club)
    for s in spells:
        events.append((_d(s["from"]), 0, "user_in", s["club"]))
        if s.get("to"):
            events.append((_d(s["to"]), 1, "user_out", s["club"]))
    for y in years:
        comps = (g.archive.get(y) or {}).get("comps", {})
        for cid, comp in comps.items():
            if getattr(comp, "kind", "") not in ("league", "state"):
                continue
            try:
                rank = comp.ranking()
            except Exception:
                continue
            n = max(1, len(rank))
            days = sorted(f.date for f in comp.fixtures if f.date)
            if not days:
                continue
            mid_from, mid_to = days[len(days) // 5], days[(4 * len(days)) // 5]
            for i, club in enumerate(rank):
                c = g.w.clubs.get(club)
                if c is None:
                    continue
                # where the club "should" have finished: its rank by reputation within the table
                exp = 1 + sum(1 for o in rank if g.w.clubs.get(o) and g.w.clubs[o].reputation > c.reputation)
                under = (i + 1 - exp) / n
                if rng.random() < 0.04 + 0.45 * max(0.0, under - 0.12):
                    span = max(1, (mid_to - mid_from).days)
                    events.append((mid_from + timedelta(rng.randint(0, span)), 2, "sack", club))
                elif rng.random() < 0.09 + (0.25 if i >= n - 3 and comp.kind == "league" else 0.0):
                    events.append((D(y, 12, rng.randint(8, 28)), 2, "left", club))
        events.append((D(y, 12, 30), 3, "season_end", y))
    events.sort(key=lambda e: (e[0], e[1]))
    pending = []                                   # (day, club): vacancies to fill
    user_at = None
    if spells and spells[0]["club"] in m["at"]:
        pass
    for day, order, kind, ref in events:
        pending.sort()
        while pending and pending[0][0] <= day:
            dd, club = pending.pop(0)
            if club != user_at and club not in m["at"]:
                appoint(g, club, dd, rng, quiet=True)
                _replay_chain(g, dd, rng, pending)
        if kind == "user_in":
            user_at = ref
            _leave(g, ref, day, "replaced")
        elif kind == "user_out":
            user_at = None
            pending.append((day + timedelta(rng.randint(7, 24)), ref))
        elif kind in ("sack", "left"):
            if ref != user_at and ref in m["at"]:
                _leave(g, ref, day, "sacked" if kind == "sack" else "left")
                pending.append((day + timedelta(rng.randint(7, 24)), ref))
        elif kind == "season_end":
            y = ref
            before = set(m["at"])
            _season_end(g, y, (g.archive.get(y) or {}).get("comps", {}), day, rng)
            for club in before - set(m["at"]):
                pending.append((day + timedelta(rng.randint(10, 40)), club))
    for dd, club in pending:
        if club != g.user and club not in m["at"]:
            appoint(g, club, min(dd, g.date), rng, quiet=True)
    for cid in g.w.clubs:                          # clubs never filled (no data): someone now
        if not cid.startswith("NAT:") and cid != g.user and cid not in m["at"]:
            appoint(g, cid, g.date, rng, quiet=True)
    _replay_results(g, years)


def _replay_chain(g, day, rng, pending):
    """A club whose manager was hired away (appoint, quiet) looks for its own: its spell was closed today."""
    m = state(g)
    for club in getattr(g, "_mgr_vacated", []):
        if club not in m["at"] and not any(c == club for _, c in pending):
            pending.append((day + timedelta(rng.randint(7, 24)), club))
    g._mgr_vacated = []


def _replay_results(g, years):
    """Every archived result (and this season's so far) for the managers in charge that day; the user's meetings."""
    from . import history as H
    m = state(g)
    spells = H._spells(g)

    def user_club(day):
        s = str(day)[:10]
        for sp in spells:
            if sp["from"][:10] <= s and (not sp.get("to") or s < sp["to"][:10]):
                return sp["club"]
        return None
    open_rec = {}                                  # mid -> record of the spell he is in now
    seasons = [(y, (g.archive.get(y) or {}).get("comps", {})) for y in years] + [(g.year, g.comps)]
    for y, comps in seasons:
        for comp in comps.values():
            if str(getattr(comp, "id", "")).startswith("U20-"):
                continue
            for f in getattr(comp, "fixtures", []) or []:
                if not f.played or f.home_goals is None or not f.date:
                    continue
                day = f.date.isoformat()
                for club, gf, ga in ((f.home, f.home_goals, f.away_goals), (f.away, f.away_goals, f.home_goals)):
                    p = at(g, club, day)
                    if not p:
                        continue
                    k = 0 if gf > ga else 1 if gf == ga else 2
                    entry = next((x for x in p["career"] if x["club"] == club and x["from"] <= day < x["to"]), None)
                    if entry is not None:
                        entry["rec"][k] += 1
                    elif p["club"] == club:
                        p["rec"][k] += 1
                mine = user_club(day)
                if mine in (f.home, f.away):
                    opp = f.away if f.home == mine else f.home
                    p = at(g, opp, day)
                    if p:
                        gf, ga = (f.home_goals, f.away_goals) if f.home == mine else (f.away_goals, f.home_goals)
                        _meet(g, p, comp, f, mine, opp, gf, ga)
    # title races of past seasons
    for y in years:
        comps = (g.archive.get(y) or {}).get("comps", {})
        mine = user_club(f"{y}-12-01")
        if not mine:
            continue
        for comp in comps.values():
            if getattr(comp, "kind", "") != "league" or mine not in comp.clubs:
                continue
            try:
                tabs = comp.tables()
            except Exception:
                continue
            if len(tabs) != 1:
                continue
            top = tabs[0][:2]
            if mine not in (r.club for r in top):
                continue
            other = next(r for r in top if r.club != mine)
            me = next(r for r in top if r.club == mine)
            p = at(g, other.club, f"{y}-12-01")
            if p and abs(me.pts - other.pts) <= 3:
                state(g)["h2h"].setdefault(p["id"], {"meet": [], "races": []})["races"].append(
                    [y, comp.name, 1 if me.pts >= other.pts else 2, 1 if other.pts > me.pts else 2, abs(me.pts - other.pts)])


def _add_drama(g):
    """Meetings kept before results counted: their drama, from the archived fixtures."""
    from .grudges import drama
    m = state(g)
    want = {}
    for h in m["h2h"].values():
        for x in h["meet"]:
            if len(x) < 10:
                want[(x[0], x[5], x[6])] = x
    if want:
        for comps in [(g.archive.get(y) or {}).get("comps", {}) for y in sorted(getattr(g, "archive", {}))] + [g.comps]:
            for comp in comps.values():
                for f in getattr(comp, "fixtures", []) or []:
                    if f.played and f.date:
                        d = f.date.isoformat()
                        for k in ((d, f.home, f.away), (d, f.away, f.home)):
                            if k in want:
                                want.pop(k).append([x[0] for x in drama(f)])
        for x in want.values():
            x.append([])
    m["v"] = max(m.get("v", 1), 2)


# ------------------------------------------------------------------------------------------------ rivalries
def heat(g, mid: str) -> float:
    h = state(g)["h2h"].get(mid)
    if not h:
        return 0.0
    y0 = g.year
    t = 0.0
    for x in h["meet"]:
        w = W_FINAL if x[7] == "final" else W_TIE if x[7] == "tie" else W_MEET
        if len(x) > 9 and x[9]:
            w += min(DRAMA_MAX, sum(W_DRAMA.get(k, 0.0) for k in x[9]))
        t += w * COOL ** max(0, y0 - int(x[0][:4]))
    for r in h["races"]:
        t += W_RACE * COOL ** max(0, y0 - r[0])
    return t


def rating(g, mid: str) -> float:
    return round(10 * (1 - math.exp(-heat(g, mid) / 5)), 1)


def record(g, mid: str) -> dict:
    """The user's record against a manager, across all his clubs."""
    h = state(g)["h2h"].get(mid) or {"meet": [], "races": []}
    w = sum(1 for x in h["meet"] if x[3] > x[4] or (x[3] == x[4] and x[8] and x[8][0] > x[8][1]))
    l = sum(1 for x in h["meet"] if x[3] < x[4] or (x[3] == x[4] and x[8] and x[8][0] < x[8][1]))
    n = len(h["meet"])
    finals = {}                                    # one final, one or two legs: decided on aggregate, then penalties
    for x in h["meet"]:
        if x[7] == "final":
            k = (x[0][:4], x[1])
            a = finals.setdefault(k, [0, 0, None])
            a[0] += x[3]
            a[1] += x[4]
            a[2] = x[8] or a[2]
    won_f = sum(1 for a in finals.values() if a[0] > a[1] or (a[0] == a[1] and a[2] and a[2][0] > a[2][1]))
    clubs = list(dict.fromkeys(x[6] for x in h["meet"]))
    return {"played": n, "won": w, "lost": l, "drawn": n - w - l, "finals": len(finals),
            "finals_won": won_f,
            "ties": sum(1 for x in h["meet"] if x[7] == "tie"), "races": len(h["races"]), "his_clubs": clubs,
            "last": h["meet"][-1] if h["meet"] else None}


def rivals(g, n: int = 30) -> list:
    m = state(g)
    out = []
    for mid, h in m["h2h"].items():
        r = rating(g, mid)
        if r > 0 and len(h["meet"]) >= 2:
            out.append((r, mid))
    out.sort(reverse=True)
    return [(mid, r) for r, mid in out[:n]]


def surname(name: str) -> str:
    parts = (name or "").split()
    if len(parts) >= 2 and parts[-2].lower() in ("de", "da", "di", "van", "von", "del", "dos", "le"):
        return " ".join(parts[-2:])
    return parts[-1] if parts else name


def _meet_text(g, x) -> str:
    when = _d(x[0]).year
    what = f"{x[2].lower()} of the {x[1]}" if x[2] and x[2] != "Final" else (f"{x[1]} final" if x[7] == "final" else x[1])
    return f"the {when} {what}" if x[7] in ("final", "tie", "leg") else f"{x[1]}, {_d(x[0]).strftime('%-d %B %Y')}"


def prematch_line(g, club: str) -> dict | None:
    out = _prematch_line(g, club)
    if out:
        from . import coaching
        try:
            out["play"] = coaching.play_line(g, at(g, club), club)
        except Exception:
            traceback.print_exc()
    return out


def _prematch_line(g, club: str) -> dict | None:
    """The opposing manager for the pre-match card: who he is, and the meetings so far."""
    p = at(g, club)
    if not p:
        return None
    from . import story
    me = surname(story.manager_name(g))
    r = record(g, p["id"])
    rt = rating(g, p["id"])
    a = age(g, p)
    who = f"{p['name']} ({p.get('nat') or '?'}{f', {a}' if a else ''})"
    if not r["played"]:
        return {"id": p["id"], "name": p["name"], "rating": 0.0,
                "text": f"Their manager: {who}. You have never met him before."}
    if r["played"] == 1:
        x = r["last"]
        then = g.w.clubs[x[6]].name if x[6] in g.w.clubs else ""
        res = "a win" if x[3] > x[4] else "a defeat" if x[3] < x[4] else "a draw"
        where = f", when he was at {then}" if x[6] != club and then else ""
        return {"id": p["id"], "name": p["name"], "rating": rt, "rival": False,
                "text": f"Their manager: {who}. You have met him once{where}: {_meet_text(g, x)}, {res}, {x[3]}–{x[4]}."}
    clubs = [g.w.clubs[c].name for c in r["his_clubs"] if c in g.w.clubs]
    where = ""
    if len(clubs) > 1 or (clubs and r["his_clubs"][-1] != club):
        now = g.w.clubs[club].name
        before = [c for c in clubs if c != now]
        where = f", with {' and '.join(before[-2:])} before {now}" if before else ""
    tally = f"{r['won']} win{'s' if r['won'] != 1 else ''} for you, {r['lost']} for him and {r['drawn']} draw{'s' if r['drawn'] != 1 else ''}"
    lead = f"{me} and {surname(p['name'])} meet again" if r["played"] >= 2 else f"{me} faces {surname(p['name'])} again"
    text = f"{lead}: {tally} in {r['played']} meeting{'s' if r['played'] != 1 else ''}{where}."
    if r["finals"]:
        text += f" {r['finals']} final{'s' if r['finals'] > 1 else ''} between them, {r['finals_won']} won by you."
    text += f" Last time: {_meet_text(g, r['last'])}, {r['last'][3]}–{r['last'][4]}."
    return {"id": p["id"], "name": p["name"], "rating": rt, "text": text, "rival": rt >= RIVAL and r["played"] >= 3}


# ------------------------------------------------------------------------------------------------ notes
def _told_appointed(g, p, club, kind):
    """The user hears of appointments that concern him: a rival's new club, a successor at a former club."""
    if not getattr(g, "user", None):
        return
    from . import messages, jobs
    c = g.w.clubs[club]
    rt = rating(g, p["id"]) if record(g, p["id"])["played"] >= 3 else 0.0
    if _newsworthy(g, c):
        g.news.append(f"{g.date}: {c.name} appoint {p['name']} as manager.")
    if rt >= RIVAL:
        r = record(g, p["id"])
        messages.note(g, "news", f"{p['name']}, your old rival, takes over at {c.name}. You have met him "
                      f"{r['played']} times: {r['won']} wins for you, {r['lost']} for him.",
                      subject=f"{surname(p['name'])} takes over at {c.name}", news=False)
    elif any(x["club"] == club for x in jobs.career(g)["career"][-3:]):
        how = {"player": f", the former player, in his first job", "poached": ""}.get(kind, "")
        messages.note(g, "news", f"{c.name} have appointed {p['name']}{how}. He takes the job you once held.",
                      subject=f"{c.name} appoint {p['name']}", news=False)


def _newsworthy(g, c) -> bool:
    """Big clubs, and the clubs of the user's country."""
    mine = g.w.clubs.get(g.user) if g.user else None
    return c.reputation >= 72 or (mine is not None and c.country == mine.country)


def _told_left(g, p, club, reason):
    if not getattr(g, "user", None):
        return
    c = g.w.clubs[club]
    word = {"sacked": "sack", "manager left": "lose", "manager retired": "lose"}.get(reason)
    if word and _newsworthy(g, c):
        g.news.append(f"{g.date}: {c.name} {word} their manager, {p['name']}.")
    if rating(g, p["id"]) >= RIVAL and record(g, p["id"])["played"] >= 3 and reason == "sacked":
        from . import messages
        r = record(g, p["id"])
        messages.note(g, "news", f"{c.name} have sacked {p['name']}. Over the years you have met him {r['played']} "
                      f"times ({r['won']} wins for you, {r['lost']} for him).",
                      subject=f"{surname(p['name'])} sacked by {c.name}", news=False)


# ------------------------------------------------------------------------------------------------ pages
def profile(g, mid: str) -> dict | None:
    from .web import server
    m = state(g)
    if mid == ME:
        return my_profile(g)
    p = m["people"].get(mid)
    if not p:
        return None
    car = [dict(x) for x in p["career"]]
    if p["club"]:
        car.append({"club": p["club"], "name": g.w.clubs[p["club"]].name, "from": p["since"], "to": None,
                    "reason": "", "rec": list(p["rec"]), "current": True})
    totals = _totals(car, p["titles"])
    h = m["h2h"].get(mid) or {"meet": [], "races": []}
    clubs = {c: g.w.clubs[c].name for c in {x["club"] for x in car} | {x[5] for x in h["meet"]} | {x[6] for x in h["meet"]}
             if c in g.w.clubs}
    return {"id": mid, "name": p["name"], "nat": p.get("nat"), "age": age(g, p), "rep": p["rep"],
            "retired": p.get("retired"), "club": p["club"], "club_name": clubs.get(p["club"]),
            "former_player": bool(p.get("pid")), "pid": p.get("pid"),
            "totals": totals, "career": list(reversed(car)), "titles": list(reversed(p["titles"])), "clubs": clubs,
            "record": record(g, mid), "rating": rating(g, mid),
            "meetings": [{"date": x[0], "comp": x[1], "round": x[2], "gf": x[3], "ga": x[4], "mine": x[5],
                          "his": x[6], "kind": x[7], "pens": x[8]} for x in reversed(h["meet"])],
            "races": [{"year": r[0], "comp": r[1], "gap": r[4], "won": r[2] == 1} for r in reversed(h["races"])],
            "play": _play(g, p)}


def _totals(car: list, titles: list) -> dict:
    """All his jobs together; and in each job (oldest first) the titles won in it, as "won"."""
    rec = [sum(x["rec"][i] for x in car) for i in range(3)]
    for x in car:
        x["won"] = []
    for t in titles:
        jobs = [x for x in car if x["club"] == t["club"]]
        y = str(t["year"])
        job = next((x for x in jobs if x["from"] and x["from"][:4] <= y <= (x["to"] or "9999")[:4]), None)
        if job is not None:
            job["won"].append({"year": t["year"], "comp": t["comp"]})
    return {"rec": rec, "played": sum(rec), "clubs": len({x["club"] for x in car}), "titles": len(titles)}


def my_profile(g) -> dict:
    """The user's own career as a manager, his clubs and his national teams, in the form of profile()."""
    from . import history as H, jobs, natjob
    m, s = jobs.career(g), natjob.state(g)
    car = [{"club": x["club"], "name": x["name"], "from": x["from"], "to": x["to"], "reason": x.get("reason") or "",
            "rec": list(x["record"]), "current": bool(x.get("current"))} for x in H._spells(g)]
    nat = [dict(x) for x in s.get("history") or ()]
    if s.get("team"):
        n = natjob.mine(g)
        nat.append({"team": s["team"], "name": n.name if n else s["team"], "from": s["since"], "to": None, "record": s["record"]})
    car += [{"club": x["team"], "name": x["name"], "from": x["from"], "to": x["to"], "reason": x.get("reason") or "",
             "rec": list(x["record"]), "current": x["to"] is None, "national": True} for x in nat]
    car.sort(key=lambda x: (str(x["from"] or ""), bool(x.get("national"))))
    titles = [{"year": t["year"], "comp": t["comp"], "club": t.get("club_id"), "club_name": t.get("club")}
              for t in m.get("titles") or ()]
    clubs = {x["club"]: x["name"] for x in car}
    clubs.update({t["club"]: t["club_name"] for t in titles if t["club"] and t["club"] not in clubs})
    return {"id": ME, "me": True, "name": m.get("name") or "You", "nat": None, "age": None, "rep": m["prestige"],
            "retired": None, "club": g.user, "club_name": clubs.get(g.user), "former_player": False, "pid": None,
            "totals": _totals(car, titles), "career": list(reversed(car)), "titles": list(reversed(titles)),
            "clubs": clubs, "record": {"played": 0}, "rating": 0.0, "meetings": [], "races": [], "play": None}


def _play(g, p):
    from . import coaching
    try:
        d = coaching.describe(g, p, p["club"])
        d["text"] = coaching.play_line(g, p, p["club"])
        return d
    except Exception:
        traceback.print_exc()
        return None


def rivals_json(g) -> dict:
    out = []
    for mid, r in rivals(g, 10 ** 6):          # all of them (History > Managers > Rivalries)
        p = state(g)["people"][mid]
        rec = record(g, mid)
        out.append({"id": mid, "name": p["name"], "nat": p.get("nat"), "rating": r, "club": p["club"],
                    "club_name": g.w.clubs[p["club"]].name if p["club"] in g.w.clubs else None,
                    "retired": p.get("retired"), "record": rec})
    return {"rivals": out}


def search(g, q: str, n: int = 20) -> list:
    q = _norm(q)
    out = []
    for p in state(g)["people"].values():
        if q in _norm(p["name"]):
            out.append({"id": p["id"], "name": p["name"], "club_name": g.w.clubs[p["club"]].name if p["club"] in g.w.clubs else None,
                        "retired": p.get("retired")})
            if len(out) >= n:
                break
    return out
