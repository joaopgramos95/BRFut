"""Clubs and players the user makes in the Club editor (fm/editor.py), created again in every freshly loaded world.

They are kept in the editor's file, data/edits/clubs.json:
  "newClubs":   {club_id: {"name", "comps": [competition ids], "country", "state", "city", "stadium", "capacity",
                           "colors", "badge": picture file, "level"}}
  "newPlayers": {player_id: {"club", "name", "age", "nat", "number", "pos", "alt", "foot", "weak_foot", "skill_moves",
                             "height", "potential", "sub": {sub-attribute: value}, "photo": picture file}}
Pictures (the badge, the photo on the player's card) are copied to data/edits/pictures/. They are never deleted:
a career already saved may still show them.

A new club takes a place in the league chosen, and the weakest club of each division goes one down, as for the
fictional clubs (fm/legends.insert). Its squad has 22 places filled with made-up players of the level chosen; each
player created there, or moved there, takes the place of a made-up one of his line. The made-up players can be edited
like any other (their ids are '<club>#g<n>', those of created players '<club>#c<n>').

A created player's overall follows from his attributes: the weights of his line (model.RATING_WEIGHTS) plus the
median gap between EA FC 27's overall and that weighted mean in his position (OFFSET, men's cards).
"""
from __future__ import annotations

import base64
import hashlib
import random
import re

from . import attributes, editor, nations, positions, ratings
from .model import Club, Player, weighted_rating

ID = "OWN:"
OFFSET = {"GK": 3.7, "CB": 1.9, "RB": 2.7, "LB": 3.0, "RWB": 2.7, "LWB": 3.0, "CDM": 2.6, "CM": 0.6, "CAM": 3.4,
          "RM": 5.4, "LM": 5.6, "RW": 1.2, "LW": 1.0, "CF": 0.5, "ST": -0.3}
NEAREST = {"RWB": "RB", "LWB": "LB", "CF": "ST"}          # positions without an EA profile of their own
KEEPER = ("goalkeeping_diving", "goalkeeping_handling", "goalkeeping_kicking", "goalkeeping_positioning",
          "goalkeeping_reflexes", "movement_reactions", "movement_acceleration", "movement_sprint_speed",
          "power_jumping", "power_strength", "attacking_short_passing", "skill_long_passing", "mentality_vision")
OUTFIELD = tuple(s for s in attributes.SUBS if not s.startswith("goalkeeping_"))
SQUAD = ("GK", "CB", "CB", "RB", "LB", "CDM", "CM", "CM", "RW", "LW", "ST",               # the first eleven, then
         "GK", "CB", "RB", "LB", "CDM", "CAM", "ST", "ST", "CB", "CM", "GK")              # the bench
MAX_PICTURE = 6_000_000
_SIGNATURES = {b"\x89PNG\r\n\x1a\n": ".png", b"\xff\xd8\xff": ".jpg"}


def relevant(pos: str) -> tuple:
    """The sub-attributes that count for a position: the ones the user must give."""
    return KEEPER if positions.LINE[pos] == "GK" else OUTFIELD


# ----------------------------------------------------------------------------------------------- pictures
def pictures():
    return editor.EDITS.parent / "pictures"


def picture_file(name: str):
    f = pictures() / str(name or "-")
    return f if name and "/" not in name and f.exists() else None


def own_picture(club: str = "", player: str = ""):
    """The picture the editor has now for a created club or player (a career may still show an older one)."""
    d = editor.load_edits()
    return picture_file(d["newClubs"].get(club, {}).get("badge") or d["newPlayers"].get(player, {}).get("photo"))


def store_picture(data: str) -> str:
    """Keep a picture sent by the page (a data URL, PNG or JPEG) and return its file name."""
    try:
        raw = base64.b64decode(str(data).split(",", 1)[1], validate=True)
    except (IndexError, ValueError):
        raise ValueError("The picture could not be read.") from None
    ext = next((x for s, x in _SIGNATURES.items() if raw.startswith(s)), None)
    if ext is None or len(raw) > MAX_PICTURE:
        raise ValueError("The picture could not be read.")
    pictures().mkdir(parents=True, exist_ok=True)
    f = pictures() / (hashlib.sha1(raw).hexdigest()[:20] + ext)
    if not f.exists():
        f.write_bytes(raw)
    return f.name


# ------------------------------------------------------------------------------------------------ players
def _estimator():
    from .legends import _estimator as shared
    return shared()


def _typical(pos: str, rating: float, age, key: str, foot=None, height=None) -> dict:
    near = NEAREST.get(pos, pos)
    full = _estimator().estimate(positions.LINE[pos], rating, age, key, [near], foot=foot, height=height)
    full.update(position=pos, alt_positions=[], playstyles=[], source="created")
    return full


def _overall(pos: str, sub: dict) -> float:
    r = weighted_rating(positions.LINE[pos], attributes.engine_attrs({"sub": sub})) + OFFSET[pos]
    return round(max(20.0, min(99.0, r)), 1)


def full_set(e: dict, key: str) -> dict:
    """All 34 sub-attributes of a created player: his own, and for those his position does not need typical ones."""
    pos = e["pos"]
    own = {s: int(e["sub"][s]) for s in relevant(pos)}
    first = attributes.COMPONENTS["goalkeeping"] if pos == "GK" else own
    guess = sum(own[s] for s in first) / len(first)
    full = _typical(pos, guess, e.get("age") or 25, key, e.get("foot") or None, e.get("height") or None)
    full["sub"].update(own)
    full["face"] = _estimator().face_stats(full["sub"], "gk" if pos == "GK" else "outfield")
    full["weak_foot"], full["skill_moves"] = int(e.get("weak_foot") or 3), int(e.get("skill_moves") or 2)
    full["alt_positions"] = [x for x in e.get("alt") or [] if x in positions.ORDER and x != pos]
    return full


def preview(e: dict) -> dict:
    """The form's live numbers: the overall and the six of the card, once every attribute is there."""
    full = full_set(clean_player(e, partial=True), "preview")
    return {"overall": round(_overall(full["position"], full["sub"])),
            "face": [[lab, full["face"][f]] for lab, f in zip(full["face_labels"], attributes.FACE)]}


def typical(pos: str, rating: float, age) -> dict:
    """Usual attributes of a position at an overall (the median profile), to start from."""
    if pos not in positions.ORDER:
        raise ValueError("Choose a position.")
    rating = max(20.0, min(99.0, float(rating)))
    y, o = attributes.age_terms(float(age or 25))
    near = _estimator().pos[NEAREST.get(pos, pos)]
    sub = {s: max(5.0, min(99.0, a + b * rating + c * y + d * o)) for s, a, b, c, d in near}
    weights = [s for a in attributes.COMPONENTS if a in _line_weights(pos) for s in attributes.COMPONENTS[a]]
    for _ in range(8):                                 # so that the overall is the one asked for
        gap = rating - _overall(pos, {s: round(v) for s, v in sub.items()})
        if abs(gap) < 0.4:
            break
        for s in set(weights):
            sub[s] = max(5.0, min(99.0, sub[s] + gap))
    return {s: int(round(sub[s])) for s in relevant(pos)}


def _line_weights(pos: str) -> dict:
    from .model import RATING_WEIGHTS
    return RATING_WEIGHTS[positions.LINE[pos]]


def _int(v, lo: int, hi: int, what: str, need: bool = True):
    if v in (None, ""):
        if need:
            raise ValueError(f"Fill in: {what}.")
        return None
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        raise ValueError(f"Fill in: {what}.") from None
    if not lo <= n <= hi:
        raise ValueError(f"{what} must be between {lo} and {hi}.")
    return n


def clean_player(e: dict, partial: bool = False) -> dict:
    """The form's fields checked; ValueError with a message for the user. partial: only what the overall needs."""
    pos = e.get("pos")
    if pos not in positions.ORDER:
        raise ValueError("Choose a position.")
    name = re.sub(r"\s+", " ", str(e.get("name") or "")).strip()[:60]
    nat = nations.canonical(e.get("nat"))
    if not partial and not name:
        raise ValueError("Write the player's name.")
    if not partial and not nat:
        raise ValueError("Choose the player's nationality.")
    sub = e.get("sub") or {}
    if any(sub.get(s) in (None, "") for s in relevant(pos)):
        raise ValueError("Give a rating for every attribute.")
    out = {"name": name, "nat": nat, "pos": pos, "alt": [x for x in e.get("alt") or [] if x in positions.ORDER and x != pos],
           "age": _int(e.get("age") or (25 if partial else None), 15, 45, "Age"),
           "number": _int(e.get("number"), 1, 99, "Shirt number", need=False),
           "foot": "Left" if e.get("foot") == "Left" else "Right",
           "weak_foot": _int(e.get("weak_foot") or 3, 1, 5, "Weak foot"),
           "skill_moves": _int(e.get("skill_moves") or 2, 1, 5, "Skill moves"),
           "height": _int(e.get("height"), 140, 220, "Height", need=False),
           "potential": _int(e.get("potential"), 20, 99, "Potential", need=False),
           "sub": {s: _int(sub[s], 1, 99, "Each attribute") for s in relevant(pos)}}
    return out


def _make(pid: str, e: dict) -> Player:
    full = full_set(e, pid)
    rating = _overall(e["pos"], full["sub"])
    p = Player(pid, e["name"], positions.LINE[e["pos"]], e["age"], e["nat"], rating, "created", e["club"], e.get("number"),
               value_eur=ratings.value_from_rating(rating, e["age"]))
    p.ea, p.attrs, p.attrs_source = full, attributes.engine_attrs(full), "created"
    attributes.finish(p)
    if e.get("potential"):
        p.potential = float(max(e["potential"], p.rating))
    if e.get("photo"):
        p.face_id = "own:" + e["photo"]
    return p


def _put(w, p: Player):
    old = w.players.get(p.id)
    if old is not None and old.club_id in w.clubs and p.id in w.clubs[old.club_id].player_ids:
        w.clubs[old.club_id].player_ids.remove(p.id)
    w.players[p.id] = p
    w.clubs[p.club_id].player_ids.append(p.id)


def _drop(w, pid: str):
    p = w.players.pop(pid, None)
    if p is not None and p.club_id in w.clubs and pid in w.clubs[p.club_id].player_ids:
        w.clubs[p.club_id].player_ids.remove(pid)


# -------------------------------------------------------------------------------------------------- clubs
def _make_club(cid: str, e: dict) -> Club:
    from . import kits
    c = Club(cid, e["name"], e["country"], state=e.get("state") or None, city=e.get("city") or None,
             colors=tuple(e["colors"]), stadium=e.get("stadium") or None, capacity=e.get("capacity") or None)
    f = picture_file(e.get("badge"))
    c.badge = str(f) if f else None
    kits.initial(c, None)
    return c


def add_clubs(w, d: dict) -> int:
    """The created clubs whose leagues this world has (the women's world has none of them), in their leagues."""
    from . import legends
    new = {cid: e for cid, e in d["newClubs"].items() if cid not in w.clubs and all(x in w.members for x in e["comps"])}
    for cid, e in new.items():
        w.clubs[cid] = _make_club(cid, e)
    for cid, e in new.items():
        for comp in e["comps"]:
            legends.insert(w, cid, comp, set(d["newClubs"]))
    return len(new)


def add_players(w, d: dict) -> int:
    n = 0
    for pid, e in d["newPlayers"].items():
        if e["club"] in w.clubs:
            _put(w, _make(pid, e))
            n += 1
    return n


def _names(w, nation: str) -> tuple:
    """First names and surnames of the world's players of a nation (of every nation when it has few)."""
    from .academy import FALLBACK_FIRST, FALLBACK_LAST
    pairs = [(x[0], x[-1]) for p in w.players.values() if (nations.canonical(p.nationality) or p.nationality) == nation
             and "#g" not in p.id and "#c" not in p.id and not getattr(p, "woman", False)
             for x in (p.name.split(),) if len(x) > 1 and min(len(x[0]), len(x[-1])) > 1]
    if len(pairs) < 30:
        return FALLBACK_FIRST, FALLBACK_LAST
    return [a for a, _ in pairs], [b for _, b in pairs]


def _made_up(w, cid: str, level: float) -> list:
    """The 22 made-up players of a created club, always the same ones: the best 16 average exactly `level`."""
    rng = random.Random(f"own-club|{cid}")
    c = w.clubs[cid]
    nation = nations.canonical(c.country) or c.country
    firsts, lasts = _names(w, nation)
    rate = [level + (1.0 if i < 11 else -3.0) + rng.gauss(0.0, 1.5) for i in range(len(SQUAD))]
    shift = level - sum(sorted(rate, reverse=True)[:16]) / 16
    out, used = [], set()
    for i, pos in enumerate(SQUAD, 1):
        name = next((n for n in (f"{rng.choice(firsts)} {rng.choice(lasts)}" for _ in range(50)) if n not in used), f"Player {i}")
        used.add(name)
        pid, age, rating = f"{cid}#g{i}", rng.randint(18, 33), round(max(20.0, min(96.0, rate[i - 1] + shift)), 1)
        p = Player(pid, name, positions.LINE[pos], age, nation, rating, "created", cid, i,
                   value_eur=ratings.value_from_rating(rating, age))
        p.ea = _typical(pos, rating, age, pid)
        p.ea["source"] = "estimated"
        p.attrs = attributes.engine_attrs(p.ea)
        attributes.finish(p)
        out.append(p)
    return out


def fill(w, cid: str, d: dict):
    """The made-up players a created club still needs: one leaves for each created or moved player of his line,
    the last of the line first, but never one the user has edited or moved."""
    if cid not in d["newClubs"] or cid not in w.clubs:
        return
    prefix = cid + "#g"
    squad = _made_up(w, cid, float(d["newClubs"][cid]["level"]))
    came = [w.players[p].position for p in w.clubs[cid].player_ids if not p.startswith(prefix)]
    touched = {p.id for p in squad if p.id in d["players"] or p.id in d["moves"]}
    gone = set()
    for line in came:
        out = next((p for p in reversed(squad) if p.position == line and p.id not in gone and p.id not in touched), None)
        if out is not None:
            gone.add(out.id)
    for p in squad:
        if p.id in gone:
            _drop(w, p.id)
        elif p.id not in w.players:
            mv = d["moves"].get(p.id)
            if mv and mv.get("to") in w.clubs:
                p.club_id = mv["to"]
            _put(w, p)
            if p.id in d["players"]:
                editor.apply_player(p, d["players"][p.id])
    c = w.clubs[cid]
    top = sorted((w.players[p].rating for p in c.player_ids), reverse=True)[:16]
    c.reputation = sum(top) / len(top) if top else 35.0
    c.money = round(ratings.wage_from_rating(c.reputation) * 30, -3)


# ----------------------------------------------------------------------------------- the editor's requests
def options(w) -> dict:
    """What the forms offer: nations, positions with their attributes, the leagues a club can join."""
    leagues: dict = {}
    for c in sorted(w.comps.values(), key=lambda c: (c.country, c.kind != "league", c.tier or 9, c.name)):
        if c.kind in ("league", "state") and w.members.get(c.id):
            reps = sorted(w.clubs[x].reputation for x in w.members[c.id] if x in w.clubs)
            leagues.setdefault(c.country, []).append(
                {"id": c.id, "name": c.name, "kind": c.kind, "clubs": len(w.members[c.id]),
                 "level": round(reps[len(reps) // 2]) if reps else 50})
    states = sorted({c.split("-")[1] for c in w.members if c.startswith("BRA-") and c.count("-") == 2 and c.endswith("-1")})
    return {"nations": sorted(nations.NATIONS), "positions": list(positions.ORDER),
            "relevant": {"GK": KEEPER, "outfield": OUTFIELD}, "leagues": leagues, "states": states}


def created(w) -> list:
    d = editor.load_edits()
    out = []
    for cid in d["newClubs"]:
        if cid in w.clubs:
            c = w.clubs[cid]
            comp = w.comps.get(d["newClubs"][cid]["comps"][0])
            out.append({"id": cid, "name": c.name, "badge": f"/img/own?club={cid}" if c.badge else None,
                        "comp": comp.name if comp else ""})
    return out


def _next(d: dict) -> int:
    d["seq"] = int(d.get("seq", 0)) + 1
    return d["seq"]


def save_player(w, body: dict) -> dict:
    """Create a player in a club, or change one created before (body["id"])."""
    d = editor.load_edits()
    pid, club = body.get("id"), body.get("club")
    old = d["newPlayers"].get(pid) if pid else None
    if pid and old is None or club not in w.clubs:
        raise ValueError("Pick a club.")
    e = clean_player(body)
    e["club"] = old["club"] if old else club
    e["photo"] = store_picture(body["photo"]) if body.get("photo") else "" if body.get("photo") == "" else (old or {}).get("photo", "")
    pid = pid or f"{club}#c{_next(d)}"
    p = _make(pid, e)
    d["newPlayers"][pid] = e
    editor.save_edits(d)
    _put(w, p)
    fill(w, e["club"], d)
    _refresh(w, e["club"])
    return editor.club_json(w, e["club"])


def player_form(pid: str) -> dict:
    e = editor.load_edits()["newPlayers"][pid]
    return {**{k: v for k, v in e.items() if k != "photo"}, "id": pid, "hasPhoto": picture_file(e.get("photo")) is not None}


def delete_player(w, pid: str) -> dict:
    d = editor.load_edits()
    club = d["newPlayers"].pop(pid)["club"]
    editor.save_edits(d)
    _drop(w, pid)
    fill(w, club, d)
    _refresh(w, club)
    return editor.club_json(w, club)


def _refresh(w, cid: str):
    from . import world
    editor._clear_caches()
    w.clubs[cid].reputation = world.strength(w, cid)


def clean_club(w, e: dict) -> dict:
    name = re.sub(r"\s+", " ", str(e.get("name") or "")).strip()[:40]
    if len(name) < 2:
        raise ValueError("Write the club's name.")
    comp = w.comps.get(e.get("comp"))
    if comp is None or comp.kind not in ("league", "state") or comp.id not in w.members:
        raise ValueError("Choose the league the club plays in.")
    if any(c.name.lower() == name.lower() and c.country == comp.country for c in w.clubs.values()):
        raise ValueError("There is already a club with that name in the country.")
    comps, state = [comp.id], None
    if comp.kind == "state":
        state = comp.id.split("-")[1]
    elif comp.country == "Brazil":                     # a club of the national divisions plays its state's too
        state = str(e.get("state") or "")
        if f"BRA-{state}-1" not in w.members:
            raise ValueError("Choose the club's state.")
        comps.append(f"BRA-{state}-1")
    cols = [x if re.fullmatch(r"#[0-9a-fA-F]{6}", str(x)) else dflt
            for x, dflt in zip(list(e.get("colors") or []) + ["", ""], ("#1f6f43", "#ffffff"))]
    return {"name": name, "comps": comps, "country": comp.country, "state": state,
            "city": str(e.get("city") or "").strip()[:60], "stadium": str(e.get("stadium") or "").strip()[:80],
            "capacity": _int(e.get("capacity"), 100, 300000, "Capacity", need=False), "colors": cols[:2],
            "level": _int(e.get("level"), 20, 95, "Level of the squad")}


def create_club(w, body: dict) -> str:
    """Store a new club and put it in world w. Returns its id."""
    d = editor.load_edits()
    e = clean_club(w, body)
    e["badge"] = store_picture(body["badge"]) if body.get("badge") else ""
    cid = f"{ID}{_next(d)}"
    d["newClubs"][cid] = e
    editor.save_edits(d)
    add_clubs(w, d)
    fill(w, cid, d)
    editor._clear_caches()
    return cid


def set_badge(w, cid: str, data: str):
    d = editor.load_edits()
    d["newClubs"][cid]["badge"] = store_picture(data) if data else ""
    editor.save_edits(d)
    f = picture_file(d["newClubs"][cid]["badge"])
    w.clubs[cid].badge = str(f) if f else None


def delete_club(cid: str):
    """Forget a created club, the players created in it and every edit about it (the world must be loaded again)."""
    d = editor.load_edits()
    if d["newClubs"].pop(cid, None) is None:
        raise ValueError("Pick a club.")
    d["newPlayers"] = {k: v for k, v in d["newPlayers"].items() if v["club"] != cid}
    editor.save_edits(d)
    editor.reset_club(cid)
