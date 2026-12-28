"""Styles of play and how they turn a line-up into expected goals.

Three of the eight styles carry the names of the familiar Brasfoot-type options (jogo equilibrado, ataque total,
contra-ataque); the other five are new. Each style says
  * which team metrics its attack relies on ("attack") and which its defence relies on ("defence");
  * tempo: multiplier on its own chance volume; allow: multiplier on the opponent's chance volume;
  * line: defensive line height in [-1, 1]; a high line leaves space behind for fast, direct opponents;
  * press: how hard it presses in [0, 1]; pressing hurts opponents that build up through midfield;
  * build: how much its attack depends on building up through midfield (exposure to pressing) in [0, 1];
  * runs: how much its attack lives on runs into space (benefits from a high opposing line) in [0, 1];
  * poss: possession tendency in [-1, 1]; poss_gain: how much extra possession turns into extra chances;
  * drain: in-match fatigue multiplier;
  * cross (optional, default 0): how much its attack lives on balls into the box: wide delivery and heading
    against the opponent's aerial defence;
  * dribble (optional, default 0): how much its attack lives on beating men one against one;
  * corners (optional, default 1): multiplier on the corners it wins;
  * fluid (optional, default 0): share of the out-of-position penalty a player is spared (positionless play).

Team metrics (0-99) come from the attributes of the players on the pitch, by line (see team_metrics).
How strongly a style's modifiers apply depends on the team's familiarity with it (0..1, raised by training):
factor 0.4 + 0.6 * familiarity.
"""
from __future__ import annotations

from .energy import skill_factor
from .sharpness import factor as sharp_factor, of as sharp_of
from .morale import performance as morale_factor

import math

BASE_XG = 1.05
HOME_FACTOR = 1.18
K = 0.075
MAX_GAP = 30.0

STYLES = {
    "equilibrado": dict(
        pt="Jogo equilibrado", en="Balanced",
        desc="No extremes. Uses the whole squad's quality evenly.",
        attack={"finish": .30, "create": .30, "speed": .20, "aerial": .10, "power": .10},
        defence={"block": .55, "gk": .30, "back_pace": .15},
        tempo=1.00, allow=1.00, line=0.0, press=0.25, build=0.4, runs=0.3, poss=0.0, poss_gain=0.25, drain=1.00),
    "ataque_total": dict(
        pt="Ataque total", en="All-out attack",
        desc="Everyone forward: many more chances for both sides. Rewards finishing and technique; "
             "exposed to fast counters.",
        attack={"finish": .35, "create": .30, "speed": .15, "aerial": .10, "power": .10},
        defence={"block": .50, "gk": .30, "back_pace": .20},
        tempo=1.30, allow=1.25, line=1.0, press=0.35, build=0.4, runs=0.3, poss=0.3, poss_gain=0.25, drain=1.15),
    "contra_ataque": dict(
        pt="Contra-ataque", en="Counter-attack",
        desc="Sit deep, concede the ball, break fast. Needs pace and finishing up front; deadly against high "
             "lines.",
        attack={"speed": .40, "finish": .40, "precision": .20},
        defence={"block": .60, "gk": .30, "back_pace": .10},
        tempo=0.85, allow=0.84, line=-0.7, press=0.0, build=0.1, runs=1.0, poss=-0.6, poss_gain=0.0, drain=0.95),
    "transicao_rapida": dict(
        pt="Transição rápida", en="Fast transition",
        desc="Win the ball and attack within seconds. Favours fast players who are also precise "
             "(pace with passing and finishing).",
        attack={"speed": .40, "precision": .40, "finish": .20},
        defence={"block": .40, "press": .30, "gk": .20, "back_pace": .10},
        tempo=1.02, allow=0.97, line=0.2, press=0.5, build=0.2, runs=0.8, poss=-0.1, poss_gain=0.1, drain=1.10),
    "posse_de_bola": dict(
        pt="Posse de bola", en="Ball possession",
        desc="Keep the ball, wear the opponent down, shoot when the gap opens. Favours passing and shooting; "
             "suffers against a strong press if the passing is not good enough.",
        attack={"build": .35, "finish": .35, "create": .30},
        defence={"block": .35, "build": .30, "gk": .20, "back_pace": .15},
        tempo=0.95, allow=0.90, line=0.7, press=0.3, build=1.0, runs=0.1, poss=0.9, poss_gain=0.22, drain=0.95),
    "retranca": dict(
        pt="Retranca (ferrolho)", en="Park the bus",
        desc="Ten men behind the ball. Very few chances either way; relies on defenders and on a striker who "
             "converts the few chances there are.",
        attack={"finish": .60, "speed": .20, "aerial": .20},
        defence={"block": .70, "gk": .30},
        tempo=0.62, allow=0.62, line=-1.0, press=0.0, build=0.1, runs=0.6, poss=-0.9, poss_gain=0.0, drain=0.90),
    "pressao_alta": dict(
        pt="Pressão alta", en="High press",
        desc="Hunt the ball high up the pitch. Favours stamina and physique; ruins teams that build up slowly, "
             "but tires the side and leaves space behind.",
        attack={"press": .30, "finish": .30, "speed": .20, "create": .20},
        defence={"press": .45, "block": .35, "gk": .20},
        tempo=1.00, allow=0.97, line=0.8, press=1.0, build=0.3, runs=0.4, poss=0.2, poss_gain=0.20, drain=1.35),
    "jogo_direto": dict(
        pt="Jogo direto (bola longa)", en="Direct / long ball",
        desc="Skip midfield with long balls and crosses. Favours strong, good-in-the-air forwards; "
             "the press has nothing to bite on.",
        attack={"aerial": .40, "power": .30, "finish": .30},
        defence={"block": .50, "gk": .30, "power": .20},
        tempo=1.02, allow=0.95, line=-0.2, press=0.1, build=0.0, runs=0.7, poss=-0.4, poss_gain=0.1, drain=1.00),
    "cruzamentos": dict(
        pt="Jogo pelas pontas (cruzamentos)", en="Crossing game",
        desc="Everything goes wide and into the box: full-backs and wingers cross, the centre-forward and the "
             "centre-backs head. Favours crossers and big, strong headers; small dribblers and pure passers are "
             "wasted. Wins many corners; struggles against tall defences.",
        attack={"delivery": .40, "air_att": .40, "finish": .20},
        defence={"block": .55, "gk": .30, "back_pace": .15},
        tempo=1.00, allow=0.97, line=0.1, press=0.2, build=0.3, runs=0.2, poss=0.1, poss_gain=0.15, drain=1.05,
        cross=1.0, corners=1.35),
    "tiki_taka": dict(
        pt="Tiki-taka (toque de bola)", en="Tiki-taka",
        desc="Pass and pass until the goal is open, then pass it into the net (prime Barcelona). The opponent "
             "hardly touches the ball, and loses it at once when he does. Favours passers, technicians and "
             "composed, agile players; strong, aerial and direct players are penalised, and so is a keeper who "
             "cannot play with his feet. Very exposed to a good press if the passing is not top class.",
        attack={"build": .45, "create": .40, "finish": .15},
        defence={"build": .35, "press": .30, "block": .20, "gk": .15},
        tempo=0.88, allow=0.85, line=0.9, press=0.7, build=1.0, runs=0.0, poss=1.0, poss_gain=0.25, drain=1.10),
    "futebol_arte": dict(
        pt="Futebol-arte (jogo bonito)", en="Samba flair",
        desc="Give the ball to the artists and let them dribble: one-against-one, tricks, shots from anywhere. "
             "Favours dribblers with agility, balance and flair; tacklers and strong but clumsy players are "
             "penalised. Open games: many chances both ways.",
        attack={"flair": .40, "finish": .35, "speed": .25},
        defence={"block": .50, "gk": .30, "back_pace": .20},
        tempo=1.04, allow=1.06, line=0.3, press=0.15, build=0.5, runs=0.4, poss=0.4, poss_gain=0.20, drain=1.00,
        dribble=1.0),
    "bola_parada": dict(
        pt="Bola parada", en="Set pieces",
        desc="Compact, safe, and every corner and free kick is a chance: rehearsed routines for tall defenders "
             "and a striker who heads. Favours dead-ball specialists, headers and strength; nimble, small "
             "players are penalised. Few chances in open play.",
        attack={"air_set": .35, "delivery": .30, "power": .15, "finish": .20},
        defence={"block": .55, "gk": .25, "air_def": .20},
        tempo=0.84, allow=0.86, line=-0.4, press=0.1, build=0.1, runs=0.3, poss=-0.3, poss_gain=0.0, drain=0.95,
        cross=0.6, corners=1.5),
    "relacionismo": dict(
        pt="Relacionismo (Dinizismo)", en="Relationism (Diniz)",
        desc="Fernando Diniz's positionless football: everyone gathers near the ball, short passes and one-twos "
             "in tight spaces, the keeper builds play from the back, positions are swapped freely and the "
             "ball is never kicked long. Favours technical, composed, agile players who can escape pressure, "
             "and players out of their usual position lose much less. Penalises long-ball players, target men "
             "and a keeper who is poor with his feet. Risky: a good press wins the ball near our goal, and the "
             "far side is left open to switches and counters.",
        attack={"build": .35, "create": .35, "flair": .15, "finish": .15},
        defence={"build": .30, "press": .25, "block": .25, "gk": .20},
        tempo=0.97, allow=1.03, line=0.7, press=0.6, build=1.0, runs=0.1, poss=0.9, poss_gain=0.22, drain=1.05,
        fluid=0.5),
}
BRASFOOT_ANALOGUES = {"jogo equilibrado": "equilibrado", "ataque total": "ataque_total",
                      "contra-ataque": "contra_ataque"}


ATTRS = ("pace", "shooting", "passing", "technique", "defending", "physical", "stamina", "aerial", "goalkeeping")
EXTRA = ("delivery", "air", "flair")      # crossing/curve, heading/jumping/strength, dribbling/agility/balance
# what team_metrics reads of the players of each line, in the order of its sums
_READ = {"GK": ("goalkeeping",),
         "DF": ("passing", "aerial", "defending", "pace", "delivery", "air"),
         "MF": ("passing", "technique", "shooting", "pace", "physical", "stamina", "defending", "delivery", "air", "flair"),
         "FW": ("technique", "shooting", "pace", "aerial", "physical", "stamina", "delivery", "air", "flair")}


def flair_skill(p) -> float:
    sub = ((getattr(p, "ea", None) or {}).get("sub")) or {}
    if not sub:
        return p.attrs.get("technique", 50.0)
    return .45 * sub.get("skill_dribbling", 50) + .30 * sub.get("movement_agility", 50) + .25 * sub.get("movement_balance", 50)


def team_metrics(on: list, slots: dict, condition: dict, style: str = None, familiarity: float = 0.8,
                 team_morale: float = 50.0, boost: float = 1.0, memo: dict | None = None, mind=None) -> dict:
    """on: [(player, role)], role a FIFA position or a line; condition: player id -> in-match condition factor.

    Line averages of attributes, times position fit, condition and (with a style) how well each player's profile
    suits the style (fm/stylefit.py, weighted by familiarity); a line short of players is scaled by
    sqrt(players present / players the formation puts there). memo: keeps what does not depend on the condition,
    for the next call on the same match (engine.Match.run). mind(p, slot): his form on the day, his head and his role
    (engine.Side.day), 1 for a player at his usual level.
    """
    from .positions import LINE, fit as pos_fit
    from .stylefit import bonus
    phi = 0.4 + 0.6 * familiarity
    fluid = phi * STYLES[style].get("fluid", 0.0) if style else 0.0
    from .matchmodel import aerial_skill, delivery_skill
    own = {"delivery": delivery_skill, "air": aerial_skill, "flair": flair_skill}
    if memo is None:
        memo = {}
    # (written out line by line: with the changes of Freestyle this runs dozens of times a match)
    g0 = d0 = d1 = d2 = d3 = d4 = d5 = 0.0
    m0 = m1 = m2 = m3 = m4 = m5 = m6 = m7 = m8 = m9 = 0.0
    f0 = f1 = f2 = f3 = f4 = f5 = f6 = f7 = f8 = 0.0
    skill = dict.fromkeys(("GK", "DF", "MF", "FW"), 0.0)
    count = dict.fromkeys(("GK", "DF", "MF", "FW"), 0)
    for p, slot in on:
        role = LINE[slot]
        known = memo.get((p.id, slot))
        if known is None:
            pf = pos_fit(p, slot)
            if fluid and slot != "GK" and p.position != "GK":
                pf = 1.0 - (1.0 - pf) * (1.0 - fluid)
            known = memo[p.id, slot] = (
                pf, skill_factor(p.energy),                            # fm/energy.py
                sharp_factor(sharp_of(p)),                             # fm/sharpness.py
                morale_factor(getattr(p, "morale", 50.0), team_morale),    # fm/morale.py
                (1.0 + phi * bonus(p, style) / 100.0 if style else 1.0) * (mind(p, slot) if mind else 1.0),
                [own[k](p) if k in own else p.attrs.get(k, 40.0) for k in _READ[role]])
        pf, en, sh, mo, suits, values = known
        f = pf * condition.get(p.id, 1.0) * en * sh * mo * boost * suits   # boost: the underdog of a rivalry
        if role == "MF":
            a, b, c, d, e, g, h, i, j, k = values
            m0 += a * f; m1 += b * f; m2 += c * f; m3 += d * f; m4 += e * f
            m5 += g * f; m6 += h * f; m7 += i * f; m8 += j * f; m9 += k * f
        elif role == "DF":
            a, b, c, d, e, g = values
            d0 += a * f; d1 += b * f; d2 += c * f; d3 += d * f; d4 += e * f; d5 += g * f
        elif role == "FW":
            a, b, c, d, e, g, h, i, j = values
            f0 += a * f; f1 += b * f; f2 += c * f; f3 += d * f; f4 += e * f
            f5 += g * f; f6 += h * f; f7 += i * f; f8 += j * f
        else:
            g0 += values[0] * f
        skill[role] += p.rating * f
        count[role] += 1
    scale = {}
    for r in count:
        n = count[r]
        scale[r] = (min(1.0, n / max(1, slots.get(r, 1))) ** 0.5) / n if n else 0.0

    def sk(role):
        return skill[role] * scale[role] if count[role] else (25.0 if role == "GK" else 20.0)

    def line(role, sums):                    # a line's averages; 20 for a line with nobody in it
        k = scale[role]
        return [x * k for x in sums] if count[role] else [20.0] * len(sums)

    d_pass, d_aerial, d_def, d_pace, d_del, d_air = line("DF", (d0, d1, d2, d3, d4, d5))
    m_pass, m_tech, m_shoot, m_pace, m_phys, m_stam, m_def, m_del, m_air, m_flair = \
        line("MF", (m0, m1, m2, m3, m4, m5, m6, m7, m8, m9))
    f_tech, f_shoot, f_pace, f_aerial, f_phys, f_stam, f_del, f_air, f_flair = line("FW", (f0, f1, f2, f3, f4, f5, f6, f7, f8))
    m = {
        "build": .6 * m_pass + .2 * d_pass + .2 * m_tech,
        "create": .5 * m_tech + .3 * m_pass + .2 * f_tech,
        "finish": .7 * f_shoot + .3 * m_shoot,
        "speed": .6 * f_pace + .4 * m_pace,
        "aerial": .6 * f_aerial + .4 * d_aerial,
        "power": .5 * f_phys + .5 * m_phys,
        "press": .5 * m_stam + .3 * f_stam + .2 * m_phys,
        "block": .6 * d_def + .4 * m_def,
        "back_pace": d_pace,
        "gk": g0 * scale["GK"] if count["GK"] else 25.0,
        "delivery": .45 * m_del + .35 * d_del + .20 * f_del,
        "air_att": .75 * f_air + .25 * m_air,
        "air_set": .45 * f_air + .40 * d_air + .15 * m_air,
        "air_def": .80 * d_air + .20 * m_air,
        "flair": .50 * f_flair + .50 * m_flair,
    }
    # fast and precise: pace and accuracy must come together (geometric mean)
    m["precision"] = math.sqrt(max(1.0, m["speed"]) * max(1.0, .5 * m_pass + .5 * f_shoot))
    # generic composites (overall quality, as in a classic engine)
    m["gen_attack"] = .50 * sk("FW") + .35 * sk("MF") + .15 * sk("DF")
    m["gen_defence"] = .50 * sk("DF") + .30 * sk("MF") + .20 * sk("GK")
    return m


POSS_SPREAD = 0.25   # possession stays within 50% ± 25 points
POSS_SLOPE = 0.20    # share per unit of style/build-up difference near an even game (logistic: 0.25)


def params_of(style) -> dict:
    """A style's numbers: by its name, or already the numbers (a style with the tactics board's changes)."""
    return STYLES[style] if isinstance(style, str) else style


def possession(ma: dict, mb: dict, sa, sb, fa: float, fb: float) -> float:
    """Share of possession of side A."""
    ta = params_of(sa)["poss"] * (0.4 + 0.6 * fa)
    tb = params_of(sb)["poss"] * (0.4 + 0.6 * fb)
    z = 1.1 * (ta - tb) + 0.05 * (ma["build"] - mb["build"])
    # a bounded, slightly flatter version of the original logistic: real teams almost never
    # fall below about 25% of the ball, even against far stronger sides
    return 0.5 + POSS_SPREAD * math.tanh(POSS_SLOPE * z / POSS_SPREAD)


# Real results flatten out for big mismatches (docs/RATINGS.md, "Big gaps"): the favourite's scoring grows
# ever more slowly and the underdog keeps scoring about 0.8 a game. Slope K near an even match, then saturating;
# the underdog side (negative gap) saturates sooner.
SAT_POS = 16.0
SAT_NEG = 3.0


def saturate(x: float) -> float:
    s = SAT_POS if x >= 0 else SAT_NEG
    return s * math.tanh(x / s)


def expected_goals(ma: dict, mb: dict, sa, sb, fa: float, fb: float, poss_a: float,
                   home: float = 1.0) -> float:
    """Expected goals of side A over 90 minutes against side B (both with given styles and familiarity)."""
    A, B = params_of(sa), params_of(sb)
    phi_a, phi_b = 0.4 + 0.6 * fa, 0.4 + 0.6 * fb
    att = .5 * ma["gen_attack"] + .5 * sum(w * ma[k] for k, w in A["attack"].items())
    dfn = .5 * mb["gen_defence"] + .5 * sum(w * mb[k] for k, w in B["defence"].items())
    log_xg = math.log(BASE_XG) + K * saturate(att - dfn)
    log_xg += phi_a * math.log(A["tempo"]) + phi_b * math.log(B["allow"])
    # space behind a high line (or none behind a low block), scaled by how much A's attack lives on runs
    gap = ma["speed"] - mb["back_pace"]
    log_xg += phi_a * A["runs"] * phi_b * B["line"] * (0.16 + 0.012 * gap)
    # pressing against build-up: B's press costs A chances when A builds through midfield...
    duel = ma["build"] - mb["press"]
    log_xg += phi_b * B["press"] * phi_a * A["build"] * max(-0.40, min(0.15, -0.20 + 0.012 * duel))
    # ...and A's press wins the ball high against a build-up side, which creates chances for A
    duel_own = ma["press"] - mb["build"]
    log_xg += phi_a * A["press"] * phi_b * B["build"] * max(-0.05, min(0.30, 0.12 + 0.012 * duel_own))
    # balls into the box: delivery and heading against B's aerial defence
    if A.get("cross"):
        duel = 0.012 * (max(ma["air_att"], ma["air_set"] if A["attack"].get("air_set") else 0) - mb["air_def"]) \
            + 0.008 * (ma["delivery"] - mb["block"])
        log_xg += phi_a * A["cross"] * max(-0.25, min(0.25, duel))
    # one against one: A's dribblers against B's defending
    if A.get("dribble"):
        log_xg += phi_a * A["dribble"] * max(-0.15, min(0.15, 0.010 * (ma["flair"] - mb["block"])))
    # possession turned into chances
    log_xg += A["poss_gain"] * math.log(poss_a / 0.5)
    if A.get("edge"):                              # what the tactics board looks for (fm/tactics.py)
        from .tactics import edge
        log_xg += phi_a * edge(A, ma, mb)
    return math.exp(log_xg) * home


def fatigue_per_minute(style: str, stamina: float) -> float:
    """Loss of in-match condition per minute for a player with this stamina under this style."""
    return 0.0012 * params_of(style)["drain"] * max(0.15, 1.3 - stamina / 100.0)
