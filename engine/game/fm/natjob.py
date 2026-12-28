"""The national team job, held alongside a club job (or without one).

National teams change manager now and then (a few a year, more after a tournament that went badly). A federation
with a vacancy may offer the user the job when his prestige is about what it asks for: a nation's strength is
its Elo read back on the rating scale (fm/intl.py base_elo: 75 + (elo - 1500) / 35), and it asks for that
minus jobs.MARGIN, like a club. Federations of much weaker nations do not call a manager far above them.

The user picks the squad for each tournament window (26 players of the nation, any of them; the assistant fills
what he leaves empty and replaces the injured) and the formation and style; the matches are played by the match
engine as for any national team, and their results come to the inbox. Winning a tournament adds prestige; going
out well below what the team's Elo promised may cost him the job.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import intl, jobs, nations as N

VACANCY_WEEKLY = 0.002        # chance a week that a national team changes manager
AFTER_TOURNAMENT = 0.25       # ... after a tournament (more after a disappointing one)
OFFER_P = 0.35                # a federation with a vacancy that rates the user calls him, a week
FILL_DAYS = (14, 45)
OFFER_DAYS = 10
SMALLER = 12.0                # federations whose strength is this far below the user's prestige do not call
SQUAD = 26
REMIND_DAYS = 21              # the inbox asks for the squad this long before a window


def state(g) -> dict:
    s = getattr(g, "natjob", None)
    if s is None:
        s = g.natjob = {"team": None, "since": None, "record": [0, 0, 0], "offers": [], "vacant": {},
                        "history": [], "squad": [], "tactic": None, "reminded": []}
    return s


def strength(g, nat) -> float:
    return round(75 + (nat.elo - 1500) / 35, 1)


def need(g, nat) -> float:
    return round(strength(g, nat) - jobs.MARGIN, 1)


def nation(g, team_id):
    return intl.by_id(g, team_id) if team_id else None


def mine(g):
    return nation(g, state(g)["team"])


def _eligible_nations(g) -> list:
    pools = intl.pool(g)
    return [n for n in g.nations.values() if intl.eligible(g, n.name, pools)]


# ------------------------------------------------------------------------------------------------ the market
def weekly(g):
    intl.ensure(g)
    s = state(g)
    today = g.date
    for t, until in list(s["vacant"].items()):
        if date.fromisoformat(until) <= today and not any(o["team"] == t for o in s["offers"]):
            del s["vacant"][t]
    for n in _eligible_nations(g):
        if n.id != s["team"] and n.id not in s["vacant"] and g.rng.random() < VACANCY_WEEKLY:
            _open(g, n)
    _approach(g)


def _open(g, n):
    s = state(g)
    s["vacant"][n.id] = (g.date + timedelta(g.rng.randint(*FILL_DAYS))).isoformat()


def _approach(g):
    s, m = state(g), jobs.career(g)
    offered = {o["team"] for o in s["offers"]}
    cur = mine(g)
    for t in list(s["vacant"]):
        n = nation(g, t)
        if n is None or t in offered or t == s["team"] or _left_recently(g, t) or turned_down(g, t):
            continue
        st = strength(g, n)
        if st < m["prestige"] - SMALLER or m["prestige"] + g.rng.uniform(-3, 3) < need(g, n):
            continue
        if cur is not None and st <= strength(g, cur) + 2:        # only a bigger nation tempts him away
            continue
        if g.rng.random() < OFFER_P:
            _offer(g, n)
            return                                               # one call at a time


def turned_down(g, team) -> bool:
    """He turned down the federation's offer (or let it lapse) less than three months ago (jobs.SNUB_DAYS)."""
    until = state(g).setdefault("declined", {}).get(team)
    return bool(until) and g.date < date.fromisoformat(until)


def _snub(g, team):
    state(g).setdefault("declined", {})[team] = (g.date + timedelta(jobs.SNUB_DAYS)).isoformat()


def _left_recently(g, team) -> bool:
    return any(h["team"] == team and (g.date - date.fromisoformat(h["to"])).days < 730 for h in state(g)["history"])


def _offer(g, n):
    from . import messages
    s = state(g)
    s["offers"].append({"team": n.id, "expires": (g.date + timedelta(OFFER_DAYS)).isoformat(), "made": g.date.isoformat()})
    extra = f" You would coach them alongside {g.w.clubs[g.user].name}." if g.user else ""
    messages.note(g, "jobs", f"The {n.name} federation offer you the national team job (open for {OFFER_DAYS} days).{extra}",
                  subject=f"National team offer: {n.name}", action={"kind": "nat_offer", "ref": n.id},
                  sender=f"{n.name} federation")


def daily(g):
    s = state(g)
    for o in s["offers"]:
        if o["expires"] < g.date.isoformat():
            _snub(g, o["team"])                   # no answer is an answer
    s["offers"] = [o for o in s["offers"] if o["expires"] >= g.date.isoformat()]
    s["declined"] = {k: v for k, v in s.setdefault("declined", {}).items() if g.date < date.fromisoformat(v)}
    _remind(g)


def accept(g, team: str) -> str:
    s = state(g)
    if not any(o["team"] == team for o in s["offers"]):
        return "There is no open offer from that federation."
    n = nation(g, team)
    for o in s["offers"]:
        if o["team"] != team:
            _snub(g, o["team"])
    if s["team"]:
        _leave(g, "left for " + n.name)
    s.update(team=team, since=g.date.isoformat(), record=[0, 0, 0], squad=[], tactic=None, offers=[], reminded=[],
             lineup=None, takers={})
    s["vacant"].pop(team, None)
    from . import messages
    messages.note(g, "jobs", f"You are the new manager of {n.name}" + (f", alongside {g.w.clubs[g.user].name}." if g.user else "."),
                  subject=f"National team: {n.name}")
    return f"You are the new manager of {n.name}."


def decline(g, team: str) -> str:
    s = state(g)
    if any(o["team"] == team for o in s["offers"]):
        _snub(g, team)
    s["offers"] = [o for o in s["offers"] if o["team"] != team]
    n = nation(g, team)
    until = s.get("declined", {}).get(team)
    return (f"Offer declined. The {n.name} federation will not offer you the job again before "
            f"{date.fromisoformat(until).strftime('%-d %b %Y')}." if n and until else "Offer declined.")


def resign(g) -> str:
    n = mine(g)
    if n is None:
        return "You do not manage a national team."
    if _in_window(g):
        return "Not in the middle of a tournament."
    _leave(g, "resigned")
    jobs.career(g)["prestige"] -= 1.0
    g.news.append(f"{g.date}: You resigned as manager of {n.name}.")
    return f"You resigned from {n.name}."


def _leave(g, reason: str):
    s = state(g)
    n = mine(g)
    s["history"].append({"team": s["team"], "name": n.name if n else s["team"], "from": s["since"], "to": g.date.isoformat(),
                         "reason": reason, "record": list(s["record"])})
    if n:
        _open(g, n)
    s.update(team=None, since=None, record=[0, 0, 0], squad=[], tactic=None, reminded=[], lineup=None, takers={})


# ------------------------------------------------------------------------------------------------ tournaments
def _tournaments(g, team: str) -> list:
    return [t for t in getattr(g, "intl", {}).values() if not t.done and team in t.comp.clubs]


def _in_window(g) -> bool:
    s = state(g)
    return bool(s["team"]) and any(intl._window_now(t, g.date) is not None and intl.alive(t, s["team"])
                                   for t in _tournaments(g, s["team"]))


def next_window(g):
    """(tournament, window index, first day) of the user's team's next window not yet called up, or None."""
    s = state(g)
    best = None
    for t in _tournaments(g, s["team"]) if s["team"] else []:
        if not intl.alive(t, s["team"]):
            continue
        for i, (a, b) in enumerate(t.windows):
            if i in t.called or b < g.date:
                continue
            if best is None or a < best[2]:
                best = (t, i, a)
    return best


def _remind(g):
    """The squad for the next window: a message REMIND_DAYS before it (the calendar stops on it)."""
    s = state(g)
    nw = next_window(g)
    if not nw:
        return
    t, i, a = nw
    key = f"{t.id}#{i}"
    if key in s["reminded"] or (a - g.date).days > REMIND_DAYS:
        return
    s["reminded"].append(key)
    from . import messages
    n = mine(g)
    messages.note(g, "international", f"{n.name} meet on {a.strftime('%d %b')} for the {t.name}. Pick the {SQUAD} "
                  f"players you want (Office › Jobs › National team) before the call-up on "
                  f"{(a - timedelta(intl.CAMP_DAYS)).strftime('%d %b')}; the assistant fills any places you leave.",
                  subject=f"Pick your squad: {n.name}, {t.name}", news=False,
                  action={"kind": "nat_squad", "ref": key}, sender="Assistant coach")


def squad_open(g, key: str) -> bool:
    """A squad reminder is open until that window's call-up."""
    tid, i = key.rsplit("#", 1)
    t = getattr(g, "intl", {}).get(tid)
    s = state(g)
    return bool(t) and not t.done and int(i) not in t.called and bool(s["team"]) and s["team"] in t.comp.clubs


def pick(g, players: list) -> list:
    """The user's squad for a call-up: his picks that are fit (injured at most ten days, as for every team), filled
    by the assistant's choice up to SQUAD."""
    s = state(g)
    ids = {p.id: p for p in players}
    chosen = [ids[i] for i in s["squad"] if i in ids and ids[i].injured_days <= 10][:SQUAD]
    if len(chosen) < SQUAD:
        have = {p.id for p in chosen}
        for p in intl.pick_squad(players, SQUAD * 2):
            if len(chosen) >= SQUAD:
                break
            if p.id not in have:
                chosen.append(p)
                have.add(p.id)
    return chosen


def tactic(g, players: list):
    from .season import auto_tactic
    from .model import Tactic
    t = auto_tactic(players)
    mine_t = state(g).get("tactic") or {}
    return Tactic(mine_t.get("formation") or t.formation, mine_t.get("style") or t.style, mine_t.get("marking", 50),
                  mine_t.get("board"))


def result(g, t, f):
    """After each match of the user's national team: the record, and the inbox."""
    s = state(g)
    if s["team"] not in (f.home, f.away) or f.home_goals is None:
        return
    gf, ga = (f.home_goals, f.away_goals) if f.home == s["team"] else (f.away_goals, f.home_goals)
    s["record"][0 if gf > ga else 1 if gf == ga else 2] += 1
    h, a = nation(g, f.home), nation(g, f.away)
    pens = f" ({f.pens[0]}–{f.pens[1]} on penalties)" if getattr(f, "pens", None) else ""
    word = "win" if gf > ga or (pens and ((f.pens[0] > f.pens[1]) == (f.home == s["team"]))) else "draw" if gf == ga and not pens else "lose"
    from . import messages
    messages.note(g, "international", f"{t.name}: {h.name} {f.home_goals}–{f.away_goals} {a.name}{pens}.",
                  subject=f"{mine(g).name} {word}: {h.name} {f.home_goals}–{f.away_goals} {a.name}", news=False,
                  sender="Assistant coach")


def tournament_over(g, t):
    """Prestige for a title; the sack for a team that went out far below its Elo rank among the entrants."""
    s = state(g)
    team = s["team"]
    if not team or team not in t.comp.clubs:
        return
    from . import messages
    m = jobs.career(g)
    rank = t.comp.ranking()
    n = mine(g)
    if rank and rank[0] == team:
        bonus = {"WORLDCUP": 6.0, "EURO": 4.5, "COPA": 4.5}.get(t.base, 3.0)
        m["prestige"] = round(min(99.0, m["prestige"] + bonus), 1)
        m.setdefault("titles", []).append({"year": t.year, "comp": t.name, "club": n.name, "club_id": n.id,
                                           "cid": t.id, "kind": "national"})
        from . import celebrate
        subject, text = celebrate.national_message(g, t, n.name)
        messages.note(g, "international", text + f" (Your prestige rises by {bonus:g}.)", subject=subject,
                      sender=f"{n.name} federation president")
        celebrate.queue(g, t.id, t.name, n.name, None, flag=N.flag(n.name), big=True)
        return
    by_elo = sorted(t.comp.clubs, key=lambda x: -nation(g, x).elo)
    expected = by_elo.index(team)
    final = rank.index(team) if team in rank else len(rank) - 1
    gap = (final - expected) / max(1, len(rank))
    if gap > 0.3 and g.rng.random() < 0.4 + gap:
        _leave(g, "sacked")
        m["prestige"] = round(m["prestige"] - 3.0, 1)
        messages.note(g, "jobs", f"After the {t.name}, the {n.name} federation dismiss you.",
                      subject=f"Dismissed: {n.name}", sender=f"{n.name} federation")
    elif gap < -0.15:
        m["prestige"] = round(min(99.0, m["prestige"] + 1.0), 1)
    for x in t.comp.clubs:              # the merry-go-round after a tournament
        if x != s["team"] and x not in s["vacant"]:
            r = rank.index(x) if x in rank else len(rank) - 1
            disappoint = (r - by_elo.index(x)) / max(1, len(rank))
            if g.rng.random() < AFTER_TOURNAMENT + max(0.0, disappoint):
                _open(g, nation(g, x))


# ------------------------------------------------------------------------------------------------ the page
def json(g) -> dict:
    from .positions import detail
    from . import scouting
    from .model import FORMATIONS
    from .styles import STYLES
    s = state(g)
    offers = []
    for o in s["offers"]:
        n = nation(g, o["team"])
        if n:
            offers.append({"id": n.id, "name": n.name, "flag": N.flag(n.name), "strength": strength(g, n), "need": need(g, n),
                           "expires": o["expires"]})
    out = {"offers": offers, "history": s["history"], "team": None}
    n = mine(g)
    if n is None:
        return out
    everybody = intl.pool(g).get(n.name, [])
    pool, chosen = everybody[:80], set(s["squad"])
    shown = pool + [p for p in everybody[80:] if p.id in chosen]        # his picks from the search of every player too
    nw = next_window(g)
    tours = [{"name": t.name, "first": t.windows[0][0].isoformat(), "alive": intl.alive(t, n.id)} for t in _tournaments(g, n.id)]
    rank = [x.id for x in intl.ranked(g)].index(n.id) + 1
    out["team"] = {
        "id": n.id, "name": n.name, "flag": N.flag(n.name), "elo": round(n.elo), "rank": rank, "strength": strength(g, n),
        "since": s["since"], "record": s["record"], "titles": n.titles[-6:], "tournaments": tours,
        "next": {"name": nw[0].name, "date": nw[2].isoformat(), "callup": (nw[2] - timedelta(intl.CAMP_DAYS)).isoformat()} if nw else None,
        "in_window": _in_window(g), "squad_max": SQUAD,
        "tactic": s.get("tactic") or {}, "formations": list(FORMATIONS),
        "styles": [{"id": k, "en": v["en"]} for k, v in STYLES.items()],
        "pool": [{"id": p.id, "name": p.name, "pos": detail(p), "line": p.position, "age": p.age, "rating": round(p.rating),
                  "potential": scouting.potential_view(g, p), "club": g.w.clubs[p.club_id].name if p.club_id in g.w.clubs else None,
                  "injured": p.injured_days, "picked": p.id in chosen} for p in shown],
        "everyone": sum(not p.retired for p in everybody),
        "assistant": [p.id for p in intl.pick_squad(pool, SQUAD)],
    }
    return out


def everyone(g) -> list:
    """Every player of the nation the user coaches, for the search on the Call-ups screen."""
    n = mine(g)
    return intl.pool(g).get(n.name, []) if n else []


def set_squad(g, ids: list) -> str:
    n = mine(g)
    if n is None:
        return "You do not manage a national team."
    ok = {p.id for p in intl.pool(g).get(n.name, [])}
    s = state(g)
    s["squad"] = [i for i in ids if i in ok][:SQUAD]
    left = SQUAD - len(s["squad"])
    return f"Squad saved: {len(s['squad'])} players" + (f"; the assistant picks the other {left}." if left else ".")


def set_tactic(g, formation: str | None, style: str | None) -> str:
    s = state(g)
    s["tactic"] = {**(s.get("tactic") or {}), "formation": formation or None, "style": style or None}
    return "Saved."


def lineup_json(g, t) -> dict:
    """The eleven and bench the user's nation would field in tournament t with his formation and style (the
    players called up for it), for the pre-match screen."""
    from .engine import pick_lineup
    from .positions import detail
    from .season import BENCH_MAX
    team = state(g)["team"]
    players = intl._players(g, t, team)
    tac = tactic(g, players)
    lu = pick_lineup(players, tac, bench_size=BENCH_MAX, familiarity=0.75, available=lambda p: p.injured_days == 0)
    row = lambda p: {"id": p.id, "name": p.name, "pos": detail(p), "age": p.age, "rating": round(p.rating),
                     "club": g.w.clubs[p.club_id].name if p.club_id in g.w.clubs else None, "injured": p.injured_days}
    used = {p.id for p, _ in lu.starters} | {p.id for p in lu.bench}
    return {"formation": tac.formation, "style": tac.style,
            "xi": [dict(row(p), slot=r) for p, r in lu.starters], "bench": [row(p) for p in lu.bench],
            "out": [row(p) for p in players if p.id not in used]}


# ------------------------------------------------------------------------------------------------ the line-up
def squad_players(g) -> list:
    """The players the national team's Lineup screen works with: the squad called up for the current window, or
    before the call-up the squad the user would call up now (his picks, filled by the assistant)."""
    n = mine(g)
    if n is None:
        return []
    if called_now(g):
        t = g.intl[g.next_national_fixture().comp]
        return [g.w.players[i] for i in t.squads.get(n.name, []) if i in g.w.players]
    return pick(g, intl.pool(g).get(n.name, []))


def called_now(g) -> bool:
    """Is the squad called up for the window of the next national match? (A tournament with several windows keeps
    the previous window's squad until the next call-up.)"""
    n = mine(g)
    nxt = g.next_national_fixture() if n is not None and hasattr(g, "next_national_fixture") else None
    t = g.intl.get(nxt.comp) if nxt else None
    if t:
        w = next((i for i, (a, b) in enumerate(t.windows) if a <= nxt.date <= b), None)
        return bool(t.squads.get(n.name)) and w in t.called
    return False


def lineup(g, players):
    """The eleven, bench and set-piece takers of the user's nation: his line-up (Lineup screen, national mode) where
    he made one, the assistant's choice for his formation and style otherwise."""
    from .engine import pick_lineup
    from .season import BENCH_MAX, user_lineup
    tac = tactic(g, players)
    lu = pick_lineup(players, tac, bench_size=BENCH_MAX, familiarity=0.75, available=lambda p: p.injured_days == 0)
    ul = state(g).get("lineup")
    if ul:
        lu = user_lineup(lu, players, ul, ok=lambda p: p.injured_days == 0)
    lu.takers = dict(state(g).get("takers") or {})
    return lu


def set_formation(g, formation: str):
    s = state(g)
    t = dict(s.get("tactic") or {})
    t["formation"] = formation
    s["tactic"] = t
