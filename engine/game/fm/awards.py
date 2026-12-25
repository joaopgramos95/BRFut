"""Individual prizes: the Bola de Ouro and the Bola de Prata, the Golden Boot, the Pichichi, the Ballon d'Or and the rest.

The list is data/awards/awards.txt (see its head): the prizes of each competition, given the day it ends, and those of the
year, given on their day. Competitions without a section of their own have the usual ones (LEAGUE, STATE-1, CUP, ...); the
optional tournaments, the single-match super cups and the U20s have none.

What counts, competition by competition (comp.award_tally, kept as it is played and dropped when the prizes are given):
    {player id: [club, matches, goals, assists, sum of the match marks, matches without conceding, goals conceded]}
  marks   the best average mark (as the Bola de Ouro)     goals, assists, glove, zamora   the numbers alone
  best    a vote: the average mark, the club's place, the player's class, and some luck (juries differ)
  fans    the same, with fame in it                        coach    the place against last season's, the title
A defender's or a goalkeeper's marks are never a scorer's: POS evens them out a little, as juries do.

The prizes of the year read two running accounts of every player (g.awards["led"]): "season", since the last Ballon d'Or, and
"year", since 1 January: marks above the ordinary, times the weight of the competition, plus the titles.

g.awards = {"won": {year: {competition id or "YEAR": {"name", "est", "list": [{"n", "own", "w", "by", "win", "next"}]}}}, ...}
player.awards = [[year, club, prize, own name?, competition, competition id, fame], ...]; a manager's are in his "awards", the
user's in the manager record (fm/jobs.career). A prize lifts the player's morale and, at the season's end, his renown.

A save from before this gets the prizes of its past seasons once (ensure): the goals are those of the kept results; the marks
are what the season's record still tells of each player's average; the matches in each competition are a share of his total.
"""
from __future__ import annotations

import gc
import random
import traceback
from datetime import date
from pathlib import Path

from . import nations as N, positions as _pos

FILE = Path(__file__).resolve().parents[2] / "data" / "awards" / "awards.txt"
CLUB, APPS, GOALS, ASSISTS, MARKS, SHEETS, CONCEDED = range(7)
PTS, LGOALS, KEEPER, LAPPS = range(4)                       # the running accounts
SKIP = ("PO-", "SUPERCUP", "RECOPA", "INTERCONTINENTAL", "ESP-SUP")
POS = {"GK": .26, "DF": .24, "MF": .15, "FW": 0.0}
BASE = 6.3                                                  # an ordinary match (fm/engine.py)
SHAPES = {"xi": (3, 3), "xi442": (4, 2)}
BACK = (("RB", "RWB"), ("CB",), ("CB",), ("LB", "LWB"))
MAIN = ("best", "marks", "fans", "goals", "goalsbr", "shoe", "shoebr", "final")
FAME = {"best": .5, "marks": .5, "goals": .4, "young": .25, "gk": .3, "df": .3, "mf": .3, "fw": .3, "fans": .2, "assists": .25,
        "glove": .25, "zamora": .3, "final": .2, "xi": .2, "xi442": .2, "shoe": 1.0, "shoebr": .5, "goalsbr": .4, "coach": .5}
MORALE = {"best": 6, "marks": 6, "goals": 5, "xi": 3, "xi442": 3}
UNIT = {"goals": "goals", "goalsbr": "goals", "assists": "assists", "glove": "sheets", "zamora": "ratio", "marks": "mark",
        "shoe": "points", "shoebr": "points"}
BIG_FIVE = ("England", "Spain", "Italy", "Germany", "France")
HALF_SHOE = {"Portugal", "Netherlands", "Belgium", "Turkey", "Scotland", "Switzerland", "Austria", "Greece", "Czechia", "Norway",
             "Denmark", "Ukraine", "Russia", "Croatia", "Poland", "Serbia", "Sweden", "Israel"}

_BOOK = None


def book() -> dict:
    """The list: {section: [{"n", "own", "w", "by", "age", "of", "club", "on", "notcity", "abroad"}]}."""
    global _BOOK
    if _BOOK is None:
        _BOOK, now = {}, []
        for line in FILE.read_text(encoding="utf-8").splitlines() if FILE.exists() else ():
            line = line.strip()
            if line.startswith("## "):
                now = []
                for k in line[3:].split():
                    _BOOK[k] = now
            elif line and not line.startswith("#"):
                n, w, by, opts = ([x.strip() for x in line.split("|")] + ["", "", ""])[:4]
                r = {"n": n.lstrip("*"), "own": not n.startswith("*"), "w": w, "by": by}
                r.update(tuple(x.strip().split("=", 1)) for x in opts.split(",") if "=" in x)
                now.append(r)
    return _BOOK


def official(comp) -> bool:
    """Its matches count (not the U20s', the friendlies, the optional tournaments, a match played again)."""
    return comp.kind != "extra" and not comp.id.startswith(("U20-", "REPLAY", "FRIENDLY"))


def section(g, comp, base: str | None = None) -> list:
    """The prizes of a competition ([] for none); base: a national tournament's."""
    b, cid = book(), base or comp.id
    if base:
        return b.get(base) or b.get("NATIONS", [])
    if cid.startswith(SKIP) or not official(comp):
        return []
    if cid in b:
        return b[cid]
    kind = comp.kind
    if kind == "state":
        return b.get("STATE-1" if cid.endswith("-1") else "STATE", [])
    return b.get({"league": "LEAGUE", "cup": "CUP", "continental": "CONTINENTAL"}.get(kind, ""), [])


def state(g) -> dict:
    a = getattr(g, "awards", None)
    if a is None:
        a = g.awards = {"won": {}, "led": {"season": {}, "year": {}}, "coach": {"season": {}, "year": {}}, "bra": {},
                        "shoe": {}, "touched": set(), "from": g.year}
    return a


# ------------------------------------------------------------------------------------------------ as it happens
def weight(g, comp, k: float | None = None) -> float:
    """What a match of this competition is worth in the prizes of the year (the Premier League 1; k: a national tournament's)."""
    from . import cups, exposure
    if k:
        return 2.5 * k / 60
    cid = comp.id
    if not official(comp):
        return 0.0
    if cid in exposure.TITLE_POINTS and cid != "BRA-CUP":
        return 1.5 * exposure.TITLE_POINTS[cid] / 100
    if comp.kind in ("league", "state", "pool"):
        return (exposure.league_prestige(cid, g.w.comps.get(cid)) / 85) ** 2
    return .9 * (exposure.TITLE_POINTS.get(cid) or cups.title_points(cid)) / 100


def _side(g, comp, tally: dict, pids: dict, against: int, res, w: float, club: str):
    P, led = g.w.players, state(g)["led"].values()
    goals, assists = {}, {}
    for pid in res.scorers:
        goals[pid] = goals.get(pid, 0) + 1
    for pid in res.assists:
        assists[pid] = assists.get(pid, 0) + 1
    for pid, mins in pids.items():
        p, mark = P[pid], res.ratings.get(pid, BASE)
        t = tally.setdefault(pid, [club, 0, 0, 0, 0.0, 0, 0])
        t[CLUB] = club
        t[APPS] += 1
        t[GOALS] += goals.get(pid, 0)
        t[ASSISTS] += assists.get(pid, 0)
        t[MARKS] = round(t[MARKS] + mark, 1)
        keeper = p.position == "GK" and mins >= 60
        if keeper:
            t[SHEETS] += not against
            t[CONCEDED] += against
        if w:
            pts = w * max(-.6, mark - BASE + POS[p.position] / 2) * min(1.0, mins / 90)
            for d in led:
                _add(d, pid, pts, goals.get(pid, 0) if w >= .4 else 0, w * (1 - .6 * against) if keeper else 0.0, 1)


def _add(d: dict, pid: str, pts: float, goals: int, keeper: float, apps: int):
    e = d.get(pid)
    if e is None:
        e = d[pid] = [0.0, 0, 0.0, 0]
    e[PTS] = round(e[PTS] + pts, 2)
    e[LGOALS] += goals
    e[KEEPER] = round(e[KEEPER] + keeper, 2)
    e[LAPPS] += apps


def on_match(g, comp, f, res, k: float | None = None):
    """An official match is in (fm/season.finish_match; k: a national team's, fm/intl.record)."""
    try:
        if not official(comp):
            return
        P, a = g.w.players, state(g)
        tally = getattr(comp, "award_tally", None)
        if tally is None:
            tally = comp.award_tally = {}
        w = weight(g, comp, k)
        for club, against in ((f.home, f.away_goals), (f.away, f.home_goals)):
            if k:
                nat = N.canonical
                name = next((n.name for n in g.nations.values() if n.id == club), None)
                pids = {pid: m for pid, m in res.player_minutes.items() if pid in P and nat(P[pid].nationality) == name}
            else:
                pids = {pid: m for pid, m in res.player_minutes.items() if pid in P and P[pid].club_id == club}
            _side(g, comp, tally, pids, against, res, w, club)
        comp.award_last = {pid: m for pid, m in res.ratings.items() if pid in P}
        if not k:
            a["touched"].add(comp.id)
            for pid in res.scorers:
                p = P.get(pid)
                if p is not None and _country(g, p.club_id) == "Brazil":
                    _brazil(a["bra"], comp.id, pid, 1)
    except Exception:
        traceback.print_exc()


def _brazil(d: dict, cid: str, pid: str, n: int):
    """Goals for Brazilian clubs: [all of them, and by the Chuteira de Ouro's count: double in the big competitions]."""
    e = d.setdefault(pid, [0, 0])
    e[0] += n
    e[1] += n * (2 if cid in ("BRA-A", "BRA-CUP", "LIBERTADORES", "SUDAMERICANA", "CLUBWC", "W-BRA-1", "W-LIBERTADORES") else 1)


def on_title(g, key: str, comp, club: str, k: float | None = None):
    """A title is decided (fm/jobs.bank_titles, fm/intl.finish): it counts in the prizes of the year."""
    try:
        w = weight(g, comp, k)
        if not w:
            return
        if "#" in key:
            w *= .5
        a = state(g)
        _title(a["led"].values(), a["coach"].values(), getattr(comp, "award_tally", None) or {}, club, w,
               None if k else coach(g, club))
    except Exception:
        traceback.print_exc()


def _title(leds, coaches, tally: dict, club: str, w: float, who):
    most = max((t[APPS] for t in tally.values()), default=0)
    for pid, t in tally.items():
        if t[CLUB] == club and t[APPS] * 3 >= most:
            for d in leds:
                _add(d, pid, 5 * w, 0, 2 * w, 0)
    if who:
        for d in coaches:
            e = d.setdefault(who[0], [0.0, who[1], club])
            e[0], e[2] = round(e[0] + w, 2), club


def coach(g, club: str, day: date | None = None) -> tuple | None:
    """(id, name) of the club's manager, today or on a day gone by; the user is "ME"."""
    from . import jobs, managers
    if day is None:
        if club == g.user:
            return "ME", jobs.career(g).get("name") or "You"
    else:
        m = jobs.career(g)
        s = day.isoformat()
        if any(x["club"] == club and x["from"] <= s <= x["to"] for x in m["career"]) or \
                club == g.user and m.get("club_since") and m["club_since"] <= day:
            return "ME", m.get("name") or "You"
    p = managers.at(g, club, day) if managers.ready(g) else None
    return (p["id"], p["name"]) if p else None


def daily(g):
    """After the day's matches: the prizes of the competitions that ended, and those of the year whose day it is."""
    try:
        _daily(g)
    except Exception:
        traceback.print_exc()


def _daily(g):
    a = state(g)
    if getattr(g, "replay", None):
        return
    for cid in sorted(a["touched"]):
        comp = g.comps.get(cid)
        if comp is not None and comp.finished():
            finish(g, comp)
    a["touched"] = set()
    md = f"{g.date.month:02d}-{g.date.day:02d}"
    due = [r for r in year_book(g) if r.get("on") == md or r["w"] == "shoe" and md == "07-01" and a["shoe"]]
    if due:
        give_year(g, due)


def year_book(g) -> list:
    from . import women
    return book().get("YEAR-W" if women.women(g) else "YEAR", [])


def season_end(g):
    """31 December, before the season is archived: whatever was not given yet (fm/season.end_season_steps)."""
    try:
        a = state(g)
        for comp in list(g.comps.values()):
            if comp.id not in a["won"].get(g.year, {}) and getattr(comp, "award_tally", None) and comp.finished():
                finish(g, comp)
        done = {x["n"] for x in (a["won"].get(g.year, {}).get("YEAR") or {"list": ()})["list"]}
        from . import eurosplit
        due = [r for r in year_book(g) if r["n"] not in done
               and not (r["w"] == "shoe" and any(eurosplit.carried(c) for c in getattr(g, "comps", {}).values()))]
        if due and a["led"]["year"]:
            give_year(g, due)
        a["led"]["year"], a["coach"]["year"], a["bra"] = {}, {}, {}
    except Exception:
        traceback.print_exc()


def finish(g, comp, base: str | None = None, year: int | None = None):
    """The competition is over: its prizes (base: a national tournament's)."""
    a, year = state(g), year or g.year
    tally = getattr(comp, "award_tally", None)
    rows = section(g, comp, base)
    if tally:
        _shoe(g, comp, tally, a["shoe"])
    if tally and rows and comp.id not in a["won"].get(year, {}):
        from .web import trophies
        out = decide(g, comp, rows, tally, getattr(comp, "award_last", None) or {}, year)
        if out:
            name = trophies._strip_year(comp.name)
            a["won"].setdefault(year, {})[comp.id] = {"name": name, "base": base or comp.id, "list": out}
            fame = 100 if base else 85 * min(1.0, weight(g, comp)) ** .5
            for x in out:
                _record(g, x, year, name, comp.id, fame)
            _tell(g, out, name, set(comp.clubs))
    comp.award_tally = comp.award_last = None


def _shoe(g, comp, tally: dict, d: dict):
    """A European league's goals count for the Golden Shoe: twice in the big five, once and a half in the next leagues."""
    info = g.w.comps.get(comp.id)
    if comp.kind != "league" or info is None or (info.tier or 1) != 1 or comp.id.startswith("W-") or \
            N.conf_of_country(comp.country) != "UEFA":
        return
    x = 2.0 if comp.country in BIG_FIVE else 1.5 if comp.country in HALF_SHOE else 1.0
    for pid, t in tally.items():
        if t[GOALS] >= 5 and t[GOALS] * x > (d.get(pid) or [0])[0]:
            d[pid] = [t[GOALS] * x, t[GOALS], t[CLUB]]


# ------------------------------------------------------------------------------------------------ the vote
def _country(g, club) -> str:
    c = g.w.clubs.get(club)
    return c.country if c else ""


def _fits(g, r: dict, p, club, age) -> bool:
    if "age" in r and (age is None or age > int(r["age"])):
        return False
    of = r.get("of")
    if of:
        nat = N.canonical(p.nationality)
        if (N.conf_of(nat or "") != of[5:]) if of.startswith("conf:") else nat != N.canonical(of):
            return False
    if r.get("abroad") and (not club or N.canonical(_country(g, club)) == N.canonical(of)):
        return False
    at = r.get("club")
    if at:
        c = g.w.clubs.get(club)
        if c is None:
            return False
        if at.startswith("conf:"):
            if N.conf_of_country(c.country) != at[5:]:
                return False
        elif at.startswith("state:"):
            if c.state != at[6:]:
                return False
        elif c.country != at:
            return False
    if "notcity" in r:
        c = g.w.clubs.get(club)
        if c is None or c.city in r["notcity"].split(";"):
            return False
    return True


def decide(g, comp, rows: list, tally: dict, last: dict, year: int, est: bool = False, old: int = 0, day=None, prev=None) -> list:
    """The prizes of a competition with this tally, each with its winners and the two who came next.
    est, old: a season rebuilt years later (the players were `old` years younger)."""
    P = g.w.players
    rank = comp.ranking()
    place = {c: i for i, c in enumerate(rank)}
    n = max(2, len(rank))
    most = max((t[APPS] for t in tally.values()), default=0)
    if not most:
        return []
    people = [(P[pid], pid, t) for pid, t in tally.items() if pid in P]
    seed = f"{comp.id}|{year}|{sum(t[GOALS] for t in tally.values())}"
    ko = comp.kind in ("cup", "continental") or not comp.id[:1].isalpha()

    def worth(p, t, team=.35, luck=None):
        s = t[MARKS] / t[APPS] + POS[p.position]
        if not est:
            s += .012 * (p.rating - 70)
        s += team * (1 - place.get(t[CLUB], n) / (n - 1)) ** 1.5
        return s + (luck.gauss(0, .06) if luck else 0)

    def row(p, pid, t, v=None):
        return [pid, p.name, t[CLUB], v]
    out = []
    for r in rows:
        w, luck = r["w"], random.Random(f"{seed}|{r['n']}|{r['by']}")
        who = [(p, pid, t) for p, pid, t in people
               if ("age" not in r and "of" not in r and "notcity" not in r) or _fits(g, r, p, t[CLUB], p.age and p.age - old)]
        x = {"n": r["n"], "own": r["own"], "w": w, "by": r["by"]}
        if w in ("goals", "assists", "glove"):
            i = {"goals": GOALS, "assists": ASSISTS, "glove": SHEETS}[w]
            how = r.get("tie", "")                          # level: the prize is shared, unless the league looks further

            def order(t):
                return -t[i], -t[ASSISTS] if how == "assists" else 0, t[APPS] if how else 0
            c = sorted((e for e in who if e[2][i]), key=lambda e: (order(e[2]), -e[2][ASSISTS], e[2][APPS], e[1]))
            if not c:
                continue
            tie = [e for e in c if order(e[2]) == order(c[0][2])]
            if len(tie) > 4:                                # a crowd (a short cup): the fewest matches, then
                tie = [e for e in tie if (e[2][ASSISTS], e[2][APPS]) == (tie[0][2][ASSISTS], tie[0][2][APPS])][:4]
            x["win"] = [row(*e, e[2][i]) for e in tie]
            x["next"] = [row(*e, e[2][i]) for e in c[len(tie):len(tie) + 2]]
        elif w == "zamora":
            c = sorted((e for e in who if e[0].position == "GK" and e[2][APPS] >= .7 * most),
                       key=lambda e: (e[2][CONCEDED] / e[2][APPS], e[1]))
            if not c:
                continue
            v = [row(*e, round(e[2][CONCEDED] / e[2][APPS], 2)) for e in c[:3]]
            x["win"], x["next"] = v[:1], v[1:]
        elif w in SHAPES:
            x["win"] = _eleven([(worth(p, t, .2, luck), p, pid, t[CLUB]) for p, pid, t in who if t[APPS] >= .42 * most], SHAPES[w])
            if len(x["win"]) < 11:
                continue
        elif w == "coach":
            x["win"] = _coaches(g, comp, rank, luck, day, prev)
            x["next"], x["win"] = x["win"][1:3], x["win"][:1]
        elif w == "final":
            champ = rank[0] if rank else None
            c = sorted(((m + POS[P[pid].position] + .4 * (tally[pid][CLUB] == champ), pid) for pid, m in last.items() if pid in tally),
                       reverse=True)
            x["win"] = [row(P[pid], pid, tally[pid]) for _, pid in c[:1]]
        else:
            line = {"gk": "GK", "df": "DF", "mf": "MF", "fw": "FW"}.get(w)
            least = (.5 if ko else .35 if w == "young" else .42) * most
            c = []
            for p, pid, t in who:
                if t[APPS] < least or line and p.position != line:
                    continue
                if w == "marks":
                    s = t[MARKS] / t[APPS] + .9 * POS[p.position]
                else:
                    s = worth(p, t, luck=luck)
                    if w == "fans":
                        s += .008 * p.renown + .004 * getattr(g.w.clubs.get(t[CLUB]), "exposure", 0)
                    if line == "GK":
                        s += .4 * t[SHEETS] / t[APPS] - .15 * t[CONCEDED] / t[APPS]
                c.append((s, pid, p, t))
            c.sort(key=lambda e: (-e[0], e[1]))
            v = [row(p, pid, t, round(s, 2) if w == "marks" else None) for s, pid, p, t in c[:3]]
            x["win"], x["next"] = v[:1], v[1:]
        if x["win"]:
            out.append(x)
    return out


def _eleven(c: list, shape: tuple) -> list:
    """[(points, player, id, club)] -> the team: a goalkeeper, two full-backs and two centre-backs, the midfield and the attack."""
    c = sorted(c, key=lambda e: (-e[0], e[2]))
    used, out = set(), []

    def take(ok, pos):
        e = next((e for e in c if e[2] not in used and ok(e[1])), None)
        if e:
            used.add(e[2])
            out.append([e[2], e[1].name, e[3], pos or _pos.detail(e[1])])
    take(lambda p: p.position == "GK", "GK")
    for want in BACK:
        here = len(out)
        take(lambda p: _pos.detail(p) in want, want[0])
        if len(out) == here:
            take(lambda p: p.position == "DF", want[0])
    for line, k in zip(("MF", "FW"), shape):
        for _ in range(k):
            take(lambda p: p.position == line, "")
    return out


def _coaches(g, comp, rank: list, luck, day=None, prev=None) -> list:
    """The three best managers: the place against last season's (a newcomer: from the bottom), and the title."""
    n = len(rank)
    prev = prev if prev is not None else getattr(g, "prev_rankings", {}).get(comp.id) or []
    was = {c: i for i, c in enumerate(c for c in prev if c in set(rank))}
    c = []
    for i, club in enumerate(rank):
        exp = was.get(club, n - 2) if was else n / 2
        s = 1.6 * (exp - i) / n + (1.0 if i == 0 else 0) + .6 * (n - i) / n + luck.gauss(0, .15)
        c.append((s, club))
    out = []
    for s, club in sorted(c, reverse=True)[:6]:
        who = coach(g, club, day)
        if who and len(out) < 3:
            out.append([who[0], who[1], club, None])
    return out


# ------------------------------------------------------------------------------------------------ the prizes of the year
def give_year(g, due: list):
    a = state(g)
    of = a["won"].setdefault(g.year, {}).setdefault("YEAR", {"name": "", "base": "YEAR", "list": []})
    have = {x["n"] for x in of["list"]}
    due = [r for r in due if r["n"] not in have]
    out = decide_year(g, due, a, g.year)
    of["list"] += out
    for x in out:
        _record(g, x, g.year, "", "YEAR", 100 if x["by"] in ("France Football", "FIFA", "FIFA / FIFPRO", "European Sports Media") else 60)
    if any(r["by"] == "France Football" for r in due):
        a["led"]["season"], a["coach"]["season"] = {}, {}
    if any(r["w"] == "shoe" for r in due):
        a["shoe"] = {}
    if out:
        _tell(g, out, "", None)


def decide_year(g, due: list, a: dict, year: int, old: int = 0) -> list:
    P, out, order = g.w.players, [], {}
    for r in due:
        w, x = r["w"], {"n": r["n"], "own": r["own"], "w": r["w"], "by": r["by"]}
        led = a["led"]["season" if r["by"] == "France Football" else "year"]
        luck = random.Random(f"{year}|{r['n']}|{len(led)}")
        if w == "coach":
            c = sorted(a["coach"]["season" if r["by"] == "France Football" else "year"].items(), key=lambda e: (-e[1][0], e[0]))
            v = [[mid, e[1], e[2], None] for mid, e in c[:3]]
            x["win"], x["next"] = v[:1], v[1:]
        elif w in ("shoe", "shoebr", "goalsbr"):
            src = a["shoe"] if w == "shoe" else a["bra"]
            i = 0 if w in ("shoe", "goalsbr") else 1
            c = sorted(((e[i], pid) for pid, e in src.items() if pid in P and e[i]), key=lambda e: (-e[0], e[1]))
            if not c:
                continue
            tie = [e for e in c if e[0] == c[0][0]][:3]
            v = [[pid, P[pid].name, src[pid][2] if w == "shoe" else _club_in(P[pid], year), s] for s, pid in c[:len(tie) + 2]]
            x["win"], x["next"] = v[:len(tie)], v[len(tie):]
        else:
            what = w if w in ("goals", "gk") else "best"
            if (id(led), what) not in order:                # everybody in order, once; then the first ones who fit
                score = {"goals": lambda e: e[LGOALS] + .02 * e[PTS], "gk": lambda e: e[KEEPER] + .5 * e[PTS],
                         "best": lambda e: e[PTS]}[what]
                order[id(led), what] = sorted(((score(e), pid) for pid, e in led.items() if e[LAPPS] >= 8 and pid in P),
                                              key=lambda e: (-e[0], e[1]))
            c = []
            for s, pid in order[id(led), what]:
                p = P[pid]
                if w == "gk" and p.position != "GK":
                    continue
                club = _club_in(p, year)
                if _fits(g, r, p, club, p.age and p.age - old):
                    c.append((s if what != "best" else s * luck.gauss(1, .05), pid, p, club, led[pid]))
                    if len(c) >= (12 if w != "xi" else 1500):
                        break
            c.sort(key=lambda e: (-e[0], e[1]))
            if w == "xi":
                x["win"] = _eleven([(s + (e[KEEPER] if p.position == "GK" else 0), p, pid, club) for s, pid, p, club, e in c], SHAPES[w])
                if len(x["win"]) < 11:
                    continue
            else:
                v = [[pid, p.name, club, e[LGOALS] if w == "goals" else None] for _, pid, p, club, e in c[:3]]
                x["win"], x["next"] = v[:1], v[1:]
        if x.get("win"):
            out.append(x)
    return out


def _club_in(p, year: int):
    """His club of a year: today's, or in the past the one he played most for."""
    rows = [r for r in p.seasons or () if r[0] == year]
    if rows and (p.club_id != rows[-1][1] or len(rows) > 1):
        best = max(rows, key=lambda r: r[2] or 0)
        return best[1]
    return rows[0][1] if rows else p.club_id


# ------------------------------------------------------------------------------------------------ the winners
def _record(g, x: dict, year: int, comp: str, cid: str, fame: float, est: bool = False):
    from . import jobs, managers
    pts = round(fame * FAME.get(x["w"], .3), 1)
    for pid, name, club, v in x["win"]:
        entry = [year, club, x["n"], x["own"], comp, cid, pts]
        if x["w"] == "coach":
            who = jobs.career(g) if pid == "ME" else managers.state(g)["people"].get(pid)
            if who is not None:
                who.setdefault("awards", []).append(entry)
                if pid == "ME" and not est:
                    who["prestige"] = round(min(99.0, who["prestige"] + .02 * pts), 1)
                elif pid != "ME" and not est:
                    who["rep"] = round(min(97.0, who["rep"] + .02 * pts), 1)
            continue
        p = g.w.players.get(pid)
        if p is None:
            continue
        if p.awards is None:
            p.awards = []
        p.awards.append(entry)
        if not est:
            p.morale = min(95.0, p.morale + MORALE.get(x["w"], 4))


def fame(p, year: int) -> float:
    """What the prizes of a season add to its record, as titles do (fm/exposure.close_season)."""
    return min(60.0, sum(a[6] for a in p.awards or () if a[0] == year))


def _tell(g, out: list, comp: str, clubs):
    """The inbox: the prizes of a competition the user's club played in, those of the year, and any won by his players."""
    if not g.user:
        return
    from . import messages
    mine = [(x, e) for x in out for e in x["win"] if e[0] == "ME" or x["w"] != "coach" and
            getattr(g.w.players.get(e[0]), "club_id", None) == g.user]
    if not mine and clubs is not None and g.user not in clubs:
        return

    def name(club):
        c = g.w.clubs.get(club)
        if c:
            return c.name
        n = next((n for n in (getattr(g, "nations", None) or {}).values() if n.id == club), None)
        return n.name if n else "?"

    def line(x):
        if x["w"] in SHAPES:
            return f"{x['n']}: " + ", ".join(e[1] for e in x["win"]) + "."
        return f"{x['n']}: " + " / ".join(f"{e[1]} ({name(e[2])})" for e in x["win"]) + "."
    head = []
    solo = [(x, e) for x, e in mine if x["w"] not in SHAPES]
    for x, e in solo:
        head.append(f"You win a prize: {x['n']}." if e[0] == "ME" else f"{e[1]} wins a prize: {x['n']}.")
    for x in out:
        if x["w"] in SHAPES:
            ours = [e[1] for e in x["win"] if any(y is x and e is z for y, z in mine)]
            if ours:
                head.append(f"In the team ({x['n']}): {', '.join(ours)}.")
    first = solo[0][1] if solo else None
    subject = f"Prizes: {comp}" if comp else "The prizes of the year"
    if first:
        subject = f"Your prize: {solo[0][0]['n']}" if first[0] == "ME" else f"A prize for {first[1]}: {solo[0][0]['n']}"
    messages.note(g, "competitions", "\n".join(head + ([""] if head else []) + [line(x) for x in out]), subject=subject,
                  news=False, sender="Competitions")
    g.news.append(f"{g.date}: {subject}.")


# ------------------------------------------------------------------------------------------------ older saves
def ensure(g):
    """Once per save (Game.load): the prizes of the seasons before this existed, and the counts of the competitions under way."""
    if getattr(g, "awards", None) is not None or getattr(g, "live", None) or getattr(g, "replay", None):
        return
    state(g)
    if not getattr(g, "archive", None) and not any(f.played for c in g.comps.values() for f in c.fixtures):
        return
    was = gc.isenabled()
    gc.disable()
    try:
        _rebuild(g)
    except Exception:
        traceback.print_exc()
    finally:
        if was:
            gc.enable()


def _base_mark(p, year: int, g) -> tuple:
    """(matches, his average mark without the goals and assists) of a season, from what the save kept of it."""
    rows = [r for r in p.seasons or () if r[0] == year]
    apps = sum(r[2] or 0 for r in rows)
    goals, assists = sum(r[3] for r in rows), sum(r[4] for r in rows)
    known = [r for r in rows if r[9] and r[2] and not r[10] & 1]
    avg = None
    if known and sum(r[2] for r in known) * 2 >= apps:
        avg = sum(r[9] for r in known) / sum(r[2] for r in known)
        k = sum(r[2] for r in known)
        return apps, avg - (sum(r[3] for r in known) + .5 * sum(r[4] for r in known)) / k
    st = p.season_stats if year == g.year else None
    if st and st.get("apps"):
        avg, apps0, goals, assists = st["rating_sum"] / st["apps"], st["apps"], st["goals"], st["assists"]
        return apps, avg - (goals + .5 * assists) / apps0
    rec = next((r for r in p.record or () if r.get("year") == year), None)
    if rec and 0 < rec.get("perf", 0) < 100 and apps:           # perf = 20 * (average - 5.5) + 2 * goals + assists
        avg = 5.5 + (rec["perf"] - 2 * goals - assists) / 20
        return apps, avg - (goals + .5 * assists) / apps
    return apps, None


def _rebuild(g):
    from . import careers
    from .season import all_titles
    from .web import trophies
    P, a, now = g.w.players, state(g), g.year
    total = {}                                             # (year, club) -> its official matches
    closed = [(comp, f) for comp in getattr(g, "euro_closed", {}).values() for f in comp.fixtures if f.played and f.date]
    for comp, f in [*careers._fixtures(g), *closed]:
        for c in (f.home, f.away):
            total[(f.date.year, c)] = total.get((f.date.year, c), 0) + 1
    squads: dict = {}                                      # (year, club) -> [(player, matches there, mark)]
    for p in P.values():
        for y in {r[0] for r in p.seasons or ()}:
            _, base = _base_mark(p, y, g)
            for r in p.seasons:
                if r[0] == y:
                    squads.setdefault((y, r[1]), []).append((p, r[2] or 0, BASE - .05 if base is None else base))
    names = {k: {p.name: p.id for p, _, _ in v} for k, v in squads.items()}

    def tally(comp, nat=None) -> tuple:
        """The count of a competition, and its last match's marks."""
        t, played, last = {}, {}, None
        for f in comp.fixtures:
            if not f.played or not f.date:
                continue
            y = f.date.year
            for c, ag in ((f.home, f.away_goals), (f.away, f.home_goals)):
                e = played.setdefault((y, c), [0, 0, 0])
                e[0] += 1
                e[1] += not ag
                e[2] += ag
            if last is None or (f.date, f.stage, f.round) >= (last.date, last.stage, last.round):
                last = f
        for (y, c), (n, sheets, against) in played.items():
            for p, apps, base in (nat(c) if nat else squads.get((y, c), ())):
                share = min(1.0, apps / max(1, n if nat else total.get((y, c), n)))
                k = round(n * share)
                if not k:
                    continue
                e = t.setdefault(p.id, [c, 0, 0, 0, 0.0, 0, 0])
                e[CLUB], e[APPS], e[MARKS] = c, e[APPS] + k, e[MARKS] + k * base
                if p.position == "GK":
                    e[SHEETS] += round(sheets * share)
                    e[CONCEDED] += round(against * share)
        who = {c: {p.name: p.id for p, _, _ in nat(c)} for c in {c for _, c in played}} if nat else None
        in_last = {}
        for f in comp.fixtures:
            for ev in f.events if f.played and f.date else ():
                if ev[2] != "goal" or len(ev) > 5 and ev[5] == "OG":
                    continue
                here = who.get(ev[1], {}) if nat else names.get((f.date.year, ev[1]), {})
                for name, i, v in ((ev[3], GOALS, 1.0), (ev[4] if len(ev) > 4 else "", ASSISTS, .5)):
                    pid = here.get(name)
                    if pid:
                        e = t.setdefault(pid, [ev[1], 1, 0, 0, BASE, 0, 0])
                        e[i] += 1
                        e[MARKS] += v
                        if f is last:
                            in_last[pid] = in_last.get(pid, 0) + v
        marks = {}
        if last is not None:
            luck = random.Random(f"{comp.id}|{last.date}")
            for c, gf, ga in ((last.home, last.home_goals, last.away_goals), (last.away, last.away_goals, last.home_goals)):
                for pid in sorted((k for k, e in t.items() if e[CLUB] == c), key=lambda k: (-t[k][APPS], k))[:13]:
                    marks[pid] = BASE + .25 * max(-2, min(2, gf - ga)) + in_last.get(pid, 0) + luck.gauss(0, .3)
        return t, marks

    def nation(t, y):
        by_id = {n.id: n.name for n in g.nations.values()}

        def of(c):
            ps = [P[i] for i in t.squads.get(by_id.get(c), ()) if i in P]
            n = sum(1 for f in t.comp.fixtures if f.played and c in (f.home, f.away))
            best, keeper = {p.id for p in sorted(ps, key=lambda p: -p.rating)[:14]}, max(
                (p for p in ps if p.position == "GK"), key=lambda p: p.rating, default=None)
            return [(p, n if p is keeper or p.id in best and p.position != "GK" else 0, _base_mark(p, y, g)[1] or BASE) for p in ps]
        return of

    def account(acc, comp, t, w, share=1.0):
        for pid, e in t.items():
            mark = e[MARKS] / e[APPS]
            _add(acc, pid, share * w * .85 * e[APPS] * (mark - BASE + POS[P[pid].position] / 2),
                 round(share * e[GOALS]) if w >= .4 else 0, share * w * (e[APPS] - .6 * e[CONCEDED]) if P[pid].position == "GK" else 0.0,
                 round(share * e[APPS]))

    seasons = [(y, list(arc["comps"].values())) for y, arc in sorted(getattr(g, "archive", {}).items()) if y != now]
    seasons.append((now, [*getattr(g, "euro_closed", {}).values(), *g.comps.values()]))        # (one id twice: Europe's)
    ranks = {}
    due_now = f"{g.date.month:02d}-{g.date.day:02d}"
    for y, comps in seasons:
        led, coaches, bra, shoe = {}, {}, {}, {}
        won = {}
        for comp in comps:
            cid = comp.id
            if not official(comp) or not any(f.played for f in comp.fixtures):
                continue
            t, last = tally(comp)
            over = comp.finished()
            days = [f.date for f in comp.fixtures if f.played and f.date]
            day = max(days)
            w = weight(g, comp)
            if over:
                account(led, comp, t, w)
                _shoe(g, comp, t, shoe)
            else:                                           # Europe's season under way: this year's part of it counts
                comp.award_tally, comp.award_last = t, last
                account(led, comp, t, w)
                account(a["led"]["season"], comp, t, w, .5 if due_now > "10-27" else 1.0)
            for key, _, club in all_titles({cid: comp}):
                if club:
                    _title([led], [coaches], t, club, w * (.5 if "#" in key else 1), coach(g, club, day))
            for pid, e in t.items():
                if e[GOALS] and _country(g, e[CLUB]) == "Brazil":
                    _brazil(bra, cid, pid, e[GOALS])
            rows = section(g, comp) if over else []
            if rows:
                out = decide(g, comp, rows, t, last, y, est=True, old=now - y, day=day, prev=ranks.get(cid, []))
                if out:
                    won[cid] = {"name": trophies._strip_year(comp.name), "base": cid, "list": out, "est": True}
                ranks[cid] = comp.ranking()
        for t0 in getattr(g, "intl", {}).values():
            if t0.year != y or not any(f.played for f in t0.comp.fixtures):
                continue
            t, last = tally(t0.comp, nation(t0, y))
            w = weight(g, t0.comp, t0.k)
            account(led, t0.comp, t, w)
            if not t0.done:
                t0.comp.award_tally, t0.comp.award_last = t, last
                continue
            champ = t0.comp.champion()
            if champ:
                _title([led], [], t, champ, w, None)
            out = decide(g, t0.comp, section(g, t0.comp, t0.base), t, last, y, est=True, old=now - y)
            if out:
                won[t0.id] = {"name": trophies._strip_year(t0.name), "base": t0.base, "list": out, "est": True}
        src = {"led": {"season": led, "year": led}, "coach": {"season": coaches, "year": coaches}, "bra": bra, "shoe": shoe}
        due = [r for r in year_book(g) if y < now or r.get("on", "07-01") < due_now]
        if y == now:
            a["led"]["year"], a["coach"]["year"], a["bra"] = led, coaches, bra
            if due_now < "07-01":
                a["shoe"] = shoe
            if due_now <= "10-27":
                a["led"]["season"], a["coach"]["season"] = {k: list(v) for k, v in led.items()}, {k: list(v) for k, v in coaches.items()}
        out = decide_year(g, due, src, y, old=now - y)
        if out:
            won["YEAR"] = {"name": "", "base": "YEAR", "list": out, "est": True}
        if won:
            a["won"][y] = won
        for cid, d in won.items():
            comp = next((c for c in comps if c.id == cid), None)
            f = 100 if cid == "YEAR" or comp is None else 85 * min(1.0, weight(g, comp)) ** .5
            for x in d["list"]:
                _record(g, x, y, d["name"], cid, f, est=True)


# ------------------------------------------------------------------------------------------------ reading
def _entry(g, x: dict, club_json) -> dict:
    def one(e):
        pid, name, club, v = e
        p = g.w.players.get(pid)
        return {"id": pid, "name": name, "club": club_json(club) if club else None, "v": v,
                "mine": pid == "ME" or bool(p is not None and g.user and p.club_id == g.user), "gone": pid != "ME" and p is None}
    return {"n": x["n"], "own": x["own"], "w": x["w"], "by": x["by"], "unit": UNIT.get(x["w"], ""),
            "win": [one(e) for e in x["win"]], "next": [one(e) for e in x.get("next") or ()]}


def _regions(g, y: int, region_of) -> dict:
    """{competition id: (region, name, the competition if it is under way)} of a season's prizes."""
    won, out = state(g)["won"].get(y, {}), {}
    arc = (getattr(g, "archive", {}).get(y) or {}).get("comps", {}) if y != g.year else {}
    comps = {**getattr(g, "euro_closed", {}), **g.comps} if y == g.year else arc
    for cid, d in won.items():
        if cid == "YEAR":
            continue
        comp = comps.get(cid)
        out[cid] = (region_of(comp) if comp is not None else "National teams", d["name"], None)
    if y == g.year:
        for cid, comp in g.comps.items():
            if getattr(comp, "award_tally", None) and section(g, comp):
                # (Europe's new season, while the year holds the prizes of the one that ended in the summer)
                out[cid + "~" if cid in won else cid] = (region_of(comp), comp.name, comp)
        for t in getattr(g, "intl", {}).values():
            if t.year == y and t.id not in won and getattr(t.comp, "award_tally", None):
                out[t.id] = ("National teams", t.name, t.comp)
    return out


def page(g, year, region, region_of, club_json) -> dict:
    """The Prizes page: the prizes of the year, and those of one country's competitions (the race, while one is being played)."""
    a = state(g)
    years = sorted({*a["won"], g.year}, reverse=True)
    y = int(year) if year and int(year) in years else g.year if g.year in a["won"] or len(years) == 1 else years[0]
    where = _regions(g, y, region_of)
    regions = sorted({r for r, _, _ in where.values()})
    home = g.w.clubs[g.user].country if g.user in g.w.clubs else None
    if region not in regions:
        region = home if home in regions else regions[0] if regions else ""
    won, comps = a["won"].get(y, {}), []
    from . import exposure
    for cid, (r, name, comp) in where.items():
        if r != region:
            continue
        if comp is None:
            lst, est = won[cid]["list"], bool(won[cid].get("est"))
        else:
            t = next((t for t in getattr(g, "intl", {}).values() if t.id == cid), None)
            rows = [x for x in section(g, comp, t.base if t else None) if x["w"] not in ("coach", "final", *SHAPES)]
            lst, est = decide(g, comp, rows, comp.award_tally, {}, y), False
        cid = cid.rstrip("~")
        level = exposure.TITLE_POINTS.get(cid) or exposure.league_prestige(cid, g.w.comps.get(cid)) or 1
        mine = g.user in (getattr(comp or g.comps.get(cid), "clubs", ()) or ())
        comps.append({"id": cid, "name": name, "open": comp is not None, "est": est, "mine": mine, "level": level,
                      "list": [_entry(g, x, club_json) for x in lst]})
    comps.sort(key=lambda c: (not c["mine"], -c["level"], c["name"]))
    yr = won.get("YEAR") or {"list": []}
    first = min((k for k, v in a["won"].items() if not all(d.get("est") for d in v.values())), default=a["from"])
    return {"years": years, "year": y, "regions": regions, "region": region, "home": home, "comps": comps, "from": first,
            "est": any(c["est"] for c in comps) or bool(yr.get("est")), "world": [_entry(g, x, club_json) for x in yr["list"]]}


def table(g, cid: str, year: int, club_json) -> list:
    """A finished competition's prizes, for its page (Tables)."""
    d = state(g)["won"].get(year, {}).get(cid)
    return [_entry(g, x, club_json) for x in d["list"]] if d else []


def past(g, cid: str, name: str, by: str, club_json) -> dict:
    """Every winner of a prize since the career began, newest first."""
    out, comp = [], ""
    for y, won in sorted(state(g)["won"].items(), reverse=True):
        for k, d in won.items():
            if k == cid or d.get("base") == cid:
                comp = d["name"]
                for x in d["list"]:
                    if x["n"] == name and x["by"] == by:
                        e = _entry(g, x, club_json)
                        out.append({"year": y, "win": e["win"], "unit": e["unit"], "xi": x["w"] in SHAPES})
    return {"name": name, "comp": comp, "by": by, "years": out}


def of(p) -> list:
    """A player's (or a manager's) prizes for his card, newest first, the greatest of a season before the others."""
    lst = (p.get("awards") if isinstance(p, dict) else getattr(p, "awards", None)) or ()
    return [{"year": e[0], "club": e[1], "n": e[2], "own": e[3], "comp": e[4], "competitionId": e[5], "fame": e[6]}
            for e in sorted(lst, key=lambda e: (-e[0], -e[6]))]
