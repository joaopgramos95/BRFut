"""Reserve sides (Benfica B, Real Madrid Castilla, VfB Stuttgart II, ...): they may never play in the top division.

A club is a reserve side when its name is another club's name of the same country plus a reserve suffix
(" B", " II", " (B)", " Castilla", ...); "Willem II" or "Juan Pablo II" have no such parent and are left alone.
"""
import re
import unicodedata

SUFFIX = re.compile(r"^(.*?)\s*(?:\(B\)|\bB|\bII|\bCastilla|\bAtl[eè]tic|\bFortuna|\bU-?2[123]|\bSub-?2[123])$")
PREFIX = re.compile(r"^Jong (.+)$")          # the Netherlands: Jong Ajax, Jong PSV
STOP = {"fc", "cf", "sc", "cd", "ac", "rc", "ud", "sd", "de", "del", "club", "clube", "futebol", "football", "cp", "tsg",
        "vfb", "vfl", "sv", "fk", "sk", "1899", "1893"}
VERSION = 3           # bump when the rule changes: saves keep the cached pairing
MANUAL = {"/equipe/athletic-bilbao/5216": "ESPN:93", "FS:rqn271Ga": "ESPN:110"}   # reserve id -> parent id, for names the rule cannot pair


def _toks(s: str) -> set:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return {t for t in re.findall(r"[a-z0-9]+", s) if t not in STOP}


def parents(w) -> dict:
    """reserve club id -> parent club id (cached on the world)."""
    cache = getattr(w, "_reserve_parents", None)
    if cache is not None and cache[0] == VERSION:
        return cache[1]
    by_country = {}
    for c in w.clubs.values():
        by_country.setdefault(c.country, []).append(c)
    out = {}
    for c in w.clubs.values():
        m = SUFFIX.match(c.name.strip()) or PREFIX.match(c.name.strip())
        if not m or not m.group(1).strip():
            continue
        base = _toks(m.group(1))
        if not base:
            continue
        hits = [o for o in by_country[c.country] if o is not c and not SUFFIX.match(o.name.strip())
                and (_toks(o.name) == base or (base <= _toks(o.name) and len(_toks(o.name)) <= len(base) + 1))]
        if hits:
            out[c.id] = min(hits, key=lambda o: len(_toks(o.name))).id
    out.update({k: v for k, v in MANUAL.items() if k in w.clubs and v in w.clubs})
    w._reserve_parents = (VERSION, out)
    return out


def is_reserve(w, cid: str) -> bool:
    return cid in parents(w)


def top_flight(w, comp_id: str) -> bool:
    info = w.comps.get(comp_id)
    return bool(info and info.tier == 1)


def _twins(w) -> list:
    """Players of a reserve side who are the same real person as one of its A team's (same name and age, both from
    the starting data): the ledger once gave three B teams their A squad, and some clubs list a player in both."""
    pairs = parents(w)
    wanted, squads = set(pairs) | set(pairs.values()), {}        # club id -> its players of the starting data ("club#12")
    for p in w.players.values():
        club, _, n = p.id.rpartition("#")
        if club in wanted and n.isdecimal():
            squads.setdefault(club, []).append(p)
    out = []
    for res, parent in pairs.items():
        orig = {(p.name, p.age) for p in squads.get(parent, ())}
        out += [p for p in squads.get(res, ()) if (p.name, p.age) in orig]
    return out


def drop_twins(w) -> int:
    """A new world: the reserve side's copy is not created (fm/world.py)."""
    n = 0
    for p in _twins(w):
        c = w.clubs.get(p.club_id)
        if c and p.id in c.player_ids:
            c.player_ids.remove(p.id)
        del w.players[p.id]
        n += 1
    return n


def retire_twins(g) -> int:
    """Once per save: the reserve side's copies retire wherever they now play."""
    if getattr(g, "reserve_twins_retired", 0) >= VERSION:
        return 0
    g.reserve_twins_retired = VERSION
    return retire_players(g, [p.id for p in _twins(g.w) if not p.retired],
                          "{n} players who existed twice (an A team's player copied into its reserve side) retire.")


def retire_players(g, pids: list, news: str) -> int:
    """Retire these players wherever they play; AI squads left short are topped up with young players as at a
    season end (fm/renewal.py)."""
    import random
    from . import academy, renewal, transfers
    short = set()
    n = 0
    for pid in pids:
        p = g.w.players.get(pid)
        if not p or p.retired:
            continue
        for cid in {p.club_id, (p.loan or {}).get("from")} - {None}:
            transfers._left(g, cid, p.id)
            short.add(cid)
        transfers._drop_offers(g, p.id)
        getattr(g, "precontracts", {}).pop(p.id, None)
        transfers._log(g, p, p.club_id, None, 0.0, "retired")
        p.club_id, p.retired, p.listed, p.loan = None, True, "", None
        n += 1
    if not n:
        return 0
    academy.ensure(g)
    for cid in short:
        c = g.w.clubs.get(cid)
        if not c or cid == g.user or not academy._is_club(cid):
            continue
        rng = random.Random(f"twins|{cid}|{g.date}")
        for j in sorted((x for x in c.academy if x["age"] >= 17), key=lambda x: -x["rating"]):
            if len(c.player_ids) >= renewal.SQUAD_FLOOR:
                break
            academy.promote(g, cid, j["id"])
        while len(c.player_ids) < renewal.SQUAD_FLOOR:
            renewal._sign_youth(g, c, rng, rng.choice([18, 19, 19, 20, 21]))
        c.reputation = (lambda top: sum(top) / len(top) if top else 35.0)(
            sorted((g.w.players[q].rating for q in c.player_ids), reverse=True)[:16])
    g.news.append(f"{g.date}: " + news.format(n=n))
    return n
