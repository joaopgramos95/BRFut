"""The board's goals in the cups (national and continental) and, far gentler, in the optional tournaments.

A goal is a round to reach, set like the league targets by the club's exposure against the other entrants: the Nth
biggest club is asked for one round less than its size promises, the clear favourite for the cup itself, and a small
club for a single win. An optional tournament asks for a round less again, pays little and costs next to nothing.
Goals are set the day the club is in the draw (sync) and judged the day its run ends (settle).
"""
from __future__ import annotations

from .competition import KnockoutStage, RoundRobinStage, RussianCup

KINDS = ("cup", "continental", "extra")
MET, MET_STEP = 5.0, 1.5                 # board confidence: goal met, and each round beyond it
MISSED, MISSED_STEP, MISSED_MAX = -3.0, -2.0, -8.0
SOFT_MET, SOFT_STEP, SOFT_MISSED = 1.5, 0.5, -0.4          # the optional tournaments
YOUTH = 0.2                              # an optional tournament left to the U20 side
ONE_WIN = "Win at least one match"
NAMES = {1: "Win the trophy", 2: "Reach the final", 4: "Reach the semi-finals", 8: "Reach the quarter-finals",
         16: "Reach the round of 16", 32: "Reach the round of 32"}
WHERE = {1: "Winners", 2: "Final", 4: "Semi-finals", 8: "Quarter-finals", 16: "Round of 16", 32: "Round of 32"}


def is_goal(ob: dict) -> bool:
    return "steps" in ob


def ladder(comp, club: str) -> list[int]:
    """What the club can reach from where it enters, as the number of clubs left at each step (0 = a group stage),
    down to 1, the trophy."""
    if isinstance(comp, RussianCup):
        return [0, 8, 2, 1]
    out = [0] if isinstance(comp.stages[0], RoundRobinStage) else []
    ko = comp.stages[-1]
    if not isinstance(ko, KnockoutStage):
        return []
    first = 0
    if not out:
        first = next((r for r, e in enumerate(getattr(ko, "entries", [])) if club in e), 0)
    return out + [2 ** (ko.n_rounds - r) for r in range(first, ko.n_rounds)] + [1]


def run(comp, club: str) -> tuple[int, bool]:
    """(the clubs left at the last step the club reached, is it still in?)."""
    if comp.champion() == club:
        return 1, False
    over = comp.finished()
    if isinstance(comp, RussianCup):
        _, rpl, _, fin = comp.stages
        return (2 if club in fin.clubs else 8 if club in rpl.clubs else 0), not over
    ko = comp.stages[-1]
    grouped = isinstance(comp.stages[0], RoundRobinStage)
    if club not in ko.clubs:
        return 0, not over and not (grouped and ko.clubs)
    r = next((k for k, e in enumerate(getattr(ko, "entries", [])) if club in e), 0)
    if club in getattr(ko, "_byes", []):
        r = 1
    for k, ties in enumerate(ko.rounds):
        for t, tie in enumerate(ties):
            if club in tie:
                r = max(r, k)
                if ko.tie_winner(k, t) == club:
                    r = max(r, k + 1)
        if k < len(getattr(ko, "byes", [])) and club in ko.byes[k]:
            r = max(r, k + 1)
    out = any(club in lost for lost in ko.eliminated)
    return 2 ** max(0, ko.n_rounds - r), not over and not out


def wins(comp, club: str) -> int:
    n = 0
    for f in comp.fixtures:
        if f.played and club in (f.home, f.away):
            a, b = (f.home_goals, f.away_goals) if f.home == club else (f.away_goals, f.home_goals)
            n += a > b or bool(a == b and f.pens and (f.pens[0] > f.pens[1]) == (f.home == club))
    return n


def goal(g, comp, club: str) -> dict | None:
    from . import confidence, startmode
    steps = ladder(comp, club)
    if len(steps) < 2:
        return None
    soft = comp.kind == "extra"
    entrants = [c for c in comp.clubs if c in g.w.clubs]
    n = len(entrants)
    size = lambda c: (g.w.clubs[c].exposure, g.w.clubs[c].reputation)
    rank = sorted(entrants, key=size, reverse=True).index(club) + 1
    exp, mood = rank, 0 if soft else startmode.target(g, club, 50, 100) - 50
    if mood:                             # a billionaire's board asks for a round more, a broke club's for one less
        exp = max(1, rank // 2) if mood < 0 else min(n, rank * 2)
    first = steps[1]
    lead = g.w.clubs[club].exposure - max((g.w.clubs[c].exposure for c in entrants if c != club), default=0.0)
    left = 1                             # the last `left` clubs: what its size promises ...
    while left < exp:
        left *= 2
    left *= 4 if soft else 1 if exp == 1 and lead >= confidence.TITLE_LEAD else 2      # ... and leniency
    if len(steps) == 2 and steps[0]:     # a single tie for a trophy: asked only of the bigger club
        if exp > 1:
            return None
        target = 1
    elif exp > first * (0.6 if soft else 1.25):
        target = None                    # a small club among big ones
    else:
        target = next((s for s in steps[1:] if s <= left), 1)
    if target is None:
        label = ONE_WIN
    elif steps[0] == 0 and target == first and first > 1:
        st = comp.stages[0]
        label = "Get out of the group stage" if len(st.groups) > 1 else f"Finish in the top {st.advance}"
        if len(st.groups) > 1 and st.advance == 1 and not st.best_extra:
            label = "Win the group"
    elif target in NAMES:
        label = NAMES[target]
    else:
        k = steps.index(target)
        label = "Win the first tie" if k == 1 else f"Win {k} ties"
    return {"comp": comp.id, "name": comp.name, "target": target, "label": label, "expected": rank, "n": n,
            "exposure": round(g.w.clubs[club].exposure, 1), "steps": steps, "soft": soft}


def beyond(ob: dict, comp, club: str) -> int:
    """Rounds past the goal (0: just met; negative: rounds short of it)."""
    at = run(comp, club)[0]
    steps = ob["steps"]
    i = steps.index(at) if at in steps else 0
    if ob["target"] is None:
        return max(0, i - 1) if i or wins(comp, club) else -1
    return i - steps.index(ob["target"])


def sync(g):
    """A goal for each cup the club is still in and has none for; none for cups no longer on the calendar."""
    from . import confidence
    if not g.user:
        return
    c = confidence.state(g)
    c["objectives"] = [o for o in c["objectives"] if not is_goal(o) or o["comp"] in g.comps]
    have = {o["comp"] for o in c["objectives"]}
    for cid, comp in g.comps.items():
        if comp.kind in KINDS and cid not in have and comp.stages and g.user in comp.clubs and run(comp, g.user)[1]:
            ob = goal(g, comp, g.user)
            if ob:
                c["objectives"].append(ob)
    c["objectives"].sort(key=lambda o: (is_goal(o), bool(o.get("soft"))))


def settle(g):
    """Judge the runs that have ended."""
    from . import confidence, extras, messages
    if not g.user:
        return
    c = confidence.state(g)
    for ob in c["objectives"]:
        if not is_goal(ob) or "met" in ob:
            continue
        comp = g.comps.get(ob["comp"])
        if comp is None or g.user not in comp.clubs or run(comp, g.user)[1]:
            continue
        k = beyond(ob, comp, g.user)
        ob["met"], ob["where"] = k >= 0, where(comp, g.user)
        if ob["soft"]:
            d = SOFT_MET + SOFT_STEP * k if k >= 0 else SOFT_MISSED
            if ob["comp"] in extras.state(g)["u20"]:
                d *= YOUTH
        else:
            d = MET + MET_STEP * k if k >= 0 else max(MISSED_MAX, MISSED + MISSED_STEP * (-k - 1))
        confidence._move(c, "board", d)
        if k >= 0:
            confidence._move(c, "fans", d)                       # the fans had the same goal in mind
        if k >= 0:
            messages.note(g, "board", f"{ob['name']}: the board's goal was met. {ob['label']}.",
                          subject="Cup goal met")
        elif not ob["soft"]:
            messages.note(g, "board", f"{ob['name']}: the board's goal was missed. {ob['label']}.",
                          subject="Cup goal missed")
    confidence.check(g)


def daily(g):
    settle(g)
    sync(g)


def where(comp, club: str) -> str:
    at = run(comp, club)[0]
    if at == 0:
        return "Group stage" if len(comp.stages[0].groups) > 1 else "League phase"
    return WHERE.get(at, "Early rounds")


def view(g, ob: dict) -> dict:
    """For the Office page: how the run stands."""
    out = {"cup": True, "soft": ob["soft"], "where": ob.get("where"), "met": ob.get("met")}
    comp = g.comps.get(ob["comp"])
    if comp is None or "met" in ob:
        return out
    if any(f.played and g.user in (f.home, f.away) for f in comp.fixtures):
        out["where"] = where(comp, g.user)
        out["met"] = True if beyond(ob, comp, g.user) >= 0 else None
    return out
