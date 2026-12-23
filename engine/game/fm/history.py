"""The living history of a save: one record that the history features read (fm/web/history.py serves it).

g.hist holds
  matches    {match id: record} every competitive match the user managed, compact, and the truly notable matches
             of everyone else (upsets, comebacks, finals won late, first titles, ...). A record keeps the score, the
             goals and cards, the stats, both sides' players (minutes and rating) when the match was recorded live,
             its tags and a notability score.
  players    {player id: the user's history with him}: apps, minutes, goals, assists, average rating, per club and
             season, his debut if it came under the user, and the clubs where they were together.
  transfers  every transfer in full (g.transfer_log keeps only the last 400), for the transfer history.
  posted     {key: date} the history notes already sent to the inbox (each once, and few: see RESTRAINT).
  backfilled the save's older seasons were read from the archive once (scores and goals only: no line-ups).

Entry points: on_match (season.finish_match and intl.record, after every competitive match), on_transfer
(transfers._log), on_job (jobs._start), daily (the inbox notes: anniversaries, a former club ahead), backfill.
Nothing here may break a match day: the hooks swallow their own errors.
"""
from __future__ import annotations

import hashlib
import traceback
from datetime import date, timedelta

KEEP_OTHERS = 3.0          # notability needed to keep a match the user had nothing to do with
OTHERS_PER_SEASON = 40     # and at most this many of them a season (the most notable)
HISTORIC = 2.0             # a user match at least this notable is in "Historic matches"
ANNIVERSARIES = (5, 10, 15, 20, 25, 30, 40, 50)
RESTRAINT_DAYS = 6         # at most one history note in the inbox every this many days (a former club ahead excepted)


# ------------------------------------------------------------------------------------------------ the record
def state(g) -> dict:
    h = getattr(g, "hist", None)
    if h is None:
        h = g.hist = {"v": 1, "matches": {}, "players": {}, "transfers": [], "posted": {}, "backfilled": False,
                      "last_note": None}
    return h


def match_id(f) -> str:
    return f"{f.date.isoformat()}|{f.comp}|{f.home}|{f.away}"


def _h(s: str) -> float:
    return int(hashlib.sha1(s.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def pick(options: list, key: str):
    """The same choice every time for the same key (a note read twice says the same)."""
    return options[int(_h(key) * len(options)) % len(options)]


def _name(g, cid) -> str:
    c = g.w.clubs.get(cid)
    if c is not None:
        return c.name
    if cid and str(cid).startswith("NAT:"):
        return str(cid)[4:]
    return str(cid)


def _comp_of(g, f):
    comp = g.comps.get(f.comp)
    if comp is None and f.comp in getattr(g, "intl", {}):
        comp = g.intl[f.comp].comp
    return comp


def round_label(stage, r: int) -> str:
    labels = getattr(stage, "round_labels", None)
    if labels and r < len(labels):
        return labels[r]
    if getattr(stage, "prelim", False) and r == 0:
        return "Play-off"
    n = getattr(stage, "n_rounds", None)
    if n is None:
        return ""
    left = 2 ** (n - r)
    return {2: "Final", 4: "Semi-finals", 8: "Quarter-finals"}.get(left, f"Round of {left}")


def _stage_info(comp, f) -> tuple[str, bool]:
    """(round label, is the decisive match of a final)"""
    from .competition import KnockoutStage
    try:
        st = comp.stage_for(f)
    except Exception:
        return "", False
    if isinstance(st, KnockoutStage):
        lab = round_label(st, f.round)
        return lab, lab == "Final" and bool(f.decisive)
    return "", False


def minute(e) -> float:
    """An event's minute as a number: 90, or "90+3" -> 90.03 (added time keeps its order)."""
    m = e[0]
    if isinstance(m, (int, float)):
        return float(m)
    a, _, b = str(m).partition("+")
    try:
        return float(a) + (float(b) / 100 if b else 0.0)
    except ValueError:
        return 0.0


def minute_txt(e) -> str:
    """'in the 89th minute', 'in stoppage time (90+2)'"""
    m = str(e[0])
    if "+" in m:
        return f"in stoppage time ({m})"
    n = int(minute(e))
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"in the {n}{suf} minute"


SUPER = ("super", "supercopa", "supercoppa", "recopa", "shield", "trophée des champions", "supercup", "supercupa")


def final_weight(rec) -> float:
    """How much winning this final weighs: a World Cup or continental final most, a super cup least."""
    n, k = rec["comp_name"].lower(), rec.get("kind") or ""
    if k == "intl":
        return 5.0 if "world cup" in n else 3.5
    if "intercontinental" in n or "club world cup" in n:
        return 3.5
    if any(x in n for x in SUPER):
        return 0.8
    if k == "continental":
        return 4.0
    if k == "cup":
        return 1.8
    if k == "state":
        return 1.2
    return 1.0


def the(name: str) -> str:
    """'the Derbi madrileño', but 'El Tráfico', 'O Clássico', 'Le Classique' as they are."""
    first = name.split(" ", 1)[0]
    return name if first in ("El", "La", "Le", "O", "De", "Der", "Il", "Lo", "Os", "Les", "LaLiga") else f"the {name}"


def _winner(rec) -> int | None:
    """0 home, 1 away, None a draw (a shoot-out decides)."""
    if rec["hg"] != rec["ag"]:
        return 0 if rec["hg"] > rec["ag"] else 1
    if rec.get("pens"):
        return 0 if rec["pens"][0] > rec["pens"][1] else 1
    return None


def _strength(g, cid, pids) -> float:
    """The side's quality on the day: the mean rating of the eleven who played most (else the club's reputation)."""
    P = g.w.players
    r = sorted((P[pid].rating for pid in pids if pid in P), reverse=True)[:11]
    if len(r) >= 9:
        return sum(r) / len(r)
    c = g.w.clubs.get(cid)
    return float(getattr(c, "reputation", 60.0)) if c is not None else 60.0


# ------------------------------------------------------------------------------------------------ notability
def assess(g, rec, comp) -> tuple[float, list]:
    """How notable a match is, and why: [(tag, text)] in words a newspaper would use."""
    tags, score = [], 0.0
    H, A = rec["home_name"], rec["away_name"]
    names = (H, A)
    w = _winner(rec)
    goals = [e for e in rec["events"] if e[2] == "goal"]
    sides = (rec["home"], rec["away"])
    reds = [sum(1 for e in rec["events"] if e[2] == "red" and e[1] == sides[k]) for k in (0, 1)]
    margin = abs(rec["hg"] - rec["ag"])
    kind = rec.get("kind") or ""
    # a run of the score: the biggest deficit each side came back from
    run, worst = [0, 0], [0, 0]
    lead_change_min = None
    lead_change_txt = None
    for e in sorted(goals, key=minute):
        k = 0 if e[1] == sides[0] else 1
        run[k] += 1
        for s in (0, 1):
            worst[s] = max(worst[s], run[1 - s] - run[s])
        if w is not None and run[w] > run[1 - w] and run[w] - 1 <= run[1 - w] and e[1] == sides[w]:
            lead_change_min = minute(e)     # the goal that put the winner ahead for good (the last such)
            lead_change_txt = minute_txt(e)
    if w is not None and rec["hg"] != rec["ag"]:
        if worst[w] >= 2:
            score += 1.5 + 0.8 * (worst[w] - 2)
            tags.append(("comeback", f"{names[w]} came back from {worst[w]} down to win"))
    elif rec["hg"] == rec["ag"]:
        for s in (0, 1):
            if worst[s] >= 3:
                score += 1.5
                tags.append(("comeback", f"{names[s]} came back from {worst[s]} down to draw"))
    sh, sa = rec.get("strength") or (None, None)
    if w is not None and sh is not None:
        gap = (sa - sh) if w == 0 else (sh - sa)
        if gap >= 5.0:
            score += 0.6 + 0.35 * (gap - 5.0)
            tags.append(("upset", f"{names[w]} beat a far stronger {names[1 - w]}"))
    label, final = rec.get("round", ""), rec.get("final", False)
    if final and w is not None:
        score += final_weight(rec)
        tags.append(("final", f"{names[w]} won the {rec['comp_name']} final"))
        if rec.get("first_title"):
            score += 1.5
            tags.append(("first title", f"{names[w]}'s first {rec['comp_name']} title{rec['first_title']}"))
        if lead_change_min is not None and lead_change_min >= 88 and rec["hg"] != rec["ag"]:
            score += 1.5
            tags.append(("late winner", f"the winner came {lead_change_txt}"))
    elif lead_change_min is not None and lead_change_min >= 89 and rec["hg"] != rec["ag"] and margin == 1:
        score += 0.6
        tags.append(("late winner", f"{names[w]} won it {lead_change_txt}"))
    if rec.get("pens") and w is not None and reds[w] >= 2:
        score += 2.0
        tags.append(("nine men", f"{names[w]} won on penalties with nine men"))
    elif rec.get("pens") and final:
        score += 0.4
    if margin >= 5:
        score += 0.8 + 0.4 * (margin - 5)
        tags.append(("rout", f"{names[w]} won by {margin} goals"))
    if rec["hg"] + rec["ag"] >= 9:
        score += 1.0
        n = rec['hg'] + rec['ag']
        tags.append(("goal fest", f"{'an' if n in (8, 11, 18) else 'a'} {n}-goal match"))
    d = rec.get("derby")
    if d and w is not None:
        if d["rating"] >= 7.0:
            score += 0.15 * (d["rating"] - 6.0)
            if margin >= 4:
                score += 1.5
                tags.append(("derby rout", f"{names[w]} crushed {names[1 - w]} in {the(d['name'] or 'derby')}"))
    hat = {}
    for e in goals:
        hat[(e[1], e[3])] = hat.get((e[1], e[3]), 0) + 1
    for (club, who), n in hat.items():
        if n >= 3:
            score += 0.5 if not final else 1.2
            tags.append(("hat-trick", f"{who} scored {n}" + (" in the final" if final else "")))
    if label in ("Semi-finals",) and rec.get("decisive") and w is not None and kind in ("continental", "intl", "cup"):
        score += 0.3
    if kind == "playoff" and rec.get("decisive") and w is not None:
        score += 1.2
        tags.append(("play-off", f"{names[w]} won the {rec['comp_name']}"))
    return round(score, 2), tags


def _first_title(g, comp_id, club) -> str:
    """'' unless club had not won this competition in the save's earlier seasons: then ' in N seasons' (or more)."""
    from .season import base_id
    past = [h for h in getattr(g, "history", []) if h.get("year", 0) < g.year]
    if not past:
        return ""
    for h in past:
        if any(base_id(k) == comp_id and v == club for k, v in (h.get("champions") or {}).items()):
            return ""
    n = len(past)
    return f" in {n} season{'s' if n > 1 else ''} at least" if n >= 3 else ""


# ------------------------------------------------------------------------------------------------ after a match
def on_match(g, comp, f, res=None, sides=None):
    """sides: (home player ids, away player ids) when the clubs are not the players' clubs (national teams)."""
    try:
        _on_match(g, comp, f, res, sides)
    except Exception:                       # never break a match day
        traceback.print_exc()


def _on_match(g, comp, f, res, sides=None):
    if comp is None or not f.played or str(f.comp).startswith("U20-"):
        return
    h = state(g)
    mine = getattr(g, "my_teams", lambda: {g.user} if g.user else set())()
    user_side = 0 if f.home in mine else 1 if f.away in mine else None
    rec = _base_record(g, comp, f)
    if res is not None:
        P = g.w.players
        side_of = {}
        for pid in res.player_minutes:
            p = P.get(pid)
            if p is None:
                continue
            if sides is not None:
                side_of[pid] = 0 if pid in sides[0] else 1
            else:
                side_of[pid] = 0 if p.club_id == f.home else 1
        for pid, k in side_of.items():
            rec["players"][k].append([pid, P[pid].name, res.player_minutes[pid], res.ratings.get(pid)])
        for k in (0, 1):
            rec["players"][k].sort(key=lambda x: -x[2])
        rec["strength"] = (_strength(g, f.home, [x[0] for x in rec["players"][0]]),
                           _strength(g, f.away, [x[0] for x in rec["players"][1]]))
        rec["scorers"] = list(res.scorers)
        rec["assists"] = list(res.assists)
    if rec.get("final") and _winner(rec) is not None:
        rec["first_title"] = _first_title(g, comp.id, (f.home, f.away)[_winner(rec)])
    rec["score"], tags = assess(g, rec, comp)
    rec["tags"] = tags
    rec["user"] = user_side
    if user_side is not None:
        rec["manager_club"] = (f.home, f.away)[user_side]
        h["matches"][rec["id"]] = rec
        _players_after(g, rec, user_side)
    elif rec["score"] >= KEEP_OTHERS and _counts(g, comp):
        rec.pop("players_full", None)
        h["matches"][rec["id"]] = rec
        _trim_others(h, f.date.year)


def _counts(g, comp) -> bool:
    """Matches of other clubs worth keeping come from competitions that matter: top leagues, cups, continental."""
    k = getattr(comp, "kind", "")
    if k in ("continental", "cup", "intl", "world", "super"):
        return True
    if k == "league":
        return getattr(comp, "tier", 1) in (1, None) or str(comp.id).endswith("-1")
    return False


def _base_record(g, comp, f) -> dict:
    from . import rivalry
    label, final = _stage_info(comp, f)
    kind = getattr(comp, "kind", "") or ""
    if f.comp in getattr(g, "intl", {}):
        kind = "intl"
    derby = rivalry.derby(g.w, f.home, f.away) if f.home in g.w.clubs and f.away in g.w.clubs else None
    return {"id": match_id(f), "date": f.date.isoformat(), "year": f.date.year, "comp": f.comp,
            "comp_name": getattr(comp, "name", f.comp), "kind": kind, "round": label, "final": final,
            "decisive": bool(f.decisive), "home": f.home, "away": f.away,
            "home_name": _name(g, f.home), "away_name": _name(g, f.away),
            "hg": f.home_goals, "ag": f.away_goals, "pens": list(f.pens) if f.pens else None,
            "events": [list(e) for e in f.events if e[2] in ("goal", "red", "pens")],
            "stats": dict(getattr(f, "stats", None) or {}), "players": [[], []], "derby": derby,
            "strength": None, "live": True}


def _trim_others(h, year: int):
    others = [m for m in h["matches"].values() if m["user"] is None and m["year"] == year]
    if len(others) > OTHERS_PER_SEASON:
        for m in sorted(others, key=lambda m: m["score"])[:len(others) - OTHERS_PER_SEASON]:
            h["matches"].pop(m["id"], None)


def _players_after(g, rec, k):
    """The user's history with each of his players who played."""
    h = state(g)
    club = (rec["home"], rec["away"])[k]
    year = rec["year"]
    goals = {}
    for pid in rec.get("scorers", []):
        goals[pid] = goals.get(pid, 0) + 1
    assists = {}
    for pid in rec.get("assists", []):
        assists[pid] = assists.get(pid, 0) + 1
    for pid, name, mins, rating in rec["players"][k]:
        p = g.w.players.get(pid)
        hp = h["players"].setdefault(pid, {"name": name, "apps": 0, "minutes": 0, "goals": 0, "assists": 0,
                                           "rating_sum": 0.0, "rated": 0, "by": {}, "first": rec["date"],
                                           "debut": None, "best": None})
        hp["name"] = name
        hp["apps"] += 1
        hp["minutes"] += mins
        hp["goals"] += goals.get(pid, 0)
        hp["assists"] += assists.get(pid, 0)
        if rating:
            hp["rating_sum"] += rating
            hp["rated"] += 1
            if hp["best"] is None or rating > hp["best"][0]:
                hp["best"] = [rating, rec["id"]]
        hp["last"] = rec["date"]
        key = f"{year}|{club}"
        b = hp["by"].setdefault(key, [0, 0, 0, 0])
        b[0] += 1
        b[1] += goals.get(pid, 0)
        b[2] += assists.get(pid, 0)
        b[3] += mins
        if hp["debut"] is None and p is not None and _first_senior_game(p):
            hp["debut"] = {"date": rec["date"], "club": club, "club_name": _name(g, club), "comp": rec["comp_name"],
                           "age": p.age, "match": rec["id"]}


def _first_senior_game(p) -> bool:
    """This was his first senior match: the first of this season and no minutes in any earlier season."""
    st = getattr(p, "season_stats", {}) or {}
    if st.get("apps", 0) > 1:
        return False
    return not any((r.get("share") or 0) > 0 for r in (getattr(p, "record", None) or []))


# ------------------------------------------------------------------------------------------------ other hooks
def _keep_transfer(g, h, e) -> bool:
    """Paid moves always; free moves, releases and the end of contracts of AI clubs only for players who were ever
    at one of the user's clubs (their later story is the transfer history)."""
    if (e.get("fee") or 0) > 0 or e.get("kind") in ("transfer", "sale", "loan", "loan → transfer", "loan recall"):
        return True
    mine = _my_clubs(g)
    if e.get("from") in mine or e.get("to") in mine:
        return True
    return e.get("pid") in _followed(g, h, mine)


_MINE = {}


def _my_clubs(g) -> set:
    key = (id(g), g.user, g.date)
    if _MINE.get("key") != key:
        _MINE["key"], _MINE["set"] = key, {s["club"] for s in _spells(g)} | ({g.user} if g.user else set())
    return _MINE["set"]


def _followed(g, h, mine) -> set:
    key = (id(g), len(h["transfers"]), tuple(sorted(mine)))
    if _MINE.get("fkey") != key:
        _MINE["fkey"] = key
        _MINE["followed"] = {t.get("pid") for t in h["transfers"] if t.get("from") in mine or t.get("to") in mine}
    return _MINE["followed"]


def on_transfer(g, entry: dict):
    try:
        h = state(g)
        if not _keep_transfer(g, h, entry):
            return
        h["transfers"].append(dict(entry))
    except Exception:
        traceback.print_exc()
        return
    from . import butterfly, legacy
    if not butterfly.on_transfer(g, h["transfers"][-1]):   # what became of a player the user had (fm/butterfly.py)
        legacy.on_transfer(g, entry)


def on_job(g, club: str):
    """The user takes a job: a note if he has been here before."""
    try:
        spells = [s for s in _spells(g) if s["club"] == club and not s.get("current")]
        if spells:
            s = spells[-1]
            from . import messages
            messages.note(g, "history", _return_text(g, s), subject=f"Back at {s['name']}")
    except Exception:
        traceback.print_exc()


# ------------------------------------------------------------------------------------------------ spells
def _spells(g) -> list:
    """The user's spells as managers' records: past ones from the career, then the current one."""
    from . import jobs
    m = jobs.career(g)
    out = [dict(s) for s in m.get("career", [])]
    for i, s in enumerate(out):
        s["next"] = out[i + 1]["club"] if i + 1 < len(out) else (g.user if g.user else None)
    if g.user and m.get("club_since"):
        out.append({"club": g.user, "name": _name(g, g.user), "from": m["club_since"].isoformat(),
                    "to": None, "reason": None, "record": list(m.get("record", [0, 0, 0])), "current": True})
    for s in out:
        s["titles"] = [t for t in m.get("titles", []) if t.get("club_id") == s["club"]
                       and s["from"][:4] <= str(t["year"]) <= (s["to"] or "9999")[:4]]
    return out


def former_club(g, club: str):
    """The user's last finished spell at this club, with what came of it, or None."""
    past = [s for s in _spells(g) if s["club"] == club and not s.get("current")]
    return past[-1] if past else None


def standing(g, s) -> str:
    """How the club's fans remember the spell: legend / icon / fondly remembered / mixed / unloved."""
    w, d, l = s.get("record") or [0, 0, 0]
    n = w + d + l
    pct = (w + 0.5 * d) / n if n else 0.5
    big = sum(1 for t in s["titles"] if t.get("kind") in ("league", "continental", "cup", "intl"))
    years = (int((s["to"] or g.date.isoformat())[:4]) - int(s["from"][:4])) + 1
    pts = 2.0 * big + len(s["titles"]) * 0.5 + 4 * (pct - 0.45) + 0.3 * min(years, 6)
    if s.get("reason") == "sacked":
        pts -= 1.5
    if pts >= 7:
        return "legend"
    if pts >= 4:
        return "icon"
    if pts >= 1.5:
        return "fondly remembered"
    if pts >= 0:
        return "mixed"
    return "unloved"


def spell_line(g, s) -> str:
    w, d, l = s.get("record") or [0, 0, 0]
    yrs = f"{s['from'][:4]}–{(s['to'] or '')[:4]}" if s.get("to") else f"since {s['from'][:4]}"
    tt = ", ".join(t["comp"] if str(t["year"]) in t["comp"] else f"{t['comp']} {t['year']}" for t in s["titles"])
    return f"{yrs}: {w}W {d}D {l}L" + (f"; titles: {tt}" if tt else "; no titles")


def _how_left(g, s) -> str:
    r = s.get("reason") or ""
    nxt = s.get("next")
    if r == "sacked":
        return "was sacked"
    if nxt and nxt in g.w.clubs:
        from . import rivalry
        if rivalry.rating(g.w, s["club"], nxt) >= 5:
            return f"left for their rivals {_name(g, nxt)}"
        return f"left for {_name(g, nxt)}"
    return "left"


# ------------------------------------------------------------------------------------------------ the notes
def _return_text(g, s) -> str:
    st = standing(g, s)
    head = {"legend": "The legend returns", "icon": "A club icon comes home", "fondly remembered": "A familiar face returns",
            "mixed": "Back where it was complicated", "unloved": "An unhappy return"}[st]
    return (f"{head}. You take charge of {s['name']} again, after a spell {spell_line(g, s)}. You {_how_left(g, s)} on "
            f"{s['to']}. The supporters {'are delighted' if st in ('legend', 'icon') else 'remember you' if st == 'fondly remembered' else 'are wary'}.")


def former_club_note(g, f, s) -> tuple[str, str]:
    """(subject, text) before facing a former club."""
    opp = s["club"]
    me = g.user
    home = f.home == me
    st = standing(g, s)
    meetings = [m for m in state(g)["matches"].values() if m["user"] is not None and opp in (m["home"], m["away"])
                and m["date"] > (s["to"] or "")]
    first = not meetings
    venue = g.w.clubs[opp].stadium if opp in g.w.clubs and g.w.clubs[opp].stadium else f"{s['name']}'s ground"
    from . import rivalry
    rival_now = rivalry.rating(g.w, me, opp) >= 5 if me else False
    heads = {"legend": ["The architect returns", "A legend comes back", "Homecoming for a legend"],
             "icon": ["A club icon returns", "Old friends meet again"],
             "fondly remembered": ["A familiar face", "Reunion"],
             "mixed": ["Unfinished business", "Old acquaintances"],
             "unloved": ["No warm welcome expected", "An awkward reunion"]}[st]
    subject = pick(heads, f"{f.date}|{opp}") + f": {s['name']}"
    when = "for the first time since you left" if first else f"again ({len(meetings)} meeting{'s' if len(meetings) > 1 else ''} since you left)"
    text = f"You face {s['name']} {when}{' at ' + venue if not home else ''}. Your spell there: {spell_line(g, s)}. You {_how_left(g, s)}."
    mood = {"legend": " Their supporters are preparing a special reception for their former manager.",
            "icon": " Expect applause from the stands before kick-off.",
            "fondly remembered": " Most of their supporters remember you fondly.",
            "mixed": " Their supporters' feelings are mixed.",
            "unloved": " Their supporters have not forgotten, and will let you know."}[st]
    if rival_now and st in ("legend", "icon", "fondly remembered"):
        mood = " Now that you manage their rivals, the welcome may be colder than your record there deserves."
    if not home and first:
        text += mood
    elif first:
        text += " They come to your ground; their travelling fans will see you in the other dugout for the first time."
    if meetings:
        w = sum(1 for m in meetings if _winner(m) == m["user"])
        l = sum(1 for m in meetings if _winner(m) is not None and _winner(m) != m["user"])
        text += f" Since you left: {w} wins, {len(meetings) - w - l} draws, {l} defeats against them."
    return subject, text


def anniversary_note(g, m, years: int) -> tuple[str, str]:
    lead = "; ".join(t[1] for t in m["tags"][:2])
    score = f"{m['home_name']} {m['hg']}–{m['ag']} {m['away_name']}" + (f" ({m['pens'][0]}–{m['pens'][1]} on penalties)" if m.get("pens") else "")
    subject = f"On this day, {years} years ago"
    text = f"{m['comp_name']}{', ' + m['round'] if m.get('round') else ''}, {date.fromisoformat(m['date']).strftime('%d %B %Y')}: {score}. {lead[:1].upper() + lead[1:]}."
    if m["user"] is not None:
        text += " You were in the dugout."
    return subject, text


def daily(g):
    try:
        _daily(g)
    except Exception:
        traceback.print_exc()
    from . import butterfly, grudges, legacy
    grudges.ensure(g)                # rivalries born in the save (fm/grudges.py)
    from . import generations, managers
    managers.ensure(g)               # a manager at every AI club (fm/managers.py)
    try:
        generations.seed(g)          # great teams that already exist: known, without notes (fm/generations.py)
    except Exception:
        traceback.print_exc()
    legacy.daily(g)                  # protégés: a first call-up, an interview (fm/legacy.py)
    butterfly.daily(g)               # peak ratings of the players the user had (fm/butterfly.py)


def _daily(g):
    h = state(g)
    if not h["backfilled"]:
        backfill(g)
    from . import messages
    today = g.date
    # a former club in the next few days: once per fixture
    nxt = g.next_user_fixture() if hasattr(g, "next_user_fixture") and g.user else None
    if nxt is not None and 0 <= (nxt.date - today).days <= 2:
        opp = nxt.away if nxt.home == g.user else nxt.home
        s = former_club(g, opp)
        key = f"former|{match_id(nxt)}"
        if s is not None and key not in h["posted"]:
            subject, text = former_club_note(g, nxt, s)
            messages.note(g, "history", text, subject=subject)
            h["posted"][key] = today.isoformat()
    # an anniversary: a historic match of the user's, or of his club's, today N years ago (restraint: rarely)
    last = h.get("last_note")
    if last and (today - date.fromisoformat(last)).days < RESTRAINT_DAYS:
        return
    cands = []
    for m in h["matches"].values():
        d = date.fromisoformat(m["date"])
        years = today.year - d.year
        if years not in ANNIVERSARIES or (d.month, d.day) != (today.month, today.day):
            continue
        mine = m["user"] is not None or (g.user in (m["home"], m["away"]))
        if not mine or m["score"] < HISTORIC + 0.5:
            continue
        cands.append((m["score"], years, m))
    if cands:
        _, years, m = max(cands, key=lambda x: x[0])
        key = f"anniv|{m['id']}|{years}"
        if key not in h["posted"]:
            subject, text = anniversary_note(g, m, years)
            messages.note(g, "history", text, subject=subject)
            h["posted"][key] = today.isoformat()
            h["last_note"] = today.isoformat()


# ------------------------------------------------------------------------------------------------ older saves
def backfill(g):
    """Once per save: what the archive still holds (scores and goals of every match; no line-ups), the transfer log,
    for the user's matches since he started and the notable matches of everyone."""
    h = state(g)
    h["backfilled"] = True
    try:
        _backfill(g, h)
    except Exception:
        traceback.print_exc()


def _backfill(g, h):
    spells = []
    for s in _spells(g):
        spells.append((s["club"], s["from"], s["to"] or "9999-12-31"))

    def managed(cid, day):
        return any(c == cid and a <= day <= b for c, a, b in spells)

    seasons = [(y, a["comps"]) for y, a in sorted(getattr(g, "archive", {}).items())] + [(g.year, g.comps)]
    for year, comps in seasons:
        for comp in comps.values():
            if str(comp.id).startswith("U20-"):
                continue
            for f in comp.fixtures if hasattr(comp, "fixtures") else []:
                if not f.played or f.date is None:
                    continue
                mid = match_id(f)
                if mid in h["matches"]:
                    continue
                day = f.date.isoformat()
                side = 0 if managed(f.home, day) else 1 if managed(f.away, day) else None
                rec = _base_record(g, comp, f)
                rec["live"] = False
                rec["players"] = [[], []]
                rec["strength"] = None          # only today's reputations are known: no upsets judged
                rec["score"], rec["tags"] = assess(g, rec, comp)
                rec["user"] = side
                if side is not None:
                    rec["manager_club"] = (f.home, f.away)[side]
                    h["matches"][mid] = rec
                elif rec["score"] >= KEEP_OTHERS and _counts(g, comp):
                    h["matches"][mid] = rec
        _trim_others(h, year)
    have = {(t.get("date"), t.get("pid")) for t in h["transfers"]}
    for t in getattr(g, "transfer_log", []):
        if (t.get("date"), t.get("pid")) not in have:
            h["transfers"].append(dict(t))
    h["transfers"].sort(key=lambda t: t.get("date") or "")


# ------------------------------------------------------------------------------------------------ reading
def historic_matches(g, club: str = None, mine_only: bool = True, limit: int = 60) -> list:
    out = [m for m in state(g)["matches"].values()
           if (m["user"] is not None or not mine_only) and m["score"] >= (HISTORIC if m["user"] is not None else KEEP_OTHERS)
           and (club is None or club in (m["home"], m["away"]))]
    out.sort(key=lambda m: (-m["score"], m["date"]))
    return out[:limit]


def head_to_head(g, club: str) -> dict:
    """The user's record against a club (every match he managed against them)."""
    ms = sorted((m for m in state(g)["matches"].values() if m["user"] is not None
                 and club in (m["home"], m["away"]) and m.get("manager_club") != club), key=lambda m: m["date"])
    w = sum(1 for m in ms if _winner(m) == m["user"])
    l = sum(1 for m in ms if _winner(m) is not None and _winner(m) != m["user"])
    return {"played": len(ms), "won": w, "drawn": len(ms) - w - l, "lost": l,
            "last": ms[-1] if ms else None, "best": max(ms, key=lambda m: m["score"]) if ms else None}
