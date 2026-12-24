"""Club editor: the user's own changes to clubs and players, kept in data/edits/clubs.json and applied to every
freshly loaded world (so they reach every new game; careers already saved keep their own world).

File layout:
  {"clubs":   {club_id: {"name", "city", "stadium", "capacity", "colors": [c1, c2], "kits": {"home": {...}, ...}}},
   "players": {player_id: {"was": original name, "name", "number", "age", "pos" (FIFA position), "rating"}},
   "moves":   {player_id: {"was": original name, "to": club_id}}}
"newClubs" and "newPlayers": the clubs and players the user created (fm/creator.py).
Player ids are '<club key>#<n>' from the ledger order; "was" guards against a rebuilt ledger moving the numbering:
an edit whose player no longer has that name is skipped.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import attributes, positions, ratings, stylefit
from .model import Kit, RATING_WEIGHTS, weighted_rating

EDITS = Path(__file__).resolve().parents[2] / "data" / "edits" / "clubs.json"
CLUB_FIELDS = ("name", "city", "stadium", "capacity")


def load_edits() -> dict:
    if EDITS.exists():
        d = json.load(open(EDITS, encoding="utf-8"))
    else:
        d = {}
    for k in ("clubs", "players", "moves", "newClubs", "newPlayers"):
        d.setdefault(k, {})
    return d


def save_edits(d: dict):
    EDITS.parent.mkdir(parents=True, exist_ok=True)
    tmp = EDITS.with_suffix(".tmp")
    json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tmp.replace(EDITS)


def _clear_caches():
    positions._FIT_CACHE.clear()
    stylefit._CACHE.clear()


def set_rating(p, rating: float):
    """Move the overall to `rating` keeping the profile: the same amount is added to every attribute that makes
    the overall of his position (weights sum to 1, so the overall moves by exactly that amount), then the full EA
    set follows (attributes.sync_full)."""
    d = float(rating) - p.rating
    if abs(d) < 0.05:
        return
    for a in RATING_WEIGHTS[p.position]:
        p.attrs[a] = max(1.0, min(99.0, p.attrs.get(a, 50.0) + d))
    attributes.sync_full(p)
    p.recompute_rating()
    p.rating_offset += float(rating) - p.rating        # clamped attributes: keep the overall asked for
    p.recompute_rating()
    p.potential = max(p.potential + d, p.rating)
    p.value_eur = ratings.value_from_rating(p.rating, p.age)


def set_position(p, pos: str):
    if pos not in positions.ORDER or pos == positions.detail(p):
        return
    if p.ea is not None:
        old = positions.detail(p)
        p.ea["position"] = pos
        p.ea["alt_positions"] = [x for x in p.ea.get("alt_positions", []) if x != pos] + \
            ([old] if old != pos and old not in p.ea.get("alt_positions", []) else [])
    group = positions.LINE[pos]
    if group != p.position:
        r = p.rating
        p.position = group
        p.rating_offset = r - weighted_rating(group, p.attrs)
        p.recompute_rating()


def overall_as(p, pos: str) -> float:
    """The player's overall if he played as `pos`: the weights of its line on his attributes, with his own offset."""
    group = positions.LINE[pos]
    return round(max(20.0, min(99.0, weighted_rating(group, p.attrs) + p.rating_offset)), 1)


def career_position(g, pid: str, pos: str) -> dict:
    """The manager moves one of his players to another position, at once: the old one becomes an alternative,
    and the overall (with potential and value) is recomputed for the new position's line."""
    p = g.w.players.get(pid)
    if p is None:
        return _junior_position(g, pid, pos)
    if p.club_id != g.user:
        return {"ok": False, "msg": "Not one of your players."}
    if getattr(g, "live", None):
        return {"ok": False, "msg": "Not during a match."}
    old = positions.detail(p)
    if pos not in positions.ORDER or pos == old:
        return {"ok": False, "msg": "Choose a different position."}
    before = p.rating
    if p.ea is not None:
        alts = [x for x in p.ea.get("alt_positions", []) if x != pos]
        p.ea["position"] = pos
        p.ea["alt_positions"] = alts + ([old] if old not in alts else [])
    p.position = positions.LINE[pos]
    p.recompute_rating()
    d = p.rating - before
    p.potential = max(p.potential + d, p.rating)
    p.value_eur = ratings.value_from_rating(p.rating, p.age)
    _clear_caches()
    msg = f"{p.name} now plays as {pos} (was {old}); overall {before:.0f} → {p.rating:.0f}."
    g.news.append(msg)
    return {"ok": True, "msg": msg, "rating": round(p.rating, 1)}


def _junior_position(g, jid: str, pos: str) -> dict:
    """The same for an academy junior (fm/u20.py): his record takes the new position and line, and the overall
    (with the potential) moves as overall_as says; his attributes are drawn again for the new line."""
    from . import u20
    c = g.w.clubs.get(g.user) if g.user else None
    j = next((x for x in (getattr(c, "academy", None) or []) if x.get("id") == jid), None) if c else None
    if j is None:
        return {"ok": False, "msg": "Not one of your players."}
    if getattr(g, "live", None):
        return {"ok": False, "msg": "Not during a match."}
    old = j["pos"]
    if pos not in positions.ORDER or pos == old:
        return {"ok": False, "msg": "Choose a different position."}
    p = u20.junior_player(g, c, j)
    before = p.rating
    after = overall_as(p, pos)
    j["rating"] = round(after, 1)
    j["potential"] = round(max(j["potential"] + after - before, after), 1)
    j["pos"], j["line"] = pos, positions.LINE[pos]
    msg = f"{j['name']} (academy) now plays as {pos} (was {old}); overall {before:.0f} → {after:.0f}."
    g.news.append(msg)
    return {"ok": True, "msg": msg, "rating": j["rating"]}


def apply_player(p, e: dict):
    if e.get("name"):
        p.name = e["name"].strip()
    if "number" in e:
        p.number = int(e["number"]) if str(e["number"]).strip() not in ("", "None") else None
    if e.get("age"):
        p.age = int(e["age"])
    if e.get("pos"):
        set_position(p, e["pos"])
    if e.get("rating"):
        set_rating(p, max(20.0, min(99.0, float(e["rating"]))))


def apply_club(c, e: dict):
    for f in CLUB_FIELDS:
        if f in e and e[f] not in (None, ""):
            setattr(c, f, int(e[f]) if f == "capacity" else e[f])
    if e.get("colors"):
        c.colors = tuple(e["colors"][:2])
    for name, k in (e.get("kits") or {}).items():
        fields = {f: v for f, v in k.items() if f in Kit.__dataclass_fields__}
        c.kits[name] = Kit(**{**(c.kits[name].__dict__ if name in c.kits else {}), **fields})


def apply(w, edits: dict = None) -> int:
    """Apply the saved edits to a fresh world; returns how many were applied."""
    from . import creator
    d = edits or load_edits()
    for k in ("newClubs", "newPlayers"):
        d.setdefault(k, {})
    n = creator.add_clubs(w, d)
    for cid, e in d["clubs"].items():
        if cid in w.clubs:
            apply_club(w.clubs[cid], e)
            n += 1
    n += creator.add_players(w, d)
    for pid, mv in d["moves"].items():
        p = w.players.get(pid)
        if p is None or p.name != mv.get("was") or mv.get("to") not in w.clubs or mv["to"] == p.club_id:
            continue
        if p.club_id in w.clubs and pid in w.clubs[p.club_id].player_ids:
            w.clubs[p.club_id].player_ids.remove(pid)
        p.club_id = mv["to"]
        w.clubs[mv["to"]].player_ids.append(pid)
        n += 1
    for pid, e in d["players"].items():
        p = w.players.get(pid)
        if p is None or (e.get("was") and e["was"] != p.name and e.get("name") != p.name):
            continue
        apply_player(p, e)
        n += 1
    for cid in d["newClubs"]:
        creator.fill(w, cid, d)
    if n:
        _clear_caches()
        for c in w.clubs.values():
            top = sorted((w.players[p].rating for p in c.player_ids if p in w.players), reverse=True)[:16]
            c.reputation = sum(top) / len(top) if top else 35.0
    return n


def club_json(w, cid: str) -> dict:
    from .kits import to_json as kits_to_json
    c = w.clubs[cid]
    d = load_edits()
    squad = sorted(w.squad(cid), key=positions.sort_key)
    return {"id": cid, "name": c.name, "country": c.country, "state": c.state, "city": c.city, "stadium": c.stadium,
            "capacity": c.capacity, "colors": list(c.colors), "badge": f"/img/{'own' if cid in d['newClubs'] else 'badge'}?club={cid}" if c.badge else None,
            "kits": {k: kits_to_json(v) for k, v in c.kits.items()}, "edited": cid in d["clubs"],
            "positions": list(positions.ORDER), "created": cid in d["newClubs"],
            "players": [{"id": p.id, "name": p.name, "num": p.number, "age": p.age, "pos": positions.detail(p),
                         "rating": round(p.rating), "nat": p.nationality,
                         "created": p.id in d["newPlayers"],
                         "edited": p.id in d["players"] or p.id in d["moves"]} for p in squad]}


def save_club(w, body: dict) -> dict:
    """Store the edits of one club (fields, kits, players) and apply them to world w at once."""
    cid = body["id"]
    c = w.clubs[cid]
    d = load_edits()
    ce = d["clubs"].get(cid, {})
    for f in CLUB_FIELDS:
        if f in body and body[f] not in (None, "") and str(body[f]) != str(getattr(c, f)):
            ce[f] = body[f]
    if body.get("colors") and list(body["colors"]) != list(c.colors):
        ce["colors"] = body["colors"]
    if body.get("kits"):
        ce["kits"] = {**ce.get("kits", {}), **body["kits"]}
    if ce:
        d["clubs"][cid] = ce
        apply_club(c, ce)
    for pe in body.get("players", []):
        p = w.players.get(pe["id"])
        if p is None or p.id in d["newPlayers"]:       # a created player has a form of his own (fm/creator.py)
            continue
        cur = {"name": p.name, "number": p.number, "age": p.age, "pos": positions.detail(p), "rating": round(p.rating)}
        ch = {k: pe[k] for k in cur if k in pe and str(pe[k]) != str(cur[k])}
        if not ch:
            continue
        e = d["players"].get(p.id, {"was": p.name})
        e.update(ch)
        d["players"][p.id] = e
        apply_player(p, ch)
    save_edits(d)
    _clear_caches()
    return club_json(w, cid)


def move_player(w, pid: str, to: str) -> dict:
    p = w.players[pid]
    if to not in w.clubs or to == p.club_id:
        return {"error": "pick another club"}
    d = load_edits()
    if pid in d["newPlayers"]:
        d["newPlayers"][pid]["club"] = to
    else:
        d["moves"][pid] = {"was": d["players"].get(pid, {}).get("was", p.name), "to": to}
    save_edits(d)
    old = p.club_id
    if old in w.clubs and pid in w.clubs[old].player_ids:
        w.clubs[old].player_ids.remove(pid)
    p.club_id = to
    w.clubs[to].player_ids.append(pid)
    from . import creator                          # a created club's made-up players make room, or come back
    for cid in (old, to):
        creator.fill(w, cid, d)
    return club_json(w, old)


def reset_club(cid: str):
    """Forget the edits of a club and of its players (the world must be reloaded to undo them)."""
    d = load_edits()
    d["clubs"].pop(cid, None)
    pref = cid + "#"
    d["players"] = {k: v for k, v in d["players"].items() if not k.startswith(pref)}
    d["moves"] = {k: v for k, v in d["moves"].items() if not k.startswith(pref) and v.get("to") != cid}
    save_edits(d)
