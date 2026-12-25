"""The manager's inbox, in the manner of Brasfoot's messages and EA FC's career inbox.

Every message has a date, a sender, a category, a subject and a text, and is unread until opened. Some ask for a
decision (an "action"): a bid or a loan offer for one of your players, a club's option to buy, a job offer, a vacancy
at a club you said you would like to manage. Those stay open while the thing they are about exists (the offer can
still be answered, the job is still vacant); advancing the calendar stops on the day a new one arrives
(fm/web/server.py, run_days).

Messages come from two places:
  * note(g, cat, text): the events the game already reports in the news (board warnings, call-ups, contracts, the
    academy, scouts, sponsors, titles, moved fixtures...), written once for both;
  * daily(g), after each day: what is easier to see by comparing with yesterday: your players' injuries,
    recoveries and suspensions, new offers in the transfer inbox, and the contracts that end this season (1 July
    and 1 December).
"""
from __future__ import annotations

from datetime import date

KEEP = 400                      # messages kept (the oldest read ones go first)

SENDER = {"squad": "Assistant manager", "medical": "Head physio", "transfers": "Director of football",
          "jobs": "Your agent", "board": "Board of directors", "finance": "Finance department",
          "scouting": "Chief scout", "academy": "Academy director", "competitions": "Competitions",
          "international": "Assistant manager", "club": "Club secretary", "history": "Club historian"}
ACTION_KINDS = ("bid", "loan", "option", "job_offer", "vacancy", "nat_offer", "nat_squad", "room", "deadline")


def box(g) -> list:
    m = getattr(g, "messages", None)
    if m is None:
        m = g.messages = []
    return m


def _state(g) -> dict:
    s = getattr(g, "msg_state", None)
    if s is None:
        s = g.msg_state = {"seq": 0, "injured": None, "suspended": None, "offers": None, "club": None}
    return s


def post(g, cat: str, subject: str, text: str = "", action: dict | None = None, sender: str | None = None,
         day: str | None = None) -> dict:
    s = _state(g)
    s["seq"] += 1
    msg = {"id": s["seq"], "date": day or g.date.isoformat(), "cat": cat, "subject": subject, "text": text,
           "sender": sender or SENDER.get(cat, "Club secretary"), "read": False, "action": action}
    m = box(g)
    m.append(msg)
    if len(m) > KEEP:
        drop = next((x for x in m if x["read"] and not is_open(g, x)), m[0])
        m.remove(drop)
    return msg


def note(g, cat: str, text: str, subject: str | None = None, news: bool = True, action: dict | None = None,
         sender: str | None = None):
    """An event for the news (dated, as before) and the inbox at once."""
    if news:
        g.news.append(f"{g.date}: {text}")
    return post(g, cat, subject or _subject(text), text, action, sender)


def _subject(text: str) -> str:
    s = text.split(":")[0] if 0 < text.find(":") < 60 else text
    return s if len(s) <= 70 else s[:67].rsplit(" ", 1)[0] + "…"


# ------------------------------------------------------------------------------------------------ open actions
def is_open(g, msg) -> bool:
    a = msg.get("action")
    if not a:
        return False
    k, ref = a["kind"], a.get("ref")
    if k in ("bid", "loan", "option"):
        return any(o["id"] == ref for o in getattr(g, "inbox", []))
    if k == "room":                       # a player waits for the manager's word (fm/room.py)
        from . import room
        return bool(g.user) and room.is_open(g, ref)
    if k == "deadline":                   # the last day of the transfer window (fm/deadline.py)
        from . import deadline
        return g.date.isoformat() == ref and deadline.pending(g)
    if k in ("nat_offer", "nat_squad"):
        from . import natjob
        if k == "nat_offer":
            return any(o["team"] == ref for o in natjob.state(g)["offers"])
        return natjob.squad_open(g, ref)
    from . import jobs
    j = jobs.market(g)
    if k == "job_offer":
        return any(o["club"] == ref for o in j["offers"])
    if k == "vacancy":
        v = j["vacancies"].get(ref)
        return bool(v) and ref != g.user and not v.get("rejected") and not any(o["club"] == ref for o in j["offers"]) \
            and not any(a2["club"] == ref for a2 in j["applications"])
    return False


def mark(g) -> int:
    """The last message so far: what arrives after it is new (see first_new_action)."""
    return _state(g)["seq"]


def first_new_action(g, since: int):
    """The first message after `since` that still asks for a decision, or None."""
    for x in box(g):
        if x["id"] > since and x.get("action") and is_open(g, x):
            return x
    return None


def unread(g) -> int:
    return sum(1 for x in box(g) if not x["read"])


def open_actions(g) -> int:
    return sum(1 for x in box(g) if x.get("action") and is_open(g, x))


# ------------------------------------------------------------------------------------------------ the day's checks
def _injury_advice(days: int) -> str:
    if days <= 6:
        return " Nothing serious: he should be back within the week."
    if days <= 27:
        return ""
    if days <= 99:
        return " A long spell out: you may want to look at cover for his position."
    return " A very serious injury, I'm afraid: his season may be over."


def daily(g):
    """After each day: what changed for the user's players and in the transfer inbox."""
    from . import history
    history.daily(g)                 # the living history: a former club ahead, an anniversary (fm/history.py)
    s = _state(g)
    if not g.user:
        s["injured"] = s["suspended"] = None
        s["club"] = None
        return
    squad = g.w.squad(g.user)
    inj = {p.id: p.injured_days for p in squad if p.injured_days}
    sus = {f"{p.id}|{cid}": n for p in squad for cid, n in p._bans().items() if n}   # per competition
    offers = {o["id"] for o in getattr(g, "inbox", [])}
    if s.get("suspended") and any("|" not in k for k in s["suspended"]):
        s["suspended"] = sus                            # a save from before per-competition suspensions
    if s["club"] != g.user or s["injured"] is None:     # a new club (or an older save): start from today
        s.update(club=g.user, injured=inj, suspended=sus, offers=sorted(offers))
        sync_offers(g)
        return
    P = g.w.players
    from . import intl
    for pid, days in inj.items():
        if pid not in s["injured"]:
            p = P[pid]
            where = " on international duty" if intl.on_duty(g, pid, g.date) else ""
            from .injuries import ensure
            what = ensure(p) or "an injury"
            post(g, "medical", f"Injury: {p.name}",
                 f"{p.name} ({p.position}) has suffered {what}{where}. The scans are in: he will be out for about "
                 f"{_days(days)}.{_injury_advice(days)}")
    for pid in s["injured"]:
        p = P.get(pid)
        if p and p.club_id == g.user and pid not in inj and not p.retired:
            was, length = (s.get("kinds") or {}).get(pid) or ("", 0)
            post(g, "medical", f"{p.name} is fit again", f"{p.name} has recovered{' from ' + was if was else ''} and is "
                 f"available for selection.{' He will need a few matches to get his sharpness back.' if length >= 21 else ''}")
    for key, n in sus.items():
        if key not in s["suspended"] or n > s["suspended"][key]:
            pid, cid = key.split("|", 1)
            p = P[pid]
            where = "" if cid == "*" else f" in the {getattr(g.comps.get(cid), 'name', None) or cid}"
            post(g, "squad", f"Suspension: {p.name}",
                 f"{p.name} is suspended for the next {n} match{'es' if n > 1 else ''}{where}."
                 + (" He can still play in the other competitions." if where else ""))
    sync_offers(g)
    s.update(injured=inj, suspended=sus, offers=sorted(offers),
             kinds={pid: [getattr(P[pid], "injury_kind", ""), max(d, ((s.get("kinds") or {}).get(pid) or ("", 0))[1])]
                    for pid, d in inj.items()})
    if (g.date.month, g.date.day) in ((7, 1), (12, 1)):
        _contracts(g, squad)


def sync_offers(g):
    """Every offer in the transfer inbox (bids, loan requests, options to buy) has its message: those that came in
    today, those waiting from before the inbox existed, and those that answer a listing at once."""
    have = {x["action"]["ref"] for x in box(g) if x.get("action") and x["action"]["kind"] in ("bid", "loan", "option")}
    for o in getattr(g, "inbox", []):
        if o["id"] not in have:
            _offer_message(g, o)


def talks_reply(g, d: dict, start: int, read: bool = True):
    """The answer to an offer you made in talks (a fee, a loan, contract terms): the club's or the player's reply,
    from the rounds the talks gained since `start`. It comes back at once on the player's page, so the message is
    filed as read; the inbox keeps the record."""
    if not isinstance(d, dict) or "rounds" not in d:
        return None
    new = d["rounds"][start:]
    said = [r["text"] for r in new if r["who"] != "you"]
    if not said:
        return None
    p = g.w.players[d["pid"]]
    club = g.w.clubs.get(d.get("club"))
    mine = " ".join(r["text"] for r in new if r["who"] == "you")
    by_club = any(r["who"] == "club" for r in new)
    what = {"buy": "your bid for", "loan": "your loan offer for", "renew": "your new contract for",
            "free": "your offer to", "pre": "your offer to"}.get(d["kind"], "your offer for")
    if by_club and club:
        sender, subject = club.name, f"{club.name} answer {what} {p.name}"
    else:
        sender, subject = p.name, f"{p.name} answers your contract offer"
    if d.get("stage") == "done":
        subject = f"Agreed: {p.name}"
    elif d.get("stage") == "off":
        subject = f"Talks off: {p.name}" if "broken down" in " ".join(said) else f"No deal: {p.name}"
    msg = post(g, "transfers", subject, (mine + "\n\n" if mine else "") + "\n".join(said),
               {"kind": "talks", "pid": p.id}, sender=sender)
    msg["read"] = read
    return msg


def counter_reply(g, o: dict, text: str):
    """A club's answer when you ask for more than they bid (transfers.answer)."""
    club = g.w.clubs.get(o.get("club"))
    p = g.w.players.get(o["pid"])
    if not club or not p:
        return None
    msg = post(g, "transfers", f"{club.name} answer your demand for {p.name}", text,
               {"kind": o["kind"], "ref": o["id"], "pid": p.id}, sender=club.name)
    msg["read"] = True
    return msg


def _days(n: int) -> str:
    return f"{n} day{'s' if n != 1 else ''}" if n < 14 else f"{round(n / 7)} weeks"


def _offer_message(g, o):
    from .transfers import eur
    p = g.w.players.get(o["pid"])
    club = g.w.clubs.get(o.get("club"))
    if not p or not club:
        return
    a = {"kind": o["kind"], "ref": o["id"], "pid": p.id}
    if o["kind"] == "bid":
        post(g, "transfers", f"{club.name} bid {eur(o['fee'])} for {p.name}",
             f"{club.name} offer {eur(o['fee'])} for {p.name} ({p.position}, {p.age}, {round(p.rating)}). "
             f"The offer stands until {_d(o['expires'])}: accept, turn it down or ask for more.", a, sender=club.name,
             day=o.get("date"))
    elif o["kind"] == "loan":
        extra = (f" with an {'obligation' if o.get('obligation') else 'option'} to buy for {eur(o['option'])}"
                 if o.get("option") else "")
        post(g, "transfers", f"{club.name} ask to borrow {p.name}",
             f"{club.name} would take {p.name} on loan until {_d(o['until'])}, paying {round(o['share'] * 100)}% of "
             f"his wages{extra}. The offer stands until {_d(o['expires'])}.", a, sender=club.name, day=o.get("date"))
    elif o["kind"] == "option":
        post(g, "transfers", f"Option to buy {p.name}",
             f"{p.name}'s loan ends on {_d(o['expires'])}. You may make the move permanent for {eur(o['fee'])} "
             f"before then; otherwise he returns to {club.name}.", a, day=o.get("date"))


def _d(iso: str) -> str:
    return date.fromisoformat(iso).strftime("%-d %b %Y")


def _contracts(g, squad):
    from .transfers import lent_out
    ending = [p for p in squad if not p.loan and getattr(p, "contract_until", None) and p.contract_until <= g.year]
    ending += [p for p in lent_out(g) if getattr(p, "contract_until", None) and p.contract_until <= g.year]
    if not ending:
        return
    ending.sort(key=lambda p: -p.rating)
    names = ", ".join(f"{p.name} ({round(p.rating)}{', on loan' if p.loan else ''})" for p in ending)
    post(g, "transfers", f"{len(ending)} contract{'s end' if len(ending) > 1 else ' ends'} this season",
         f"These contracts run out on 30 December: {names}. Offer new terms in Transfers › Contracts & list, "
         f"or let them go as free agents.")


# ------------------------------------------------------------------------------------------------ the page
def message_json(g, x) -> dict:
    d = dict(x)
    d["open"] = is_open(g, x)
    a = x.get("action")
    if a and d["open"]:
        if a["kind"] in ("bid", "loan", "option"):
            o = next(o for o in g.inbox if o["id"] == a["ref"])
            d["offer"] = {k: o.get(k) for k in ("kind", "fee", "share", "max_share", "until", "option", "obligation",
                                                 "round", "expires", "extras")}
            if o.get("extras"):
                from . import clauses
                d["offer"]["extras_text"] = clauses.text_of(g, o["extras"])
        if a["kind"] == "room":
            from . import room
            d["choices"] = room.choices(g, a["ref"])
        if a["kind"] in ("job_offer", "vacancy"):
            from .web.live import club_brief
            d["club"] = club_brief(g, a["ref"])
    return d


def inbox_json(g, limit: int = 200) -> dict:
    m = sorted(box(g), key=lambda x: (x["date"], x["id"]), reverse=True)[:limit]
    return {"messages": [message_json(g, x) for x in m], "unread": unread(g), "open": open_actions(g)}


def read(g, ids=None, all_: bool = False):
    want = set(ids or [])
    for x in box(g):
        if all_ or x["id"] in want:
            x["read"] = True
