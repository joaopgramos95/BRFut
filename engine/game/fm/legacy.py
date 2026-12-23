"""Legacy: the user's hall of fame, the players he brought through (his protégés), and every club's legends.

Kept in g.hist (fm/history.py):
  clubs     {club: {pid: [apps, goals, assists, regular seasons, first year, last year, titles, estimated]}}: what each
            player did for each club, added at every season's end (on_season_end). Seasons before this was kept are
            rebuilt once from the archive and the players' records (backfill): goals exactly (by name), appearances
            estimated from the share of minutes (those tallies are marked estimated).
  tiers     {club|pid: tier} the legend tier last announced (each step announced once, for the user's club only).
  proteges  {pid: {club, year, how}} the players who came through under the user, recomputed weekly.
  posted    shared with fm/history.py: notes already sent.

Nothing here may break a day or a season's end: the entry points swallow their own errors.
"""
from __future__ import annotations

import traceback
from datetime import date

from . import history as H

TIERS = [(560, "Legend"), (420, "Icon"), (340, "Hero")]
MIN_SEASONS = 4            # no tier before this many seasons at the club
STAR = 84                  # a protégé reaching this rating: the interview
BIG_MOVE = 25_000_000      # a protégé sold for at least this: the note


def _state(g):
    h = H.state(g)
    h.setdefault("clubs", {})
    h.setdefault("tiers", {})
    return h


def score(e) -> float:
    apps, goals, assists, regular, first, last, titles = e[:7]
    return apps + 1.2 * goals + 0.4 * assists + 12 * regular + 8 * min(titles, 12)


def tier(e) -> str | None:
    if e[5] - e[4] + 1 < MIN_SEASONS:
        return None
    s = score(e)
    for t, name in TIERS:
        if s >= t:
            return name
    return None


# ------------------------------------------------------------------------------------------------ season's end
def on_season_end(g, champions: dict):
    try:
        _season_end(g, champions)
    except Exception:
        traceback.print_exc()


def _season_end(g, champions):
    h = _state(g)
    if not h.get("legacy_backfilled"):
        backfill(g)
    T, year = h["clubs"], g.year
    won = {}
    for w in champions.values():
        won[w] = won.get(w, 0) + 1
    P = g.w.players
    for c in g.w.clubs.values():
        for pid in c.player_ids:
            p = P.get(pid)
            st = getattr(p, "season_stats", None) if p is not None else None
            if not st or not st.get("apps"):
                continue
            rec = p.record[-1] if p.record and p.record[-1].get("year") == year and p.record[-1].get("club") == c.id else None
            share = rec["share"] if rec else 0.0
            e = T.setdefault(c.id, {}).setdefault(pid, [0, 0, 0, 0, year, year, 0, 0])
            e[0] += st["apps"]
            e[1] += st["goals"]
            e[2] += st["assists"]
            e[3] += 1 if share >= 0.5 else 0
            e[4], e[5] = min(e[4], year), max(e[5], year)
            e[6] += won.get(c.id, 0) if share >= 0.3 else 0
    _prune(g)
    _announce(g)


def _prune(g):
    """Small tallies of players no longer at the club go: they can never make a legend (the save stays small)."""
    P = g.w.players
    for club, t in _state(g)["clubs"].items():
        for pid in [pid for pid, e in t.items() if score(e) < 80 and (P.get(pid) is None or P[pid].club_id != club)]:
            del t[pid]


def _announce(g, silent: bool = False):
    """A player of the user's club steps up a tier (Hero, Icon, Legend): the club historian says so, once."""
    h = _state(g)
    if not g.user:
        return
    from . import messages
    for pid, e in h["clubs"].get(g.user, {}).items():
        t = tier(e)
        key = f"{g.user}|{pid}"
        if t is None or h["tiers"].get(key) == t:
            continue
        old = h["tiers"].get(key)
        h["tiers"][key] = t
        p = g.w.players.get(pid)
        if silent or p is None or p.club_id != g.user or (old and [x for _, x in TIERS].index(old) <= [x for _, x in TIERS].index(t)):
            continue
        club = g.w.clubs[g.user].name
        what = {"Hero": f"a hero of {club}", "Icon": f"an icon of {club}", "Legend": f"a legend of {club}"}[t]
        messages.note(g, "history", f"{p.name} is now {what}: {e[0]} appearances, {e[1]} goals over "
                      f"{e[5] - e[4] + 1} seasons{', ' + str(e[6]) + ' titles' if e[6] else ''}. His name will be "
                      f"spoken in this stadium for a long time.", subject=f"{p.name}: {what}", news=False,
                      sender="Club historian")


# ------------------------------------------------------------------------------------------------ older seasons
def backfill(g):
    h = _state(g)
    h["legacy_backfilled"] = True
    try:
        _backfill(g, h)
    except Exception:
        traceback.print_exc()


def _backfill(g, h):
    T = h["clubs"]
    seasons = {y: a["comps"] for y, a in getattr(g, "archive", {}).items() if y < g.year}
    goals, nmatch = {}, {}
    for year, comps in seasons.items():
        for comp in comps.values():
            if str(comp.id).startswith("U20-"):
                continue
            for f in getattr(comp, "fixtures", []):
                if not f.played:
                    continue
                for cid in (f.home, f.away):
                    nmatch[(year, cid)] = nmatch.get((year, cid), 0) + 1
                for e in f.events:
                    if e[2] == "goal" and e[1]:
                        k = (year, e[1], e[3])
                        goals[k] = goals.get(k, 0) + 1
    champs = {}
    for hy in getattr(g, "history", []):
        for w in (hy.get("champions") or {}).values():
            champs[(hy["year"], w)] = champs.get((hy["year"], w), 0) + 1
    covered = set()
    P = g.w.players
    for p in P.values():
        for r in p.record or []:
            y, club = r.get("year"), r.get("club")
            if y not in seasons or not club:
                continue
            share = r.get("share") or 0.0
            n = nmatch.get((y, club), 0)
            apps = round(n * min(1.0, share * 0.75))
            gl = goals.get((y, club, p.name), 0)
            if not apps and not gl:
                continue
            covered.add((y, club, p.name))
            e = T.setdefault(club, {}).setdefault(p.id, [0, 0, 0, 0, y, y, 0, 1])
            e[0] += apps
            e[1] += gl
            e[3] += 1 if share >= 0.5 else 0
            e[4], e[5] = min(e[4], y), max(e[5], y)
            e[6] += champs.get((y, club), 0) if share >= 0.3 else 0
            e[7] = 1
    # goals of the seasons before the players' records reach back: by name, when the name points to one player
    by_name = {}
    for p in P.values():
        by_name.setdefault(p.name, []).append(p)
    for (y, club, name), n in goals.items():
        if (y, club, name) in covered:
            continue
        cands = by_name.get(name, [])
        if len(cands) > 1:
            cands = [p for p in cands if club in (p.club_id, p.youth_club) or any(r.get("club") == club for r in p.record or [])]
        if len(cands) != 1:
            continue
        p = cands[0]
        e = T.setdefault(club, {}).setdefault(p.id, [0, 0, 0, 0, y, y, 0, 1])
        e[1] += n
        e[4], e[5] = min(e[4], y), max(e[5], y)
        e[7] = 1
    _prune(g)
    _announce(g, silent=True)               # the tiers reached before today: no notes for them


# ------------------------------------------------------------------------------------------------ reading
def legends(g, club: str, n: int = 12) -> list:
    h = _state(g)
    if not h.get("legacy_backfilled"):
        backfill(g)
    out = []
    for pid, e in h["clubs"].get(club, {}).items():
        t = tier(e)
        if t is None:
            continue
        p = g.w.players.get(pid)
        if p is None:
            continue
        out.append({"pid": pid, "name": p.name, "pos": p.position, "tier": t, "score": round(score(e)),
                    "apps": e[0], "goals": e[1], "assists": e[2], "regular": e[3], "from": e[4], "to": e[5],
                    "titles": e[6], "estimated": bool(e[7]), "here": p.club_id == club and not p.retired,
                    "retired": bool(p.retired), "now": p.club_id})
    out.sort(key=lambda x: -x["score"])
    return out[:n]


def legend_of(g, club: str, pid: str):
    e = _state(g)["clubs"].get(club, {}).get(pid)
    return (tier(e), e) if e and tier(e) else (None, e)


# ------------------------------------------------------------------------------------------------ the hall of fame
def _user_matches(g) -> list:
    return sorted((m for m in H.state(g)["matches"].values() if m.get("user") is not None), key=lambda m: m["date"])


def _persp(m):
    k = m["user"]
    gf, ga = (m["hg"], m["ag"]) if k == 0 else (m["ag"], m["hg"])
    w = H._winner(m)
    res = "W" if w == k else "L" if w is not None else "D"
    if m.get("pens") and gf == ga:
        res = "W" if w == k else "L"
    return gf, ga, res, (m["away_name"] if k == 0 else m["home_name"])


def records(g) -> dict:
    ms = _user_matches(g)
    if not ms:
        return {}
    rows = [(m,) + _persp(m) for m in ms]
    brief = lambda m: {"id": m["id"], "date": m["date"], "comp": m["comp_name"], "club": m.get("manager_club"),
                       "score": f"{m['hg']}–{m['ag']}", "home": m["home_name"], "away": m["away_name"]}
    win = max((r for r in rows if r[3] == "W" and r[1] > r[2]), key=lambda r: (r[1] - r[2], r[1]), default=None)
    loss = max((r for r in rows if r[3] == "L" and r[2] > r[1]), key=lambda r: (r[2] - r[1], r[2]), default=None)

    # runs: within one club (a new job starts a new run)
    def run_at(ok):
        best, cur, start, prev = (0, None, None), 0, None, None
        for m, gf, ga, res, _ in rows:
            club = m.get("manager_club")
            if club != prev:
                cur, start = 0, None
            prev = club
            if ok(res):
                if cur == 0:
                    start = m
                cur += 1
                if cur > best[0]:
                    best = (cur, start, m)
            else:
                cur = 0
        return best
    wins = run_at(lambda r: r == "W")
    unbeaten = run_at(lambda r: r != "L")
    seasons = {}
    for m, gf, ga, res, _ in rows:
        k = (m["year"], m.get("manager_club"))
        s = seasons.setdefault(k, [0, 0, 0, 0, 0])
        s[{"W": 0, "D": 1, "L": 2}[res]] += 1
        s[3] += gf
        s[4] += ga
    best_season = max(((k, s) for k, s in seasons.items() if sum(s[:3]) >= 15),
                      key=lambda x: (3 * x[1][0] + x[1][1]) / sum(x[1][:3]), default=None)
    scorers, season_sc, hat = {}, {}, 0
    for m, gf, ga, res, _ in rows:
        club = m.get("manager_club")
        per = {}
        for e in m["events"]:
            if e[2] == "goal" and e[1] == club:
                scorers[e[3]] = scorers.get(e[3], 0) + 1
                k = (m["year"], club, e[3])
                season_sc[k] = season_sc.get(k, 0) + 1
                per[e[3]] = per.get(e[3], 0) + 1
        hat += sum(1 for v in per.values() if v >= 3)
    top_season = max(season_sc.items(), key=lambda x: x[1], default=None)
    w = sum(1 for r in rows if r[3] == "W")
    d = sum(1 for r in rows if r[3] == "D")
    out = {"played": len(rows), "won": w, "drawn": d, "lost": len(rows) - w - d,
           "goals_for": sum(r[1] for r in rows), "goals_against": sum(r[2] for r in rows), "hat_tricks": hat,
           "since": rows[0][0]["date"]}
    if win:
        out["biggest_win"] = brief(win[0])
    if loss:
        out["heaviest_defeat"] = brief(loss[0])
    if wins[0]:
        out["winning_run"] = {"n": wins[0], "from": wins[1]["date"], "to": wins[2]["date"], "club": H._name(g, wins[2].get("manager_club"))}
    if unbeaten[0]:
        out["unbeaten_run"] = {"n": unbeaten[0], "from": unbeaten[1]["date"], "to": unbeaten[2]["date"], "club": H._name(g, unbeaten[2].get("manager_club"))}
    if best_season:
        (y, c), s = best_season
        out["best_season"] = {"year": y, "club": H._name(g, c), "w": s[0], "d": s[1], "l": s[2], "gf": s[3], "ga": s[4],
                              "ppg": round((3 * s[0] + s[1]) / sum(s[:3]), 2)}
    if top_season:
        (y, c, name), n = top_season
        out["top_season_scorer"] = {"name": name, "goals": n, "year": y, "club": H._name(g, c)}
    out["_scorers"] = scorers
    return out


def _pid_by_name(g, name: str, clubs: set, index: dict | None = None):
    cands = list(index.get(name, [])) if index is not None else [p for p in g.w.players.values() if p.name == name]
    if len(cands) > 1:
        cands = [p for p in cands if clubs & ({p.club_id, p.youth_club} | {r.get("club") for r in p.record or []})]
    return cands[0] if len(cands) == 1 else None


def greatest_players(g, rec=None, n: int = 12) -> list:
    """The players who mattered most under the user: goals for his sides (every season), seasons as a regular
    (the seasons the players' records reach back to) and his live record with them."""
    rec = rec or records(g)
    spells = [(s["club"], int(s["from"][:4]), int((s["to"] or g.date.isoformat())[:4])) for s in H._spells(g)]
    clubs = {c for c, _, _ in spells}
    P = g.w.players
    index = {}
    for p in P.values():
        index.setdefault(p.name, []).append(p)
    agg = {}
    for name, goals in (rec.get("_scorers") or {}).items():
        p = _pid_by_name(g, name, clubs, index)
        key = p.id if p else f"name:{name}"
        a = agg.setdefault(key, {"name": name, "goals": 0, "regular": 0, "clubs": set()})
        a["goals"] += goals
    for p in P.values():
        for r in p.record or []:
            if r.get("share", 0) >= 0.5 and any(c == r.get("club") and a <= r["year"] <= b for c, a, b in spells):
                a = agg.setdefault(p.id, {"name": p.name, "goals": 0, "regular": 0, "clubs": set()})
                a["regular"] += 1
                a["clubs"].add(r["club"])
    hp = H.state(g)["players"]
    out = []
    for key, a in agg.items():
        live = hp.get(key, {})
        s = a["goals"] + 12 * a["regular"] + 0.2 * live.get("apps", 0)
        p = P.get(key)
        out.append({"pid": key if p else None, "name": a["name"], "pos": p.position if p else "", "goals": a["goals"],
                    "regular": a["regular"], "apps": live.get("apps", 0), "score": round(s, 1),
                    "clubs": sorted(H._name(g, c) for c in a["clubs"]),
                    "with_you": bool(p and p.club_id == g.user and not p.retired)})
    out.sort(key=lambda x: -x["score"])
    return out[:n]


def signings(g, n: int = 8) -> list:
    """Players who joined the user's club during his spell there (from the players' records and the transfer
    history), by what they did for it."""
    spells = [(s["club"], int(s["from"][:4]), int((s["to"] or g.date.isoformat())[:4])) for s in H._spells(g)]
    fees = {}
    for t in H.state(g)["transfers"]:
        if t.get("pid") and t.get("to"):
            fees[(t["pid"], t["to"])] = t
    out = []
    for p in g.w.players.values():
        rec = p.record or []
        for i, r in enumerate(rec):
            if i == 0 or rec[i - 1].get("club") == r.get("club"):
                continue
            sp = next(((c, a, b) for c, a, b in spells if c == r.get("club") and a <= r["year"] <= b), None)
            if sp is None:
                continue
            later = [x for x in rec[i:] if x.get("club") == r["club"]]
            val = sum((x.get("share") or 0) * (20 + (x.get("perf") or 0)) for x in later)
            if val <= 0:
                continue
            t = fees.get((p.id, r["club"]))
            out.append({"pid": p.id, "name": p.name, "pos": p.position, "club": H._name(g, r["club"]), "year": r["year"],
                        "from": H._name(g, rec[i - 1].get("club")), "seasons": len(later), "value": round(val),
                        "fee": t.get("fee") if t else None, "kind": t.get("kind") if t else None})
    out.sort(key=lambda x: -x["value"])
    return out[:n]


# ------------------------------------------------------------------------------------------------ protégés
def proteges(g, refresh: bool = False) -> dict:
    h = _state(g)
    at = h.get("proteges_at")
    if not refresh and at and h.get("proteges") is not None and (g.date - date.fromisoformat(at)).days < 7:
        return h["proteges"]
    spells = [(s["club"], int(s["from"][:4]), int((s["to"] or g.date.isoformat())[:4])) for s in H._spells(g)]
    clubs = {c for c, _, _ in spells}
    scored = set()
    for m in H.state(g)["matches"].values():
        if m.get("user") is None:
            continue
        for e in m["events"]:
            if e[2] == "goal" and e[1] == m.get("manager_club"):
                scored.add((m["year"], e[1], e[3]))
    out = {}
    for pid, hp in H.state(g)["players"].items():
        d = hp.get("debut")
        if d and d.get("club") in clubs:
            out[pid] = {"club": d["club"], "year": int(d["date"][:4]), "how": "debut"}
    for p in g.w.players.values():
        yc = getattr(p, "youth_club", "")
        if not yc or yc not in clubs or p.id in out or p.age is None:
            continue
        born = g.year - p.age
        for c, a, b in spells:
            if c != yc:
                continue
            yrs = [y for y in range(a, b + 1) if y - born <= 21 and
                   (any(r.get("year") == y and r.get("club") == c and (r.get("share") or 0) > 0 for r in p.record or [])
                    or (y, c, p.name) in scored)]
            if yrs:
                out[p.id] = {"club": c, "year": yrs[0], "how": "academy"}
                break
    h["proteges"], h["proteges_at"] = out, g.date.isoformat()
    if not h.get("proteges_seeded"):                 # what they had done before: no notes for it
        h["proteges_seeded"] = True
        for pid in out:
            p = g.w.players.get(pid)
            if p is None:
                continue
            if (g.caps.get(pid) or {}).get("caps"):
                h["posted"][f"callup|{pid}"] = g.date.isoformat()
            if p.rating >= STAR:
                h["posted"][f"star|{pid}"] = g.date.isoformat()
    return out


def protege_line(g, pid: str) -> str:
    x = proteges(g).get(pid)
    if not x:
        return ""
    club = H._name(g, x["club"])
    return f"you gave him his debut at {club} in {x['year']}" if x["how"] == "debut" else \
        f"he came through the academy at {club} under you ({x['year']})"


def proteges_json(g) -> list:
    out = []
    for pid, x in proteges(g).items():
        p = g.w.players.get(pid)
        if p is None:
            continue
        c = g.w.clubs.get(p.club_id) if p.club_id else None
        out.append({"pid": pid, "name": p.name, "pos": p.position, "age": p.age, "rating": round(p.rating),
                    "club_then": H._name(g, x["club"]), "year": x["year"], "how": x["how"],
                    "now": c.name if c else ("retired" if p.retired else "free agent"),
                    "with_you": p.club_id == g.user, "caps": (g.caps.get(pid) or {}).get("caps", 0)})
    out.sort(key=lambda x: (-x["rating"], x["name"]))
    return out


def daily(g):
    """A protégé's first call-up, or his becoming a star (the interview): once each, with restraint."""
    try:
        _daily(g)
    except Exception:
        traceback.print_exc()


INTERVIEW = [
    "Everything I have, I owe to the coach who gave me my chance at {club}. He believed in me when nobody knew my name.",
    "People ask me who made me the player I am. The answer is easy: my coach at {club}. He never let me settle.",
    "I was a kid at {club} and he threw me in at the deep end. I will never forget that.",
    "He told me at {club} that I would play at the top one day. I thought he was joking. He wasn't.",
]


def _daily(g):
    h = _state(g)
    if not h.get("legacy_backfilled"):
        backfill(g)
    last = h.get("last_note")
    if last and (g.date - date.fromisoformat(last)).days < H.RESTRAINT_DAYS:
        return
    from . import messages
    duty = getattr(g, "duty", {}) or {}
    for pid, x in proteges(g).items():
        p = g.w.players.get(pid)
        if p is None or p.retired:
            continue
        club = H._name(g, x["club"])
        how = protege_line(g, pid)
        k1 = f"callup|{pid}"
        if pid in duty and not (g.caps.get(pid) or {}).get("caps") and k1 not in h["posted"]:
            nat = duty[pid].get("team", "")
            nat = nat[4:] if str(nat).startswith("NAT:") else p.nationality
            messages.note(g, "history", f"{p.name} has his first call-up for {nat}. {how[:1].upper() + how[1:]}.",
                          subject=f"First call-up: {p.name}", news=False, sender="Club historian")
            h["posted"][k1] = h["last_note"] = g.date.isoformat()
            return
        k2 = f"star|{pid}"
        if p.rating >= STAR and k2 not in h["posted"]:
            quote = H.pick(INTERVIEW, k2).format(club=club)
            where = f" ({g.w.clubs[p.club_id].name})" if p.club_id in g.w.clubs and p.club_id != g.user else ""
            messages.note(g, "history", f"In an interview today, {p.name}{where} spoke about you: “{quote}” "
                          f"{how[:1].upper() + how[1:]}.", subject=f"{p.name} remembers you", news=False,
                          sender="Press officer")
            h["posted"][k2] = h["last_note"] = g.date.isoformat()
            return


def on_transfer(g, t: dict):
    """A protégé sold for big money (not by or to the user): a note."""
    try:
        h = _state(g)
        pid = t.get("pid")
        if not pid or (t.get("fee") or 0) < BIG_MOVE or g.user in (t.get("from"), t.get("to")):
            return
        if pid not in proteges(g):
            return
        key = f"move|{pid}|{t.get('date')}"
        if key in h["posted"]:
            return
        from . import messages
        p = g.w.players.get(pid)
        fee = t["fee"] / 1e6
        messages.note(g, "history", f"{t.get('name')} joins {t.get('to_name')} from {t.get('from_name')} for "
                      f"€{fee:.1f}m. {protege_line(g, pid)[:1].upper() + protege_line(g, pid)[1:]}.",
                      subject=f"{t.get('name')}: a big move", news=False, sender="Club historian")
        h["posted"][key] = g.date.isoformat()
    except Exception:
        traceback.print_exc()
