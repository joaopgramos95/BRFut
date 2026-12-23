"""A replay of a knockout the user missed: the 2031 Campeonato Pernambucano knockout, which the game played on its
own while Central waited for the other groups (fixed in server.season_step). The user takes Central for the eight
clubs' knockout, two legs a round, then goes back to his club.

The calendar does not move during the replay: every leg is dated today and played as a live matchday of its own,
so the user's real club and every other competition wait. The matches leave no trace on the players (no
fatigue, injuries, cards or season statistics carry over); the result replaces the 2031 knockout in the archive,
the honours list and, if Central win, the manager's titles."""
from __future__ import annotations

import copy
from datetime import date
from typing import Optional

from .competition import Competition, KnockoutStage
from .engine import shootout

ID = "REPLAY"


def active(g) -> Optional[dict]:
    return getattr(g, "replay", None)


def setup(g, year: int, cid: str, club: str):
    """Start a replay of competition `cid` of `year` (a group stage then a knockout), the user managing `club`."""
    old = g.archive[year]["comps"][cid]
    ko = old.stages[-1]
    assert isinstance(ko, KnockoutStage)
    name = f"{old.name} {year} · knockout (replay)"
    stage = KnockoutStage("Knockout", ko.n, ko.legs, ko.final_legs)
    comp = Competition(ID, name, old.country, list(ko.clubs), [stage], "state")
    comp.dates = [[g.date] * stage.slots()]
    stage.draw(ID, 0, comp.dates[0], list(ko.clubs))
    keep = ("energy", "injured_days", "bans", "cards")
    snap = {pid: {k: copy.deepcopy(getattr(g.w.players[pid], k)) for k in keep}
            for c in ko.clubs for pid in g.w.clubs[c].player_ids}
    g.replay = {"year": year, "cid": cid, "club": club, "home": g.user, "comp": comp, "snap": snap,
                "lineup": getattr(g, "user_lineup", None), "starters": list(getattr(g, "user_starters", []) or []),
                "fixed": getattr(g, "fixed_lineup", None),
                "done": False}
    g.comps[ID] = comp
    g.user = club
    g.user_lineup, g.user_starters, g.fixed_lineup = None, [], None
    g.news.append(f"{g.date}: Replay: you take {g.w.clubs[club].name} for the {name}. The calendar waits; "
                  f"after the last match you go back to {g.w.clubs[g.replay['home']].name}.")


def _leg(comp) -> list:
    """The next leg of the current round: the first unplayed match of every tie."""
    st = comp.stages[0]
    r = len(st.rounds) - 1
    out, seen = [], set()
    for f in st.fixtures:
        if f.round == r and not f.played and f.tie not in seen:
            seen.add(f.tie)
            out.append(f)
    return out


def next_fixture(g):
    rp = active(g)
    if not rp or rp["done"]:
        return None
    return next((f for f in _leg(rp["comp"]) if rp["club"] in (f.home, f.away)), None)


def live_start(g) -> Optional[dict]:
    rp = active(g)
    comp = rp["comp"]
    games = [{"comp": ID, "f": f, "m": g.start_match(comp, f, live=True)} for f in _leg(comp)]
    user = next((i for i, x in enumerate(games) if rp["club"] in (x["f"].home, x["f"].away)), None)
    if user is None:
        return None
    g.live = {"games": games, "user": user, "minute": 0, "phase": "1H"}
    return g.live


def _finish(g, comp, f, m):
    m.hold_ht = False
    m.run()
    res = m.result()
    lh, la = m.sides[0].lineup, m.sides[1].lineup
    f.home_goals, f.away_goals = res.home_goals, res.away_goals
    f.events = res.events
    f.stats = {"possession": round(res.possession, 3), "xg": res.xg,
               "styles": (lh.tactic.style, la.tactic.style), "shots": list(m.shots), "on_target": list(m.on_target)}
    st = comp.stages[0]
    if f.decisive and st.needs_pens(f):
        f.pens = m.pens_result or m.shootout()
        f.events.append((120, "", "pens", f"{f.pens[0]}-{f.pens[1]}", ""))


def live_finish(g):
    rp, lv = active(g), g.live
    comp = rp["comp"]
    for x in lv["games"]:
        _finish(g, comp, x["f"], x["m"])
    comp.after_matches()
    target = lv["games"][lv["user"]]["f"]
    g.live = None
    finish_rest(g)
    return target


def quick(g):
    """The next leg without watching it."""
    rp = active(g)
    comp = rp["comp"]
    target = next_fixture(g)
    for f in _leg(comp):
        _finish(g, comp, f, g.start_match(comp, f))
    comp.after_matches()
    finish_rest(g)
    return target


def finish_rest(g):
    """Once the user's club is out (or the final is over), the remaining legs are played at once and the
    replay is done: there is nothing left for the user to play in it."""
    rp = active(g)
    comp = rp["comp"]
    st = comp.stages[0]
    while not st.winner and next_fixture(g) is None:
        leg = _leg(comp)
        if not leg:
            break
        for f in leg:
            _finish(g, comp, f, g.start_match(comp, f))
        comp.after_matches()
    _restore_players(g)
    if st.winner:
        rp["done"] = True


def _restore_players(g):
    for pid, vals in active(g)["snap"].items():
        p = g.w.players.get(pid)
        if p:
            for k, v in vals.items():
                setattr(p, k, v)


def close(g) -> Optional[str]:
    """After the final: write the result into the past season and hand the user back his club."""
    rp = active(g)
    if not rp or not rp["done"]:
        return None
    comp, year, cid, club = rp["comp"], rp["year"], rp["cid"], rp["club"]
    st = comp.stages[0]
    old = g.archive[year]["comps"][cid]
    idx = len(old.stages) - 1
    ko_old = old.stages[idx]
    # the replay's matches take the real 2031 dates and the competition's id in the archive
    dates = ko_old._dates
    for f in st.fixtures:
        first = sum(st.round_legs(k) for k in range(f.round))
        leg = 1 if (st.round_legs(f.round) == 2 and f.decisive) else 0
        f.comp, f.stage = cid, idx
        f.date = dates[first + leg] if first + leg < len(dates) else f.date
    st._comp, st._idx, st._dates = cid, idx, dates
    old.stages[idx] = st
    ranking = old.ranking()
    winner, runner = st.winner, ranking[1] if len(ranking) > 1 else None
    for h in g.history:
        if h["year"] == year:
            h["champions"][cid] = winner
            h.setdefault("names", {})[cid] = old.name
            h.setdefault("kinds", {})[cid] = old.kind
            if runner:
                h["runners_up"][cid] = runner
            if h.get("user_position", {}).get(cid) is not None and club in ranking:
                h["user_position"][cid] = ranking.index(club) + 1
    from . import jobs
    m = jobs.career(g)
    name = g.w.clubs[club].name
    if winner == club:
        m["titles"].append({"year": year, "comp": old.name, "cid": cid, "kind": old.kind, "club": name,
                            "club_id": club})
        m["prestige"] = round(min(99.0, m["prestige"] + 1.0), 1)
        text = f"{name} win the {old.name} {year} in the replay!"
    else:
        text = f"Replay over: {g.w.clubs[winner].name} win the {old.name} {year}."
    del g.comps[ID]
    g.user = rp["home"]
    g.user_lineup, g.user_starters = rp["lineup"], rp["starters"]
    g.fixed_lineup = rp.get("fixed")
    g.replay = None
    text += f" Back to {g.w.clubs[g.user].name}."
    g.news.append(f"{g.date}: {text}")
    return text
