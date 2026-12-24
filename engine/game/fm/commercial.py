"""Sponsorship and kit-supplier deals.

Slots on the shirt: master (front), back, sleeve, shorts; plus the kit supplier. Every deal is a Contract with
an annual value paid monthly, a length in seasons, bonuses, and break clauses for both sides:
  club_exit_fee     fraction of the remaining value the club pays to leave early;
  partner_exit_fee  fraction of the remaining value the partner pays to leave early;
  relegation_cut    if the club is relegated, the annual value is cut by this fraction (or, when it is None,
                    the partner may leave without paying its exit fee).

Values. A master deal for a club with exposure X in a top division of a market with multiplier M is
    1000 * 10**(0.067 * min(X, 70) + 0.01 * max(0, X - 70)) * M  EUR per year
(about 45M at X = 70, 0.5M at X = 40, 50k at X = 25, 5k at X = 12), times the division factor
(1, 0.75, 0.55, 0.4, 0.3 for state-only clubs) and the slot share (back 0.3, sleeve 0.2, shorts 0.12).
Who offers: real companies of the club's country (data/sponsors/companies) for clubs that are well exposed,
generated local names (namegen) for small clubs, and international companies (data/sponsors/international.txt:
about 1,200 brands in 21 sectors) for clubs exposed enough for them: a share of the offers that grows with exposure
(none below 30, about a third at 50, three in four at the very top), the biggest brands only near the top. They pay
a little more than local partners of the same club. No restrictions of law or politics (the user's choice:
freedom over realism): betting, alcohol and adult brands, and any company in any country its reach covers. One
company per sector on a club's shirt (one airline, one car maker...).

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
# costs replica sales (fm/merch.py, CLUTTER). AI clubs keep to the usual four.
EXTRA_SLOTS = {"shoulder": 0.07, "hem": 0.08, "side": 0.05, "shorts_back": 0.05, "nape": 0.04, "socks": 0.03}
ALL_SLOTS = {**SLOTS, **EXTRA_SLOTS}
SLOT_LABELS = {"master": "Master (front)", "back": "Back", "sleeve": "Sleeve", "shorts": "Shorts",
               "kit": "Kit supplier", "shoulder": "Shoulder", "hem": "Hem (lower front)", "side": "Side",
               "shorts_back": "Shorts (back)", "nape": "Nape", "socks": "Socks"}
MARKET = {"England": 1.0, "Spain": 1.0, "Germany": 1.0, "Italy": 0.95, "France": 0.9, "USA": 1.1,
          "Saudi Arabia": 1.0, "Brazil": 1.0, "Portugal": 0.7, "Netherlands": 0.8, "Turkey": 0.75, "Japan": 0.85,
          "Mexico": 0.8, "Argentina": 0.5, "Belgium": 0.7, "Scotland": 0.7, "Qatar": 0.9, "China": 0.8,
          "Russia": 0.6, "Switzerland": 0.8, "Australia": 0.7, "South Korea": 0.7, "Colombia": 0.45,
          "Chile": 0.45, "Uruguay": 0.4, "Peru": 0.4, "Paraguay": 0.35, "Ecuador": 0.4, "Bolivia": 0.3,
          "Venezuela": 0.25, "South Africa": 0.4, "Egypt": 0.35, "Morocco": 0.35}
MARKET_DEFAULT = 0.4
DIVISION = {1: 1.0, 2: 0.75, 3: 0.55, 4: 0.4, 5: 0.32}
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

    def end(self) -> int:
        return self.start + self.years - 1

    def remaining_value(self, year: int, month: int) -> float:
        years_left = self.end() - year + (12 - month + 1) / 12.0
        return max(0.0, years_left * self.annual)


# ------------------------------------------------------------------------------------------ international partners
INTERNATIONAL = ROOT / "data" / "sponsors" / "international.txt"
REGIONS = {
    "europe": {"England", "Scotland", "Wales", "Republic of Ireland", "Spain", "Portugal", "France", "Italy", "Germany",
               "Netherlands", "Belgium", "Switzerland", "Austria", "Denmark", "Norway", "Sweden", "Finland", "Poland",
               "Czechia", "Slovakia", "Slovenia", "Hungary", "Croatia", "Serbia", "Bosnia and Herzegovina", "Greece",
               "Turkey", "Ukraine", "Russia"},
    "latam": {"Brazil", "Argentina", "Uruguay", "Paraguay", "Chile", "Bolivia", "Peru", "Colombia", "Venezuela",
              "Ecuador", "Mexico", "Panama", "Costa Rica"},
    "namerica": {"USA", "Canada", "Mexico"},
    "asia": {"Japan", "China", "South Korea", "India", "Saudi Arabia", "Qatar", "Iran"},
    "mena": {"Saudi Arabia", "Qatar", "Iran", "Egypt", "Morocco", "Tunisia", "Algeria"},
    "africa": {"South Africa", "Egypt", "Morocco", "Tunisia", "Algeria", "Senegal", "DR Congo", "Ivory Coast",
               "Nigeria", "Cameroon", "Mali"},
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
    _INTL["by_name"] = out
    return out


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
    """Names and sectors already on the club's shirt (active deals): a company does not share a shirt with a rival."""
    out = set()
    for k in club.contracts:
        if k.status == "active" and k.kind == "sponsor":
            out.add(k.partner)
            sec = sector_of(k.partner)
            if sec:
                out.add("sector:" + sec)
    return out


def clash(club, name: str):
    """The active partner of the same sector, if any (two airlines, two car makers... do not share a shirt)."""
    sec = sector_of(name)
    if not sec:
        return None
    return next((k for k in club.contracts if k.status == "active" and k.kind == "sponsor" and k.partner != name
                 and sector_of(k.partner) == sec), None)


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
        if mt == getattr(self, "_logos_mtime", None):
            return
        try:
            man = json.load(open(SPONSOR_LOGOS, encoding="utf-8"))
        except ValueError:            # caught mid-write: try again next time
            return
        self._logos_mtime = mt
        self.sponsor_logos = {name: str(SPONSOR_LOGOS.parent.parent / rec["file"]) for name, rec in man.items()
                              if rec.get("file") and (SPONSOR_LOGOS.parent.parent / rec["file"]).exists()}

    def logo(self, brand: str) -> Optional[str]:
        """Kit-maker logo (data/brands/logos) or real sponsor logo (data/brands/sponsor_logos), if we have one."""
        brand = clean_partner(brand) or brand
        for ext in ("svg", "png"):
            p = LOGOS / f"{brand.lower().replace(' ', '_').replace('/', '_')}.{ext}"
            if p.exists():
                return str(p)
        self._load_sponsor_logos()
        return self.sponsor_logos.get(brand)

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
                w = c["size"] ** 1.5 * (2.5 if country in c["homes"] else 1.6 if c["reach"] is not None else 1.0)
                if self.logo(c["name"]):
                    w *= 1.5
                out.append((c, w))
            _INTL[key] = out
        return _INTL[key]

    def intl_candidate(self, country: str, exposure: float, rng: random.Random, slot: str = None, taken=None):
        """An international company for this club, or None: brands its size allows, that reach the country and
        may legally sponsor there, not already on the shirt (nor a rival of the same sector). Bigger brands and
        those at home in the country are likelier; so are those whose logo we have."""
        taken = taken if taken is not None else set()
        pref = max(1.0, min(5.0, (exposure - 25.0) / 10.0))
        pool, weights = [], []
        for c, w in self._intl_pool(country):
            if SIZE_NEED[c["size"]] > exposure or c["name"] in taken or ("sector:" + c["sector"]) in taken:
                continue
            pool.append(c)
            # brands of the club's own stature are the likeliest (a giant club draws giants, a mid club mid-sized ones)
            weights.append(w * 0.45 ** abs(c["size"] - pref))
        if not pool:
            return None
        return rng.choices(pool, weights)[0]

    def sponsor_candidates(self, country: str, exposure: float, rng: random.Random, k: int, slot: str = None,
                           taken=None) -> list:
        """k (name, real) pairs: international companies for exposed clubs (intl_share), real companies of the
        country for exposed clubs (most frequent football sponsors first), generated local names further down.
        taken: names and "sector:..." already on the shirt or already offered; updated."""
        taken = taken if taken is not None else set()
        real = self.companies.get(country, [])
        p_real = max(0.0, min(0.95, (exposure - 15.0) / 40.0))
        out = []
        for _ in range(k):
            if rng.random() < intl_share(exposure):
                c = self.intl_candidate(country, exposure, rng, slot, taken)
                if c:
                    taken.add(c["name"])
                    taken.add("sector:" + c["sector"])
                    out.append((c["name"], True))
                    continue
            if real and rng.random() < p_real:
                # better-exposed clubs draw from the head of the list (big, frequent sponsors); of up to three
                # draws the first company whose logo we have is taken, so shirts show real logos more often
                span = max(3, int(len(real) * (1.15 - exposure / 100.0)))
                for _try in range(4):
                    c = real[min(len(real) - 1, int(rng.random() ** 1.5 * span))]
                    sec = sector_of(c["name"])
                    if c["name"] in taken or (sec and "sector:" + sec in taken):
                        continue
                    if self.logo(c["name"]):
                        break
                sec = sector_of(c["name"])
                if c["name"] in taken or (sec and "sector:" + sec in taken):
                    out.append((namegen.company_name(country, rng), False))
                    continue
                taken.add(c["name"])
                if sec:
                    taken.add("sector:" + sec)
                out.append((c["name"], True))
            else:
                out.append((namegen.company_name(country, rng), False))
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
        name, real = partner or market.sponsor_candidates(club.country, club.exposure, rng, 1, slot, taken_by(club))[0]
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
    return next((c for c in club.contracts if c.slot == slot and c.status == "active"), None)


def offers_for(market: Market, club, year: int, division_factor: float, rng: random.Random, per_slot: int = 3,
               asks: int = 0, extras: bool = False) -> dict:
    """Offers for every free slot of a club; asks = how many times the club has already asked for new offers
    this season (each round is weaker, see ask_factor); extras: the extra spots too (the user's club)."""
    out = {}
    seen_as = max(0.0, club.exposure - ASK_EXPOSURE_DROP * asks)      # how big the club looks to partners
    taken = taken_by(club)
    for slot in list(SLOTS) + ["kit"] + (list(EXTRA_SLOTS) if extras else []):
        if active(club, slot):
            continue
        if slot == "kit":
            brands = market.kit_candidates(club.country, seen_as, rng, per_slot)
            out[slot] = [make_offer(market, club, slot, year, division_factor, rng, (b, True), asks) for b in brands]
        else:
            cands = market.sponsor_candidates(club.country, seen_as, rng, per_slot, slot, taken)
            out[slot] = [make_offer(market, club, slot, year, division_factor, rng, c, asks) for c in cands]
    return out


# Looking for sponsors by category: the user picks a sector, and every free sponsor spot gets offers from that
# sector's companies (the international catalogue's sectors, plus LOCAL: the country's own businesses). Each
# sector tires on its own: the n-th search of a sector in a season is valued like the n-th round of asking.
LOCAL = "local businesses"


def sector_pool(market: Market, club, sector: str, exposure: float) -> list:
    """[(name, weight)] of the companies of this sector that would court this club now (size, reach), not already
    on its shirt. LOCAL: the country's real companies outside the catalogue (plus generated names, not listed)."""
    taken = taken_by(club)
    if sector == LOCAL:
        real = [c["name"] for c in market.companies.get(club.country, []) if not sector_of(c["name"])]
        if exposure < 15.0:
            return []
        return [(n, (1.0 if market.logo(n) else 0.6) / (1 + i) ** 0.5) for i, n in enumerate(real) if n not in taken]
    pref = max(1.0, min(5.0, (exposure - 25.0) / 10.0))
    return [(c["name"], w * 0.45 ** abs(c["size"] - pref)) for c, w in market._intl_pool(club.country)
            if c["sector"] == sector and SIZE_NEED[c["size"]] <= exposure and c["name"] not in taken]


def sector_menu(market: Market, club) -> list:
    """[{sector, companies, blocked}] for the category picker: how many companies of each sector would make an
    offer, and the partner already on the shirt from that sector, if any (two of a sector do not share a shirt)."""
    on_shirt = {sector_of(k.partner): k.partner for k in club.contracts
                if k.status == "active" and k.kind == "sponsor" and sector_of(k.partner)}
    secs = list(dict.fromkeys(c["sector"] for c in international().values()))
    out = [{"sector": LOCAL, "companies": len(sector_pool(market, club, LOCAL, club.exposure)), "blocked": None}]
    for sec in secs:
        out.append({"sector": sec, "companies": len(sector_pool(market, club, sec, club.exposure)),
                    "blocked": on_shirt.get(sec)})
    return out


def sector_offers(market: Market, club, sector: str, year: int, division_factor: float, rng: random.Random,
                  asks: int = 0, per_slot: int = 3, extras: bool = True) -> dict:
    """Offers from this sector for every free sponsor spot (the kit is left alone). Companies are drawn without
    repeats while the sector has enough of them; LOCAL also draws generated local names for smaller clubs."""
    pool = sector_pool(market, club, sector, club.exposure)
    p_real = max(0.0, min(0.95, (club.exposure - 15.0) / 40.0)) if sector == LOCAL else 1.0
    left = list(pool)
    out = {}
    for slot in list(SLOTS) + (list(EXTRA_SLOTS) if extras else []):
        if active(club, slot):
            continue
        names = []
        for _ in range(per_slot):
            if sector == LOCAL and (not pool or rng.random() >= p_real):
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
    return out


def drop_clashing(offers: dict, club) -> dict:
    """Open offers that can no longer be signed (a company or a sector already on the shirt) are withdrawn."""
    taken = taken_by(club)
    for slot in list(offers):
        offers[slot] = [o for o in offers[slot] if o.kind != "sponsor" or (o.partner not in taken and not (
            sector_of(o.partner) and "sector:" + sector_of(o.partner) in taken))]
        if not offers[slot]:
            del offers[slot]
    return offers


def real_deals(market: Market, club, year: int, division_factor: float, rng: random.Random, uid):
    """At the start of a career: the club's real kit maker and shirt sponsors (data/sponsors/club_deals.json),
    each on a deal with 1-3 seasons left, valued like any offer to this club."""
    d = market.club_deals.get(club.id) or market.club_deals.get(getattr(club, "base", None) or "")
    if not d:
        return
    for slot in ("kit", "master", "back", "sleeve", "shorts"):
        name = clean_partner(d.get(slot))
        if not name or active(club, slot):
            continue
        k = make_offer(market, club, slot, year, division_factor, rng, (name, True))
        k.years = rng.choice([1, 2, 2, 3])
        sign(club, k, uid())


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
            news.append(f"The deal with {c.partner} ({SLOT_LABELS[c.slot]}) has ended.")
    return news


def ai_fill(market: Market, club, year: int, division_factor: float, rng: random.Random, uid):
    """AI clubs take the best offer for every free slot."""
    for slot, offers in offers_for(market, club, year, division_factor, rng, per_slot=2).items():
        offers = [o for o in offers if o.kind == "kit" or not clash(club, o.partner)]
        if not offers:
            continue
        best = max(offers, key=lambda c: c.annual)
        sign(club, best, uid())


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

