"""My Story: the user's career told as an autobiography in chapters, written from the save's own records.

One chapter per job (a stay of under four months without a title is told in passing at the start of the next one),
plus a chapter for each national team. A chapter's title follows what happened in it (the first job, a continental
crown, a new country, a homecoming, a dismissal, promotion, the first league title...). Its paragraphs:
  arrival      where the club stood (division, place), how he came (from where, after how long out of work)
  seasons      each season's league finish, titles, promotions and finals lost (fm/web/mycareer.py)
  moments      the most memorable match (fm/history.py), a great team (fm/generations.py), a rivalry born
               (fm/grudges.py)
  people       the top scorer, the best signing and the biggest sale (fm/butterfly.py), the protégés (fm/legacy.py)
  departure    how it ended and how the supporters remember him, with the record
Every sentence comes from templates and the stored history; the same save always reads the same (the wording is
picked by a hash of what it describes).
"""
from __future__ import annotations

from datetime import date

from . import history as H

DEFAULT_NAME = "João Ramos"
SHORT_DAYS = 120
SOUTH_AMERICA = {"Brazil", "Argentina", "Uruguay", "Paraguay", "Chile", "Colombia", "Peru", "Ecuador", "Bolivia",
                 "Venezuela"}
NORTH_AMERICA = {"USA", "Mexico", "Canada", "Costa Rica", "Honduras", "Guatemala", "Panama", "Jamaica", "El Salvador"}
ASIA = {"Saudi Arabia", "Qatar", "United Arab Emirates", "Japan", "South Korea", "China", "Iran", "India", "Australia"}
AFRICA = {"Egypt", "Morocco", "Tunisia", "South Africa", "DR Congo", "Nigeria", "Algeria"}
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI", "XVII",
         "XVIII", "XIX", "XX"]
ORD_WORDS = ["first", "second", "third", "fourth", "fifth", "sixth", "seventh", "eighth"]


def manager_name(g) -> str:
    from . import jobs
    return jobs.career(g).get("name") or DEFAULT_NAME


def continent(country: str) -> str:
    if country in SOUTH_AMERICA:
        return "South America"
    if country in NORTH_AMERICA:
        return "North America"
    if country in ASIA:
        return "Asia"
    if country in AFRICA:
        return "Africa"
    return "Europe"


def _month(day) -> str:
    try:
        return date.fromisoformat(day[:10]).strftime("%B %Y")
    except (TypeError, ValueError):
        return ""


def _ord(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _list(xs: list) -> str:
    xs = [x for x in xs if x]
    if len(xs) <= 1:
        return "".join(xs)
    return ", ".join(xs[:-1]) + " and " + xs[-1]


def _clean(name: str) -> str:
    import re
    return re.sub(r"\s*\((?:formerly|ex|antes)[^)]*\)", "", name or "").strip()


def _the(name: str) -> str:
    name = _clean(name)
    if name.startswith(("Major League", "LaLiga", "Liga MX", "Ligue", "MLS")):
        return name
    return H.the(name)


def _n(k: int, word: str) -> str:
    plural = {"defeat": "defeats", "win": "wins", "draw": "draws", "goal": "goals", "match": "matches"}.get(word, word + "s")
    return f"{k} {word if k == 1 else plural}"


def _country(c: str) -> str:
    return f"the {c}" if c in ("USA", "Netherlands", "United Arab Emirates", "DR Congo") else c


def _tier(g, cid) -> int:
    info = g.w.comps.get(cid)
    return getattr(info, "tier", None) or 1


# ------------------------------------------------------------------------------------------------ the spells
def _spells(g) -> list:
    """Club spells oldest first (fm/web/mycareer.py's, which know each season), with the national team jobs."""
    from .web.mycareer import career_json
    d = career_json(g)
    out = [dict(s, kind="club") for s in reversed(d["spells"])]
    from . import natjob
    nj = natjob.state(g)
    for h in nj.get("history", []):
        out.append({"kind": "nation", "name": h.get("name"), "team": h.get("team"), "from": h.get("from"),
                    "to": h.get("to"), "reason": h.get("reason"), "record": h.get("record") or [0, 0, 0]})
    if nj.get("team"):
        n = natjob.mine(g)
        out.append({"kind": "nation", "name": n.name if n else nj["team"], "team": nj["team"], "from": nj.get("since"),
                    "to": None, "reason": "", "record": nj.get("record") or [0, 0, 0], "current": True})
    out.sort(key=lambda s: (s.get("from") or "", 0 if s["kind"] == "club" else 1))
    return out


def _league(g, s, season) -> dict | None:
    return next((c for c in season["comps"] if c.get("league")), None)


def _division(g, s) -> str:
    """Where the club stood when he arrived."""
    first = next((x for x in s.get("seasons", []) if x["comps"]), None)
    lg = _league(g, s, first) if first else None
    if not lg:
        return ""
    if lg["kind"] == "state":
        return f"a club playing only in {_the(lg['comp'])}"
    t = _tier(g, lg["cid"])
    if t == 1:
        return f"in the top flight, {_the(lg['comp'])}"
    if t == 2:
        return f"in the second tier, {_the(lg['comp'])}"
    return f"in the lower divisions, {_the(lg['comp'])}"


def _place(g, club_id) -> str:
    c = g.w.clubs.get(club_id)
    if not c:
        return ""
    bits = [x for x in (c.city, c.state if c.country == "Brazil" else None) if x]
    return ", ".join(dict.fromkeys(bits))


# ------------------------------------------------------------------------------------------------ chapter titles
def _title(g, s, prev, seen_clubs, used) -> str:
    cands = []
    titles = s.get("titles", [])
    if s["kind"] == "nation":
        cands.append(f"{s['name']}'s call")
    else:
        main = next((t for t in titles if t.get("kind") == "continental" and any(
            k in t["comp"] for k in ("Champions League", "Libertadores", "Champions Cup"))), None)
        cont = continent(s["country"])
        if prev is None:
            div = _division(g, s)
            cands.append("Humble beginnings" if "top flight" not in div else "Straight to the top")
        if main:
            cands.append({"Europe": "The summit of Europe", "South America": "Kings of South America"}.get(
                cont, f"Champions of {cont}"))
        if s["club"]["id"] in seen_clubs:
            cands.append("Homecoming")
        pc = prev.get("country") if prev and prev["kind"] == "club" else None
        if pc and pc != s["country"]:
            pcont = continent(pc)
            if pcont in ("South America", "North America") and cont == "Europe":
                cands.append("Across the Atlantic")
            elif pcont == "Europe" and cont in ("South America", "North America"):
                cands.append("Back across the Atlantic")
            if s["country"] == "Brazil":
                cands.append("Back in Brazil")
            elif s["country"] == "USA":
                cands.append("The American dream")
            elif s["country"] == "Argentina":
                cands.append("The Argentine adventure")
            else:
                cands.append(f"A new start in {s['country']}")
        top = [t for t in titles if t.get("kind") == "league" and _tier(g, t.get("cid")) == 1]
        if top:
            cands.append("Champions" if not any("Champions" == u for u in used) else "More silverware")
        if any(t.get("kind") == "league" and _tier(g, t.get("cid")) > 1 for t in titles):
            cands.append("The climb")
        if titles:
            cands.append("Silverware")
        if (s.get("reason") or "") == "sacked":
            cands.append("The fall")
        cands.append(f"The {s['name']} years" if (s.get("days") or 0) >= 500 else f"A stop at {s['name']}")
    for c in cands:
        if c not in used:
            return c
    return f"{cands[-1]} ({(s.get('from') or '')[:4]})"


# ------------------------------------------------------------------------------------------------ paragraphs
def _arrival(g, s, prev, gap_days, first, interlude, name, surname, countries=()) -> str:
    club = s["name"]
    where = _place(g, s["club"]["id"])
    div = _division(g, s)
    when = _month(s["from"])
    if first:
        txt = f"{name} began his managerial career at {club}{f' ({where})' if where else ''} in {when}"
        return txt + (f", {div}." if div else ".")
    lead = ""
    if interlude:
        lead = interlude + " "
    elif gap_days >= 60 and prev is not None:
        months = round(gap_days / 30.4)
        lead = f"After {months} month{'s' if months != 1 else ''} without a club, "
    verb = H.pick(["took over at", "accepted the job at", "moved on to", "arrived at"], f"arr|{s['from']}|{club}")
    if lead.endswith(", "):
        txt = f"{lead}{surname} {verb} {club} in {when}"
    else:
        txt = f"{lead}In {when} {surname} {verb} {club}"
    if where:
        txt += f" ({where})"
    txt += f", {div}" if div else ""
    pc = prev.get("country") if prev and prev.get("kind") == "club" else None
    if pc and pc != s["country"]:
        txt += (f": back in {_country(s['country'])}" if s["country"] in countries
                else f": his first job in {_country(s['country'])}")
    return txt + "."


def _seasons(g, s) -> str:
    out = []
    seas = [x for x in s.get("seasons", []) if x["comps"]]
    n = 0
    for x in seas:
        lg = _league(g, s, x)
        won = [c["comp"] for c in x["comps"] if c["result"] == "winners"]
        lost_final = [c["comp"] for c in x["comps"] if c["result"] == "runners-up"]
        games = sum(x.get("wdl") or [0, 0, 0])
        if not won and (games < 6 or (x.get("partial") and len(seas) > 1 and x is seas[0])):
            continue                                  # a few weeks at either end of the spell
        left_early = bool(s.get("to")) and s["to"][:4] == str(x["year"]) and s["to"][5:7] < "10"
        so_far = bool(lg and "so far" in lg["result"])
        pos = 0
        if lg and lg["result"] and lg["result"][0].isdigit():
            pos = int("".join(ch for ch in lg["result"].split()[0] if ch.isdigit()) or 0)
        league_won = bool(lg and lg["comp"] in won)
        cups = [_the(w) for w in won if not (lg and w == lg["comp"])]
        bits = []
        if league_won:
            bits.append(f"the {_clean(lg['comp'])} title" if lg["kind"] != "state" else _the(lg["comp"]))
        bits += cups
        y = x["year"]
        if n == 0:
            lead = "His first season" + (" brought " if bits else " ended with ")
        elif n == 1:
            lead = "The second" + (" brought " if bits else " ended with ")
        else:
            lead = H.pick([f"In {y} came ", f"{y} brought "], f"ss|{s['from']}|{y}") if bits else f"In {y} the team "
        if bits:
            txt = lead + _list(bits)
            if pos and not league_won:
                txt += f", with {_ord(pos)} place in {_the(lg['comp'])}" + (" so far" if so_far else "")
        elif pos and left_early:
            txt = f"In {y} he left before the season was over" + (
                f"; the side he built went on to win {_the(lg['comp'])}" if pos == 1 else
                f"; the side he built went on to finish {_ord(pos)} in {_the(lg['comp'])}" if pos <= 3 else "")
            lost_final = []                           # played after he had gone
        elif pos:
            place = (f"top of {_the(lg['comp'])}" if pos == 1 else f"{_ord(pos)} place in {_the(lg['comp'])}") + (" so far" if so_far else "")
            if lead.endswith("ended with "):
                lead = lead[:-len("with ")] if pos == 1 else lead
            txt = lead + ("finished " if lead.endswith("team ") else "") + place
        else:
            continue
        if lost_final:
            txt += f", and defeat in the final of {_list([_the(c) for c in lost_final])}"
        out.append(txt + ".")
        n += 1
    return " ".join(out)


def _match_sentence(m) -> str:
    score = f"{m['hg']}–{m['ag']}"
    pens = f" ({m['pens'][0]}–{m['pens'][1]} on penalties)" if m.get("pens") else ""
    comp = _clean(m.get("comp_name") or "")
    rnd = f" {m['round'].lower()}" if m.get("round") and m["round"] != "Final" else (" final" if m.get("final") else "")
    tags = m.get("tags") or []
    tag = tags[0][1] if tags and isinstance(tags[0], (list, tuple)) and len(tags[0]) > 1 else ""
    comp = _the(comp)
    return (f"{m['home_name']} {score} {m['away_name']}{pens}, in {comp}{rnd} on {date.fromisoformat(m['date']).strftime('%-d %B %Y')}"
            + (f": {tag}" if tag else ""))


def _moments(g, s, surname) -> str:
    out = []
    club = s["club"]["id"]
    end = s.get("to") or "9999"
    ms = [m for m in H.historic_matches(g, club, limit=400) if s["from"] <= m["date"] <= end
          and m.get("manager_club") == club]
    if ms:
        best = max(ms, key=lambda m: m["score"])
        out.append(H.pick(["The night supporters still talk about", "The match they still talk about",
                           "The day that defined the spell"], f"mom|{best['id']}") + f": {_match_sentence(best)}.")
    from . import generations
    eras = [e for e in generations.teams(g)["mine"] if e["club"] == club]
    for e in eras:
        out.append(f"That side would be remembered as {e['name']}.")
    from . import grudges
    y1, y2 = int(s["from"][:4]), int(end[:4]) if end != "9999" else g.year
    born = [x for x in grudges.top(g, 5, club) if x["rating"] >= 4.0]
    if born:
        x = born[0]
        other = x["b"] if x["a"] == club else x["a"]
        from . import rivalry
        if rivalry.table(g.w).get(club, {}).get(other):
            out.append(f"The old rivalry with {H._name(g, other)} burned hotter than ever: {x['summary']}.")
        else:
            out.append(f"Along the way a rivalry was born with {H._name(g, other)}: {x['summary']}.")
    rival = _mgr_rival(g, s)
    if rival:
        out.append(rival)
    return " ".join(out)


def _mgr_rival(g, s) -> str:
    """The manager he met most in the spell (four meetings or more), from fm/managers.py."""
    from . import managers as M
    if not M.ready(g):
        return ""
    end = s.get("to") or "9999"
    best = None
    for mid, h in M.state(g)["h2h"].items():
        ms = [x for x in h["meet"] if x[5] == s["club"]["id"] and s["from"] <= x[0] <= end]
        if len(ms) >= 4 and (best is None or len(ms) > len(best[1])):
            best = (mid, ms)
    if not best:
        return ""
    p = M.state(g)["people"][best[0]]
    ms = best[1]
    w = sum(1 for x in ms if x[3] > x[4])
    l = sum(1 for x in ms if x[3] < x[4])
    clubs = list(dict.fromkeys(H._name(g, x[6]) for x in ms))
    finals = len({(x[0][:4], x[1]) for x in ms if x[7] == "final"})
    txt = (f"His great rival on the touchline was {p['name']}, then at {_list(clubs)}: {len(ms)} meetings, "
           f"{_n(w, 'win')} for {M.surname(manager_name(g))} and {l} for {M.surname(p['name'])}")
    return txt + (f", {finals} of them in finals." if finals > 1 else ", one of them in a final." if finals else ".")


def _people(g, s, surname) -> str:
    out = []
    club = s["club"]["id"]
    end = s.get("to") or g.date.isoformat()
    y1, y2 = int(s["from"][:4]), int(end[:4])
    from . import generations
    res = generations._results(g, club, [y for y in range(y1, y2 + 1) if y in getattr(g, "archive", {})])
    if res["scorers"]:
        n, k = res["scorers"][0]
        if k >= 8:
            out.append(H.pick([f"The goals came above all from {n}, {k} of them in the seasons the archive keeps.",
                               f"{n} was his scorer: {k} goals in the seasons on record."], f"sc|{club}|{n}"))
    try:
        from . import butterfly
        rows = [butterfly.story(g, x) for x in butterfly.stints(g) if x["club"] == club]
    except Exception:
        rows = []
    inside = lambda m: m and m.get("date") and s["from"] <= m["date"] <= end
    signed = [r for r in rows if r["arrive"] and inside(r["arrive"]) and r["arrive"]["kind"] != "academy"]
    if signed:
        best = max(signed, key=lambda r: ((r["for_you"] or {}).get("apps", 0) + 3 * (r["for_you"] or {}).get("goals", 0)))
        fy = best["for_you"] or {}
        if fy.get("apps", 0) >= 20:
            fee = "" if best["arrive"]["approx"] else (f" for €{best['arrive']['fee'] / 1e6:.1f}m" if best["arrive"]["fee"] >= 1e6
                                                         else " on a free" if not best["arrive"]["fee"] else "")
            out.append(f"His best signing was {best['name']}, brought from {best['arrive']['from']}{fee}.")
    sold = [r for r in rows if r["leave"] and inside(r["leave"]) and not r["leave"]["approx"] and r["leave"]["fee"] >= 1e6]
    if sold:
        top = max(sold, key=lambda r: r["leave"]["fee"])
        txt = f"The biggest sale was {top['name']} to {top['leave']['to']} for €{top['leave']['fee'] / 1e6:.1f}m"
        if "The one that got away" in top["verdicts"]:
            txt += f", who later moved for €{top['later_top'] / 1e6:.0f}m"
        out.append(txt + ".")
    from . import legacy
    pro = [p for p in legacy.proteges_json(g) if p.get("club_then") == s["name"]]
    if pro:
        names = [p["name"] for p in sorted(pro, key=lambda p: -p["rating"])[:3]]
        out.append(f"He gave {_list(names)} {'their' if len(names) > 1 else 'his'} first steps in senior football.")
    return " ".join(out)


def _departure(g, s, nxt, surname) -> str:
    w, d, l = s.get("record") or [0, 0, 0]
    rec = f"{_n(w, 'win')}, {_n(d, 'draw')} and {_n(l, 'defeat')}"
    if s.get("current"):
        return f"So far: {rec}. The story at {s['name']} is still being written."
    r = s.get("reason") or ""
    when = _month(s.get("to"))
    if r == "sacked":
        txt = f"The board ran out of patience in {when}, and he was dismissed"
    elif r == "resigned":
        txt = f"He resigned in {when}"
    elif r.startswith("left for"):
        txt = f"In {when} {r[len('left for '):]} came calling, and he left"
    else:
        txt = f"The spell ended in {when}"
    spells = [x for x in H._spells(g) if x["club"] == s["club"]["id"] and (x["from"] or "")[:10] == s["from"][:10]]
    stand = H.standing(g, spells[0]) if spells else None
    remember = {"legend": "as a legend", "icon": "as one of the great managers of its history",
                "fondly remembered": "fondly", "mixed": "with mixed feelings", "unloved": "without much affection"}
    txt += f", after {rec}."
    if stand in remember:
        txt += f" The supporters remember him {remember[stand]}."
    return txt


def _nation(g, s, surname, club_then) -> list:
    w, d, l = s.get("record") or [0, 0, 0]
    paras = [f"In {_month(s['from'])} {surname} answered {s['name']}'s call and took charge of the national team"
             + (f", alongside his job at {club_then}." if club_then else ".")]
    rec = f"{_n(w, 'win')}, {_n(d, 'draw')} and {_n(l, 'defeat')}"
    end = (f"So far: {rec}." if s.get("current") else
           f"He {'resigned' if s.get('reason') == 'resigned' else 'left'} in {_month(s.get('to'))}, after {rec}.")
    paras.append(end)
    return paras


def _club_at(spells, day) -> str | None:
    for s in spells:
        if s["kind"] == "club" and s["from"] <= (day or "") <= (s.get("to") or "9999"):
            return s["name"]
    return None


# ------------------------------------------------------------------------------------------------ the book
def build(g) -> dict:
    name = manager_name(g)
    surname = name.split()[-1]
    spells = _spells(g)
    chapters, used, seen, prev, interlude = [], set(), set(), None, ""
    countries_seen = set()
    from . import grudges, butterfly                 # what the chapters read, counted for older saves
    grudges.ensure(g)
    butterfly.backfill(g)
    clubs = [s for s in spells if s["kind"] == "club"]
    for i, s in enumerate(spells):
        if s["kind"] == "club":
            titles = s.get("titles", [])
            nxt = next((x for x in spells[i + 1:] if x["kind"] == "club"), None)
            if (s.get("days") or 0) < SHORT_DAYS and not titles and not s.get("current") and nxt is not None:
                w, d, l = s.get("record") or [0, 0, 0]
                interlude = (f"A brief spell at {s['name']} ({_month(s['from'])} to {_month(s.get('to'))}: {_n(w, 'win')}, "
                             f"{_n(d, 'draw')}, {_n(l, 'defeat')}) ended when he {'resigned' if s.get('reason') == 'resigned' else 'moved on'}.")
                countries_seen.add(s["country"])
                seen.add(s["club"]["id"])
                continue
            gap = 0
            if prev is not None and prev.get("to"):
                gap = (date.fromisoformat(s["from"][:10]) - date.fromisoformat(prev["to"][:10])).days
            first = prev is None and not interlude
            title = _title(g, s, prev, seen, used)
            paras = [_arrival(g, s, prev, gap, prev is None, interlude, name, surname, countries_seen), _seasons(g, s),
                     _moments(g, s, surname), _people(g, s, surname), _departure(g, s, nxt, surname)]
            interlude = ""
            y2 = (s.get("to") or "")[:4] or "today"
            years = s["from"][:4] if y2 == s["from"][:4] else f"{s['from'][:4]}–{y2}"
            chapters.append({"title": title, "club": s["club"], "years": years, "paras": [p for p in paras if p],
                             "current": bool(s.get("current"))})
            used.add(title)
            seen.add(s["club"]["id"])
            countries_seen.add(s["country"])
            prev = s
        else:
            title = _title(g, s, prev, seen, used)
            used.add(title)
            y1, y2 = (s["from"] or "")[:4], (s.get("to") or "")[:4] or "today"
            chapters.append({"title": title, "nation": s["name"], "years": y1 if y1 == y2 else f"{y1}–{y2}",
                             "paras": _nation(g, s, surname, _club_at(spells, s["from"])), "current": bool(s.get("current"))})
    for i, c in enumerate(chapters):
        c["num"] = ROMAN[i] if i < len(ROMAN) else str(i + 1)
    from .web.mycareer import career_json
    t = career_json(g)["totals"]
    countries = sorted({s["country"] for s in clubs})
    foreword = (f"{t['clubs']} clubs in {len(countries)} countr{'y' if len(countries) == 1 else 'ies'} since "
                f"{(t.get('since') or '')[:4]}: {t['games']} matches, {t['record'][0]} wins, {t['titles']} titles. "
                f"This is his story, as the archive remembers it.")
    return {"name": name, "title": f"{name}: My Story", "foreword": foreword, "chapters": chapters,
            "date": g.date.isoformat()}
