"""Load the data ledger (data/ledger) into game objects.

The game never edits the ledger. A World is the starting state: clubs, players and who plays where.
"""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from . import attributes, faces, kits, ratings
from . import women as _women
from .gcpause import paused
from .model import Club, Player, position_group

ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "data" / "ledger"
SCOPE = ROOT / "data" / "scope"
BADGES = ROOT / "data" / "badges"


@dataclass
class CompInfo:
    id: str
    name: str
    country: str
    tier: Optional[int]
    kind: str                    # league / state / pool


@dataclass
class World:
    clubs: dict = field(default_factory=dict)        # id -> Club
    players: dict = field(default_factory=dict)      # id -> Player
    comps: dict = field(default_factory=dict)        # id -> CompInfo
    members: dict = field(default_factory=dict)      # comp id -> [club ids]

    def squad(self, club_id: str) -> list[Player]:
        return [self.players[p] for p in self.clubs[club_id].player_ids]


def _color(x: str, default: str) -> str:
    x = (x or "").strip().lstrip("#")
    return "#" + x if len(x) in (3, 6) else default


def _int(x) -> Optional[int]:
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def _sofascore_crests() -> dict:
    """ledger key -> crest path, from data/badges/sofascore/index.json (Sofascore crests, 150 px PNG or WebP)."""
    p = BADGES / "sofascore" / "index.json"
    out = {}
    if p.exists():
        for rec in json.load(open(p)).values():
            if (BADGES / rec["file"]).exists():
                for k in rec.get("ledger_keys", []):
                    out.setdefault(k, str(BADGES / rec["file"]))
    return out


def _badge(manifest: dict, key: str, crests: dict) -> Optional[str]:
    if key in crests:                       # Sofascore crest first, then the older downloads
        return crests[key]
    entry = manifest.get(key) or {}
    for src in ("ogol", "espn", "wiki"):
        f = (entry.get(src) or {}).get("file")
        if f and (BADGES / f).exists():
            return str(BADGES / f)
    return None


@paused()
def load(ledger: Path = LEDGER, women: bool = False) -> World:
    """The men's world, or with women=True the women's one (fm/women.py: load)."""
    w = World()
    if women:
        w.women = True
    leagues = {l["id"]: l for l in json.load(open(SCOPE / ("leagues_women.json" if women else "leagues.json")))["leagues"]}
    manifest = json.load(open(BADGES / "manifest.json")) if (BADGES / "manifest.json").exists() else {}
    crests = _women.crests() if women else _sofascore_crests()
    clubs_rows = list(csv.DictReader(open(ledger / "clubs.csv", encoding="utf-8")))
    player_rows = list(csv.DictReader(open(ledger / "players.csv", encoding="utf-8")))

    # competitions
    for row in clubs_rows:
        for cid in filter(None, row["competitions"].split(";")):
            w.members.setdefault(cid, []).append(row["key"])
            if cid in w.comps:
                continue
            if cid in leagues:
                meta = leagues[cid]
                kind = "pool" if meta.get("mode") == "top" else "league"
                w.comps[cid] = CompInfo(cid, meta.get("name") or f"{meta['country']} (top clubs)", meta["country"],
                                        meta.get("tier"), kind)
            else:   # state league BRA-UF-n
                from .structure import state_comp_name
                _, uf, div = cid.split("-")
                w.comps[cid] = CompInfo(cid, state_comp_name(uf, int(div)), "Brazil", None, "state")

    from . import statefix          # data/scope/state_fixes.json
    if not women:
        statefix.apply(w.members, {r["key"] for r in clubs_rows})
    for cid in w.members:
        if cid not in w.comps and cid.startswith("BRA-") and cid.count("-") == 2:
            from .structure import state_comp_name
            _, uf, div = cid.split("-")
            w.comps[cid] = CompInfo(cid, state_comp_name(uf, int(div)), "Brazil", None, "state")

    # clubs
    real_kits = kits.load_cof()
    for row in clubs_rows:
        w.clubs[row["key"]] = Club(
            id=row["key"], name=row["name"], country=row["country"], state=row["state"] or None,
            city=row["city"] or club_cities().get(row["key"]),
            colors=(_color(row.get("color"), "#dddddd"), _color(row.get("alt_color"), "#222222")),
            badge=_badge(manifest, row["key"], crests),
            stadium=row.get("stadium") or None)
        kits.initial(w.clubs[row["key"]], real_kits.get(row.get("base") or row["key"]))   # a women's club: the men's kits
    if women:
        _women.dress(w, clubs_rows)
    for key, st in stadium_data().items():         # names and capacities (Wikipedia, Sofascore)
        c = w.clubs.get(key)
        if c:
            c.stadium = st.get("name") or c.stadium
            c.capacity = st.get("capacity") or c.capacity

    # players
    ratings.restart_model()
    anchors = ratings.competition_anchors(player_rows)
    ea = attributes.load_ea_rows()
    estimator = attributes.Estimator(ea, women=women)
    ef_cards = attributes.load_efootball_cards()
    tiers = {cid: c.tier for cid, c in w.comps.items()}
    counters: dict[str, int] = {}
    for row in player_rows:
        key = row["club_key"]
        if key not in w.clubs:
            continue
        pos = position_group(row["pos"]) or position_group(row.get("ea_fc27_position")) \
            or position_group(row.get("efootball_pos"))
        if row["pos"].strip().lower() == "coach":
            continue
        if pos is None:
            pos = "MF"
        rating, source = ratings.known_rating(row)
        if rating is None and women and row.get("rating"):       # scripts/women_ledger.py: from her club's level
            rating, source = float(row["rating"]), "estimated"
        if rating is None and not women:                        # scripts/add_leagues.py: Football Manager's
            rating, source = ratings.fm_rating(row), "fm"
        if rating is None:
            rating, source = ratings.model_rating(row), "model"
        if rating is None:
            rating = ratings.provisional_rating(row, row["competitions"].split(";"), anchors, tiers)
            source = "provisional"
        counters[key] = counters.get(key, 0) + 1
        pid = f"{key}#{counters[key]}"
        age = _int(row["age"])
        value = float(row["value_eur_ogol"]) if row.get("value_eur_ogol") else ratings.value_from_rating(rating, age)
        p = Player(pid, row["player"], pos, age, row["nationality"] or None, rating, source, key,
                   _int(row["number"]), value_eur=value)
        p.face_id = faces.ss_id_for(row)
        if women:
            p.woman = True
        ea_row = ea.get(row.get("ea_player_id") or "")
        if ea_row:
            p.ea = attributes.full_from_ea(ea_row)
            p.ea["height_cm"] = p.ea["height_cm"] or _int(row.get("height_cm"))
            p.attrs, p.attrs_source = attributes.engine_attrs(p.ea), "ea"
        elif estimator.ok:
            hints = [row.get("ss_pos_detail"), row.get("pos"), row.get("ea_fc27_position"), row.get("efootball_pos")]
            card = ef_cards.get(row.get("efootball_card") or "")
            if card and card.get("attrs"):
                p.ea = estimator.from_efootball(card, pos, rating, age, pid, hints, foot=row.get("foot") or None,
                                                height=_int(row.get("height_cm")))
            else:
                p.ea = estimator.estimate(pos, rating, age, pid, hints, foot=row.get("foot") or None,
                                          height=_int(row.get("height_cm")))
            p.attrs = attributes.engine_attrs(p.ea)
        else:
            p.attrs = attributes.estimate(pos, rating, pid)
        attributes.finish(p)
        w.players[pid] = p
        w.clubs[key].player_ids.append(pid)

    from . import reserves          # a reserve side's copy of an A-team player is not created
    reserves.drop_twins(w)
    from . import dedupe            # one real person listed by two clubs is created once
    if not women:                   # (scripts/women_ledger.py lists every player once)
        dedupe.drop(w, player_rows)
    from . import renewal           # players without a birth date get a realistic age (fm/renewal.py)
    renewal.assign_ages(w.players.values())
    from . import rescale           # Brazil below the Série A (fm/rescale.py)
    rescale.apply(w, w.members)
    for c in w.clubs.values():
        top = sorted((w.players[p].rating for p in c.player_ids), reverse=True)[:16]
        c.reputation = sum(top) / len(top) if top else 35.0
        c.money = round(ratings.wage_from_rating(c.reputation) * 30, -3)
    for rid, pid in reserves.parents(w).items():            # a reserve side without a crest of its own wears its club's
        if not w.clubs[rid].badge:
            w.clubs[rid].badge = w.clubs[pid].badge
    from . import editor            # the user's club-editor changes (data/edits/clubs.json)
    editor.apply(w)
    return w


_STADIUMS = None


_CITIES = None


def club_cities() -> dict:
    """club key -> city, for the clubs whose ledger row has none (data/scope/club_cities.json)."""
    global _CITIES
    if _CITIES is None:
        fn = Path(__file__).resolve().parents[2] / "data" / "scope" / "club_cities.json"
        _CITIES = json.loads(fn.read_text(encoding="utf-8")) if fn.exists() else {}
    return _CITIES


def stadium_data() -> dict:
    """club key -> {name, capacity}: the club's ground from its Wikipedia infobox (data/raw/wiki/clubs2.jsonl,
    scripts/wiki_clubs2.py), else Sofascore's venue (ledger ss_venue / ss_capacity)."""
    global _STADIUMS
    if _STADIUMS is not None:
        return _STADIUMS
    out: dict = {}
    try:
        led = json.loads((ROOT / "data" / "ledger" / "clubs.json").read_text())
    except (OSError, ValueError):
        led = {}
    for key, r in led.items():
        if r.get("ss_venue") or r.get("ss_capacity"):
            out[key] = {"name": r.get("ss_venue"), "capacity": r.get("ss_capacity")}
    fn = ROOT / "data" / "raw" / "wiki" / "clubs2.jsonl"
    if fn.exists():
        for line in fn.read_text().splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            cur = out.setdefault(r["club_id"], {})
            if r.get("ground"):
                name = re.sub(r"\{\{ill\|([^|}]*)[^}]*(\}\}|$)", r"\1", r["ground"])      # {{ill|its name|language|title there}}
                name = re.split(r"<br\s*/?>|\{\{|\(", name)[0]
                name = re.sub(r"<[^>]+>|\[\[|\]\]", "", name).strip(" ,;")
                if name:
                    cur["name"] = name
            if r.get("capacity"):
                cur["capacity"] = r["capacity"]
    from .stadium import plain_place
    for d in out.values():
        if d.get("name"):
            d["name"] = plain_place(d["name"])
    _STADIUMS = {k: v for k, v in out.items() if v.get("name") or v.get("capacity")}
    return _STADIUMS


def seeded(w: World, club_ids: list[str]) -> list[str]:
    return sorted(club_ids, key=lambda c: (-w.clubs[c].reputation, w.clubs[c].name))


def strength(w, cid: str) -> float:
    """A club's strength: the average rating of its best 16 players, as its squad is now (it is also the club's
    reputation, kept up to date every day by Game._daily)."""
    c = w.clubs[cid]
    top = sorted((w.players[p].rating for p in c.player_ids if p in w.players), reverse=True)[:16]
    return sum(top) / len(top) if top else 35.0
