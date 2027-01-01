"""The user's live match as the 2D pitch shows it (web/static/match2d): every minute with all that happened in it.

The engine keeps what the report needs: goals, cards, changes, injuries, big chances missed. A picture of the match also
needs the small shots, who took each corner, who committed each foul, and in what order things happened. attach(m) makes a
live match (engine.Match, or a kind of it: u20.U20Match) write that down while it is played. It only listens: it draws no
random number and changes no decision, so the match is the same with or without it (tests/test_match2d.py).

    attach(m)               before the kick-off (server.py, /api/live/start)
    m.film                  one record per minute played, and one for what came between two minutes (a penalty taken when the
                            user had chosen its taker, a challenge answered, a substitution): see _close
    json(g, since)          what the page asks for: the records it has not seen yet

A record's "acts", in order, each with "t", "side" (0 home, 1 away) and mostly "p" (a player's id):
    shot       q (its xG), how: goal/saved/wide/blocked/post, or net (in the net, what it is worth follows); src: open/fk/
               corner/setpiece; assist; taker
               far: from outside the box (only when that counts double); src rebound: the keeper could only parry the last one
    (worth)    on a goal: it counts double
    og         p is the other side's player who scored it; how: goal/net
    count      a "net" that counts after all (assist, og);  nogoal  one that does not (why, by: var/ref/challenge)
    award      a penalty for side (var: from the monitor; quiet: after a challenge, nobody goes down again)
    pen        q, how: goal/saved/post/wide/over
    so         Freestyle's shootout, how: "way_end" (matchmodel.shootout_outcome)
    ask        kind: the match waits for the user, always the last act of its record
    corner     the taker;   foul  side commits it, card ""/yellow/blue/red/wait, var red_on/red_off, second: what a card
               for one more offence came from: true (a second yellow), "third" (a third), "yellow" (after a blue), "blue"
    back       p comes on: a blue card's ten minutes are over
    card       a card given later than its foul;   appeal  no penalty given;   var  what: pen_off
    challenge  side, kind, won
    injury     days;   sub  p comes on, out, fly (Freestyle: without stopping the match)
"""
from __future__ import annotations

import zlib

from . import engine as E

_KINDS: dict = {}


def attach(m):
    """From now on the match m is recorded (its class becomes a recording kind of itself)."""
    if not isinstance(m, Recording):
        cls = type(m)
        if cls not in _KINDS:
            _KINDS[cls] = type("Recorded" + cls.__name__, (Recording, cls), {"__module__": __name__})
        m.__class__ = _KINDS[cls]
        m._begin()
    return m


def _listens(name):
    """The match's method, with the engine's draws and choices of taker told to the recorder while it runs."""
    def method(self, *a, **k):
        run = getattr(super(Recording, self), name)
        if self._ears:
            return run(*a, **k)
        taker, weighted = E._taker, E._weighted

        def _taker(side, kind):
            p = taker(side, kind)
            self._took(side, kind, p)
            return p

        def _weighted(rng, items, weights):
            x = weighted(rng, items, weights)
            self._drew(items, x)
            return x

        self._ears, E._taker, E._weighted = True, _taker, _weighted
        try:
            return run(*a, **k)
        finally:
            self._ears, E._taker, E._weighted = False, taker, weighted
            self._hear()
    method.__name__ = name
    return method


def places(formation: str, roles: list) -> list:
    """Where each of these roles stands, [x, y] in percent of the pitch, attacking upwards (live.js slotPositions)."""
    parts = [int(x) for x in formation.split("-")]
    if len(roles) == 11 and roles[0] == "GK" and sum(parts) == 10:
        lines = parts
    else:                                   # a red card or a change of role: lines by role
        lines = [n for n in (sum(1 for r in roles if E.LINE.get(r) == ln) for ln in ("DF", "MF", "FW")) if n]
    out = [[50, 91]] if roles and roles[0] == "GK" else []
    for li, n in enumerate(lines):
        y = 50 if len(lines) == 1 else 73 - li * (58 / (len(lines) - 1))
        for i in range(n):
            out.append([round((i + 1) * 100 / (n + 1), 1), round(y - (3 if n >= 4 and i in (0, n - 1) else 0), 1)])
    return out + [[50, 50]] * (len(roles) - len(out))


class Recording:
    """Put before the match's own class: it hears each step and writes the film."""

    def _begin(self):
        self.film: list = []
        self._ears = False
        self._acts: list = []
        self._held: list = []           # scenes of the same minute that wait behind another of the user's decisions
        self._open = None               # the shot (penalty, own goal, ...) whose fate is being decided
        self._last = None               # (side, kind) of the last taker asked for in this minute
        self._miss = None               # how the last shot off target missed
        self._stamp = None              # the clock when the referee looked at it, before the half changed
        self._heard = len(self.events)
        self._was = [[p for p, _ in s.on] for s in self.sides]
        self.start = [self._on(0), self._on(1)]
        self._sent = [list(x) for x in self.start]
        self._play = self._styles()
        self.first_play = self._play
        self.first_tick = self.tick
        self.key = f"{id(self):x}-{zlib.crc32(f'{self.home}|{self.away}'.encode()):x}"

    # ------------------------------------------------------------------------------ what the engine tells
    def _add(self, t: str, side: int, p=None, **more) -> dict:
        a = {"t": t, "side": side, "p": p, **more}
        self._acts.append(a)
        return a

    def _took(self, side, kind, p):
        i = 0 if side is self.sides[0] else 1
        self._hear()
        self._last = (i, kind)
        if kind == "corner" and p is not None:
            self._add("corner", i, p.id)

    def _drew(self, items, x):
        if items == list(E.MISSES):
            self._miss = x
            return
        f = self._foul_act()
        if f is not None and f["p"] is None and items is self.sides[f["side"]].on:
            f["p"] = x[0].id

    def _foul_act(self, i=None, p=None):
        return next((a for a in reversed(self._acts) if a["t"] == "foul" and i in (None, a["side"])
                     and p in (None, a["p"])), None)

    def _hear(self):
        """The engine's events written since the last time, those that no method of ours tells better."""
        while self._heard < len(self.events):
            ev = self.events[self._heard]
            self._heard += 1
            i = 0 if ev[1] == self.home else 1
            kind = ev[2]
            if kind == "injury":
                p = next((p for p in self._was[i] if p.name == ev[3]), None)
                if p is not None:
                    self._add("injury", i, p.id, days=ev[4])
            elif kind == "sub":
                # the engine has made the change already: who is there now and was not, and the other way round
                now, was = [p for p, _ in self.sides[i].on], self._was[i]
                come = [p for p in now if p not in was]
                gone = [p for p in was if p not in now]
                inn = next((p for p in come if p.name == ev[3]), None)
                out = next((p for p in gone if p.name == ev[4]), None)
                if inn is not None and out is not None:
                    self._was[i] = [inn if p is out else p for p in was]
                    self._add("sub", i, inn.id, out=out.id, fly=bool(self.sides[i].rolling))
            elif kind == "challenge":
                if ev[4] == "red":
                    f = self._foul_act(i)
                    if f is not None:
                        f["card"] = "wait"                 # the red is shown first, the card that stays comes after
                self._add("challenge", i, kind=ev[4], won=ev[5] == "won")
            elif kind == "appeal":
                self._add("appeal", i)
            elif kind == "var":
                a = self._acts[-1] if self._acts else None
                if ev[4] == "pen_on" and a and a["t"] == "award":
                    a["var"] = True
                elif ev[4] in ("red_on", "red_off") and self._foul_act(i):
                    self._foul_act(i)["var"] = ev[4]
                elif ev[4] == "pen_off":
                    self._add("var", i, what="pen_off")

    # ------------------------------------------------------------------------------ the engine's own steps
    def _foul(self, i):
        self._hear()
        self._add("foul", i, card="", second=False)
        super()._foul(i)

    def _no_foul(self, i) -> bool:
        """The foul that gave a penalty is part of the penalty."""
        f = self._foul_act(i)
        if f is None or f["p"] is not None:
            return False
        self._acts = [a for a in self._acts if a is not f]
        return True

    def _award_pen(self, i):
        self._hear()
        self._no_foul(1 - i)
        self._add("award", i)
        super()._award_pen(i)

    def _take_pen(self, i):
        self._hear()
        if self._no_foul(1 - i):                           # an appeal upheld by a challenge
            self._add("award", i, quiet=True)
        super()._take_pen(i)

    def _ask(self, i, kind):
        self._hear()
        super()._ask(i, kind)
        self._add("ask", i, kind=kind)

    def _call(self, kind, loser, name, data):
        said = super()._call(kind, loser, name, data)
        self._hear()
        if said == "wait":
            if kind == "red" and self._foul_act(loser):
                self._foul_act(loser)["card"] = "wait"
            self._add("ask", loser, kind=kind)
        return said

    def _goal(self, i, scorer, tag="", assist=None, xg=None, how=None):
        self._hear()
        if tag == "OG":
            self._open = self._add("og", i, scorer.id, how="net")
        elif self._open is not None and assist is not None:
            self._open["assist"] = assist.id
        super()._goal(i, scorer, tag, assist, xg, how)
        if tag == "OG":
            self._open = None

    def _count_goal(self, i, scorer, tag="", assist=None, xg=None, how=None):
        self._hear()
        was = self.sides[i].goals
        super()._count_goal(i, scorer, tag, assist, xg, how)
        double = {"worth": self.sides[i].goals - was} if self.sides[i].goals - was > 1 else {}
        if self._open is not None and self._acts[-1] is self._open:
            self._open.update(how="goal", **double)
        else:                                              # in the net a while ago: a decision came between
            self._add("count", i, scorer.id, assist=assist.id if assist is not None else None, og=tag == "OG", **double)

    def _no_goal(self, i, scorer, why, by):
        self._hear()
        super()._no_goal(i, scorer, why, by)
        self._add("nogoal", i, scorer.id if scorer else None, why=why, by=by)

    def _shot(self, i, shooter, q, tag="", assist=None, far=False):
        self._hear()
        src = "fk" if tag == "FK" else "rebound" if tag == "RB" else {(i, "corner"): "corner", (i, "fk"): "setpiece"}.get(self._last, "open")
        last = self._acts[-1] if self._acts else None
        taker = last["p"] if src == "corner" and last and last["t"] == "corner" else None
        was = self.on_target[i]
        a = self._open = self._add("shot", i, shooter.id, q=round(q, 4), how="net", src=src, assist=None, taker=taker)
        if getattr(self, "rules", {}).get("double") in ("far", "both") and src == "open":
            a["far"] = far                                 # (where he shoots from matters)
        goal = super()._shot(i, shooter, q, tag, assist, *([far] if far else []))
        self._open = None
        if not goal:
            a["how"] = "saved" if self.on_target[i] > was else self._miss
        return goal

    def _penalty(self, i, taker):
        if taker is None:
            return super()._penalty(i, taker)
        self._hear()
        a = self._open = self._add("pen", i, taker.id, q=round(E.PEN_XG, 4), how="net")
        how = super()._penalty(i, taker)
        self._open = None
        a["how"] = how
        return how

    def _shootout(self, i, taker):
        if taker is None:
            return super()._shootout(i, taker)
        self._hear()
        was = self.xg_total[i]
        a = self._open = self._add("so", i, taker.id, how="net")
        how = super()._shootout(i, taker)
        self._open = None
        a.update(how=how, q=round(self.xg_total[i] - was, 4))
        return how

    def _card(self, i, p, card, second=False):
        f = self._foul_act(i, p.id)
        if f is not None and not f["card"]:
            f.update(card=card, second=second)
        else:
            self._add("card", i, p.id, card=card, second=second)

    def _send_off(self, i, p, why):
        self._hear()
        super()._send_off(i, p, why)
        self._was[i] = [q for q in self._was[i] if q is not p]
        self._card(i, p, "red", {"second yellow": True, "third yellow": "third", "yellow after a blue": "yellow", "blue after a yellow": "blue",
                                 "second blue": "blue"}.get(why, False))

    def _book(self, i, p):
        self._hear()
        super()._book(i, p)
        if any(q is p for q, _ in self.sides[i].on):       # (else it was a blue or a red card: told there)
            self._card(i, p, "yellow")

    def _sit_out(self, i, p, why):
        self._hear()
        super()._sit_out(i, p, why)
        self._was[i] = [q for q in self._was[i] if q is not p]
        self._card(i, p, "blue", why == "second yellow")

    def _back(self, i, pid, quiet=False):
        self._hear()
        n = len(self.sides[i].on)
        super()._back(i, pid, quiet)
        if len(self.sides[i].on) == n:                     # (nobody was left to come on for a player sent off)
            return
        p = self.sides[i].on[-1][0]
        self._was[i] = self._was[i] + [p]
        if not quiet:
            self._add("back", i, p.id)

    def _whistle(self):
        at = self.label, self.half, self.minute, self.extra
        super()._whistle()                                 # (what the whistle ended is told now: the second half may have
        self._stamp = *at, "FT" if self.finished else "HT" if self.at_ht else "ETB" if self.at_et_break else \
            "ETH" if self.half != at[1] else ""            #  begun when the record is closed)

    # ------------------------------------------------------------------------------ minutes, and what comes between
    take_penalty = _listens("take_penalty")
    answer_call = _listens("answer_call")
    sub = _listens("sub")
    _step = _listens("step")

    def _resting(self) -> bool:
        return self.tick == self.first_tick or self.at_ht or self.at_et_break

    def step(self):
        rest = []
        if self._stamp:                                    # (the decision that ended the half, not yet put on record)
            self.flush()
        if self._resting():                                # changes made at the break are in place when it is over
            rest, self._acts = self._acts, []
        else:
            self.flush()
        pre = [self._on(0), self._on(1)]
        tick, self._last = self.tick, None
        self._step()
        if self.tick > tick:
            self._close(pre=pre, rest=rest)
        else:                                              # (the match waits: nothing was played)
            self._acts = rest + self._acts

    def flush(self):
        """What happened since the last minute (the user's changes and decisions), as a record of its own."""
        if self._stamp or (self._acts and not self._resting()):       # (a stamp: the decision that ended the half)
            self._close(cont=True)

    def _on(self, i) -> list:
        """[id, role, x, y] of side i's players on the pitch, placed as the live screen draws them."""
        from .positions import slots_of
        s = self.sides[i]
        form, order = s.lineup.tactic.formation, {}
        for k, r in enumerate(slots_of(form)):
            order.setdefault(r, k)
        far = {"GK": 0, "DF": 1, "MF": 2, "FW": 3}
        on = sorted(s.on, key=lambda x: order.get(x[1], 20 + 10 * far[E.LINE[x[1]]]))
        at, own = places(form, [r for _, r in on]), getattr(s, "pos", None) or {}
        return [[p.id, r, *(own.get(p.id) or at[k])] for k, (p, r) in enumerate(on)]

    def _styles(self) -> list:
        return [{k: round(x.get(k, 0), 2) for k in ("line", "press", "build")} for x in self.par]

    def _group(self, at: int) -> int:
        """Where the scene that ends with the question at place `at` begins."""
        a, k = self._acts[at], at - 1
        first = {"pen": ("award",), "goal": ("shot", "og"), "nogoal": ("shot",), "nopen": ("appeal",),
                 "red": ("foul",), "so": ("foul", "award"), "tenth": ("foul",)}[a["kind"]]
        if a["kind"] == "pen" and k >= 0 and self._acts[k]["t"] == "challenge":
            k -= 1
        if k < 0 or self._acts[k]["t"] not in first:
            return at
        if self._acts[k].get("src") == "corner" and k and self._acts[k - 1]["t"] == "corner":
            k -= 1
        return k

    def _close(self, pre=None, rest=None, cont=False):
        """A record: the clock, what happened (in order) and how things stand after it."""
        # The engine plays the minute to its end and then waits for the user; on the pitch the scene he is asked about
        # comes last, and a second one waits until he has answered the first.
        waits = []
        while True:
            at = next((k for k, a in enumerate(self._acts) if a["t"] == "ask"), None)
            if at is None:
                break
            k = self._group(at)
            waits.append(self._acts[k:at + 1])
            self._acts = self._acts[:k] + self._acts[at + 1:]
        self._held = sorted(waits + self._held, key=lambda x: x[-1]["kind"] not in ("pen", "so"))     # as he is asked
        if self._held and (self.pending_pen or self.pending_call):
            self._acts += self._held.pop(0)
        elif self._held:                                   # (nothing to ask any more)
            self._acts += [a for x in self._held for a in x if a["t"] != "ask"]
            self._held = []
        label, half, minute, extra, end = self._stamp or (self.label, self.half, self.minute, self.extra, "")
        now = [self._on(0), self._on(1)]
        r = {"label": label, "half": half, "minute": minute, "extra": extra, "poss": round(self.poss, 4),
             "acts": self._acts, "on": now, "end": end, "score": [s.goals for s in self.sides], "shots": list(self.shots),
             "on_target": list(self.on_target), "fouls": list(self.fouls), "corners": list(self.corners),
             "xg": [round(x, 4) for x in self.xg_total]}
        if cont:
            r["cont"] = True
        if rest:
            r["rest"] = rest
        if pre is not None and pre != self._sent:
            r["pre"] = pre
        if self._styles() != self._play:
            self._play = r["play"] = self._styles()
        self._sent, self._acts, self._stamp = now, [], None
        self._was = [[p for p, _ in s.on] for s in self.sides]
        self.film.append(r)


# ---------------------------------------------------------------------------------- what the page gets
def _players(s) -> list:
    from .positions import detail
    from .web.live import short
    seen, out = set(), []
    for p in [q for q, _ in s.lineup.starters] + [q for q, _ in s.on] + list(s.lineup.bench):
        if p.id not in seen:
            seen.add(p.id)
            out.append({"id": p.id, "name": p.name, "short": short(p.name), "num": p.number, "gk": detail(p) == "GK",
                        "pace": round(p.attrs.get("pace", 60))})
    return out


def of(g):
    """The user's live match, recorded from now on if it was not yet (None: no live match)."""
    lv = getattr(g, "live", None)
    return attach(lv["games"][lv["user"]]["m"]) if lv else None


def json(g, key: str = "", since: int = 0) -> dict:
    """The user's live match for the pitch: the records from number `since` on, and with the first ones who plays."""
    m = of(g)
    if m is None:
        return {"live": False}
    m.flush()
    if key != m.key:
        since = 0
    out = {"live": True, "key": m.key, "film": m.film[since:]}
    if not since:
        out.update(seed=zlib.crc32(f"{m.home}|{m.away}|{g.date}".encode()), players=[_players(s) for s in m.sides],
                   start=m.start, play=m.first_play,
                   rules={"offside": getattr(m, "offside", True), "hold": getattr(m, "rules", {}).get("keeper", "usual") == "usual",
                          "stops": getattr(m, "pace", 1.0) != 1.0})
    return out
