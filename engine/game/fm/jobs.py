"""The managers' job market: AI clubs sack their managers, vacancies open and close, clubs make offers, the user
applies, accepts, resigns or is sacked.

The user's standing is his prestige (0-100, on the same scale as squad strength: a club wants a manager whose
prestige is at least its strength minus a margin). Prestige grows with objectives met and titles.
"""
from __future__ import annotations

from datetime import timedelta

from . import confidence

MARGIN = 7.0                 # a club accepts a manager up to this far below its strength
OFFER_DAYS = 7               # an offer stays open this long
FILL_DAYS = (7, 24)          # AI clubs take this long to appoint a new manager
SEASON_END_TURNOVER = 0.10   # share of AI clubs in leagues that change manager between seasons


def career(g) -> dict:
    m = getattr(g, "manager", None)
    if m is None:
        rep = g.w.clubs[g.user].reputation if g.user else 50.0
        m = g.manager = {"prestige": round(rep - 3.0, 1), "career": [], "titles": [],
                         "club_since": g.date, "record": [0, 0, 0]}
    return m


def market(g) -> dict:
    j = getattr(g, "jobs", None)
    if j is None:
        j = g.jobs = {"vacancies": {}, "offers": [], "applications": []}
    j.setdefault("interest", {})      # clubs the user would like to manage: club id -> the day he said so
    j.setdefault("declined", {})      # clubs whose offer he turned down: club id -> the day they may call again
    return j


SNUB_DAYS = 91                        # a club (or a federation) turned down does not call again for 3 months


def turned_down(g, club: str) -> bool:
    """He turned down their offer (or let it lapse) less than three months ago: they will not offer again yet.
    His own application or interest still reaches them."""
    until = market(g)["declined"].get(club)
    return bool(until) and g.date < _d(until)


def _snub(g, club: str):
    market(g)["declined"][club] = (g.date + timedelta(SNUB_DAYS)).isoformat()


def need(g, club: str) -> float:
    """Prestige a club asks of its manager."""
    return g.w.clubs[club].reputation - MARGIN


def league_of(g, club: str):
    """The club's main league this season (lowest tier number), or None."""
    best = None
    for cid, comp in g.comps.items():
        if comp.kind in ("league", "state") and club in comp.clubs:
            info = g.w.comps.get(cid)
            tier = (0 if comp.kind == "league" else 10) + (info.tier if info and info.tier else 5)
            if best is None or tier < best[0]:
                best = (tier, comp)
    return best[1] if best else None


def recently_left(g, club: str) -> bool:
    """A club the user left in the last year will not have him back yet."""
    return any(c["club"] == club and (g.date - _d(c["to"])).days < 365 for c in career(g)["career"])


def _d(s):
    from datetime import date
    return date.fromisoformat(s)


def seed(g, share: float = 0.02):
    """A few clubs are looking for a manager when the game starts."""
    for comp in g.comps.values():
        if comp.kind in ("league", "state"):
            for club in comp.clubs:
                if club != g.user and g.rng.random() < share / 2:
                    _open(g, club, "manager left")


def _open(g, club: str, reason: str):
    j = market(g)
    if club == g.user or club in j["vacancies"]:
        return
    from . import managers
    managers.vacate(g, club, reason)          # its manager goes (fm/managers.py)
    j["vacancies"][club] = {"since": g.date, "until": g.date + timedelta(g.rng.randint(*FILL_DAYS)), "reason": reason}
    if club in j["interest"]:
        _interested_vacancy(g, club)


# ------------------------------------------------------------------------------------------------ interest
INTEREST_MAX = 12


def interest(g, club: str, on: bool = True) -> str:
    """The user lets a club know he would like to manage it. When the job is vacant (now or later) the club either
    offers it to him, if he has the prestige it asks for, or tells him the job is open, so that he can apply."""
    j = market(g)
    c = g.w.clubs.get(club)
    if not c:
        return "No such club."
    if not on:
        j["interest"].pop(club, None)
        return f"You no longer follow {c.name}'s job."
    if club == g.user:
        return "You already manage them."
    if club not in j["interest"] and len(j["interest"]) >= INTEREST_MAX:
        return f"You can follow at most {INTEREST_MAX} clubs: drop one first."
    j["interest"][club] = g.date.isoformat()
    if club in j["vacancies"]:
        return (f"{c.name} know you are interested. Their job is open right now: apply on the Jobs page, or wait "
                f"for a call (clubs who know of your interest are much more likely to make an offer).")
    return (f"{c.name} know you are interested. If their job falls vacant they will offer it to you, if you have "
            f"the prestige they ask for (about {need(g, club):.0f}; yours is {career(g)['prestige']:.0f}), "
            f"or let you know so that you can apply.")


def _interested_vacancy(g, club: str):
    from . import messages
    j, name = market(g), g.w.clubs[club].name
    if club == g.user or recently_left(g, club) or any(o["club"] == club for o in j["offers"]):
        return
    if not turned_down(g, club) and career(g)["prestige"] + g.rng.uniform(-3.0, 3.0) >= need(g, club):
        _offer(g, club, interested=True)
    else:
        messages.note(g, "jobs", f"{name} are looking for a new manager. You said you would like the job: "
                      f"apply now (they ask for a prestige of about {need(g, club):.0f}).",
                      subject=f"{name}: the job is open", action={"kind": "vacancy", "ref": club})

# ------------------------------------------------------------------------------------------------ daily / weekly
def daily(g):
    j = market(g)
    if getattr(g, "pending_sack", False):
        g.pending_sack = False
        sacked(g)
    for club, v in list(j["vacancies"].items()):
        if g.date >= v["until"] and not any(o["club"] == club for o in j["offers"]):
            del j["vacancies"][club]
            from . import managers
            if managers.ready(g):
                managers.appoint(g, club, g.date)   # a real manager takes the job (fm/managers.py)
    for o in j["offers"]:
        if o["expires"] < g.date:
            _snub(g, o["club"])                   # no answer is an answer
    j["offers"] = [o for o in j["offers"] if o["expires"] >= g.date]
    j["declined"] = {k: v for k, v in j["declined"].items() if g.date < _d(v)}
    for a in list(j["applications"]):
        if g.date >= a["decide"]:
            j["applications"].remove(a)
            _decide(g, a["club"])


def weekly(g):
    """AI clubs that do badly may sack their manager; clubs with a vacancy may approach the user."""
    j = market(g)
    for comp in g.comps.values():
        if comp.kind not in ("league", "state"):
            continue
        prog = confidence.progress(comp)
        if prog < 0.2 or comp.finished():
            continue
        ranking = comp.ranking()
        n = len(ranking)
        for club in comp.clubs:
            if club == g.user or club in j["vacancies"]:
                continue
            under = (ranking.index(club) + 1 - confidence.expected_rank(g, comp, club)) / n   # by exposure
            p = 0.002 + 0.06 * max(0.0, under - 0.15)
            if g.rng.random() < p:
                _open(g, club, "sacked")          # the news names him (fm/managers.py)
    _approach(g)


def _approach(g):
    """Clubs with a vacancy that rate the user may offer him the job. An unemployed manager is approached more,
    and after two weeks without an offer a smaller club always comes in."""
    j, m = market(g), career(g)
    current = g.w.clubs[g.user].reputation if g.user else 0.0
    offered = {o["club"] for o in j["offers"]}
    made = 0
    for club, v in j["vacancies"].items():
        if club in offered or recently_left(g, club) or turned_down(g, club):
            continue
        rep = g.w.clubs[club].reputation
        keen = club in j["interest"]          # they know he wants the job: no "bigger club" rule, and they call more
        if need(g, club) > m["prestige"] or (g.user and rep < current + 2 and not keen):
            continue
        p = 0.6 if keen else 0.35 if not g.user else 0.12
        if g.rng.random() < p:
            _offer(g, club)
            made += 1
            if made >= 3:
                break
    if not g.user and not j["offers"] and (g.date - m.get("unemployed_since", g.date)).days >= 14:
        # a smaller club in the manager's country (or anywhere) that would take him
        country = m["career"][-1]["country"] if m["career"] else None
        pool = [c for c in g.w.clubs.values() if c.reputation <= m["prestige"] + MARGIN - 1 and not recently_left(g, c.id)
                and not turned_down(g, c.id)
                and c.reputation >= m["prestige"] - 15 and league_of(g, c.id) is not None]
        local = [c for c in pool if c.country == country] or pool
        if local:
            c = g.rng.choice(local)
            _open(g, c.id, "sacked")
            _offer(g, c.id)


def _offer(g, club: str, interested: bool = False):
    from . import messages
    j = market(g)
    j["offers"].append({"club": club, "expires": g.date + timedelta(OFFER_DAYS), "made": g.date})
    name = g.w.clubs[club].name
    why = "Knowing of your interest, " if interested or club in j["interest"] else ""
    messages.note(g, "jobs", f"{why}{name} offer you their manager's job (open for {OFFER_DAYS} days).",
                  subject=f"Job offer: {name}", action={"kind": "job_offer", "ref": club}, sender=name)


def m_ok(g, club: str) -> bool:
    return career(g)["prestige"] + g.rng.uniform(-4.0, 4.0) >= need(g, club)


def _decide(g, club: str):
    j, m = market(g), career(g)
    from . import messages
    if club not in j["vacancies"]:
        messages.note(g, "jobs", f"{g.w.clubs[club].name} have already appointed someone else.")
        return
    if m["prestige"] + g.rng.uniform(-4.0, 4.0) >= need(g, club):
        _offer(g, club)
    else:
        messages.note(g, "jobs", f"{g.w.clubs[club].name} turned down your application.")


# ------------------------------------------------------------------------------------------------ user actions
def apply(g, club: str) -> str:
    j = market(g)
    if club not in j["vacancies"]:
        return "That job is no longer open."
    if recently_left(g, club):
        return f"{g.w.clubs[club].name} will not take you back so soon."
    if any(o["club"] == club for o in j["offers"]):
        return f"{g.w.clubs[club].name} have already offered you the job."
    v = j["vacancies"][club]
    if v.get("rejected"):
        return f"{g.w.clubs[club].name} already turned you down for this job."
    name = g.w.clubs[club].name
    if m_ok(g, club):                  # the board answers at once
        _offer(g, club)
        return f"{name} want you: they offer you the job. Accept it below (the offer stays open for {OFFER_DAYS} days)."
    v["rejected"] = True
    g.news.append(f"{g.date}: {name} turned down your application.")
    return f"{name} turned down your application: they want a manager with more prestige."


def accept(g, club: str) -> str:
    j = market(g)
    if not any(o["club"] == club for o in j["offers"]):
        return "There is no open offer from that club."
    if getattr(g, "live", None):
        return "Finish the match first."
    old = g.user
    if old:
        _leave(g, "left for " + g.w.clubs[club].name)
        _open(g, old, "manager left")
    _start(g, club)
    for o in j["offers"]:
        if o["club"] != club:
            _snub(g, o["club"])
    j["offers"] = []                 # taking a job turns the other offers down
    j["applications"] = []
    j["vacancies"].pop(club, None)
    j["interest"].pop(club, None)
    return f"You are the new manager of {g.w.clubs[club].name}."


def decline(g, club: str) -> str:
    j = market(g)
    if any(o["club"] == club for o in j["offers"]):
        _snub(g, club)
    j["offers"] = [o for o in j["offers"] if o["club"] != club]
    c = g.w.clubs.get(club)
    return (f"Offer declined. {c.name} will not offer you the job again before "
            f"{_d(j['declined'][club]).strftime('%-d %b %Y')}." if c and club in j["declined"] else "Offer declined.")


def resign(g) -> str:
    if not g.user:
        return "You have no club."
    if getattr(g, "live", None):
        return "Finish the match first."
    name = g.w.clubs[g.user].name
    old = g.user
    _leave(g, "resigned")
    _open(g, old, "manager resigned")
    career(g)["prestige"] -= 2.0
    g.news.append(f"{g.date}: You resigned as manager of {name}.")
    return f"You resigned from {name}."


def sacked(g):
    if not g.user:
        return
    name = g.w.clubs[g.user].name
    old = g.user
    _leave(g, "sacked")
    _open(g, old, "sacked")
    career(g)["prestige"] -= 5.0
    from . import messages
    messages.note(g, "board", f"The board of {name} has sacked you.", subject="You have been sacked")


def _leave(g, reason: str):
    from . import challenges
    challenges.on_leave(g, reason)
    m, c = career(g), confidence.state(g)
    club = g.w.clubs[g.user]
    m["career"].append({"club": g.user, "name": club.name, "country": club.country, "from": m["club_since"].isoformat(),
                        "to": g.date.isoformat(), "reason": reason, "record": list(m["record"]),
                        "board": round(c["board"]), "fans": round(c["fans"])})
    g.user = None
    g.user_lineup = None
    g.fixed_lineup = None
    g.user_starters = []
    g.offers = {}
    m["unemployed_since"] = g.date
    m["record"] = [0, 0, 0]


def _start(g, club: str):
    m = career(g)
    from . import managers
    managers.user_takes(g, club)                # whoever was in charge goes (fm/managers.py)
    g.user = club
    g.user_lineup = None
    g.fixed_lineup = None
    g.user_starters = []
    g.offer_asks = 0
    m["club_since"] = g.date
    m["record"] = [0, 0, 0]
    g.conf = confidence.new_record(g)
    g.refresh_offers()
    g.news.append(f"{g.date}: You take charge of {g.w.clubs[club].name}.")
    from . import history
    history.on_job(g, club)                             # back at a former club (fm/history.py)


def record_result(g, f):
    if g.user not in (f.home, f.away) or f.home_goals is None:
        return
    gf, ga = (f.home_goals, f.away_goals) if f.home == g.user else (f.away_goals, f.home_goals)
    rec = career(g)["record"]
    rec[0 if gf > ga else 1 if gf == ga else 2] += 1


def season_end(g, champions: dict):
    """Prestige from the season, and the summer managerial merry-go-round."""
    m = career(g)
    if g.user:
        c = confidence.state(g)
        for ob in c["objectives"]:
            if "met" in ob and not ob["soft"]:               # a cup's goal (fm/cupgoals.py)
                m["prestige"] += 0.5 if ob["met"] else -0.25
            if "final" in ob:
                m["prestige"] += 1.5 if ob["final"] <= ob["target"] else -1.0
        m["prestige"] += 0.04 * (c["board"] - 50)
    bank_titles(g)                   # titles go to the manager in charge the day they are decided (see bank_titles)
    m["prestige"] = round(max(20.0, min(99.0, m["prestige"])), 1)
    for comp in g.comps.values():
        if comp.kind in ("league", "state"):
            for club in comp.clubs:
                if club != g.user and g.rng.random() < SEASON_END_TURNOVER / 2:
                    _open(g, club, "manager left")



# ------------------------------------------------------------------------------------------------ the trophy cabinet
PRESTIGE = {"continental": 5.0, "league": 3.0, "cup": 2.5}


def decided_on(comp, key: str):
    """The day a title was decided: its last match (for a league of several titles, the last match of the stage that
    awards it; the Supporters' Shield, the regular season's)."""
    stage = None
    if key.endswith("#shield"):
        stage = 0
    elif hasattr(comp, "title_rules"):
        for suffix, _, rule in comp.title_rules:
            if comp.id + suffix == key:
                stage = rule[1]
    days = [f.date for f in comp.fixtures if f.played and f.date and (stage is None or f.stage == stage)]
    return max(days) if days else None


def _credit(g, year: int, key: str, name: str, comp, club: str):
    m = career(g)
    if any(t["year"] == year and t.get("cid") == key and t.get("club_id") == club for t in m["titles"]):
        return False
    m["titles"].append({"year": year, "comp": name, "cid": key, "kind": comp.kind,
                        "club": g.w.clubs[club].name if club in g.w.clubs else club, "club_id": club})
    m["prestige"] = round(max(20.0, min(99.0, m["prestige"] + PRESTIGE.get(comp.kind, 1.0))), 1)
    return True


def bank_titles(g):
    """Every day, after the matches: a title decided today goes to the trophy cabinet if the user manages the
    champion now. Leaving the club later does not take it away (a Paulista won in April stays won after a move in
    May), and a club joined after it won something does not bring that title with it."""
    from .season import all_titles, base_id
    seen = getattr(g, "titles_seen", None)
    if seen is None:
        seen = g.titles_seen = set()
        repair(g)
    for key, name, w in all_titles(g.comps):
        if key == "REPLAY":
            continue
        tag = f"{g.year}|{key}"
        if tag in seen:
            continue
        seen.add(tag)
        if g.user and w == g.user and _credit(g, g.year, key, name, g.comps[base_id(key)], w):
            from . import celebrate
            celebrate.title_won(g, key, name, g.comps[base_id(key)].kind, w)     # the board's message, the fireworks
        from . import challenges
        challenges.on_title(g, key, name, g.comps[base_id(key)], w)              # (fm/challenges.py)
        from . import careers
        careers.on_title(g, key, name, g.comps[base_id(key)], w)                 # the players' titles (fm/careers.py)
        from . import awards
        awards.on_title(g, key, g.comps[base_id(key)], w)                        # ... count for the prizes of the year


def repair(g):
    """Once per save (older saves credited titles only to the club managed at the season's end): every title decided
    while the user managed the champion is in the cabinet, and none decided before he arrived."""
    from datetime import date
    from .season import all_titles, base_id
    m = career(g)
    spells = [(s["club"], date.fromisoformat(s["from"]), date.fromisoformat(s["to"])) for s in m["career"]]
    if g.user and m.get("club_since"):
        spells.append((g.user, m["club_since"], g.date))
    seasons = [(y, a["comps"]) for y, a in sorted(getattr(g, "archive", {}).items())]
    if not any(y == g.year for y, _ in seasons):
        seasons.append((g.year, g.comps))
    added, removed = [], []
    for year, comps in seasons:
        for key, name, w in all_titles(comps):
            if key == "REPLAY":
                continue
            comp = comps.get(base_id(key))
            day = decided_on(comp, key) if comp else None
            if day is None:
                continue
            if year == g.year:
                g.titles_seen = getattr(g, "titles_seen", set()) | {f"{year}|{key}"}
            mine = [s for s in spells if s[0] == w and s[1] <= day <= s[2]]
            if mine and _credit(g, year, key, name, comp, w):
                added.append(f"{name} {year}")
            if not mine:
                before = len(m["titles"])
                m["titles"] = [t for t in m["titles"] if not (t["year"] == year and t.get("cid") == key
                                                               and t.get("club_id") == w)]
                if len(m["titles"]) < before:
                    removed.append(f"{name} {year}")
    m["titles"].sort(key=lambda t: t["year"])
    if added:
        g.news.append(f"{g.date}: Added to your trophy cabinet (won while you were in charge): {', '.join(added)}.")
    if removed:
        g.news.append(f"{g.date}: Removed from your trophy cabinet (decided before you took charge): {', '.join(removed)}.")
