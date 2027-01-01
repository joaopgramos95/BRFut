"""Sponsorship and kit-supplier deals.

Slots on the shirt: master (front), back, sleeve, shorts; plus the kit supplier, and the extra spots (EXTRA_SLOTS).
One deal may cover the front and the back (Contract.also, FRONT_BACK). Not every AI club sells all four usual spots:
each has its habits (sells_spot), read from its real shirt where we know it; only those short of money sell all. Every deal is a Contract with
an annual value paid monthly, a length in seasons, bonuses, and break clauses for both sides:
  club_exit_fee     fraction of the remaining value the club pays to leave early;
  partner_exit_fee  fraction of the remaining value the partner pays to leave early;
  relegation_cut    if the club is relegated, the annual value is cut by this fraction (or, when it is None,
                    the partner may leave without paying its exit fee).

Values. A master deal for a club with exposure X in a top division of a market with multiplier M is
    1000 * 10**(0.067 * min(X, 70) + 0.01 * max(0, X - 70)) * M  EUR per year
(about 45M at X = 70, 0.5M at X = 40, 50k at X = 25, 5k at X = 12), times the division factor
(1, 0.75, 0.55, 0.4, 0.3 for state-only clubs) and the slot share (back 0.3, sleeve 0.2, shorts 0.12).
Who offers: real local companies (data/sponsors/local.txt, each with its home states or cities, and the companies of the
international list that work in one country only), most of a small club's offers; real companies of the club's country
(data/sponsors/companies) for clubs that are well exposed; bands and artists (data/sponsors/music.txt), mostly for clubs
of their own country and city, the famous ones anywhere; generated names (namegen) only where no real company is left
(since 2026-12-31); and international companies (data/sponsors/international.txt:
about 1,200 brands in 21 sectors) for clubs exposed enough for them: a share of the offers that grows with exposure
(none below 30, about a third at 50, three in four at the very top), the biggest brands only near the top. They pay
a little more than local partners of the same club. No restrictions of law or politics (the user's choice:
freedom over realism): betting, alcohol and adult brands, and any company in any country its reach covers. A shirt
may carry several companies of one sector (the user's choice, 2026-12-24), but no company twice.

Kit makers (not sponsors) have a reputation (0-100) and a tier (1-5) read from it: 5 from 85, 4 from 70, 3 from 55,
2 from 40. Each starts from KIT_BASE_REP (or from how many clubs it dresses), and moves at the end of every season
with the clubs it dressed that season: a title raises it by 6 * (prestige / 100)^2, prestige as in fm/exposure.py
(a Champions League 100: +6, a Premier League 85: +4.3, a Brasileirão 68: +2.8, a state title 13: +0.1), a
promotion by 1.5 * (prestige of the new league / 100)^2, and a relegation lowers it by 5 * (prestige of the league
left / 100)^1.5 times (the club's exposure / 60)^2, at most 1.5 (a big club going down is news, a small one is
not: Premier League, exposure 60: -3.9). Over a season the world's titles and its relegations roughly balance;
every season each reputation also drifts 12% back towards where it started, so nothing runs away. The tier decides which clubs
a kit maker courts (KIT_NEED: a top-tier brand only well-exposed clubs) and the reputation what it pays.
The makers in KIT_ANY_CLUB (Joma) court clubs of any size.

A partner whose deal runs out may want another one, the more so the better the club has done lately for its size and
its league: fm/renewals.py.
"""
from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from . import namegen, women

ROOT = Path(__file__).resolve().parents[2]
COMPANIES = ROOT / "data" / "sponsors" / "companies"
KIT_MAKERS = ROOT / "data" / "brands" / "kit_makers.json"
LOGOS = ROOT / "data" / "brands" / "logos"
CLUB_DEALS = ROOT / "data" / "sponsors" / "club_deals.json"   # each club's real kit maker and shirt sponsors
# sponsors and kit makers we have no logo for, swapped for companies of the same country that have one
# (picked from what clubs of the same league and size wear; logo_swaps.tsv lists every swap)
LOGO_SWAPS = ROOT / "data" / "sponsors" / "logo_swaps.json"
LOGO_SWAPS_VERSION = 1
SPONSOR_LOGOS = ROOT / "data" / "brands" / "sponsor_logos" / "manifest.json"   # real sponsors (scripts/sponsor_logos.py)

SLOTS = {"master": 1.0, "back": 0.30, "sleeve": 0.20, "shorts": 0.12}
# Extra spots the user may sell beyond the usual four: they pay little, and more than one clutters the shirt and
# costs replica sales (fm/merch.py, CLUTTER). AI clubs sell them only when they need the money (spots_to_sell).
EXTRA_SLOTS = {"lowback": 0.09, "shoulder": 0.07, "hem": 0.08, "side": 0.05, "shorts_back": 0.05, "nape": 0.04, "socks": 0.03}
ALL_SLOTS = {**SLOTS, **EXTRA_SLOTS}
SLOT_LABELS = {"master": "Master (front)", "back": "Back", "sleeve": "Sleeve", "shorts": "Shorts",
               "kit": "Kit supplier", "shoulder": "Shoulder", "hem": "Hem (lower front)", "side": "Side of the shirt",
               "shorts_back": "Shorts (back)", "nape": "Nape", "socks": "Socks", "lowback": "Lower back"}
FRONT_AND_BACK = "Front and back"
# One company on both sides of the shirt (Banrisul at Grêmio and Internacional, Red Bull at Bragantino, Snapdragon at
# Manchester United): the chance that a front offer asks for the back too while both are free, and that the company on
# one side offers for the other when that one is free.
FRONT_BACK = 0.25
OTHER_SIDE = {"master": "back", "back": "master"}
# The chance that an AI club in good health sells each usual spot: when its real shirt is not known, when that shirt
# has the spot sold, and when it has it empty (about what the 700 real shirts of club_deals.json show).
SPOT_HABIT = {"master": (0.95, 0.99, 0.75), "sleeve": (0.60, 0.92, 0.20), "back": (0.55, 0.92, 0.20),
              "shorts": (0.35, 0.90, 0.12)}
LOW_BACK_HABIT = 0.85          # the same for the lower back, for the clubs whose real shirt has a sponsor there
HABIT_YEARS = 4                # a club thinks again about its shirt every so many seasons
MARKET = {"England": 1.0, "Spain": 1.0, "Germany": 1.0, "Italy": 0.95, "France": 0.9, "USA": 1.1,
          "Saudi Arabia": 1.0, "Brazil": 1.0, "Portugal": 0.7, "Netherlands": 0.8, "Turkey": 0.75, "Japan": 0.85,
          "Mexico": 0.8, "Argentina": 0.5, "Belgium": 0.7, "Scotland": 0.7, "Qatar": 0.9, "China": 0.8,
          "Russia": 0.6, "Switzerland": 0.8, "Australia": 0.7, "South Korea": 0.7, "Colombia": 0.45,
          "Chile": 0.45, "Uruguay": 0.4, "Peru": 0.4, "Paraguay": 0.35, "Ecuador": 0.4, "Bolivia": 0.3,
          "Venezuela": 0.25, "South Africa": 0.4, "Egypt": 0.35, "Morocco": 0.35, "Iceland": 0.35, "Faroe Islands": 0.25,
          "Greenland": 0.12, "Madagascar": 0.12}
MARKET_DEFAULT = 0.4
DIVISION = {1: 1.0, 2: 0.75, 3: 0.55, 4: 0.4, 5: 0.32, 6: 0.25}
STATE_ONLY = 0.3
KIT_SHARE = 0.45      # kit deals relative to a master deal of the same club
KIT_BASE_REP = {"Nike": 95, "Adidas": 95, "Puma": 86, "New Balance": 74, "Under Armour": 70, "Umbro": 66,
                "Kappa": 64, "Castore": 60, "Macron": 60, "Le Coq Sportif": 60, "Hummel": 58, "Joma": 58,
                "Mizuno": 58, "Asics": 58, "Reebok": 56, "Lotto": 54, "Diadora": 54, "Penalty": 52, "Fila": 50,
                "Erreà": 50, "Kelme": 50, "Jako": 48, "Topper": 46, "Uhlsport": 46, "Charly": 45, "Athleta": 44,
                "Capelli Sport": 42, "Meyba": 42, "Volt Sport": 42, "Select": 40, "Craft": 40, "O'Neills": 40,
                "Givova": 38}
KIT_TIERS = ((85, 5), (70, 4), (55, 3), (40, 2))
KIT_NEED = {5: 55, 4: 42, 3: 28, 2: 12, 1: 0}     # the exposure a club needs before a kit maker of that tier courts it
KIT_ANY_CLUB = {"Joma"}     # makers that dress small clubs too, whatever their own tier (the pay still follows the club)
KIT_REVERT = 0.12                                   # each season, this share of the way back to the starting reputation
KIT_STEP_CAP = 8.0                                  # most a reputation moves in one season from results


def kit_tier(rep: float) -> int:
    return next((t for floor, t in KIT_TIERS if rep >= floor), 1)


def kit_pay(rep: float) -> float:
    """What a kit maker's name adds to its offers: x0.74 at reputation 30, x0.98 at 60, x1.26 at 95."""
    return 0.5 + 0.008 * rep


@dataclass
class Contract:
    kind: str                      # "sponsor" or "kit"
    slot: str                      # master/back/sleeve/shorts/kit
    partner: str
    partner_country: str
    start: int                     # first season
    years: int
    annual: float
    title_bonus: float
    continental_bonus: float
    club_exit_fee: float
    partner_exit_fee: float
    relegation_cut: Optional[float]
    real_company: bool = False
    logo: Optional[str] = None
    paid: float = 0.0
    status: str = "active"         # active / ended / broken_by_club / broken_by_partner
    id: str = field(default="")
    renews: float = 0.0            # a renewal (fm/renewals.py): what the partner's last deal paid a year
    also: str = ""                 # a second spot the same deal covers: "back", on a front-and-back deal

    def end(self) -> int:
        return self.start + self.years - 1

    def label(self) -> str:
        return FRONT_AND_BACK if getattr(self, "also", "") else SLOT_LABELS[self.slot]

    def front_value(self) -> float:
        """What the deal pays a year for its main spot alone: front-and-back offers compare with the others by it."""
        return self.annual / (1.0 + ALL_SLOTS[self.also]) if getattr(self, "also", "") else self.annual

    def remaining_value(self, year: int, month: int) -> float:
        years_left = self.end() - year + (12 - month + 1) / 12.0
        return max(0.0, years_left * self.annual)


# ------------------------------------------------------------------------------------------ international partners
INTERNATIONAL = ROOT / "data" / "sponsors" / "international.txt"
LOCALS = ROOT / "data" / "sponsors" / "local.txt"          # regional companies, with their home states or cities
MUSIC_ACTS = ROOT / "data" / "sponsors" / "music.txt"      # bands and artists, with their home cities
MUSIC = "music"                                            # their sector
REGIONS = {
    "europe": {"England", "Scotland", "Wales", "Republic of Ireland", "Spain", "Portugal", "France", "Italy", "Germany",
               "Netherlands", "Belgium", "Switzerland", "Austria", "Denmark", "Norway", "Sweden", "Finland", "Poland",
               "Czechia", "Slovakia", "Slovenia", "Hungary", "Croatia", "Serbia", "Bosnia and Herzegovina", "Greece",
               "Turkey", "Ukraine", "Russia", "Israel", "Iceland", "Faroe Islands"},
    "latam": {"Brazil", "Argentina", "Uruguay", "Paraguay", "Chile", "Bolivia", "Peru", "Colombia", "Venezuela",
              "Ecuador", "Mexico", "Panama", "Costa Rica"},
    "namerica": {"USA", "Canada", "Mexico"},
    "asia": {"Japan", "China", "South Korea", "India", "Saudi Arabia", "Qatar", "United Arab Emirates", "Iran"},
    "mena": {"Saudi Arabia", "Qatar", "United Arab Emirates", "Iran", "Egypt", "Morocco", "Tunisia", "Algeria"},
    "africa": {"South Africa", "Egypt", "Morocco", "Tunisia", "Algeria", "Senegal", "DR Congo", "Ivory Coast",
               "Nigeria", "Cameroon", "Mali", "Madagascar"},
    "oceania": {"Australia", "New Zealand"},
}
REGIONS["americas"] = REGIONS["latam"] | REGIONS["namerica"]
HOME_ALIASES = {"UK": {"England", "Scotland", "Wales"}}
# where a club's exposure must be for a brand of each size to offer (5 = household names: only the very top)
SIZE_NEED = {5: 66.0, 4: 56.0, 3: 46.0, 2: 37.0, 1: 30.0}
SIZE_PAY = {5: 1.15, 4: 1.08, 3: 1.03, 2: 1.0, 1: 1.0}
# the most a company of each size spends on a front-of-shirt deal a year (other slots: their share of it)
SIZE_CAP = {5: 1e9, 4: 60e6, 3: 20e6, 2: 6e6, 1: 1.5e6}
_INTL: dict = {}


def international() -> dict:
    """{name: {name, home, sector, size, reach (set of countries) or None for global}}, read once."""
    if "by_name" in _INTL:
        return _INTL["by_name"]
    out, sector = {}, None
    try:
        text = INTERNATIONAL.read_text(encoding="utf-8")
    except OSError:
        text = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("# "):
            continue
        if line.startswith("## "):
            sector = line[3:].strip()
            continue
        parts = [x.strip() for x in line.split("|")]
        if len(parts) != 4:
            continue
        name, home, reach, size = parts
        countries, glob = set(), False
        for tok in (t.strip() for t in reach.split(",")):
            if tok == "global":
                glob = True
            elif tok in REGIONS:
                countries |= REGIONS[tok]
            else:
                countries |= set(x.strip() for x in tok.split("/") if x.strip())
        out[name] = {"name": name, "home": home, "sector": sector, "size": int(size),
                     "reach": None if glob else countries, "homes": HOME_ALIASES.get(home, {home})}
    _read_locals(out)
    _read_music(out)
    _INTL["by_name"] = out
    return out


def _read_locals(out: dict):
    """data/sponsors/local.txt into the catalogue: 'Name | states | size | sector' under a '## Country' line (outside
    Brazil the home city, as in the clubs' data, in place of the states). A name the catalogue already has only gets
    its states. 'city: São Caetano do Sul' (several joined by "/") in place of
    the states: a business of one city, such as a shopping mall or a city hall, for that city's clubs only."""
    try:
        text = LOCALS.read_text(encoding="utf-8")
    except OSError:
        return
    country = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            country = line[3:].strip()
        if not line or line.startswith("#"):
            continue
        parts = [x.strip() for x in line.split("|")]
        if len(parts) != 4 or not country:
            continue
        name, states, size, sector = parts
        cities = None
        if states.startswith("city:"):
            cities, states = {x.strip() for x in states[5:].split("/") if x.strip()}, "all"
        states = None if states == "all" else {x.strip() for x in states.split("/") if x.strip()}
        c = out.setdefault(name, {"name": name, "home": country, "sector": sector, "size": int(size),
                                  "reach": {country}, "homes": {country}})
        c["states"], c["cities"], c["regional"] = states, cities, True


def _read_music(out: dict):
    """data/sponsors/music.txt into the catalogue: 'Name | city | size' under a '## Country' line ("all": no city of
    ours). They sponsor like local companies at home; those of WORLD_ACT size or more also sponsor clubs abroad."""
    try:
        text = MUSIC_ACTS.read_text(encoding="utf-8")
    except OSError:
        return
    country = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            country = line[3:].strip()
        if not line or line.startswith("#"):
            continue
        parts = [x.strip() for x in line.split("|")]
        if len(parts) != 3 or not country or parts[0] in out:
            continue
        name, city, size = parts[0], parts[1], int(parts[2])
        world = size >= WORLD_ACT
        out[name] = {"name": name, "home": country, "sector": MUSIC, "size": size, "world": world,
                     "reach": None if world else {country}, "homes": {country}, "cities": None, "regional": True,
                     "states": None if city == "all" else {city}}


# Local companies: those of the catalogue that work in one country only. They court clubs far smaller than an
# international brand of their size would (LOCAL_NEED), those of the club's own state first, and make up most of a
# small club's offers (local_share). Parties, gangs, jokes and adult sites keep to the usual SIZE_NEED.
LOCAL_NEED = {1: 0.0, 2: 5.0, 3: 25.0, 4: 56.0, 5: 66.0}
WORLD_ACT = 3              # bands and artists from this size on also sponsor clubs of other countries
MUSIC_LOCAL = 0.25         # the share of a club's local offers that come from bands and artists of its country
MUSIC_ABROAD = 0.10        # the same for the international offers and the famous ones
FAVOURITES = {"IMPA": 4.0}   # local companies the user wants to meet more often: this many times the usual weight
NOT_LOCAL_SECTORS = {"fictional", "adult and dating", "leagues, games and institutions"}


def is_local(c: dict) -> bool:
    return bool(c.get("regional")) or (c["reach"] is not None and c["reach"] <= c["homes"]
                                       and c["sector"] not in NOT_LOCAL_SECTORS)


def need(c: dict) -> float:
    """The exposure a club needs before this company makes it an offer."""
    return (LOCAL_NEED if is_local(c) else SIZE_NEED)[c["size"]]


def from_state(c: Optional[dict], state: Optional[str], city: Optional[str] = None) -> bool:
    """Is this a company of the club's own state or city? (It may sponsor clubs of the whole country all the same.)"""
    homes = (c or {}).get("states") or ()
    return bool((state and state in homes) or (city and city in homes))


def local_tag(name: str, club) -> Optional[str]:
    """For the Sponsors page: None if not a local company of the club's country; else its home states ("RJ"),
    or "" for a nationwide company; the city of a business of one city."""
    c = international().get(name)
    if not c or club.country not in c["homes"] or not is_local(c):
        return None
    if c.get("cities"):
        return club.city if club.city in c["cities"] else sorted(c["cities"])[0]
    return ", ".join(sorted(c.get("states") or ()))


def local_share(exposure: float) -> float:
    """The chance that an offer that is not international comes from a real local company of the catalogue: four in
    five up to exposure 30, falling to one in five at 65."""
    return max(0.2, min(0.8, 0.8 - 0.6 * (exposure - 30.0) / 35.0))


def courts(c: dict, exposure: float, near: bool) -> bool:
    """Would this local company sponsor a club this exposed? A band also plays for the small clubs of its own city."""
    return need(c) <= exposure or (near and c["sector"] == MUSIC)


def local_pool(country: str, state: Optional[str], exposure: float, taken=(), city: Optional[str] = None) -> list:
    """[(company, weight)] of the local companies that would court this club: any of the country's, those of its own
    state or city three times as often, and those of its own stature first. A business of one city courts that city's
    clubs only, as often as a company of the state. Bands and artists together weigh MUSIC_LOCAL of the whole."""
    key = ("local", country, state, city)
    if key not in _INTL:
        home = ("local", country)
        if home not in _INTL:
            _INTL[home] = [c for c in international().values() if country in c["homes"] and is_local(c)]
        _INTL[key] = [(c, (3.0 if c.get("cities") or from_state(c, state, city) else 1.0) * FAVOURITES.get(c["name"], 1.0))
                      for c in _INTL[home]
                      if not c.get("cities") or city in c["cities"]]
    pref = max(1.0, min(3.0, 1.0 + (exposure - 20.0) / 20.0))
    firms, acts = [], []
    for c, w in _INTL[key]:
        if c["name"] not in taken and courts(c, exposure, w > 1.0):
            (acts if c["sector"] == MUSIC else firms).append((c, w * 0.5 ** abs(c["size"] - pref)))
    return firms + music_share(firms, acts, MUSIC_LOCAL)


def music_share(firms: list, acts: list, share: float) -> list:
    """The acts, their weights scaled so that together they make up this share of the pool."""
    a, f = sum(w for _, w in acts), sum(w for _, w in firms)
    if not a or not f:
        return acts
    k = f * share / (1.0 - share) / a
    return [(c, w * k) for c, w in acts]


def local_chance(exposure: float, companies: int) -> float:
    """local_share, less where the catalogue has only a few local companies (so they are not on every shirt)."""
    return local_share(exposure) * min(1.0, companies / 12.0)


def sector_of(name: str):
    c = international().get(name)
    return c["sector"] if c else None


def allowed(company: dict, country: str, slot: str = None) -> bool:
    """May this company sponsor a club of this country? Only its reach decides: no restrictions of law, content
    or politics."""
    if company["reach"] is not None and country not in company["reach"] and country not in company["homes"]:
        return False
    return True


def intl_share(exposure: float) -> float:
    """The share of a club's offers that come from international companies."""
    return max(0.0, min(0.75, (exposure - 30.0) / 55.0))


def taken_by(club) -> set:
    """The companies already on the club's shirt (active deals): each has one spot. Rivals may share a shirt."""
    return {k.partner for k in club.contracts if k.status == "active" and k.kind == "sponsor"}


def small_club_log_boost(exposure: float) -> float:
    """Small clubs: local companies still pay real money (x24 at exposure 5, fading to x1 at 60)."""
    return 1.3 * max(0.0, 60.0 - max(0.0, exposure)) / 45.0


def migrate_small_club_deals(g):
    """Older saves: deals signed before the small-club boost are raised by it, once."""
    if getattr(g, "deals_boosted", False):
        return
    fields = ("annual", "title_bonus", "continental_bonus", "club_exit_fee", "partner_exit_fee")
    for club in g.w.clubs.values():
        k = 10 ** small_club_log_boost(club.exposure)
        if k <= 1.0001:
            continue
        for ct in club.contracts:
            if ct.status == "active":
                for f in fields:
                    if getattr(ct, f, None):
                        setattr(ct, f, round(getattr(ct, f) * k, -2))
    g.deals_boosted = True
    if g.user:
        g.refresh_offers()


def logo_swaps() -> dict:
    if "swaps" not in _INTL:
        try:
            _INTL["swaps"] = json.load(open(LOGO_SWAPS, encoding="utf-8"))
        except (OSError, ValueError):
            _INTL["swaps"] = {}
    return _INTL["swaps"]


def apply_logo_swaps(market):
    """The real deals and company pools without the names we have no logo for (data/sponsors/logo_swaps.json):
    a deal's partner becomes its stand-in (or no deal, when the name was table debris), and pool names without a
    logo are no longer offered."""
    sw = logo_swaps()
    for cid, slots in (sw.get("deals") or {}).items():
        d = market.club_deals.get(cid)
        if d is not None:
            market.club_deals[cid] = dict(d, **slots)
    for country, names in (sw.get("drop") or {}).items():
        gone = set(names)
        if country in market.companies:
            market.companies[country] = [c for c in market.companies[country] if c["name"] not in gone]
    market.logo_swaps_version = LOGO_SWAPS_VERSION


def migrate_logo_swaps(g):
    """Older saves, once: the saved market gets the swaps, and every running deal (and open offer) with a partner
    we have no logo for moves to its stand-in, on the same terms."""
    m = getattr(g, "market", None)
    if m is None or getattr(m, "logo_swaps_version", 0) >= LOGO_SWAPS_VERSION:
        return
    sw = logo_swaps()
    deals, names = sw.get("deals") or {}, sw.get("names") or {}
    original = {cid: dict(d) for cid, d in m.club_deals.items()}
    apply_logo_swaps(m)

    def stand_in(club, k):
        new = None
        if club is not None:
            if k.slot in deals.get(club.id, {}) and clean_partner(original.get(club.id, {}).get(k.slot)) == k.partner:
                new = deals[club.id][k.slot]
            new = new or (names.get(club.country) or {}).get(k.partner)
        return new

    def swap(club, k):
        new = stand_in(club, k)
        if new and new != k.partner and not m.logo(k.partner):
            old = k.partner
            k.partner, k.logo = new, m.logo(new)
            k.real_company = True
            if k.kind == "kit":                         # the reputation built so far goes with the shirts
                reps = m.kit_reps()
                if old in reps and new not in reps:
                    reps[new] = reps.pop(old)
    for club in g.w.clubs.values():
        for k in club.contracts:
            if k.status == "active":
                swap(club, k)
    user = g.w.clubs.get(g.user) if getattr(g, "user", None) else None
    for offers in (getattr(g, "offers", None) or {}).values():
        for k in offers or []:
            swap(user, k)


def base_value(exposure: float, country: str, division_factor: float) -> float:
    x = max(0.0, exposure)
    log10 = 0.067 * min(x, 70.0) + 0.01 * max(0.0, x - 70.0)
    log10 += small_club_log_boost(x)
    return 1000.0 * 10 ** log10 * MARKET.get(country, MARKET_DEFAULT) * division_factor


# list artefacts in the company pools that are not companies (shirt-colour captions, 'Economy of X', markup)
NOT_A_COMPANY = re.compile(r"^(\d+º|\d+ª)|^camisa\b|uniforme|^economy of|^mining industry|^masters?:|"
                           r"^material esportivo|color:|\||^list of|superintenden|stock exchange|bolsa de valores|"
                           r"^ministry|^minist[eé]rio|^ministerio|central bank|^banco central|securities commission", re.I)


def clean_partner(name):
    """A sponsor name as written in a Wikipedia kit table, without leftover markup; None when it is not a name
    at all (table attributes, a person's link)."""
    if not name:
        return None
    n = re.sub(r"^\s*nowrap\s*\|\s*", "", name)
    n = re.sub(r"\[\[[^\]]*\]?\]?|<.*$", "", n).strip()
    if not n or "=" in n or '"' in n or "|" in n or len(n) > 60:
        return None
    return n


# kit-maker logos that are an opaque picture (a badge, a square), not a transparent mark: drawn as they are on the
# shirt; every other kit-maker's mark is drawn white on a dark shirt and black on a light one (fm/web/static/kit.js)
OPAQUE_LOGOS = {"lotto", "walon"}


def mono_logo(brand: str) -> bool:
    b = (clean_partner(brand) or brand or "").lower().replace(" ", "_").replace("/", "_")
    if not b or b in OPAQUE_LOGOS:
        return False
    return (LOGOS / f"{b}.png").exists() or (LOGOS / f"{b}.svg").exists()


class Market:
    """Company pools per country and kit brands, loaded once."""

    def __init__(self):
        self.companies: dict[str, list] = {}
        if COMPANIES.exists():
            for f in COMPANIES.glob("*.json"):
                d = json.load(open(f, encoding="utf-8"))
                self.companies[d["country"]] = [c for c in d["companies"]
                                                if len(c["name"]) > 1 and not NOT_A_COMPANY.search(c["name"])]
        self.kit_makers = json.load(open(KIT_MAKERS, encoding="utf-8"))[:35] if KIT_MAKERS.exists() else \
            [{"name": n, "clubs": 0} for n in ("Adidas", "Nike", "Puma", "Umbro", "Kappa", "Macron", "Joma")]
        # real deals: ledger key -> {kit, master, back, sleeve, shorts} (scripts/club_deals.py)
        self.club_deals = json.load(open(CLUB_DEALS, encoding="utf-8")) if CLUB_DEALS.exists() else {}
        apply_logo_swaps(self)
        self.sponsor_logos = {}
        self._logos_mtime = None
        self._load_sponsor_logos()

    def _load_sponsor_logos(self):
        """(Re)read the sponsor-logo manifest when it changed on disk, so logos found by a running crawl show up
        without restarting the game."""
        try:
            mt = SPONSOR_LOGOS.stat().st_mtime
        except OSError:
            return
        if mt == getattr(self, "_logos_mtime", None) and hasattr(self, "other_logos"):      # not in older saves
            return
        try:
            man = json.load(open(SPONSOR_LOGOS, encoding="utf-8"))
        except ValueError:            # caught mid-write: try again next time
            return
        self._logos_mtime = mt
        self.sponsor_logos = {name: str(SPONSOR_LOGOS.parent.parent / rec["file"]) for name, rec in man.items()
                              if rec.get("file") and (SPONSOR_LOGOS.parent.parent / rec["file"]).exists()}
        # companies with more than one logo: the others, in order (the user picks one per kit, Kit.logo_versions)
        self.other_logos = {name: [str(SPONSOR_LOGOS.parent.parent / f) for f in rec["versions"]
                                   if (SPONSOR_LOGOS.parent.parent / f).exists()]
                            for name, rec in man.items() if rec.get("versions") and name in self.sponsor_logos}

    def logo(self, brand: str) -> Optional[str]:
        """Kit-maker logo (data/brands/logos) or real sponsor logo (data/brands/sponsor_logos), if we have one."""
        brand = clean_partner(brand) or brand
        for ext in ("svg", "png"):
            p = LOGOS / f"{brand.lower().replace(' ', '_').replace('/', '_')}.{ext}"
            if p.exists():
                return str(p)
        self._load_sponsor_logos()
        return self.sponsor_logos.get(brand)

    def logo_versions(self, brand: str) -> list:
        """Every logo we have of this partner, the usual one first (most have one)."""
        first = self.logo(brand)
        return [first] + getattr(self, "other_logos", {}).get(clean_partner(brand) or brand, []) if first else []

    # ---- kit makers: reputation and tier (state kept here, so it is saved with the game)
    def kit_reps(self) -> dict:
        r = getattr(self, "_kit_rep", None)
        if r is None:
            r = self._kit_rep = {}
        return r

    def kit_base(self, name: str) -> float:
        if name in KIT_BASE_REP:
            return float(KIT_BASE_REP[name])
        import math
        n = sum(m.get("clubs", 0) for m in self.kit_makers if (clean_partner(m["name"]) or m["name"]) == name)
        n = max(n, sum(1 for d in self.club_deals.values() if clean_partner(d.get("kit")) == name))
        return min(50.0, 30.0 + 4.0 * math.log2(1 + n))

    def kit_reputation(self, name: str) -> float:
        name = clean_partner(name) or name
        r = self.kit_reps()
        if name not in r:
            r[name] = self.kit_base(name)
        return r[name]

    def kit_brands(self) -> list:
        """Kit makers that look for clubs: the usual 35, plus any other that has risen to tier 2 or above."""
        names = list(dict.fromkeys(clean_partner(m["name"]) or m["name"] for m in self.kit_makers))
        names += [n for n, v in self.kit_reps().items() if n not in names and kit_tier(v) >= 2 and n != "Generic"]
        return names

    def _intl_pool(self, country: str) -> list:
        """[(company, base weight)] of the international companies that reach this country, cached per country."""
        key = ("pool", country)
        if key not in _INTL:
            out = []
            for c in international().values():
                if not allowed(c, country):
                    continue
                if c.get("regional") and not (c.get("world") and country not in c["homes"]):      # local_pool
                    continue
                w = c["size"] ** 1.5 * (2.5 if country in c["homes"] else 1.6 if c["reach"] is not None else 1.0)
                if self.logo(c["name"]):
                    w *= 1.5
                out.append((c, w))
            acts = [x for x in out if x[0]["sector"] == MUSIC]
            out = [x for x in out if x[0]["sector"] != MUSIC]
            _INTL[key] = out + music_share(out, acts, MUSIC_ABROAD)
        return _INTL[key]

    def intl_candidate(self, country: str, exposure: float, rng: random.Random, slot: str = None, taken=None):
        """An international company for this club, or None: brands its size allows, that reach the country and
        may legally sponsor there, not already on the shirt. Bigger brands and
        those at home in the country are likelier; so are those whose logo we have."""
        taken = taken if taken is not None else set()
        pref = max(1.0, min(5.0, (exposure - 25.0) / 10.0))
        pool, weights = [], []
        for c, w in self._intl_pool(country):
            if SIZE_NEED[c["size"]] > exposure or c["name"] in taken:
                continue
            pool.append(c)
            # brands of the club's own stature are the likeliest (a giant club draws giants, a mid club mid-sized ones)
            weights.append(w * 0.45 ** abs(c["size"] - pref))
        if not pool:
            return None
        return rng.choices(pool, weights)[0]

    def last_resort(self, country: str, exposure: float, rng: random.Random, taken: set, near: list) -> tuple:
        """(name, real) when nobody bigger came forward: a real local company whatever the club's size, else a company
        of the country's pool, and a generated name only where the country has no real company left."""
        if near:
            name = rng.choices([c for c, _ in near], [w for _, w in near])[0]["name"]
        else:
            left = [c["name"] for c in self.companies.get(country, []) if c["name"] not in taken
                    and (c["name"] not in international() or need(international()[c["name"]]) <= max(30.0, exposure))]
            if not left:
                return namegen.company_name(country, rng), False
            name = rng.choice(left)
        taken.add(name)
        return name, True

    def sponsor_candidates(self, country: str, exposure: float, rng: random.Random, k: int, slot: str = None,
                           taken=None, state: str = None, city: str = None) -> list:
        """k (name, real) pairs: international companies for exposed clubs (intl_share), real local companies of
        the catalogue, those of the club's state or city first (most of a small club's offers, local_share), real
        companies of the country for exposed clubs (most frequent football sponsors first), and for the rest again local
        companies: names are only generated where no real company is left (last_resort).
        taken: names already on the shirt or already offered; updated."""
        taken = taken if taken is not None else set()
        real = self.companies.get(country, [])
        p_real = max(0.0, min(0.95, (exposure - 15.0) / 40.0))
        out = []
        for _ in range(k):
            if rng.random() < intl_share(exposure):
                c = self.intl_candidate(country, exposure, rng, slot, taken)
                if c:
                    taken.add(c["name"])
                    out.append((c["name"], True))
                    continue
            near = local_pool(country, state, exposure, taken, city)
            if near and rng.random() < local_chance(exposure, len(near) + len(taken)):
                c = rng.choices([c for c, _ in near], [w for _, w in near])[0]
                taken.add(c["name"])
                out.append((c["name"], True))
                continue
            if real and rng.random() < p_real:
                # better-exposed clubs draw from the head of the list (big, frequent sponsors); of up to three
                # draws the first company whose logo we have is taken, so shirts show real logos more often
                span = max(3, int(len(real) * (1.15 - exposure / 100.0)))
                for _try in range(4):
                    c = real[min(len(real) - 1, int(rng.random() ** 1.5 * span))]
                    if c["name"] in taken:
                        continue
                    if self.logo(c["name"]):
                        break
                if c["name"] in taken:
                    out.append(self.last_resort(country, exposure, rng, taken, near))
                    continue
                taken.add(c["name"])
                out.append((c["name"], True))
            else:
                out.append(self.last_resort(country, exposure, rng, taken, near))
        return out

    def kit_candidates(self, country: str, exposure: float, rng: random.Random, k: int) -> list:
        """Kit makers whose tier lets them court a club this exposed, the ones of the club's own level first."""
        tiers = {name: kit_tier(self.kit_reputation(name)) for name in self.kit_brands()}
        # the club's level, or the best tier that exists now if nobody stands that high
        pref = min(next(t for t in (5, 4, 3, 2, 1) if exposure >= KIT_NEED[t]), max(tiers.values(), default=1))
        pool = []
        for name, t in tiers.items():
            if exposure < KIT_NEED[t]:
                if name not in KIT_ANY_CLUB:
                    continue
                t = pref                              # there it is as likely as the makers of the club's own level
            key = ("kitlogo", name)                   # cached: logo files are checked once per brand
            if key not in _INTL:
                _INTL[key] = bool(self.logo(name))
            pool.append([name, 0.35 ** (pref - t) * (1.3 if _INTL[key] else 1.0)])
        out = []
        while pool and len(out) < k:
            x = rng.random() * sum(w for _, w in pool)
            for i, (name, w) in enumerate(pool):
                x -= w
                if x <= 0 or i == len(pool) - 1:
                    out.append(name)
                    pool.pop(i)
                    break
        return out or ["Generic"]


# Asking for new offers again and again: every round within a season is weaker than the last. The value falls by
# ASK_DECAY per round (after 3-4 rounds offers are worth a quarter to a seventh of normal), big real brands give
# way to small ones (the club looks ASK_EXPOSURE_DROP exposure points smaller per round), and only a small,
# halving chance of one decent offer (LUCKY_ASK, then /2 each round) remains.
ASK_DECAY = 0.62
ASK_EXPOSURE_DROP = 9.0
LUCKY_ASK = 0.12


def ask_factor(asks: int, rng: random.Random) -> float:
    if asks <= 0:
        return 1.0
    if rng.random() < LUCKY_ASK * 0.5 ** (asks - 1):
        return rng.uniform(0.85, 1.05)
    return ASK_DECAY ** asks


def make_offer(market: Market, club, slot: str, year: int, division_factor: float, rng: random.Random,
               partner: Optional[tuple] = None, asks: int = 0) -> Contract:
    v = base_value(club.exposure, club.country, division_factor) * ask_factor(asks, rng) * women.econ(club)
    if slot == "kit":
        name = partner[0] if partner else market.kit_candidates(club.country, club.exposure, rng, 1)[0]
        real, logo = True, market.logo(name)
        annual = v * KIT_SHARE * rng.uniform(0.75, 1.3) * kit_pay(market.kit_reputation(name))
        kind = "kit"
    else:
        name, real = partner or market.sponsor_candidates(club.country, club.exposure, rng, 1, slot, taken_by(club),
                                                               club.state, club.city)[0]
        logo = market.logo(name) if real else None
        annual = v * ALL_SLOTS[slot] * rng.uniform(0.7, 1.3)
        ic = international().get(name)
        if ic:                                  # international brands pay a little more, up to what they can spend
            annual *= SIZE_PAY[ic["size"]]
            annual = min(annual, SIZE_CAP[ic["size"]] * ALL_SLOTS[slot] * rng.uniform(0.8, 1.2))
        kind = "sponsor"
    years = rng.choice([1, 2, 2, 3, 3, 4, 5] if kind == "kit" else [1, 1, 2, 2, 3, 4])
    # longer deals pay a little less per year but are safer; exit fees grow with length
    annual *= 1.0 - 0.03 * (years - 1)
    club_fee = round(rng.uniform(0.3, 0.8), 2)
    partner_fee = round(rng.uniform(0.2, 0.6), 2)
    reg = rng.choice([None, 0.25, 0.3, 0.4, 0.5])
    home = international().get(name, {}).get("home") if kind == "sponsor" else None
    return Contract(kind, slot, name, home or club.country, year, years, round(annual, -2),
                    title_bonus=round(annual * rng.uniform(0.1, 0.3), -2),
                    continental_bonus=round(annual * rng.uniform(0.05, 0.15), -2),
                    club_exit_fee=club_fee, partner_exit_fee=partner_fee, relegation_cut=reg,
                    real_company=real, logo=logo)


def active(club, slot: str) -> Optional[Contract]:
    """The running deal on this spot, a front-and-back deal on either side."""
    return next((c for c in club.contracts
                 if c.status == "active" and slot and slot in (c.slot, getattr(c, "also", ""))), None)


def resize(k: Contract, factor: float) -> Contract:
    """The deal with all its yearly sums times this factor."""
    k.annual, k.title_bonus, k.continental_bonus = (round(x * factor, -2)
                                                    for x in (k.annual, k.title_bonus, k.continental_bonus))
    return k


def with_back(k: Contract) -> Contract:
    """A front offer turned into a front-and-back one: paid for both spots."""
    resize(k, 1.0 + ALL_SLOTS["back"])
    k.also = "back"
    return k


def front_only(k: Contract) -> Contract:
    """A front-and-back offer without the back, paid for the front alone."""
    if getattr(k, "also", ""):
        factor = 1.0 / (1.0 + ALL_SLOTS[k.also])
        k.also = ""
        resize(k, factor)
        if k.renews:
            k.renews = round(k.renews * factor, -2)
    return k


def both_sides_free(club) -> bool:
    return not active(club, "master") and not active(club, "back")


def may_sign(club, offer: Contract) -> bool:
    """A company has one spot on the shirt, or the front and the back."""
    if offer.kind != "sponsor" or offer.partner not in taken_by(club):
        return True
    other = active(club, OTHER_SIDE.get(offer.slot, ""))
    return bool(other and other.partner == offer.partner) and not any(
        k.partner == offer.partner and k is not other for k in club.contracts if k.status == "active" and k.kind == "sponsor")


def other_side(market: Market, club, slot: str, year: int, division_factor: float, rng: random.Random,
               asks: int = 0) -> Optional[Contract]:
    """The company on one side of the shirt may offer for the other, until its present deal ends."""
    k = active(club, OTHER_SIDE.get(slot, ""))
    if k is None or not k.real_company or k.end() < year or rng.random() >= FRONT_BACK:
        return None
    o = make_offer(market, club, slot, year, division_factor, rng, (k.partner, True), asks)
    o.years = k.end() - year + 1
    return o


def offers_for(market: Market, club, year: int, division_factor: float, rng: random.Random, per_slot: int = 3,
               asks: int = 0, extras: bool = False, gone=(), slots=None, both: bool = True) -> dict:
    """Offers for every free slot of a club; asks = how many times the club has already asked for new offers
    this season (each round is weaker, see ask_factor); extras: the extra spots too (the user's club);
    gone: companies that make no ordinary offer now (fm/renewals.py); slots: only these spots;
    both: the same company may want the front and the back (FRONT_BACK)."""
    out = {}
    both = both and (slots is None or "back" in slots)
    seen_as = max(0.0, club.exposure - ASK_EXPOSURE_DROP * asks)      # how big the club looks to partners
    taken = taken_by(club) | set(gone)
    for slot in list(SLOTS) + ["kit"] + (list(EXTRA_SLOTS) if extras else []):
        if active(club, slot) or (slots is not None and slot not in slots):
            continue
        if slot == "kit":
            brands = market.kit_candidates(club.country, seen_as, rng, per_slot + len(gone))
            brands = ([b for b in brands if b not in gone] or brands)[:per_slot]
            out[slot] = [make_offer(market, club, slot, year, division_factor, rng, (b, True), asks) for b in brands]
        else:
            cands = market.sponsor_candidates(club.country, seen_as, rng, per_slot, slot, taken, club.state, club.city)
            out[slot] = [make_offer(market, club, slot, year, division_factor, rng, c, asks) for c in cands]
            if both:
                front_and_back(club, slot, out[slot], rng)
                same = other_side(market, club, slot, year, division_factor, rng, asks)
                if same and same.partner not in gone:
                    out[slot] = [same] + out[slot][:max(1, per_slot - 1)]
    return out


def front_and_back(club, slot: str, offers: list, rng: random.Random):
    """Some of the front offers ask for the back too (when both are free)."""
    if slot == "master" and both_sides_free(club):
        for o in offers:
            if rng.random() < FRONT_BACK:
                with_back(o)


# Looking for sponsors by category: the user picks a sector, and every free sponsor spot gets offers from that
# sector's companies (the international catalogue's sectors, plus LOCAL: the country's own businesses). Each
# sector tires on its own: the n-th search of a sector in a season is valued like the n-th round of asking.
LOCAL = "local businesses"


def sector_pool(market: Market, club, sector: str, exposure: float) -> list:
    """[(name, weight)] of the companies of this sector that would court this club now (size, reach), not already
    on its shirt. LOCAL: the companies of the country itself, those of the club's state or city first."""
    taken = taken_by(club)
    if sector == LOCAL:
        near = [(c["name"], w) for c, w in local_pool(club.country, club.state, exposure, taken, club.city)]
        real = [c["name"] for c in market.companies.get(club.country, []) if not sector_of(c["name"])]
        if exposure < 15.0:
            return near
        return near + [(n, (1.0 if market.logo(n) else 0.6) / (1 + i) ** 0.5) for i, n in enumerate(real) if n not in taken]
    pref = max(1.0, min(5.0, (exposure - 25.0) / 10.0))
    out = {c["name"]: w * 0.45 ** abs(c["size"] - pref) for c, w in market._intl_pool(club.country)
           if c["sector"] == sector and SIZE_NEED[c["size"]] <= exposure and c["name"] not in taken}
    for c, w in local_pool(club.country, club.state, exposure, taken, club.city):
        if c["sector"] == sector:
            out[c["name"]] = max(w * 4.0, out.get(c["name"], 0.0))
    return list(out.items())


def sector_menu(market: Market, club) -> list:
    """[{sector, companies}] for the category picker: how many companies of each sector would make an offer."""
    secs = [LOCAL, *dict.fromkeys(c["sector"] for c in international().values())]
    return [{"sector": sec, "companies": len(sector_pool(market, club, sec, club.exposure))} for sec in secs]


def sector_offers(market: Market, club, sector: str, year: int, division_factor: float, rng: random.Random,
                  asks: int = 0, per_slot: int = 3, extras: bool = True, gone=()) -> dict:
    """Offers from this sector for every free sponsor spot (the kit is left alone). Companies are drawn without
    repeats while the sector has enough of them; LOCAL generates names only in a country without real ones."""
    pool = [x for x in sector_pool(market, club, sector, club.exposure) if x[0] not in gone]
    left = list(pool)
    out = {}
    for slot in list(SLOTS) + (list(EXTRA_SLOTS) if extras else []):
        if active(club, slot):
            continue
        names = []
        for _ in range(per_slot):
            if sector == LOCAL and not pool:
                names.append((namegen.company_name(club.country, rng), False))
                continue
            if not left:
                left = [x for x in pool if x[0] not in {n for n, _ in names}]
            if not left:
                break
            i = rng.choices(range(len(left)), [w for _, w in left])[0]
            names.append((left.pop(i)[0], True))
        if names:
            out[slot] = [make_offer(market, club, slot, year, division_factor, rng, n, asks) for n in names]
            front_and_back(club, slot, out[slot], rng)
    return out


def drop_clashing(offers: dict, club) -> dict:
    """Open offers that can no longer be signed (the company is already on the shirt, the spot is sold) are withdrawn;
    a front-and-back offer whose back is sold stays for the front alone."""
    for slot in list(offers):
        offers[slot] = [] if active(club, slot) else [o for o in offers[slot] if may_sign(club, o)]
        for o in offers[slot]:
            if getattr(o, "also", "") and active(club, o.also):
                front_only(o)
        if not offers[slot]:
            del offers[slot]
    return offers


def real_deals(market: Market, club, year: int, division_factor: float, rng: random.Random, uid):
    """At the start of a career: the club's real kit maker and shirt sponsors (data/sponsors/club_deals.json),
    each on a deal with 1-3 seasons left, valued like any offer to this club."""
    d = real_shirt(market, club)
    if not d:
        return
    for slot in ("kit", "master", "back", "sleeve", "shorts", "lowback"):
        name = lower_back(market, d) if slot == "lowback" else clean_partner(d.get(slot))
        if not name or active(club, slot):
            continue
        k = make_offer(market, club, slot, year, division_factor, rng, (name, True))
        k.years = rng.choice([1, 2, 2, 3])
        if slot == "master" and clean_partner(d.get("back")) == name:
            with_back(k)
        sign(club, k, uid())


def real_shirt(market: Market, club) -> dict:
    """The club's real kit maker and sponsors (data/sponsors/club_deals.json), or {}; a women's team: its club's."""
    deals = getattr(market, "club_deals", None) or {}
    return deals.get(club.id) or deals.get(getattr(club, "base", None) or "") or {}


def lower_back(market: Market, d: dict) -> Optional[str]:
    """The sponsor on the lower back of a real shirt: the second one the data gives for its back, if we have its logo."""
    on = {clean_partner(d.get(s)) for s in SLOTS}
    for x in d.get("other") or ():
        where, _, name = x.partition(": ")
        name = clean_partner(name)
        if where == "back" and name and name not in on and market.logo(name):
            return name
    return None


def sells_spot(market: Market, club, slot: str, year: int) -> bool:
    """Does this AI club, in good health, look for a sponsor for this spot? Its own habit, the same for HABIT_YEARS
    seasons (SPOT_HABIT). The save's dice are left alone."""
    d = real_shirt(market, club)
    known = any(clean_partner(d.get(s)) for s in SLOTS)
    if slot == "lowback":
        p = LOW_BACK_HABIT if known and lower_back(market, d) else 0.0
    elif slot not in SPOT_HABIT:
        return slot == "kit"
    else:
        unknown, sold, empty = SPOT_HABIT[slot]
        p = unknown if not known else sold if clean_partner(d.get(slot)) else empty
    spell = (year + random.Random(f"shirt {club.id}").randrange(HABIT_YEARS)) // HABIT_YEARS
    return random.Random(f"{club.id} {slot} {spell}").random() < p


def spots_for_sale(market: Market, club, year: int, short: bool) -> list:
    """The spots an AI club sells this season besides the extras it sells for money: the kit, and the usual four by
    its habits, all of them when it is short of money."""
    return ["kit"] + [s for s in (*SLOTS, "lowback") if (short and s in SLOTS) or sells_spot(market, club, s, year)]


def sign(club, contract: Contract, uid: str):
    contract.id = uid
    club.contracts.append(contract)


def break_by_club(club, contract: Contract, year: int, month: int) -> float:
    fee = round(contract.club_exit_fee * contract.remaining_value(year, month), -2)
    club.money -= fee
    contract.status = "broken_by_club"
    return fee


def monthly_income(club) -> float:
    total = sum(c.annual / 12.0 for c in club.contracts if c.status == "active")
    for c in club.contracts:
        if c.status == "active":
            c.paid += c.annual / 12.0
    club.money += total
    return total


def season_end(club, year: int, won_title: bool, continental: bool, relegated: bool, rng: random.Random) -> list:
    """Bonuses, expiries and partner decisions at the end of a season. Returns news lines."""
    news = []
    for c in club.contracts:
        if c.status != "active":
            continue
        if won_title and c.title_bonus:
            club.money += c.title_bonus
            news.append(f"{c.partner} pays a title bonus of €{c.title_bonus:,.0f}.")
        if continental and c.continental_bonus:
            club.money += c.continental_bonus
        if relegated:
            if c.relegation_cut is not None:
                c.annual = round(c.annual * (1 - c.relegation_cut), -2)
                news.append(f"{c.partner}: relegation clause cuts the deal by {c.relegation_cut:.0%}.")
            elif c.end() > year:
                # no cut agreed: the partner may walk away; it then pays its exit fee
                if rng.random() < 0.5:
                    fee = round(c.partner_exit_fee * c.remaining_value(year + 1, 1), -2)
                    club.money += fee
                    c.status = "broken_by_partner"
                    news.append(f"{c.partner} ends its deal after the relegation and pays €{fee:,.0f}.")
        if c.status == "active" and c.end() <= year:
            c.status = "ended"
            news.append(f"The deal with {c.partner} ({c.label()}) has ended.")
    return news


# How short of money an AI club must be to sell extra spots: its money, in years of wages, and how many it sells.
SHORT_OF_MONEY = ((0.0, 7), (0.1, 4), (0.25, 2), (0.5, 1))


def spots_to_sell(money: float, wages: float) -> int:
    """How many extra spots (EXTRA_SLOTS) an AI club wants on its shirt: none with half a year of wages in the bank,
    more the less it has, all seven in debt. They pay little and clutter the shirt, so only need makes it sell them."""
    if money < 0:
        return SHORT_OF_MONEY[0][1]
    return next((n for years, n in SHORT_OF_MONEY if money < years * wages), 0)


def ai_extras(market: Market, club, year: int, division_factor: float, rng: random.Random, uid, wages: float,
              at_most: int = 7, back=None) -> int:
    """An AI club short of money sells extra spots, the best-paid first, for this season or the next one too, so that
    it can clear its shirt when it is better off; any of the usual four it has left empty go first. back: the renewals
    on offer, slot -> Contract. Returns how many it sold now."""
    extra = spots_to_sell(club.money, wages)
    empty = [x for x in SLOTS if not active(club, x)] if extra else []
    spots = empty + sorted(EXTRA_SLOTS, key=lambda x: -EXTRA_SLOTS[x])
    have = sum(1 for x in EXTRA_SLOTS if active(club, x))
    want = min(at_most, len(empty) + extra - have)
    sold = 0
    for slot in spots:
        if sold >= want:
            break
        if active(club, slot):
            continue
        k = (back or {}).get(slot)
        if k is None or k.partner in taken_by(club):
            k = make_offer(market, club, slot, year, division_factor, rng)
        k.years = min(k.years, 2)
        sign(club, k, uid())
        sold += 1
    return sold


def ai_fill(market: Market, club, year: int, division_factor: float, rng: random.Random, uid, wages: float = None,
            back: dict = None, gone=()):
    """AI clubs take the best offer for every slot they sell (spots_for_sale), and sell extra spots if their money is
    short of their yearly wages (when given). back: the renewals on offer, slot -> Contract: taken unless another offer
    pays more; gone: the partners that leave."""
    back = back or {}
    busy = set(gone) | {k.partner for k in back.values()}
    sells = spots_for_sale(market, club, year, wages is not None and spots_to_sell(club.money, wages) > 0)
    if "back" not in sells:
        for k in back.values():
            front_only(k)
    for slot, offers in offers_for(market, club, year, division_factor, rng, per_slot=2, gone=busy, extras=True,
                                   slots=sells, both="back" not in back).items():
        if active(club, slot):                 # (the front deal took the back too)
            continue
        offers = [o for o in offers if may_sign(club, o)]
        k = back.get(slot)
        if k is not None and getattr(k, "also", "") and active(club, k.also):
            front_only(k)
        if not offers and k is None:
            continue
        best = max(offers, key=Contract.front_value, default=k)
        if k is not None and k.front_value() >= best.front_value():
            best = k
        sign(club, best, uid())
    if wages is not None:
        ai_extras(market, club, year, division_factor, rng, uid, wages, back=back)


def ai_in_debt(g):
    """Every month: an AI club in debt sells one more extra spot, while it has any left."""
    from . import finance
    for c in g.w.clubs.values():
        if c.money < 0 and c.id != g.user:
            ai_extras(g.market, c, g.year, g.division_factor(c.id), g.rng, g.uid, finance.wage_bill(g, c.id), at_most=1)


SPOTS_VERSION = 1


def migrate_spots(g):
    """Older saves, once: every AI club had all four usual spots sold and no company had two. Those in good health give
    up the spots they would not sell (sells_spot), some front sponsors take the back too, and the user gets offers for
    the lower back."""
    from . import finance
    if getattr(g, "spots_version", 0) >= SPOTS_VERSION or getattr(g, "market", None) is None:
        return
    rng = random.Random(f"spots {g.year}")               # the save's own dice are left alone
    for club in g.w.clubs.values():
        if club.id == g.user:
            continue
        if not spots_to_sell(club.money, finance.wage_bill(g, club.id)):
            for slot in SLOTS:
                k = active(club, slot)
                if k and not sells_spot(g.market, club, slot, g.year):
                    k.status = "ended"
                    k.years = max(1, g.year - k.start)
        front, rear = active(club, "master"), active(club, "back")
        if front and rear and front is not rear and front.real_company and rng.random() < FRONT_BACK:
            rear.status = "ended"
            rear.years = max(1, g.year - rear.start)
            with_back(front)
        if sells_spot(g.market, club, "lowback", g.year) and not active(club, "lowback"):
            sign(club, make_offer(g.market, club, "lowback", g.year, g.division_factor(club.id), rng), g.uid())
    user = g.w.clubs.get(g.user) if g.user else None
    if user is not None and not active(user, "lowback"):
        g.offers.update(offers_for(g.market, user, g.year, g.division_factor(user.id), rng,
                                   asks=getattr(g, "offer_asks", 0), extras=True, slots=["lowback"]))
    g.spots_version = SPOTS_VERSION


REAL_NAMES_VERSION = 1


def migrate_real_names(g):
    """Older saves, once: the running deals of the AI clubs with invented companies, and the user's open offers from
    them, go to real ones on the same terms. The deals the user has signed stay as they are."""
    m = getattr(g, "market", None)
    if m is None or getattr(g, "real_names_version", 0) >= REAL_NAMES_VERSION:
        return
    rng = random.Random(f"real names {g.year}")          # the save's own dice are left alone

    def rename(club, k, taken):
        if k.kind != "sponsor" or k.real_company or m.logo(k.partner):
            return
        near = local_pool(club.country, club.state, club.exposure, taken, club.city)
        name, real = m.last_resort(club.country, club.exposure, rng, taken, near)
        if real:
            k.partner, k.logo, k.real_company = name, m.logo(name), True
            k.partner_country = international().get(name, {}).get("home") or club.country
    for club in g.w.clubs.values():
        if club.id == getattr(g, "user", None):
            continue
        taken = taken_by(club)
        for k in club.contracts:
            if k.status == "active":
                rename(club, k, taken)
    user = g.w.clubs.get(g.user) if getattr(g, "user", None) else None
    if user is not None:
        for offers in (getattr(g, "offers", None) or {}).values():
            taken = taken_by(user) | {k.partner for k in offers or []}
            for k in offers or []:
                rename(user, k, taken)
    g.real_names_version = REAL_NAMES_VERSION


def kit_season(market: Market, clubs, titles: dict, relegations: dict, promotions: dict) -> list:
    """End of season: every kit maker's reputation moves with the clubs it dressed this season.
    titles: club id -> [prestige of each title it won]; relegations / promotions: club id -> prestige of the league
    it fell from / rose to. Returns [(brand, old tier, new tier, new reputation, [club ids])] for every tier that
    changed."""
    delta, dressed = {}, {}
    for c in clubs:
        k = active(c, "kit")
        if not k:
            continue
        b = clean_partner(k.partner) or k.partner
        if b == "Generic":
            continue
        market.kit_reputation(b)                       # a newcomer starts from its base
        fame = min(1.5, (c.exposure / 60.0) ** 2)       # a big club going down is news; a small one is not
        d = sum(6.0 * (pts / 100.0) ** 2 for pts in titles.get(c.id, ())) + 1.5 * (promotions.get(c.id, 0.0) / 100.0) ** 2 \
            - 5.0 * (relegations.get(c.id, 0.0) / 100.0) ** 1.5 * fame
        delta[b] = delta.get(b, 0.0) + d
        dressed.setdefault(b, []).append(c.id)
    changes = []
    reps = market.kit_reps()
    for b in list(reps):
        old = reps[b]
        step = max(-KIT_STEP_CAP, min(KIT_STEP_CAP, delta.get(b, 0.0)))
        new = max(5.0, min(99.0, old + step + KIT_REVERT * (market.kit_base(b) - old)))
        reps[b] = round(new, 2)
        if kit_tier(new) != kit_tier(old):
            changes.append((b, kit_tier(old), kit_tier(new), reps[b], dressed.get(b, [])))
    return changes

