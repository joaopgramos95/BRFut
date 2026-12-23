"""Match engine: line-up selection and a minute-by-minute text simulation.

Expected goals per side come from styles.expected_goals (team metrics from player attributes, the two styles,
familiarity, possession, home advantage, the home crowd). The xG is recomputed every 15 minutes and whenever the
players on the pitch change, so fatigue, substitutions, red cards and injuries change the rest of the match.

Minute by minute (fm/matchmodel.py has the measured rates): open-play goals; penalties (the side's penalty taker
against the keeper); direct free kicks (the free-kick taker); corners (the corner taker's delivery and the two
sides' heading); other set pieces; own goals (mostly defenders); fouls, cards and injuries. Goals follow the
measured distribution over the 90 minutes. Each half gets added time from what stopped play in it.
"""
from __future__ import annotations

import math
import os
import random
from dataclasses import dataclass, field, replace
from typing import Optional

from collections import Counter

from . import matchmodel as MM
from . import styles as S
from . import energy as EN
from . import stylefit
from .model import Player, Tactic
from .positions import LINE, slots_of

INJURY_PER_MIN = 0.12 / 90
# Freestyle mode (a career's or one optional-tournament match's choice): unlimited rolling substitutions (a player
# who came off may come back on), a player recovers condition on the bench, and a side's TENTH_FOUL-th foul of each
# half gives the other side a shootout in the American style (NASL 1977-84, MLS 1996-99): the shooter runs at the
# keeper from 35 yards with five seconds to score (SHOOTOUT_XG for a side's usual best one-on-one player against a
# usual first-choice keeper: the NASL's attempts went in about 40% of the time, matchmodel.shootout_conversion).
TENTH_FOUL = 10
SHOOTOUT_XG = 0.40
# the assistant's rolling changes in Freestyle (Match._rotate): every minute, as many as are worth making
ROTATE_BETTER = 1.02             # a replacement this much better in the role right now comes on
ROTATE_REST_AT = 0.85            # a player this tired comes off to rest ...
ROTATE_REST_KEEP = 0.97          # ... if his replacement is at least this good now
ROTATE_GK_BETTER = 1.10          # the keeper only when hurt or this much worse than the one on the bench
ROTATE_MIN_SPELL = 5             # minutes a player stays on (or off) before the assistant moves him again
BENCH_RECOVERY = 0.005           # condition regained per minute on the bench (Freestyle)
ROLLING_SUBS = 10 ** 6
# rivalry matches: the weaker side's boost (effective strength, not its ratings), by the rivalry's rating
DERBY_MIN = 3.0              # a rivalry rated below this changes nothing on the pitch
DERBY_FROM = 4.0             # rated DERBY_FROM or less: the lower boost; rated 10: the higher
DERBY_BOOST = (0.01, 0.02)
RECOMPUTE_EVERY = 15
FOUL_NORM = sum(1.0 + 0.25 * v["press"] + (0.15 if v["line"] < -0.5 else 0.0) for v in S.STYLES.values()) / len(S.STYLES) * 1.13   # styles as chosen: 28 fouls a match    # minutes; also recomputed at once whenever the players on the pitch change


@dataclass
class Lineup:
    tactic: Tactic
    starters: list            # [(player, role)]
    bench: list               # [player]
    familiarity: float = 0.8  # with tactic.style
    takers: dict = field(default_factory=dict)   # "pen" / "fk" / "corner" -> player id (the side's choice)
    morale: float = 50.0      # the club's morale at kick-off (fm/morale.py)


def pick_lineup(squad: list[Player], tactic: Tactic, bench_size: int = 9, familiarity: float = 0.8,
                available=None) -> Lineup:
    """Best available eleven for the formation's slots (position fit, and how each profile suits the style),
    then the best bench with a keeper. available(p) decides who can play (default: not injured, not suspended)."""
    avail = [p for p in squad if (available(p) if available else p.available)]
    phi = 0.4 + 0.6 * familiarity
    # A player's form, energy and playing style stay fixed during selection.
    # Reuse them for all 11 slots, including repeated positions.
    from .positions import fit
    from .sharpness import factor, of
    weights = {p.id: (phi * stylefit.bonus(p, tactic.style), EN.rest_weight(p.energy),
                      EN.skill_factor(p.energy), factor(of(p))) for p in avail}
    def value(p, slot):
        bonus, rest, energy, sharp = weights[p.id]
        return (p.rating * fit(p, slot) * energy * sharp + bonus * (slot != "GK")) * rest
    chosen = _assign(avail, slots_of(tactic.formation), value)
    chosen = [(p, r) for p, r in chosen if p is not None]
    used = {p.id for p, _ in chosen}
    rest = sorted((p for p in avail if p.id not in used), key=lambda p: -p.rating)
    bench: list[Player] = []
    gk = next((p for p in rest if p.position == "GK"), None)
    if gk:
        bench.append(gk)
    for p in rest:
        if len(bench) >= bench_size:
            break
        if p is not gk:
            bench.append(p)
    return Lineup(tactic, chosen, bench, familiarity)


def roles_of(tactic: Tactic) -> list:
    """Pitch slots of a formation, in order: GK, then the lines from defence to attack, each from left to right
    ('4-3-3' -> GK, LB, CB, CB, RB, CM, CDM, CM, LW, ST, RW)."""
    return slots_of(tactic.formation)


def _assign(players: list, slots: list, value) -> list:
    """Players to slots, best pairs first (value(p, slot)); [(player or None, slot)] in slot order."""
    pairs = sorted(((value(p, s), k, i) for i, p in enumerate(players) for k, s in enumerate(slots)
                    if (s == "GK") == (LINE.get(p.position) == "GK" or p.position == "GK") or len(players) < 11),
                   key=lambda x: -x[0])
    out = [None] * len(slots)
    taken: set = set()
    for _v, k, i in pairs:
        if out[k] is None and i not in taken:
            out[k] = players[i]
            taken.add(i)
    # slots still empty (e.g. no keeper among the players): best of the rest, whatever their position
    for k, s in enumerate(slots):
        if out[k] is None:
            rest = [i for i in range(len(players)) if i not in taken]
            if not rest:
                continue
            i = max(rest, key=lambda i: value(players[i], s))
            out[k] = players[i]
            taken.add(i)
    return [(out[k], s) for k, s in enumerate(slots)]


def arrange(players: list, tactic: Tactic, keeper: Optional[Player] = None) -> list:
    """Give up to eleven players the slots of a formation, each where he fits best: [(player, slot)] in slot
    order. The keeper (given, or the best one) goes in goal."""
    pool = list(players)
    gk = keeper if keeper in pool else (max(pool, key=lambda p: p.skill("GK")) if pool else None)
    slots = slots_of(tactic.formation)
    out = [(gk, "GK")] if gk else []
    pool = [p for p in pool if p is not gk]
    outfield = [s for s in slots if s != "GK"]
    got = _assign(pool, outfield, lambda p, s: p.skill(s)) if pool else []
    by_slot = iter(got)
    res = []
    for s in slots:
        if s == "GK":
            if gk:
                res.append((gk, "GK"))
            continue
        p, _ = next(by_slot)
        if p is not None:
            res.append((p, s))
    return res


@dataclass
class Side:
    club: str
    lineup: Lineup
    on: list = field(default_factory=list)
    goals: int = 0
    subs_left: int = 5
    yellows: dict = field(default_factory=dict)
    minutes_in: dict = field(default_factory=dict)
    minutes_out: dict = field(default_factory=dict)
    used_bench: set = field(default_factory=set)
    condition: dict = field(default_factory=dict)    # player id -> in-match condition (1 = fresh)
    rolling: bool = False                            # Freestyle: unlimited subs, players may come back on
    boost: float = 1.0                               # the weaker side of a rivalry match: its players play above
                                                     # their ratings (effective only, never shown)
    gone: set = field(default_factory=set)           # sent off or injured: cannot come back (Freestyle)
    banked: dict = field(default_factory=dict)       # minutes played in earlier spells on the pitch (Freestyle)

    def __getattr__(self, name):          # a side from a match saved before Freestyle existed
        if name in ("gone", "banked"):
            v = set() if name == "gone" else {}
            self.__dict__[name] = v
            return v
        raise AttributeError(name)

    def memo(self, key: str) -> dict:
        """A store for what stays the same while a match is played in one go (Match.run); in a live match, where the
        user may change things between minutes, a new one every time."""
        m = self.__dict__.get("_memo")
        return {} if m is None else m.setdefault(key, {})

    def weights(self) -> dict:
        """The outfield players on the pitch, and how likely each player on it is to foul or get hurt."""
        m = self.memo("weights")
        if m.get("on") is not self.on:
            m.clear()
            m["on"] = self.on
            m["outfield"] = [(p, r) for p, r in self.on if r != "GK"] or self.on
            m["foul"] = [EN.foul_weight(p.energy) for p, _ in self.on] or [1.0]
            m["hurt"] = [EN.injury_weight(p.energy) for p, _ in self.on]
            m["fouls"], m["hurts"] = sum(m["foul"]), sum(m["hurt"])
        return m

    def pool(self) -> list:
        """Who may come on: the bench, and (Freestyle) every player of the day's squad who is off the pitch now,
        unless he was sent off or hurt."""
        on = {p.id for p, _ in self.on}
        if not self.rolling:
            return [p for p in self.lineup.bench if p.id not in self.used_bench and not p.injured_days]
        seen, out = set(), []
        for p in [q for q, _ in self.lineup.starters] + list(self.lineup.bench):
            if p.id in on or p.id in seen or p.id in self.gone or p.injured_days:
                continue
            seen.add(p.id)
            out.append(p)
        return out

    def leave(self, pid: str, minute: int):
        if self.rolling and pid in self.minutes_in and pid not in self.minutes_out:
            self.banked[pid] = self.banked.get(pid, 0) + max(0, minute - self.minutes_in[pid])
        self.minutes_out[pid] = minute

    def enter(self, pid: str, minute: int):
        self.minutes_in[pid] = minute
        self.minutes_out.pop(pid, None)
        if not self.rolling:
            self.condition[pid] = 1.0
        else:
            self.condition.setdefault(pid, 1.0)

    @property
    def style(self) -> str:
        return self.lineup.tactic.style

    expect: Optional[dict] = None                     # players per line the side set out with (roles)

    def metrics(self) -> dict:
        return S.team_metrics(self.on, self.expect or self.lineup.tactic.slots(), self.condition,
                              self.lineup.tactic.style, self.lineup.familiarity,
                              team_morale=getattr(self.lineup, "morale", 50.0),
                              boost=getattr(self, "boost", 1.0), memo=self.memo("metrics"))

    def set_expect(self):
        """The players per line the side is set out with now. A side short of players (a red card, an injury with no
        change left) stays short however it is set out: the outfield lines share the missing ones."""
        e = {"GK": 0, "DF": 0, "MF": 0, "FW": 0}
        for _, r in self.on:
            e[LINE.get(r, "MF")] += 1
        outfield = len(self.on) - e["GK"]
        if 0 < outfield < 10:
            for k in ("DF", "MF", "FW"):
                e[k] *= 10 / outfield
        self.expect = e


@dataclass
class Result:
    home: str
    away: str
    home_goals: int
    away_goals: int
    events: list                      # (minute, club, kind, player name, extra)
    pens: Optional[tuple] = None
    possession: float = 0.5           # home share
    xg: tuple = (0.0, 0.0)
    player_minutes: dict = field(default_factory=dict)
    ratings: dict = field(default_factory=dict)
    injuries: dict = field(default_factory=dict)
    reds: list = field(default_factory=list)
    yellows: list = field(default_factory=list)
    scorers: list = field(default_factory=list)
    assists: list = field(default_factory=list)


def _weighted(rng: random.Random, items: list, weights: list):
    total = sum(weights)
    if total <= 0:
        return rng.choice(items)
    x = rng.random() * total
    for it, w in zip(items, weights):
        x -= w
        if x <= 0:
            return it
    return items[-1]


def _scorer_weight(p: Player, role: str, style: str) -> float:
    base = {"FW": 1.0, "MF": 0.45, "DF": 0.13, "GK": 0.0}[LINE[role]]
    if role in ("CAM", "CF"):
        base = 0.7
    a = p.attrs
    if style in ("jogo_direto", "cruzamentos", "bola_parada"):
        q = .5 * a.get("aerial", 50) + .5 * a.get("shooting", 50)
    elif style == "futebol_arte":
        q = .5 * a.get("technique", 50) + .5 * a.get("shooting", 50)
    elif style in ("contra_ataque", "transicao_rapida"):
        q = .5 * a.get("pace", 50) + .5 * a.get("shooting", 50)
    else:
        q = a.get("shooting", 50)
    return base * max(1.0, q) ** 2


ASSIST_WEIGHT = {"FW": 0.7, "MF": 1.0, "DF": 0.35, "GK": 0.02}


def _substitute(side: Side, minute, out: Player, role: str, events: list) -> bool:
    """minute: the minute as shown (67 or '90+2'); minutes played count the regular minute."""
    label = minute
    if isinstance(minute, str):
        minute = int(minute.split("+")[0])
    if side.subs_left <= 0:
        return False
    cands = side.pool()                    # the bench was picked for this match
    if not cands:
        return False
    best = max(cands, key=lambda p: p.skill(role) * side.condition.get(p.id, 1.0))
    side.on = [(p, r) if p is not out else (best, role) for p, r in side.on]
    side.used_bench.add(best.id)
    side.leave(out.id, minute)
    side.enter(best.id, minute)
    side.subs_left -= 1
    events.append((label, side.club, "sub", best.name, out.name))
    return True


def _remove(side: Side, p: Player, minute: int):
    side.on = [(q, r) for q, r in side.on if q is not p]
    side.gone.add(p.id)
    side.leave(p.id, minute)


def _taker(side: "Side", kind: str):
    """The side's chosen taker when he is on the pitch, else the best of the outfield players for it."""
    known = side.memo("takers")
    if known.get("on") is not side.on:
        known.clear()
        known["on"] = side.on
    if kind not in known:
        on = [p for p, r in side.on if r != "GK"] or [p for p, _ in side.on]
        want = (getattr(side.lineup, "takers", None) or {}).get(kind)
        known[kind] = next((p for p in on if p.id == want), None) or \
            (max(on, key=MM.TAKER_SKILL[kind]) if on else None)
    return known[kind]


def _keeper(side: "Side"):
    return next((p for p, r in side.on if r == "GK"), None)



HALF_END = {1: 45, 2: 90, 3: 105, 4: 120}
ET_WEIGHT = MM.time_weight(85, 0, 2) * 0.9      # goal intensity of an extra-time minute

PEN_TEST = float(os.environ.get("BRFUT_PEN_RATE", "1"))   # testing only: multiplies the penalty rate

# Shots and their xG. A goal comes from a shot: the shot gets a chance quality q (its xG) and goes in with
# probability q, so the xG is the sum of the chances actually created and moves when they happen. The shot rate is
# the goal rate divided by the mean chance quality, so the expected goals are exactly what they were.
BIG_CHANCE = 0.30            # a chance at least this good is a "big chance" (commentary when it is missed)
OPEN_BIG = 0.13              # share of big chances among open-play shots for an average attack
OPEN_SMALL_MEAN = 0.052      # mean xG of the other open-play shots (long shots, half-chances)
SP_XG = (0.03, 0.21)         # other set pieces (free kicks into the box, long throws): headers, uniform xG
SP_XG_MEAN = sum(SP_XG) / 2
CORNER_SHOT = 0.35           # share of corners that end in a shot
PEN_XG = MM.PEN_CONVERSION   # the xG of a penalty
MISSES = ("wide", "blocked", "post")       # a shot that misses the target: how
MISS_W = (0.6, 0.3, 0.1)

class Match:
    """A match that can be played a minute at a time (live matchday) or all at once (simulate).

    The clock: minutes 1-45, then the first half's added time, half time, minutes 46-90 and the second half's added
    time. `label` is the minute as shown (67, or '45+2'). In a live matchday `hold_ht` keeps a match at half time
    until every match of the day gets there.

    Extra time: when `et_base` is set (a decisive cup match whose rules have extra time: the goals each side already
    has in the tie from earlier legs, (home, away)), a tie still level at the end of the 90 minutes goes on for two
    halves of 15 minutes (half 3: 91-105, half 4: 106-120, each with its own little added time); each side gets one
    more substitution. `hold_et` keeps the match at the break before extra time (the user's live match) until
    start_extra_time(). The penalty shoot-out, when still level, is played by the competition afterwards.

    The user may change their side between minutes: substitutions (sub), swapping two players' positions on
    the pitch (swap) and the tactic (set_tactic). Every change forces a recomputation of the expected goals."""

    freestyle = False                          # (a match saved before Freestyle existed)
    referee = None                             # {"name", "strict", ...} (fm/referees.py), None: an average one
    mark = ({"attack": 1.0, "fouls": 1.0, "yellow": 1.0, "red": 1.0},) * 2      # (or before marking intensity)

    def __init__(self, home: str, away: str, home_lineup: Lineup, away_lineup: Lineup, rng: random.Random,
                 neutral: bool = False, auto_subs=(True, True), crowd: Optional[float] = None,
                 freestyle: bool = False):
        self.home, self.away, self.rng = home, away, rng
        self.freestyle = freestyle             # Freestyle mode: rolling subs, the tenth foul's free kick
        self.neutral = neutral                 # a final at a neutral ground: no home edge (finance, morale read it)
        self.auto_subs = list(auto_subs)
        self.sides = [Side(home, home_lineup, list(home_lineup.starters)),
                      Side(away, away_lineup, list(away_lineup.starters))]
        for s in self.sides:
            for p, _ in s.on:
                s.minutes_in[p.id] = 0
                s.condition[p.id] = 1.0
            if freestyle:
                s.rolling, s.subs_left = True, ROLLING_SUBS
            s.set_expect()
        self.half_fouls = {}                   # half -> [fouls of each side] (the tenth foul's free kick)
        self.events: list = []
        self.injuries: dict = {}
        self.reds: list = []
        self.booked: list = []
        self.scorers: list = []
        self.assists: list = []
        self.own_goals: list = []
        self.pens_missed: list = []
        # home advantage without the crowd, times what this crowd is worth (matchmodel.crowd_factor)
        # crowd: matchmodel.crowd_factor of the home ground's fill (None: a normal crowd, the old home factor)
        self.hf = 1.0 if neutral else S.HOME_FACTOR / MM.crowd_factor(1.0) * (crowd or MM.crowd_factor(1.0))
        self.xg_rate = [0.0, 0.0]
        self.xg_total = [0.0, 0.0]
        self.poss_sum, self.poss = 0.0, 0.5
        self.shots = [0, 0]
        self.on_target = [0, 0]
        self.fouls = [0, 0]
        self.corners = [0, 0]
        self.seen_on = [None, None]
        self.last = 1
        self.minute = 0              # regular minute (0-90)
        self.extra = 0               # added minute being played (0 in regular time)
        self.half = 1
        self.added = [None, None]    # added time of each half, set when its 45th/90th minute is over (4 with extra time)
        self.tick = 0                # minutes played, added time included
        self.at_ht = False
        self.hold_ht = False
        self._finished = False
        self.counts = {1: Counter(), 2: Counter(), 3: Counter(), 4: Counter()}   # what stopped play, per half
        self.et_base = None          # (home, away) goals from earlier legs: a decisive tie with extra time
        self.at_et_break = False
        self.hold_et = False
        self.dirty = False
        self.pens_result = None      # a shoot-out already played (the user's, with his takers)
        self.ask_pen: set = set()    # sides whose penalties wait for the user's choice of taker (live)
        self.pending_pen = None      # {"side", "label", "kind"}: a penalty or shootout waiting for its taker
        self.pending_more: list = [] # others awarded in the same minute
        self.whistle_due = False     # the end of the half was not looked at yet: a kick is still to be taken
        self.kicks: list = []
        self._style_params()

    def _style_params(self):
        st = [s.style for s in self.sides]
        self.st = st
        self.fam = [s.lineup.familiarity for s in self.sides]
        # pressing and defending deep both cost more fouls; normalised so the styles average the measured rate
        self.foul = [(1.0 + 0.25 * S.STYLES[x]["press"] + (0.15 if S.STYLES[x]["line"] < -0.5 else 0.0)) / FOUL_NORM
                     for x in st]
        # how hard each side marks (matchmodel.marking_effect): its fouls and cards, the opponent's attack
        self.mark = [MM.marking_effect(getattr(s.lineup.tactic, "marking", MM.MARKING_DEFAULT)) for s in self.sides]
        self.foul = [f * k["fouls"] * self._strict("fouls") for f, k in zip(self.foul, self.mark)]
        self.inj = [INJURY_PER_MIN * S.STYLES[x]["drain"] for x in st]

    @property
    def finished(self) -> bool:
        return self._finished

    @property
    def label(self):
        """The minute as shown: 67, or '45+2' in added time (also '105+1', '120+2' in extra time)."""
        if self.extra:
            return f"{HALF_END[self.half]}+{self.extra}"
        return self.minute

    @property
    def phase(self) -> str:
        if self._finished:
            return "FT"
        if self.at_ht:
            return "HT"
        if self.at_et_break:
            return "ETB"
        return {1: "1H", 2: "2H"}.get(self.half, "ET")

    def start_second_half(self):
        if self.half == 1:
            self.half, self.extra, self.at_ht = 2, 0, False

    def needs_extra_time(self) -> bool:
        if self.et_base is None:
            return False
        return self.sides[0].goals + self.et_base[0] == self.sides[1].goals + self.et_base[1]

    def start_extra_time(self):
        if self.at_et_break:
            self.at_et_break = False
            self.half, self.extra = 3, 0
            self.added += [None] * (4 - len(self.added))
            for s in self.sides:
                s.subs_left += 1          # an extra substitution in extra time
            self.dirty = True

    # ---------------------------------------------------------------- user changes
    def sub(self, i: int, out_id: str, in_id: str) -> str:
        s = self.sides[i]
        if s.subs_left <= 0:
            return "No substitutions left."
        out = next(((p, r) for p, r in s.on if p.id == out_id), None)
        inn = next((p for p in s.pool() if p.id == in_id), None)
        if not out or not inn:
            return "Pick a player on the pitch and one on the bench."
        if inn.id not in {q.id for q in s.pool()}:
            return f"{inn.name} cannot come on."
        p, role = out
        s.on = [(inn, role) if q is p else (q, r) for q, r in s.on]
        s.used_bench.add(inn.id)
        if p.id in self.injuries:
            s.gone.add(p.id)                   # hurt: he does not come back (Freestyle)
        s.leave(p.id, self.minute)
        s.enter(inn.id, self.minute)
        s.subs_left -= 1
        self.counts[self.half]["substitution"] += 1
        self.events.append((self.label or 1, s.club, "sub", inn.name, p.name))
        self.dirty = True
        return ""

    def swap(self, i: int, a_id: str, b_id: str):
        """Two players on the pitch exchange positions (roles)."""
        s = self.sides[i]
        ia = next((k for k, (p, _) in enumerate(s.on) if p.id == a_id), None)
        ib = next((k for k, (p, _) in enumerate(s.on) if p.id == b_id), None)
        if ia is None or ib is None:
            return
        (pa, ra), (pb, rb) = s.on[ia], s.on[ib]
        s.on[ia], s.on[ib] = (pb, ra), (pa, rb)      # each takes the other's place on the pitch
        self.dirty = True

    def set_roles(self, i: int, roles: dict, formation: Optional[str] = None):
        """Free positioning: player id -> role (from where the user put him on the pitch)."""
        s = self.sides[i]
        s.on = [(p, roles.get(p.id, r)) for p, r in s.on]
        if formation:
            s.lineup.tactic = replace(s.lineup.tactic, formation=formation)
        s.set_expect()
        self._style_params()
        self.dirty = True

    def set_tactic(self, i: int, tactic: Tactic, familiarity: Optional[float] = None):
        """New formation and/or style; with a new formation the players on the pitch are given the roles that
        suit them best (keeper stays in goal)."""
        s = self.sides[i]
        old = s.lineup.tactic
        s.lineup.tactic = tactic
        if familiarity is not None:
            s.lineup.familiarity = familiarity
        if tactic.formation != old.formation:
            gk = next((p for p, r in s.on if r == "GK"), None)
            s.on = arrange([p for p, _ in s.on], tactic, keeper=gk)
            s.set_expect()
        self._style_params()
        self.dirty = True

    def _strict(self, what: str) -> float:
        """What the referee's strictness does to the fouls, the yellow or the red cards per foul."""
        return MM.STRICTNESS[self.referee["strict"]][what] if self.referee else 1.0

    def set_referee(self, referee):
        self.referee = referee
        self._style_params()

    def set_marking(self, i: int, level):
        """How hard side i marks from now on (0-100)."""
        s = self.sides[i]
        s.lineup.tactic = replace(s.lineup.tactic, marking=MM.marking_level(level))
        self._style_params()
        self.dirty = True

    def set_takers(self, i: int, takers: dict):
        self.sides[i].lineup.takers = dict(takers)

    # ---------------------------------------------------------------- one minute
    def run(self):
        """Play the match (or the rest of it) to the end in one go."""
        for s in self.sides:
            s._memo = {}                    # what does not change meanwhile is worked out once (Side.memo)
        try:
            while not self.finished:
                self.step()
        finally:
            for s in self.sides:
                del s._memo

    def step(self):
        if self._finished or getattr(self, "pending_pen", None):
            return
        if self.at_ht:
            if self.hold_ht:
                return
            self.start_second_half()
        if self.at_et_break:
            if self.hold_et:
                return
            self.start_extra_time()
        end = HALF_END[self.half]
        if self.minute < end:
            self.minute += 1
        else:
            self.extra += 1
        self.tick += 1
        self._play_minute()
        if getattr(self, "pending_pen", None):
            self.whistle_due = True         # the kick is taken before the referee may end the half
        else:
            self._whistle()

    def _whistle(self):
        """The referee's board at 45'/90', and the whistle at the end of the added time."""
        self.whistle_due = False
        end = HALF_END[self.half]
        if self.minute == end and self.added[self.half - 1] is None:
            c = dict(self.counts[self.half])
            if self.half <= 2:
                c["injury_stoppage"] = c.get("injury_stoppage", 0) + _poisson(self.rng, MM.MINOR_STOPPAGES_PER_HALF)
                self.added[self.half - 1] = MM.added_minutes(self.half, c, self.rng)
            else:                 # extra time: a minute or two at most
                mean = 0.5 + 0.4 * c.get("goal", 0) + 0.3 * c.get("substitution", 0) + 0.3 * c.get("card", 0)
                self.added[self.half - 1] = int(max(0, min(3, round(mean + self.rng.gauss(0, 0.6)))))
        if self.minute == end and self.extra >= (self.added[self.half - 1] or 0):
            if self.half == 1:
                self.at_ht = True
            elif self.half == 2 and self.needs_extra_time():
                self.at_et_break = True
            elif self.half == 3:
                self.half, self.extra = 4, 0      # ends are changed, no break
            else:
                self._finished = True

    def _fatigue(self):
        """Fatigue of the minutes since it was last counted (and, Freestyle, the bench getting its legs back)."""
        sides, st = self.sides, self.st
        if self.tick > self.last:
            for s in sides:
                if s.rolling:             # Freestyle: the players resting on the bench get their legs back
                    on = {p.id for p, _ in s.on}
                    for pid, c in s.condition.items():
                        if pid not in on and c < 1.0:
                            s.condition[pid] = min(1.0, c + (self.tick - self.last) * BENCH_RECOVERY)
            mins = self.tick - self.last
            for i, s in enumerate(sides):
                condition, drain = s.condition, s.memo("drain")
                for p, _ in s.on:
                    d = drain.get(p.id)
                    if d is None:
                        d = drain[p.id] = (S.fatigue_per_minute(st[i], p.attrs.get("stamina", 60)),
                                           EN.fatigue_factor(p.energy))
                    condition[p.id] = max(0.6, condition.get(p.id, 1.0) - mins * d[0] * d[1])
            self.last = self.tick

    def _recompute(self):
        sides, st, fam = self.sides, self.st, self.fam
        self._fatigue()
        self.dirty = False
        self.seen_on = [s.on for s in sides]
        m = [s.metrics() for s in sides]
        self.poss = S.possession(m[0], m[1], st[0], st[1], fam[0], fam[1])
        self.xg_rate = [S.expected_goals(m[0], m[1], st[0], st[1], fam[0], fam[1], self.poss, self.hf) / 90.0,
                        S.expected_goals(m[1], m[0], st[1], st[0], fam[1], fam[0], 1 - self.poss, 1 / self.hf) / 90.0]
        self.xg_rate = [x * self.mark[1 - i]["attack"] if s.on else 0.0
                        for i, (x, s) in enumerate(zip(self.xg_rate, sides))]
        if self.tick == 1:
            self.kickoff_xg = [x * 90.0 for x in self.xg_rate]   # what the match promised (for the board)

    def _goal(self, i: int, scorer, tag: str = "", assist=None, xg=None, how=None):
        s = self.sides[i]
        s.goals += 1
        self.counts[self.half]["goal"] += 1
        if tag == "OG":
            self.own_goals.append(scorer.id)
        else:
            self.shots[i] += 1
            self.on_target[i] += 1
            self.scorers.append(scorer.id)
        if assist is not None:
            self.assists.append(assist.id)
        ev = (self.label, s.club, "goal", scorer.name, assist.name if assist else "", tag)
        if xg is not None:                  # the chance's xG (none for own goals), and how a shootout went in
            ev += (round(xg, 2),) + ((how,) if how else ())
        self.events.append(ev)

    def _shot(self, i: int, shooter, q: float, tag: str = "", assist=None):
        """A shot by side i worth q expected goals: a goal with probability q, else saved or off target. A big chance
        that is missed makes the commentary."""
        s, rng = self.sides[i], self.rng
        self.xg_total[i] += q
        if rng.random() < q:
            self._goal(i, shooter, tag, assist(shooter) if assist else None, q)
            return True
        self.shots[i] += 1
        if rng.random() < 0.22 + 0.3 * q:
            self.on_target[i] += 1
            how = "saved"
        else:
            how = _weighted(rng, list(MISSES), list(MISS_W))
        if q >= BIG_CHANCE:
            self.events.append((self.label, s.club, "chance", shooter.name, how, round(q, 2)))
        return False

    def _penalty(self, i: int, taker):
        """A penalty kick by taker for side i: a goal, or saved / off the post / wide / over the bar."""
        if taker is None:
            return None
        s, o, rng = self.sides[i], self.sides[1 - i], self.rng
        self.xg_total[i] += PEN_XG
        if rng.random() < MM.pen_conversion(taker, _keeper(o)):
            self._goal(i, taker, "P", xg=PEN_XG)
            return "goal"
        self.shots[i] += 1
        r = rng.random()
        how = "saved" if r < 0.7 else "post" if r < 0.78 else "wide" if r < 0.9 else "over"
        if how == "saved":
            self.on_target[i] += 1
        self.pens_missed.append(taker.id)
        self.events.append((self.label, s.club, "penmiss", taker.name, how, ""))
        return how

    def _ask(self, i: int, kind: str):
        """The user's side has a penalty ("pen") or a shootout ("so"): the match waits for his choice of taker. A
        second one in the same minute waits its turn."""
        d = {"side": i, "label": self.label, "kind": kind}
        if getattr(self, "pending_pen", None):
            self.pending_more = list(getattr(self, "pending_more", None) or []) + [d]
        else:
            self.pending_pen = d

    def take_penalty(self, pid):
        """The awarded penalty or shootout, taken by the player pid (the user's choice; the usual taker if he is not
        on). When none is left to take, the half ends if its time was up."""
        pp = getattr(self, "pending_pen", None)
        if not pp:
            return None
        i, kind = pp["side"], pp.get("kind", "pen")
        more = list(getattr(self, "pending_more", None) or [])
        self.pending_pen, self.pending_more = (more[0] if more else None), more[1:]
        taker = next((p for p, r in self.sides[i].on if p.id == pid), None) or _taker(self.sides[i], kind)
        how = self._shootout(i, taker) if kind == "so" else self._penalty(i, taker)
        if not self.pending_pen and getattr(self, "whistle_due", False):
            self._whistle()
        return how

    def _assist(self, s: "Side", scorer, kind: str):
        pool = [(p, r) for p, r in s.on if p is not scorer]
        if not pool:
            return None
        return _weighted(self.rng, pool, [ASSIST_WEIGHT[LINE[r]] * p.attrs.get("passing", 50) for p, r in pool])[0]

    def _play_minute(self):
        if self.tick % RECOMPUTE_EVERY == 1 or self.dirty or any(s.on is not o for s, o in zip(self.sides, self.seen_on)):
            self._recompute()
        sides, rng, st = self.sides, self.rng, self.st
        self.poss_sum += self.poss
        # extra time: the late-match goal rate, a little lower (tired legs, cautious sides)
        w = MM.time_weight(self.minute, self.extra, self.half) if self.half <= 2 else ET_WEIGHT
        events = self.events
        for i, s in enumerate(sides):
            o = sides[1 - i]
            if not s.on:
                continue
            g = self.xg_rate[i] * MM.GOAL_SCALE * MM.ease(s.goals - o.goals)      # expected goals per minute, all kinds
            attack = g * 90.0 / MM.GOALS_PER_TEAM            # 1 for an average side
            outfield = s.weights()["outfield"]
            # open play: shots of varying quality; a better attack makes more of them big chances
            big = max(0.05, min(0.25, OPEN_BIG * max(0.2, attack) ** 0.35))
            mean_q = big * 0.5 + (1 - big) * OPEN_SMALL_MEAN
            if rng.random() < g * MM.SHARE["open"] * w / mean_q:
                q = rng.uniform(BIG_CHANCE, 0.70) if rng.random() < big else \
                    min(BIG_CHANCE - 0.01, 0.015 + rng.expovariate(1.0 / (OPEN_SMALL_MEAN - 0.015)))
                shooter, _ = _weighted(rng, outfield, [_scorer_weight(p, r, st[i]) for p, r in outfield])
                self._shot(i, shooter, q, "", lambda sc: self._assist(s, sc, "open") if rng.random() < MM.ASSISTED_OPEN else None)
            # penalty
            if rng.random() < g * MM.SHARE["pen"] / MM.PEN_CONVERSION * w * PEN_TEST:
                self._foul(1 - i)
                if i in getattr(self, "ask_pen", ()):
                    self._ask(i, "pen")                                    # the user picks the taker
                else:
                    self._penalty(i, _taker(s, "pen"))
            # direct free kick
            fks = self.mark[1 - i]["fouls"]                  # the opponent's heavy marking: more free kicks
            if rng.random() < MM.FK_ATTEMPTS_PER_TEAM / 90.0 * attack * w * fks:
                taker = _taker(s, "fk")
                if taker is not None:
                    self._shot(i, taker, MM.fk_conversion(taker, _keeper(o)), "FK")
            # corners
            if rng.random() < MM.CORNERS_PER_TEAM / 90.0 * max(0.3, attack) ** 0.5 * S.STYLES[st[i]].get("corners", 1.0):
                self.corners[i] += 1
                taker = _taker(s, "corner")
                if taker is not None and rng.random() < CORNER_SHOT:
                    conv = MM.corner_conversion(taker, [p for p, r in s.on if p is not taker and r != "GK"],
                                                [p for p, r in o.on if r != "GK"]) * w
                    pool = [(p, r) for p, r in s.on if p is not taker and r != "GK"] or [(taker, "")]
                    shooter, _ = _weighted(rng, pool, [MM.CORNER_LINE.get(LINE.get(r, "MF"), .3) *
                                                       MM.aerial_skill(p) ** 2 for p, r in pool])
                    self._shot(i, shooter, min(0.9, conv / CORNER_SHOT * rng.uniform(0.5, 1.5)), "",
                               lambda sc: taker if sc is not taker and rng.random() < 0.85 else None)
            # other set pieces (free kicks into the box, throw-ins): the free-kick taker delivers, a header
            if rng.random() < g * MM.SHARE["setpiece"] * w / SP_XG_MEAN * fks:
                taker = _taker(s, "fk")
                pool = [(p, r) for p, r in s.on if p is not taker and r != "GK"] or s.on
                shooter, _ = _weighted(rng, pool, [MM.CORNER_LINE.get(LINE.get(r, "MF"), .3) *
                                                   MM.aerial_skill(p) ** 2 for p, r in pool])
                self._shot(i, shooter, rng.uniform(*SP_XG), "",
                           lambda sc: taker if taker is not None and rng.random() < 0.8 else None)
            # own goal: one of the other side's players puts it in his own net
            if o.on and rng.random() < g * MM.SHARE["og"] * w:
                unlucky, _ = _weighted(rng, o.on, [MM.OG_LINE[LINE.get(r, "MF")] for _, r in o.on])
                self._goal(i, unlucky, "OG")
            # fouls committed by this side, and the cards they bring
            w8 = s.weights()
            tired = w8["foul"]
            if rng.random() < MM.FOULS_PER_TEAM / 90.0 * self.foul[i] * w8["fouls"] / len(tired):
                self._foul(i)
                careful = MM.BOOKED_FOUL_WEIGHT * self.mark[i].get("booked", 1.0)
                p, r = _weighted(rng, s.on, [(0.4 if rr == "GK" else (1.3 if LINE[rr] == "DF" else 1.0)) *
                                             (careful if s.yellows.get(pp.id) else 1.0) * tw
                                             for (pp, rr), tw in zip(s.on, tired)])
                u = rng.random()
                red = MM.STRAIGHT_RED_PER_FOUL * self.mark[i]["red"] * self._strict("red")
                yellow = MM.YELLOW_PER_FOUL * self.mark[i]["yellow"] * self._strict("yellow")
                if u < red:
                    self.counts[self.half]["card"] += 1
                    events.append((self.label, s.club, "red", p.name, ""))
                    _remove(s, p, self.minute)
                    self.reds.append(p.id)
                    if r == "GK" and s.on:
                        q, _ = max(s.on, key=lambda x: x[0].skill("GK"))
                        s.on = [(x, "GK" if x is q else rr) for x, rr in s.on]
                elif u < red + yellow:
                    self.counts[self.half]["card"] += 1
                    s.yellows[p.id] = s.yellows.get(p.id, 0) + 1
                    self.booked.append(p.id)
                    if s.yellows[p.id] == 2:
                        events.append((self.label, s.club, "red", p.name, "second yellow"))
                        _remove(s, p, self.minute)
                        self.reds.append(p.id)
                    else:
                        events.append((self.label, s.club, "yellow", p.name, ""))
            # injuries
            w8 = s.weights()                     # (a red card may have changed who is on)
            hurt = w8["hurt"]
            if s.on and rng.random() < self.inj[i] * w8["hurts"] / len(hurt):
                p, r = _weighted(rng, s.on, hurt)
                days = int(rng.choice([3, 5, 7, 10, 14, 21, 30, 45, 60, 90]) * (0.7 + 0.6 * rng.random()))
                self.injuries[p.id] = days
                s.gone.add(p.id)
                self.counts[self.half]["injury_stoppage"] += 1
                events.append((self.label, s.club, "injury", p.name, f"{days} days"))
                if not self.auto_subs[i]:
                    # the user's side in a live match: the injured player limps on until the user takes him off
                    s.condition[p.id] = min(s.condition[p.id], 0.35)
                elif not _substitute(s, self.label, p, r, events):
                    _remove(s, p, self.minute)
                else:
                    self.counts[self.half]["substitution"] += 1
        if self.freestyle:
            if any(self.auto_subs):
                self._fatigue()               # the assistant judges on this minute's legs
            for i, s in enumerate(sides):
                if self.auto_subs[i]:
                    self._rotate(i)
            return
        if self.half == 2 and not self.extra and self.minute in (60, 70, 80):
            for i, s in enumerate(sides):
                if not self.auto_subs[i] or s.subs_left <= 0:
                    continue
                tired = sorted((x for x in s.on if x[1] != "GK"), key=lambda x: s.condition[x[0].id] * x[0].energy)
                for p, r in tired[:2 if self.minute < 80 else 1]:
                    if s.condition[p.id] < 0.95 or p.energy < 85 or self.minute >= 70:
                        if _substitute(s, self.label, p, r, events):
                            self.counts[self.half]["substitution"] += 1
        if self.half >= 3 and not self.extra and self.minute in (91, 106):
            for i, s in enumerate(sides):
                if not self.auto_subs[i] or s.subs_left <= 0:
                    continue
                tired = sorted((x for x in s.on if x[1] != "GK"), key=lambda x: s.condition[x[0].id] * x[0].energy)
                if tired and _substitute(s, self.label, tired[0][0], tired[0][1], events):
                    self.counts[self.half]["substitution"] += 1

    def set_rivalry(self, rating: float):
        """A rivalry match (rating 0-10): the side that is weaker on the day (its players' effective attack and
        defence, with fitness, sharpness and morale) plays above itself: DERBY_BOOST[0] (1%) for a rivalry rated DERBY_FROM
        or less, up to DERBY_BOOST[1] (2%) for one of 10 (the engine is steep: 2% moves a favourite's chances by
        5-8 points), but never past the stronger side's level (the gap narrows, it does not turn).
        Effective strength only: the ratings shown do not change."""
        self.rivalry = rating
        if rating < DERBY_MIN:
            return
        def level(s):
            m = s.metrics()
            return m["gen_attack"] + m["gen_defence"]
        lv = [level(s) for s in self.sides]
        if min(lv) <= 0 or abs(lv[0] - lv[1]) < 1e-9:
            return
        weak = 0 if lv[0] < lv[1] else 1
        want = DERBY_BOOST[0] + (DERBY_BOOST[1] - DERBY_BOOST[0]) * max(0.0, min(1.0, (rating - DERBY_FROM) / (10 - DERBY_FROM)))
        self.sides[weak].boost = min(1.0 + want, lv[1 - weak] / lv[weak])
        self.dirty = True

    def _foul(self, i: int):
        """A foul by side i; in Freestyle its tenth of the half gives the other side a 35-yard shootout."""
        self.fouls[i] += 1
        self.counts[self.half]["foul"] += 1
        if not hasattr(self, "half_fouls"):
            self.half_fouls = {}
        hf = self.half_fouls.setdefault(self.half, [0, 0])
        hf[i] += 1
        if self.freestyle and hf[i] == TENTH_FOUL:
            self._tenth_fk(1 - i)

    def _tenth_fk(self, i: int):
        """The tenth foul's shootout for side i: the user picks who takes his (live), any other side's best does."""
        if not self.sides[i].on:
            return
        if i in getattr(self, "ask_pen", ()):
            self._ask(i, "so")
        else:
            self._shootout(i, _taker(self.sides[i], "so"))

    def _shootout(self, i: int, taker):
        """taker runs at the keeper from 35 yards with five seconds to score: a goal (SO), or a miss; how it went is
        a "way_end" of MM.shootout_outcome, for the narration. Without a shot (the keeper got there first, or the
        time ran out) none is counted."""
        if taker is None:
            return None
        s, keeper, rng = self.sides[i], _keeper(self.sides[1 - i]), self.rng
        q = MM.shootout_conversion(taker, keeper)
        self.xg_total[i] += q
        scored = rng.random() < q
        how = MM.shootout_outcome(taker, keeper, scored, rng)
        if scored:
            self._goal(i, taker, "SO", xg=q, how=how)
            return how
        end = how.split("_")[1]
        if end in MM.SHOOTOUT_SHOT_ENDS:
            self.shots[i] += 1
        if end == "saved":
            self.on_target[i] += 1
        self.events.append((self.label, s.club, "somiss", taker.name, how, round(q, 2)))
        return how

    def _rotate(self, i: int):
        """Freestyle, the assistant's rolling changes, every minute and as many as are worth making: a player comes
        off when someone fresher plays his role better now (ROTATE_BETTER), or to rest when he is tired
        (ROTATE_REST_AT) and his replacement is nearly as good now (ROTATE_REST_KEEP), to come back later with his
        legs; an injured player at once. Nobody moves again within ROTATE_MIN_SPELL minutes of his last move; the
        keeper only when hurt or clearly worse than the one on the bench (ROTATE_GK_BETTER)."""
        s, minute = self.sides[i], self.minute
        condition, mins_in, mins_out, injuries = s.condition, s.minutes_in, s.minutes_out, self.injuries
        # role -> ({player id: skill}, the squad from the best to the worst in it): a player's skill does not change
        # during a match played in one go (run), so it is worked out once; in a live match, once a minute
        worth = s.__dict__.get("_memo")
        worth = {} if worth is None else worth.setdefault("worth", {})
        squad = worth.get("squad")
        if squad is None:
            squad = worth["squad"] = list({p.id: p for p in [q for q, _ in s.lineup.starters] + list(s.lineup.bench)
                                           }.values())
        moved = set()
        for _ in range(len(s.on)):
            best_move, best_gain = None, 0.0
            on = {p.id for p, _ in s.on}
            tops = {}                         # role -> (the best man for it off the pitch, his worth now)
            for p, r in s.on:
                pid = p.id
                hurt = pid in injuries
                if pid in moved or (not hurt and minute - mins_in.get(pid, 0) < ROTATE_MIN_SPELL):
                    continue
                gk = r == "GK"
                role = worth.get(r)
                if role is None:
                    skills = {x.id: x.skill(r) for x in squad}
                    role = worth[r] = skills, sorted(((-skills[x.id], k, x) for k, x in enumerate(squad)
                                                      if (x.position == "GK") == gk), key=lambda t: t[:2])
                if r not in tops:
                    q, new, at = None, -1.0, 0
                    for v, k, x in role[1]:
                        if -v < new:
                            break                       # the rest are worse even with fresh legs
                        xid = x.id
                        if xid in on or xid in moved or minute - mins_out.get(xid, -99) < ROTATE_MIN_SPELL \
                                or xid in s.gone or x.injured_days:
                            continue
                        v = -v * condition.get(xid, 1.0)
                        if v > new or (v == new and k < at):
                            q, new, at = x, v, k
                    tops[r] = q, new
                q, new = tops[r]
                if q is None:
                    continue
                now = role[0].get(pid)
                if now is None:
                    now = role[0][pid] = p.skill(r)
                legs = condition.get(pid, 1.0)
                now = now * legs * (0.35 if hurt else 1.0)
                if gk:
                    ok = hurt or new > now * ROTATE_GK_BETTER
                else:
                    ok = hurt or new > now * ROTATE_BETTER or \
                        (legs <= ROTATE_REST_AT and condition.get(q.id, 1.0) > legs + 0.05
                         and new >= now * ROTATE_REST_KEEP)
                if ok:
                    gain = new / max(now, 1e-6) + (1.0 if hurt else 0.0) + (1.0 - legs)
                    if gain > best_gain:
                        best_move, best_gain = (p, r, q), gain
            if not best_move:
                return
            p, r, q = best_move
            if p.id in self.injuries:
                s.gone.add(p.id)
            s.on = [(q, r) if x is p else (x, rr) for x, rr in s.on]
            s.leave(p.id, minute)
            s.enter(q.id, minute)
            s.used_bench.add(q.id)
            moved |= {p.id, q.id}
            self.counts[self.half]["substitution"] += 1
            self.events.append((self.label, s.club, "sub", q.name, p.name))
            self.dirty = True

    def result(self) -> "Result":
        sides, rng = self.sides, self.rng
        n = max(1, self.tick)
        res = Result(self.home, self.away, sides[0].goals, sides[1].goals,
                     [e for e in self.events if e[2] != "chance"], None, self.poss_sum / n,
                     (round(self.xg_total[0], 2), round(self.xg_total[1], 2)), injuries=self.injuries, reds=self.reds,
                     yellows=self.booked, scorers=self.scorers, assists=self.assists)
        res.fouls, res.corners, res.own_goals = list(self.fouls), list(self.corners), list(self.own_goals)
        full = 120 if self.half >= 3 else 90
        for s, other in ((sides[0], sides[1]), (sides[1], sides[0])):
            diff = s.goals - other.goals
            on_now = {p.id for p, _ in s.on}
            for pid, m_in in s.minutes_in.items():
                if s.rolling:                     # every spell on the pitch (Freestyle)
                    mins = s.banked.get(pid, 0) + (full - m_in if pid in on_now else 0)
                    res.player_minutes[pid] = max(1, mins)
                else:
                    res.player_minutes[pid] = max(1, s.minutes_out.get(pid, full) - m_in)
                r = 6.3 + 0.25 * max(-2, min(2, diff)) + rng.gauss(0, 0.45)
                r += 1.0 * self.scorers.count(pid) + 0.5 * self.assists.count(pid)
                r -= 0.8 * self.own_goals.count(pid) + 0.6 * self.pens_missed.count(pid)
                if pid in self.reds:
                    r -= 1.5
                res.ratings[pid] = round(max(3.0, min(10.0, r)), 1)
        return res

    # ---------------------------------------------------------------- penalty shoot-out
    def shootout(self, orders=(None, None)):
        """Five kicks each, then sudden death, with the players on the pitch. orders[i]: the kickers of side i in
        order (player ids, the user's choice); otherwise the best penalty takers first, the keeper last.
        Returns (home, away) and keeps every kick in self.kicks."""
        rng = self.rng
        seqs = []
        for i, s in enumerate(self.sides):
            on = [p for p, _ in s.on]
            want = [pid for pid in (orders[i] or []) if any(p.id == pid for p in on)]
            gk = _keeper(s)
            rest = sorted((p for p in on if p.id not in want), key=lambda p: (p is gk, -MM.pen_skill(p)))
            seqs.append([next(p for p in on if p.id == pid) for pid in want] + rest)
        keepers = [_keeper(s) for s in self.sides]
        score, kicks = [0, 0], []
        k = 0
        while True:
            for i in (0, 1):
                seq = seqs[i]
                p = seq[k % len(seq)] if seq else None
                ok = p is not None and rng.random() < MM.pen_conversion(p, keepers[1 - i]) - 0.02
                score[i] += ok
                kicks.append((i, p.name if p else "", bool(ok)))
                if k < 5:     # decided before the five kicks are over?
                    left = [5 - k - (1 if j <= i else 0) for j in (0, 1)]
                    if score[0] + left[0] < score[1] or score[1] + left[1] < score[0]:
                        self.kicks = kicks
                        return score[0], score[1]
            k += 1
            if k >= 5 and score[0] != score[1]:
                self.kicks = kicks
                return score[0], score[1]


def _poisson(rng: random.Random, lam: float) -> int:
    n, p, l = 0, rng.random(), math.exp(-lam)
    while p > l:
        n += 1
        p *= rng.random()
    return n


def simulate(home: str, away: str, home_lineup: Lineup, away_lineup: Lineup, rng: random.Random,
             neutral: bool = False, auto_subs=(True, True), freestyle: bool = False) -> Result:
    m = Match(home, away, home_lineup, away_lineup, rng, neutral, auto_subs, freestyle=freestyle)
    m.run()
    return m.result()


def shootout(home_lineup: Lineup, away_lineup: Lineup, rng: random.Random) -> tuple[int, int]:
    """A shoot-out between two line-ups (the starters), for matches not played through a Match object."""
    m = Match("", "", home_lineup, away_lineup, rng, neutral=True)
    return m.shootout()
