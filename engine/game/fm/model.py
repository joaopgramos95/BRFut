"""Core domain objects: players, clubs, kits, tactics.

Everything here is plain data. Behaviour (matches, competitions, seasons) lives in other modules.
"""
from __future__ import annotations

from datetime import date

from dataclasses import dataclass, field
from typing import Optional

from . import energy as _en, positions as _pos, sharpness as _sh

POSITION_GROUPS = ("GK", "DF", "MF", "FW")

# Detailed positions as they appear across the sources, mapped to the four groups the engine uses.
_DETAIL_TO_GROUP = {
    "GK": "GK", "G": "GK", "GOALKEEPER": "GK", "GOALKEEPERS": "GK", "GOLEIRO": "GK",
    "CB": "DF", "LB": "DF", "RB": "DF", "LWB": "DF", "RWB": "DF", "D": "DF", "DF": "DF", "DC": "DF", "DL": "DF",
    "DR": "DF", "DEFENDER": "DF", "DEFENDERS": "DF", "CENTRE-BACK": "DF", "LEFT-BACK": "DF", "RIGHT-BACK": "DF",
    "CDM": "MF", "CM": "MF", "CAM": "MF", "LM": "MF", "RM": "MF", "DM": "MF", "MC": "MF", "AM": "MF", "ML": "MF",
    "MR": "MF", "M": "MF", "MF": "MF", "MIDFIELDER": "MF", "MIDFIELDERS": "MF", "AMC": "MF", "DMC": "MF",
    "ST": "FW", "CF": "FW", "LW": "FW", "RW": "FW", "F": "FW", "FW": "FW", "FORWARD": "FW", "FORWARDS": "FW",
    "ATTACKER": "FW", "STRIKER": "FW", "LF": "FW", "RF": "FW",
}

# The nine attributes the engine uses (0-99). From EA sub-attributes when known, otherwise estimated.
ATTRIBUTES = ("pace", "shooting", "passing", "technique", "defending", "physical", "stamina", "aerial", "goalkeeping")

# How each position's overall rating is made from attributes (weights sum to 1).
RATING_WEIGHTS = {
    "GK": {"goalkeeping": 0.88, "passing": 0.05, "physical": 0.04, "aerial": 0.03},
    "DF": {"defending": 0.40, "physical": 0.14, "aerial": 0.14, "pace": 0.12, "passing": 0.11, "technique": 0.09},
    "MF": {"passing": 0.30, "technique": 0.22, "shooting": 0.13, "defending": 0.12, "stamina": 0.11,
           "pace": 0.06, "physical": 0.06},
    "FW": {"shooting": 0.36, "technique": 0.20, "pace": 0.20, "aerial": 0.09, "physical": 0.08, "passing": 0.07},
}


def position_group(raw: Optional[str]) -> Optional[str]:
    """Map a source position string ('ST', 'Defenders', 'D', 'CB/LB', ...) to GK/DF/MF/FW, or None."""
    if not raw:
        return None
    first = raw.replace("/", " ").replace(",", " ").split()[0].upper()
    return _DETAIL_TO_GROUP.get(first)


def weighted_rating(position: str, attrs: dict) -> float:
    return sum(w * attrs.get(a, 50.0) for a, w in RATING_WEIGHTS[position].items())


BAN_SCOPE = [None]      # the competition whose suspensions count for Player.available (None: any of them)


class ban_scope:
    """with ban_scope(competition id): who is available is judged for a match of that competition."""
    def __init__(self, comp):
        self.comp = comp

    def __enter__(self):
        self.prev = BAN_SCOPE[0]
        BAN_SCOPE[0] = self.comp
        return self

    def __exit__(self, *a):
        BAN_SCOPE[0] = self.prev


@dataclass
class Player:
    id: str
    name: str
    position: str                     # GK / DF / MF / FW
    age: Optional[int]
    nationality: Optional[str]
    rating: float                     # overall, 1-99; recomputed from attributes after any change
    rating_source: str                # "ea", "efootball" or "provisional"
    club_id: Optional[str] = None
    number: Optional[int] = None
    attrs: dict = field(default_factory=dict)
    attrs_source: str = "estimated"   # "ea" when taken from EA FC sub-attributes
    ea: dict = field(default_factory=dict)  # full EA-style set (fm/attributes.py: full_from_ea / Estimator.estimate):
    # source ("ea"|"estimated"), position, alt_positions, foot, weak_foot, skill_moves, playstyles, height_cm,
    # face {pace..physicality} + face_labels, sub {34 sub-attributes}; the 9 engine attrs are derived from sub
    face_id: str = ""                 # Sofascore player id, for the card photo (fm/faces.py)
    rating_offset: float = 0.0        # rating - weighted_rating(attrs) at load time, kept fixed
    potential: float = 0.0            # ceiling of the overall rating reachable by training
    decline_age: float = 35.0         # age from which attributes decline each year
    value_eur: Optional[float] = None
    renown: float = 0.0               # 0-100, recomputed each season from the last seasons' record
    morale: float = 50.0              # 0-100 (fm/morale.py)
    last_played: Optional[date] = None
    record: list = field(default_factory=list)   # per season: {year, club, club_exposure, share, titles, perf}
    # dynamic state
    energy: float = 100.0             # 0-100; drops with minutes played and hard training, recovers daily
    sharpness: float = 70.0           # 0-100, match sharpness (fm/sharpness.py)
    injured_days: int = 0
    injury_kind: str = ""            # what it is, fitting the time out (fm/injuries.py)
    # suspensions and bookings count per competition (id -> matches / yellow cards): suspended_matches below
    bans: Optional[dict] = None
    cards: Optional[dict] = None
    season_stats: dict = field(default_factory=lambda: {"apps": 0, "goals": 0, "assists": 0, "yellow": 0, "red": 0,
                                                        "minutes": 0, "rating_sum": 0.0})
    # contract and market state (fm/transfers.py); plain defaults so that older saves read them from the class
    wage: float = 0.0                 # yearly wage in EUR
    contract_until: int = 0           # last season (calendar year) of the contract
    loan: Optional[dict] = None       # on loan: {"from", "until" (iso date), "share", "fee", "option", "obligation"}
    listed: str = ""                  # the user's market list: "", "sale" or "loan"
    list_price: float = 0.0
    retired: bool = False
    # careers (fm/academy.py): injuries per season {year: (count, days)}, the wish to retire, the academy he came from
    injury_log: Optional[dict] = None
    wants_retire: str = ""            # "", "age" or "injuries"
    youth_club: str = ""
    # fictional clubs and legendary sides (fm/legends.py): frozen in time, the side he comes from, and for a legendary
    # national side's player the nation he plays for ("Brazil 1970")
    frozen: bool = False
    legend: str = ""
    legend_nat: str = ""
    woman: bool = False               # a player of a women's club (fm/women.py)
    seasons: Optional[list] = None    # his career, a row per year and club, and his titles (fm/careers.py)
    honours: Optional[list] = None
    awards: Optional[list] = None     # his individual prizes (fm/awards.py)
    # the head (fm/mind.py) and the dressing room (fm/room.py), plain defaults so that older saves read them from the class
    mind: Optional[dict] = None       # points his mental attributes have won or lost in the career
    squad_role: str = ""              # what he was promised: star / important / regular / rotation / backup / prospect
    clauses: Optional[dict] = None    # his contract's clauses (fm/clauses.py): release, bonuses, extension, wage cut...
    learned: Optional[list] = None    # playstyles learned in the career, before EA's list counted them (fm/camp.py)

    def hurt(self, days: int, year: int):
        """An injury of `days` days: keeps the longer of this and any current one, and logs it."""
        if days > self.injured_days or not getattr(self, "injury_kind", ""):
            from .injuries import kind
            self.injury_kind = kind(self, days, year)
        self.injured_days = max(self.injured_days, days)
        from .academy import log_injury
        log_injury(self, days, year)

    def _bans(self) -> dict:
        if self.bans is None:
            self.bans = {}
        old = self.__dict__.pop("suspended_matches", 0)     # a save from before per-competition suspensions:
        if old:                                            # served in the next official match, whatever it is
            self.bans["*"] = self.bans.get("*", 0) + old
        self.__dict__.pop("yellow_cards", None)
        return self.bans

    def ban_in(self, comp) -> int:
        """Matches still to serve in competition comp ('' for a friendly: none; None: in any competition)."""
        b = self._bans()
        if comp is None:
            return max(b.values(), default=0)
        if not comp:
            return 0
        return b.get(comp, 0) + b.get("*", 0)

    @property
    def suspended_matches(self) -> int:
        """Matches to serve in the competition in scope (ban_scope): the match being set up."""
        return self.ban_in(BAN_SCOPE[0])

    @suspended_matches.setter
    def suspended_matches(self, n: int):
        if not n:
            self.bans = {}
            self.cards = {}

    @property
    def available(self) -> bool:
        return self.injured_days == 0 and self.suspended_matches == 0

    def recompute_rating(self):
        self.rating = round(max(20.0, min(99.0, weighted_rating(self.position, self.attrs) + self.rating_offset)), 1)

    def skill(self, role: str) -> float:
        """Effective quality in a role: a FIFA position (CB, RW, ...) or a line (GK/DF/MF/FW), penalising
        players used away from their positions (fm/positions.py)."""
        return self.rating * _pos.fit(self, role) * _en.skill_factor(self.energy) * _sh.factor(_sh.of(self))


@dataclass
class Kit:
    """One uniform. pattern: plain / stripes / hoops / halves / sash / diagonal (a wide band from the right shoulder, Vasco) / diagonals (diagonal stripes) / pinstripes / chevron / quarters / sides."""
    shirt: str = "#ffffff"
    shirt2: str = "#000000"           # pattern colour
    pattern: str = "plain"
    sleeves: str = "#ffffff"
    shorts: str = "#ffffff"
    socks: str = "#ffffff"
    socks2: str = ""                  # hooped socks: the second colour ("" = one colour)
    trim: str = "#000000"
    number: str = "#000000"
    sleeve_l: str = ""                # left sleeve when it differs from the right one ("" = same)
    pattern2: str = ""                # unused (kept so that old saves load)
    wiki: Optional[dict] = None       # unused (kept so that old saves load)
    custom: bool = False              # edited by the user (kept when the data is refreshed)
    design: Optional[dict] = None     # the real shirt body as drawn (colour runs or a sash; see fm/kits.py)
    crest_on: bool = True             # the crest is worn on the shirt
    emblem: str = ""                  # the club's own chest emblem where it wears no crest (kit.js draws it)
    logo_colors: Optional[dict] = None  # colour of each single-colour partner logo: supplier, sponsor, sleeve, shorts, back
    logo_pos: Optional[dict] = None     # partner logos moved or resized on the kit: slot -> {dx, dy, s} (kit.js)
    logo_versions: Optional[dict] = None  # partners with more than one logo: name -> which one (0 = the usual; kit.js)


@dataclass
class Club:
    id: str
    name: str
    country: str
    state: Optional[str] = None
    city: Optional[str] = None
    colors: tuple = ("#cccccc", "#333333")   # primary, secondary
    stadium: Optional[str] = None
    capacity: Optional[int] = None
    badge: Optional[str] = None               # local path under data/badges
    player_ids: list = field(default_factory=list)
    reputation: float = 50.0                  # squad strength (mean of best 16 ratings); used for seeding/AI
    exposure: float = 20.0                    # 0-100, see exposure.py; drives sponsorship and attendance
    exposure_history: list = field(default_factory=list)   # [{year, level, score}] most recent last
    season_gain: float = 0.0                  # exposure points earned from matches this season
    money: float = 0.0
    morale: float = 50.0              # 0-100 (fm/morale.py)
    kits: dict = field(default_factory=dict)  # "home"/"away"/"third" -> Kit
    training: dict = field(default_factory=lambda: {"focus": "balanced", "intensity": "normal"})
    familiarity: dict = field(default_factory=dict)        # style -> 0..1
    contracts: list = field(default_factory=list)          # sponsorship and kit-supplier contracts
    academy: list = field(default_factory=list)            # juniors (fm/academy.py), not yet players of the world
    legend: str = ""                          # a fictional club or legendary side: its key (fm/legends.py)
    women: bool = False                       # a women's club (fm/women.py)
    base: Optional[str] = None                # ... and the men's club behind it


@dataclass
class Tactic:
    formation: str = "4-4-2"
    style: str = "equilibrado"
    marking: int = 50         # how hard the side marks, 0 light - 50 heavy - 100 very heavy (matchmodel.marking_effect)
    board: Optional[dict] = None   # the tactics board: mentality, sliders, roles, orders... (fm/tactics.py)

    def slots(self) -> dict:
        """Number of outfield players per group, e.g. '4-3-3' -> {'DF': 4, 'MF': 3, 'FW': 3}."""
        from .positions import FORMATION_SLOTS, LINE
        if self.formation in FORMATION_SLOTS:      # by the slots' lines (4-2-3-1: its wingers are forwards)
            out = {"GK": 0, "DF": 0, "MF": 0, "FW": 0}
            for slot in FORMATION_SLOTS[self.formation]:
                out[LINE[slot]] += 1
            return out
        parts = [int(x) for x in self.formation.split("-")]
        if sum(parts) != 10 or len(parts) < 2:
            raise ValueError(f"formation {self.formation} must have 10 outfield players")
        return {"GK": 1, "DF": parts[0], "MF": sum(parts[1:-1]), "FW": parts[-1]}


FORMATIONS = ("4-4-2", "4-3-3", "4-2-3-1", "3-5-2", "5-3-2", "4-5-1", "3-4-3", "5-4-1", "4-1-4-1", "4-4-1-1",
              "4-1-2-1-2", "4-3-1-2", "4-2-2-2", "4-3-2-1", "4-2-4", "4-1-3-2", "3-4-1-2", "3-4-2-1", "3-1-4-2",
              "5-2-3", "5-2-1-2")
