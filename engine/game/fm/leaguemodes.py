"""Two optional modes of a career, chosen at its start (server /api/new) and kept on the world (w.modes), because the first
season is drawn while the Game is being built:

  * play-offs ("playoffs"): every league enlarged to 24-28 clubs where the divisions below can give them, in two groups;
    all play home and away inside the group, then a round of 16, quarter-finals, semi-finals and final over two legs
    (structure.playoff_league), as the Brasileirão was decided until 2002;
  * Série E ("serie_e"): the fifth division the clubs proposed to the CBF in 2025: a Série D of 20 clubs in the
    format of the Série C, and below it a Série E of 64 filled by the state championships. (The CBF chose instead to
    enlarge the Série D to 96 clubs in 2026.)

No club is invented: the clubs come from the divisions below, and in Brazil from the state championships."""
from __future__ import annotations

SIZES = ((28, 24), (24, 14), (20, 12))      # a division's new size, if every one below it can keep at least so many clubs
SERIE_D, SERIE_E = 20, 64
OPEN_D = 80                                 # the Série D with play-offs, when it is the last division: eight groups of ten


def on(w, what: str) -> bool:
    return bool((getattr(w, "modes", None) or {}).get(what))


def targets(sizes: list[int]) -> list[int]:
    """The new sizes of a chain of divisions, top first. No division shrinks to make the one above larger beyond SIZES."""
    out, rest = [], sum(sizes)
    for i, s in enumerate(sizes[:-1]):
        below = len(sizes) - 1 - i
        t = next((t for t, least in SIZES if t >= s and rest - t >= least * below), s)
        out.append(t)
        rest -= t
    return out + [rest]


def chains(comp_ids) -> list[list[str]]:
    """The league pyramids of the world (state championships apart), each from the top division down."""
    from . import structure
    low = {u: l for u, l, _ in structure.PROMOTION if u in comp_ids and l in comp_ids and not _state(u)}
    return [_chain(top, low) for top in low if top not in low.values()]


def _state(cid: str) -> bool:
    return cid.startswith("BRA-") and cid.count("-") == 2


def _chain(top, low):
    out = [top]
    while out[-1] in low:
        out.append(low[out[-1]])
    return out


def _strongest(w, ids) -> list[str]:
    return sorted(ids, key=lambda c: (-w.clubs[c].reputation, c))


def regroup(w, chain: list[str], sizes: list[int], stay=()):
    """Move the strongest clubs up until every division of the chain has its new size. Reserve sides stay out of a top division."""
    from . import reserves
    parents, seen, levels = reserves.parents(w), set(), []
    for cid in chain:                                   # (some clubs of the Série C are listed in the Série D too)
        levels.append([c for c in dict.fromkeys(w.members[cid]) if c in w.clubs and c not in seen])
        seen.update(levels[-1])
    for i, size in enumerate(sizes[:-1]):
        for j in range(i + 1, len(levels)):
            short = size - len(levels[i])
            if short <= 0:
                break
            higher = {c for lv in levels[:i] for c in lv}           # (a B team plays below its club, never beside it)
            up = [c for c in _strongest(w, levels[j]) if c not in stay and (c not in parents
                  or not reserves.top_flight(w, chain[i]) and parents[c] in higher)][:short]
            levels[i] += up
            levels[j] = [c for c in levels[j] if c not in up]
        extra = levels[i][size:] and sorted(reversed(_strongest(w, levels[i])), key=lambda c: c in stay)[:len(levels[i]) - size]
        if extra:
            levels[i] = [c for c in levels[i] if c not in extra]
            levels[i + 1] += extra
    for cid, clubs in zip(chain, levels):
        w.members[cid] = clubs


def fill_from_states(w, cid: str, size: int, chain: list[str]):
    """Clubs of the state first divisions outside the national leagues join cid: one of each state that has none, then
    the strongest."""
    national = {c for k in chain for c in w.members.get(k, ())}
    firsts = {k: [c for c in _strongest(w, m) if c in w.clubs and c not in national] for k, m in w.members.items()
              if _state(k) and k.endswith("-1")}
    here = w.members[cid]
    if len(here) > size:                                # the weakest are left with their state championship
        keep = set(_strongest(w, here)[:size])
        here[:] = [c for c in here if c in keep]
    for k in sorted(firsts):
        if len(here) < size and firsts[k] and not set(w.members[k]) & set(here):
            here.append(firsts[k].pop(0))
    rest = _strongest(w, {c for m in firsts.values() for c in m} - set(here))
    here += rest[:max(0, size - len(here))]


def prepare(w, playoffs: bool = False, serie_e: bool = False, stay=()):
    """Called on a fresh world, before the Game is made. stay: clubs that do not move (a challenge's relegated
    giant, the clubs of fm/leagueswap.py)."""
    from .world import CompInfo
    serie_e = serie_e and "BRA-D" in w.members
    w.modes = {k: True for k, v in (("playoffs", playoffs), ("serie_e", serie_e)) if v}
    if serie_e:
        w.comps["BRA-E"] = CompInfo("BRA-E", "Campeonato Brasileiro Série E", "Brazil", 5, "league")
        w.members["BRA-E"] = []
        brazil = ["BRA-A", "BRA-B", "BRA-C", "BRA-D", "BRA-E"]
        if not playoffs:
            regroup(w, brazil, [len(w.members[c]) for c in brazil[:3]] + [SERIE_D, 0], stay)
    if playoffs:
        for chain in chains(set(w.comps)):
            sizes = [len(set(w.members[c])) for c in chain]
            if chain[0] == "BRA-A":                     # (the Série D as it is counts some clubs of the Série C twice)
                own = len(set(w.members["BRA-D"]) - {c for k in chain[:3] for c in w.members[k]})
                sizes[3:] = [SERIE_D, own - SERIE_D] if serie_e else [own]
            regroup(w, chain, targets(sizes), stay)
        if "BRA-D" in w.members and not serie_e:
            fill_from_states(w, "BRA-D", OPEN_D, ["BRA-A", "BRA-B", "BRA-C", "BRA-D"])
    if serie_e:
        fill_from_states(w, "BRA-E", SERIE_E, ["BRA-A", "BRA-B", "BRA-C", "BRA-D", "BRA-E"])
