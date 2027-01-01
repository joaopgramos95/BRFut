"""Player faces for the cards: Sofascore photos (scripts/sofascore_faces.py -> data/faces/sofascore/) and a
neutral silhouette for players without one.

A player's Sofascore id is Player.face_id, set when the world is built from the ledger's ss_id, or from
data/faces/ss_ids.json (club_key -> {player name: Sofascore id}) for players whose ids were collected later.
Saves made before faces existed lack the field: face_file() then looks the player up by club and name.

Players Sofascore has no photo of, and the legendary ones, are in data/faces/more (scripts/faces_install.py): index.json
maps "<first club's key>#<player's name>" to a picture. It is read when a picture is asked for, so careers already
under way have them too, and nothing is stored in a save.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"
FACES = DATA / "faces" / "sofascore"
EXTRA_IDS = DATA / "faces" / "ss_ids.json"

# Head-and-shoulders outline: one translucent shade over whatever card it sits on, so it blends with any
# card colour (gold, silver, bronze, the club's colours). Same square frame as the Sofascore photos.
SILHOUETTE = b"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 150">
<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">
<stop offset="0" stop-color="#000" stop-opacity="0.16"/><stop offset="1" stop-color="#000" stop-opacity="0.30"/>
</linearGradient></defs>
<g fill="url(#g)">
<ellipse cx="75" cy="58" rx="27" ry="31"/>
<path d="M75 96c-17 0-30-5-37-9-17 6-30 20-31 39v24h136v-24c-1-19-14-33-31-39-7 4-20 9-37 9z"/>
</g>
</svg>"""

_files: dict[str, Path] | None = None
_extra: dict | None = None
_women: dict | None = None
_more: dict | None = None


def _index() -> dict[str, Path]:
    global _files
    if _files is None:
        _files = {}
        idx = FACES / "index.json"
        if idx.exists():
            try:
                d = json.loads(idx.read_text())
                _files = {sid: FACES / v["file"] for sid, v in d.get("files", {}).items()}
            except (ValueError, KeyError):
                _files = {}
        # files fetched after index.json was last written
        if FACES.exists():
            for f in FACES.iterdir():
                if f.suffix in (".png", ".webp", ".jpg") and f.stem not in _files:
                    _files[f.stem] = f
    return _files


def extra_ids() -> dict:
    global _extra
    if _extra is None:
        _extra = json.loads(EXTRA_IDS.read_text()) if EXTRA_IDS.exists() else {}
    return _extra


def women_photo(row: dict) -> str:
    """"women:<file>": her photo in data/faces/women (scripts/women_photos.py), when Sofascore has none."""
    global _women
    if _women is None:
        f = DATA / "faces" / "women" / "index.json"
        _women = json.loads(f.read_text()) if f.exists() else {}
    f = _women.get(f"{row.get('club_key', '')}#{row.get('player', '')}", {}).get("file")
    return "women:" + f if f and row.get("ss_id", "") not in _index() else ""


def ss_id_for(row: dict) -> str:
    """Sofascore id of a ledger player row ("" when unknown)."""
    if row.get("club_key", "").startswith("W:"):
        return women_photo(row) or row.get("ss_id") or ""
    return row.get("ss_id") or str(extra_ids().get(row.get("club_key", ""), {}).get(row.get("player", ""), ""))


def more_file(p) -> Path | None:
    """His photo from data/faces/more: the club in his id is the one he began the game at, wherever he plays now."""
    global _more
    if _more is None:
        f = DATA / "faces" / "more" / "index.json"
        try:
            _more = json.loads(f.read_text()) if f.exists() else {}
        except ValueError:
            _more = {}
    v = _more.get(f"{p.id.rsplit('#', 1)[0]}#{p.name}")
    f = DATA / "faces" / "more" / v["file"] if v else None
    return f if f and f.exists() else None


def face_file(p) -> Path | None:
    """The player's photo, or None (use SILHOUETTE)."""
    return _first_choice(p) or more_file(p)


def _first_choice(p) -> Path | None:
    sid = getattr(p, "face_id", "") or ""
    if sid.startswith("legend:"):                  # fm/legends.py: a picture in data/legends/faces
        from .legends import face_file as legend_face
        return legend_face(p)
    if sid.startswith("own:"):                     # fm/creator.py: a picture the user gave
        from .creator import picture_file
        return picture_file(sid[4:])
    if sid.startswith("women:"):
        f = DATA / "faces" / "women" / sid[6:]
        return f if f.exists() else None
    if not sid:
        club_key = p.id.split("#", 1)[0]
        sid = str(extra_ids().get(club_key, {}).get(p.name, ""))
    f = _index().get(sid) if sid else None
    return f if f and f.exists() else None


def has_photo(p) -> bool:
    return face_file(p) is not None


def silhouette_file() -> Path:
    f = DATA / "faces" / "silhouette.svg"
    if not f.exists() or f.read_bytes() != SILHOUETTE:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(SILHOUETTE)
    return f


def image_for(p) -> Path:
    """What /img/face serves: the photo, else the silhouette."""
    return face_file(p) or silhouette_file()
