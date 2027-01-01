"""What a match day brings besides the two sides: how big the match is, the players' form, the weather and the pitch,
the video referee, and for the user's club its chemistry and captain. Called by season.start_match and finish_match."""
from __future__ import annotations

from datetime import timedelta

from . import chemistry, structure, weather
from .competition import KnockoutStage

# competitions with a video referee: the first divisions that use one (2026), the big second ones, the national cups
# and state finals of Brazil's bigger states, and everything the confederations and FIFA run
VAR_COUNTRIES = {"Brazil", "Argentina", "Uruguay", "Paraguay", "Chile", "Colombia", "Ecuador", "Peru", "Bolivia", "Venezuela", "Mexico",
                 "United States", "England", "Scotland", "Spain", "Portugal", "France", "Italy", "Germany", "Netherlands",
                 "Belgium", "Switzerland", "Austria", "Poland", "Czech Republic", "Croatia", "Serbia", "Romania", "Hungary",
                 "Greece", "Turkey", "Türkiye", "Cyprus", "Denmark", "Norway", "Ukraine", "Israel", "Saudi Arabia", "United Arab Emirates",
                 "Qatar", "Morocco", "Egypt", "Tunisia", "Japan", "South Korea", "China", "Australia", "Bulgaria", "Slovenia", "Slovakia"}
VAR_SECOND = {"BRA-B", "ITA-2", "ESP-2", "GER-2", "FRA-2", "TUR-2"}


def has_var(g, comp, f=None) -> bool:
    if comp is None or not getattr(comp, "id", ""):
        return False
    from . import freestyle
    rules = freestyle.rules_for(g, comp, f) if f is not None else freestyle.career_rules(g)
    if rules and rules["calls"] in ("var", "none"):        # the rules of Experimental mode say so (fm/matchrules.py)
        return rules["calls"] == "var"
    cid = str(comp.id)
    if cid in structure.CONTINENTAL or cid in VAR_SECOND:
        return True
    info = g.w.comps.get(cid)
    country = (getattr(info, "country", "") or getattr(comp, "country", "") or "") if info or comp else ""
    if getattr(comp, "kind", "") == "extra":
        return False
    parts = cid.split("-")
    if cid.startswith("BRA-") and len(parts) == 3:                 # state championships: the first divisions' knockouts
        if not cid.endswith("-1") or f is None or parts[1] not in ("SP", "RJ", "MG", "RS", "PR", "SC", "BA", "PE", "CE", "GO"):
            return False
        return isinstance(comp.stage_for(f), KnockoutStage)
    if country not in VAR_COUNTRIES:
        return False
    if cid.endswith("-1") or cid in ("BRA-A",):
        return True
    if getattr(comp, "kind", "") in ("cup", "supercup") and f is not None:      # the cups from the last sixteen on
        st = comp.stage_for(f)
        left = 2 ** (getattr(st, "n_rounds", 9) - f.round) if isinstance(st, KnockoutStage) else 99
        return left <= 16
    return False


def bigness(g, comp, f) -> float:
    """0 an ordinary match ... 1 a final."""
    if comp is None:
        return 0.0
    x = 0.0
    st = comp.stage_for(f)
    if isinstance(st, KnockoutStage):
        left = 2 ** (getattr(st, "n_rounds", 9) - f.round)
        x = 1.0 if left <= 2 else .7 if left <= 4 else .45 if left <= 8 else .2
    if comp.id in structure.CONTINENTAL:
        x = max(x, .3)
    try:
        from . import rivalry
        x = max(x, .09 * rivalry.rating(g.w, f.home, f.away))
    except Exception:
        pass
    return min(1.0, x)


def prepare(g, comp, f, m):
    m.set_minds(bigness(g, comp, f))
    m.var = has_var(g, comp, f)
    info = weather.of_match(g, comp, f, g.date)
    if info:
        m.weather = info
        m.set_env(weather.effects(info, info["pitch"], info["turf"]))
    if g.user in (f.home, f.away) and g.user in g.w.clubs:
        i = 0 if f.home == g.user else 1
        try:
            from . import camp, staff
            m.set_lift(i, chemistry.lift(g, m.sides[i].lineup.starters) * camp.match_lift(g) * (1 + .003 * staff.edge(g, "setpieces")))
        except Exception:
            import traceback
            traceback.print_exc()


def after(g, comp, f, m, res):
    info = getattr(m, "weather", None)
    if info and info.get("ground") in g.w.clubs:
        weather.after_match(g, g.w.clubs[info["ground"]], info)
    if g.user in (f.home, f.away) and g.user in g.w.clubs:
        i = 0 if f.home == g.user else 1
        if comp is not None:
            chemistry.after_match(g, m.sides[i].lineup.starters)
        from . import room
        room.after_match(g, comp, f, m, res, i)
        if comp is not None:
            from . import life
            life.after_match(g, comp, f, m, res, i)
    if info:
        f.stats["weather"] = [info["kind"], info["temp"], info["pitch"], info["turf"]]
    if m.reviews != [0, 0]:
        f.stats["reviews"] = list(m.reviews)
    # a break of matches without football keeps the store small: pitches fully recovered are forgotten
    if len(weather.pitches(g)) > 3000:
        old = g.date - timedelta(days=60)
        g.pitches = {k: v for k, v in g.pitches.items() if v[1] >= old}
