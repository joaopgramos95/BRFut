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
from functools import lru_cache
from operator import itemgetter

from . import matchmodel as MM
from . import styles as S
from . import energy as EN
from . import stylefit
from . import mind as MD
from . import tactics as TB
from . import matchrules as MR
from .model import Player, Tactic
from .positions import LINE, slots_of

INJURY_PER_MIN = 0.12 / 90
# The rules a match is played by are in fm/matchrules.py; these are the numbers of Freestyle's.
# Freestyle mode (a career's or one optional-tournament match's choice): unlimited rolling substitutions (a player
# who came off may come back on), a player recovers condition on the bench, and a side's tenth foul of each
# half gives the other side a shootout in the American style (NASL 1977-84, MLS 1996-99): the shooter runs at the
# keeper from 35 yards with five seconds to score (SHOOTOUT_XG for a side's usual best one-on-one player against a
# usual first-choice keeper: the NASL's attempts went in about 40% of the time, matchmodel.shootout_conversion).
SHOOTOUT_XG = 0.40
# the assistant's rolling changes in Freestyle (Match._rotate): every minute, as many as are worth making
ROTATE_BETTER = 1.02             # a replacement this much better in the role right now comes on
ROTATE_REST_AT = 0.85            # a player this tired comes off to rest ...
ROTATE_REST_KEEP = 0.97          # ... if his replacement is at least this good now
ROTATE_GK_BETTER = 1.10          # the keeper only when hurt or this much worse than the one on the bench
ROTATE_MIN_SPELL = 5             # minutes a player stays on (or off) before the assistant moves him again
BENCH_RECOVERY = 0.005           # condition regained per minute on the bench (Freestyle)
ROLLING_SUBS = 10 ** 6
# Freestyle's blue card, between the yellow and the red, as the IFAB planned to try it in 2024: for dissent or for a foul
# that stops a promising attack the player sits out BLUE_MINUTES and his side plays a player short meanwhile. Two yellows make a
# blue; three yellows, a blue and a yellow (in either order) or two blues are a red. BLUE_SHARE of what is a yellow card
# elsewhere is a blue one.
BLUE_MINUTES = 10
BLUE_SHARE = 0.20
BLUE_DISSENT = 0.35              # of the blue cards, those for dissent
# What the rules of Experimental mode do (fm/matchrules.py; estimates, nothing of it is played by professionals):
NO_OFFSIDE = (1.15, 0.12)        # chances without offside: more for everyone, and more still against a high line
OFFSIDE_SHARE = 0.72             # of the goals disallowed, those for offside
BIG_GOALS = 1.18                 # a shot at goals half a metre wider and 25 cm higher (area +13%, the corners most of all)
KEEPER_SHOT = {"usual": 1.0, "nohold": 1.04, "nohands": 1.60}
REBOUND = {"usual": 0.0, "nohold": 0.22, "nohands": 0.28}     # of the shots saved, those that fall to an attacker
REBOUND_XG = (0.12, 0.42)
FAR_XG = 0.045                   # an open-play shot worth less than this is one from outside the box
RED_MINUTES = 10                 # a sent-off player's replacement comes on after so many
EXTRA_HALF = {45: 15, 30: 10, 20: 7}
# The clock that stops with the play: each of its minutes is one of football. The ball is in play for about 56 minutes of a
# match (55:51 in the 2026 Brasileirão, by MKT Esportivo's figures) of some 98 on the running clock: a minute of play
# brings as much as this many minutes of the running clock, in chances, fouls, injuries and tiredness.
PLAY_MINUTE = 98 / 56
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
    pairs, few = [], len(players) < 11
    for i, p in enumerate(players):
        keeper, known = LINE.get(p.position) == "GK" or p.position == "GK", {}
        for k, s in enumerate(slots):
            if few or (s == "GK") == keeper:
                v = known.get(s)              # (two centre-backs: the same worth)
                if v is None:
                    v = known[s] = -value(p, s)
                pairs.append((v, k, i))
    pairs.sort(key=itemgetter(0))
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
    spells: bool = False                             # a player may be back on after some time off (rolling, or blue cards)
    boost: float = 1.0                               # the weaker side of a rivalry match: its players play above
                                                     # their ratings (effective only, never shown)
    gone: set = field(default_factory=set)           # sent off or injured: cannot come back (Freestyle)
    banked: dict = field(default_factory=dict)       # minutes played in earlier spells on the pitch (Freestyle)
    blues: dict = field(default_factory=dict)        # player id -> blue cards (Freestyle)
    bin: dict = field(default_factory=dict)          # player id -> who sits out a blue card now, see Match._sit_out

    def __getattr__(self, name):          # a side from a match saved before Freestyle (or its blue card) existed
        if name in ("gone", "banked", "blues", "bin"):
            v = set() if name == "gone" else {}
            self.__dict__[name] = v
            return v
        raise AttributeError(name)

    def memo(self, key: str) -> dict:
        """A store for what stays the same while a match is played in one go (Match.run); in a live match, where the
        user may change things between minutes, a new one every time."""
        m = self.__dict__.get("_memo")
        return {} if m is None else m.setdefault(key, {})

    # ---- the head, the day and the board (fm/mind.py, fm/tactics.py); plain defaults: a side without them
    form = None                 # player id -> his form today; None: everyone at his usual level
    form_rng = None
    big = 0.0                   # how big the match is, 0-1
    lift = 1.0                  # the captain and the team's chemistry (fm/chemistry.py)
    duty = None                 # player id -> (role with the ball, role without it)
    board = None

    def pack(self, p) -> tuple:
        """mind.pack, looked up once a match."""
        d = self.__dict__.get("_packs")
        if d is None:
            d = self.__dict__["_packs"] = {}
        v = d.get(p.id)
        if v is None:
            v = d[p.id] = MD.pack(p)
        return v

    def day(self, p, slot: str) -> float:
        """What he is worth today against his usual level: form, head, and how his role suits him."""
        f = 1.0
        if self.form is not None:
            f = self.form.get(p.id)
            if f is None:
                k = self.pack(p)
                f = self.form[p.id] = k[0] * max(0.88, min(1.12, 1.0 + self.form_rng.gauss(0.0, k[1]) + self.big * k[2]))
        if self.duty:
            f *= TB.role_factor(p, self.duty.get(p.id))
        if self.board and p.id in (self.board.get("mark") or ()):
            f *= 0.985                          # one eye on his man
        return f

    def set_board(self):
        """The board of the side's tactic, for the players on the pitch in their places."""
        self.board = getattr(self.lineup.tactic, "board", None) or None
        self.duty = TB.duty_of(self.on, self.board) if self.board else None

    def take_place(self, new, old):
        """new comes on for old: his role on the board, his orders and his man."""
        if self.duty and old.id in self.duty:
            self.duty[new.id] = self.duty.pop(old.id)

    def weights(self) -> dict:
        """The outfield players on the pitch, and how likely each player on it is to foul or get hurt."""
        m = self.memo("weights")
        if m.get("on") is not self.on:
            m.clear()
            m["on"] = self.on
            m["outfield"] = [(p, r) for p, r in self.on if r != "GK"] or self.on
            m["foul"] = [EN.foul_weight(p.energy) for p, _ in self.on] or [1.0]
            m["hurt"] = [EN.injury_weight(p.energy) for p, _ in self.on]
            if self.form is not None:
                m["foul"] = [w * self.pack(p)[3] for w, (p, _) in zip(m["foul"], self.on)] or [1.0]
                m["hurt"] = [w * self.pack(p)[5] for w, (p, _) in zip(m["hurt"], self.on)]
            od = (self.board or {}).get("orders")
            if od:
                m["foul"] = [w * (1 + .35 * (od.get(p.id) or {}).get("tackle", 0)) for w, (p, _) in zip(m["foul"], self.on)]
            m["fouls"], m["hurts"] = sum(m["foul"]), sum(m["hurt"])
        return m

    def pool(self) -> list:
        """Who may come on: the bench, and (Freestyle) every player of the day's squad who is off the pitch now,
        unless he was sent off or hurt, or is sitting out a blue card."""
        on = {p.id for p, _ in self.on}
        if not self.rolling:
            return [p for p in self.lineup.bench if p.id not in self.used_bench and not p.injured_days]
        seen, out = set(), []
        for p in [q for q, _ in self.lineup.starters] + list(self.lineup.bench):
            if p.id in on or p.id in seen or p.id in self.gone or p.id in self.bin or p.injured_days:
                continue
            seen.add(p.id)
            out.append(p)
        return out

    def leave(self, pid: str, minute: int):
        if (self.rolling or self.spells) and pid in self.minutes_in and pid not in self.minutes_out:
            self.banked[pid] = self.banked.get(pid, 0) + max(0, minute - self.minutes_in[pid])
        self.minutes_out[pid] = minute

    def enter(self, pid: str, minute: int):
        self.minutes_in[pid] = minute
        self.minutes_out.pop(pid, None)
        if not (self.rolling or self.spells):
            self.condition[pid] = 1.0
        else:
            self.condition.setdefault(pid, 1.0)

    @property
    def style(self) -> str:
        return self.lineup.tactic.style

    expect: Optional[dict] = None                     # players per line the side set out with (roles)

    def metrics(self) -> dict:
        kw = dict(team_morale=getattr(self.lineup, "morale", 50.0), boost=getattr(self, "boost", 1.0) * self.lift,
                  mind=self.day if (self.form is not None or self.board) else None)
        m = S.team_metrics(self.on, self.expect or self.lineup.tactic.slots(), self.condition,
                           self.lineup.tactic.style, self.lineup.familiarity, memo=self.memo("metrics"), **kw)
        off = (self.board or {}).get("off")
        if off and off != self.lineup.tactic.formation:      # without the ball the side stands in another shape
            on = self._off_places(off)
            if on:
                d = S.team_metrics(on, Tactic(off).slots(), self.condition, self.lineup.tactic.style,
                                   self.lineup.familiarity, memo=self.memo("metrics_off"), **kw)
                for k in ("block", "back_pace", "air_def", "gen_defence", "press", "gk"):
                    m[k] = d[k]
        return m

    def _off_places(self, off: str):
        """Who stands where in the shape without the ball: each man the place that suits him best."""
        known = self.memo("off_places")
        if known.get("on") is not self.on or known.get("off") != off:
            known.clear()
            gk = next((p for p, r in self.on if r == "GK"), None)
            known.update(on=self.on, off=off, places=arrange([p for p, _ in self.on], Tactic(off), keeper=gk)
                         if len(self.on) >= 8 else None)
        return known["places"]

    def touches(self, other: "Side") -> dict:
        """player id -> (how often the shot is his, how often the last pass is, how good his shots are): playstyles,
        weak foot, skill moves, his role and orders, and the opponent who follows him."""
        known = self.memo("touches")
        if known.get("on") is self.on and known.get("other") is other.on and known.get("board") is self.board:
            return known["t"]
        od, duty = (self.board or {}).get("orders") or {}, self.duty or {}
        t = {}
        for p, r in self.on:
            a = b = q = 1.0
            if self.form is not None:
                k = self.pack(p)
                b, q = k[7], k[6]
            if duty or od:
                x = TB.touch(p.id, duty, od)
                a, b, q = a * x[0], b * x[1], q * x[2]
            t[p.id] = (a, b, q)
        mark = (other.board or {}).get("mark")
        if mark:
            mine, theirs = {p.id: p for p, r in self.on if r != "GK"}, {p.id: p for p, _ in other.on}
            for mk, tg in mark.items():
                if mk in theirs and tg in mine:
                    s = TB.marking_strength(theirs[mk], mine[tg])
                    a, b, q = t[tg]
                    t[tg] = (a * (1 - s), b * (1 - s), q)
        known.update(on=self.on, other=other.on, board=self.board, t=t)
        return t

    def followed(self, other: "Side") -> float:
        """What this side's attack is worth with the opponent's man-markers on its players: more the better the man
        who is followed is than the rest."""
        mark = (other.board or {}).get("mark")
        if not mark:
            return 1.0
        mine, theirs = {p.id: p for p, r in self.on if r != "GK"}, {p.id: p for p, _ in other.on}
        if not mine:
            return 1.0
        mean = sum(p.rating for p in mine.values()) / len(mine)
        f, seen = 1.0, set()
        for mk, tg in mark.items():
            if mk in theirs and tg in mine and tg not in seen:
                seen.add(tg)
                f *= 1 - TB.marking_strength(theirs[mk], mine[tg]) * max(0.0, min(.30, .08 + .02 * (mine[tg].rating - mean)))
        return f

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
    pace: float = 1.0                 # a minute of this match tires like so many of a usual one (the clock that stops)


ONES = (1.0, 1.0, 1.0)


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
    side.take_place(best, out)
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

_time_weight = lru_cache(maxsize=None)(MM.time_weight)          # (the same few hundred minutes in every match)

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

# what the usual side's playstyles are worth (fm/mind.py), so that the goals of the game stay as measured: found by
# playing the season's matches with and without them (tests/test_mind.py)
STOP_USUAL = 0.982
FINISH_USUAL = 1.028

# The referee's big decisions. With a video referee (Premier League: 0.29 changed decisions a match, 2022-26; 37% of the
# penalties came from the screen in its first seasons): about one goal in twenty is chalked off, some penalties are
# given from the monitor and a few taken back, some reds are upgraded or withdrawn.
VAR_GOAL_OFF = 0.100         # share of the goals chalked off
VAR_PEN_ON = 0.37            # share of the penalties the monitor gave
VAR_PEN_OFF = 0.030          # penalties given and taken back, a side and match (x 1/2)
VAR_RED = 0.25               # share of the straight reds that came from the monitor
VAR_RED_OFF = 0.012          # reds withdrawn, a side and match
OFF_REASONS = (("offside", .72), ("foul", .17), ("handball", .11))
# Freestyle has the coach's challenge instead, as in the NFL (and Madden): one a side and half. The referee is wrong
# this often in each kind of decision; what the coach sees on the screen is a hint, never certain. The AI's
# challenges are upheld about half the time, as the NFL's are (38% of them in 2024, 60% early in 2025).
CALL_WRONG = {"goal": 0.10, "nogoal": 0.36, "pen": 0.22, "nopen": 0.26, "red": 0.20, "tenth": 0.18}
NOGOAL_RATE = 0.055          # goals the referee does not give, of those that would have been
FREE_GOAL_OFF = 0.175        # share of the goals lost to the referee and to challenges, given back in the shots
NOPEN_RATE = 0.17            # penalty appeals waved away, a side and match
CALL_SPREAD = 0.50           # how unclear the pictures are
AI_CHALLENGE = 0.60          # an AI coach throws the flag from here on


def call_hint(seen: float) -> str:
    """What the coach sees on the screen, from "clear mistake" to "right decision"."""
    return "clear" if seen > 1.05 else "wrong" if seen > .68 else "tight" if seen > .34 else "right" if seen > -.15 else "sure"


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
    var = False                                # a video referee looks at goals, penalties and red cards
    env = None                                 # the weather and the pitch (fm/weather.py)
    pending_call = None                        # Freestyle: a decision the user may challenge, waiting for his word
    mark = ({"attack": 1.0, "fouls": 1.0, "yellow": 1.0, "red": 1.0},) * 2      # (or before marking intensity)

    def __init__(self, home: str, away: str, home_lineup: Lineup, away_lineup: Lineup, rng: random.Random,
                 neutral: bool = False, auto_subs=(True, True), crowd: Optional[float] = None,
                 freestyle=False):
        self.home, self.away, self.rng = home, away, rng
        self.freestyle = bool(freestyle)       # changed rules: True, Freestyle's; a dict, Experimental's (fm/matchrules.py)
        self._set_rules(MR.full(freestyle))
        R = self.rules
        self.neutral = neutral                 # a final at a neutral ground: no home edge (finance, morale read it)
        self.auto_subs = list(auto_subs)
        self.sides = [Side(home, home_lineup, list(home_lineup.starters)),
                      Side(away, away_lineup, list(away_lineup.starters))]
        for s in self.sides:
            for p, _ in s.on:
                s.minutes_in[p.id] = 0
                s.condition[p.id] = 1.0
            if R["subs"] == "rolling":
                s.rolling, s.subs_left = True, ROLLING_SUBS
            else:
                s.subs_left = int(R["subs"])
            s.spells = s.rolling or self.blue_cards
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
        self.ask_calls: set = set()  # sides whose challenges are the user's to make (live, Freestyle)
        self.pending_calls: list = []        # ... and other decisions of the same minute
        self.used_calls: dict = {}           # half -> the sides that have used its challenge
        self.reviews = [0, 0]                # challenges won and lost, for the statistics
        self.kicks: list = []
        self.length = 2 * int(R["half"])
        self.sub_at = (60, 70, 80)             # when the assistant looks at the tired legs (without rolling substitutions)
        if R["half"] != "45":
            h = int(R["half"])
            e = EXTRA_HALF[h]
            self.period_end = {1: h, 2: 2 * h, 3: 2 * h + e, 4: 2 * h + 2 * e}
            self.sub_at = tuple(round(x * h / 45) for x in self.sub_at)
        self._style_params()

    length = 90
    pace = 1.0                       # what happens in a minute, against one of the running clock
    sub_at = (60, 70, 80)

    def _set_rules(self, rules: dict):
        """What the engine plays by, from the rules (fm/matchrules.py)."""
        self.rules = rules
        self.challenges = rules["calls"] == "challenge"
        self.blue_cards = rules["blue"] == "on"
        self.foul_limit = int(rules["fouls"])                    # 0: no shootout for fouls
        self.offside = rules["offside"] == "on"
        self.k_shot = KEEPER_SHOT[rules["keeper"]] * (BIG_GOALS if rules["goals"] == "big" else 1.0)
        self.rebound = REBOUND[rules["keeper"]]
        self.pace = PLAY_MINUTE if rules.get("clock") == "stop" else 1.0
        self._loose = False                                      # a save just now left the ball to an attacker
        self._far = False                                        # the shot under way comes from outside the box

    def __setstate__(self, d):
        """(a match saved half-way before the rules could be chosen: Freestyle's or the usual ones)"""
        self.__dict__.update(d)
        if "rules" not in d:
            self._set_rules(MR.full(d.get("freestyle", False)))

    def _style_params(self):
        st = [s.style for s in self.sides]
        self.st = st
        for s in self.sides:
            if getattr(s.lineup.tactic, "board", None) is not s.board or (s.board and s.duty is None):
                s.set_board()
        # the style's numbers, with the board's changes for a side that has one (fm/tactics.py)
        self.par = [TB.params(x, s.board, s.lineup.tactic.formation, s.duty, (s.board or {}).get("orders"))
                    if s.board else S.STYLES[x] for x, s in zip(st, self.sides)]
        self.fam = [s.lineup.familiarity for s in self.sides]
        # pressing and defending deep both cost more fouls; normalised so the styles average the measured rate
        self.foul = [(1.0 + 0.25 * x["press"] + (0.15 if x["line"] < -0.5 else 0.0)) / FOUL_NORM * x.get("fouls", 1.0)
                     for x in self.par]
        # how hard each side marks (matchmodel.marking_effect): its fouls and cards, the opponent's attack
        self.mark = [MM.marking_effect(getattr(s.lineup.tactic, "marking", MM.MARKING_DEFAULT)) for s in self.sides]
        self.foul = [f * k["fouls"] * self._strict("fouls") for f, k in zip(self.foul, self.mark)]
        self.inj = [INJURY_PER_MIN * x["drain"] * (self.env or {}).get("injury", 1.0) for x in self.par]

    @property
    def finished(self) -> bool:
        return self._finished

    @property
    def label(self):
        """The minute as shown: 67, or '45+2' in added time (also '105+1', '120+2' in extra time)."""
        if self.extra:
            return f"{self.period_end[self.half]}+{self.extra}"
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

    period_end = HALF_END

    def start_second_half(self):
        if self.half == 1:
            self.half, self.extra, self.at_ht = 2, 0, False

    def needs_extra_time(self) -> bool:
        if self.et_base is None or self.rules["et"] == "none":
            return False
        return self._level()

    def _level(self) -> bool:
        return self.sides[0].goals + self.et_base[0] == self.sides[1].goals + self.et_base[1]

    def start_extra_time(self):
        if self.at_et_break:
            self.at_et_break = False
            self.half, self.extra = 3, 0
            self.added += [None] * (4 - len(self.added))
            for s in self.sides:
                s.subs_left += self.rules["subs"] != "0"          # an extra substitution in extra time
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
        s.take_place(inn, p)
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
        s.duty = None                        # (the roles follow the places)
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
            s.duty = None
            s.set_expect()
        self._style_params()
        self.dirty = True

    def _strict(self, what: str) -> float:
        """What the referee's strictness does to the fouls, the yellow or the red cards per foul."""
        return MM.STRICTNESS[self.referee["strict"]][what] if self.referee else 1.0

    # ---------------------------------------------------------------- the day (season.start_match)
    def set_minds(self, big: float = 0.0):
        """From now on the players have good and bad days, and a head (fm/mind.py). big: how big the match is, 0-1."""
        for s in self.sides:
            s.form, s.form_rng, s.big = {}, self.rng, big
        self.dirty = True

    def set_env(self, env):
        """The weather and the pitch (fm/weather.py): what they do to the football, the legs and the injuries."""
        self.env = env
        self._style_params()
        self.dirty = True

    def set_lift(self, i: int, lift: float):
        """The captain and the chemistry of side i (fm/chemistry.py)."""
        self.sides[i].lift = lift
        self.dirty = True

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
        if self._finished or getattr(self, "pending_pen", None) or self.pending_call:
            return
        if self.at_ht:
            if self.hold_ht:
                return
            self.start_second_half()
        if self.at_et_break:
            if self.hold_et:
                return
            self.start_extra_time()
        end = self.period_end[self.half]
        if self.minute < end:
            self.minute += 1
        else:
            self.extra += 1
        self.tick += 1
        self._play_minute()
        if getattr(self, "pending_pen", None) or self.pending_call:
            self.whistle_due = True         # the kick is taken before the referee may end the half
        else:
            self._whistle()

    @property
    def golden(self) -> bool:
        """The golden goal has been scored: it is over."""
        return self.half >= 3 and self.rules["et"] == "golden" and not self._level()

    def _end(self):
        self._finished = True
        for i, s in enumerate(self.sides):       # who still sits out a blue card may take part in a shoot-out
            for pid in list(s.bin):
                self._back(i, pid, quiet=True)

    def _whistle(self):
        """The referee's board at 45'/90', and the whistle at the end of the added time."""
        self.whistle_due = False
        if self.golden:
            return self._end()
        end = self.period_end[self.half]
        if self.minute == end and self.added[self.half - 1] is None and self.pace != 1.0:
            self.added[self.half - 1] = 0        # the clock stood still with the play
        if self.minute == end and self.added[self.half - 1] is None:
            c = dict(self.counts[self.half])
            if self.half <= 2:
                c["injury_stoppage"] = c.get("injury_stoppage", 0) + _poisson(self.rng, MM.MINOR_STOPPAGES_PER_HALF)
                self.added[self.half - 1] = MM.added_minutes(self.half, c, self.rng)
                if self.length != 90:
                    self.added[self.half - 1] = max(1, round(self.added[self.half - 1] * self.length / 90))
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
                self._end()

    def _fatigue(self):
        """Fatigue of the minutes since it was last counted (and, Freestyle, the bench getting its legs back)."""
        sides, st = self.sides, self.st
        if self.tick > self.last:
            for s in sides:
                if s.rolling:             # Freestyle: the players resting on the bench get their legs back
                    condition, known = s.condition, s.memo("rest")
                    if known.get("on") is not s.on:
                        on = {p.id for p, _ in s.on}
                        known["on"], known["ids"] = s.on, [pid for pid in condition if pid not in on]
                    for pid in known["ids"]:
                        c = condition[pid]
                        if c < 1.0:
                            condition[pid] = min(1.0, c + (self.tick - self.last) * self.pace * BENCH_RECOVERY)
            mins = (self.tick - self.last) * self.pace
            if self.env:
                mins *= self.env.get("drain", 1.0)
            for i, s in enumerate(sides):
                condition, drain = s.condition, s.memo("drain")
                rows = drain.get("rows")
                if rows is None or drain["on"] is not s.on:
                    rows = []
                    for p, _ in s.on:
                        d = drain.get(p.id)
                        if d is None:
                            d = drain[p.id] = (p.id, S.fatigue_per_minute(self.par[i], p.attrs.get("stamina", 60)),
                                               EN.fatigue_factor(p.energy))
                        rows.append(d)
                    drain["on"], drain["rows"] = s.on, rows
                for pid, a, b in rows:
                    c = condition.get(pid, 1.0) - mins * a * b
                    condition[pid] = c if c > 0.6 else 0.6
            self.last = self.tick

    def _recompute(self):
        sides, st, fam = self.sides, self.st, self.fam
        self._fatigue()
        self.dirty = False
        self.seen_on = [s.on for s in sides]
        m = [s.metrics() for s in sides]
        goals = 1.0
        if self.env:
            for k, f in self.env.get("metrics", {}).items():
                for x in m:
                    x[k] *= f
            goals = self.env.get("goals", 1.0)
        st = self.par
        self.poss = S.possession(m[0], m[1], st[0], st[1], fam[0], fam[1])
        self.xg_rate = [S.expected_goals(m[0], m[1], st[0], st[1], fam[0], fam[1], self.poss, self.hf) / 90.0,
                        S.expected_goals(m[1], m[0], st[1], st[0], fam[1], fam[0], 1 - self.poss, 1 / self.hf) / 90.0]
        self.xg_rate = [x * self.mark[1 - i]["attack"] * goals * s.followed(sides[1 - i]) if s.on else 0.0
                        for i, (x, s) in enumerate(zip(self.xg_rate, sides))]
        if not self.offside:                     # space behind the defence for everyone, most of it behind a high line
            self.xg_rate = [x * NO_OFFSIDE[0] * (1.0 + NO_OFFSIDE[1] * max(0.0, st[1 - i].get("line", 0.0)))
                            for i, x in enumerate(self.xg_rate)]
        self.stop = [MD.stopping(sides[1 - i].on) / STOP_USUAL if sides[1 - i].form is not None else 1.0 for i in (0, 1)]
        if self.tick == 1:
            self.kickoff_xg = [x * float(self.length) * self.pace for x in self.xg_rate]   # what the match promised (for the board)

    # ---------------------------------------------------------------- the big decisions: VAR and challenges
    def _reason(self) -> str:
        if not self.offside:
            return _weighted(self.rng, [r for r, _ in OFF_REASONS[1:]], [w for _, w in OFF_REASONS[1:]])
        return _weighted(self.rng, [r for r, _ in OFF_REASONS], [w for _, w in OFF_REASONS])

    def _call(self, kind: str, loser: int, name: str, data: dict) -> str:
        """Freestyle: a big decision against side `loser`, who may challenge it (one a half). "stands" (or the side
        cannot or does not want to challenge it), "off" (challenged and overturned) or "wait" (for the user's word: then
        _settle carries on from data)."""
        half = min(self.half, 3)
        if loser in self.used_calls.setdefault(half, []) or not self.sides[loser].on:
            return "stands"
        wrong = self.rng.random() < CALL_WRONG[kind]
        seen = (1.0 if wrong else 0.0) + self.rng.gauss(0.0, CALL_SPREAD)
        c = {"kind": kind, "side": loser, "name": name, "label": self.label, "wrong": wrong, "seen": seen, **data}
        if loser in getattr(self, "ask_calls", ()):
            self.pending_calls.append(c)
            if not self.pending_call:
                self.pending_call = self.pending_calls.pop(0)
            return "wait"
        s, o = self.sides[loser], self.sides[1 - loser]
        eager = (.12 if s.goals < o.goals else 0.0) + (.12 if self.minute >= self.period_end[self.half] - 10 else 0.0)
        if seen < AI_CHALLENGE - eager:
            return "stands"
        return "off" if self._review(c) else "stands"

    def _review(self, c: dict) -> bool:
        """The challenge is thrown: is the decision overturned?"""
        self.used_calls.setdefault(min(self.half, 3), []).append(c["side"])
        won = bool(c["wrong"])
        self.reviews[0 if won else 1] += 1
        self.events.append((c["label"], self.sides[c["side"]].club, "challenge", c["name"], c["kind"], "won" if won else "lost"))
        return won

    def answer_call(self, challenge: bool):
        """The user's word on the pending decision: does he challenge it? Returns "won", "lost" or "" (no challenge)."""
        c = self.pending_call
        if not c:
            return ""
        self.pending_call = self.pending_calls.pop(0) if self.pending_calls else None
        can = c["side"] not in self.used_calls.setdefault(min(self.half, 3), [])
        won = self._review(c) if challenge and can else False
        self._settle(c, stands=not won)
        while self.pending_call and self.pending_call["side"] in self.used_calls[min(self.half, 3)]:
            d = self.pending_call                         # no challenge left for the next one: it stands
            self.pending_call = self.pending_calls.pop(0) if self.pending_calls else None
            self._settle(d, stands=True)
        if not self.pending_pen and not self.pending_call and getattr(self, "whistle_due", False):
            self._whistle()
        return ("won" if won else "lost") if challenge and can else ""

    def _settle(self, c: dict, stands: bool):
        """What follows a decision once it is final."""
        kind, i = c["kind"], c.get("i")
        self._far = c.get("far", False)
        if self.golden and kind in ("goal", "nogoal", "pen", "nopen"):      # (another decision has ended the match)
            return
        who = lambda pid: next((p for s in self.sides for p in [q for q, _ in s.on] + list(s.lineup.bench) +
                                [q for q, _ in s.lineup.starters] if p.id == pid), None)
        if kind == "goal":
            if stands:
                self._count_goal(i, who(c["scorer"]), c["tag"], who(c["assist"]) if c.get("assist") else None, c.get("xg"), c.get("how"))
            else:
                self._no_goal(i, who(c["scorer"]), self._reason(), "challenge")
        elif kind == "nogoal":
            if stands:
                self._no_goal(i, who(c["scorer"]), c["why"], "ref")
            else:
                self._count_goal(i, who(c["scorer"]), c["tag"], who(c["assist"]) if c.get("assist") else None, c.get("xg"), c.get("how"))
        elif kind == "pen":
            if stands:
                self._take_pen(i)
        elif kind == "nopen":
            if not stands:
                self._foul(1 - i)
                self._take_pen(i)
        elif kind == "red":
            p = next((q for q, _ in self.sides[i].on if q.id == c["player"]), None)
            if p is not None:
                if stands:
                    self._send_off(i, p, "")
                else:
                    self._book(i, p)
        elif kind == "tenth":
            if stands:
                self._tenth_kick(i)
            else:
                self.half_fouls.setdefault(self.half, [0, 0])[1 - i] -= 1

    def _no_goal(self, i: int, scorer, why: str, by: str):
        """A goal that does not count. by: "var", "ref" (his own decision, Freestyle) or "challenge"."""
        self.shots[i] += 1
        if why != "offside":
            self.on_target[i] += 1
        self.events.append((self.label, self.sides[i].club, "nogoal", scorer.name if scorer else "", why, by))

    def _goal(self, i: int, scorer, tag: str = "", assist=None, xg=None, how=None):
        """The ball is in the net: does it count? Penalties and shootouts always do."""
        if tag not in ("P", "SO"):
            off = 1.0 if self.offside else 1.0 - OFFSIDE_SHARE         # (without offside, fewer goals are disallowed)
            if self.challenges:
                d = {"i": i, "scorer": scorer.id, "tag": tag, "assist": assist.id if assist is not None else None, "xg": xg, "how": how,
                     "far": self._far}
                if tag != "OG" and self.rng.random() < NOGOAL_RATE * off:
                    why = self._reason()
                    d["why"] = why
                    said = self._call("nogoal", i, scorer.name, d)
                    if said == "stands":
                        self._no_goal(i, scorer, why, "ref")
                    if said != "off":
                        return
                else:
                    said = self._call("goal", 1 - i, scorer.name, d)
                    if said == "off":
                        self._no_goal(i, scorer, self._reason(), "challenge")
                    if said != "stands":
                        return
            elif self.var and self.rng.random() < VAR_GOAL_OFF * off:
                self._no_goal(i, scorer, self._reason(), "var")
                return
        self._count_goal(i, scorer, tag, assist, xg, how)

    def _count_goal(self, i: int, scorer, tag: str = "", assist=None, xg=None, how=None):
        s, worth = self.sides[i], self._worth(tag)
        s.goals += worth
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
        if worth > 1:                       # a goal that counts double
            ev += (None, "")[len(ev) - 6:] + (worth,)
        self.events.append(ev)

    def _worth(self, tag: str) -> int:
        """How much a goal counts: two for some, by the rules."""
        k = self.rules["double"]
        if k == "no":
            return 1
        far = self._far and tag in ("", "FK")
        late = self.half == 2 and self.minute > self.period_end[2] - 10
        return 2 if (far and k != "late") or (late and k != "far") else 1

    def _shot(self, i: int, shooter, q: float, tag: str = "", assist=None, far: bool = False):
        """A shot by side i worth q expected goals: a goal with probability q, else saved or off target. A big chance
        that is missed makes the commentary. far: from outside the box."""
        s, rng = self.sides[i], self.rng
        self._far = far
        if self.k_shot != 1.0:
            q = min(0.95, q * self.k_shot)
        self.xg_total[i] += q
        # (goals the referee or the screen will take back come on top, so that those that count stay as measured)
        if rng.random() < q * (1.0 + (FREE_GOAL_OFF if self.challenges else VAR_GOAL_OFF if self.var else 0.0) *
                              (1.0 if self.offside else 1.0 - OFFSIDE_SHARE)):
            self._goal(i, shooter, tag, assist(shooter) if assist else None, q)
            return True
        self.shots[i] += 1
        if rng.random() < 0.22 + 0.3 * q:
            self.on_target[i] += 1
            how = "saved"
            self._loose = bool(self.rebound) and rng.random() < self.rebound
        else:
            how = _weighted(rng, list(MISSES), list(MISS_W))
        if q >= BIG_CHANCE:
            self.events.append((self.label, s.club, "chance", shooter.name, how, round(q, 2)))
        return False

    def _follow_up(self, i: int):
        """The keeper could only parry it, and an attacker gets to the ball first (keepers who may not hold it)."""
        self._loose = False
        s = self.sides[i]
        men = [(p, r) for p, r in s.on if r != "GK"]
        if not men or self.golden:
            return
        t = self._touch[i]
        p, _ = _weighted(self.rng, men, [_scorer_weight(p, r, self.st[i]) * t.get(p.id, ONES)[0] for p, r in men])
        self._shot(i, p, self.rng.uniform(*REBOUND_XG) / self.k_shot, "RB")
        self._loose = False

    def _pen_q(self, taker, keeper) -> float:
        """What a penalty kick is worth, with these goals and what the keeper may do."""
        q = MM.pen_conversion(taker, keeper)
        if self.k_shot != 1.0:
            q = min(0.97, q + (0.05 if self.rules["goals"] == "big" else 0.0) + (0.10 if self.rules["keeper"] == "nohands" else 0.0))
        return q

    def _run_q(self, taker, keeper) -> float:
        """The same for a run from 35 yards."""
        q = MM.shootout_conversion(taker, keeper)
        if self.k_shot != 1.0:
            q = min(0.90, q * (1.10 if self.rules["goals"] == "big" else 1.0) *
                    {"usual": 1.0, "nohold": 1.10, "nohands": 1.45}[self.rules["keeper"]])
        return q

    def _penalty(self, i: int, taker):
        """A penalty kick by taker for side i: a goal, or saved / off the post / wide / over the bar."""
        if taker is None:
            return None
        s, o, rng = self.sides[i], self.sides[1 - i], self.rng
        self.xg_total[i] += PEN_XG
        if rng.random() < self._pen_q(taker, _keeper(o)):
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
        if not self.pending_pen and not self.pending_call and getattr(self, "whistle_due", False):
            self._whistle()
        return how

    def _award_pen(self, i: int):
        """A penalty for side i: with a video referee some come from the monitor; in Freestyle the other side may
        challenge it."""
        if self.challenges:
            if self._call("pen", 1 - i, "", {"i": i}) != "stands":
                return                                     # overturned, or waiting for the user
        elif self.var and self.rng.random() < VAR_PEN_ON:
            self.events.append((self.label, self.sides[i].club, "var", "", "pen_on", ""))
        self._take_pen(i)

    def _take_pen(self, i: int):
        if self.rules["penalty"] == "run":                         # a run from 35 yards instead of the kick
            if i in getattr(self, "ask_pen", ()):
                self._ask(i, "so")
                (self.pending_more or [self.pending_pen])[-1]["why"] = "pen"
            else:
                self._shootout(i, _taker(self.sides[i], "so"))
        elif i in getattr(self, "ask_pen", ()):
            self._ask(i, "pen")                                    # the user picks the taker
        else:
            self._penalty(i, _taker(self.sides[i], "pen"))

    def _send_off(self, i: int, p, why: str):
        s = self.sides[i]
        r = next((rr for q, rr in s.on if q is p), "")
        self.events.append((self.label, s.club, "red", p.name, why))
        _remove(s, p, self.minute)
        self.reds.append(p.id)
        place, deputy = r, None
        if r == "GK" and s.on:
            q, place = max(s.on, key=lambda x: x[0].skill("GK"))
            deputy = q.id
            s.on = [(x, "GK" if x is q else rr) for x, rr in s.on]
        if self.rules["red"] == "ten":                             # somebody else comes on for him later (_back)
            s.bin[p.id] = {"p": p, "role": place, "deputy": deputy, "until": self.tick + RED_MINUTES,
                           "formation": s.lineup.tactic.formation, "red": True}

    def _book(self, i: int, p):
        """A yellow card. The second one: off; in Freestyle the second is a blue card, and the third, or one after a
        blue, off."""
        s = self.sides[i]
        s.yellows[p.id] = s.yellows.get(p.id, 0) + 1
        self.booked.append(p.id)
        if self.blue_cards and s.blues.get(p.id):
            self._send_off(i, p, "third yellow" if s.yellows[p.id] >= 3 else "yellow after a blue")
        elif self.blue_cards and s.yellows[p.id] == 2:
            self._sit_out(i, p, "second yellow")
        elif s.yellows[p.id] == 2:
            self._send_off(i, p, "second yellow")
        else:
            self.events.append((self.label, s.club, "yellow", p.name, ""))

    def _blue(self, i: int, p):
        """Freestyle's blue card, shown at once: a player who has a card already is sent off instead."""
        s = self.sides[i]
        why = "dissent" if self.rng.random() < BLUE_DISSENT else "tactical"
        if s.yellows.get(p.id) or s.blues.get(p.id):
            self._send_off(i, p, "second blue" if s.blues.get(p.id) else "blue after a yellow")
        else:
            self._sit_out(i, p, why)

    def _sit_out(self, i: int, p, why: str):
        """What a blue card brings: BLUE_MINUTES off the pitch, and nobody may come on for him meanwhile. With the keeper
        off, the best of the others goes in goal. why: "dissent", "tactical" or "second yellow"."""
        s = self.sides[i]
        s.blues[p.id] = s.blues.get(p.id, 0) + 1
        role, deputy = next((r for q, r in s.on if q is p), "CM"), None
        self.events.append((self.label, s.club, "blue", p.name, why))
        s.on = [(q, r) for q, r in s.on if q is not p]
        s.leave(p.id, self.minute)
        if role == "GK" and s.on:
            q, role = max(s.on, key=lambda x: x[0].skill("GK"))
            deputy = q.id
            s.on = [(x, "GK" if x is q else r) for x, r in s.on]
        # role: the place on the pitch that is empty meanwhile (the deputy's own, when the keeper is off)
        s.bin[p.id] = {"p": p, "role": role, "deputy": deputy, "until": self.tick + BLUE_MINUTES,
                       "formation": s.lineup.tactic.formation}

    def _back(self, i: int, pid: str, quiet: bool = False):
        """The blue card's time is over: the side is complete again. He goes back to his place, a keeper to the goal and
        his deputy to his own place; if another keeper has come on meanwhile, the best outfield player off the pitch
        comes on instead. quiet: at the final whistle. After a red card (the rule "red"): the best man for his place from
        off the pitch comes on, if there is one."""
        s = self.sides[i]
        b = s.bin.pop(pid)
        p, role = b["p"], b["role"]
        if b.get("red"):
            rest = [] if quiet else s.pool()
            if not rest:
                return
            want = "GK" if b["deputy"] and getattr(_keeper(s), "id", None) in (None, b["deputy"]) else role
            p = max(rest, key=lambda q: q.skill(want) * s.condition.get(q.id, 1.0))
        if s.lineup.tactic.formation != b["formation"]:       # set out in another way meanwhile: a place still empty
            free = Counter(slots_of(s.lineup.tactic.formation)) - Counter(r for _, r in s.on)
            if free and role not in free:
                role = max(free, key=p.skill)
        if b["deputy"]:
            keeper = _keeper(s)
            if keeper is None or keeper.id == b["deputy"]:
                s.on = [(q, role if r == "GK" else r) for q, r in s.on]
                role = "GK"
            elif not quiet and not b.get("red"):
                rest = [q for q in s.pool() if q.position != "GK"]
                p = max(rest, key=lambda q: q.skill(role) * s.condition.get(q.id, 1.0), default=p)
        s.on = s.on + [(p, role)]
        if p.id != pid:
            s.used_bench.add(p.id)
        s.enter(p.id, self.minute)
        if s.duty and p.id not in s.duty:
            s.duty[p.id] = TB.duty_of(s.on, s.board).get(p.id)
        if len(s.on) == 11:
            s.set_expect()
        self.dirty = True
        if not quiet:
            self.events.append((self.label, s.club, "back", p.name, "red" if b.get("red") else ""))

    def _assist(self, s: "Side", scorer, kind: str):
        pool = [(p, r) for p, r in s.on if p is not scorer]
        if not pool:
            return None
        t = self._touch[0 if s is self.sides[0] else 1]
        return _weighted(self.rng, pool, [ASSIST_WEIGHT[LINE[r]] * p.attrs.get("passing", 50) * t.get(p.id, ONES)[1]
                                          for p, r in pool])[0]

    def _play_minute(self):
        if self.tick % RECOMPUTE_EVERY == 1 or self.dirty or any(s.on is not o for s, o in zip(self.sides, self.seen_on)):
            self._recompute()
            self._touch = [self.sides[i].touches(self.sides[1 - i]) if (self.sides[i].form is not None or
                           self.sides[0].board or self.sides[1].board) else {} for i in (0, 1)]
        sides, rng, st = self.sides, self.rng, self.st
        self.poss_sum += self.poss
        # extra time: the late-match goal rate, a little lower (tired legs, cautious sides)
        w = _time_weight(self.minute if self.length == 90 else math.ceil(self.minute * 90 / self.length), self.extra, self.half) \
            if self.half <= 2 else ET_WEIGHT
        pace = self.pace
        ch = self.challenges
        events, rnd = self.events, rng.random
        rates = self.__dict__.get("_rates")
        if rates is None or rates[0] is not self.xg_rate:       # what a minute's chances are, until something changes
            rates = self._rates = (self.xg_rate, {})
        rates = rates[1]
        for i, s in enumerate(sides):
            o = sides[1 - i]
            if not s.on:
                continue
            if self.half >= 3 and self.golden:
                break
            rate = rates.get((i, s.goals - o.goals))
            if rate is None:
                rate = rates[i, s.goals - o.goals] = self._rate(i, s.goals - o.goals)
            attack, big, mean_q, r_open, r_pen, r_fk, r_corner, r_set, r_og = rate
            w8, was = s.weights(), s.on
            outfield = w8["outfield"]
            if rnd() < r_open * w / mean_q * pace:
                q = rng.uniform(BIG_CHANCE, 0.70) if rng.random() < big else \
                    min(BIG_CHANCE - 0.01, 0.015 + rng.expovariate(1.0 / (OPEN_SMALL_MEAN - 0.015)))
                t = self._touch[i]
                far = q < FAR_XG
                shooter, _ = _weighted(rng, outfield, [_scorer_weight(p, r, st[i]) * t.get(p.id, ONES)[0] for p, r in outfield])
                if t:
                    q = min(.85, q * t.get(shooter.id, ONES)[2] / FINISH_USUAL * self.stop[i])
                self._shot(i, shooter, q, "", lambda sc: self._assist(s, sc, "open") if rng.random() < MM.ASSISTED_OPEN else None, far)
                if self._loose:
                    self._follow_up(i)
            if self.half >= 3 and self.golden:
                break
            # penalty
            if rnd() < r_pen * w * PEN_TEST * pace:
                self._foul(1 - i)
                self._award_pen(i)
            if self.var and not ch and rnd() < VAR_PEN_OFF / 180.0 * pace:
                events.append((self.label, s.club, "var", "", "pen_off", ""))      # given, looked at, taken back
            elif ch and rnd() < NOPEN_RATE / 90.0 * pace:
                events.append((self.label, s.club, "appeal", "", "", ""))          # an appeal waved away
                if self._call("nopen", i, "", {"i": i}) == "off":
                    self._foul(1 - i)
                    self._take_pen(i)
            if self.half >= 3 and self.golden:
                break
            # direct free kick
            fks = self.mark[1 - i]["fouls"]                  # the opponent's heavy marking: more free kicks
            if rnd() < r_fk * w * fks * pace:
                taker = _taker(s, "fk")
                if taker is not None:
                    self._shot(i, taker, min(.9, MM.fk_conversion(taker, _keeper(o)) * (MD.dead_ball(taker) if self._touch[i] else 1.0)), "FK", None, True)
                    if self._loose:
                        self._follow_up(i)
            if self.half >= 3 and self.golden:
                break
            # corners
            if rnd() < r_corner * pace:
                self.corners[i] += 1
                taker = _taker(s, "corner")
                if taker is not None and rng.random() < CORNER_SHOT:
                    conv = MM.corner_conversion(taker, [p for p, r in s.on if p is not taker and r != "GK"],
                                                [p for p, r in o.on if r != "GK"]) * w
                    pool = [(p, r) for p, r in s.on if p is not taker and r != "GK"] or [(taker, "")]
                    shooter, _ = _weighted(rng, pool, [MM.CORNER_LINE.get(LINE.get(r, "MF"), .3) *
                                                       MM.aerial_skill(p) ** 2 * (MD.pack(p)[8] ** 2 if self._touch[i] else 1.0)
                                                       for p, r in pool])
                    self._shot(i, shooter, min(0.9, conv / CORNER_SHOT * rng.uniform(0.5, 1.5)), "",
                               lambda sc: taker if sc is not taker and rng.random() < 0.85 else None)
                    if self._loose:
                        self._follow_up(i)
            if self.half >= 3 and self.golden:
                break
            # other set pieces (free kicks into the box, throw-ins): the free-kick taker delivers, a header
            if rnd() < r_set * w / SP_XG_MEAN * fks * pace:
                taker = _taker(s, "fk")
                pool = [(p, r) for p, r in s.on if p is not taker and r != "GK"] or s.on
                shooter, _ = _weighted(rng, pool, [MM.CORNER_LINE.get(LINE.get(r, "MF"), .3) *
                                                   MM.aerial_skill(p) ** 2 for p, r in pool])
                self._shot(i, shooter, rng.uniform(*SP_XG), "",
                           lambda sc: taker if taker is not None and rng.random() < 0.8 else None)
                if self._loose:
                    self._follow_up(i)
            if self.half >= 3 and self.golden:
                break
            # own goal: one of the other side's players puts it in his own net
            if o.on and rnd() < r_og * w * pace:
                unlucky, _ = _weighted(rng, o.on, [MM.OG_LINE[LINE.get(r, "MF")] for _, r in o.on])
                self._goal(i, unlucky, "OG")
            # fouls committed by this side, and the cards they bring
            if s.on is not was:
                w8, was = s.weights(), s.on
            tired = w8["foul"]
            if rnd() < MM.FOULS_PER_TEAM / 90.0 * self.foul[i] * w8["fouls"] / len(tired) * pace:
                self._foul(i)
                careful = MM.BOOKED_FOUL_WEIGHT * self.mark[i].get("booked", 1.0)
                hot = 1.0
                p, r = _weighted(rng, s.on, [(0.4 if rr == "GK" else (1.3 if LINE[rr] == "DF" else 1.0)) *
                                             (careful if s.yellows.get(pp.id) or s.blues.get(pp.id) else 1.0) * tw
                                             for (pp, rr), tw in zip(s.on, tired)])
                u = rng.random()
                red = MM.STRAIGHT_RED_PER_FOUL * self.mark[i]["red"] * self._strict("red")
                yellow = MM.YELLOW_PER_FOUL * self.mark[i]["yellow"] * self._strict("yellow") * self.par[i].get("yellow", 1.0)
                if s.form is not None:                       # a hothead's fouls are booked more often
                    hot = MD.pack(p)[4]
                    red, yellow = red * hot, yellow * hot
                if u < red:
                    self.counts[self.half]["card"] += 1
                    if ch:
                        said = self._call("red", i, p.name, {"i": i, "player": p.id})
                        if said == "stands":
                            self._send_off(i, p, "")
                        elif said == "off":
                            self._book(i, p)                  # the challenge was right: only a yellow
                    else:
                        if self.var and rng.random() < VAR_RED:
                            events.append((self.label, s.club, "var", p.name, "red_on", ""))
                        self._send_off(i, p, "")
                elif u < red + yellow:
                    self.counts[self.half]["card"] += 1
                    if self.blue_cards and rng.random() < BLUE_SHARE:
                        self._blue(i, p)
                    else:
                        self._book(i, p)
                elif self.var and not ch and u > 1.0 - VAR_RED_OFF / MM.FOULS_PER_TEAM:
                    events.append((self.label, s.club, "var", p.name, "red_off", ""))
                    self._book(i, p)
            # injuries
            if s.on is not was:                  # (a red card may have changed who is on)
                w8 = s.weights()
            hurt = w8["hurt"]
            if s.on and rnd() < self.inj[i] * w8["hurts"] / len(hurt) * pace:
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
        for i, s in enumerate(sides):
            if s.bin:
                for pid in [k for k, b in s.bin.items() if self.tick >= b["until"]]:
                    self._back(i, pid)
        if sides[0].rolling:
            if any(self.auto_subs):
                self._fatigue()               # the assistant judges on this minute's legs
            for i, s in enumerate(sides):
                if self.auto_subs[i]:
                    self._rotate(i)
            return
        if self.half == 2 and not self.extra and self.minute in self.sub_at:
            for i, s in enumerate(sides):
                if not self.auto_subs[i] or s.subs_left <= 0:
                    continue
                tired = sorted((x for x in s.on if x[1] != "GK"), key=lambda x: s.condition[x[0].id] * x[0].energy)
                for p, r in tired[:2 if self.minute < self.sub_at[2] else 1]:
                    if s.condition[p.id] < 0.95 or p.energy < 85 or self.minute >= self.sub_at[1]:
                        if _substitute(s, self.label, p, r, events):
                            self.counts[self.half]["substitution"] += 1
        if self.half >= 3 and not self.extra and self.minute in (self.period_end[2] + 1, self.period_end[3] + 1):
            for i, s in enumerate(sides):
                if not self.auto_subs[i] or s.subs_left <= 0:
                    continue
                tired = sorted((x for x in s.on if x[1] != "GK"), key=lambda x: s.condition[x[0].id] * x[0].energy)
                if tired and _substitute(s, self.label, tired[0][0], tired[0][1], events):
                    self.counts[self.half]["substitution"] += 1

    def _rate(self, i: int, lead: int) -> tuple:
        """What side i creates a minute when it leads by so many goals: how good its attack is, how often its chances are
        big ones, their mean quality, and how often each kind of chance comes (before the minute's own weight)."""
        g = self.xg_rate[i] * MM.GOAL_SCALE * MM.ease(lead)                    # expected goals per minute, all kinds
        attack = g * 90.0 / MM.GOALS_PER_TEAM            # 1 for an average side
        # open play: shots of varying quality; a better attack makes more of them big chances
        big = max(0.05, min(0.25, OPEN_BIG * max(0.2, attack) ** 0.35))
        return (attack, big, big * 0.5 + (1 - big) * OPEN_SMALL_MEAN, g * MM.SHARE["open"],
                g * MM.SHARE["pen"] / MM.PEN_CONVERSION, MM.FK_ATTEMPTS_PER_TEAM / 90.0 * attack,
                MM.CORNERS_PER_TEAM / 90.0 * max(0.3, attack) ** 0.5 * S.STYLES[self.st[i]].get("corners", 1.0),
                g * MM.SHARE["setpiece"], g * MM.SHARE["og"])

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
        if self.foul_limit and hf[i] == self.foul_limit and self.sides[1 - i].on and not self.golden:
            said = self._call("tenth", i, "", {"i": 1 - i}) if self.challenges else "stands"
            if said == "stands":
                self._tenth_kick(1 - i)
            elif said == "off":
                hf[i] -= 1                                 # the foul is taken back: nine again

    def _tenth_kick(self, i: int):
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
        q = self._run_q(taker, keeper)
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
            if worth.get("on") is not s.on:       # who is on the pitch: (player, role, id, keeper?, his skill in it, the
                on, rows = {p.id for p, _ in s.on}, []        # squad from the best to the worst in the role, and the
                for p, r in s.on:                             # legs above which nobody off the pitch would do better)
                    role = worth.get(r)
                    if role is None:
                        skills = {x.id: x.skill(r) for x in squad}
                        role = worth[r] = skills, sorted(((skills[x.id], k, x, x.id) for k, x in enumerate(squad)
                                                          if (x.position == "GK") == (r == "GK")), key=lambda t: (-t[0], t[1]))
                    now = role[0].get(p.id)
                    if now is None:
                        now = role[0][p.id] = p.skill(r)
                    men, gk = role[1], r == "GK"
                    top = next((v for v, _k, _x, xid in men if xid not in on), None)
                    if top is not None:
                        stay = top / max(now * (ROTATE_GK_BETTER if gk else ROTATE_BETTER), 1e-6) * (1 + 1e-9)
                        rows.append((p, r, p.id, gk, now, men, stay if gk else max(stay, ROTATE_REST_AT)))
                worth["on"], worth["rows"], worth["ids"] = s.on, rows, on
            on = worth["ids"]
            tops = {}                         # role -> (the best man for it off the pitch, his worth now)
            for p, r, pid, gk, now, men, stay in worth["rows"]:
                legs = condition.get(pid, 1.0)
                hurt = pid in injuries
                if legs > stay and not hurt:
                    continue
                if pid in moved or (not hurt and minute - mins_in.get(pid, 0) < ROTATE_MIN_SPELL):
                    continue
                now = now * legs * (0.35 if hurt else 1.0)
                known = tops.get(r)
                if known is None:
                    q, new, at = None, -1.0, 0
                    for v, k, x, xid in men:
                        if v < new:
                            break                       # the rest are worse even with fresh legs
                        if xid in on or minute - mins_out.get(xid, -99) < ROTATE_MIN_SPELL or xid in moved \
                                or xid in s.gone or xid in s.bin or x.injured_days:
                            continue
                        v = v * condition.get(xid, 1.0)
                        if v > new or (v == new and k < at):
                            q, new, at = x, v, k
                    known = tops[r] = q, new
                q, new = known
                if q is None:
                    continue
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
            s.take_place(q, p)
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
                     yellows=self.booked, scorers=self.scorers, assists=self.assists, pace=self.pace)
        res.fouls, res.corners, res.own_goals = list(self.fouls), list(self.corners), list(self.own_goals)
        full = self.period_end[4] if self.half >= 3 else self.period_end[2]
        for s, other in ((sides[0], sides[1]), (sides[1], sides[0])):
            diff = s.goals - other.goals
            on_now = {p.id for p, _ in s.on}
            for pid, m_in in s.minutes_in.items():
                if s.rolling or s.spells:         # every spell on the pitch (Freestyle)
                    mins = s.banked.get(pid, 0) + (full - m_in if pid in on_now else 0)
                    res.player_minutes[pid] = max(1, mins)
                else:
                    res.player_minutes[pid] = max(1, s.minutes_out.get(pid, full) - m_in)
                r = 6.3 + 0.25 * max(-2, min(2, diff)) + rng.gauss(0, 0.45)
                if s.form:                         # how good his day was
                    r += max(-1.0, min(1.0, 12.0 * (s.form.get(pid, 1.0) - 1.0)))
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
        Returns (home, away) and keeps every kick in self.kicks. By the rule "decider" each kick is a run at the keeper from
        35 yards instead (a kick then has a fourth word: how it went, matchmodel.shootout_outcome)."""
        rng, run = self.rng, self.rules["decider"] == "run"
        skill = MM.shootout_skill if run else MM.pen_skill
        seqs = []
        for i, s in enumerate(self.sides):
            on = [p for p, _ in s.on]
            want = [pid for pid in (orders[i] or []) if any(p.id == pid for p in on)]
            gk = _keeper(s)
            rest = sorted((p for p in on if p.id not in want), key=lambda p: (p is gk, -skill(p)))
            seqs.append([next(p for p in on if p.id == pid) for pid in want] + rest)
        keepers = [_keeper(s) for s in self.sides]
        score, kicks = [0, 0], []
        k = 0
        while True:
            for i in (0, 1):
                seq = seqs[i]
                p = seq[k % len(seq)] if seq else None
                if run:
                    ok = p is not None and rng.random() < self._run_q(p, keepers[1 - i])
                    how = (MM.shootout_outcome(p, keepers[1 - i], ok, rng),) if p is not None else ()
                else:
                    ok, how = p is not None and rng.random() < self._pen_q(p, keepers[1 - i]) - 0.02, ()
                score[i] += ok
                kicks.append((i, p.name if p else "", bool(ok), *how))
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
             neutral: bool = False, auto_subs=(True, True), freestyle=False) -> Result:
    m = Match(home, away, home_lineup, away_lineup, rng, neutral, auto_subs, freestyle=freestyle)
    m.run()
    return m.result()


def shootout(home_lineup: Lineup, away_lineup: Lineup, rng: random.Random) -> tuple[int, int]:
    """A shoot-out between two line-ups (the starters), for matches not played through a Match object."""
    m = Match("", "", home_lineup, away_lineup, rng, neutral=True)
    return m.shootout()
