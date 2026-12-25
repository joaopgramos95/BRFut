"""Real players who exist twice: the same person listed by two clubs in the data (a mid-season move seen by two
sources, a renamed club entered twice, a squad copied onto the wrong club).

Two ledger rows are the same person when the names agree and they share a person id from a source (ogol, ESPN,
Sofascore, Flashscore) or the same birth date. Different ids mean different people: many "Carlos Eduardo, 20" are
different players. The copy kept is the one who played more league minutes in the data season, then the one with an
EA rating, then the one at the club of the higher division. Reserve sides' copies of A-team players are handled by
fm/reserves.py.
"""
from __future__ import annotations

import csv
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

STRONG = ("ogol_id", "espn_id", "ss_id", "fs_player")


@lru_cache(maxsize=None)
def _nm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z ]", " ", s)).strip()


def _rows(ledger: Path) -> list:
    with open(ledger / "players.csv", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def groups(w, rows: list) -> list[list[str]]:
    """Lists of player ids of w (starting-data players, ids 'club#n') that are one real person; the first is kept."""
    by_key = defaultdict(list)                      # (club, name) -> rows; ambiguous pairs are left alone
    for r in rows:
        by_key[r["club_key"], _nm(r["player"])].append(r)
    found = []                                      # (pid, row)
    for p in w.players.values():
        m = re.match(r"^(.*)#\d+$", p.id)
        if not m:
            continue
        rs = by_key.get((m.group(1), _nm(p.name)), [])
        if len(rs) == 1:
            found.append((p.id, rs[0]))
    by_name = defaultdict(list)
    for pid, r in found:
        by_name[_nm(r["player"])].append((pid, r))
    out = []
    tier = {}
    for cid, info in w.comps.items():
        for c in w.members.get(cid, []):
            if info.tier and info.kind == "league":
                tier[c] = min(tier.get(c, 99), info.tier)
    for name, items in by_name.items():
        if len(items) < 2:
            continue
        parent = list(range(len(items)))

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                a, b = items[i][1], items[j][1]
                if a["club_key"] == b["club_key"]:
                    continue
                if any(a.get(f) and a.get(f) == b.get(f) for f in STRONG) or (a.get("dob") and a["dob"] == b.get("dob")):
                    parent[root(i)] = root(j)
        comp = defaultdict(list)
        for i in range(len(items)):
            comp[root(i)].append(items[i])
        for members in comp.values():
            if len({r["club_key"] for _, r in members}) < 2:
                continue
            members.sort(key=lambda x: (-_num(x[1].get("fs_league_minutes")), -_num(x[1].get("fs_minutes")),
                                        not x[1].get("ea_fc27_overall"), tier.get(x[1]["club_key"], 99)))
            out.append([pid for pid, _ in members])
    return out


def drop(w, rows: list) -> int:
    """A new world: only the kept copy is created (fm/world.py)."""
    n = 0
    for grp in groups(w, rows):
        for pid in grp[1:]:
            p = w.players.pop(pid, None)
            c = w.clubs.get(p.club_id) if p else None
            if c and pid in c.player_ids:
                c.player_ids.remove(pid)
            n += 1
    return n


def retire(g, ledger: Path) -> int:
    """Once per save: of each person's copies still playing one plays on (the user's own player first, then in the
    order above) and the others retire; AI squads left short are topped up (fm/reserves.py)."""
    if getattr(g, "duplicates_retired", False):
        return 0
    g.duplicates_retired = True
    out = []
    for grp in groups(g.w, _rows(ledger)):
        active = [pid for pid in grp if not g.w.players[pid].retired]
        active.sort(key=lambda pid: g.w.players[pid].club_id != g.user)       # stable: the order above otherwise
        if len(active) < 2:
            continue
        out += active[1:]
    out += same_club_twins(g)
    from . import reserves
    n = reserves.retire_players(g, out, "{n} players who existed twice (the same person at two clubs in the starting data) retire.")
    return n


def same_club_twins(g) -> list:
    """A club entered twice under two names (one ogol team id, e.g. Sete de Setembro-AL = Sporting FC): the copies
    at the entry of the lower division (the later key when level) that still play, when the other copy plays too."""
    by_tid = defaultdict(list)
    for cid in g.w.clubs:
        m = re.match(r"^/equipe/[^/]+/(\d+)$", cid)
        if m:
            by_tid[m.group(1)].append(cid)
    div = {}
    for comp, info in g.w.comps.items():
        for c in g.members.get(comp, []):
            if comp.count("-") == 2 and comp.rsplit("-", 1)[1].isdigit():
                div[c] = min(div.get(c, 99), int(comp.rsplit("-", 1)[1]))
    out = []
    for keys in by_tid.values():
        if len(keys) < 2:
            continue
        keys.sort(key=lambda k: (div.get(k, 99), k))
        seen = set()
        for k in keys:
            for p in g.w.players.values():
                if not re.match(rf"^{re.escape(k)}#\d+$", p.id) or p.retired:
                    continue
                key = (_nm(p.name), p.age)
                if key in seen and p.club_id != g.user:
                    out.append(p.id)
                seen.add(key)
    return out
