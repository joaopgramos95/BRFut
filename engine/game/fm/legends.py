"""Fictional clubs and legendary sides (data/legends), chosen on New game.

Three kinds, one data file each:
  fictional.txt  clubs of films, series and TV shows (AFC Richmond, Harchester United, Mean Machine, Tabajara FC,
                 Divino FC, the Rockgol all-stars). Each names the competition it joins.
  clubs.txt      the great club sides of history (Flamengo 1981, Expresso da Vitória, Milan 1989, ...). Each takes its
                 real club's town, ground, colours, kits and crest, and joins the top division of that club's country
                 (a Brazilian side also the first division of its state; a club of a "top clubs" pool joins the pool).
  nations.txt    every World Cup winner and three sides remembered without the trophy. Each is a national team of its
                 confederation, chosen for tournaments by its strength like any other; its players are held by a
                 club of the same name that plays no competition ("dormant": no academy, no U20 side, no manager job).

A club that joins a division pushes the weakest club of that division (never the user's, nor another club of this
module) one division down, and so on to the last division, whose weakest club leaves the chain: the divisions keep
their sizes, and with them the promotion rules.

The players are frozen: they do not age, grow or decline, do not retire and renew their contracts at their own clubs
every year. They can be bought or loaned like any player (the club then loses them); AI clubs do not buy them, and
the clubs of this module do not buy (their squads are topped up with young players like any AI club's). Frozen players
are not called up by their real nations: a legendary national side's players play for it.
"""
from __future__ import annotations

import copy
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from . import attributes, kits, ratings
from . import nations as N
from .model import Club, Player, position_group

DATA = Path(__file__).resolve().parents[2] / "data" / "legends"
FACES = DATA / "faces"
BADGES = DATA / "badges"
CLUB, NATION = "LEG:", "LEGN:"
FACE = "legend:"                       # face_id prefix: a file in data/legends/faces
OLD_NATIONS = {"West Germany": "Germany"}
LOOKS_VERSION = 1                      # 1: Mean Machine and Divino FC (data/legends/kits.json)
KIND_NAMES = {"fictional": "Fictional clubs", "club": "Legendary club sides", "nation": "Legendary national teams"}
BADGE_FILES = {"afc-richmond": "richmond.png", "tabajara-fc": "tabajara.png",
               "mean-machine": "mean-machine.png", "divino-fc": "divino.png"}


@dataclass
class Side:
    key: str
    kind: str                          # fictional / club / nation
    title: str                         # as written: "Vasco 1948 (Expresso da Vitória)"
    head: dict
    players: list = field(default_factory=list)    # [(detail position, name, age, rating, nationality, face)]

    @property
    def name(self) -> str:
        return re.sub(r"\s*\(.*\)\s*$", "", self.title).strip()

    @property
    def nickname(self) -> str:
        m = re.search(r"\((.*)\)\s*$", self.title)
        return m.group(1) if m else ""

    @property
    def club_id(self) -> str:
        return (NATION if self.kind == "nation" else CLUB) + self.key

    def strength(self) -> float:
        top = sorted((p[3] for p in self.players), reverse=True)[:11]
        return round(sum(top) / len(top), 1) if top else 0.0


def _slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def _parse(path: Path, kind: str) -> list:
    sides, cur = [], None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if not line.strip() or line.startswith("#") and not line.startswith("## "):
            continue
        if line.startswith("## "):
            parts = [x.strip() for x in line[3:].split(" | ")]
            head = {}
            for x in parts[1:]:
                k, _, v = x.partition("=")
                head[k.strip()] = v.strip()
            cur = Side(_slug(re.sub(r"\s*\(.*\)\s*$", "", parts[0])), kind, parts[0], head)
            sides.append(cur)
            continue
        if cur is None:
            continue
        pos, _, rest = line.partition(" ")
        f = [x.strip() for x in rest.split(" | ")]
        face = next((x[5:] for x in f if x.startswith("face=")), "")
        f = [x for x in f if not x.startswith("face=")]
        name, age, rating = f[0], int(f[1]), float(f[2])
        nat = f[3] if kind != "nation" and len(f) > 3 and f[3] else ""
        cur.players.append((pos, name, age, rating, nat, face))
    return sides


_CAT: Optional[list] = None


def catalogue() -> list:
    global _CAT
    if _CAT is None:
        _CAT = []
        for fname, kind in (("fictional.txt", "fictional"), ("clubs.txt", "club"), ("nations.txt", "nation")):
            if (DATA / fname).exists():
                _CAT += _parse(DATA / fname, kind)
    return _CAT


def side(key: str) -> Optional[Side]:
    return next((s for s in catalogue() if s.key == key), None)


def _base(w, s: Side):
    """The real club a legendary club side stands for."""
    want = s.head.get("base", "")
    hits = [c for c in w.clubs.values() if c.name == want and not is_legend(c)]
    if s.head.get("country"):
        hits = [c for c in hits if c.country == s.head["country"]]
    return hits[0] if hits else None


def nation_name(s: Side) -> str:
    n = s.head.get("nation", "")
    return N.canonical(OLD_NATIONS.get(n, n)) or n


def nation_meta(name: str):
    """(code, confederation, colours) of a legendary national side, by its name ("Brazil 1970"); None otherwise."""
    s = next((x for x in catalogue() if x.kind == "nation" and x.name == name), None)
    if s is None:
        return None
    base = nation_name(s)
    code, conf, _iso, shirt, shorts, _al = N.NATIONS[base]
    return code + s.head.get("year", "")[-2:], conf, (shirt, shorts)


def refresh_looks(g) -> int:
    """Older saves: the fictional clubs whose real badge, colours and kits were found after the career began get them
    (once per save; a kit the user has edited stays). Returns how many clubs changed."""
    if getattr(g, "legend_looks", 0) >= LOOKS_VERSION:
        return 0
    n = 0
    for s in catalogue():
        c = g.w.clubs.get(s.club_id) if s.kind == "fictional" else None
        look = kits.own().get(s.club_id)
        if c is None or not look:
            continue
        if s.key in BADGE_FILES and not c.badge and (BADGES / BADGE_FILES[s.key]).exists():
            c.badge = str(BADGES / BADGE_FILES[s.key])
        kits.renew(c, look["colors"])
        n += 1
    g.legend_looks = LOOKS_VERSION
    return n


# ------------------------------------------------------------------------------------------------ queries
def is_legend(c) -> bool:
    return bool(getattr(c, "legend", ""))


def dormant(cid) -> bool:
    """A legendary national side's holding club: plays no competition, has no academy and offers no job."""
    return isinstance(cid, str) and cid.startswith(NATION)


def frozen(p) -> bool:
    return bool(getattr(p, "frozen", False))


def face_file(p) -> Optional[Path]:
    sid = getattr(p, "face_id", "") or ""
    if sid.startswith(FACE):
        f = FACES / sid[len(FACE):]
        return f if f.exists() else None
    return None


# ------------------------------------------------------------------------------------------------ choices (UI)
def available(w) -> list:
    """What New game offers: every side whose place exists in this world."""
    out = []
    for s in catalogue():
        country, place = "", ""
        if s.kind == "fictional":
            comp = s.head.get("league", "")
            if comp not in w.members:
                continue
            country, place = s.head.get("country", ""), w.comps[comp].name
        elif s.kind == "club":
            b = _base(w, s)
            if b is None:
                continue
            targets = _targets(w, s, b)
            if not targets:
                continue
            country, place = b.country, " and ".join(w.comps[t].name for t in targets)
        else:
            base = nation_name(s)
            if base not in N.NATIONS:
                continue
            country, place = base, N.NATIONS[base][1]
        out.append({"key": s.key, "kind": s.kind, "name": s.name, "nickname": s.nickname, "country": country,
                    "year": s.head.get("year", ""), "from": s.head.get("from", ""), "note": s.head.get("note", ""),
                    "place": place, "strength": s.strength(), "players": len(s.players),
                    "flag": N.flag(country) if country in N.NATIONS else ""})
    return out


# ------------------------------------------------------------------------------------------------ building
_EST = None


def _estimator():
    global _EST
    if _EST is None:
        _EST = attributes.Estimator(attributes.load_ea_rows())
    return _EST


def _player(s: Side, i: int, row, club_id: str, default_nat: str) -> Player:
    pos, name, age, rating, nat, face = row
    group = position_group(pos) or "MF"
    nat = N.canonical(nat) or nat if nat else default_nat
    pid = f"{club_id}#{i}"
    p = Player(pid, name, group, age, nat, rating, "legend", club_id,
               value_eur=ratings.value_from_rating(rating, age))
    est = _estimator()
    if est.ok:
        p.ea = est.estimate(group, rating, age, pid, [pos])
        p.attrs = attributes.engine_attrs(p.ea)
    else:
        p.attrs = attributes.estimate(group, rating, pid)
    attributes.finish(p)
    p.potential, p.decline_age = p.rating, 99.0
    p.frozen, p.legend = True, s.key
    if s.kind == "nation":
        p.legend_nat = s.name
    if face:
        p.face_id = FACE + face
    return p


def _club(w, s: Side) -> Optional[Club]:
    h = s.head
    if s.kind == "club":
        b = _base(w, s)
        if b is None:
            return None
        c = Club(s.club_id, s.name, b.country, state=b.state, city=b.city, colors=tuple(b.colors), stadium=b.stadium,
                 capacity=b.capacity, badge=b.badge)
        c.kits = copy.deepcopy(b.kits)
    elif s.kind == "fictional":
        cols = [x.strip() for x in h.get("colors", "#cccccc,#333333").split(",")]
        comp = h.get("league", "")
        state = comp.split("-")[1] if comp.startswith("BRA-") and comp.count("-") == 2 else None
        badge = BADGES / BADGE_FILES[s.key] if s.key in BADGE_FILES else None
        c = Club(s.club_id, s.name, h.get("country", ""), state=state, city=h.get("city") or None,
                 colors=(cols[0], cols[1] if len(cols) > 1 else "#ffffff"), stadium=h.get("stadium") or None,
                 capacity=int(h["capacity"]) if h.get("capacity") else None,
                 badge=str(badge) if badge and badge.exists() else None)
        kits.initial(c, None)
        if h.get("pattern") and h["pattern"] != "plain":
            c.kits["home"].pattern = h["pattern"]
    else:
        base = nation_name(s)
        meta = nation_meta(s.name)
        c = Club(s.club_id, s.name, base, colors=meta[2] if meta else ("#cccccc", "#333333"))
        kits.initial(c, None)
    c.legend = s.key
    return c


def _targets(w, s: Side, base=None) -> list:
    """The competitions a side joins."""
    if s.kind == "fictional":
        comp = s.head.get("league", "")
        return [comp] if comp in w.members else []
    if s.kind != "club":
        return []
    base = base or _base(w, s)
    if base is None:
        return []
    out = []
    for comp, members in w.members.items():
        if base.id not in members or comp not in w.comps:
            continue
        info = w.comps[comp]
        if info.kind == "state":
            _, uf, _d = comp.split("-")
            top = f"BRA-{uf}-1"
            if top in w.members and top not in out:
                out.append(top)
        elif info.kind == "league":
            chain = _league_chain(w, info.country)
            if chain and chain[0] not in out:
                out.append(chain[0])
        elif comp not in out:
            out.append(comp)
    return out


def _league_chain(w, country: str) -> list:
    ls = [c for c, i in w.comps.items() if i.kind == "league" and i.country == country and i.tier and c in w.members]
    return sorted(ls, key=lambda c: w.comps[c].tier)


def _chain(w, comp: str) -> list:
    info = w.comps[comp]
    if info.kind == "state":
        _, uf, d = comp.split("-")
        return [f"BRA-{uf}-{n}" for n in range(int(d), 20) if f"BRA-{uf}-{n}" in w.members]
    if info.kind == "league":
        chain = _league_chain(w, info.country)
        return chain[chain.index(comp):] if comp in chain else [comp]
    return [comp]


def insert(w, cid: str, comp: str, protect: set) -> list:
    """Put club cid in competition comp; the weakest unprotected club of each division of the chain goes one down.
    Returns [(club, from, to)] for the moves (to None: out of the chain)."""
    moves, mover = [], cid
    chain = _chain(w, comp)
    for i, c in enumerate(chain):
        if mover in w.members[c]:          # the data lists a few clubs in two divisions (Série C and D)
            break
        w.members[c].append(mover)
        if w.comps[c].kind == "pool":
            break
        cand = [x for x in w.members[c] if x not in protect and x in w.clubs]
        if not cand:
            break
        weakest = min(cand, key=lambda x: (w.clubs[x].reputation, x))
        w.members[c].remove(weakest)
        moves.append((weakest, c, chain[i + 1] if i + 1 < len(chain) else None))
        mover = weakest
    return moves


def _reputation(w, c):
    top = sorted((w.players[p].rating for p in c.player_ids), reverse=True)[:16]
    c.reputation = sum(top) / len(top) if top else 35.0
    c.money = round(ratings.wage_from_rating(c.reputation) * 30, -3)


def inject(w, keys, user: Optional[str] = None, stay=()) -> list:
    """Create the chosen sides in world w (before the Game is made) and place them. Returns the new club ids.
    stay: clubs that do not go down to make room (fm/leagueswap.py)."""
    made = []
    for key in dict.fromkeys(keys or []):
        s = side(key)
        if s is None or s.club_id in w.clubs:
            continue
        c = _club(w, s)
        if c is None:
            continue
        w.clubs[c.id] = c
        default_nat = c.country if s.kind != "fictional" else (N.canonical(c.country) or c.country)
        for i, row in enumerate(s.players, 1):
            p = _player(s, i, row, c.id, default_nat)
            w.players[p.id] = p
            c.player_ids.append(p.id)
        _reputation(w, c)
        made.append(c.id)
    protect = set(made) | set(stay) | ({user} if user else set())
    for cid in sorted(made, key=lambda x: -w.clubs[x].reputation):
        s = side(w.clubs[cid].legend)
        for comp in _targets(w, s):
            insert(w, cid, comp, protect)
    return made


def pad(g):
    """After the Game is made: squads of fewer than 18 players, or with fewer than two goalkeepers, get young
    players like any AI club's top-up (fm/renewal.py); the dormant holding clubs are left as they are."""
    import random
    from . import academy, renewal
    for c in list(g.w.clubs.values()):
        if not is_legend(c) or dormant(c.id):
            continue
        rng = random.Random(f"legend-pad|{c.id}")
        while sum(1 for p in c.player_ids if g.w.players[p].position == "GK") < 2:
            j = academy.new_junior(g, c, rng, age=rng.choice([18, 19, 20]), line="GK")
            c.academy.append(j)
            academy.promote(g, c.id, j["id"])
        while len(c.player_ids) < 18:
            renewal._sign_youth(g, c, rng, rng.choice([18, 19, 19, 20]))
        _reputation(g.w, c)
    seed_fame(g)


# ------------------------------------------------------------------------------------------------ renown
def fame_exposure(g) -> float:
    """The fame of a legendary national side: that of the most famous real club at the start of the career."""
    f = getattr(g, "legend_fame", None)
    if f is None:
        f = g.legend_fame = round(max((c.exposure for c in g.w.clubs.values() if not is_legend(c)), default=80.0), 2)
    return f


def fame_records(g, c, year: int) -> dict:
    """player id -> the season record of a player held by a dormant club: a regular (by squad rank, as in
    fm/exposure.initialise) of a club as famous as the most famous one, playing at his rating."""
    squad = sorted((g.w.players[p] for p in c.player_ids), key=lambda p: -p.rating)
    out = {}
    for rank, p in enumerate(squad):
        share = 1.0 if rank < 14 else 0.4 if rank < 22 else 0.1
        out[p.id] = {"year": year, "club": c.id, "club_exposure": fame_exposure(g), "share": share,
                     "perf": max(0.0, min(100.0, 2.5 * (p.rating - 50))), "titles": 0.0}
    return out


def seed_fame(g):
    """New game: the players of the legendary national sides get the renown of their fame, not of a club that plays
    nothing (fm/exposure.close_season keeps writing such seasons while they stay there)."""
    from . import exposure
    for c in g.w.clubs.values():
        if not dormant(c.id):
            continue
        for k in range(exposure.RENOWN_SEASONS, 0, -1):
            for pid, rec in fame_records(g, c, g.year - k).items():
                p = g.w.players[pid]
                p.record = [r for r in p.record if r["year"] != rec["year"]] + [rec]
        for pid in c.player_ids:
            p = g.w.players[pid]
            p.record = sorted(p.record, key=lambda r: r["year"])[-exposure.RENOWN_SEASONS:]
            p.renown = exposure.renown_of(p, g.year)
