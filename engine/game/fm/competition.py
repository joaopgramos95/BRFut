"""Competition machinery: round-robin stages, knockout stages, tables, rankings.

A Competition is a sequence of stages played on pre-assigned dates. Stage fixtures are drawn lazily: a knockout
round is drawn only when the previous round is complete. Every stage knows how many date slots it needs in
advance, so the whole calendar can be laid out at season start.
"""
from __future__ import annotations

import math
import random
import zlib
from dataclasses import dataclass, field
from datetime import date
from typing import Callable, Optional


@dataclass
class Fixture:
    comp: str
    stage: int
    round: int
    home: str
    away: str
    date: Optional[date] = None
    home_goals: Optional[int] = None
    away_goals: Optional[int] = None
    pens: Optional[tuple] = None        # (home, away) shoot-out score when one was needed
    events: list = field(default_factory=list)
    tie: Optional[int] = None           # index of the knockout tie this match belongs to
    decisive: bool = False              # last match of a knockout tie: a winner is needed
    pts_extra: Optional[tuple] = None   # (home, away) points beyond 3-1-0, by changed rules (fm/matchrules.py)

    @property
    def played(self) -> bool:
        return self.home_goals is not None


def round_robin(clubs: list[str], legs: int) -> list[list[tuple[str, str]]]:
    """Circle method. Returns rounds of (home, away) pairs; second leg mirrors the first."""
    teams = list(clubs)
    if len(teams) % 2:
        teams.append(None)
    n = len(teams)
    rounds = []
    for r in range(n - 1):
        pairs = []
        for i in range(n // 2):
            a, b = teams[i], teams[n - 1 - i]
            if a is None or b is None:
                continue
            pairs.append((a, b))
        rounds.append(pairs)
        teams = [teams[0]] + [teams[-1]] + teams[1:-1]
    rounds = _alternate_venues(rounds)
    out = []
    for leg in range(legs):
        for rnd in rounds:
            out.append([(a, b) if leg % 2 == 0 else (b, a) for a, b in rnd])
    return out


def _alternate_venues(rounds: list[list[tuple[str, str]]]) -> list[list[tuple[str, str]]]:
    """Home and away round by round so that clubs alternate: the club on the longer run of away games hosts
    (ties: fewer home games so far). Runs of three or more are rare and never longer than three."""
    run: dict = {}          # club -> +k after k away games in a row, -k after k home games in a row
    homes: dict = {}
    out = []
    for rnd in rounds:
        pairs = []
        for a, b in rnd:
            ka, kb = run.get(a, 0), run.get(b, 0)
            if ka != kb:
                h, v = (a, b) if ka > kb else (b, a)
            else:
                h, v = (a, b) if homes.get(a, 0) <= homes.get(b, 0) else (b, a)
            pairs.append((h, v))
            homes[h] = homes.get(h, 0) + 1
            run[h] = -1 if run.get(h, 0) >= 0 else run[h] - 1
            run[v] = 1 if run.get(v, 0) <= 0 else run[v] + 1
        out.append(pairs)
    return out


@dataclass
class Row:
    club: str
    p: int = 0
    w: int = 0
    d: int = 0
    l: int = 0
    gf: int = 0
    ga: int = 0
    bonus: int = 0              # points brought from an earlier phase (Belgium's halved points)

    @property
    def pts(self) -> int:
        return 3 * self.w + self.d + self.bonus

    @property
    def gd(self) -> int:
        return self.gf - self.ga


def table(clubs: list[str], fixtures: list[Fixture]) -> list[Row]:
    rows = {c: Row(c) for c in clubs}
    for f in fixtures:
        if not f.played or f.home not in rows or f.away not in rows:
            continue
        h, a = rows[f.home], rows[f.away]
        h.p += 1
        a.p += 1
        h.gf += f.home_goals
        h.ga += f.away_goals
        a.gf += f.away_goals
        a.ga += f.home_goals
        if f.home_goals > f.away_goals:
            h.w += 1
            a.l += 1
        elif f.home_goals < f.away_goals:
            a.w += 1
            h.l += 1
        else:
            h.d += 1
            a.d += 1
        x = getattr(f, "pts_extra", None)
        if x:
            h.bonus += x[0]
            a.bonus += x[1]
    return sorted(rows.values(), key=lambda r: (-r.pts, -r.w, -r.gd, -r.gf, r.club))


class Stage:
    name: str = ""

    def slots(self) -> int:
        raise NotImplementedError

    def complete(self) -> bool:
        raise NotImplementedError


class RoundRobinStage(Stage):
    """One or more groups, each a round robin with `legs` legs. `advance` clubs per group go on."""

    def __init__(self, name: str, groups: list[list[str]], legs: int, advance: int = 0, best_extra: int = 0):
        self.name = name
        self.groups = groups
        self.legs = legs
        self.advance = advance
        self.best_extra = best_extra      # also the best `best_extra` clubs placed advance+1 (best thirds)
        self.fixtures: list[Fixture] = []
        self._rounds = [round_robin(g, legs) for g in groups]

    def slots(self) -> int:
        return max((len(r) for r in self._rounds), default=0)

    def draw(self, comp: str, idx: int, dates: list[date]):
        for rounds in self._rounds:
            for r, pairs in enumerate(rounds):
                for h, a in pairs:
                    self.fixtures.append(Fixture(comp, idx, r, h, a, dates[r]))

    def complete(self) -> bool:
        return bool(self.fixtures) and all(f.played for f in self.fixtures)

    def tables(self) -> list[list[Row]]:
        return [table(g, [f for f in self.fixtures if f.home in g]) for g in self.groups]

    def qualified(self) -> list[str]:
        """Group winners first, then runners-up, ... (seeding order for the next stage)."""
        tabs = self.tables()
        out = []
        for pos in range(self.advance):
            ranked = sorted((t[pos] for t in tabs if len(t) > pos), key=lambda r: (-r.pts, -r.gd, -r.gf, r.club))
            out += [r.club for r in ranked]
        extra = getattr(self, "best_extra", 0)
        if extra:
            pos = self.advance
            # groups of unequal size: compare points per game
            ranked = sorted((t[pos] for t in tabs if len(t) > pos),
                            key=lambda r: (-r.pts / max(1, r.p), -r.gd, -r.gf, r.club))
            out += [r.club for r in ranked[:extra]]
        return out

    def overall(self) -> list[str]:
        """All clubs of the stage in one ranking (position within group first, then points)."""
        tabs = self.tables()
        flat = [(pos, r) for t in tabs for pos, r in enumerate(t)]
        flat.sort(key=lambda x: (x[0], -x[1].pts / max(1, x[1].p), -x[1].gd, -x[1].gf, x[1].club))
        return [r.club for _, r in flat]


class KnockoutStage(Stage):
    """Single-elimination with optional preliminary round down to a power of two.

    Clubs arrive seeded (best first). Ties are best seed vs worst seed. `legs` is 1 or 2 for every round except the
    final, which uses `final_legs`.
    """

    def __init__(self, name: str, n_clubs: int, legs: int = 2, final_legs: int = 1):
        self.name = name
        self.n = n_clubs
        self.legs = legs
        self.final_legs = final_legs
        self.clubs: list[str] = []
        self.rounds: list[list[tuple[str, str]]] = []     # ties per round
        self.fixtures: list[Fixture] = []
        self.eliminated: list[list[str]] = []             # losers per round
        self.winner: Optional[str] = None
        self._dates: list[date] = []
        self._comp = ""
        self._idx = 0
        p = 1
        while p * 2 <= n_clubs:
            p *= 2
        self.prelim = n_clubs - p           # number of preliminary ties
        self.n_rounds = int(math.log2(p)) + (1 if self.prelim else 0)
        # fixed bracket (as in a real draw): the first full round is laid out so that seeds 1 and 2 can only
        # meet in the final, and from then on the winners of neighbouring ties meet
        self.bracket = True

    def round_legs(self, r: int) -> int:
        per = getattr(self, "legs_by_round", None)      # optional: legs of each round, e.g. [2, 1, 1]
        if per and r < len(per):
            return per[r]
        return self.final_legs if r == self.n_rounds - 1 else self.legs

    def slots(self) -> int:
        return sum(self.round_legs(r) for r in range(self.n_rounds))

    def draw(self, comp: str, idx: int, dates: list[date], clubs: list[str]):
        self._comp, self._idx, self._dates = comp, idx, dates
        self.clubs = list(clubs)
        if self.prelim:
            byes = self.clubs[: len(self.clubs) - 2 * self.prelim]
            rest = self.clubs[len(byes):]
            ties = [(rest[i], rest[-1 - i]) for i in range(self.prelim)]
            self._byes = byes
        else:
            self._byes = []
            ties = self._first_full_round(self.clubs)
        self._schedule(0, ties)

    def _first_full_round(self, field_: list[str]) -> list[tuple[str, str]]:
        """Best seed v worst seed; with a fixed bracket the ties are ordered 1v16, 8v9, 4v13, 5v12, 2v15, ..."""
        order = {c: i for i, c in enumerate(self.clubs)}
        field_ = sorted(field_, key=lambda c: order[c])
        n = len(field_) // 2
        if getattr(self, "drawn", False) and n > 1:
            # balls out of two pots: a better-placed club (second leg at home) against a lower one, and the path to the final
            rng = random.Random(zlib.crc32(f"{self._comp}|{self._dates[0] if self._dates else ''}|{'|'.join(field_)}".encode()))
            top, low = field_[:n], field_[n:]
            rng.shuffle(top)
            rng.shuffle(low)
            return list(zip(top, low))
        ties = [(field_[i], field_[-1 - i]) for i in range(n)]
        if not getattr(self, "bracket", False) or n < 2 or n & (n - 1):
            return ties
        return [ties[i] for i in bracket_order(n)]

    def _schedule(self, r: int, ties: list[tuple[str, str]]):
        self.rounds.append(ties)
        first = sum(self.round_legs(k) for k in range(r))
        legs = self.round_legs(r)
        for t, (a, b) in enumerate(ties):
            if legs == 1:
                self.fixtures.append(Fixture(self._comp, self._idx, r, a, b, self._dates[first], tie=t, decisive=True))
            else:
                # better seed (a) plays the second leg at home
                self.fixtures.append(Fixture(self._comp, self._idx, r, b, a, self._dates[first], tie=t))
                self.fixtures.append(Fixture(self._comp, self._idx, r, a, b, self._dates[first + 1], tie=t,
                                             decisive=True))

    def tie_winner(self, r: int, t: int) -> Optional[str]:
        ms = [f for f in self.fixtures if f.round == r and f.tie == t]
        if not all(m.played for m in ms):
            return None
        a, b = self.rounds[r][t]
        ga = sum(m.home_goals if m.home == a else m.away_goals for m in ms)
        gb = sum(m.home_goals if m.home == b else m.away_goals for m in ms)
        if ga != gb:
            return a if ga > gb else b
        last = ms[-1]
        hp, ap = last.pens
        return last.home if hp > ap else last.away

    def extra_time(self, r: int) -> bool:
        """Does a tie of round r still level after its last match's 90 minutes go to extra time (else straight to
        penalties)?"""
        per = getattr(self, "et_by_round", None)
        if per and r < len(per):
            return bool(per[r])
        return bool(getattr(self, "et", False))

    def et_base(self, f: Fixture) -> tuple:
        """Goals of (f.home, f.away) in this tie's earlier legs."""
        ms = [m for m in self.fixtures if m.round == f.round and m.tie == f.tie and m is not f and m.played]
        a = f.home
        return (sum(m.home_goals if m.home == a else m.away_goals for m in ms),
                sum(m.away_goals if m.home == a else m.home_goals for m in ms))

    def is_neutral(self, f: Fixture) -> bool:
        """A one-match final at a neutral ground (unless the format has the better club host it)."""
        return f.decisive and self.round_legs(f.round) == 1 and f.round == self.n_rounds - 1 \
            and not getattr(self, "hosted_final", False)

    def needs_pens(self, f: Fixture) -> bool:
        """Is this decisive match level on aggregate after 90 minutes?"""
        ms = [m for m in self.fixtures if m.round == f.round and m.tie == f.tie]
        a = f.home
        ga = sum(m.home_goals if m.home == a else m.away_goals for m in ms)
        gb = sum(m.away_goals if m.home == a else m.home_goals for m in ms)
        return ga == gb

    def advance_if_ready(self):
        r = len(self.rounds) - 1
        if r < 0 or self.winner or len(self.eliminated) > r:
            return
        winners = []
        for t in range(len(self.rounds[r])):
            w = self.tie_winner(r, t)
            if w is None:
                return
            winners.append(w)
        losers = [c for tie in self.rounds[r] for c in tie if c not in winners]
        self.eliminated.append(losers)
        if r == self.n_rounds - 1:
            self.winner = winners[0]
            return
        order = {c: i for i, c in enumerate(self.clubs)}
        if r == 0 and self.prelim:
            ties = self._first_full_round(self._byes + winners)
        elif getattr(self, "bracket", False):
            # neighbouring ties' winners meet; the better seed plays the second leg at home
            ties = [tuple(sorted(winners[i:i + 2], key=lambda c: order[c])) for i in range(0, len(winners), 2)]
        else:
            field_ = sorted(winners, key=lambda c: order[c])
            ties = [(field_[i], field_[-1 - i]) for i in range(len(field_) // 2)]
        self._schedule(r + 1, ties)

    def complete(self) -> bool:
        return self.winner is not None

    def ranking(self) -> list[str]:
        """Winner, runner-up, then by round of elimination (later rounds first)."""
        if not self.winner:
            return []
        order = {c: i for i, c in enumerate(self.clubs)}
        out = [self.winner]
        for losers in reversed(self.eliminated):
            out += sorted(losers, key=lambda c: order[c])
        return out


def bracket_order(n: int) -> list[int]:
    """Seed positions down a bracket of n first-round ties: [0, 7, 3, 4, 1, 6, 2, 5] for 8."""
    order = [0]
    while len(order) < n:
        m = 2 * len(order)
        order = [x for o in order for x in (o, m - 1 - o)]
    return order


class Competition:
    """A named competition made of stages. `plan` builds the stages; knockouts receive clubs from the stage before."""

    def __init__(self, cid: str, name: str, country: str, clubs: list[str], stages: list[Stage], kind: str):
        self.id = cid
        self.name = name
        self.country = country
        self.clubs = clubs
        self.stages = stages
        self.kind = kind                  # league / state / cup / continental
        self.dates: list[list[date]] = [[] for _ in stages]

    def slots(self) -> list[int]:
        return [s.slots() for s in self.stages]

    def assign_dates(self, dates: list[date]):
        k = 0
        for i, s in enumerate(self.stages):
            n = s.slots()
            self.dates[i] = dates[k:k + n]
            k += n
        if not self.stages:
            return
        first = self.stages[0]
        if isinstance(first, RoundRobinStage):
            first.draw(self.id, 0, self.dates[0])
        else:
            first.draw(self.id, 0, self.dates[0], self.clubs)

    @property
    def fixtures(self) -> list[Fixture]:
        return [f for s in self.stages for f in s.fixtures]

    def on(self, day: date) -> list[Fixture]:
        return [f for f in self.fixtures if f.date == day and not f.played]

    def after_matches(self):
        """Advance knockout rounds / open the next stage when the current one is done."""
        for i, s in enumerate(self.stages):
            if isinstance(s, KnockoutStage) and s.clubs:
                s.advance_if_ready()
            if s.complete() and i + 1 < len(self.stages):
                nxt = self.stages[i + 1]
                if isinstance(nxt, KnockoutStage) and not nxt.clubs:
                    nxt.draw(self.id, i + 1, self.dates[i + 1], s.qualified())

    def finished(self) -> bool:
        return all(s.complete() for s in self.stages)

    def stage_for(self, f: Fixture) -> Stage:
        return self.stages[f.stage]

    def champion(self) -> Optional[str]:
        if not self.stages:
            return None
        last = self.stages[-1]
        if isinstance(last, KnockoutStage):
            return last.winner
        if last.complete() and len(last.groups) == 1:
            return last.tables()[0][0].club
        return None

    def ranking(self) -> list[str]:
        """Final order of all clubs: knockout finishers first, then the rest by first-stage performance."""
        out: list[str] = []
        for s in reversed(self.stages):
            if isinstance(s, KnockoutStage):
                for c in s.ranking():
                    if c not in out:
                        out.append(c)
            else:
                for c in s.overall():
                    if c not in out:
                        out.append(c)
        for c in self.clubs:
            if c not in out:
                out.append(c)
        return out


def chunk_groups(clubs: list[str], size: int, rng: Optional[random.Random] = None, pots: bool = True) -> list[list[str]]:
    """Split clubs (seeded best-first) into ceil(n/size) groups of near-equal size, one per pot when pots=True."""
    g = max(1, math.ceil(len(clubs) / size))
    groups: list[list[str]] = [[] for _ in range(g)]
    if pots:
        for i, c in enumerate(clubs):
            pot_index, k = divmod(i, g)
            groups[k if pot_index % 2 == 0 else g - 1 - k].append(c)
    else:
        # consecutive slices of near-equal size (97 clubs in 13 groups: 6 of 8 and 7 of 7, never a group of 1)
        base, extra = divmod(len(clubs), g)
        groups, k = [], 0
        for i in range(g):
            size_i = base + (1 if i < extra else 0)
            groups.append(clubs[k:k + size_i])
            k += size_i
    return [grp for grp in groups if grp]


class LeaguePhaseStage(RoundRobinStage):
    """A league phase in the UEFA style (since 2024-25): one table per group; each club plays `games` different
    opponents, the same number from each of `pots` seeding pots, half of them at home. The top `advance` of
    each table go on (seeded by their place)."""

    def __init__(self, name: str, groups: list[list[str]], games: int, pots: int, advance: int,
                 rng: random.Random):
        self.name = name
        self.groups = groups
        self.legs = 1
        self.advance = advance
        self.best_extra = 0
        self.fixtures: list[Fixture] = []
        self.games = games
        self._rounds = [swiss_schedule(g, games, pots, rng) for g in groups]


def swiss_schedule(clubs: list[str], games: int, pots: int, rng: random.Random) -> list[list[tuple[str, str]]]:
    """`games` rounds in which every club plays once, never the same opponent twice, games/pots opponents from
    each pot (clubs arrive seeded best-first; pot k is the k-th slice). Randomised search with restarts."""
    n = len(clubs)
    size = math.ceil(n / pots)
    pot = {c: i // size for i, c in enumerate(clubs)}
    per = games // pots
    for _attempt in range(400):
        met: set = set()
        cnt = {c: [0] * pots for c in clubs}
        homes = {c: 0 for c in clubs}
        rounds = []
        for _r in range(games):
            pairs = _swiss_round(clubs, met, cnt, pot, per, rng)
            if pairs is None:
                break
            out = []
            for a, b in pairs:
                met.add(frozenset((a, b)))
                cnt[a][pot[b]] += 1
                cnt[b][pot[a]] += 1
                if homes[a] > homes[b] or (homes[a] == homes[b] and rng.random() < 0.5):
                    a, b = b, a
                homes[a] += 1
                out.append((a, b))
            rounds.append(out)
        if len(rounds) == games:
            return _balance_venues(rounds, pot, per)
    return round_robin(clubs, 1)[:games]          # fallback (never needed for the sizes used)


def _balance_venues(rounds, pot, per):
    """Home and away by walking Euler circuits: every club gets as many home games as away games, and with two
    opponents per pot (per = 2) one home and one away against each pot."""
    edges = [(a, b) for rnd in rounds for a, b in rnd]
    if per % 2 == 0:
        groups: dict = {}
        for e in edges:
            groups.setdefault(tuple(sorted((pot[e[0]], pot[e[1]]))), []).append(e)
        parts = list(groups.values())
    else:
        parts = [edges]
    home = {}
    for part in parts:
        adj: dict = {}
        for i, (a, b) in enumerate(part):
            adj.setdefault(a, []).append((b, i))
            adj.setdefault(b, []).append((a, i))
        used = set()
        for start in list(adj):
            stack, path = [start], []
            while stack:                                   # Hierholzer
                v = stack[-1]
                while adj[v] and adj[v][-1][1] in used:
                    adj[v].pop()
                if adj[v]:
                    w, i = adj[v].pop()
                    used.add(i)
                    stack.append(w)
                    path.append((v, w))
                else:
                    stack.pop()
            for v, w in path:
                home[frozenset((v, w))] = v                 # every step of a circuit goes out of v, into w
    return [[(a, b) if home[frozenset((a, b))] == a else (b, a) for a, b in rnd] for rnd in rounds]


def _swiss_round(clubs, met, cnt, pot, per, rng):
    for _try in range(60):
        free = list(clubs)
        rng.shuffle(free)
        free = set(free)
        pairs = []
        ok = True
        while free:
            def options(a):
                return [b for b in free if b != a and frozenset((a, b)) not in met
                        and cnt[a][pot[b]] < per and cnt[b][pot[a]] < per]
            # the club with the fewest possible opponents first
            a = min(free, key=lambda c: (len(options(c)), rng.random()))
            opts = options(a)
            if not opts:
                ok = False
                break
            b = rng.choice(opts)
            free -= {a, b}
            pairs.append((a, b))
        if ok:
            return pairs
    return None


class ZonesFinalReducido(Competition):
    """Primera Nacional (Argentina) format: stages = [zones, final, reducido].

    Two zones, each a double round robin. The zone winners meet in a one-match final at a neutral ground; its
    winner takes the 1st promotion. The clubs placed 2nd to 8th in each zone and the loser of the final play the
    Reducido, a knockout whose winner takes the 2nd promotion (the final's loser gets the bye into the
    quarter-finals). `ranking()` therefore starts with the final's winner and the Reducido's winner.
    """

    def reducido_field(self) -> list[str]:
        zones, final, _ = self.stages
        tabs = zones.tables()
        loser = [c for r in final.eliminated for c in r]
        out = list(loser)
        per_zone = getattr(self, "reducido_per_zone", 7)
        for pos in range(1, per_zone + 1):
            ranked = sorted((t[pos] for t in tabs if len(t) > pos),
                            key=lambda r: (-r.pts / max(1, r.p), -r.gd, -r.gf, r.club))
            out += [r.club for r in ranked]
        return out

    def after_matches(self):
        zones, final, red = self.stages
        for s in (final, red):
            if s.clubs:
                s.advance_if_ready()
        if zones.complete() and not final.clubs:
            final.draw(self.id, 1, self.dates[1], zones.qualified())
        if final.complete() and not red.clubs:
            red.draw(self.id, 2, self.dates[2], self.reducido_field())

    def champion(self) -> Optional[str]:
        return self.stages[1].winner

    def runner_up(self) -> Optional[str]:
        """The final's loser (the Reducido's winner is promoted too, but is not the runner-up)."""
        final = self.stages[1]
        return final.eliminated[0][0] if final.eliminated else None

    def ranking(self) -> list[str]:
        zones, final, red = self.stages
        out: list[str] = []
        for c in ([final.winner] if final.winner else []) + red.ranking() + \
                [c for r in final.eliminated for c in r] + zones.overall() + list(self.clubs):
            if c not in out:
                out.append(c)
        return out

    def alive(self, club: str) -> bool:
        """Is the club still to play in this competition (a match on the calendar or one still to be drawn)?"""
        zones, final, red = self.stages
        if not zones.complete():
            return club in self.clubs
        if red.clubs:
            return club in red.clubs and red.winner is None and not any(club in r for r in red.eliminated)
        if final.clubs and final.winner:
            return club in final.eliminated[0]
        return club in zones.qualified() or club in self.reducido_field()


# ---------------------------------------------------------------- conferences and play-offs (MLS)
class ConferenceSeason(RoundRobinStage):
    """A regular season played inside conferences: one list of rounds for the whole league (every club plays
    every round), a table per conference, and the overall table (the Supporters' Shield). Cross-conference
    matches count in both conference tables."""

    def __init__(self, name: str, groups: list[list[str]], rounds: list[list[tuple[str, str]]], advance: int):
        self.name = name
        self.groups = groups
        self.legs = 1
        self.advance = advance
        self.best_extra = 0
        self.fixtures: list[Fixture] = []
        self._rounds = [rounds]

    def full_table(self) -> list[Row]:
        return table([c for g in self.groups for c in g], self.fixtures)

    def tables(self) -> list[list[Row]]:
        full = self.full_table()
        return [[r for r in full if r.club in g] for g in self.groups]

    def overall(self) -> list[str]:
        return [r.club for r in self.full_table()]

    def seeds(self) -> list[list[str]]:
        """The top `advance` of each conference, by place."""
        return [[r.club for r in t[:self.advance]] for t in self.tables()]


class ConferencePlayoffs(KnockoutStage):
    """MLS Cup Playoffs (2023 onwards), nine clubs per conference: a one-match Wild Card (8th v 9th at the 8th),
    Round One best of three (1 v the wild card, 2 v 7, 3 v 6, 4 v 5; games 1 and 3 at the better seed, a level
    game goes straight to penalties), one-match conference semi-finals and finals at the better seed, and the
    MLS Cup between the two conference champions at the club with more regular-season points."""

    SERIES_ROUND = 1

    def __init__(self, name: str, conferences: int = 2, per_conf: int = 9, wildcard: bool = True):
        self.name = name
        self.wildcard = wildcard and per_conf == 9
        self.n = conferences * per_conf
        self.legs = 1
        self.final_legs = 1
        self.clubs: list[str] = []
        self.rounds: list[list[tuple[str, str]]] = []
        self.fixtures: list[Fixture] = []
        self.eliminated: list[list[str]] = []
        self.winner: Optional[str] = None
        self._dates: list[date] = []
        self._comp = ""
        self._idx = 0
        self.prelim = 0
        self.bracket = True
        self.hosted_final = True             # the final is played at the better club's ground
        if self.wildcard:
            self.n_rounds = 5
            self.legs_by_round = [1, 3, 1, 1, 1]
            self.round_labels = ["Wild Card", "Round One (best of three)", "Conference semi-finals",
                                 "Conference finals", "MLS Cup"]
            self.ties_per_round = [conferences, 4 * conferences, 2 * conferences, conferences, 1]
        else:                                # the top 8 of each conference, single matches
            self.SERIES_ROUND = 99
            self.n_rounds = 4
            self.legs_by_round = [1, 1, 1, 1]
            self.round_labels = ["Conference quarter-finals", "Conference semi-finals", "Conference finals", "Final"]
            self.ties_per_round = [4 * conferences, 2 * conferences, conferences, 1]
        self.seed: dict = {}
        self.overall_pos: dict = {}

    def _rank(self, c: str) -> tuple:
        return (self.seed.get(c, 99), self.overall_pos.get(c, 99))

    def draw(self, comp: str, idx: int, dates: list[date], seeds: list[list[str]], overall: list[str] = ()):
        self._comp, self._idx, self._dates = comp, idx, dates
        self.conf_seeds = [list(s) for s in seeds]
        self.overall_pos = {c: i for i, c in enumerate(overall)}
        self.seed = {c: i + 1 for s in seeds for i, c in enumerate(s)}
        self.clubs = sorted((c for s in seeds for c in s), key=self._rank)
        if getattr(self, "wildcard", True):
            self._schedule(0, [(s[7], s[8]) for s in seeds if len(s) >= 9])
        else:
            self._schedule(0, [t for s in seeds for t in ((s[0], s[7]), (s[3], s[4]), (s[1], s[6]), (s[2], s[5]))])

    def _schedule(self, r: int, ties: list[tuple[str, str]]):
        if self.round_legs(r) != 3:
            return KnockoutStage._schedule(self, r, ties)
        self.rounds.append(ties)
        first = sum(self.round_legs(k) for k in range(r))
        for t, (a, b) in enumerate(ties):          # games 1 and 3 at the better seed
            for g, (h, v) in enumerate(((a, b), (b, a), (a, b))):
                f = Fixture(self._comp, self._idx, r, h, v, self._dates[first + g], tie=t, decisive=True)
                f.series = True
                self.fixtures.append(f)

    @staticmethod
    def _match_winner(m: Fixture) -> str:
        if m.home_goals != m.away_goals:
            return m.home if m.home_goals > m.away_goals else m.away
        return m.home if m.pens[0] > m.pens[1] else m.away

    def tie_winner(self, r: int, t: int) -> Optional[str]:
        if self.round_legs(r) != 3:
            return KnockoutStage.tie_winner(self, r, t)
        wins: dict = {}
        for m in sorted((f for f in self.fixtures if f.round == r and f.tie == t), key=lambda f: f.date):
            if not m.played:
                return None
            w = self._match_winner(m)
            wins[w] = wins.get(w, 0) + 1
            if wins[w] == 2:
                return w
        return None

    def needs_pens(self, f: Fixture) -> bool:
        if getattr(f, "series", False):
            return f.home_goals == f.away_goals
        return KnockoutStage.needs_pens(self, f)

    def prune(self):
        """A best-of-three decided in two games: the third is not played."""
        for t in range(len(self.rounds[self.SERIES_ROUND]) if len(self.rounds) > self.SERIES_ROUND else 0):
            if self.tie_winner(self.SERIES_ROUND, t):
                self.fixtures = [f for f in self.fixtures if f.played or f.round != self.SERIES_ROUND or f.tie != t]

    def advance_if_ready(self):
        if len(self.rounds) > self.SERIES_ROUND:
            self.prune()
        r = len(self.rounds) - 1
        if r < 0 or self.winner or len(self.eliminated) > r:
            return
        winners = []
        for t in range(len(self.rounds[r])):
            w = self.tie_winner(r, t)
            if w is None:
                return
            winners.append(w)
        self.eliminated.append([c for tie in self.rounds[r] for c in tie if c not in winners])
        if r == self.n_rounds - 1:
            self.winner = winners[0]
            return
        if r == 0 and getattr(self, "wildcard", True):
            wc = {c: w for c, w in zip([s[7] for s in self.conf_seeds if len(s) >= 9], winners)}
            ties = []
            for s in self.conf_seeds:
                first = wc.get(s[7], s[7]) if len(s) >= 9 else s[7]
                ties += [(s[0], first), (s[3], s[4]), (s[1], s[6]), (s[2], s[5])]
        else:
            ties = [tuple(sorted(winners[i:i + 2], key=self._rank)) for i in range(0, len(winners), 2)]
        self._schedule(r + 1, ties)


class ConferencesPlayoffs(Competition):
    """A conference regular season, then the play-offs; the champion is the play-offs' winner. Ranking: the
    champion, the Supporters' Shield winner (best regular-season record), then the overall table."""

    def after_matches(self):
        season, po = self.stages
        if po.clubs:
            po.advance_if_ready()
        if season.complete() and not po.clubs:
            po.draw(self.id, 1, self.dates[1], season.seeds(), season.overall())

    def champion(self) -> Optional[str]:
        return self.stages[1].winner

    def shield(self) -> Optional[str]:
        season = self.stages[0]
        return season.overall()[0] if season.complete() else None

    def titles(self) -> list[tuple]:
        """The best regular-season record (Supporters' Shield, Players' Shield) and the play-offs."""
        label = getattr(self.stages[0], "overall_label", "Supporters' Shield").replace(" (overall)", "")
        return [(self.id + "#shield", label, self.shield()), (self.id, self.name, self.champion())]

    def ranking(self) -> list[str]:
        season, po = self.stages
        out: list[str] = []
        for c in ([po.winner] if po.winner else []) + ([self.shield()] if self.shield() else []) + \
                season.overall() + list(self.clubs):
            if c and c not in out:
                out.append(c)
        return out

    def alive(self, club: str) -> bool:
        season, po = self.stages
        if not season.complete():
            return club in self.clubs
        if not po.clubs:
            return any(club in s for s in season.seeds())
        return club in po.clubs and po.winner is None and not any(club in r for r in po.eliminated)


def conference_schedule(confs: list[list[str]], cross: int, rng: random.Random) -> list[list[tuple[str, str]]]:
    """Rounds in which every club plays: a double round robin inside each conference (two conferences of the
    same odd size n: the idle club of each conference meets the other's idle club), and `cross` games against
    the other conference in all (n odd: 2 come from the idle pairings, the rest are whole rounds of
    cross-conference games). No cross pair twice; every club 3 cross games at home when cross = 6."""
    east, west = confs
    n = len(east)
    if len(west) != n or n % 2 == 0 or cross < 2:
        raise ValueError("two conferences of the same odd size")
    for _attempt in range(500):
        w = list(west)
        rng.shuffle(w)
        er, wr = round_robin(east, 2), round_robin(w, 2)
        rng.shuffle(wr)
        idle = []
        for a, b in zip(er, wr):
            ie = [c for c in east if all(c not in p for p in a)]
            iw = [c for c in w if all(c not in p for p in b)]
            idle.append((ie[0], iw[0]))
        if len({frozenset(p) for p in idle}) < len(idle):
            continue
        used = {frozenset(p) for p in idle}
        extra = []
        ok = True
        for _k in range(cross - 2):
            m = _bipartite_matching(east, west, used, rng)
            if m is None:
                ok = False
                break
            used |= {frozenset(p) for p in m}
            extra.append(m)
        if not ok:
            continue
        # venues of the cross games: an Euler orientation of the cross graph (each club as many home as away)
        cross_edges = idle + [p for m in extra for p in m]
        home = _orient(cross_edges)
        rounds = []
        for k, (a, b) in enumerate(zip(er, wr)):
            e, v = idle[k]
            rounds.append(a + b + [(e, v) if home[frozenset((e, v))] == e else (v, e)])
        step = len(rounds) // (len(extra) + 1)
        for j, m in enumerate(extra):
            rounds.insert((j + 1) * step + j, [(e, v) if home[frozenset((e, v))] == e else (v, e) for e, v in m])
        return rounds
    raise RuntimeError("no conference schedule found")


def _bipartite_matching(left, right, used, rng):
    """A perfect matching avoiding `used` pairs (augmenting paths, random order)."""
    match: dict = {}
    order = list(left)
    rng.shuffle(order)

    def augment(u, seen):
        opts = [v for v in right if frozenset((u, v)) not in used and v not in seen]
        rng.shuffle(opts)
        for v in opts:
            seen.add(v)
            if v not in match or augment(match[v], seen):
                match[v] = u
                return True
        return False

    for u in order:
        if not augment(u, set()):
            return None
    return [(u, v) for v, u in match.items()]


def _orient(edges):
    """Home club of each pair: walk Euler circuits (every club hosts half of its games when degrees are even)."""
    adj: dict = {}
    for i, (a, b) in enumerate(edges):
        adj.setdefault(a, []).append((b, i))
        adj.setdefault(b, []).append((a, i))
    used, home = set(), {}
    for start in list(adj):
        stack = [start]
        while stack:
            v = stack[-1]
            while adj[v] and adj[v][-1][1] in used:
                adj[v].pop()
            if adj[v]:
                w, i = adj[v].pop()
                used.add(i)
                home[frozenset((v, w))] = v
                stack.append(w)
            else:
                stack.pop()
    return home


def complete_conference_season(confs: list[list[str]], played: list[Fixture], target: int, cross_max: int,
                               rng: random.Random, attempts: int = 300) -> list[list[tuple[str, str]]]:
    """The rest of a regular season that began in another format (an old save): rounds in which every club
    plays, until each has `target` games. A pair meets at most twice inside a conference and once across;
    first meetings inside the conference come first, then return games, then cross-conference games, as few as
    the odd conference sizes allow and none for a club past `cross_max`. A return game is at the other ground;
    otherwise the club with fewer home games hosts."""
    conf = {c: i for i, g in enumerate(confs) for c in g}
    clubs = list(conf)
    met0: dict = {}
    home0: dict = {}
    last_home: dict = {}
    games0 = {c: 0 for c in clubs}
    cross0 = {c: 0 for c in clubs}
    for f in played:
        k = frozenset((f.home, f.away))
        met0[k] = met0.get(k, 0) + 1
        home0[f.home] = home0.get(f.home, 0) + 1
        last_home[k] = f.home
        games0[f.home] += 1
        games0[f.away] += 1
        if conf.get(f.home) != conf.get(f.away):
            cross0[f.home] += 1
            cross0[f.away] += 1
    n_rounds = max(0, target - min(games0.values()))
    if n_rounds == 0:
        return []
    best = None
    for _a in range(attempts):
        met, cross, homes = dict(met0), dict(cross0), dict(home0)
        rounds, ok, cost = [], True, 0.0
        for _r in range(n_rounds):
            free = set(clubs)
            pairs = []

            def weight(a, b):
                k = frozenset((a, b))
                m = met.get(k, 0)
                if conf[a] == conf[b]:
                    return None if m >= 2 else (4.0 if m == 0 else 3.0)
                if m >= 1 or cross[a] >= cross_max or cross[b] >= cross_max:
                    return None
                return 0.5
            while free:
                opts = {a: [b for b in free if b != a and weight(a, b) is not None] for a in free}
                a = min(free, key=lambda c: (len(opts[c]), rng.random()))
                if not opts[a]:
                    ok = False
                    break
                b = max(opts[a], key=lambda b: weight(a, b) + rng.random() * 0.6)
                free -= {a, b}
                pairs.append((a, b))
            if not ok:
                break
            out = []
            for a, b in pairs:
                k = frozenset((a, b))
                cost += 4.0 - weight(a, b)
                if k in last_home:
                    h = b if last_home[k] == a else a
                else:
                    h = a if homes.get(a, 0) <= homes.get(b, 0) else b
                v = b if h == a else a
                met[k] = met.get(k, 0) + 1
                homes[h] = homes.get(h, 0) + 1
                if conf[a] != conf[b]:
                    cross[a] += 1
                    cross[b] += 1
                out.append((h, v))
            rounds.append(out)
        if not ok:
            continue
        cost += 0.3 * (max(homes.values()) - min(homes.values()))
        if best is None or cost < best[0]:
            best = (cost, rounds)
    if best is None:
        raise RuntimeError("no way to complete the season")
    return best[1]



# ---------------------------------------------------------------- leagues in phases
class PhaseStage(RoundRobinStage):
    """A round robin whose groups are drawn when an earlier phase ends (a split, Colombia's cuadrangulares,
    Brazil's Série C second phase, Uruguay's Intermedio). `sizes` fixes the date slots in advance. `carry`:
    None (a fresh table), "all" (the earlier phase's matches count too: Scotland, Switzerland) or "half" (a fresh
    table starting from half the earlier points, rounded up: Belgium)."""

    def __init__(self, name: str, sizes: list[int], legs: int, advance: int = 0, carry: Optional[str] = None,
                 group_names: Optional[list] = None):
        self.name = name
        self.sizes = sizes
        self.legs = legs
        self.advance = advance
        self.best_extra = 0
        self.carry = carry
        self.groups: list[list[str]] = []
        self.fixtures: list[Fixture] = []
        self._rounds: list = []
        self.prev: list[Fixture] = []
        self.bonus: dict = {}
        if group_names:
            self.group_names = group_names

    def slots(self) -> int:
        if getattr(self, "cross", False):
            return max(self.sizes, default=0)
        return max(((n - 1 if n % 2 == 0 else n) * self.group_legs(i) for i, n in enumerate(self.sizes)), default=0)

    def group_legs(self, i: int) -> int:
        """`legs` is one number, or a list with a number for each group (Israel: the top six meet twice more)."""
        return self.legs[i] if isinstance(self.legs, (list, tuple)) else self.legs

    def start(self, comp: str, idx: int, dates: list[date], groups: list[list[str]], prev: list[Fixture],
              prev_points: dict):
        self.groups = groups
        if getattr(self, "cross", False):       # every club against the other group's clubs (Ceará, 2nd phase)
            self._rounds = [cross_schedule(groups, None, random.Random(len(prev) + len(groups[0])))]
        else:
            self._rounds = [round_robin(g, self.group_legs(i)) for i, g in enumerate(groups)]
        if self.carry == "all":
            self.prev = list(prev)
        elif self.carry == "half":
            self.bonus = {c: -(-p // 2) for c, p in prev_points.items()}
        RoundRobinStage.draw(self, comp, idx, dates)

    def tables(self) -> list[list[Row]]:
        out = []
        everyone = [c for g in self.groups for c in g]
        for g in self.groups:
            if getattr(self, "cross", False):
                rows = [r for r in table(everyone, self.prev + self.fixtures) if r.club in g]
            else:
                rows = table(g, self.prev + [f for f in self.fixtures if f.home in g])
            for r in rows:
                r.bonus += self.bonus.get(r.club, 0)
            out.append(sorted(rows, key=lambda r: (-r.pts, -r.w, -r.gd, -r.gf, r.club)))
        return out

    def overall(self) -> list[str]:
        """Group by group (a club of a lower group never finishes above one of a higher group)."""
        return [r.club for t in self.tables() for r in t]


class PhasedLeague(Competition):
    """A league season in phases. Each stage may carry `feed`, a tuple saying where its clubs come from (None:
    every club, drawn at the start):
      ("places", s, a, b)        a knockout of places a..b of stage s;
      ("zones", s, k)            a knockout of the top k of each group of s, best of each place first;
      ("split", s)               a PhaseStage of stage s's places, sliced by its sizes;
      ("snake", s)               a PhaseStage of stage s's top places dealt into its groups like pots;
      ("winners", s)             a knockout of the group winners of stage s, the better first;
      ("runners", s, a, b)       a knockout of places a..b of every group of s, by place, then by record;
      ("group", s, i, a, b)      a knockout of places a..b of group i of stage s;
      ("series", s, a, b)        a PhaseStage of places a..b of every group of s, dealt into its groups like pots;
      ("cross4", s, k)           Primera Federación's promotion path k: 2nd and 4th of one group, 3rd and 5th
                                 of the other;
      ("decider", kind, [s...])  a deciding knockout between the winners of tournaments (see decider_field).
    `titles`: [(key suffix, label, champion rule)] with rules ("ko", s) or ("table", s); the last is the
    competition's champion(). `rank`: how ranking() orders the clubs (see ranking)."""

    def assign_dates(self, dates: list[date]):
        k = 0
        for i, s in enumerate(self.stages):
            n = s.slots()
            self.dates[i] = dates[k:k + n]
            k += n
        for i, s in enumerate(self.stages):
            if getattr(s, "feed", None) is None:
                if isinstance(s, KnockoutStage):
                    s.draw(self.id, i, self.dates[i], self.clubs)
                else:
                    s.draw(self.id, i, self.dates[i])

    # ---- where clubs come from
    def order(self, i: int) -> list[str]:
        """Stage i's clubs in order: a knockout's ranking, a table's (group by group for a phase)."""
        s = self.stages[i]
        return s.ranking() if isinstance(s, KnockoutStage) else s.overall()

    def _ready(self, feed) -> bool:
        srcs = feed[3] if feed[0] == "decider" else [feed[1]]
        return all(self.stages[j].complete() for j in srcs)

    def field(self, feed) -> list:
        kind = feed[0]
        if kind == "places":
            barred = getattr(self, "barred", ())            # reserve sides, which cannot go up
            return [c for c in self.order(feed[1]) if c not in barred][feed[2] - 1:feed[3]]
        if kind == "zones":
            tabs = self.stages[feed[1]].tables()
            out = []
            for pos in range(feed[2]):
                out += [r.club for r in sorted((t[pos] for t in tabs if len(t) > pos),
                                               key=lambda r: (-r.pts, -r.gd, -r.gf, r.club))]
            return out
        if kind in ("runners", "series"):
            tabs = self.stages[feed[1]].tables()
            return [r.club for pos in range(feed[2] - 1, feed[3])
                    for r in sorted((t[pos] for t in tabs if len(t) > pos),
                                    key=lambda r: (-r.pts / max(1, r.p), -r.gd, -r.gf, r.club))]
        if kind == "group":
            return [r.club for r in self.stages[feed[1]].tables()[feed[2]]][feed[3] - 1:feed[4]]
        if kind == "leaders_plus":               # the group winners and the best feed[2] runners-up
            tabs = self.stages[feed[1]].tables()
            key = lambda r: (-r.pts, -r.w, -r.gd, -r.gf, r.club)
            firsts = sorted((t[0] for t in tabs if t), key=key)
            seconds = sorted((t[1] for t in tabs if len(t) > 1), key=key)[:feed[2]]
            return [r.club for r in sorted(firsts + seconds, key=lambda r: (r not in firsts,) + key(r))]
        if kind == "pairs2":                     # semi-finals inside each of two groups: 1st v 2nd
            a, b = [[r.club for r in t] for t in self.stages[feed[1]].tables()]
            return [a[0], b[0], b[1], a[1]]
        if kind == "winners":
            return self.stages[feed[1]].qualified()[:len(self.stages[feed[1]].groups)]
        if kind == "cross4":
            a, b = [[r.club for r in t] for t in self.stages[feed[1]].tables()]
            if feed[2] == 1:
                a, b = b, a
            return [a[1], b[2], a[3], b[4]]
        if kind == "decider":
            return self.decider_field(feed)
        raise ValueError(kind)

    def decider_field(self, feed) -> list[str]:
        """kind "two": the winners of tournaments feed[2] (knockout or table stages); one club winning both is
        champion outright, so the field is that club and the best other club of the season table (Peru).
        kind "uru": the season table's leader waits in the final; the winners of the Apertura and the Clausura
        play the semi-final (a repeated club is replaced by the next of the season table)."""
        _, kind, tours, _srcs = feed
        winners = [self.title_winner(t) for t in tours]
        annual = self.annual()
        if kind == "two":
            out = list(dict.fromkeys(winners))
            for c in annual:
                if len(out) >= 2:
                    break
                if c not in out:
                    out.append(c)
            return sorted(out[:2], key=annual.index)
        out = [annual[0]]
        for c in winners + annual:
            if c not in out:
                out.append(c)
            if len(out) == 3:
                break
        return out

    def title_winner(self, rule) -> Optional[str]:
        kind, i = rule
        if kind == "interior":                   # the best of the final ranking outside the clubs i (Troféu do Interior)
            if not self.finished():
                return None
            return next((c for c in self.ranking() if c not in i), None)
        if kind == "first_out":                  # the best first-phase record of the knockout's first-round losers (Taça Rio)
            ko = self.stages[i]
            if not getattr(ko, "eliminated", None):
                return None
            order = self.stages[0].overall()
            return min(ko.eliminated[0], key=lambda c: order.index(c) if c in order else 999, default=None)
        if kind == "best_out":                   # the best first-phase record outside the knockout (Troféu Inconfidência)
            ko, first = self.stages[i], self.stages[0]
            if not first.complete() or not getattr(ko, "clubs", None):
                return None
            return next((c for c in first.overall() if c not in ko.clubs), None)
        s = self.stages[i]
        if kind == "ko":
            return s.winner
        if not s.complete():
            return None
        if kind == "overall":                    # the best record of a phase played in groups (Taça Guanabara)
            return s.overall()[0]
        return s.tables()[0][0].club

    def after_matches(self):
        for i, s in enumerate(self.stages):
            if isinstance(s, KnockoutStage) and s.clubs:
                s.advance_if_ready()
            feed = getattr(s, "feed", None)
            if feed is None or s.fixtures or (isinstance(s, KnockoutStage) and s.clubs) or not self._ready(feed):
                continue
            if feed[0] in ("split", "snake", "series"):
                src = self.stages[feed[1]]
                order = self.field(feed) if feed[0] == "series" else self.order(feed[1])
                if feed[0] == "split":
                    groups, k = [], 0
                    for n in s.sizes:
                        groups.append(order[k:k + n])
                        k += n
                else:
                    groups = chunk_groups(order[:sum(s.sizes)], max(s.sizes), pots=True)
                pts = {r.club: r.pts for t in src.tables() for r in t}
                s.start(self.id, i, self.dates[i], groups, src.fixtures, pts)
            else:
                clubs = self.field(feed)
                if len(clubs) >= 2:
                    s.draw(self.id, i, self.dates[i], clubs)
            # a knockout or phase that cannot be drawn (too few clubs) stays empty; complete() handles it below

    # ---- results
    def annual(self) -> list[str]:
        """The season table: every match of the stages listed in rank[1] (the regular phases)."""
        stages = [self.stages[j] for j in self.rank[1]]
        return [r.club for r in table(self.clubs, [f for s in stages for f in s.fixtures])]

    def titles(self) -> list[tuple]:
        return [(self.id + suffix, self.name + (" " + label if label else ""), self.title_winner(rule))
                for suffix, label, rule in self.title_rules]

    def champion(self) -> Optional[str]:
        return self.titles()[-1][2]

    def runner_up(self) -> Optional[str]:
        kind, i = self.title_rules[-1][2]
        s = self.stages[i]
        if kind == "ko":
            return s.ranking()[1] if s.winner else None
        return s.tables()[0][1].club if s.complete() else None

    def finished(self) -> bool:
        return all(s.complete() or (isinstance(s, KnockoutStage) and not s.clubs and self._dead(s))
                   for s in self.stages)

    def _dead(self, s) -> bool:
        feed = getattr(s, "feed", None)
        return feed is not None and self._ready(feed) and len(self.field(feed)) < 2

    def ranking(self) -> list[str]:
        """rank = (kind, stages): "promo" (stages: table, play-off, automatic places): the automatic places, the
        play-off's winner, then the table; "split": the last phase group by group, then the rest; "annual": the
        champions of the year, then the season table; "finals": the champion, the table's leader, the table."""
        kind = self.rank[0]
        out: list[str] = []
        if kind == "promo":
            _, (t, ko, auto) = self.rank
            table_order = self.order(t)
            w = self.stages[ko].winner
            free = [c for c in table_order if c not in getattr(self, "barred", ())]
            out = free[:auto] + ([w] if w else []) + table_order
        elif kind == "split":
            out = self.order(self.rank[1][-1]) + self.order(self.rank[1][0])
        elif kind == "annual":
            out = [w for _, _, w in reversed(self.titles()) if w] + self.annual()
        elif kind == "finals":
            _, (t, ko) = self.rank
            s = self.stages[ko]
            out = ([s.winner] if s.winner else []) + (s.ranking()[1:2] if s.winner else []) + self.order(t)
        elif kind == "esp3":                     # group winners, the promotion paths' winners, the groups
            tabs = self.stages[0].tables()
            out = [t[0].club for t in tabs if t] + [s.winner for s in self.stages[1:] if s.winner] + \
                self.stages[0].overall()
        elif kind == "groups":                   # the group winners, the play-offs' winners, then place by place
            out = [r.club for r in sorted((t[0] for t in self.stages[0].tables() if t), key=lambda r: (-r.pts, -r.gd, -r.gf, r.club))]
            out += [self.stages[j].winner for j in self.rank[1] if self.stages[j].winner] + self.stages[0].overall()
        elif kind == "pools":                    # Liga 3: the promotion phase, then the other groups place by place
            out = self.order(self.rank[1][0]) + RoundRobinStage.overall(self.stages[self.rank[1][1]])
        elif kind == "phases":                   # Série C: the final, the second phase, the first phase
            out = [c for j in reversed(self.rank[1]) for c in self.order(j)]
        out += list(self.clubs)
        return list(dict.fromkeys(c for c in out if c))

    def alive(self, club: str) -> bool:
        for s in self.stages:
            feed = getattr(s, "feed", None)
            drawn = bool(s.fixtures) or (isinstance(s, KnockoutStage) and bool(s.clubs))
            if not drawn:
                if feed is not None and self._ready(feed):
                    continue
                if club in self.clubs:
                    return True
                continue
            if isinstance(s, KnockoutStage):
                if club in s.clubs and s.winner is None and not any(club in r for r in s.eliminated):
                    return True
            elif any(not f.played and club in (f.home, f.away) for f in s.fixtures):
                return True
        return False


def zones_single(zones: list[list[str]], rng: random.Random) -> list[list[tuple[str, str]]]:
    """A single round robin inside each of two zones of the same odd size; the two idle clubs of each round
    meet across the zones (Argentina's interzonal match)."""
    a, b = list(zones[0]), list(zones[1])
    rng.shuffle(b)
    ra, rb = round_robin(a, 1), round_robin(b, 1)
    rng.shuffle(rb)
    rounds = []
    for k, (x, y) in enumerate(zip(ra, rb)):
        ia = [c for c in a if all(c not in p for p in x)]
        ib = [c for c in b if all(c not in p for p in y)]
        extra = [(ia[0], ib[0]) if k % 2 == 0 else (ib[0], ia[0])] if ia and ib else []
        rounds.append(x + y + extra)
    return rounds



class Barrage(Competition):
    """A two-legged play-off between divisions (Germany's Relegation, France's barrage, Portugal's play-off): the
    club just above the upper league's automatic relegation places against the lower league's club just below
    its automatic promotion places. Drawn by the game when both leagues have finished; the winner plays next
    season in the upper league. `lower_hosts_second`: the lower club plays the second leg at home (Germany)."""

    def __init__(self, cid, name, country, upper, lower, places, lower_hosts_second):
        ko = KnockoutStage("Play-off", 2, legs=2, final_legs=2)
        ko.round_labels = ["Play-off"]
        super().__init__(cid, name, country, [], [ko], "playoff")
        self.upper, self.lower, self.places = upper, lower, places
        self.lower_hosts_second = lower_hosts_second
        self.field: list[str] = []

    def assign_dates(self, dates):
        self.dates = [list(dates)]

    def start(self, upper_club: str, lower_club: str):
        self.field = [upper_club, lower_club]
        self.clubs = list(self.field)
        seeds = [lower_club, upper_club] if self.lower_hosts_second else [upper_club, lower_club]
        self.stages[0].draw(self.id, 0, self.dates[0], seeds)

    def after_matches(self):
        if self.clubs:
            self.stages[0].advance_if_ready()

    def finished(self) -> bool:
        return self.stages[0].complete() or getattr(self, "void", False)

    def champion(self):
        return None                          # not a title

    def ranking(self) -> list[str]:
        return self.stages[0].ranking() if self.stages[0].winner else list(self.clubs)

    def swap(self):
        """(upper league, lower league, club going down, club going up) when the lower club won."""
        w = self.stages[0].winner
        if not w or w == self.field[0]:
            return None
        return self.upper, self.lower, self.field[0], self.field[1]

    def alive(self, club: str) -> bool:
        if self.clubs:
            return club in self.clubs and not self.finished()
        return not getattr(self, "void", False) and club in getattr(self, "candidates", ())



def cross_schedule(groups: list[list[str]], rounds: Optional[int], rng: random.Random) -> list[list[tuple[str, str]]]:
    """Rounds in which every club meets clubs of the other groups only, never the same one twice (the 2026 state
    championships of São Paulo, Minas Gerais, Rio, Rio Grande do Sul, ...). rounds=None: every club of the other
    groups once. Home and away balanced (Euler circuits)."""
    clubs = [c for g in groups for c in g]
    pot = {c: i for i, g in enumerate(groups) for c in g}
    if rounds is None:
        rounds = len(clubs) - max(len(g) for g in groups)
    if len(groups) == 2 and len(groups[0]) == len(groups[1]) and rounds == len(groups[0]):
        a, b = list(groups[0]), list(groups[1])
        rng.shuffle(b)
        out = [[(a[i], b[(i + k) % len(b)]) for i in range(len(a))] for k in range(rounds)]
        rng.shuffle(out)
        return _balance_venues(out, pot, 1)
    same = {frozenset((x, y)) for g in groups for x in g for y in g if x != y}
    for _attempt in range(600):
        met = set(same)
        cnt = {c: [0] * len(groups) for c in clubs}
        out = []
        for _r in range(rounds):
            pairs = _swiss_round(clubs, met, cnt, pot, 99, rng)
            if pairs is None:
                break
            for x, y in pairs:
                met.add(frozenset((x, y)))
            out.append(pairs)
        if len(out) == rounds:
            return _balance_venues(out, pot, 1)
    raise RuntimeError("no cross-group schedule")


# ------------------------------------------------------------------------------------------------ national cups
def cup_plan(entries: list[int]) -> tuple[list[int], list[int], int]:
    """Ties of each round of a cup whose round r brings in entries[r] new clubs.

    need[r], the clubs that should be left after round r, comes back from the final: one club after it, and a round
    that should have 2*need[r] clubs (half of them knocked out) gets entries[r] of those from outside, so the round
    before must leave need[r-1] = 2*need[r] - entries[r]. Going forward, a round knocks out what it has above its
    need, never more than half its field (the rest get byes). Returns (ties, need, clubs left at the end): the
    plan works when one club is left."""
    R = len(entries)
    need = [0] * R
    need[-1] = 1
    for r in range(R - 2, -1, -1):
        need[r] = 2 * need[r + 1] - entries[r + 1]
    ties, field_ = [], 0
    for r, e in enumerate(entries):
        field_ += e
        t = max(0, min(field_ - need[r], field_ // 2))
        ties.append(t)
        field_ -= t
    return ties, need, field_


def normalise_cup(rounds: list[dict], entries: list[list[str]], rank) -> tuple:
    """Fit a cup's real rounds to the clubs the world has (no amateur rounds, smaller leagues).

    Too many clubs for the rounds: the weakest club (rank: lower is better) of the earliest later round with
    entrants starts a round earlier, or, with nobody entering later, a preliminary round is added. A round with no
    match (fewer clubs than the real cup has at that point) is dropped and its entrants join the next one; rounds
    fed by another stage (their entries hold placeholders starting with '?') are never moved."""
    rounds, entries = [dict(r) for r in rounds], [list(e) for e in entries]
    for _ in range(2000):
        ties, need, left = cup_plan([len(e) for e in entries])
        if left > 1:
            j = next((k for k in range(1, len(entries)) if any(not c.startswith("?") for c in entries[k])), None)
            if j is None:
                rounds.insert(0, dict(rounds[0], name="Preliminary round", neutral=False))
                entries.insert(0, [])
                j = 1
            weakest = max((c for c in entries[j] if not c.startswith("?")), key=rank)
            entries[j].remove(weakest)
            entries[0].append(weakest)
            continue
        drop = next((r for r in range(len(ties) - 1) if ties[r] == 0), None)
        if drop is None:
            return rounds, entries, ties, need
        entries[drop + 1] = entries[drop] + entries[drop + 1]
        del entries[drop], rounds[drop]
    raise RuntimeError("cup does not fit")


class CupStage(KnockoutStage):
    """A national cup's knockout rounds as its rulebook has them (fm/cups.py): clubs enter at different rounds;
    each round is drawn when the one before is over: an open draw, seeded pots (lower clubs against higher ones)
    or best against worst; single matches or two legs; extra time or straight to penalties; who hosts (as drawn,
    the club of the lower division, the better seed) and neutral grounds. With fewer clubs than the real cup has
    at a round (the world has no amateur clubs), the best placed clubs of that round get byes.

    rounds: [{"name", "legs", "et", "host", "draw", "neutral"}]; entries: the clubs entering at each round ('?k'
    placeholders for the clubs a group stage sends); tier: each club's division (1 = top flight); seed: each club's
    rank in its country (0 = best); ties, need: from normalise_cup."""

    def __init__(self, name: str, rounds: list[dict], entries: list[list[str]], tier: dict, seed: dict,
                 ties: list[int], need: list[int], key: str = ""):
        self.name = name
        self.rules = rounds
        self.entries = entries
        self.tier = tier
        self.seed = seed
        self.ties_per_round = ties
        self.need = need
        self.key = key
        self.n_rounds = len(rounds)
        self.legs_by_round = [r.get("legs", 1) for r in rounds]
        self.et_by_round = [bool(r.get("et")) for r in rounds]
        self.round_labels = [r["name"] for r in rounds]
        self.legs, self.final_legs = 1, self.legs_by_round[-1]
        self.prelim, self.bracket = 0, False
        self.n = sum(len(e) for e in entries)
        self.clubs: list[str] = []
        self.rounds: list[list[tuple[str, str]]] = []
        self.fixtures: list[Fixture] = []
        self.eliminated: list[list[str]] = []
        self.byes: list[list[str]] = []
        self.alive: list[str] = []
        self.wait: dict = {}                 # round -> clubs still to come from another stage
        self.winner: Optional[str] = None
        self._dates, self._comp, self._idx = [], "", 0

    def _rank(self, c: str):
        return (self.seed.get(c, 10 ** 6), c)

    def draw(self, comp: str, idx: int, dates: list[date], clubs: list[str]):
        """clubs: those a group stage sends (in place of the placeholders), best first."""
        self._comp, self._idx, self._dates = comp, idx, dates
        clubs = [c for c in clubs if not any(c in e for e in self.entries)]
        if getattr(self, "group_seed", False) and clubs:
            # seeded by the group stage: winners first, then runners-up, ... (ahead of the clubs entering now)
            top = min(self.seed.values(), default=0) - len(clubs) - 1
            for i, c in enumerate(clubs):
                self.seed[c] = top + i
        for e in self.entries:
            if any(c.startswith("?") for c in e):
                k = sum(1 for c in e if c.startswith("?"))
                e[:] = [c for c in e if not c.startswith("?")] + clubs[:k]
                clubs = clubs[k:]
        if clubs:                                     # more than planned: they start in the first round
            self.entries[0] += clubs
        self.clubs = sorted({c for e in self.entries for c in e}, key=self._rank)
        self._open(0)
        self.advance_if_ready()

    def add(self, r: int, clubs: list[str]):
        """Clubs from another stage join round r (the Russian Cup's Regions Path)."""
        self.entries[r] = [c for c in self.entries[r] if not c.startswith("?")] + list(clubs)
        self.clubs = sorted(set(self.clubs) | set(clubs), key=self._rank)
        self.wait.pop(r, None)
        self.advance_if_ready()

    def _host(self, rule: dict, a: str, b: str, rng: random.Random) -> tuple[str, str]:
        """(club hosting the single match or the second leg, the other one)."""
        h = rule.get("host", "draw")
        ta, tb = self.tier.get(a, 9), self.tier.get(b, 9)
        if h == "lower" and ta != tb:
            return (a, b) if ta > tb else (b, a)
        if h == "lower2" and abs(ta - tb) >= 2:            # two divisions apart or more (Coupe de France)
            return (a, b) if ta > tb else (b, a)
        if h == "amateur" and (ta >= 3) != (tb >= 3):      # a club of the third division or below (DFB-Pokal)
            return (a, b) if ta >= 3 else (b, a)
        if h == "higher":
            return (a, b) if self._rank(a) < self._rank(b) else (b, a)
        if h == "weaker":                                   # the lower-ranked club hosts (Copa do Brasil)
            return (a, b) if self._rank(a) > self._rank(b) else (b, a)
        return (a, b) if rng.random() < 0.5 else (b, a)

    def _open(self, r: int):
        """Draw round r among the clubs through and those entering now."""
        field_ = sorted(set(self.alive) | set(self.entries[r]), key=self._rank)
        rule = self.rules[r]
        t = max(0, min(len(field_) - self.need[r], len(field_) // 2))
        rng = random.Random(f"{self._comp}|{self.key}|{r}|{'|'.join(field_)}")
        nbye = len(field_) - 2 * t
        byes, pool = field_[:nbye], field_[nbye:]
        how = rule.get("draw", "open")
        if how == "fixed":                                  # in the order the clubs entered: 1st v last, ...
            e = [c for c in self.entries[r] if c in pool] + [c for c in pool if c not in self.entries[r]]
            pairs = [(e[i], e[-1 - i]) for i in range(t)]
        elif how == "seeded":
            pairs = [(pool[i], pool[-1 - i]) for i in range(t)]
        elif how == "pots":
            top, bottom = pool[:t], pool[t:]
            rng.shuffle(top)
            rng.shuffle(bottom)
            pairs = list(zip(bottom, top))
        else:
            rng.shuffle(pool)
            pairs = [(pool[2 * i], pool[2 * i + 1]) for i in range(t)]
        self.byes.append(byes)
        self._schedule(r, [self._host(rule, a, b, rng) for a, b in pairs])

    def advance_if_ready(self):
        while self.rounds and not self.winner:
            r = len(self.rounds) - 1
            if len(self.eliminated) <= r:
                winners = []
                for t in range(len(self.rounds[r])):
                    w = self.tie_winner(r, t)
                    if w is None:
                        return
                    winners.append(w)
                self.eliminated.append([c for tie in self.rounds[r] for c in tie if c not in winners])
                self.alive = winners + self.byes[r]
            if r == self.n_rounds - 1:
                if len(self.alive) == 1:
                    self.winner = self.alive[0]
                return
            if self.wait.get(r + 1):
                return
            self._open(r + 1)
            if self.rounds[r + 1]:
                return

    def is_neutral(self, f: Fixture) -> bool:
        return bool(self.rules[f.round].get("neutral")) and self.round_legs(f.round) == 1

    def ranking(self) -> list[str]:
        if not self.winner:
            return []
        out = [self.winner]
        for losers in reversed(self.eliminated):
            out += sorted(losers, key=self._rank)
        return out


class ShootoutGroups(RoundRobinStage):
    """Groups where every draw is followed by a penalty shoot-out whose winner takes a bonus point (2 points for
    the shoot-out's winner, 1 for its loser): the Scottish League Cup, the Russian Cup's RPL Path."""
    shootouts = True

    def tables(self) -> list[list[Row]]:
        out = []
        for g in self.groups:
            fx = [f for f in self.fixtures if f.home in g]
            rows = {r.club: r for r in table(g, fx)}
            for f in fx:
                if f.played and f.pens and f.home in rows and f.away in rows:
                    rows[f.home if f.pens[0] > f.pens[1] else f.away].bonus += 1
            out.append(sorted(rows.values(), key=lambda r: (-r.pts, -r.gd, -r.gf, -r.w, r.club)))
        return out


class CupCompetition(Competition):
    """A national cup: optionally a group stage, then a CupStage. `targets` are the days each match slot should
    fall on (fm/cups.py maps the real calendar onto the game's)."""

    def __init__(self, cid, name, country, clubs, stages, targets=None):
        super().__init__(cid, name, country, clubs, stages, "cup")
        self.targets = targets or []


class RussianCup(CupCompetition):
    """The Russian Cup as the RFU runs it since 2022-23, for the Premier League clubs the world has.

    RPL Path: four groups of four (double round robin; a draw goes to penalties, 2 points against 1); the top two
    go on to two-legged quarter-finals (group winners against runners-up, the runners-up at home first), semi-finals
    and a path final, a level tie going straight to penalties. Regions Path (one match, straight to penalties): the
    third-placed clubs and the RPL Path's quarter-final losers play its quarter-finals, the RPL Path's semi-final
    losers join in the second stage of its semi-finals. The two path winners meet in the final. The fourth-placed
    clubs are out. (The real Regions Path also has the lower divisions' clubs, from the 1/256 round.)"""

    def after_matches(self):
        grp, rpl, reg, fin = self.stages
        for s in (rpl, reg, fin):
            if s.clubs:
                s.advance_if_ready()
        if grp.complete() and not rpl.clubs:
            tabs = grp.tables()
            first = [t[0].club for t in tabs]
            second = [t[1].club for t in tabs if len(t) > 1]
            self.thirds = [t[2].club for t in tabs if len(t) > 2]
            rpl.seed = {c: i for i, c in enumerate(first + second)}
            rpl.draw(self.id, 1, self.dates[1], first + second)
        if rpl.clubs and len(rpl.eliminated) >= 1 and not reg.clubs:
            reg.draw(self.id, 2, self.dates[2], getattr(self, "thirds", []) + rpl.eliminated[0])
        if reg.clubs and len(rpl.eliminated) >= 2 and reg.wait.get(2):
            reg.add(2, rpl.eliminated[1])
        if rpl.winner and reg.winner and not fin.clubs:
            fin.draw(self.id, 3, self.dates[3], [rpl.winner, reg.winner])
