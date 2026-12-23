"""Rivalries born in the save: clubs that keep meeting when it matters grow a rivalry; it fades when they stop.

Every finished season (from the archive, so older saves recover theirs) adds heat to a pair of clubs for:
  a final                      3.0 continental or world, 2.2 otherwise
  a knockout tie (other round) 1.4 continental or world, 0.9 otherwise
  a title race                 2.4 when the champion and the runner-up of a top league finish within three points,
                               1.2 when within eight
A state championship or super cup final counts 0.8 (the same clubs meet there every year by design), their
other rounds nothing.
Results count too, in any match between clubs that are already rivals (rated in data/rivalries.txt, or heated in
the save) and in every knockout match:
  a thrashing                  0.35 a three-goal win, 0.6 by four or more
  a late winner                0.4 the deciding goal from the 85th minute on
  a comeback                   0.5 the winner had been two goals down
  a shoot-out                  0.35 a knockout match settled on penalties
results add at most 0.6 to a pair in one season (derbies are played three or four times a year). Each new season first cools every pair to three quarters of its heat. The heat becomes a rating
10 (1 - e^(-heat/6)): one final is about 3.9, two finals and a close title race about 6.6, a decade of it about 8.5.
rivalry.rating combines it with the hand-made rating of data/rivalries.txt (fm/rivalry.py), so a rivalry born in
the save has the same effects: a bigger crowd (fm/stadium.demand), results felt more (fm/morale.team_delta), a club
that will not sell to its rival (fm/aimarket.py) and asks the user more for a player (fm/transfers.asking_price).
When a rivalry of the user's club is born (rating 4.5), a note from the club historian.
"""
from __future__ import annotations

import math
import traceback

from . import history as H

DECAY = 0.75
FINAL_MAJOR, FINAL = 3.0, 2.2
TIE_MAJOR, TIE = 1.4, 0.9
RACE_CLOSE, RACE = 2.4, 1.2
MINOR_FINAL = 0.8          # a state championship or super cup final (state ties count nothing)
PUBLISH = 3.0              # below this a pair is a memory, not a rivalry
BORN = 4.5                 # the rating at which a rivalry of the user's club is announced
FORGET = 0.3               # a pair below this heat is dropped
MAJOR = ("continental", "world")
ROUT, ROUT_BIG, LATE, COMEBACK, PENS = 0.35, 0.6, 0.4, 0.5, 0.35
RESULTS_MAX = 0.6          # what results can add to one pair in a season
RESULT_KINDS = ("rout", "late", "comeback", "pens")
VERSION = 2                # 2: results count (a save counted before is counted again, once)


def _minute(m) -> int:
    try:
        return sum(int(x) for x in str(m).split("+"))
    except ValueError:
        return 0


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def drama(f) -> list:
    """What made a result memorable: [(kind, points, words)] (fm/managers.py uses it too)."""
    out = []
    hg, ag = f.home_goals, f.away_goals
    if hg is None:
        return out
    margin = abs(hg - ag)
    if margin >= 3:
        out.append(("rout", ROUT_BIG if margin >= 4 else ROUT, f"{max(hg, ag)}–{min(hg, ag)}"))
    goals = sorted(((_minute(e[0]), e[1]) for e in (f.events or ()) if len(e) > 2 and e[2] == "goal"), key=lambda x: x[0])
    if hg != ag and goals:
        win = f.home if hg > ag else f.away
        lose_total = min(hg, ag)
        mine = [m for m, c in goals if c == win]
        decider = mine[lose_total] if len(mine) > lose_total else None   # the goal that put them beyond reach
        if margin == 1 and decider is not None and decider >= 85:
            out.append(("late", LATE, f"a winner in the {_ordinal(decider)} minute"))
        h = a = worst = 0
        for minute, club in goals:
            h += club == f.home
            a += club == f.away
            worst = min(worst, (h - a) if win == f.home else (a - h))
        if worst <= -2:
            out.append(("comeback", COMEBACK, f"a comeback from {-worst} goals down"))
    if getattr(f, "pens", None):
        out.append(("pens", PENS, "a shoot-out"))
    return out


def _state(g) -> dict:
    h = H.state(g)
    s = h.get("grudges")
    if s is None:
        s = h["grudges"] = {"pairs": {}, "done": [], "posted": {}, "v": VERSION}
    return s


def key(a: str, b: str) -> str:
    return "|".join(sorted((a, b)))


def to_rating(heat: float) -> float:
    return round(10.0 * (1.0 - math.exp(-heat / 6.0)), 1)


# ------------------------------------------------------------------------------------------------ a season's events
def _season(g, year: int, comps: dict) -> list:
    """[(club a, club b, points, kind, text)] for one season."""
    from .competition import KnockoutStage
    out = []
    for comp in comps.values():
        cid = str(getattr(comp, "id", ""))
        if cid.startswith("U20-") or cid in getattr(g, "intl", {}):
            continue
        kind = getattr(comp, "kind", "") or ""
        major = kind in MAJOR
        minor = kind in ("state", "super", "regional")        # the same two clubs meet there every year, by design
        from .web import trophies
        name = trophies._strip_year(getattr(comp, "name", cid))
        for f in getattr(comp, "fixtures", []) or []:
            if not f.played or not f.home or not f.away or f.home_goals is None:
                continue
            if f.home.startswith("NAT:") or f.away.startswith("NAT:") or f.home not in g.w.clubs or f.away not in g.w.clubs:
                continue
            try:
                st = comp.stage_for(f)
            except Exception:
                continue
            ko = isinstance(st, KnockoutStage)
            if ko or _rivals_already(g, f.home, f.away):
                for kind_, pts, words in drama(f):
                    out.append((f.home, f.away, pts, kind_, f"{words}: {H._name(g, f.home)} {f.home_goals}–{f.away_goals} "
                                f"{H._name(g, f.away)}, {name} {year}"))
            if not ko or not f.decisive:
                continue
            label = H.round_label(st, f.round)
            if label == "Final":
                pts = FINAL_MAJOR if major else MINOR_FINAL if minor else FINAL
                out.append((f.home, f.away, pts, "final", f"the {year} {name} final"))
            elif not minor:
                out.append((f.home, f.away, TIE_MAJOR if major else TIE, "tie",
                            f"the {year} {name} {label.lower() if label else 'knockout tie'}"))
        if kind == "league":
            info = g.w.comps.get(cid)
            if not info or info.tier != 1:
                continue
            try:
                tables = comp.tables()
            except Exception:
                continue
            if len(tables) != 1 or len(tables[0]) < 2:
                continue
            first, second = tables[0][0], tables[0][1]
            gap = first.pts - second.pts
            if gap <= 3:
                out.append((first.club, second.club, RACE_CLOSE, "race", f"the {year} {name} title race"))
            elif gap <= 8:
                out.append((first.club, second.club, RACE, "race", f"the {year} {name} title race"))
    return out


def _rivals_already(g, a, b) -> bool:
    from . import rivalry
    if rivalry.table(g.w).get(a, {}).get(b):
        return True
    p = _state(g)["pairs"].get(key(a, b))
    return bool(p and p["heat"] >= 1.0)


def _apply(g, s, year: int, events: list):
    pairs = s["pairs"]
    for k in list(pairs):
        pairs[k]["heat"] *= DECAY
        if pairs[k]["heat"] < FORGET:
            del pairs[k]
    from_results = {}
    for a, b, pts, kind, text in events:
        k = key(a, b)
        if kind in RESULT_KINDS:
            room = RESULTS_MAX - from_results.get(k, 0.0)
            if room <= 0:
                continue
            pts = min(pts, room)
            from_results[k] = from_results.get(k, 0.0) + pts
        p = pairs.setdefault(k, {"heat": 0.0, "events": [], "since": year, "peak": 0.0})
        p["heat"] += pts
        p["peak"] = max(p["peak"], p["heat"])
        p["events"].append([year, kind, text])
        del p["events"][:-12]
    s["done"].append(year)


def publish(g):
    """The ratings, on the world, where fm/rivalry.py reads them."""
    from . import rivalry
    table = {}
    static = rivalry.table(g.w)
    for k, p in _state(g)["pairs"].items():
        r = to_rating(p["heat"])
        a, b = k.split("|")
        if r < PUBLISH and not (r >= 0.5 and static.get(a, {}).get(b)):
            continue
        table.setdefault(a, {})[b] = r
        table.setdefault(b, {})[a] = r
    g.w.dyn_rivals = table


def backfill(g):
    """Every archived season not yet counted, oldest first."""
    s = _state(g)
    years = sorted(y for y in getattr(g, "archive", {}) if y < g.year and y not in s["done"])
    for y in years:
        _apply(g, s, y, _season(g, y, g.archive[y]["comps"]))
    if years:
        _announce(g, silent=True)
    publish(g)


def on_season_end(g):
    """The season just archived (season.end_season, before the new year begins)."""
    try:
        s = _state(g)
        if not s["done"] or s["done"][-1] < g.year - 1:
            backfill(g)
        if g.year in s["done"] or g.year not in getattr(g, "archive", {}):
            return
        _apply(g, s, g.year, _season(g, g.year, g.archive[g.year]["comps"]))
        publish(g)
        _announce(g)
    except Exception:
        traceback.print_exc()


def ensure(g):
    """Older saves: count the archive once; then keep the world's table in step after loading."""
    try:
        s = _state(g)
        if s.get("v", 1) < VERSION:            # counted before results mattered: count again (no new notes)
            s["pairs"], s["done"], s["v"] = {}, [], VERSION
        want = sorted(y for y in getattr(g, "archive", {}) if y < g.year)
        if any(y not in s["done"] for y in want):
            backfill(g)
        elif getattr(g.w, "dyn_rivals", None) is None:
            publish(g)
    except Exception:
        traceback.print_exc()


# ------------------------------------------------------------------------------------------------ reading
def pair(g, a: str, b: str):
    p = _state(g)["pairs"].get(key(a, b))
    if not p:
        return None
    r = to_rating(p["heat"])
    from . import rivalry
    if r < PUBLISH and not (r >= 0.5 and rivalry.table(g.w).get(a, {}).get(b)):
        return None
    return {"rating": r, "since": p["since"], "events": [e[2] for e in p["events"]],
            "summary": summary(p["events"]), "peak": to_rating(p["peak"])}


def summary(events: list) -> str:
    n = {"final": 0, "tie": 0, "race": 0}
    for _, kind, _ in events:
        n[kind] = n.get(kind, 0) + 1
    parts = []
    words = {"final": ("a final", "finals"), "tie": ("a knockout tie", "knockout ties"),
             "race": ("a title race", "title races"), "rout": ("a thrashing", "thrashings"),
             "late": ("a late winner", "late winners"), "comeback": ("a comeback", "comebacks"),
             "pens": ("a shoot-out", "shoot-outs")}
    for k, (one, many) in words.items():
        if n.get(k):
            parts.append(one if n[k] == 1 else f"{n[k]} {many}")
    if not parts:
        return ""
    txt = parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]
    years = sorted({e[0] for e in events})
    return f"{txt} since {years[0]}" if len(years) > 1 else f"{txt} in {years[0]}"


def top(g, n: int = 30, club: str = None, new_only: bool = False) -> list:
    """The strongest rivalries heated in the save (of one club, or of the world); new_only leaves out the rivalries
    of data/rivalries.txt (heated, but not born here)."""
    from . import rivalry
    static = rivalry.table(g.w) if new_only else {}
    out = []
    for k, p in _state(g)["pairs"].items():
        a, b = k.split("|")
        if club and club not in (a, b):
            continue
        if static.get(a, {}).get(b):
            continue
        r = to_rating(p["heat"])
        if r < 3.0:
            continue
        out.append({"a": a, "b": b, "rating": r, "since": p["since"], "summary": summary(p["events"]),
                    "last": p["events"][-1][2] if p["events"] else ""})
    out.sort(key=lambda x: -x["rating"])
    return out[:n]


def _announce(g, silent: bool = False):
    """A rivalry of the user's club reaches BORN: a note (once per pair)."""
    s = _state(g)
    if not g.user:
        return
    from . import rivalry
    for k, p in s["pairs"].items():
        if g.user not in k.split("|") or to_rating(p["heat"]) < BORN or k in s["posted"]:
            continue
        s["posted"][k] = g.year
        if silent:
            continue
        a, b = k.split("|")
        other = b if a == g.user else a
        if rivalry.table(g.w).get(g.user, {}).get(other):
            old = rivalry.table(g.w)[g.user][other][0]
            text = (f"Our old rivalry with {H._name(g, other)} has a new edge: {summary(p['events'])}. "
                    f"The supporters will not forget {p['events'][-1][2]}.")
            subject = f"{H._name(g, other)}: the rivalry burns hotter"
            if old >= 7:
                continue
        else:
            text = (f"{H._name(g, g.user)} and {H._name(g, other)} have met when it mattered again and again: "
                    f"{summary(p['events'])}. Supporters on both sides now speak of a rivalry, and the next meeting "
                    f"will be a big one.")
            subject = f"A rivalry is born: {H._name(g, other)}"
        from . import messages
        messages.note(g, "history", text, subject=subject, news=False, sender="Club historian")
