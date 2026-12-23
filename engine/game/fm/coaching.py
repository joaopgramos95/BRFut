"""How an AI club's manager makes it play (fm/managers.py keeps who manages where).

Every manager has a way of playing, kept on his record as p["play"] = {style, form, prag}:
  style   the style of play he prefers (fm/styles.py)
  form    the formation he prefers, or None (he picks one to suit the squad)
  prag    how pragmatic he is, 0..1: how far he will bend his style to the squad he has, and how readily he sits
          back as an underdog or goes for it as a favourite (season.ai_match_tactic)
Well-known managers have their real traits (KNOWN); the others get one drawn from their footballing culture
(their nationality) and, for former players, their old position.

What it does to the team:
  * The club plays his style when the squad suits it nearly as well as its best style: within 1.5 + 5 (1 - prag)
    points of style_scores (an idealist about 6, a pragmatist about 2). Measured in matches (Dec 2026), a style
    that fits 0-5 points worse costs about 0.06 points a match, 5-10 points worse about 0.28, so an idealist can
    pay for his ideas and a pragmatist hardly does. Otherwise he plays the style the squad suits best.
  * A new manager's style is new to the players: they learn it week by week (training.weekly), faster under a
    better coach: learning x (1 + 0.4 q), with q the coaching quality in -1..1, his reputation against what the
    club expects of its manager (its reputation - 2), six points to the full step.
  * A new manager lifts the dressing room: team morale +5 on his appointment.
  * He always uses his own formation (in tests it cost nothing: +0.05 points a match on average).
  * The tactics are chosen again at each appointment and each new season (the squad changes); a side whose own
    style no longer fits keeps the style its players know (familiarity 0.7 or more) while it fits within 3 points,
    and only then takes the style the squad suits best.
  * The first time (settle), the managers already in charge bring their teams' familiarity with them.
"""
from __future__ import annotations

import random
import unicodedata

from .model import Tactic

# name -> (style, formation, pragmatism)
KNOWN = {
    "Diego Simeone": ("contra_ataque", "4-4-2", 0.85),
    "Mikel Arteta": ("posse_de_bola", "4-3-3", 0.45),
    "Hansi Flick": ("pressao_alta", "4-2-3-1", 0.35),
    "Xabi Alonso": ("posse_de_bola", "3-4-2-1", 0.5),
    "José Mourinho": ("contra_ataque", "4-2-3-1", 0.95),
    "Abel Ferreira": ("contra_ataque", "3-4-3", 0.85),
    "Filipe Luis": ("posse_de_bola", "4-2-3-1", 0.45),
    "Simone Inzaghi": ("posse_de_bola", "3-5-2", 0.5),
    "Filippo Inzaghi": ("contra_ataque", "3-5-2", 0.7),
    "Unai Emery": ("equilibrado", "4-4-2", 0.85),
    "Rúben Amorim": ("pressao_alta", "3-4-3", 0.25),
    "Ange Postecoglou": ("ataque_total", "4-3-3", 0.1),
    "Roberto De Zerbi": ("posse_de_bola", "4-2-3-1", 0.2),
    "Massimiliano Allegri": ("retranca", "3-5-2", 0.95),
    "Maurizio Sarri": ("tiki_taka", "4-3-3", 0.2),
    "Mauricio Pochettino": ("pressao_alta", "4-2-3-1", 0.6),
    "Andoni Iraola": ("pressao_alta", "4-2-3-1", 0.35),
    "Oliver Glasner": ("pressao_alta", "3-4-2-1", 0.45),
    "Luciano Spalletti": ("posse_de_bola", "4-2-3-1", 0.55),
    "Vincent Kompany": ("posse_de_bola", "4-2-3-1", 0.3),
    "Enzo Maresca": ("posse_de_bola", "4-2-3-1", 0.3),
    "Gian Piero Gasperini": ("pressao_alta", "3-4-2-1", 0.3),
    "Tite": ("equilibrado", "4-1-4-1", 0.75),
    "Dorival Júnior": ("equilibrado", "4-2-3-1", 0.75),
    "Renato Gaúcho": ("futebol_arte", "4-2-3-1", 0.6),
    "Rogério Ceni": ("posse_de_bola", "4-2-3-1", 0.5),
    "Juan Pablo Vojvoda": ("pressao_alta", "4-2-3-1", 0.6),
    "Artur Jorge": ("pressao_alta", "4-3-3", 0.55),
    "Jagoba Arrasate": ("jogo_direto", "4-4-2", 0.75),
    "Francesco Farioli": ("posse_de_bola", "4-3-3", 0.35),
    "Paulo Fonseca": ("posse_de_bola", "4-2-3-1", 0.4),
    "Leonardo Jardim": ("contra_ataque", "4-4-2", 0.8),
    "Cuca": ("cruzamentos", "4-2-3-1", 0.75),
    "Hernán Crespo": ("transicao_rapida", "3-5-2", 0.55),
    "Matías Almeyda": ("pressao_alta", "4-2-3-1", 0.5),
    "Gennaro Gattuso": ("pressao_alta", "4-3-3", 0.6),
    "Vincenzo Italiano": ("pressao_alta", "4-2-3-1", 0.3),
    "Raffaele Palladino": ("pressao_alta", "3-4-2-1", 0.45),
    "Thomas Frank": ("jogo_direto", "4-3-3", 0.7),
    "David Moyes": ("bola_parada", "4-4-2", 0.85),
    "Marco Silva": ("posse_de_bola", "4-2-3-1", 0.5),
    "Manuel Pellegrini": ("posse_de_bola", "4-2-3-1", 0.5),
    "Imanol Alguacil": ("pressao_alta", "4-3-3", 0.5),
    "Bruno Lage": ("transicao_rapida", "4-4-2", 0.6),
    "Bruno Genesio": ("transicao_rapida", "4-2-3-1", 0.65),
    "Frank Lampard": ("transicao_rapida", "4-2-3-1", 0.55),
    "Frank Schmidt": ("pressao_alta", "4-4-2", 0.6),
    "Matthias Jaissle": ("pressao_alta", "4-2-2-2", 0.4),
    "Francisco Javier García Pimienta": ("tiki_taka", "4-3-3", 0.2),
    "Sergio Lobera": ("tiki_taka", "4-3-3", 0.25),
    "Renato Paiva": ("posse_de_bola", "4-3-3", 0.4),
    "Thiago Carpini": ("contra_ataque", "4-2-3-1", 0.7),
    "Vagner Mancini": ("contra_ataque", "4-4-2", 0.8),
    "Guto Ferreira": ("retranca", "4-4-2", 0.85),
    "Fernando Diniz": ("relacionismo", "4-2-3-1", 0.05),
    "Luis Enrique": ("posse_de_bola", "4-3-3", 0.3),
    "Enrique Luis": ("posse_de_bola", "4-3-3", 0.3),
    "Carlo Ancelotti": ("equilibrado", "4-3-3", 0.95),
    "Davide Ancelotti": ("equilibrado", "4-3-3", 0.85),
    "Antonio Conte": ("contra_ataque", "3-5-2", 0.5),
    "Pep Guardiola": ("tiki_taka", "4-3-3", 0.25),
    "Jürgen Klopp": ("pressao_alta", "4-3-3", 0.4),
    "Thomas Tuchel": ("pressao_alta", "4-2-3-1", 0.7),
    "Julian Nagelsmann": ("pressao_alta", "4-2-3-1", 0.5),
    "Marcelo Bielsa": ("pressao_alta", "3-4-3", 0.05),
    "Arne Slot": ("posse_de_bola", "4-2-3-1", 0.5),
}

# footballing cultures: style -> weight
CULTURE = {
    "Spain": {"posse_de_bola": 3, "tiki_taka": 2, "pressao_alta": 2, "equilibrado": 1, "transicao_rapida": 1},
    "Italy": {"contra_ataque": 3, "equilibrado": 2, "retranca": 2, "posse_de_bola": 1, "pressao_alta": 1},
    "Germany": {"pressao_alta": 4, "transicao_rapida": 3, "equilibrado": 1},
    "Austria": {"pressao_alta": 4, "transicao_rapida": 3, "equilibrado": 1},
    "England": {"equilibrado": 1, "jogo_direto": 2, "cruzamentos": 2, "pressao_alta": 1, "bola_parada": 1},
    "Scotland": {"equilibrado": 1, "jogo_direto": 3, "cruzamentos": 2, "bola_parada": 1},
    "Wales": {"equilibrado": 1, "jogo_direto": 3, "cruzamentos": 2, "bola_parada": 1},
    "Ireland": {"equilibrado": 1, "jogo_direto": 3, "cruzamentos": 2, "bola_parada": 1},
    "Northern Ireland": {"equilibrado": 1, "jogo_direto": 3, "cruzamentos": 2, "bola_parada": 1},
    "Brazil": {"equilibrado": 1, "futebol_arte": 2, "contra_ataque": 2, "transicao_rapida": 1, "cruzamentos": 1,
               "relacionismo": 1},
    "Argentina": {"pressao_alta": 2, "contra_ataque": 2, "equilibrado": 1, "transicao_rapida": 1, "retranca": 1},
    "Uruguay": {"contra_ataque": 3, "equilibrado": 1, "retranca": 1, "pressao_alta": 1},
    "Portugal": {"equilibrado": 1, "posse_de_bola": 2, "contra_ataque": 2, "transicao_rapida": 2},
    "Netherlands": {"posse_de_bola": 3, "ataque_total": 2, "tiki_taka": 1, "equilibrado": 1},
    "France": {"equilibrado": 1, "transicao_rapida": 2, "contra_ataque": 2, "posse_de_bola": 1},
    "Mexico": {"posse_de_bola": 2, "equilibrado": 1, "transicao_rapida": 2, "pressao_alta": 1},
    "USA": {"pressao_alta": 2, "transicao_rapida": 2, "equilibrado": 1},
    "Japan": {"posse_de_bola": 2, "transicao_rapida": 2, "pressao_alta": 2},
}
DEFAULT_CULTURE = {"equilibrado": 1, "contra_ataque": 2, "posse_de_bola": 1, "pressao_alta": 1,
                   "transicao_rapida": 1, "jogo_direto": 1, "cruzamentos": 1}
BY_POSITION = {"GK": {"retranca": 1, "contra_ataque": 1}, "DF": {"retranca": 1, "contra_ataque": 1, "bola_parada": 1},
               "MF": {"posse_de_bola": 2, "tiki_taka": 1}, "FW": {"ataque_total": 1, "transicao_rapida": 1,
                                                                  "futebol_arte": 1}}
# the formations a manager of each style tends to choose (None: whatever suits the squad)
FORMS = {
    "equilibrado": [None, "4-4-2", "4-2-3-1"], "ataque_total": ["4-3-3", "3-4-3", "4-2-4"],
    "contra_ataque": ["4-4-2", "4-2-3-1", "5-3-2"], "transicao_rapida": ["4-2-3-1", "4-4-2", "4-3-3"],
    "posse_de_bola": ["4-3-3", "4-2-3-1"], "retranca": ["5-4-1", "4-5-1", "5-3-2"],
    "pressao_alta": ["4-3-3", "4-2-3-1", "3-4-2-1"], "jogo_direto": ["4-4-2", "4-4-1-1"],
    "cruzamentos": ["4-4-2", "4-2-3-1"], "tiki_taka": ["4-3-3"], "futebol_arte": ["4-2-2-2", "4-2-3-1"],
    "bola_parada": ["4-4-2", "4-5-1"], "relacionismo": ["4-2-3-1"],
}
BASE_TOL, STUBBORN_TOL = 1.5, 5.0
KEEP_TOL = 3.0
LEARN = 0.4
BOUNCE = 5.0


def _norm(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


_KNOWN = {_norm(k): v for k, v in KNOWN.items()}


def traits(g, p: dict) -> dict:
    """His way of playing (drawn once, then kept on his record)."""
    t = p.get("play")
    if t:
        return t
    k = _KNOWN.get(_norm(p["name"]))
    if k:
        t = {"style": k[0], "form": k[1], "prag": k[2]}
    else:
        rng = random.Random(f"{p['id']}|{p['name']}")
        w = dict(CULTURE.get(p.get("nat") or "", DEFAULT_CULTURE))
        pos = None
        if p.get("pid"):
            pl = g.w.players.get(p["pid"])
            pos = getattr(pl, "position", None) if pl else None
        for s, x in BY_POSITION.get(pos, {}).items():
            w[s] = w.get(s, 0) + x
        styles = sorted(w)
        style = rng.choices(styles, weights=[w[s] for s in styles])[0]
        prag = round(min(0.95, max(0.05, rng.betavariate(3, 2.5) + (0.08 if p.get("nat") in ("Italy", "Portugal") else 0))), 2)
        form = rng.choice(FORMS.get(style, [None])) if rng.random() < 0.7 else None
        t = {"style": style, "form": form, "prag": prag}
    p["play"] = t
    return t


def _manager(g, club):
    from . import managers
    if club == getattr(g, "user", None) or not managers.ready(g):
        return None
    return managers.at(g, club)


def quality(g, club: str, p: dict = None) -> float:
    """-1..1: the manager's reputation against what the club expects of its manager."""
    p = p or _manager(g, club)
    c = g.w.clubs.get(club)
    if not p or c is None:
        return 0.0
    return max(-1.0, min(1.0, (p.get("rep", 50) - (c.reputation - 2)) / 6.0))


def learn_rate(g, club: str) -> float:
    """Multiplier on how fast the club's players learn a style (training.weekly)."""
    return 1.0 + LEARN * quality(g, club)


def pragmatism(g, club: str) -> float:
    p = _manager(g, club)
    return traits(g, p)["prag"] if p else 0.6


def tactic_for(g, club: str):
    """The AI club's tactic under its manager (None: no manager, the squad decides)."""
    p = _manager(g, club)
    if not p:
        return None
    from .season import auto_tactic, style_scores
    squad = g.w.squad(club)
    t = traits(g, p)
    sc = style_scores(squad, styles=tuple(sorted({t["style"], *_ai_styles()})))
    base = auto_tactic(squad, sc)
    if not sc:
        return base
    fam = g.w.clubs[club].familiarity
    known = max(sc, key=lambda s: (fam.get(s, 0.0), sc[s]))          # the style the players know best
    best = max(sc.values())
    tol = BASE_TOL + STUBBORN_TOL * (1.0 - t["prag"])
    if sc.get(t["style"], -1e9) >= best - tol:
        style = t["style"]
    elif fam.get(known, 0.0) >= 0.7 and sc[known] >= best - KEEP_TOL:
        style = known
    else:
        style = base.style
    form = t["form"] or base.formation          # his formation costs nothing measurable (+0.05 points a match)
    return Tactic(form, style)


def _ai_styles():
    from .season import AI_STYLES
    return AI_STYLES


def appointed(g, club: str, quiet: bool = False):
    """A new man in charge: the tactics are his to choose, and the players want to impress him."""
    if club == getattr(g, "user", None):
        return
    getattr(g, "tactics", {}).pop(club, None)
    if not quiet:
        c = g.w.clubs.get(club)
        if c is not None:
            from .morale import _move
            c.morale = _move(getattr(c, "morale", 50.0), BOUNCE)


def settle(g):
    """The first time managers choose (a new game, or a save from before this): the men already in charge have
    been drilling their way for a while, so the players know it as well as the style they played until now."""
    for club in list(g.w.clubs):
        if club == getattr(g, "user", None) or club.startswith("NAT:"):
            continue
        old = g.tactics.pop(club, None)
        new = g.tactic(club)
        if old is not None and new.style != old.style and _manager(g, club):
            fam = g.w.clubs[club].familiarity
            fam[new.style] = max(fam.get(new.style, 0.5), fam.get(old.style, 0.5))


def new_season(g):
    """The squads changed: every AI club's tactics are chosen again."""
    for k in list(getattr(g, "tactics", {})):
        if k != getattr(g, "user", None):
            g.tactics.pop(k, None)


def describe(g, p: dict, club: str = None) -> dict:
    from .styles import STYLES
    t = traits(g, p)
    prag = t["prag"]
    out = {"style": STYLES.get(t["style"], {}).get("en", t["style"]), "style_id": t["style"], "form": t["form"],
           "prag": prag, "mind": ("an idealist" if prag < 0.3 else "a pragmatist" if prag >= 0.75 else "flexible")}
    if club and club in g.w.clubs:
        q = quality(g, club, p)
        out["quality"] = ("outstanding for the club" if q >= 0.6 else "a good fit for the club" if q >= 0.15
                          else "below the club's level" if q <= -0.4 else "about the club's level")
        tac = g.tactic(club) if club != getattr(g, "user", None) and p.get("club") == club else None
        if tac:
            out["now"] = {"style": STYLES.get(tac.style, {}).get("en", tac.style), "form": tac.formation,
                          "own": tac.style == t["style"]}
    return out


def play_line(g, p: dict, club: str = None) -> str:
    """One sentence on how his teams play (the pre-match card, his profile)."""
    d = describe(g, p, club)
    s = f"His way: {d['style'].lower() if d['style_id'] != 'tiki_taka' else 'tiki-taka'}" + (f" in a {d['form']}" if d["form"] else "")
    now = d.get("now")
    if now and not now["own"]:
        s += f", but his squad does not suit it, so his side plays {now['style'].lower()}"
        if now["form"] != d["form"]:
            s += f" ({now['form']})"
    s += {"an idealist": "; an idealist, he plays it against anyone",
          "a pragmatist": "; a pragmatist, he sits back against stronger sides"}.get(d["mind"], "")
    return s + "."
