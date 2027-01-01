"""The career: a Game holds the world state and advances it day by day through calendar-year seasons."""
from __future__ import annotations

import copy

import gzip
import pickle
import random
import traceback
from datetime import date, timedelta
from typing import Optional

from . import academy, commercial, scouting, confidence, exposure, finance, intl, jobs, matchmodel, stadium, structure, training, transfers
from . import cupgoals, development, economy, energy, morale, sharpness, spacing
from . import cups, gcpause, messages, natjob, prizes, renewals, reserves, u20
try:                                       # the living history (fm/history.py, another session's module)
    from . import history
except ImportError:
    history = None
from .competition import Barrage, Competition, Fixture, KnockoutStage, RoundRobinStage
from .engine import Lineup, Match, arrange, pick_lineup, roles_of, shootout, simulate
from .model import Tactic
from .styles import STYLES
from .world import World, seeded

FIRST_YEAR = 2027
DEFAULT_FAMILIARITY = 0.8      # AI clubs, and any club with its long-standing style


ARCHIVE_EVENTS = ("goal", "yellow", "blue", "red", "injury", "pens", "nogoal")


def base_id(key: str) -> str:
    """The competition of a title key: "MEX-1#clausura" -> "MEX-1" (leagues with more than one title a year)."""
    return key.split("#")[0]


def all_titles(comps: dict) -> list[tuple]:
    """(key, name, winner) of every title decided this season; a league of two tournaments has two."""
    out = []
    for cid, comp in comps.items():
        if hasattr(comp, "titles"):
            out += [t for t in comp.titles() if t[2]]
        elif comp.champion():
            out.append((cid, comp.name, comp.champion()))
    return out


class Game:
    def __init__(self, world: World, user_club: Optional[str] = None, seed: int = 0, year: int = FIRST_YEAR):
        self.w = world
        # Browser saves always originate from the current, already de-duplicated world.
        self.duplicates_retired = True
        self.reserve_twins_retired = reserves.VERSION
        self.rng = random.Random(seed)
        self.year = year
        self.user = user_club
        self.youth_fee_refunded = True                 # academy signings were already free (fm/scouting.py)
        self.youth_fee_refunded2 = True
        self.tactics: dict[str, Tactic] = {}
        from . import editor
        if not getattr(world, "women", False) and not editor.EDITS.exists():
            import json
            with open('/br/tactics.json') as f:
                self.tactics = {k:Tactic(*v) for k,v in json.load(f).items()}
        self.user_starters: list[str] = []             # player ids the user fixed in the eleven (optional)
        self.members = {cid: list(v) for cid, v in world.members.items()}
        self.prev_rankings: dict[str, list[str]] = {}  # final rankings of the season just finished
        self.archive = {}
        self.history: list[dict] = []
        self.news: list[str] = []
        self.comps: dict[str, Competition] = {}
        self.friendlies: list[Fixture] = []
        self.offers: dict = {}                         # user's open commercial offers: slot -> [Contract]
        self.offer_asks = 0                            # times the user asked for new offers this season
        self.user_lineup: Optional[dict] = None        # {"slots": [11 player ids or None], "bench": [ids]}
        self.fixed_lineup: Optional[dict] = None       # the permanent line-up (slots, bench, pos, slot_roles, formation)
        self.live: Optional[dict] = None               # the matchday being played live (live_start)
        self.levels: dict = {}
        self.history_value: dict = {}
        self.live_history: dict = {}
        self.market = commercial.Market()
        self._uid = 0
        self.date = date(year, 1, 1)
        self.pending_sack = False
        self.prizes_v = 1                             # prize money by round from the start (fm/prizes.py)
        self.levels_v = 1                             # the players at their starting level (fm/levels.py)
        self.br_rescaled = True                        # the world was built with fm/rescale.py
        self.deals_boosted = True                      # and deals are priced with the small-club boost
        self.spots_version = commercial.SPOTS_VERSION  # AI clubs sell the spots they want from the start
        from . import statefix
        self.state_fix_version = statefix.VERSION      # state divisions already corrected in world.load
        intl.ensure(self)
        from . import eurosplit
        eurosplit.ensure(self)                         # Europe plays August-May from next year
        self.start_season(first=True)
        jobs.career(self)
        jobs.market(self)
        jobs.seed(self)
        transfers.ensure(self)
        academy.ensure(self)
        u20.ensure(self)
        economy.migrate(self)

    def uid(self) -> str:
        self._uid += 1
        return f"k{self._uid}"

    # ------------------------------------------------------------------ season set-up
    def start_season(self, first: bool = False):
        for _ in self.start_season_steps(first):
            pass

    def start_season_steps(self, first=False):
        yield "Drawing international tournaments"
        self.friendlies = []
        self.date = date(self.year, 1, 1)
        intl.season_start(self)            # this year's national tournaments first: club dates avoid their breaks
        yield "Scheduling league and cup fixtures"
        self.build_comps()
        if first:
            from . import numbers
            numbers.ensure(self)               # a shirt number for everybody (fm/numbers.py)
            exposure.initialise(self)
            from . import fans
            fans.ensure(self)                  # every club's fan base (fm/fans.py)
            from . import women
            if women.women(self):
                women.calibrate(self)          # the crowds of the women's leagues
            for c in self.w.clubs.values():
                c.familiarity.setdefault(self.tactic(c.id).style, DEFAULT_FAMILIARITY)
        else:
            exposure.open_season(self)
        yield "Renewing sponsorships"
        # commercial deals: every club starts with its real kit maker and sponsors; AI clubs fill the other free
        # slots; the user gets offers for the free slots. Partners whose deal just ended may want another one
        # (fm/renewals.py)
        if first:
            for c in self.w.clubs.values():
                commercial.real_deals(self.market, c, self.year, self.division_factor(c.id), self.rng, self.uid)
        self.offer_asks = 0
        again = {} if first else renewals.decide(self)
        for c in self.w.clubs.values():
            if c.id != self.user:
                back, gone = again.get(c.id, ({}, ()))
                commercial.ai_fill(self.market, c, self.year, self.division_factor(c.id), self.rng, self.uid,
                                   finance.wage_bill(self, c.id), back=back, gone=gone)
        self.refresh_offers()
        if self.user and not first:
            renewals.tell(self)
        yield "Setting budgets and building youth leagues"
        finance.season_start(self)
        from . import startmode
        startmode.season_start(self)        # a takeover's second payment (fm/startmode.py)
        confidence.season_start(self)
        from . import life
        life.season_start(self)
        if getattr(self, "u20", None) is not None:
            u20.build(self)                # the U20 competitions mirror the season just drawn
        self.news.append(f"Season {self.year} begins.")
        from . import entries
        entries.announce(self)              # the optional cups the club is in, for the manager to choose

    def build_comps(self):
        """Draw this season's club competitions and give them dates (outside the international breaks). Once
        Europe plays August-May (fm/eurosplit.py), its competitions are drawn on 1 July instead, and those under way
        carry over New Year."""
        from . import entries
        from . import eurosplit
        from . import extras
        from . import leaguemodes
        entries.reset(self)                     # who plays the optional cups is decided anew each season (fm/entries.py)
        extras.open_season(self)                # a Confederations Cup in June: the clubs' dates keep off it
        carry = {cid: c for cid, c in getattr(self, "comps", {}).items() if eurosplit.carried(c)}
        split = eurosplit.active(self)
        self.comps = {}
        state_of = {c.id: c.state for c in self.w.clubs.values()}
        playoffs = leaguemodes.on(self.w, "playoffs")
        for cid, clubs in self.members.items():
            if split and eurosplit.euro_league(self, cid):
                continue
            info = self.w.comps[cid]
            playable = [c for c in clubs if c in self.w.clubs]
            self.comps[cid] = structure.build(cid, info.name, info.country, seeded(self.w, playable), info.kind,
                                              self.rng, state_of, name_of=self._club_name, playoffs=playoffs)
        self._add_continental()
        national = cups.build_all(self)          # after the continental cups: clubs in them enter later rounds
        self.comps.update(intl.club_cups(self))
        if split:
            for k in [k for k in list(self.comps) + list(national) if eurosplit.is_euro(self, k)]:
                self.comps.pop(k, None)
                national.pop(k, None)
        for cid, comp in self.comps.items():
            window = intl.club_window(cid, self) or structure.window_for(cid, comp.kind)
            skip = intl.club_exclude(self, cid, comp.kind, intl.comp_conf(self, cid, comp))
            comp.assign_dates(structure.split_dates(self.year, cid, comp.slots(), window, skip, intl.CLUB_BREAK))
        for cid, comp in national.items():
            cups.assign(self, comp, intl.club_exclude(self, cid, "cup", intl.comp_conf(self, cid, comp)))
            self.comps[cid] = comp
        self.comps.update(carry)
        extras.season_start(self)               # the optional tournaments the manager chose (fm/extras.py)
        from . import regional
        regional.build(self)                    # after them: no club with an international competition plays a regional cup
        entries.settle(self)                    # the clubs with too crowded a season stay out, or send another side
        self.add_barrages()
        spacing.resolve(self, news=False)

    def add_barrages(self):
        """The play-offs between divisions (structure.BARRAGES), dated in early December; drawn later. (Europe's,
        once it plays August-May, are drawn with its season in July: fm/eurosplit.py.)"""
        from . import eurosplit, leaguemodes
        if leaguemodes.on(self.w, "playoffs"):
            return                              # the play-offs of each league decide everything
        rules = {(u, l): n for u, l, n in structure.promotion_rules(set(self.comps))}
        for upper, (name, lower, lower_home) in structure.BARRAGES.items():
            key = "PO-" + upper
            if key in self.comps or (upper, lower) not in rules or upper not in self.comps or lower not in self.comps:
                continue
            if eurosplit.carried(self.comps[upper]) or (eurosplit.active(self) and eurosplit.is_euro(self, key)):
                continue
            b = Barrage(key, name, self.comps[upper].country, upper, lower, rules[upper, lower], lower_home)
            b.candidates = list(self.comps[upper].clubs) + list(self.comps[lower].clubs)
            skip = intl.club_exclude(self, upper, "league", intl.comp_conf(self, upper, self.comps[upper]))
            b.assign_dates(structure.pick_dates(self.year, 2, structure.BARRAGE_WINDOW, skip))
            self.comps[key] = b

    def draw_barrages(self):
        for comp in self.comps.values():
            if not isinstance(comp, Barrage) or comp.clubs or getattr(comp, "void", False):
                continue
            up, low = self.comps.get(comp.upper), self.comps.get(comp.lower)
            if not (up and low and up.finished() and low.finished()):
                continue
            n = comp.places
            ru = [c for c in up.ranking() if c in up.clubs]
            rl = [c for c in low.ranking() if c in low.clubs]
            if reserves.top_flight(self.w, comp.upper):    # reserve sides leave the top flight, never enter it
                ru = [c for c in ru if not reserves.is_reserve(self.w, c)]
                rl = [c for c in rl if not reserves.is_reserve(self.w, c)]
            if len(ru) <= n or len(rl) <= n:
                comp.void = True
                continue
            comp.start(ru[-(n + 1)], rl[n])
            self.news.append(f"{comp.name}: {self.w.clubs[ru[-(n + 1)]].name} v {self.w.clubs[rl[n]].name}.")

    def _club_name(self, cid: str) -> str:
        c = self.w.clubs.get(cid)
        return c.name if c else ""

    def reformat_unplayed(self):
        """A competition whose format changed in structure.build since this season was drawn is drawn again, with
        the same clubs, as long as none of its matches has been played (older saves)."""
        from . import leaguemodes
        if leaguemodes.on(self.w, "playoffs"):
            return
        for cid in list(getattr(self, "comps", {})):
            comp = self.comps[cid]
            if cid not in structure.ZONES_FINAL_REDUCIDO or type(comp).__name__ == "ZonesFinalReducido":
                continue
            if comp.kind != "league" or any(f.played for f in comp.fixtures):
                continue
            new = structure.build(cid, comp.name, comp.country, list(comp.clubs), comp.kind, self.rng)
            window = intl.club_window(cid) or structure.window_for(cid, new.kind)
            skip = intl.club_exclude(self, cid, new.kind, intl.comp_conf(self, cid, new))
            new.assign_dates(structure.pick_dates(self.year, sum(new.slots()), window, skip))
            self.comps[cid] = new

    def reformat_conferences(self):
        """A league that structure.CONFERENCES now plays in conferences (MLS) but whose season was drawn as one
        round robin (older saves): the results so far stand, the old matches still to play are dropped, and the
        season is completed in conferences to its real length (34 games), then the play-offs."""
        from .competition import ConferencePlayoffs, ConferenceSeason, ConferencesPlayoffs, \
            complete_conference_season
        for cid, spec in structure.CONFERENCES.items():
            if "cross" not in spec:            # USL Championship: its new format starts with the next season
                continue
            comp = getattr(self, "comps", {}).get(cid)
            if comp is None or isinstance(comp, ConferencesPlayoffs) or comp.kind != "league" or \
                    len(comp.stages) != 1 or not isinstance(comp.stages[0], RoundRobinStage):
                continue
            window = intl.club_window(cid) or structure.window_for(cid, comp.kind)
            skip = intl.club_exclude(self, cid, comp.kind, intl.comp_conf(self, cid, comp))
            played = [f for f in comp.fixtures if f.played]
            try:
                if not played:
                    new = structure.build(cid, comp.name, comp.country, list(comp.clubs), comp.kind, self.rng,
                                          name_of=self._club_name)
                    new.assign_dates(structure.pick_dates(self.year, sum(new.slots()), window, skip))
                    self.comps[cid] = new
                    continue
                confs = structure.conference_split(cid, list(comp.clubs), self._club_name)
                n = max(len(c) for c in confs)
                target = 2 * (n - 1) + spec["cross"]
                rest = complete_conference_season(confs, played, target, 99, self.rng)
            except (ValueError, RuntimeError):
                continue
            todo = sorted(f.date for f in comp.fixtures if not f.played)
            start = todo[0] if todo else self.date
            po = ConferencePlayoffs("MLS Cup Playoffs")
            (sm, sd), end, pri, sec = (window[0], window[1], window[2], window[3])
            days = structure.pick_dates(self.year, len(rest) + po.slots(),
                                        ((start.month, start.day), end, pri, sec), skip)
            season = ConferenceSeason("Regular season", confs, [], spec["playoffs"])
            season.group_names = list(spec["names"])
            season.wildcard = 7
            base = 1 + max(f.round for f in played)
            season.fixtures = [f for f in played]
            for k, pairs in enumerate(rest):
                for h, a in pairs:
                    season.fixtures.append(Fixture(cid, 0, base + k, h, a, days[k]))
            past = sorted({f.date for f in played})
            season._rounds = [[[]] * (base + len(rest))]
            new = ConferencesPlayoffs(cid, comp.name, comp.country, list(comp.clubs), [season, po], "league")
            new.dates = [past + days[:len(rest)], days[len(rest):]]
            self.comps[cid] = new
            self.news.append(f"{comp.name} now plays in two conferences: {len(rest)} more rounds to 34 games, "
                             f"then the play-offs.")

    def division_factor(self, club_id: str) -> float:
        """commercial.DIVISION of the club's league; worked out once a day."""
        known = self.__dict__.get("_mgr_division")
        if known is None or known[0] != self.date or known[1] != len(self.comps):
            known = self._mgr_division = (self.date, len(self.comps), {})
        if club_id not in known[2]:
            known[2][club_id] = self._division_factor(club_id)
        return known[2][club_id]

    def _division_factor(self, club_id: str) -> float:
        best = None
        for cid, comp in self.comps.items():
            if club_id not in comp.clubs or comp.kind not in ("league", "pool"):
                continue
            info = self.w.comps.get(cid)
            tier = 1 if comp.kind == "pool" else ({"BRA-A": 1, "BRA-B": 2, "BRA-C": 3, "BRA-D": 4, "BRA-E": 5}.get(cid)
                                                 or (info.tier if info and info.tier else 1))
            best = tier if best is None else min(best, tier)
        return commercial.DIVISION.get(best, 0.3) if best else commercial.STATE_ONLY

    def refresh_offers(self, ask: bool = False):
        """New offers for the user's free slots. ask=True: the user asked for new ones, which makes every
        further round weaker this season (commercial.ask_factor)."""
        if self.user:
            if ask:
                self.offer_asks = getattr(self, "offer_asks", 0) + 1
            c = self.w.clubs[self.user]
            self.offers = commercial.offers_for(self.market, c, self.year, self.division_factor(c.id), self.rng,
                                                asks=getattr(self, "offer_asks", 0), extras=True, gone=renewals.busy(self))
            renewals.with_renewals(self, self.offers)
            self.offers_sector = None

    def search_offers(self, sector: str):
        """The user looks for sponsors in one sector: every free sponsor spot gets offers from it (kit offers stay).
        Each sector tires on its own within a season (commercial.sector_offers)."""
        c = self.w.clubs[self.user]
        rec = getattr(self, "sector_asks", None)
        if not rec or rec.get("year") != self.year or rec.get("club") != self.user:
            rec = self.sector_asks = {"year": self.year, "club": self.user, "n": {}}
        asks = rec["n"].get(sector, 0)
        rec["n"][sector] = asks + 1
        fresh = commercial.sector_offers(self.market, c, sector, self.year, self.division_factor(c.id), self.rng,
                                         asks=asks, gone=renewals.busy(self))
        self.offers = {**({"kit": self.offers["kit"]} if "kit" in self.offers else {}), **fresh}
        renewals.with_renewals(self, self.offers)
        self.offers_sector = sector

    def ranking(self, cid: str) -> list[str]:
        """Last season's final ranking, or seeding by strength in the first season."""
        if cid in self.prev_rankings:
            prev = self.prev_rankings[cid]
            if len(prev) * 2 < len(self.members.get(cid, [])):
                # a league that was a pool of a few top clubs last season (fm/newleagues.py): the others follow by
                # strength (in an ordinary league the promoted clubs are not appended here, as before)
                return prev + seeded(self.w, [c for c in self.members[cid] if c not in prev])
            return prev
        return seeded(self.w, self.members.get(cid, []))

    def _cup_place(self, slot, taken) -> list[str]:
        """A national cup's continental place: ("CUP:id", 1, fallback) for the winner, ("CUP2:id", ...) for the
        runner-up. When that club is already in (by its league or a bigger cup), the place passes to the
        runner-up (fallback "RU") or to the next club of the fallback league's table."""
        source = slot[0]
        cup = source.split(":", 1)[1]
        ranking = [c for c in self.prev_rankings.get(cup, []) if c in self.w.clubs]
        if not ranking:
            return []
        first = ranking[1:2] if source.startswith("CUP2:") else ranking[:1]
        fallback = slot[2] if len(slot) > 2 else None
        if fallback == "RU":
            rest = ranking[2:3] if source.startswith("CUP2:") else ranking[1:2]
        elif fallback:
            rest = self.ranking(fallback)
        else:
            rest = []
        return first + [c for c in rest if c not in first]

    def _add_continental(self, region: Optional[str] = None):
        """The continental cups (region: only that confederation's; none of UEFA's once Europe plays August-May,
        unless asked for: fm/eurosplit.py draws them in July)."""
        from . import eurosplit
        taken: set[str] = set()
        default = structure.CONTINENTAL_FORMAT["groups"] * structure.CONTINENTAL_FORMAT["group_size"]
        for cup_id, spec in structure.continental(self).items():
            if region is not None and spec["region"] != region:
                continue
            if region is None and spec["region"] == "UEFA" and eurosplit.active(self):
                continue
            size = spec.get("size", default)
            clubs: list[str] = []
            for slot in spec["slots"]:
                source, n = slot[0], slot[1]
                order = self.ranking(source) if not source.startswith("CUP") else self._cup_place(slot, taken)
                k = 0
                for c in order:
                    if k >= n:
                        break
                    if c in taken or c not in self.w.clubs:
                        continue
                    clubs.append(c)
                    taken.add(c)
                    k += 1
            for slot in spec["slots"]:                 # top up (e.g. no cup winner known in season one)
                source = slot[0]
                if len(clubs) >= size:
                    break
                if source.startswith("CUP"):
                    continue
                for c in self.ranking(source):
                    if len(clubs) >= size:
                        break
                    if c not in taken and c in self.w.clubs:
                        clubs.append(c)
                        taken.add(c)
            self.comps[cup_id] = structure.build(cup_id, spec["name"], spec["region"],
                                                 seeded(self.w, clubs[:size]), "continental", self.rng,
                                                 country_of={c: self.w.clubs[c].country for c in clubs})

    # ------------------------------------------------------------------ friendlies
    def schedule_friendly(self, opponent: str, day: date, home: bool = True) -> str:
        if day <= self.date:
            return "Pick a date after today."
        busy = {f.date for f in self.user_fixtures()} | {f.date for f in self.friendlies if not f.played}
        if any(abs((day - d).days) < 2 for d in busy):
            return "Too close to another match of yours."
        h, a = (self.user, opponent) if home else (opponent, self.user)
        self.friendlies.append(Fixture("FRIENDLY", 0, 0, h, a, day))
        return f"Friendly booked: {self.w.clubs[h].name} v {self.w.clubs[a].name} on {day}."

    # ------------------------------------------------------------------ day loop
    def user_fixtures(self) -> list[Fixture]:
        fx = [f for comp in self.comps.values() for f in comp.fixtures if self.user in (f.home, f.away)]
        fx += [f for f in self.friendlies if self.user in (f.home, f.away)]
        return sorted(fx, key=lambda f: (f.date, f.comp))

    def next_user_fixture(self) -> Optional[Fixture]:
        if getattr(self, "replay", None):
            from . import replay
            return replay.next_fixture(self)
        # this year's: a European club's January matches wait for the new year (fm/eurosplit.py)
        club = next((f for f in self.user_fixtures() if not f.played and f.date >= self.date
                     and f.date.year <= self.year), None)
        young = u20.next_fixture(self)          # the U20 side's, when the user manages its matches himself
        if young is not None and (club is None or young.date < club.date):
            club = young
        nat = self.next_national_fixture()
        if nat is not None and (club is None or nat.date < club.date):
            return nat                      # on a day with both, the club match comes first, then the national one
        return club

    def next_national_fixture(self) -> Optional[Fixture]:
        """The next match of the national team the user coaches (fm/natjob.py), once it is drawn."""
        team = (getattr(self, "natjob", None) or {}).get("team")
        if not team:                        # (a national coach without a club plays his matches too)
            return None
        fx = [f for t in getattr(self, "intl", {}).values() if not t.done and team in t.comp.clubs
              for f in t.comp.fixtures if team in (f.home, f.away) and not f.played and f.date >= self.date]
        return min(fx, key=lambda f: f.date, default=None)

    def my_teams(self) -> set:
        """The teams the user manages: his club and his national team."""
        return {x for x in (self.user, (getattr(self, "natjob", None) or {}).get("team")) if x}

    def user_side(self, f) -> Optional[int]:
        mine = self.my_teams()
        return 0 if f.home in mine else 1 if f.away in mine else None

    def season_over(self) -> bool:
        # Europe's August-May competitions carry over New Year, once their matches of this year are played
        from . import eurosplit
        return all(c.finished() if not eurosplit.carried(c) else
                   all(f.played or f.date.year > self.year for f in c.fixtures) for c in self.comps.values()) or \
            self.date >= date(self.year, 12, 31)

    @gcpause.paused()                      # (a day of matches makes a million small objects)
    def advance_day(self) -> list[Fixture]:
        """Play everything scheduled for self.date, then move to the next day. Returns the matches played."""
        if self.date.weekday() == 0 and getattr(self, "weekly_done", None) != self.date:
            self._weekly()
            self.weekly_done = self.date
        played = []
        for cid, comp in self.comps.items():
            if cid == "REPLAY":                     # a replay never plays itself (fm/replay.py)
                continue
            played.extend(self._play_today(comp))
        self.draw_barrages()
        for f in self.friendlies:
            if f.date == self.date and not f.played:
                self.play_friendly(f)
                played.append(f)
        u20.play_day(self)                 # U20 matches, after the first teams'
        spacing.after_day(self)
        cupgoals.daily(self)
        prizes.sweep(self)                 # prize money for rounds reached and leagues finished (fm/prizes.py)
        self._daily()
        self.date += timedelta(1)
        return played

    def _play_today(self, comp):
        played = []
        while todo := comp.on(self.date):
            for f in todo:
                self.play(comp, f)
            played.extend(todo)
            comp.after_matches()
            if comp.id != "X-INICIO":
                break
        return played

    def advance_to_next_user_match(self) -> Optional[Fixture]:
        if getattr(self, "replay", None):
            from . import replay
            return replay.quick(self)
        target = self.next_user_fixture()
        if target is None:
            return None
        if self.same_day_others(target):     # two of the user's matches today: this one alone, then the next
            while self.date < target.date:
                self.advance_day()
            comp = self.comps.get(target.comp)
            if comp is not None and not target.played:
                self.play(comp, target)
                comp.after_matches()
            return target
        while self.date <= target.date and not target.played:
            self.advance_day()
        return target

    def same_day_others(self, target) -> list:
        """The user's other club matches on target's day, still to play (optional cups may clash with the rest):
        each is set up and played on its own, after this one, so that the manager picks a side for each."""
        if target is None or not self.user or self.user not in (target.home, target.away) or \
                target.comp not in self.comps:
            return []
        return [f for f in self.user_fixtures() if f is not target and f.date == target.date and not f.played
                and f.comp in self.comps and f.comp != "FRIENDLY"]

    def finish_season(self):
        """Play out the rest of the season's calendar (call end_season() afterwards to roll over)."""
        while not self.season_over():
            self.advance_day()

    def _daily(self):
        from .world import strength as _strength
        for c in self.w.clubs.values():            # strength follows the squads (transfers, loans, ratings) day by day
            if c.player_ids:
                c.reputation = _strength(self.w, c.id)
        if not getattr(self, "replay", None):
            jobs.bank_titles(self)             # titles decided today go to the manager in charge today
            from . import awards
            awards.daily(self)                 # the prizes of what ended today, and of the year (fm/awards.py)
        intl.daily(self)                   # national teams' matches, call-ups, the Intercontinental Cup draw
        from . import extras
        extras.daily(self)                 # the State Champions Trophy's draw in April (fm/extras.py)
        from . import regional
        regional.final(self)               # the Copa Verde, when its two finalists are known (fm/regional.py)
        rec = {c.id: training.recovery_mult(c.training) for c in self.w.clubs.values()}   # light/hard, Recovery focus
        from . import staff
        if self.user in rec:
            rec[self.user] *= 1 + .04 * staff.edge(self, "fitness")
        lvl = {c.id: sharpness.training_level(c.training) for c in self.w.clubs.values()}
        neutral, drift = sharpness.NEUTRAL, sharpness.DRIFT
        for p in self.w.players.values():
            if p.energy < 100.0:
                energy.recover_day(p, rec.get(p.club_id, 1.0))
            if p.injured_days:
                sharpness.day(p, 0.0)      # (towards the injured level)
                p.injured_days -= 1
            else:                          # sharpness.day, written out: every player of the world, every day
                s = getattr(p, "sharpness", neutral)
                p.sharpness = s + drift * (lvl.get(p.club_id, 50.0) - s)
        from . import eurosplit
        if (self.date.month, self.date.day) == eurosplit.CLOSE_DAY and eurosplit.active(self) and \
                not getattr(self, "replay", None) and getattr(self, "euro_drawn", None) != self.year:
            self.euro_drawn = self.year
            eurosplit.midyear(self)            # Europe: last season closes, the August-May one is drawn
        from . import life
        if self.date.day == 1:
            development.monthly(self)
            academy.monthly(self)
            life.mark(self)                     # (the club's accounts: fm/budgets.py)
            finance.monthly(self)
            life.mark(self, "wages")
            economy.refresh_values(self)
            before = {c.id: c.money for c in self.w.clubs.values()}
            for c in self.w.clubs.values():
                commercial.monthly_income(c)
            life.mark(self, "sponsors")
            from . import merch
            merch.monthly(self)                 # replica shirt sales (fm/merch.py)
            life.mark(self, "shirts")
            for c in self.w.clubs.values():
                c.money -= economy.operating_cost(c, c.money - before[c.id])
            life.mark(self, "overhead")
            confidence.monthly(self)
        stadium.daily(self)
        jobs.daily(self)
        natjob.daily(self)                  # the national team job (fm/natjob.py)
        transfers.daily(self)
        from . import aimarket
        aimarket.daily(self)                # AI clubs trade among themselves in the windows (fm/aimarket.py)
        scouting.daily(self)
        u20.daily(self)
        life.daily(self)                    # training, dressing room, members, loans, awards, U20 nations (fm/life.py)
        messages.daily(self)                # the inbox: injuries, suspensions, offers, contracts (fm/messages.py)
        from . import challenges
        challenges.daily(self)              # the career's challenge, if it has one (fm/challenges.py)

    def _weekly(self):
        for c in self.w.clubs.values():
            from . import coaching, staff
            news = training.weekly(c, self.w.squad(c.id), self.tactic(c.id).style, self.rng,
                                   dict(getattr(self, "set_pieces", None) or {}) if c.id == self.user else None,
                                   learn=staff.learn(self) if c.id == self.user else coaching.learn_rate(self, c.id))
            if c.id == self.user:
                self.news += [f"{self.date}: {n}" for n in news]
        jobs.weekly(self)
        natjob.weekly(self)
        transfers.weekly(self)
        morale.weekly(self)
        from . import life
        life.weekly(self)

    # ------------------------------------------------------------------ one match
    def tactic(self, club: str) -> Tactic:
        if club not in self.tactics:
            tac = None
            if club != self.user:
                from . import coaching
                try:
                    tac = coaching.tactic_for(self, club)
                except Exception:
                    traceback.print_exc()
            self.tactics[club] = tac or auto_tactic(self.w.squad(club))
        return self.tactics[club]

    def familiarity(self, club: str) -> float:
        c = self.w.clubs[club]
        return c.familiarity.get(self.tactic(club).style, 0.5)

    def lineup(self, club: str, opponent: Optional[str] = None, home: bool = True, day=None) -> Lineup:
        # players away with their national team miss the match (on the match's day: the Lineup screen looks ahead)
        if club == self.user:
            from . import secondteam
            secondteam.sync(self)           # the second team's match: its line-up swapped in (fm/secondteam.py)
        squad = self.w.squad(club)
        if club == self.user and not getattr(self, "_second_busy", False):
            squad = secondteam.match_squad(self)      # (the second team's match: the juniors may play too)
        squad = [p for p in squad if not intl.on_duty(self, p.id, day or self.date)]
        tac = self.tactic(club)
        if club != self.user and opponent:
            tac = ai_match_tactic(self, club, opponent, home, tac)
        if club != self.user and (getattr(tac, "marking", 50) != 50 or getattr(tac, "board", None)):   # a club the user left
            tac = Tactic(tac.formation, tac.style)
        lu = pick_lineup(squad, tac, bench_size=BENCH_MAX if club == self.user else 9,
                         familiarity=self.w.clubs[club].familiarity.get(tac.style, 0.5))
        if club == self.user and getattr(self, "user_lineup", None):
            lu = user_lineup(lu, squad, self.user_lineup)
        elif club == self.user and self.user_starters:
            lu = apply_user_starters(lu, squad, self.user_starters)
        if club == self.user:
            lu.takers = dict(getattr(self, "set_pieces", None) or {})
        lu.morale = morale.team(self, club)
        return lu

    def start_match(self, comp: Optional[Competition], f: Fixture, live: bool = False) -> Match:
        """Line-ups and a Match ready to be stepped. comp is None for a friendly. In a live match the user's side
        makes its own substitutions unless the user lets the assistant do them."""
        neutral, et_base = False, None
        if comp is not None:
            stage = comp.stage_for(f)
            if isinstance(stage, KnockoutStage):
                neutral = stage.is_neutral(f)
                if f.decisive and stage.extra_time(f.round):
                    et_base = stage.et_base(f)
        from . import extras
        from .model import ban_scope
        with ban_scope((f.comp or comp.id) if comp is not None else ""):   # only this competition's suspensions
            # (at a neutral ground neither side plays as the home side: an underdog sets up as away)
            lh = extras.lineup(self, comp, f, f.home, f.away, True) or self.lineup(f.home, f.away, not neutral)
            la = extras.lineup(self, comp, f, f.away, f.home, False) or self.lineup(f.away, f.home, False)
        auto = getattr(self, "assistant_subs", False)
        subs = (not (live and f.home == self.user and not auto), not (live and f.away == self.user and not auto))
        crowd = None
        if not neutral:
            att, cap = finance.attendance(self, comp, f), finance.capacity(self, f)
            crowd = matchmodel.crowd_factor(att / cap if cap else 0.5)
        from . import freestyle
        m = Match(f.home, f.away, lh, la, self.rng, neutral=neutral, auto_subs=subs, crowd=crowd,
                  freestyle=freestyle.rules_for(self, comp, f))
        from . import referees
        m.set_referee(referees.appoint(self, comp, f))           # his strictness: fouls and cards (fm/referees.py)
        if f.comp == "X-INICIO":
            m.period_end = {1: 10, 2: 20}
            m.added = [0, 0]
            f.venue = comp.host
        m.hold_ht = live
        m.et_base = et_base
        from . import bigday
        bigday.prepare(self, comp, f, m)                         # form, weather, pitch, VAR, chemistry (fm/bigday.py)
        if comp is not None:                                     # a rivalry narrows the gap (fm/engine.py)
            from . import rivalry as _riv
            m.set_rivalry(_riv.rating(self.w, f.home, f.away))
        m.hold_et = live and self.user in (f.home, f.away)      # the user's live match: a break before extra time
        ul = getattr(self, "user_lineup", None) or {}
        if self.user in (f.home, f.away) and ul.get("pos"):
            # the positions drawn on the Lineup tab, for the players who start where they were drawn
            side = m.sides[0 if f.home == self.user else 1]
            at = dict(zip(ul.get("slots") or [], ul["pos"]))
            side.pos = {p.id: at[p.id] for p, _ in side.on if p.id in at} or None
        return m

    def finish_match(self, comp: Optional[Competition], f: Fixture, m: Match):
        m.hold_ht = False
        m.hold_et = False
        m.run()
        res = m.result()
        lh, la = m.sides[0].lineup, m.sides[1].lineup
        f.home_goals, f.away_goals = res.home_goals, res.away_goals
        f.events = res.events
        f.stats = {"possession": round(res.possession, 3), "xg": res.xg,
                   "styles": (lh.tactic.style, la.tactic.style), "shots": list(m.shots), "on_target": list(m.on_target),
                   "fouls": list(m.fouls), "corners": list(m.corners), "added": list(m.added)}
        morale.after_match(self, comp, f, res, neutral=getattr(m, "neutral", False))
        from . import bigday
        bigday.after(self, comp, f, m, res)                      # the pitch, the chemistry, the day's room (fm/bigday.py)
        side = "first"                      # who the user sent: first team, second team or U20 side (for confidence)
        if self.user in (f.home, f.away):
            from . import secondteam
            from . import extras as _extras
            side = "u20" if _extras.plays_u20(self, comp, self.user) else \
                "second" if secondteam.state(self).get("active") else "first"
            if side == "second":
                secondteam.log(self, comp, f)   # on the list of its matches (Second team tab)
            secondteam.after_match(self)        # the first team back after the second team's match
            restore_fixed_lineup(self)
        if comp is None:                    # friendly
            for pid, mins in res.player_minutes.items():
                p = self.w.players.get(pid)
                if p is None:                   # a junior in the second team (extras.after_match)
                    continue
                energy.spend(p, mins * res.pace, 0.6)
                sharpness.gain(p, mins, 0.7)
            for pid, days in res.injuries.items():
                if pid in self.w.players:
                    self.w.players[pid].hurt(days, self.year)
            if self.user in (f.home, f.away):
                _extras.after_match(self, m, res)
            exposure.match_gain(self, f.home, f.away, friendly=True)
            return
        stage = comp.stage_for(f)
        ko_level = isinstance(stage, KnockoutStage) and f.decisive and stage.needs_pens(f)
        from . import matchrules
        group_draw = (getattr(stage, "shootouts", False) or matchrules.decides(m.rules, stage)) and f.home_goals == f.away_goals
        if ko_level or group_draw:
            f.pens = m.pens_result or m.shootout()
            f.stats["kicks"] = m.kicks
            f.events.append((120, "", "pens", f"{f.pens[0]}-{f.pens[1]}", ""))
        matchrules.points(m.rules, stage, f)
        self._apply(res, f.comp or getattr(comp, "id", ""))
        from . import careers
        careers.on_match(self, comp, f, res)        # the players' careers (fm/careers.py)
        from . import awards
        awards.on_match(self, comp, f, res)         # the individual prizes (fm/awards.py)
        from . import roundup
        roundup.on_match(self, comp, f, res)        # the team of the week, the awards of the month (fm/roundup.py)
        if getattr(comp, "kind", None) == "extra" or self.user in (f.home, f.away):
            from . import extras
            extras.after_match(self, m, res, f.comp or getattr(comp, "id", ""))   # juniors of a U20 side (fm/extras.py)
        exposure.match_gain(self, f.home, f.away)
        finance.matchday(self, comp, f, neutral=getattr(m, "neutral", False))
        if self.user in (f.home, f.away):
            jobs.record_result(self, f)
            confidence.after_match(self, comp, f, getattr(m, "kickoff_xg", None), side=side)
        if history is not None:
            history.on_match(self, comp, f, res)
        from . import managers
        managers.on_match(self, comp, f)       # the managers' records, the user's meetings (fm/managers.py)
        from . import challenges
        challenges.on_match(self, comp, f, res, neutral=getattr(m, "neutral", False))   # (fm/challenges.py)

    def play(self, comp: Competition, f: Fixture):
        self.finish_match(comp, f, self.start_match(comp, f))

    def play_friendly(self, f: Fixture):
        self.finish_match(None, f, self.start_match(None, f))

    # ------------------------------------------------------------------ live matchday
    def live_start(self) -> Optional[dict]:
        """Play every day before the user's next match, then set up that matchday live: the user's match and every
        match of that date in the user's competition and in the other competitions of the user's country."""
        if getattr(self, "live", None):
            return self.live
        employed = bool(self.user)
        if not employed and self.next_national_fixture() is None:
            return None
        if getattr(self, "replay", None):
            from . import replay
            return replay.live_start(self) if replay.next_fixture(self) else None
        target = self.next_user_fixture()
        if target is None:
            return None
        while self.date < target.date:
            self.advance_day()
            if employed and not self.user:  # sacked on the way
                return None
        if self.date.weekday() == 0 and getattr(self, "weekly_done", None) != self.date:
            self._weekly()
            self.weekly_done = self.date   # a second live match the same day (club, then national team) skips it
        if u20.is_u20(target.comp):          # the U20 side's matchday: that competition's matches
            games = u20.live_games(self, target)
            self.live = {"games": games, "user": next(i for i, g in enumerate(games) if g["f"] is target),
                         "minute": 0, "phase": "1H", "u20": True}
            return self.live
        if target.comp in getattr(self, "intl", {}):
            t = self.intl[target.comp]
            games = [{"comp": t.id, "f": f, "m": intl.start(self, t, f, live=True)} for f in t.comp.on(self.date)]
            self.live = {"games": games, "user": next(i for i, g in enumerate(games) if g["f"] is target),
                         "minute": 0, "phase": "1H"}
            return self.live
        country = self.w.clubs[self.user].country
        games = []
        later = {f.comp for f in self.same_day_others(target)}   # the user's other match today waits its turn
        order = [target.comp] + [c for c in self.comps if c != target.comp and c not in later]
        for cid in order:
            if (cid == "X-INICIO") != (target.comp == "X-INICIO"):
                continue
            comp = self.comps.get(cid)
            if comp is None:
                continue
            info = self.w.comps.get(cid)
            local = cid == target.comp or (info is not None and info.country == country) or \
                any(self.w.clubs[x].country == country for f in comp.on(self.date) for x in (f.home, f.away))
            # lower state divisions stay off the screen (they are played at full time with the rest)
            lower_state = cid != target.comp and cid.startswith("BRA-") and cid.count("-") == 2 \
                and not cid.endswith("-1")
            if not local or lower_state:
                continue
            for f in comp.on(self.date):
                games.append({"comp": cid, "f": f, "m": self.start_match(comp, f, live=True)})
        if target.comp == "FRIENDLY" or not any(g["f"] is target for g in games):
            games.insert(0, {"comp": "FRIENDLY", "f": target, "m": self.start_match(None, target, live=True)})
        self.live = {"games": games, "user": next(i for i, g in enumerate(games) if g["f"] is target),
                     "minute": 0, "phase": "1H"}
        return self.live

    def live_tick(self, minutes: int = 1):
        """Advance every live match by a minute (each plays its own added time). The day stops at half time, once
        every match has got there, at the break before the user's extra time and at full time. lv["phase"] is 1H,
        HT, 2H, ETB (before extra time), ET or FT; lv["minute"] is the user's match clock as shown (67, '45+2')."""
        lv = self.live
        games = [g["m"] for g in lv["games"]]
        user_m, uf = games[lv["user"]], lv["games"][lv["user"]]["f"]
        user_m.ask_pen = {self.user_side(uf) or 0}                 # the user picks his penalty takers
        user_m.ask_calls = {self.user_side(uf) or 0}               # and decides on his challenges (Freestyle)
        for _ in range(max(1, minutes)):
            if getattr(user_m, "pending_pen", None) or user_m.pending_call:
                break
            if all(m.finished for m in games):           # (the last kick of all was the user's penalty)
                lv["phase"] = "FT"
                break
            if lv.get("phase") == "HT":
                for m in games:
                    m.start_second_half()
                lv["phase"] = "2H"
            if lv.get("phase") == "ETB":
                user_m.start_extra_time()
                lv["phase"] = "ET"
            for m in games:
                m.step()
            lv["minute"] = user_m.label
            if getattr(user_m, "pending_pen", None) or user_m.pending_call:     # a penalty for the user: wait for his taker
                break
            if user_m.at_et_break:                       # level after 90: the break before extra time
                lv["phase"] = "ETB"
                break
            if user_m.half >= 3 and lv.get("phase") == "2H":
                lv["phase"] = "ET"
            if all(m.finished for m in games):
                lv["phase"] = "FT"
                break
            if lv.get("phase", "1H") == "1H" and all(m.at_ht for m in games):
                lv["phase"] = "HT"
                lv["minute"] = "HT"
                break
        return lv["minute"]

    def live_quick(self) -> Optional[Fixture]:
        """The user's next match without watching it: set up as for a live one, with his eleven, and played out at
        once. The assistant makes his substitutions and chooses his penalty takers in this match only."""
        lv = self.live_start()
        if not lv:
            return None
        x = lv["games"][lv["user"]]
        m, side = x["m"], self.user_side(x["f"]) or 0
        m.auto_subs[side] = True
        m.ask_pen = set()
        m.ask_calls = set()
        while m.pending_call:                           # (a decision left waiting: no challenge)
            m.answer_call(False)
        while getattr(m, "pending_pen", None):          # (a watched match left at a penalty: its usual taker)
            m.take_penalty(None)
        m.hold_et = False
        return self.live_finish()

    def live_finish(self) -> Fixture:
        """Finish the live matches, record them, play the rest of the day and move on to the next day."""
        lv = self.live
        if lv.get("u20"):
            target = u20.record_live(self)
            self.live = None
            self.end_day()
            return target
        if getattr(self, "replay", None) and lv["games"][lv["user"]]["comp"] == "REPLAY":
            from . import replay
            return replay.live_finish(self)
        done = set()
        for g in lv["games"]:
            if g["comp"] in getattr(self, "intl", {}):
                intl.record(self, self.intl[g["comp"]], g["f"], g["m"])
            else:
                comp = None if g["comp"] == "FRIENDLY" else self.comps[g["comp"]]
                self.finish_match(comp, g["f"], g["m"])
            done.add(g["comp"])
        for cid in done - {"FRIENDLY"}:
            if cid in getattr(self, "intl", {}):
                intl.after_day(self, self.intl[cid])
            else:
                self.comps[cid].after_matches()
        target = lv["games"][lv["user"]]["f"]
        self.live = None
        nxt = self.next_user_fixture()
        if nxt is not None and nxt.date == self.date and not nxt.played:
            return target                   # the user has another match today (club and national team): the day waits
        self.end_day()
        return target

    @gcpause.paused()
    def end_day(self):
        """Everything else scheduled today (other competitions, other friendlies, the national teams), then the
        next day."""
        for cid, comp in self.comps.items():
            if cid == "REPLAY":
                continue
            self._play_today(comp)
        for f in self.friendlies:
            if f.date == self.date and not f.played:
                self.play_friendly(f)
        u20.play_day(self)
        spacing.after_day(self)
        cupgoals.daily(self)
        prizes.sweep(self)                 # prize money for rounds reached and leagues finished (fm/prizes.py)
        self._daily()
        self.date += timedelta(1)

    def _apply(self, res, comp_id: str = ""):
        """A played official match: minutes, goals, cards and injuries. Bookings and suspensions count in the match's
        own competition (comp_id): three yellows there, or a red, and the player misses that competition's next
        matches, not the others'."""
        P = self.w.players
        for pid, mins in res.player_minutes.items():
            p = P.get(pid)
            if p is None:                   # a junior of a U20 side (fm/extras.after_match)
                continue
            st = p.season_stats
            st["apps"] += 1
            st["minutes"] += mins
            st["rating_sum"] += res.ratings[pid]
            energy.spend(p, mins * res.pace)
            sharpness.gain(p, mins)
        for pid in res.scorers:
            if pid in P:
                P[pid].season_stats["goals"] += 1
        for pid in res.assists:
            if pid in P:
                P[pid].season_stats["assists"] += 1
        for club in (res.home, res.away):   # a match served: the suspended players of both sides who sat it out
            for pid in self.w.clubs[club].player_ids:
                p = P[pid]
                b = p._bans()
                if not b or pid in res.player_minutes:
                    continue
                for k in (comp_id, "*"):
                    if k and b.get(k):
                        b[k] -= 1
                        if not b[k]:
                            del b[k]
        for pid in res.yellows:
            p = P.get(pid)
            if p is None:
                continue
            p.season_stats["yellow"] += 1
            if not comp_id:
                continue
            if p.cards is None:
                p.cards = {}
            p.cards[comp_id] = p.cards.get(comp_id, 0) + 1
            if p.cards[comp_id] >= 3:
                p.cards[comp_id] = 0
                b = p._bans()
                b[comp_id] = b.get(comp_id, 0) + 1
        for pid in res.reds:
            if pid not in P:
                continue
            P[pid].season_stats["red"] += 1
            if comp_id:
                b = P[pid]._bans()
                b[comp_id] = b.get(comp_id, 0) + 1 + (1 if self.rng.random() < 0.3 else 0)
        for pid, days in res.injuries.items():
            if pid in P:
                P[pid].hurt(days, self.year)

    # ------------------------------------------------------------------ end of season
    def archive_season(self):
        """Keep this season's competitions (tables, brackets, results, goals) for the Tables and Fixtures tabs.
        Match events are trimmed to goals, cards, injuries and shoot-outs."""
        if not hasattr(self, "archive"):
            self.archive = {}
        for comp in self.comps.values():
            for f in comp.fixtures:
                f.events = [e for e in f.events if e[2] in ARCHIVE_EVENTS]
        self.archive[self.year] = {"comps": dict(self.comps), "user": self.user, "partial_until": None}

    def end_season(self):
        # Synchronous callers (unemployed managers, replays) drain the same steps.
        for _ in self.end_season_steps():
            pass

    def end_season_steps(self):
        from . import eurosplit
        eurosplit.ensure(self)
        eurosplit.play_leftovers(self)
        prizes.sweep(self)
        # the year-end review sees the year's competitions and Europe's closed in July; those under way carry over
        self.comps, carry = eurosplit.year_end_view(self)
        prizes.sweep(self)                 # (Europe's, closed in July)
        closed = set(self.euro_closed)
        euro_moves = self.euro_moves
        yield "Archiving results and youth competitions"
        jobs.bank_titles(self)             # (titles of matches played out just now)
        from . import awards
        awards.season_end(self)            # the prizes not given yet (fm/awards.py)
        self.archive_season()
        u20.season_end(self)
        rankings = {cid: comp.ranking() for cid, comp in self.comps.items()}
        titles = all_titles(self.comps)
        champions = {k: w for k, _, w in titles}
        self.history.append({"year": self.year, "champions": champions,
                             "names": {k: n for k, n, _ in titles},
                             "kinds": {k: self.comps[base_id(k)].kind for k in champions},
                             "runners_up": {cid: (self.comps[cid].runner_up() if hasattr(self.comps[cid], "runner_up")
                                                  else r[1]) for cid, r in rankings.items()
                                            if cid in champions and len(r) > 1},
                             "user_position": {cid: r.index(self.user) + 1 for cid, r in rankings.items()
                                               if self.user in r}})
        yield "Recording player and club histories"
        sizes = renewals.sizes(self)        # (before the season's results change them)
        exposure.close_season(self, champions)
        from . import fans
        fans.season_end(self)               # fan bases grow or (slowly) shrink with five seasons' results
        yield "Updating honours and rivalries"
        if history is not None:              # club legends: the season's appearances and goals (fm/legacy.py)
            from . import legacy, grudges
            legacy.on_season_end(self, champions)
            grudges.on_season_end(self)        # rivalries born in the save (fm/grudges.py)
            from . import generations
            generations.on_season_end(self)    # great teams: squads kept, the user's announced (fm/generations.py)
            from . import managers
            managers.season_end(self)          # managers' titles, standing, retirements (fm/managers.py)
        yield "Confirming promotions and relegations"
        old_members = self.members
        self.prev_rankings = {**self.prev_rankings, **rankings}
        own = {k: v for k, v in rankings.items() if k not in closed}       # Europe's were settled in July
        own_champions = {k: v for k, v in champions.items() if base_id(k) not in closed}
        swaps = [c.swap() for k, c in self.comps.items() if isinstance(c, Barrage) and c.swap() and k not in closed]
        from . import regional
        berths = regional.places(self, own)
        self.members = next_members(self.members, own, self.w, swaps, berths)
        from . import statefix
        statefix.migrate(self)
        relegated = relegated_clubs(old_members, self.members)
        promoted = {c for upper, lower, _ in structure.promotion_rules(set(old_members))
                    for c in (set(old_members.get(lower, [])) & set(self.members.get(upper, [])))
                    - set(old_members.get(upper, []))}
        from . import challenges
        if challenges.active(self):
            jobs.bank_titles(self)          # titles of matches played out just now count for the season that closes
            challenges.on_season(self, self.comps, own, str(self.year))
        verdict = confidence.season_end(self, own, own_champions, relegated, promoted)
        from . import life
        life.season_end(self, own, own_champions, relegated, promoted)      # the owners' plan, fair play
        self.news += verdict
        if self.user and verdict:
            messages.post(self, "board", f"The board's verdict on {self.year}",
                          " ".join(x.split(": ", 1)[1] if x[:4].isdigit() else x for x in verdict))
        morale.season_end(self, own_champions, relegated, promoted)
        relegated = relegated | euro_moves["relegated"]          # (for the sponsors and kit makers below)
        promoted = promoted | euro_moves["promoted"]
        renewals.record(self, rankings, champions, relegated, promoted, sizes)      # how well each club did for its size
        jobs.season_end(self, champions)
        if self.user:
            confidence.check(self, season_end_=True)
            if getattr(self, "pending_sack", False):
                self.pending_sack = False
                jobs.sacked(self)
        continental = {c for cid in structure.CONTINENTAL for c in self.comps.get(cid, Competition(
            cid, "", "", [], [], "pool")).clubs}
        title_winners = set(champions.values())
        yield "Reviewing sponsors and prize money"
        self.kit_makers_season(champions, old_members, relegated, promoted)
        for c in self.w.clubs.values():
            news = commercial.season_end(c, self.year, c.id in title_winners, c.id in continental,
                                         c.id in relegated, self.rng)
            if c.id == self.user:
                self.news += news
                for x in news:
                    messages.post(self, "finance", messages._subject(x), x, sender="Commercial department")
        yield "Updating player development"
        pot = development.season_end(self)               # dynamic potential, from the season's form and minutes
        self.news += pot
        if pot:
            messages.post(self, "squad", "Potential: the season's verdict",
                          " ".join(x.split(": ", 1)[1] for x in pot))
        for p in self.w.players.values():
            club = self.w.clubs.get(p.club_id)
            phys = 1.0 if club and club.training.get("focus") == "physical" else 0.0
            training.age_one_year(p, self.rng, phys)
            p.season_stats = {k: 0 if k != "rating_sum" else 0.0 for k in p.season_stats}
            p.suspended_matches = 0         # bans and bookings start again
        from . import careers
        careers.season_end(self)
        yield "Processing contracts and retirements"
        academy.update_wishes(self)
        transfers.season_end(self)
        yield "Promoting academy players"
        academy.season_end(self)
        yield "Preparing squads for January"
        economy.season_end(self)
        for p in self.w.players.values():         # a new season: everyone rested
            p.energy = 100.0
            sharpness.new_season(p)
        for c in self.w.clubs.values():
            top = sorted((self.w.players[p].rating for p in c.player_ids), reverse=True)[:16]
            c.reputation = sum(top) / len(top) if top else 35.0
        eurosplit.after_year_end(self, carry)
        self.year += 1
        yield from self.start_season_steps()
        yield "Updating market values"
        economy.refresh_values(self)              # new leagues, new ages, new ratings

    def kit_makers_season(self, champions: dict, old_members: dict, relegated: set, promoted: set):
        """Kit makers' reputations move with the season of the clubs they dressed (commercial.kit_season): titles by
        their prestige (as in fm/exposure.py), promotions and relegations by the prestige of the league."""
        titles: dict = {}                       # club id -> [prestige of each title]
        for key, club_id in champions.items():
            base = base_id(key)
            info = self.w.comps.get(base)
            pts = exposure.TITLE_POINTS.get(base) or cups.title_points(base) or \
                (exposure.league_prestige(base, info) if info else 0.0)
            titles.setdefault(club_id, []).append(pts * (0.5 if base != key else 1.0))

        def league_of(members, club_id):
            return max((exposure.league_prestige(cid, self.w.comps.get(cid)) for cid, cl in members.items()
                        if club_id in cl), default=0.0)
        falls = {c: league_of(old_members, c) for c in relegated}
        rises = {c: league_of(self.members, c) for c in promoted}
        changes = commercial.kit_season(self.market, self.w.clubs.values(), titles, falls, rises)
        mine = commercial.active(self.w.clubs[self.user], "kit") if self.user else None
        for brand, old, new, rep, dressed in changes:
            verb = "rises" if new > old else "falls"
            line = f"{self.year}: kit maker {brand} {verb} to tier {new} (reputation {rep:.0f})."
            self.news.append(line)
            if mine and (commercial.clean_partner(mine.partner) or mine.partner) == brand:
                messages.post(self, "finance", f"{brand} {verb} to tier {new}",
                              f"Our kit maker {brand} {verb} to tier {new} (reputation {rep:.0f}). "
                              + ("Its offers will be worth more from now on." if new > old else
                                 "Its name is worth less to clubs now."), sender="Commercial department")

    # ------------------------------------------------------------------ save / load
    def __getstate__(self):
        """Working caches (attributes named _mgr_*: fm/managers.py) are rebuilt on demand and never saved."""
        return {k: v for k, v in self.__dict__.items() if not k.startswith("_mgr_")}

    def save(self, path: str):
        import os
        tmp = f"{path}.part"                    # write aside, then swap in: a save is never left half-written
        with gzip.open(tmp, "wb", compresslevel=1) as fh:
            pickle.dump(self, fh, protocol=pickle.HIGHEST_PROTOCOL)
        os.replace(tmp, path)

    @staticmethod
    @gcpause.paused()
    def load(path: str) -> "Game":
        with gzip.open(path, "rb") as fh:
            g = pickle.load(fh)
        if not hasattr(g, "archive"):
            g.archive = {}
        for k in [k for k in vars(g) if k.startswith("_mgr_")]:     # saves from before __getstate__ kept them
            delattr(g, k)
        from . import confidence
        intl.migrate(g)
        sharpness.migrate(g)              # older saves: sharpness from this season's minutes
        from . import rescale
        rescale.migrate_all(g)
        g.reformat_unplayed()
        g.reformat_conferences()
        if getattr(g, "comps", None) and g.date.month < 12:
            g.add_barrages()
        from . import kits as _kits
        _kits.migrate(g)
        stadium.migrate(g)
        from . import newleagues
        newleagues.migrate(g)               # whole leagues added after the career began (once per save)
        from .world import fill_badges, refresh_colours
        fill_badges(g.w)                    # clubs that joined before their badges were found
        refresh_colours(g)                  # ... and before their colours were (once per save)
        from . import legends as _legends
        _legends.refresh_looks(g)           # fictional clubs whose real kits were found later (once per save)
        scouting.refund_signing_fees(g)     # youth signings became free on 2026-12-22: fees given back once
        from . import fans
        fans.ensure(g)                      # older saves: fan bases from today's values (fm/fans.py)
        transfers.ensure(g)
        academy.ensure(g)
        u20.ensure(g)
        from . import renewal
        renewal.migrate(g)
        economy.migrate(g)
        commercial.migrate_logo_swaps(g)    # sponsors without a logo -> stand-ins that have one
        commercial.migrate_real_names(g)    # invented sponsors of the AI clubs -> real companies
        commercial.migrate_spots(g)         # AI clubs with fewer sponsors, front-and-back deals, the lower back
        from . import eurosplit
        eurosplit.ensure(g)                 # Europe plays August-May from next year (older saves)
        confidence.refresh_unstarted(g)
        confidence.fix_midseason_objectives(g)  # a mid-season arrival: targets from the table (once per save)
        from . import attributes as _attributes
        _attributes.reset_decline_ages(g)          # decline from about 35 (older saves had about 32)
        if not getattr(g, "live", None):
            from . import levels
            confidence.rejudge(g)                 # this season's matches by its goal (once per save)
            levels.migrate(g)                     # ratings the old growth rules had inflated (once per save)
            cups.add_midseason(g)                 # the Spanish cups, for a season drawn before they existed
            messages.sync_offers(g)               # offers waiting in the transfer inbox reach the inbox
            from . import extras, extraspacing, regional
            extras.migrate_confed(g)              # club football stops for the Confederations Cup (older saves)
            if regional.redraw(g):                # the regional cups, for a season drawn before they existed
                extraspacing.space(g, news=False)
                cupgoals.sync(g)
            extraspacing.ensure(g)                # the optional tournaments away from the other matches (older saves)
            spacing.after_day(g)
            cupgoals.daily(g)
            prizes.migrate(g)                     # prize money by round (older saves: this season's so far)
            prizes.sweep(g)
            reserves.retire_twins(g)              # players copied into reserve sides (once per save)
            jobs.bank_titles(g)                   # the trophy cabinet (repaired once for older saves)
            from . import dedupe
            from .world import LEDGER
            dedupe.retire(g, LEDGER)               # one real person at two clubs (once per save)
        from . import careers
        careers.ensure(g)                          # the players' careers, rebuilt once for older saves
        if not getattr(g, "live", None):
            development.repair(g)                  # young players the old rule on potential punished (one career, once)
        from . import awards
        awards.ensure(g)                           # the individual prizes of the past seasons (once per save)
        from . import numbers
        numbers.ensure(g)                          # shirt numbers: everybody has one, no two the same (once per save)
        return g


AI_STYLES = ("equilibrado", "contra_ataque", "transicao_rapida", "posse_de_bola", "pressao_alta", "jogo_direto",
             "cruzamentos", "tiki_taka", "futebol_arte", "bola_parada", "relacionismo")


def style_fit(squad) -> str:
    """The style that best suits a squad: compare each style's attack/defence weights with the team metrics."""
    sc = style_scores(squad)
    return max(AI_STYLES, key=sc.get) if sc else "equilibrado"


def style_scores(squad, styles=None) -> dict:
    """How well the squad's best eleven suits each style (team metrics on the style's weights, plus the profiles'
    fit); {} for a squad too small to judge."""
    from .styles import team_metrics
    best = sorted(squad, key=lambda p: -p.rating)[:11]
    if len(best) < 7:
        return {}
    on = [(p, p.position) for p in best]
    slots = {"GK": 1, "DF": 4, "MF": 4, "FW": 2}
    m = team_metrics(on, slots, {})
    from .stylefit import bonus
    traits = {}  # each player’s profile is the same across all styles in this comparison
    def score(s):
        st = STYLES[s]
        fit = sum(bonus(p, s, traits) for p in best) / len(best)       # how the best eleven's profiles suit the style
        return sum(w * m[k] for k, w in st["attack"].items()) + sum(w * m[k] for k, w in st["defence"].items()) \
            + 2.0 * fit
    return {s: score(s) for s in (styles or AI_STYLES)}


def auto_tactic(squad, scores=None) -> Tactic:
    """Formation and style that fit the squad."""
    if not squad:
        return Tactic()
    best = sorted(squad, key=lambda p: -p.rating)[:16]
    n = {g: sum(1 for p in best if p.position == g) for g in ("DF", "MF", "FW")}
    if n["FW"] >= 5:
        f = "4-3-3"
    elif n["MF"] >= 7:
        f = "4-2-3-1" if n["FW"] <= 2 else "4-4-2"
    elif n["DF"] >= 7:
        f = "5-3-2"
    else:
        f = "4-4-2"
    return Tactic(f, max(AI_STYLES, key=scores.get) if scores else style_fit(squad))


def ai_match_tactic(game, club: str, opponent: str, home: bool, base: Tactic) -> Tactic:
    """AI adjustment: a clear underdog sits back (counter at home, bus away); a clear favourite attacks. How clear
    it must be depends on the manager (fm/coaching.py): a pragmatist (0.9) sits back from a gap of 3, an idealist
    (0.1) only from 12 and goes on playing his own way as a favourite; with no manager, as at 0.6."""
    from . import coaching
    try:
        prag = coaching.pragmatism(game, club)
    except Exception:
        prag = 0.6
    shift = 12.0 * (0.6 - prag)
    gap = game.w.clubs[opponent].reputation - game.w.clubs[club].reputation
    if gap >= max(3.0, 6.0 + shift):
        return Tactic(base.formation, "contra_ataque" if home else "retranca")
    if prag >= 0.3 and gap <= min(-4.0, -8.0 - shift) and home:
        return Tactic(base.formation, "ataque_total" if gap <= min(-6.0, -12.0 - shift) else base.style)
    return base


BENCH_MAX = 14          # the user's bench; AI benches keep 9


def next_club_day(g):
    """The day of the user's next club match (not a national team's or the U20 side's), for the Lineup screen."""
    try:
        f = g.next_user_fixture()
    except Exception:
        return None
    if f is None or str(f.comp).startswith("U20-") or f.comp in getattr(g, "intl", {}) or g.user not in (f.home, f.away):
        return None
    return f.date


def restore_fixed_lineup(g) -> bool:
    """The permanent line-up (Lineup tab): after every match of the user's, the eleven, the bench and the
    formation go back to it, whatever was changed for that match."""
    fx = getattr(g, "fixed_lineup", None)
    if not fx or not g.user:
        return False
    squad = {p.id for p in g.w.squad(g.user)}
    ul = {k: copy.deepcopy(v) for k, v in fx.items() if k != "formation"}
    ul["slots"] = [i if i in squad else None for i in ul.get("slots", [])]
    ul["bench"] = [i for i in ul.get("bench", []) if i in squad]
    g.user_lineup = ul
    if fx.get("formation"):
        g.tactic(g.user).formation = fx["formation"]
    return True


def user_lineup(auto: Lineup, squad, ul: dict, ok=None) -> Lineup:
    """The user's own line-up (pitch slots in formation order, and a bench). A chosen player who is injured or
    suspended is replaced by the best available player for that slot. The bench is the user's alone: an empty place
    stays empty (only a line-up the assistant made, ul["auto"], has it filled up again). ok(p): who can play (default: not injured, not suspended; a national team only looks at
    injuries)."""
    ok = ok or (lambda p: p.available)
    by_id = {p.id: p for p in squad}
    roles = roles_of(auto.tactic)
    custom = ul.get("slot_roles")                 # free positioning: each slot's role from where it stands
    if custom and len(custom) == 11 and all(isinstance(r, str) for r in custom):
        roles = list(custom)
    slots = (list(ul.get("slots") or []) + [None] * 11)[:11]
    used: set = set()
    starters = []
    for pid, role in zip(slots, roles):
        p = by_id.get(pid)
        if p and ok(p) and p.id not in used:
            starters.append((p, role))
            used.add(p.id)
        else:
            starters.append((None, role))
    bench_ids = [i for i in ul.get("bench", []) if i in by_id and ok(by_id[i]) and i not in used]
    avoid = set(ul.get("avoid") or [])            # the second team: the first eleven only when no one else can play
    for k, (p, role) in enumerate(starters):
        if p is None:
            cands = [q for q in squad if ok(q) and q.id not in used and q.id not in bench_ids and q.id not in avoid] or \
                    [q for q in squad if ok(q) and q.id not in used and q.id not in avoid] or \
                    [q for q in squad if ok(q) and q.id not in used]
            if cands:
                q = max(cands, key=lambda q: q.skill(role))
                starters[k] = (q, role)
                used.add(q.id)
                if q.id in bench_ids:
                    bench_ids.remove(q.id)
    starters = [(p, r) for p, r in starters if p is not None]
    bench = [by_id[i] for i in bench_ids][:BENCH_MAX]
    fill = auto.bench + [q for q, _ in auto.starters] if ul.get("auto") else []
    for p in [q for q in fill if q.id not in avoid] + [q for q in fill if q.id in avoid]:
        if len(bench) >= BENCH_MAX:
            break
        if p.id not in used and p not in bench and ok(p):
            bench.append(p)
    return Lineup(auto.tactic, starters, bench, auto.familiarity)


def apply_user_starters(lu: Lineup, squad, wanted: list[str]) -> Lineup:
    """Put the user's chosen players into the eleven (in their natural roles), keeping the formation."""
    by_id = {p.id: p for p in squad}
    slots = lu.tactic.slots()
    fixed = [by_id[i] for i in wanted if i in by_id and by_id[i].available]
    roles: dict[str, list] = {r: [] for r in slots}
    for p in fixed:
        if len(roles[p.position]) < slots[p.position]:
            roles[p.position].append(p)
    used = {p.id for r in roles.values() for p in r}
    for role in ("GK", "DF", "MF", "FW"):
        for p, r in lu.starters:
            if len(roles[role]) >= slots[role]:
                break
            if r == role and p.id not in used:
                roles[role].append(p)
                used.add(p.id)
        for p in sorted(squad, key=lambda q: -q.skill(role)):
            if len(roles[role]) >= slots[role]:
                break
            if p.id not in used and p.available:
                roles[role].append(p)
                used.add(p.id)
    starters = [(p, r) for r in ("GK", "DF", "MF", "FW") for p in roles[r]]
    bench = [p for p in lu.bench if p.id not in used]
    bench += [q for q, _ in lu.starters if q.id not in used and q not in bench]
    return Lineup(lu.tactic, starters, bench[:BENCH_MAX], lu.familiarity)


def relegated_clubs(old: dict, new: dict) -> set:
    """Clubs that now play in a lower division than before (league chains of structure.PROMOTION)."""
    out = set()
    for upper, lower, _ in structure.promotion_rules(set(old)):
        out |= set(old.get(upper, [])) & set(new.get(lower, []))
    last = structure.last_national(old)
    if last:
        national = {c for k in structure.NATIONAL for c in new.get(k, ())}
        out |= set(old[last]) - national
    return out


def next_members(members: dict, rankings: dict, w: World, swaps=(), berths=()) -> dict:
    """Apply promotion/relegation between linked competitions (and the play-offs between divisions won by the
    lower club: `swaps` of (upper, lower, down, up)), and rebuild Série D from the states."""
    new = {cid: list(v) for cid, v in members.items()}
    for upper, lower, down_club, up_club in swaps:
        if upper in new and lower in new and down_club in new[upper] and up_club in new[lower]:
            new[upper] = [c for c in new[upper] if c != down_club] + [up_club]
            new[lower] = [c for c in new[lower] if c != up_club] + [down_club]
    for upper, lower, n in structure.promotion_rules(set(members)):
        if upper not in rankings or lower not in rankings:
            continue
        down = [c for c in rankings[upper] if c in members[upper]][-n:]
        # Older worlds include some Série C clubs in Série D as well. A club
        # already in A/B/C cannot earn a second place by winning promotion from D.
        if lower == structure.last_national(members):
            in_higher = {c for k in structure.NATIONAL if k != lower for c in members.get(k, ())}
            up = [c for c in dict.fromkeys(rankings[lower])
                  if c in members[lower] and c not in in_higher][:n]
            down = down[-len(up):] if up else []
        else:
            up = [c for c in rankings[lower] if c in members[lower]][:n]
        if reserves.top_flight(w, upper):
            # reserve sides never play in the top division: one there (an older save) goes down on top of the n,
            # and a reserve side high up the division below is passed over for the next club
            res = [c for c in members[upper] if reserves.is_reserve(w, c) and c in new[upper]]
            down = [c for c in rankings[upper] if c in members[upper] and c not in res][-n:] + res
            up = [c for c in rankings[lower] if c in members[lower] and c in new[lower]
                  and not reserves.is_reserve(w, c)][:len(down)]
        new[upper] = [c for c in new[upper] if c not in down] + up
        new[lower] = [c for c in new[lower] if c not in up] + down
    last = structure.last_national(members)        # the Série D, or the Série E in the careers that have it
    if last and last in rankings:
        size = len(members[last])
        above = [k for k in structure.NATIONAL if k in members and k != last]
        abc = {c for cid in above for c in new.get(cid, [])}
        state_firsts = sorted(cid for cid in members if cid.startswith("BRA-") and cid.endswith("-1")
                              and len(cid.split("-")) == 3)
        quota = {cid: sum(1 for c in members[last] if c in members[cid]) for cid in state_firsts}
        # Include all relegated clubs, even those also listed in last year's D.
        intake = list(dict.fromkeys(c for c in new[last]
                                    if c not in abc and (c in members.get(above[-1], ()) or c not in members[last])))
        for club in berths:
            if club in w.clubs and club not in abc and club not in intake and len(intake) < size:
                intake.append(club)
                state = "BRA-" + (w.clubs[club].state or "") + "-1"
                quota[state] = max(0, quota.get(state, 0)-1)
        for cid in state_firsts:
            k = 0
            for c in rankings.get(cid, []):
                if k >= quota[cid]:
                    break
                if c not in abc and c not in intake:
                    intake.append(c)
                    k += 1
        if len(intake) < size:
            for c in rankings[last]:
                if len(intake) >= size:
                    break
                if c not in abc and c not in intake:
                    intake.append(c)
        new[last] = intake[:size]
    return new
