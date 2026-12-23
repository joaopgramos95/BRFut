"""Generational teams: the great sides of the save, the user's and the world's, each with its own page.

A club's season is weighed by its titles:
  top league 5, second tier 2.5, lower 1.5; the main continental cup (Champions League, Libertadores, ...) 6, the
  other continental cups 3.5; world titles 5; national cups 2.5; state championships 1.5; super cups 0.8.
A good season weighs at least 2.5; good seasons no more than two years apart make an era. An era of the user's
(the user in charge at the end of each of its seasons) is a great team from a weight of 4 (taking a small club up
counts); the world's great teams need 15 and two major titles (top league, main continental cup, world title), or
one season of three titles worth 13 (a treble).

Its page (from the archive and the players' season records, which reach back seven seasons): the most-used eleven
and its shape, the next men in, the mainstay (most seasons as a regular), the top scorers, the record in every
competition, the season-by-season titles and league finishes, how many played for their country, and where each of
them is now. From now on each great team's squad is kept at the end of every season with its ratings (h["squads"]).
"""
from __future__ import annotations

import traceback

from . import history as H

GOOD = 2.5
USER_MIN = 4.0
WORLD_MIN, WORLD_MAJORS = 15.0, 2
TREBLE = 13.0
WORLD_LIST = 24
MAJOR = 5.0
SHAPES = ((4, 4, 2), (4, 3, 3), (4, 5, 1), (3, 5, 2), (5, 3, 2), (3, 4, 3), (5, 4, 1), (4, 2, 4))
MAIN_CUPS = ("Champions League", "Libertadores", "Champions Cup", "CAF Champions", "AFC Champions League Elite")


def _h(g):
    h = H.state(g)
    h.setdefault("squads", {})
    h.setdefault("teams_posted", {})
    return h


def weight(g, cid: str, kind: str, name: str) -> float:
    if kind == "league":
        info = g.w.comps.get(cid)
        tier = getattr(info, "tier", 1) or 1
        return 5.0 if tier == 1 else 2.5 if tier == 2 else 1.5
    if kind == "continental":
        return 6.0 if any(k in (name or "") for k in MAIN_CUPS) else 3.5
    if kind == "world":
        return 5.0
    if kind == "cup":
        return 2.5
    if kind == "state":
        return 1.5
    if kind == "super":
        return 0.8
    return 1.0


def _comp_name(g, cid, hy) -> str:
    from .web import trophies
    return trophies._strip_year(trophies.comp_name(g, cid, hy))


def seasons(g) -> dict:
    """{club: {year: [(comp id, name, weight)]}} of every finished season."""
    out = {}
    for hy in getattr(g, "history", []) or []:
        y = hy.get("year")
        kinds = hy.get("kinds") or {}
        for cid, club in (hy.get("champions") or {}).items():
            if not club or str(club).startswith("NAT:") or str(cid).startswith("U20-"):
                continue
            name = _comp_name(g, cid, hy)
            out.setdefault(club, {}).setdefault(y, []).append((cid, name, weight(g, cid, kinds.get(cid, ""), name)))
    return out


def _held(spells, club, y) -> bool:
    return any(s["club"] == club and s["from"] <= f"{y}-12-01" and (s["to"] or "9999") >= f"{y}-12-31" for s in spells)


MAX_ERA = 6                # a generation: a longer run of titles is split at its weakest season


def _eras(years: dict, allowed=None) -> list:
    score = lambda y: sum(t[2] for t in years.get(y, []))
    good = sorted(y for y in years if score(y) >= GOOD and (allowed is None or y in allowed))
    out, cur = [], []
    for y in good:
        if cur and y - cur[-1] > 2:
            out.append(cur)
            cur = []
        cur.append(y)
    if cur:
        out.append(cur)
    done = []
    while out:
        e = out.pop()
        if e[-1] - e[0] + 1 <= MAX_ERA:
            done.append(e)
            continue
        inner = range(e[0] + 2, e[-1] - 1)          # split at the weakest season, never right at an end
        cut = min(inner, key=lambda y: (score(y), -abs(y - (e[0] + e[-1]) / 2)))
        left, right = [y for y in e if y < cut], [y for y in e if y > cut]
        out += [x for x in (left, right) if x]
    return sorted(done)


def poss(name: str) -> str:
    return name + ("'" if name.endswith("s") else "'s")


def _name_era(club_name, ys, titles) -> str:
    y1, y2 = ys[0], ys[-1]
    main = next((t[1] for t in titles if t[2] >= 6.0), None)          # the main continental cup
    if y2 - y1 < 2 and main:
        return f"{club_name}, {main} winners, {y1}" + (f"–{y2}" if y2 != y1 else "")
    if y2 - y1 >= 2:
        return f"{poss(club_name)} golden generation, {y1}–{y2}"
    if y1 != y2:
        return f"{club_name}, {y1}–{y2}"
    n = len(titles)
    return (f"{poss(club_name)} treble winners of {y1}" if n >= 3 else f"{poss(club_name)} double winners of {y1}" if n == 2
            else f"{club_name}, {y1}")


def teams(g) -> dict:
    """{"mine": [...], "world": [...]}: every great team, newest first."""
    spells = H._spells(g)
    mine_clubs = {s["club"] for s in spells}
    out = {"mine": [], "world": []}
    for club, years in seasons(g).items():
        cname = H._name(g, club)
        if club in mine_clubs:
            held = {y for y in years if _held(spells, club, y)}
            for ys in _eras(years, held):
                titles = [(y, t[1], t[2]) for y in ys for t in years[y]]
                score = sum(t[2] for t in titles)
                if score >= USER_MIN:
                    out["mine"].append(_era(g, club, cname, ys, titles, score, True))
        for ys in _eras(years):
            titles = [(y, t[1], t[2]) for y in ys for t in years[y]]
            score = sum(t[2] for t in titles)
            majors = sum(1 for t in titles if t[2] >= MAJOR)
            treble = any(len(years[y]) >= 3 and sum(t[2] for t in years[y]) >= TREBLE for y in ys)
            if (score >= WORLD_MIN and majors >= WORLD_MAJORS) or treble:
                e = _era(g, club, cname, ys, titles, score, False)
                if club in mine_clubs and any(_held(spells, club, y) for y in ys):
                    e["yours"] = True
                out["world"].append(e)
    out["mine"].sort(key=lambda e: (-e["to"], -e["score"]))
    from . import economy                 # the world's: weighed by how big the league is (its wages)
    for e in out["world"]:
        lvl = economy.level(g, e["club"])[1]
        e["rank"] = round(e["score"] * (0.35 + 0.65 * min(1.0, lvl / 1.0e6)), 1)
    out["world"].sort(key=lambda e: -e["rank"])
    out["world"] = out["world"][:WORLD_LIST]
    return out


def _era(g, club, cname, ys, titles, score, mine) -> dict:
    return {"id": f"{club}|{ys[0]}|{ys[-1]}", "club": club, "club_name": cname, "from": ys[0], "to": ys[-1],
            "name": _name_era(cname, ys, titles),
            "titles": [{"year": y, "comp": n} for y, n, _ in titles], "score": round(score, 1), "mine": mine,
            "majors": sum(1 for t in titles if t[2] >= MAJOR)}


# ------------------------------------------------------------------------------------------------ a team's page
def _members(g, club, years) -> dict:
    """pid -> {share (summed), seasons as a regular, years} from the players' season records."""
    out = {}
    ys = set(years)
    for p in g.w.players.values():
        for r in p.record or []:
            if r.get("club") != club or r.get("year") not in ys:
                continue
            share = r.get("share") or 0.0
            if share < 0.2:
                continue
            m = out.setdefault(p.id, {"share": 0.0, "regular": 0, "years": []})
            m["share"] += share
            m["regular"] += 1 if share >= 0.5 else 0
            m["years"].append(r["year"])
    return out


def _eleven(g, members: dict):
    """(shape "4-4-2", eleven pids by line, the rest by share) from the summed shares."""
    by = {"GK": [], "DF": [], "MF": [], "FW": []}
    for pid, m in sorted(members.items(), key=lambda kv: -kv[1]["share"]):
        p = g.w.players.get(pid)
        if p and p.position in by:
            by[p.position].append(pid)
    best, pick = -1.0, None
    for shape in SHAPES:
        lines = {"GK": by["GK"][:1], "DF": by["DF"][:shape[0]], "MF": by["MF"][:shape[1]], "FW": by["FW"][:shape[2]]}
        if sum(len(v) for v in lines.values()) < 11:
            continue
        total = sum(members[x]["share"] for v in lines.values() for x in v)
        if total > best:
            best, pick = total, ("-".join(map(str, shape)), lines)
    if pick is None:
        return None, {}, []
    xi = {x for v in pick[1].values() for x in v}
    rest = [pid for pid, _ in sorted(members.items(), key=lambda kv: -kv[1]["share"]) if pid not in xi]
    return pick[0], pick[1], rest


def _results(g, club, years) -> dict:
    rec = {"played": 0, "won": 0, "drawn": 0, "lost": 0, "gf": 0, "ga": 0}
    scorers, finish = {}, {}
    for y in years:
        comps = (g.archive.get(y) or {}).get("comps", {})
        for comp in comps.values():
            if str(getattr(comp, "id", "")).startswith("U20-"):
                continue
            mine = False
            for f in getattr(comp, "fixtures", []) or []:
                if not f.played or club not in (f.home, f.away):
                    continue
                mine = True
                gf, ga = (f.home_goals, f.away_goals) if f.home == club else (f.away_goals, f.home_goals)
                rec["played"] += 1
                rec["gf"] += gf
                rec["ga"] += ga
                rec["won" if gf > ga else "lost" if gf < ga else "drawn"] += 1
                for e in f.events or ():
                    if len(e) >= 4 and e[2] == "goal" and e[1] == club and (len(e) < 6 or e[5] != "OG"):
                        scorers[e[3]] = scorers.get(e[3], 0) + 1
            if mine and getattr(comp, "kind", "") == "league" and y not in finish:
                try:
                    rank = comp.ranking()
                    finish[y] = {"comp": _comp_name(g, comp.id, {}), "pos": rank.index(club) + 1}
                except (ValueError, Exception):
                    pass
    return {"record": rec, "scorers": sorted(scorers.items(), key=lambda kv: -kv[1])[:5], "finish": finish}


def page(g, team_id: str) -> dict | None:
    """One great team in full."""
    try:
        club, y1, y2 = team_id.rsplit("|", 2)
        y1, y2 = int(y1), int(y2)
    except ValueError:
        return None
    all_ = teams(g)
    era = next((e for k in ("mine", "world") for e in all_[k] if e["id"] == team_id), None)
    if era is None:
        return None
    years = list(range(y1, y2 + 1))
    members = _members(g, club, years)
    shape, lines, rest = _eleven(g, members)
    snap = {}
    for y in years:
        for row in (_h(g)["squads"].get(str(y), {}).get(club) or []):
            snap.setdefault(row[0], []).append(row[2])
    caps = getattr(g, "caps", {}) or {}
    P = g.w.players

    def who(pid):
        p = P.get(pid)
        m = members.get(pid, {})
        then = snap.get(pid)
        return {"pid": pid, "name": p.name if p else "?", "pos": p.position if p else "",
                "seasons": len(m.get("years", [])), "regular": m.get("regular", 0),
                "rating_then": round(max(then), 1) if then else None,
                "rating_now": round(p.rating, 1) if p and not p.retired else None,
                "now": "retired" if p and p.retired else H._name(g, p.club_id) if p and p.club_id else "free agent",
                "with_you": bool(p and g.user and p.club_id == g.user),
                "caps": (caps.get(pid) or {}).get("caps", 0)}
    res = _results(g, club, years)
    mainstay = max(members.items(), key=lambda kv: (kv[1]["regular"], kv[1]["share"]))[0] if members else None
    out = dict(era)
    out.update({
        "shape": shape, "eleven": {k: [who(x) for x in v] for k, v in lines.items()} if lines else None,
        "bench": [who(x) for x in rest[:6]], "mainstay": who(mainstay) if mainstay else None,
        "members": len(members), "internationals": sum(1 for pid in members if (caps.get(pid) or {}).get("caps", 0) > 0),
        "record": res["record"], "scorers": [{"name": n, "goals": k} for n, k in res["scorers"]],
        "seasons": [{"year": y, "titles": [t["comp"] for t in era["titles"] if t["year"] == y],
                     "finish": res["finish"].get(y)} for y in years],
        "lineups_known": bool(members), "ratings_known": bool(snap),
        "manager": _manager_name(g) if era["mine"] else None,
    })
    if era["mine"] and g.user:
        out["compare"] = compare(g, out)
    return out


def _manager_name(g) -> str:
    from . import jobs
    return jobs.career(g).get("name") or "João Ramos"


def compare(g, era) -> dict | None:
    """The user's current season against this team: points per match, goals, titles a season."""
    rec = {"played": 0, "won": 0, "drawn": 0, "gf": 0, "ga": 0}
    for comp in g.comps.values():
        for f in getattr(comp, "fixtures", []) or []:
            if not f.played or g.user not in (f.home, f.away):
                continue
            gf, ga = (f.home_goals, f.away_goals) if f.home == g.user else (f.away_goals, f.home_goals)
            rec["played"] += 1
            rec["gf"] += gf
            rec["ga"] += ga
            rec["won"] += gf > ga
            rec["drawn"] += gf == ga
    if not rec["played"] or not era["record"]["played"]:
        return None
    e = era["record"]
    ppg = lambda r: (3 * r["won"] + r["drawn"]) / r["played"]
    squad = sorted((p.rating for p in g.w.squad(g.user)), reverse=True)[:11]
    return {"now": {"club": H._name(g, g.user), "year": g.year, "played": rec["played"], "ppg": round(ppg(rec), 2),
                    "gf": round(rec["gf"] / rec["played"], 2), "ga": round(rec["ga"] / rec["played"], 2),
                    "xi": round(sum(squad) / len(squad), 1) if squad else None},
            "then": {"ppg": round(ppg(e), 2), "gf": round(e["gf"] / e["played"], 2), "ga": round(e["ga"] / e["played"], 2),
                     "titles_per_season": round(len(era["titles"]) / (era["to"] - era["from"] + 1), 1)}}


# ------------------------------------------------------------------------------------------------ the season's end
def on_season_end(g):
    """Keep the squads of the season's great teams (with ratings), and tell the user when his team becomes one."""
    try:
        _on_season_end(g)
    except Exception:
        traceback.print_exc()


def _on_season_end(g):
    h = _h(g)
    t = teams(g)
    keep = {e["club"] for k in ("mine", "world") for e in t[k] if e["to"] == g.year}
    if g.user:
        keep.add(g.user)
    for hy in (getattr(g, "history", []) or [])[-1:]:
        if hy.get("year") == g.year:
            keep |= {c for cid, c in (hy.get("champions") or {}).items()
                     if (hy.get("kinds") or {}).get(cid) in ("league", "continental", "world")}
    snap = {}
    for club in keep:
        c = g.w.clubs.get(club)
        if c is None or club.startswith("NAT:"):
            continue
        rows = []
        for pid in c.player_ids:
            p = g.w.players[pid]
            r = next((r for r in reversed(p.record or []) if r.get("year") == g.year and r.get("club") == club), None)
            if r and (r.get("share") or 0) >= 0.2:
                rows.append([pid, p.position, round(p.rating, 1), round(r["share"], 2)])
        if rows:
            snap[club] = rows
    h["squads"][str(g.year)] = snap
    for e in t["mine"]:
        if e["to"] != g.year:
            continue
        status = "golden" if e["to"] - e["from"] >= 2 else "great"
        k = f"{e['club']}|{e['from']}|{status}"
        if k in h["teams_posted"]:
            continue
        h["teams_posted"][k] = g.year
        titles = ", ".join(f"{x['comp']} {x['year']}" for x in e["titles"])
        from . import messages
        if status == "golden":
            text = (f"Supporters have started calling it {e['name']}. Under you, {e['club_name']} have won {titles}. "
                    f"This squad is already part of the club's history; its page is in your History.")
            subject = f"A golden generation: {e['club_name']}"
        else:
            text = (f"{e['name']}: {titles}. The club's historians are adding this team to the great sides of "
                    f"{e['club_name']}'s history. Its page is in your History.")
            subject = f"A team for the history books: {e['club_name']}"
        messages.note(g, "history", text, subject=subject, news=False, sender="Club historian")


def seed(g):
    """Older saves: the user's great teams that already exist are known, without notes."""
    h = _h(g)
    if h.get("teams_seeded"):
        return
    h["teams_seeded"] = g.date.isoformat()
    for e in teams(g)["mine"]:
        status = "golden" if e["to"] - e["from"] >= 2 else "great"
        h["teams_posted"][f"{e['club']}|{e['from']}|{status}"] = e["to"]
