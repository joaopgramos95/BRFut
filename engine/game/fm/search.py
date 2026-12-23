"""Name search for clubs and players: accent-blind, word-prefix matching, with club aliases.

"sao paulo" finds São Paulo, "mbappe" finds Kylian Mbappé, "vini jr" finds Vinícius Júnior, and clubs are also found
by their other names: ESPN's short name and abbreviation ("Man Utd", "PSG"), the Wikipedia article title
("Clube Atlético Mineiro") and the slug of the club id ("/equipe/atletico-mineiro").
"""
import functools
import glob
import json
import os
import re
import unicodedata

from .world import ROOT

# typed short forms -> the word they stand for in names
SYNONYMS = {"utd": "united", "jr": "junior", "fc": "", "cf": "", "sc": "", "ec": "", "afc": "", "st": "saint"}


# common names that none of the data sources carry
NICKNAMES = {"Barcelona": ["Barça"], "Atlético-MG": ["Galo"], "Internazionale": ["Inter Milan"], "AC Milan": ["Milan"]}


@functools.lru_cache(maxsize=None)
def fold(s: str) -> str:
    """Lower case, accents removed, punctuation turned into spaces."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    s = s.replace("ø", "o").replace("æ", "ae").replace("ß", "ss").replace("ł", "l").replace("đ", "d").replace("ı", "i")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def _tokens(query: str) -> list:
    out = []
    for t in fold(query).split():
        t = SYNONYMS.get(t, t)
        if t:
            out.append(t)
    return out


def _words_match(tokens: list, text: str) -> bool:
    """Every typed word is the start of some word of the text (in any order)."""
    words = text.split()
    return all(any(w.startswith(t) for w in words) for t in tokens)


def score(query: str, names: list) -> int:
    """0 = no match; higher is better: exact name, then start of a name, then all words found."""
    q = fold(query)
    toks = _tokens(query)
    if not q or not toks:
        return 0
    best = 0
    for n in names:
        f = fold(n)
        if not f:
            continue
        if f == q or f.replace(" ", "") == q.replace(" ", ""):
            best = max(best, 4)
        elif f.startswith(q):
            best = max(best, 3)
        elif _words_match(toks, f):
            best = max(best, 2)
        elif len(q) >= 4 and q in f.replace(" ", ""):
            best = max(best, 1)
    return best


# ------------------------------------------------------------------ club aliases
def _espn_teams(d):
    if isinstance(d, dict):
        if "abbreviation" in d and "id" in d and "displayName" in d:
            yield d
        for v in d.values():
            yield from _espn_teams(v)
    elif isinstance(d, list):
        for v in d:
            yield from _espn_teams(v)


@functools.lru_cache(maxsize=1)
def _alias_table() -> dict:
    """club id -> other names, read once from the raw data (missing files are fine)."""
    out = {}
    for f in glob.glob(str(ROOT / "data" / "raw" / "espn" / "*" / "teams.json")):
        try:
            for t in _espn_teams(json.load(open(f))):
                names = {t.get("displayName"), t.get("shortDisplayName"), t.get("abbreviation"), t.get("name")}
                out.setdefault(f"ESPN:{t['id']}", set()).update(n for n in names if n)
        except (OSError, ValueError):
            continue
    kits = ROOT / "data" / "raw" / "wiki" / "kits.jsonl"
    if kits.exists():
        for line in open(kits):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            title = re.sub(r"\s*\(.*?\)$", "", r.get("wiki_title") or "")
            if title and r.get("club_id"):
                out.setdefault(r["club_id"], set()).add(title)
    return {k: sorted(v) for k, v in out.items()}


def club_names(c) -> list:
    names = [c.name] + _alias_table().get(c.id, []) + NICKNAMES.get(c.name, [])
    if c.id.startswith("/equipe/"):
        names.append(c.id.split("/")[2].replace("-", " "))
    return names


def clubs(w, query: str, limit: int = 30) -> list:
    hits = []
    for c in w.clubs.values():
        s = score(query, club_names(c))
        if s:
            hits.append((s, c))
    hits.sort(key=lambda x: (-x[0], -x[1].reputation))
    return [c for _, c in hits[:limit]]


def players(w, query: str, exclude_club=None, limit: int = 25) -> list:
    hits = []
    for p in w.players.values():
        if p.retired or (exclude_club is not None and p.club_id == exclude_club):
            continue
        s = score(query, [p.name])
        if s:
            hits.append((min(s, 2), p))      # any whole-word match ranks by rating: "salah" -> Mohamed Salah first
    hits.sort(key=lambda x: (-x[0], -x[1].rating))
    return [p for _, p in hits[:limit]]
