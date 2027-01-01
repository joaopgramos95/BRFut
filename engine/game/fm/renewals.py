"""Sponsors and kit makers that want to stay when their deal runs out.

Success. Every season each club gets a score from -1 to 1, measured inside the competitions it plays and against
its own size, never by how high it plays: winning the Série C is a success, ending mid-table in the Série A is not.
    the club's own league (the biggest it plays):
        0.30 * place    (1 for the first, -1 for the last)
      + 0.60 * surprise (twice the share of the table between the place its exposure promised and the real one,
                         from -1 to 1)
      + 0.55 for the title, + 0.40 for promotion, - 0.60 for relegation;
    its other leagues (the state league of a national club): a quarter of place and surprise, + 0.20 for the title;
    cups: a title is worth CUP_TITLE, a lost final half of it; the optional tournaments count little.
    Side competitions together move the score by 0.5 at most.
Recent success is the mean of the last three seasons, the latest weighing 3, then 2, then 1.

Renewal. Nothing is renewed by itself: when a deal ends the partner may make an offer for another one, and the club
signs it or takes a better one. The chance of that offer is 0.40 + 0.55 * success after good seasons (95% at most),
0.40 + 0.80 * success after bad ones: about 40% after seasons as expected, 85-95% after titles and promotions, none
once the success is -0.5 or worse. Its new deal
is valued like any offer to the club (never on the old terms alone: a club that grew is paid as what it is now, one
that shrank halfway between), up to 20% better or worse with the success. A partner that leaves makes no other offer
that season. AI clubs stay with the partner unless another offer pays more; the user's renewals wait among
the offers, through new rounds and searches, until the spot is filled or the season ends.
A company on the front and the back decides once, and wants both again.
Companies with invented names do not renew (fm/commercial.py: real ones take their places).
"""
from __future__ import annotations

from . import commercial, exposure

WEIGHTS = (3, 2, 1)
BASE, SLOPE, SLOPE_BAD, HIGH = 0.40, 0.55, 0.80, 0.95
CUP_TITLE = {"continental": 0.45, "cup": 0.30, "pool": 0.30, "extra": 0.10}
OPTIONAL_TITLE = 0.10
SIDE_CAP = 0.5
PAY = 0.20              # how much success moves the new deal's value


def _clip(x, lo=-1.0, hi=1.0):
    return max(lo, min(hi, x))


# ------------------------------------------------------------------------------------------------ success
def table_part(place: int, expected: int, n: int) -> float:
    """What a final place is worth: in the table itself, and against the place the club's size promised."""
    if n < 2:
        return 0.0
    return 0.30 * (1 - 2 * (place - 1) / (n - 1)) + 0.60 * _clip(2 * (expected - place) / (n - 1))


def cup_title(comp, cid: str) -> float:
    from . import entries
    return OPTIONAL_TITLE if entries.is_optional(cid) else CUP_TITLE.get(comp.kind, 0.0)


def season_scores(w, comps: dict, rankings: dict, champions: dict, sizes: dict, relegated, promoted,
                  only: str = None) -> dict:
    """club id -> success of the season in these competitions. sizes: club id -> exposure before the season's end;
    only: work out this club alone."""
    main, tables, side = {}, {}, {}
    for cid, comp in comps.items():
        if comp.kind not in ("league", "state") or (only and only not in comp.clubs):
            continue
        order = [c for c in rankings.get(cid, ()) if c in w.clubs]
        n = len(order)
        if n < 2:
            continue
        ladder = sorted(order, key=lambda c: -sizes.get(c, 0.0))
        promised = {c: i for i, c in enumerate(ladder, 1)}
        level = exposure.league_prestige(cid, w.comps.get(cid))
        for i, c in enumerate(order, 1):
            tables.setdefault(c, []).append((cid, table_part(i, promised[c], n)))
            if c not in main or level > main[c][0]:
                main[c] = (level, cid)
    won = {}
    for key, c in champions.items():
        won.setdefault(c, []).append(key)
        cid = key.split("#")[0]
        comp = comps.get(cid)
        if comp is None or comp.kind in ("league", "state", "pool"):
            continue
        ru = comp.runner_up() if hasattr(comp, "runner_up") else None
        if ru:
            side[ru] = side.get(ru, 0.0) + cup_title(comp, cid) / 2
    out = {}
    for c in ([only] if only else w.clubs):
        own, more = 0.0, side.get(c, 0.0)
        mine = main.get(c, (0, None))[1]
        for cid, part in tables.get(c, ()):
            if cid == mine:
                own += part
            else:
                more += 0.25 * part
        for key in won.get(c, ()):
            cid = key.split("#")[0]
            comp = comps.get(cid)
            if comp is None:
                continue
            if cid == mine:
                own += 0.55 if key == cid else 0.35          # (one of a league's two tournaments)
            else:
                more += 0.20 if comp.kind in ("league", "state") else cup_title(comp, cid)
        own += (0.40 if c in promoted else 0.0) - (0.60 if c in relegated else 0.0)
        out[c] = round(_clip(own + _clip(more, -SIDE_CAP, SIDE_CAP)), 3)
    return out


def sizes(g) -> dict:
    return {c.id: c.exposure for c in g.w.clubs.values()}


def _log(g) -> dict:
    """club id -> [(year, score)], oldest first; a career from before the scores gets its last two seasons."""
    if "success" not in g.__dict__:
        g.success = {}
        _backfill(g, g.success)
    return g.success


def record(g, rankings: dict, champions: dict, relegated, promoted, before: dict):
    """End of season (Game.end_season): every club's score for the year."""
    log = _log(g)
    for c, s in season_scores(g.w, g.comps, rankings, champions, before, relegated, promoted).items():
        log[c] = [x for x in log.get(c, []) if x[0] != g.year][-(len(WEIGHTS) - 1):] + [(g.year, s)]


def _backfill(g, log: dict):
    """A career from before the scores: the two seasons before this one, from its archive. How big a club was is read
    from its exposure history."""
    from . import season as S
    years = [y for y in sorted(getattr(g, "archive", {})) if y < g.year][-(len(WEIGHTS) - 1):]
    for y in years:
        comps = g.archive[y]["comps"]
        after = (g.archive.get(y + 1) or {}).get("comps")
        then = {k: list(c.clubs) for k, c in comps.items() if c.kind in ("league", "state", "pool")}
        down, up = set(), set()
        if after:
            new = {k: list(c.clubs) for k, c in after.items() if c.kind in ("league", "state", "pool")}
            down = S.relegated_clubs(then, new)
            for upper, lower, _ in S.structure.promotion_rules(set(then)):
                up |= set(then.get(lower, ())) & set(new.get(upper, ())) - set(then.get(upper, ()))
        size = {}
        for c in g.w.clubs.values():
            past = [h["score"] for h in c.exposure_history if h["year"] < y]
            size[c.id] = sum(past) / len(past) if past else next(
                (h["level"] for h in c.exposure_history if h["year"] == y), c.exposure)
        ranks = {k: c.ranking() for k, c in comps.items() if c.kind in ("league", "state")}
        champs = {k: who for k, _, who in S.all_titles(comps)}
        for c, s in season_scores(g.w, comps, ranks, champs, size, down, up).items():
            log.setdefault(c, []).append((y, s))


def recent(scores) -> float:
    """Recent success from [(year, score)], oldest first."""
    last = [s for _, s in scores][::-1][:len(WEIGHTS)]
    return sum(w * s for w, s in zip(WEIGHTS, last)) / sum(WEIGHTS[:len(last)]) if last else 0.0


def success(g, club_id: str) -> float:
    return recent(_log(g).get(club_id, []))


def live(g, club_id: str) -> float:
    """Recent success as it stands today: the season under way counts with its places as they are now."""
    from . import confidence, eurosplit
    from .season import all_titles
    view = {k: c for k, c in eurosplit.year_end_view(g)[0].items() if club_id in c.clubs}
    if not any(c.kind in ("league", "state") for c in view.values()):
        view = {k: c for k, c in g.comps.items() if club_id in c.clubs}         # (Europe before July)
    moves = getattr(g, "euro_moves", None) or {}
    down, up, ranks, done = set(moves.get("relegated", ())), set(moves.get("promoted", ())), {}, 0.0
    for cid, comp in view.items():
        if comp.kind not in ("league", "state"):
            continue
        share = confidence.progress(comp)
        if share <= 0:
            continue
        done = max(done, share)
        ranks[cid] = order = comp.ranking()
        if cid not in getattr(g, "euro_closed", {}):
            fall, rise = confidence._spots(cid, set(g.comps))
            place = order.index(club_id) + 1
            if fall and place > len(order) - fall:
                down.add(club_id)
            if rise and place <= rise:
                up.add(club_id)
    past = [x for x in _log(g).get(club_id, []) if x[0] != g.year]
    if not ranks:
        return recent(past)
    champs = {k: who for k, _, who in all_titles(view)}
    now = season_scores(g.w, view, ranks, champs, sizes(g), down, up, only=club_id)[club_id]
    return recent(past + [(g.year, now * done)])


# ------------------------------------------------------------------------------------------------ renewals
def chance(s: float) -> float:
    """The chance that a partner whose deal ends offers another one."""
    return _clip(BASE + (SLOPE if s > 0 else SLOPE_BAD) * s, 0.0, HIGH)


def can_renew(k) -> bool:
    return k.kind == "kit" or bool(k.real_company)


def new_deal(g, club, old, s: float):
    """The partner's offer for another deal on the same spot."""
    k = commercial.make_offer(g.market, club, old.slot, g.year, g.division_factor(club.id), g.rng, (old.partner, True))
    if getattr(old, "also", "") and not commercial.active(club, old.also):
        commercial.with_back(k)
    fair = k.annual if k.annual >= old.annual else (k.annual + old.annual) / 2
    annual = round(fair * (1 + PAY * s), -2)
    ratio = annual / k.annual if k.annual else 1.0
    k.title_bonus, k.continental_bonus = round(k.title_bonus * ratio, -2), round(k.continental_bonus * ratio, -2)
    k.annual, k.renews = annual, old.annual
    return k


def decide(g) -> dict:
    """A new season: every partner whose deal ended with the last one decides. Returns
    club id -> ({slot: new deal}, {partners that leave}); the user's are kept on the game (see with_renewals)."""
    out = {}
    for club in g.w.clubs.values():
        ended = [k for k in club.contracts if k.status == "ended" and k.end() == g.year - 1 and can_renew(k)]
        if not ended:
            continue
        s = success(g, club.id)
        stay, leave = {}, set()
        sides = {k.slot: k for k in ended if k.slot in commercial.OTHER_SIDE}
        front, rear = sides.get("master"), sides.get("back")
        two = bool(front and rear and front.partner == rear.partner)        # two deals of one company: one decision
        for k in ended:
            if two and k is rear:
                continue
            if g.rng.random() < chance(s):
                stay[k.slot] = new_deal(g, club, k, s)
                if two and k is front and not getattr(k, "also", ""):
                    commercial.with_back(stay[k.slot])
                    stay[k.slot].renews = front.annual + rear.annual
            else:
                leave.add(k.partner)
        out[club.id] = (stay, leave)
    stay, leave = out.get(g.user, ({}, set()))
    g.renewals = {"club": g.user, "year": g.year, "deals": stay, "gone": sorted(leave)}
    return out


def mine(g) -> dict:
    r = getattr(g, "renewals", None)
    return r if r and r["club"] == g.user and r["year"] == g.year else {"deals": {}, "gone": []}


def busy(g) -> set:
    """The companies that make the user no ordinary offer: those that left, and those that wait for an answer."""
    r = mine(g)
    return set(r["gone"]) | {k.partner for k in r["deals"].values()}


def with_renewals(g, offers: dict) -> dict:
    """The user's open offers with the renewals first in their spots."""
    club = g.w.clubs[g.user]
    for slot, k in mine(g)["deals"].items():
        if not commercial.active(club, slot) and commercial.may_sign(club, k):
            if getattr(k, "also", "") and commercial.active(club, k.also):
                commercial.front_only(k)
            offers[slot] = [k] + [o for o in offers.get(slot, []) if not getattr(o, "renews", 0.0)]
    return offers


def answered(g, slot: str):
    """The spot went to somebody: the old partner's offer is off the table."""
    mine(g)["deals"].pop(slot, None)


def _and(names: list) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def tell(g):
    """The commercial department's note on who wants to stay and who leaves."""
    from . import messages
    r = mine(g)
    stay, gone = [k.partner for k in r["deals"].values()], r["gone"]
    if not (stay or gone):
        return
    s = success(g, g.user)
    why = "Our recent results make the club attractive." if s >= 0.3 else \
        "Our recent results did not help." if s <= -0.15 else "Our recent results were about what was expected."
    text = [why] + ([("Wants to renew: " if len(stay) == 1 else "Want to renew: ") + f"{_and(stay)}. Nothing is signed yet: compare their offers with the others on the Sponsors page."] if stay else []) \
        + ([f"Will not renew: {_and(gone)}."] if gone else [])
    subject = "No sponsor wants to renew" if not stay else "One sponsor wants to renew" if len(stay) == 1 else \
        f"{len(stay)} sponsors want to renew"
    messages.post(g, "finance", subject, " ".join(text), sender="Commercial department")
