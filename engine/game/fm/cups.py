"""National cups: every country with real leagues in the world has its cup(s), as their current rulebooks have them.

Each cup lists its rounds in order, as the federation runs them (2026-27 editions for the cups of August-May
seasons, 2026 for the calendar-year ones; read in December 2026 from the editions' pages and the federations'
announcements). A round says:
  when     the real date of its (first) match (month-day); when2 the second leg's
  legs     1 or 2
  et       a tie level after 90 minutes (two legs: on aggregate after the second) goes to extra time, then
           penalties; without it, straight to penalties. Away goals count nowhere; there are no replays.
  host     who plays at home: "draw" (as drawn), "lower" (the club of the lower division), "lower2" (a club two
           divisions or more below its opponent), "amateur" (a club of the third division or below against a
           professional one), "higher" (the better seed; in two legs, the second leg), "weaker" (the worse seed)
  draw     "open" (anyone against anyone), "pots" (the higher-placed clubs drawn against the lower ones),
           "seeded" (best against worst: a fixed seeded bracket)
  neutral  played at a neutral ground (semi-finals at Wembley or Hampden, finals)
  enter    the clubs entering at this round: a league id ("ENG-1": its clubs this season), with a slice of its
           clubs ordered by last season's table ("ITA-1[:8]", newly promoted clubs last), or a group:
           "/CONT" (in a continental cup this season), "/NOCONT", "/HOLDER" (last season's winner of this cup),
           "/PROMOTED" (promoted this season, best first), "/SUPERCOPA" (Spain: last season's Copa finalists, then
           the Liga table, four clubs). Later rounds pick their clubs first, so an earlier round's plain league id means "the rest".
Reserve sides never play the national cups.

The world has the countries' top divisions only (two to five of them), not the amateur clubs that fill the early
rounds: a cup starts at the first round where clubs of the world enter, a round with no match left (fewer clubs
than the real cup has there) is skipped, and the best-placed clubs of a round get byes where the field is short
(competition.normalise_cup). Where the real cup takes a few clubs of a lower division the world does not have,
the next clubs down stand in.

Not here: the one-match super cups (champions against cup winners; Spain's four-club Supercopa is here), Mexico (the Copa MX has not been
played since 2020) and Peru (no national cup since the 2021 Copa Bicentenario); the countries present only with
a few top clubs ("pools") have no cup either.

Dates: the real season (August-May in Europe, the calendar year elsewhere) is mapped onto the game's calendar year
(February to early December), keeping the order and spacing of the rounds; cup rounds are played midweek
(Thursday, else Wednesday or Tuesday), finals at the weekend.
"""
from __future__ import annotations

import random
import re
from datetime import date, timedelta
from typing import Optional

from .spacing import MIN_GAP
from .competition import (CupCompetition, CupStage, RoundRobinStage, RussianCup, ShootoutGroups, chunk_groups,
                          cup_plan, normalise_cup)


def R(name, when, legs=1, when2=None, **kw) -> dict:
    return dict(name=name, when=when, legs=legs, when2=when2, **kw)


EU, CAL = ((7, 10), (6, 15)), ((1, 10), (12, 20))      # real seasons: Europe's (July-June), the calendar year
GAME_SPAN = ((2, 1), (12, 5))                           # where the game puts them

CUPS = {
    # ---------------------------------------------------------------- England
    # FA Cup 2026-27: League One and Two enter the first round proper (with the 32 qualifiers: here the National
    # League and eight clubs of its North and South divisions), the Premier League and Championship the third. Open draw, the first club drawn at home. Since
    # 2025-26 no replays: extra time, then penalties. Semi-finals and final at Wembley. Winner: Europa League.
    "ENG-FAC": dict(name="FA Cup", country="England", season=EU, et=True, host="draw", draw="open",
                    cont=("EUROPA", "ENG-1"), rounds=[
        R("First round", "11-07", enter=["ENG-3", "ENG-4", "ENG-5", "ENG-6[:8]"]),
        R("Second round", "12-05"),
        R("Third round", "01-09", enter=["ENG-1", "ENG-2"]),
        R("Fourth round", "02-13"),
        R("Fifth round", "03-06"),
        R("Quarter-finals", "04-03"),
        R("Semi-finals", "04-24", neutral=True),
        R("Final", "05-22", neutral=True)]),
    # EFL Cup 2026-27: a preliminary round of four League Two clubs (nine Premier League clubs in Europe); the
    # first round in northern and southern sections; the Premier League clubs not in Europe enter the second
    # round, those in Europe the third. Rounds one to five go straight to penalties; two-legged semi-finals and
    # the Wembley final have extra time. Winner: Conference League.
    "ENG-EFL": dict(name="EFL Cup", country="England", season=EU, et=False, host="draw", draw="open",
                    cont=("CONFERENCE", "ENG-1"), rounds=[
        R("Preliminary round", "08-01", enter=["ENG-4"]),
        R("First round", "08-08", enter=["ENG-2", "ENG-3", "ENG-4[:20]"]),
        R("Second round", "08-26", enter=["ENG-1"]),
        R("Third round", "09-16", enter=["ENG-1/CONT"]),
        R("Fourth round", "10-28"),
        R("Quarter-finals", "12-16"),
        R("Semi-finals", "01-12", legs=2, when2="02-02", et=True),
        R("Final", "03-21", et=True, neutral=True)]),
    # ---------------------------------------------------------------- Spain
    # Copa del Rey 2026-27: one-match rounds at the ground of the club of the lower division (first round to
    # quarter-finals); the first two rounds pair lower clubs with LaLiga ones, the round of 32 and 16 the four
    # Supercopa clubs with the lowest divisions; the Supercopa clubs enter in the round of 32. Extra time and
    # penalties. Two-legged semi-finals, final at La Cartuja (Seville). Reserve sides do not play. Winner: Europa
    # League.
    "ESP-CDR": dict(name="Copa del Rey", country="Spain", season=EU, et=True, host="lower", draw="pots",
                    cont=("EUROPA", "ESP-1"), rounds=[
        R("First round", "10-28", enter=["ESP-1", "ESP-2", "ESP-3"]),
        R("Second round", "12-02"),
        R("Round of 32", "12-16", enter=["ESP-1/SUPERCOPA"]),
        R("Round of 16", "01-06"),
        R("Quarter-finals", "01-20", draw="open"),
        R("Semi-finals", "02-10", legs=2, when2="03-03", host="draw", draw="open"),
        R("Final", "04-24", neutral=True, draw="open")]),
    # Supercopa de España (2026 edition, Jeddah, 7-8 and 11 January): the Liga champion and runner-up and the Copa
    # del Rey finalists of last season; a club in both, or a missing cup, is replaced by the next club of the Liga
    # table. Semi-finals Liga champion v Copa runner-up and Copa winner v Liga runner-up (1 v 4, 2 v 3 when places
    # pass down the table), one match at a neutral ground, extra time, penalties; same for the final.
    "ESP-SUP": dict(name="Supercopa de España", country="Spain", season=EU, et=True, host="draw", draw="fixed",
                    rounds=[
        R("Semi-finals", "01-07", enter=["ESP-1/SUPERCOPA"], neutral=True),
        R("Final", "01-11", neutral=True)]),
    # ---------------------------------------------------------------- Germany
    # DFB-Pokal 2026-27: 64 clubs in the first round (the Bundesliga, the 2. Bundesliga, the 3. Liga's top four and
    # 24 regional cup winners: here the rest of the 3. Liga), drawn from an amateur pot (with the 2. Bundesliga's
    # last four) against a professional one, the amateurs at home. Later rounds an open draw, a club of the third
    # division or below at home against a professional one. One match, extra time, penalties. Final in Berlin.
    # Winner: Europa League.
    "GER-POK": dict(name="DFB-Pokal", country="Germany", season=EU, et=True, host="amateur", draw="open",
                    cont=("EUROPA", "GER-1"), rounds=[
        R("First round", "08-22", enter=["GER-1", "GER-2", "GER-3"], draw="pots", host="lower"),
        R("Second round", "10-28"),
        R("Round of 16", "12-02"),
        R("Quarter-finals", "02-03"),
        R("Semi-finals", "04-21"),
        R("Final", "05-29", neutral=True)]),
    # ---------------------------------------------------------------- Italy
    # Coppa Italia 2026-27: a fixed seeded bracket at the better seed's ground: four Serie B clubs (and four of
    # Serie C) in the preliminary round, Serie A's clubs seeded 9-20 and the other Serie B clubs in the first
    # round, the top eight in the round of 16. Straight to penalties up to the quarter-finals; two-legged
    # semi-finals and the final (Rome) with extra time. Winner: Europa League.
    "ITA-CI": dict(name="Coppa Italia", country="Italy", season=EU, et=False, host="higher", draw="seeded",
                   cont=("EUROPA", "ITA-1"), rounds=[
        R("Preliminary round", "08-08", enter=["ITA-2", "ITA-3[:4]"]),
        R("First round", "08-15", enter=["ITA-1", "ITA-2[:16]"]),
        R("Second round", "09-23"),
        R("Round of 16", "12-02", enter=["ITA-1[:8]"]),
        R("Quarter-finals", "02-03"),
        R("Semi-finals", "03-03", legs=2, when2="04-21", et=True),
        R("Final", "05-19", et=True, neutral=True)]),
    # ---------------------------------------------------------------- France
    # Coupe de France 2026-27: Ligue 2 enters in the seventh round, Ligue 1 in the round of 64 (with the amateur
    # clubs left); regional draws, a club two divisions or more below its opponent plays at home. No extra time
    # before the final: a draw goes straight to penalties. Final at the Stade de France. Winner: Europa League.
    "FRA-CDF": dict(name="Coupe de France", country="France", season=EU, et=False, host="lower2", draw="open",
                    cont=("EUROPA", "FRA-1"), rounds=[
        R("Seventh round", "11-14", enter=["FRA-2", "FRA-3"]),
        R("Eighth round", "11-28"),
        R("Round of 64", "12-19", enter=["FRA-1"]),
        R("Round of 32", "01-09"),
        R("Round of 16", "02-03"),
        R("Quarter-finals", "03-03"),
        R("Semi-finals", "04-21"),
        R("Final", "05-15", et=True, neutral=True)]),
    # ---------------------------------------------------------------- Portugal
    # Taça de Portugal 2026-27: Liga Portugal 2 enters in the second round and plays away against lower clubs,
    # the Primeira Liga in the third (also away), its four clubs in Europe and the holders in the fourth. One
    # match, extra time, penalties; two-legged semi-finals; final at the Estádio Nacional (Jamor). Winner: Europa
    # League.
    "POR-TP": dict(name="Taça de Portugal", country="Portugal", season=EU, et=True, host="lower", draw="open",
                   cont=("EUROPA", "POR-1"), rounds=[
        R("First round", "09-05", enter=["POR-4", "POR-3"]),
        R("Second round", "09-19", enter=["POR-2"]),
        R("Third round", "10-17", enter=["POR-1"]),
        R("Fourth round", "11-21", enter=["POR-1/CONT", "POR-1/HOLDER"]),
        R("Fifth round", "12-16", host="draw"),
        R("Quarter-finals", "02-03", host="draw"),
        R("Semi-finals", "03-03", legs=2, when2="04-21", host="draw"),
        R("Final", "05-30", neutral=True)]),
    # Taça da Liga 2026-27: eight clubs (last season's Primeira Liga top six and Liga 2 top two); fixed
    # quarter-finals at the better-placed club (1st v Liga 2's 2nd, 2nd v Liga 2's 1st, 3rd v 6th, 4th v 5th);
    # a final four at a neutral ground (Leiria). Straight to penalties.
    "POR-TL": dict(name="Taça da Liga", country="Portugal", season=EU, et=False, host="higher", draw="seeded",
                   rounds=[
        R("Quarter-finals", "10-28", enter=["POR-1[:6]", "POR-1/PROMOTED[:2]"]),
        R("Semi-finals", "01-05", neutral=True, draw="open"),
        R("Final", "01-09", neutral=True)]),
    # ---------------------------------------------------------------- Netherlands
    # KNVB Cup 2026-27: the Eredivisie clubs enter in the first round, those in Europe in the second; one match,
    # extra time (one more substitution), penalties. Final at De Kuip. Winner: Europa League.
    "NED-KNVB": dict(name="KNVB Cup", country="Netherlands", season=EU, et=True, host="draw", draw="open",
                     cont=("EUROPA", "NED-1"), rounds=[
        R("First round", "10-28", enter=["NED-1", "NED-2"]),
        R("Second round", "12-16", enter=["NED-1/CONT"]),
        R("Round of 16", "01-13"),
        R("Quarter-finals", "02-03"),
        R("Semi-finals", "03-03"),
        R("Final", "04-18", neutral=True)]),
    # ---------------------------------------------------------------- Belgium
    # Belgian Cup 2026-27: the two promoted Pro League clubs enter in the sixth round, the other sixteen in the
    # seventh, away at lower clubs. Extra time from the fourth round on. Two-legged semi-finals, final at the
    # King Baudouin Stadium. Winner: Europa League.
    "BEL-CUP": dict(name="Belgian Cup", country="Belgium", season=EU, et=True, host="lower", draw="open",
                    cont=("EUROPA", "BEL-1"), rounds=[
        R("Sixth round", "09-27", enter=["BEL-1/PROMOTED"]),
        R("Seventh round", "10-18", enter=["BEL-1"]),
        R("Round of 16", "12-06"),
        R("Quarter-finals", "02-04"),
        R("Semi-finals", "03-04", legs=2, when2="04-22"),
        R("Final", "05-14", neutral=True)]),
    # ---------------------------------------------------------------- Scotland
    # Scottish Cup 2026-27: the Premiership enters in the fourth round; open draw, one match, extra time and
    # penalties, no replays; semi-finals and final at Hampden. Winner: Europa League.
    "SCO-SC": dict(name="Scottish Cup", country="Scotland", season=EU, et=True, host="draw", draw="open",
                   cont=("EUROPA", "SCO-1"), rounds=[
        R("Fourth round", "01-16", enter=["SCO-1"]),
        R("Fifth round", "02-06"),
        R("Quarter-finals", "03-06"),
        R("Semi-finals", "04-17", neutral=True),
        R("Final", "05-22", neutral=True)]),
    # Scottish League Cup 2026-27: groups of five (one match against each), a draw followed by penalties for a
    # bonus point; the group winners and the best runners-up join the clubs in Europe (byes) in the second
    # round. One match, extra time, penalties; semi-finals and final at Hampden.
    "SCO-LC": dict(name="Scottish League Cup", country="Scotland", season=EU, et=True, host="draw", draw="pots",
                   groups=dict(size=5, legs=1, shootouts=True, days=["07-11", "07-14", "07-18", "07-22", "07-25"],
                               advance=1, real_groups=8, real_extra=3, enter=["SCO-1"]),
                   rounds=[
        R("Second round", "08-15", enter=["SCO-1/CONT"]),
        R("Quarter-finals", "09-12", draw="open"),
        R("Semi-finals", "11-01", neutral=True, draw="open"),
        R("Final", "12-13", neutral=True, draw="open")]),
    # ---------------------------------------------------------------- Switzerland
    # Swiss Cup 2026-27: 64 clubs from the first round, Super League clubs kept apart early; the club of the lower
    # league at home in every round; one match, extra time, penalties. Winner: Europa League.
    "SUI-CUP": dict(name="Swiss Cup", country="Switzerland", season=EU, et=True, host="lower", draw="open",
                    cont=("EUROPA", "SUI-1"), rounds=[
        R("First round", "08-15", enter=["SUI-1"]),
        R("Second round", "10-17"),
        R("Round of 16", "12-02"),
        R("Quarter-finals", "02-03"),
        R("Semi-finals", "05-01"),
        R("Final", "06-06", neutral=True)]),
    # ---------------------------------------------------------------- Turkey
    # Turkish Cup 2026-27 (no group stage since this edition): Süper Lig clubs enter in the third round (the
    # lower half), the fourth (6th-9th and the promoted clubs) and the fifth (the clubs in Europe and the
    # holders); seeded draws; one match, extra time, penalties; two-legged semi-finals; one-match final at a neutral
    # ground. Winner: Europa League.
    "TUR-CUP": dict(name="Turkish Cup", country="Turkey", season=EU, et=True, host="draw", draw="pots",
                    cont=("EUROPA", "TUR-1"), rounds=[
        R("Third round", "10-28", enter=["TUR-1", "TUR-2"]),
        R("Fourth round", "12-02", enter=["TUR-1/PROMOTED", "TUR-1[:4]"]),
        R("Fifth round", "12-23", enter=["TUR-1/CONT", "TUR-1/HOLDER"]),
        R("Round of 16", "01-13"),
        R("Quarter-finals", "02-10"),
        R("Semi-finals", "03-03", legs=2, when2="04-21"),
        R("Final", "05-29", neutral=True)]),
    # ---------------------------------------------------------------- Russia (see competition.RussianCup)
    "RUS-CUP": dict(name="Russian Cup", country="Russia", season=EU, special="russia"),
    # ---------------------------------------------------------------- Saudi Arabia
    # King's Cup 2026-27: 18 Pro League and 14 First Division clubs in the round of 32 (the First Division clubs
    # drawn against Pro League ones); one match, extra time, penalties. Later rounds' dates as in 2025-26.
    "KSA-KC": dict(name="King's Cup", country="Saudi Arabia", season=EU, et=True, host="draw", draw="open",
                   rounds=[
        R("Round of 32", "08-17", enter=["KSA-1", "KSA-2[:14]"], draw="pots"),
        R("Round of 16", "10-28"),
        R("Quarter-finals", "12-02"),
        R("Semi-finals", "02-10"),
        R("Final", "05-08", neutral=True)]),
    # ---------------------------------------------------------------- South Africa
    # Nedbank Cup 2026-27: the 16 Premiership clubs enter in the round of 32 (with eight National First Division
    # and eight SAFA clubs from the preliminary round); one match, extra time, penalties.
    "RSA-NC": dict(name="Nedbank Cup", country="South Africa", season=EU, et=True, host="draw", draw="open",
                   rounds=[
        R("Round of 32", "01-04", enter=["RSA-1"]),
        R("Round of 16", "02-07"),
        R("Quarter-finals", "03-07"),
        R("Semi-finals", "04-04"),
        R("Final", "05-02", neutral=True)]),
    # ---------------------------------------------------------------- Brazil (entrants: brazil_entries)
    # Copa do Brasil 2026 (126 clubs): the 28 lowest-ranked clubs in the first round, 74 more in the second, the
    # champions of the Copa do Nordeste, Copa Verde, Série C and Série D in the third, Série A in the fifth.
    # Rounds one to four one match (at the lower-ranked club), from the fifth two legs; a level tie goes straight
    # to penalties; one-match final at a neutral ground (Brasília), no extra time. The champion goes to the
    # Libertadores group stage, the runner-up to its preliminary rounds.
    "BRA-CUP": dict(name="Copa do Brasil", country="Brazil", season=CAL, et=False, host="weaker", draw="pots",
                    cont=("LIBERTADORES", "RU"), special="brazil", rounds=[
        R("First round", "02-18"),
        R("Second round", "03-04"),
        R("Third round", "03-11", draw="open"),
        R("Fourth round", "03-18", draw="open"),
        R("Fifth round", "04-22", legs=2, when2="05-13", host="draw", draw="open"),
        R("Round of 16", "07-29", legs=2, when2="08-05", host="draw", draw="open"),
        R("Quarter-finals", "08-26", legs=2, when2="09-02", host="draw", draw="open"),
        R("Semi-finals", "10-28", legs=2, when2="11-04", host="draw", draw="open"),
        R("Final", "12-06", neutral=True)]),
    # ---------------------------------------------------------------- Argentina
    # Copa Argentina 2026 (64 clubs): the 30 Primera División clubs and 34 of the lower divisions (15 of the
    # Primera Nacional, Federal A, Primera B and C Metropolitana: here the Primera Nacional), every Primera club
    # drawn against a lower one; every match at a neutral ground; a draw goes straight to penalties. Winner:
    # Libertadores (the runner-up when the winner is already in).
    "ARG-CUP": dict(name="Copa Argentina", country="Argentina", season=CAL, et=False, host="draw", draw="open",
                    cont=("LIBERTADORES", "RU"), rounds=[
        R("Round of 64", "03-04", enter=["ARG-1", "ARG-2[:34]"], draw="pots", neutral=True),
        R("Round of 32", "05-20", neutral=True),
        R("Round of 16", "08-19", neutral=True),
        R("Quarter-finals", "09-23", neutral=True),
        R("Semi-finals", "11-04", neutral=True),
        R("Final", "12-02", neutral=True)]),
    # ---------------------------------------------------------------- Chile
    # Copa Chile 2026: groups of four by geography (Liga de Primera and Liga de Ascenso clubs), home and away, the
    # top two through; two-legged round of 16, quarter- and semi-finals, a level tie straight to penalties;
    # one-match final at a neutral ground. The champion goes to the Libertadores.
    "CHI-CUP": dict(name="Copa Chile", country="Chile", season=CAL, et=False, host="higher", draw="pots",
                    cont=("LIBERTADORES", "CHI-1"), group_seed=True,
                    groups=dict(size=4, legs=2, days=("06-19", "08-26"), real_groups=8, real_extra=0,
                                enter=["CHI-1", "CHI-2"]),
                    rounds=[
        R("Round of 16", "09-23", legs=2, when2="10-07"),
        R("Quarter-finals", "10-28", legs=2, when2="11-18", draw="open"),
        R("Semi-finals", "12-02", legs=2, when2="12-09", draw="open"),
        R("Final", "12-13", neutral=True, draw="open")]),
    # ---------------------------------------------------------------- Colombia
    # Copa Colombia 2026: the Primera A clubs outside last season's final stages (with Primera B clubs) in groups,
    # two at home and two away, the top two through (here with the best four of Primera B, in groups of four); the eight that reached the final stages meet Primera B clubs
    # in two legs (here: straight to the round of 16); then two-legged rounds, a level tie straight to penalties
    # (the 2026 round of 16 and quarter-finals were cut to one match after the earthquake). Winner: Sudamericana.
    "COL-CUP": dict(name="Copa Colombia", country="Colombia", season=CAL, et=False, host="higher", draw="pots",
                    cont=("SUDAMERICANA", "COL-1"),
                    groups=dict(size=4, legs=2, days=("05-06", "05-29"), real_groups=4, real_extra=0,
                                enter=["COL-1", "COL-2[:4]"]),
                    rounds=[
        R("Round of 16", "09-02", legs=2, when2="09-09", enter=["COL-1[:8]"]),
        R("Quarter-finals", "10-14", legs=2, when2="10-21", draw="open"),
        R("Semi-finals", "11-10", legs=2, when2="11-17", draw="open"),
        R("Final", "12-15", legs=2, when2="12-19", draw="open")]),
    # ---------------------------------------------------------------- Paraguay
    # Copa Paraguay 2026: the División de Honor enters in the third stage (with the lower divisions' and UFI
    # clubs); one match, straight to penalties. The champion goes to the Libertadores (the runner-up when the
    # champion is from a lower division or already in).
    "PAR-CUP": dict(name="Copa Paraguay", country="Paraguay", season=CAL, et=False, host="draw", draw="open",
                    cont=("LIBERTADORES", "RU"), rounds=[
        R("Third stage", "08-12", enter=["PAR-1"]),
        R("Round of 16", "09-23"),
        R("Quarter-finals", "10-21"),
        R("Semi-finals", "11-11"),
        R("Final", "12-06", neutral=True)]),
    # ---------------------------------------------------------------- Uruguay
    # Copa AUF Uruguay 2026 (new format): the professional clubs in groups of four (one match against each), the
    # top two and the best thirds through, then the knockout with the amateur (OFI) clubs; semi-finals and final
    # one match at a neutral ground. The champion takes Uruguay's fourth Libertadores place.
    "URU-CUP": dict(name="Copa AUF Uruguay", country="Uruguay", season=CAL, et=False, host="draw", draw="pots",
                    cont=("LIBERTADORES", "URU-1"), group_seed=True,
                    groups=dict(size=4, legs=1, days=["08-05", "08-19", "09-02"], real_groups=6, real_extra=4,
                                enter=["URU-1"]),
                    rounds=[
        R("Round of 16", "09-30"),
        R("Quarter-finals", "10-21", draw="open"),
        R("Semi-finals", "11-11", neutral=True, draw="open"),
        R("Final", "12-02", neutral=True, draw="open")]),
    # ---------------------------------------------------------------- Venezuela
    # Copa Venezuela 2026: the Liga FUTVE clubs outside the Apertura's final stages (with Liga FUTVE 2) in groups
    # of four, home and away, the group winners and best runners-up through; the eight that reached the final
    # stages enter in the round of 16; a draw goes to penalties.
    "VEN-CUP": dict(name="Copa Venezuela", country="Venezuela", season=CAL, et=False, host="draw", draw="pots",
                    group_seed=True,
                    groups=dict(size=4, legs=2, days=("06-24", "10-14"), advance=1, real_groups=5, real_extra=3,
                                enter=["VEN-1"]),
                    rounds=[
        R("Round of 16", "10-21", legs=2, when2="10-28", enter=["VEN-1[:8]"]),
        R("Quarter-finals", "11-18", draw="open"),
        R("Semi-finals", "11-25", draw="open"),
        R("Final", "12-01", draw="open")]),
    # ---------------------------------------------------------------- Bolivia
    # Copa Bolivia 2026 (FBF): the 16 División Profesional clubs in four groups of four; the knockout's legs are
    # not published in what was read: here two legs up to the semi-finals and a one-match final. The champion
    # goes to the Libertadores, the runner-up to the Sudamericana.
    "BOL-CUP": dict(name="Copa Bolivia", country="Bolivia", season=CAL, et=False, host="higher", draw="pots",
                    cont=("LIBERTADORES", "BOL-1"), cont2=("SUDAMERICANA", "BOL-1"), group_seed=True,
                    groups=dict(size=4, legs=2, days=("08-19", "10-07"), real_groups=4, real_extra=0,
                                enter=["BOL-1"]),
                    rounds=[
        R("Quarter-finals", "10-21", legs=2, when2="10-28"),
        R("Semi-finals", "11-11", legs=2, when2="11-18", draw="open"),
        R("Final", "12-02", neutral=True, draw="open")]),
    # ---------------------------------------------------------------- USA
    # U.S. Open Cup 2026: the USL Championship from the first round (with USL League One, MLS Next Pro and the
    # amateurs); 16 MLS clubs (not those in the CONCACAF Champions Cup; no Canadian clubs) in the round of 32;
    # one match, extra time, penalties. Winner: CONCACAF Champions Cup.
    "USA-USOC": dict(name="U.S. Open Cup", country="USA", season=CAL, et=True, host="draw", draw="open",
                     cont=("CONCACAF", "USA-1"), exclude=("Toronto", "Montr", "Vancouver"), rounds=[
        R("First round", "03-18", enter=["USA-2"]),
        R("Second round", "04-01"),
        R("Round of 32", "04-15", enter=["USA-1/NOCONT[-16:]"], draw="pots"),
        R("Round of 16", "04-29"),
        R("Quarter-finals", "05-20"),
        R("Semi-finals", "09-16"),
        R("Final", "10-21")]),
    # ---------------------------------------------------------------- Japan
    # Emperor's Cup 2026-27 (the first in the August-January season): J1 and J2 enter in the second round, after
    # the 47 prefectural winners; one match, extra time, penalties; final on New Year's Day at the National
    # Stadium.
    "JPN-EC": dict(name="Emperor's Cup", country="Japan", season=((8, 10), (1, 5)), et=True, host="draw",
                   draw="open", rounds=[
        R("Second round", "08-26", enter=["JPN-1"]),
        R("Third round", "09-23"),
        R("Round of 16", "12-09"),
        R("Quarter-finals", "12-23"),
        R("Semi-finals", "12-27"),
        R("Final", "01-01", neutral=True)]),
    # J.League Cup (2025 format, the last one read in full): a one-match first round at the lower-ranked club,
    # extra time and penalties; a two-legged play-off round; the clubs in Asia join in the "prime round"
    # (two-legged quarter- and semi-finals); final at the National Stadium.
    "JPN-LC": dict(name="J.League Cup", country="Japan", season=CAL, et=True, host="draw", draw="open", rounds=[
        R("First round", "03-20", enter=["JPN-1"], host="weaker"),
        R("Play-off round", "06-04", legs=2, when2="06-08"),
        R("Quarter-finals", "09-03", legs=2, when2="09-07", enter=["JPN-1/CONT"]),
        R("Semi-finals", "10-08", legs=2, when2="10-12"),
        R("Final", "11-01", neutral=True)]),
    # ---------------------------------------------------------------- China
    # Chinese FA Cup 2026: the Super League enters in the fourth round; one match (a draw to penalties),
    # two-legged semi-finals, one-match final. Winner: AFC Champions League Elite.
    "CHN-FAC": dict(name="Chinese FA Cup", country="China", season=CAL, et=False, host="draw", draw="open",
                    cont=("AFC", "CHN-1"), rounds=[
        R("Fourth round", "06-20", enter=["CHN-1"]),
        R("Fifth round", "07-21"),
        R("Quarter-finals", "09-01"),
        R("Semi-finals", "11-01", legs=2, when2="11-20"),
        R("Final", "12-06", et=True, neutral=True)]),
    # ---------------------------------------------------------------- Australia
    # Australia Cup 2026: the A-League Men clubs (not the New Zealand ones, out since this edition) enter in the
    # round of 32 with the state federations' qualifiers; one match, extra time, penalties.
    "AUS-AC": dict(name="Australia Cup", country="Australia", season=CAL, et=True, host="lower", draw="open",
                   exclude=("Auckland", "Wellington"), rounds=[
        R("Round of 32", "07-15", enter=["AUS-1"]),
        R("Round of 16", "08-08"),
        R("Quarter-finals", "08-19"),
        R("Semi-finals", "09-10"),
        R("Final", "10-10")]),
    # ---------------------------------------------------------------- leagues added 2026-12-21
    # The cups of the thirteen leagues added as whole leagues on 2026-12-21. Their outlines (the round where the
    # top division enters, one match or two, extra time, the final) are those of the recent editions as known to
    # the developer, not re-read from the federations' pages; dates are approximate.
    # ÖFB-Cup: the Bundesliga from the first round (64 clubs), the lower club at home; final on 1 May.
    "AUT-CUP": dict(name="ÖFB-Cup", country="Austria", season=EU, et=True, host="lower", draw="open", rounds=[
        R("First round", "07-25", enter=["AUT-1"]),
        R("Second round", "09-23"),
        R("Round of 16", "10-28"),
        R("Quarter-finals", "02-04"),
        R("Semi-finals", "04-08"),
        R("Final", "05-01", neutral=True)]),
    # Danish Cup (DBU Pokalen): the Superliga from the third round; two-legged semi-finals; final on Ascension Day.
    "DEN-CUP": dict(name="DBU Pokalen", country="Denmark", season=EU, et=True, host="lower", draw="open", rounds=[
        R("Third round", "09-24", enter=["DEN-1"]),
        R("Round of 16", "10-29"),
        R("Quarter-finals", "03-04"),
        R("Semi-finals", "04-08", legs=2, when2="04-22"),
        R("Final", "05-14", neutral=True)]),
    # Puchar Polski: the Ekstraklasa from the round of 64; one match; final on 2 May at the National Stadium.
    "POL-CUP": dict(name="Puchar Polski", country="Poland", season=EU, et=True, host="lower", draw="open", rounds=[
        R("Round of 64", "09-24", enter=["POL-1"]),
        R("Round of 32", "10-29"),
        R("Round of 16", "12-03"),
        R("Quarter-finals", "03-03"),
        R("Semi-finals", "04-08"),
        R("Final", "05-02", neutral=True)]),
    # Norwegian Cup (NM Cupen): the Eliteserien from the first round, the lower club at home.
    "NOR-CUP": dict(name="Norwegian Cup", country="Norway", season=CAL, et=True, host="lower", draw="open", rounds=[
        R("First round", "04-09", enter=["NOR-1"]),
        R("Second round", "04-30"),
        R("Third round", "05-21"),
        R("Round of 16", "06-18"),
        R("Quarter-finals", "09-24"),
        R("Semi-finals", "10-29"),
        R("Final", "12-06", neutral=True)]),
    # Svenska Cupen: the Allsvenskan in groups of four (one match against each) in February and March, the group
    # winners to the quarter-finals; final in May.
    "SWE-CUP": dict(name="Svenska Cupen", country="Sweden", season=CAL, et=False, host="draw", draw="pots",
                    groups=dict(size=4, legs=1, days=["02-21", "02-28", "03-07"], advance=1, real_groups=8,
                                real_extra=0, enter=["SWE-1"]),
                    rounds=[
        R("Quarter-finals", "03-14"),
        R("Semi-finals", "03-22"),
        R("Final", "05-13", neutral=True)]),
    # Korea Cup: the K League 1 from the third round; one match; final at a neutral ground.
    "KOR-CUP": dict(name="Korea Cup", country="South Korea", season=CAL, et=True, host="draw", draw="open", rounds=[
        R("Third round", "04-16", enter=["KOR-1"]),
        R("Round of 16", "05-14"),
        R("Quarter-finals", "07-02"),
        R("Semi-finals", "08-20", legs=2, when2="08-27"),
        R("Final", "11-29", neutral=True)]),
    # Cupa României: the Liga I in groups (one match against each), two to the knockout; two-legged semi-finals.
    "ROU-CUP": dict(name="Cupa României", country="Romania", season=EU, et=True, host="draw", draw="pots",
                    groups=dict(size=4, legs=1, days=["09-24", "10-29", "12-03"], advance=2, real_groups=4,
                                real_extra=0, enter=["ROU-1"]),
                    rounds=[
        R("Quarter-finals", "02-25"),
        R("Semi-finals", "04-08", legs=2, when2="04-22"),
        R("Final", "05-13", neutral=True)]),
    # Greek Cup: the Super League from the round of 16; two-legged quarter- and semi-finals.
    "GRE-CUP": dict(name="Greek Cup", country="Greece", season=EU, et=True, host="draw", draw="pots", rounds=[
        R("Round of 16", "12-03", enter=["GRE-1"]),
        R("Quarter-finals", "01-14", legs=2, when2="02-04"),
        R("Semi-finals", "03-04", legs=2, when2="04-15"),
        R("Final", "05-16", neutral=True)]),
    # MOL Cup: the Chance Liga from the second round; one match; final in May.
    "CZE-CUP": dict(name="MOL Cup", country="Czechia", season=EU, et=False, host="lower", draw="open", rounds=[
        R("Second round", "08-27", enter=["CZE-1"]),
        R("Third round", "09-24"),
        R("Round of 16", "10-29"),
        R("Quarter-finals", "03-04"),
        R("Semi-finals", "04-22"),
        R("Final", "05-20", neutral=True)]),
    # Croatian Cup: the HNL from the first round; one match; final in May.
    "CRO-CUP": dict(name="Croatian Cup", country="Croatia", season=EU, et=True, host="lower", draw="open", rounds=[
        R("First round", "09-24", enter=["CRO-1"]),
        R("Round of 16", "10-29"),
        R("Quarter-finals", "02-25"),
        R("Semi-finals", "04-08"),
        R("Final", "05-20", neutral=True)]),
    # Ukrainian Cup: the Premier League from the round of 32; one match; final in May.
    "UKR-CUP": dict(name="Ukrainian Cup", country="Ukraine", season=EU, et=True, host="lower", draw="open", rounds=[
        R("Round of 32", "09-24", enter=["UKR-1"]),
        R("Round of 16", "10-29"),
        R("Quarter-finals", "03-04"),
        R("Semi-finals", "04-22"),
        R("Final", "05-13", neutral=True)]),
    # Throne Cup (Coupe du Trône): the Botola Pro from the round of 32; one match; final in June.
    "MAR-CUP": dict(name="Throne Cup", country="Morocco", season=EU, et=False, host="draw", draw="open", rounds=[
        R("Round of 32", "01-14", enter=["MAR-1"]),
        R("Round of 16", "02-25"),
        R("Quarter-finals", "04-08"),
        R("Semi-finals", "05-13"),
        R("Final", "06-10", neutral=True)]),
    # Copa Ecuador: the LigaPro from the round of 32; two-legged ties; one-match final.
    "ECU-CUP": dict(name="Copa Ecuador", country="Ecuador", season=CAL, et=False, host="higher", draw="seeded",
                    rounds=[
        R("Round of 32", "04-15", enter=["ECU-1"]),
        R("Round of 16", "06-03", legs=2, when2="06-17"),
        R("Quarter-finals", "08-12", legs=2, when2="08-26"),
        R("Semi-finals", "10-07", legs=2, when2="10-21"),
        R("Final", "11-25", neutral=True)]),
    # ---------------------------------------------------------------- leagues added 2026-12-25
    # Outlines as known to the developer, like the block above; dates are approximate.
    # Kup Srbije: the SuperLiga from the round of 32; one match, straight to penalties; final in May.
    "SRB-CUP": dict(name="Serbian Cup", country="Serbia", season=EU, et=False, host="draw", draw="open", rounds=[
        R("Round of 32", "10-28", enter=["SRB-1"]),
        R("Round of 16", "12-02"),
        R("Quarter-finals", "03-17"),
        R("Semi-finals", "04-21"),
        R("Final", "05-20", neutral=True)]),
    # Magyar Kupa: the NB I from the round of 64; one match, extra time; two-legged semi-finals; final at the Puskás Aréna.
    "HUN-CUP": dict(name="Magyar Kupa", country="Hungary", season=EU, et=True, host="lower", draw="open", rounds=[
        R("Round of 32", "10-28", enter=["HUN-1"]),
        R("Round of 16", "02-10"),
        R("Quarter-finals", "03-03"),
        R("Semi-finals", "04-01", legs=2, when2="04-22"),
        R("Final", "05-14", neutral=True)]),
    # Suomen Cup: the Veikkausliiga clubs in the later rounds; one match; final in September.
    "FIN-CUP": dict(name="Finnish Cup", country="Finland", season=EU, et=True, host="lower", draw="open", rounds=[
        R("Fifth round", "10-07", enter=["FIN-1"]),
        R("Round of 16", "12-02"),
        R("Quarter-finals", "02-24"),
        R("Semi-finals", "04-14"),
        R("Final", "05-22", neutral=True)]),
    # Bikarkeppni KSÍ (Mjólkurbikarinn): both divisions of the game, the Besta deild from the round of 32; one match.
    "ISL-CUP": dict(name="Icelandic Cup", country="Iceland", season=EU, et=True, host="draw", draw="open", rounds=[
        R("First round", "09-16", enter=["ISL-2"]),
        R("Round of 16", "11-11", enter=["ISL-1"]),
        R("Quarter-finals", "02-17"),
        R("Semi-finals", "04-07"),
        R("Final", "05-15", neutral=True)]),
    # Løgmanssteypið, the Faroe Islands Cup: one match, semi-finals over two legs.
    "FRO-CUP": dict(name="Faroe Islands Cup", country="Faroe Islands", season=EU, et=True, host="draw", draw="open", rounds=[
        R("First round", "10-07", enter=["FRO-1"]),
        R("Quarter-finals", "12-02"),
        R("Semi-finals", "03-10", legs=2, when2="04-07"),
        R("Final", "05-14", neutral=True)]),
    # Coupe de Madagascar: the Pro League's clubs, one match.
    "MAD-CUP": dict(name="Madagascar Cup", country="Madagascar", season=CAL, et=True, host="draw", draw="open", rounds=[
        R("First round", "04-14", enter=["MAD-1"]),
        R("Quarter-finals", "07-28"),
        R("Semi-finals", "09-22"),
        R("Final", "11-28", neutral=True)]),
    # Greenland has no national cup: an invented one, in the weeks after the championship.
    "GRL-CUP": dict(name="Greenland Cup", country="Greenland", season=CAL, et=True, host="draw", draw="open", rounds=[
        R("First round", "09-14", enter=["GRL-1"]),
        R("Quarter-finals", "09-22"),
        R("Semi-finals", "10-01"),
        R("Final", "10-10", neutral=True)]),
    # Israel State Cup: the Premier League clubs from the round of 32; one match; final in May.
    "ISR-CUP": dict(name="Israel State Cup", country="Israel", season=EU, et=True, host="draw", draw="open", rounds=[
        R("Round of 32", "12-23", enter=["ISR-1"]),
        R("Round of 16", "01-13"),
        R("Quarter-finals", "02-24"),
        R("Semi-finals", "04-21"),
        R("Final", "05-26", neutral=True)]),
    # UAE President's Cup: the Pro League from the round of 16; one match; final at a neutral ground.
    "UAE-PC": dict(name="UAE President's Cup", country="United Arab Emirates", season=EU, et=True, host="draw", draw="open",
                   rounds=[
        R("Round of 16", "12-16", enter=["UAE-1"]),
        R("Quarter-finals", "02-03"),
        R("Semi-finals", "03-17"),
        R("Final", "05-15", neutral=True)]),
    # Amir Cup of Qatar: the Stars League from the round of 16; one match; final at a neutral ground in May.
    "QAT-AC": dict(name="Amir Cup", country="Qatar", season=EU, et=True, host="draw", draw="open", rounds=[
        R("Round of 16", "02-24", enter=["QAT-1"]),
        R("Quarter-finals", "03-17"),
        R("Semi-finals", "04-21"),
        R("Final", "05-15", neutral=True)]),
}

# The women's national cups (fm/women.py), with the clubs of the leagues the game has: one match a round, an open draw,
# extra time, a neutral final (the FA Cup at Wembley, the Pokal in Cologne). Outlines, not the full real brackets.
def _w(name, country, season, enter, rounds, **kw) -> dict:
    rs = [R(n, d, **({"enter": e} if e else {})) for (n, d), e in zip(rounds, enter + [None] * len(rounds))]
    rs[-1]["neutral"] = True
    return dict(dict(name=name, country=country, season=season, et=True, host="draw", draw="open", rounds=rs), **kw)


_R16 = lambda *d: list(zip(("First round", "Quarter-finals", "Semi-finals", "Final"), d))  # noqa: E731
CUPS.update({
    "W-ENG-FAC": _w("Women's FA Cup", "England", EU, [["W-ENG-2"], ["W-ENG-1"]], [
        ("Third round", "12-13"), ("Fourth round", "01-18"), ("Fifth round", "02-22"), ("Quarter-finals", "04-05"),
        ("Semi-finals", "05-10"), ("Final", "05-31")]),
    "W-ENG-LC": _w("Women's League Cup", "England", EU, [["W-ENG-2", "W-ENG-1"], ["W-ENG-1/CONT"]], [
        ("First round", "09-24"), ("Second round", "10-22"), ("Quarter-finals", "12-17"), ("Semi-finals", "01-21"),
        ("Final", "03-15")]),
    "W-GER-POK": _w("DFB-Pokal der Frauen", "Germany", EU, [["W-GER-1"]], _R16("11-15", "02-10", "04-05", "05-14")),
    "W-ESP-CDR": _w("Copa de la Reina", "Spain", EU, [["W-ESP-1"]], _R16("12-20", "02-05", "03-12", "05-16")),
    "W-FRA-CDF": _w("Coupe de France féminine", "France", EU, [["W-FRA-1"]], _R16("01-10", "02-14", "03-21", "05-09")),
    "W-ITA-CI": _w("Coppa Italia Femminile", "Italy", EU, [["W-ITA-1"]], _R16("12-18", "01-28", "03-08", "05-24")),
    "W-NED-KNVB": _w("KNVB Beker Vrouwen", "Netherlands", EU, [["W-NED-1"]], _R16("12-13", "02-07", "03-14", "05-09")),
    "W-SWE-CUP": _w("Svenska Cupen damer", "Sweden", CAL, [["W-SWE-1"]], _R16("02-20", "03-06", "03-20", "05-14")),
    "W-NOR-CUP": _w("Norwegian Women's Cup", "Norway", CAL, [["W-NOR-1"]], _R16("05-28", "08-20", "09-24", "11-21")),
    "W-JPN-EC": _w("Empress's Cup", "Japan", CAL, [["W-JPN-1"]], _R16("08-20", "10-01", "11-12", "12-12")),
    "W-BRA-CUP": _w("Copa do Brasil Feminina", "Brazil", CAL, [["W-BRA-1"]], [
        ("First round", "05-21"), ("Round of 16", "06-18"), ("Quarter-finals", "08-06"), ("Semi-finals", "09-10"),
        ("Final", "11-15")]),
})

FIRST_YEAR_CONT = True


# ------------------------------------------------------------------------------------------------ calendar
def _real(md: str, season, year: int) -> date:
    m, d = map(int, md.split("-"))
    (sm, _), _ = season
    return date(year + (1 if m < sm else 0), m, d)


_REAL = {"on": False}


class real_dates:
    """Inside this block cups keep their real dates (Europe's August-May season, drawn on 1 July: eurosplit.py)
    instead of being fitted into the game's calendar year."""
    def __enter__(self):
        self.was = _REAL["on"]
        _REAL["on"] = True

    def __exit__(self, *exc):
        _REAL["on"] = self.was


def game_day(md: str, season, year: int) -> date:
    """The day of this game year that sits where the real date sits in its season."""
    if _REAL["on"]:
        return _real(md, season, year)
    (sm, sd), (em, ed) = season
    start = date(2026, sm, sd)
    end = date(2026 + (1 if (em, ed) < (sm, sd) else 0), em, ed)
    real = _real(md, season, 2026)
    x = (real - start).days / max(1, (end - start).days)
    x = min(1.0, max(0.0, x))
    # onto the game's playable days only: real dates that fall in the mid-year club break would otherwise all be
    # pushed to its end and pile up there (the Copa del Rey round of 32, the Supercopa and the round of 16)
    from .intl import CLUB_BREAK
    (gm, gd), (hm, hd) = GAME_SPAN
    lo, hi = date(year, gm, gd), date(year, hm, hd)
    b0, b1 = date(year, *CLUB_BREAK[0]), date(year, *CLUB_BREAK[1])
    days = [lo + timedelta(i) for i in range((hi - lo).days + 1)]
    days = [d for d in days if not b0 <= d <= b1]
    return days[round(x * (len(days) - 1))]


MIDWEEK = (3, 2, 1)          # Thursday, Wednesday, Tuesday
WEEKEND = (5, 6)
GAP = 6                      # days between two match slots of a cup


def pick_days(targets: list[tuple[date, bool]], year: int, exclude, busy=frozenset(),
              start: Optional[date] = None) -> list[date]:
    """One day per slot, near its target, in order, GAP days apart (the first not before `start`), never on an
    excluded day, and off the busy days (too near a matchday of the country's leagues) wherever the window
    allows."""
    out: list[date] = []
    real = _REAL["on"]
    hard_end = date(year + 1, 6, 10) if real else date(year, 12, 20)
    for target, weekend in targets:
        prefs = WEEKEND if weekend else MIDWEEK
        lo = out[-1] + timedelta(GAP) if out else (start or date(year, 7 if real else 1, 20))
        best = None
        for delta in sorted(range(-5, 16), key=lambda k: (abs(k), k)):
            d = target + timedelta(delta)
            if d < lo or d > hard_end or d in exclude or d.weekday() not in prefs:
                continue
            key = (d in busy, prefs.index(d.weekday()), abs(delta))
            if best is None or key < best[0]:
                best = (key, d)
        if best is None:                 # nothing near the target: the first free day after it, of the right kind
            first = max(lo, target)
            days = [first + timedelta(k) for k in range(max(1, (hard_end - first).days + 1))]
            free = [d for d in days if d not in exclude]
            if not free:                 # a break until the end (a June final before the Confederations Cup): before it
                back = [target - timedelta(k) for k in range(1, max(1, (target - lo).days + 1))]
                free = [d for d in back if d not in exclude and d not in busy and d.weekday() in prefs][:1] or \
                    [d for d in back if d not in exclude][:1]
            best = (None, next((d for d in free if d.weekday() in prefs and d not in busy), None)
                    or next((d for d in free if d.weekday() in prefs), None) or (free or [first])[0])
        out.append(best[1])
    return out


# ------------------------------------------------------------------------------------------------ entrants
_SLICE = re.compile(r"^((?:W-)?[A-Z]+-[A-Z0-9]+)(/[A-Z]+)?(\[(-?\d*):(-?\d*)\])?$")
CONT_COMPS = ("W-CHAMPIONS", "W-EUROPACUP", "W-LIBERTADORES", "W-CONCACAF", "W-AFC",
              "CHAMPIONS", "EUROPA", "CONFERENCE", "LIBERTADORES", "SUDAMERICANA", "CONCACAF", "AFC", "CAF")


def _ordered(g, cid: str) -> list[str]:
    """This season's clubs of a league by last season's table (promoted clubs after, best first)."""
    from .world import seeded
    members = [c for c in g.members.get(cid, []) if c in g.w.clubs]
    prev = g.prev_rankings.get(cid) or []
    pos = {c: i for i, c in enumerate(prev)}
    rest = [c for c in members if c not in pos]
    return sorted((c for c in members if c in pos), key=pos.get) + _promoted_order(g, cid, rest)


def _promoted_order(g, cid: str, clubs: list[str]) -> list[str]:
    """Clubs new to a league, by where they finished below (champions first), else by strength."""
    from .world import seeded
    best = {}
    for k, ranking in g.prev_rankings.items():
        info = g.w.comps.get(k)
        if not info or info.kind != "league":
            continue
        for i, c in enumerate(ranking):
            if c in clubs:
                best[c] = min(best.get(c, (99, 999)), (info.tier or 9, i))
    strength = {c: i for i, c in enumerate(seeded(g.w, clubs))}
    return sorted(clubs, key=lambda c: (best.get(c, (99, 999)), strength[c]))


def select(g, cup_id: str, spec: dict, token: str, taken: set) -> list[str]:
    from . import reserves
    m = _SLICE.match(token)
    if not m:
        raise ValueError(token)
    cid, group, _, a, b = m.groups()
    clubs = [c for c in _ordered(g, cid) if c not in taken and not reserves.is_reserve(g.w, c)]
    ex = spec.get("exclude")
    if ex:
        clubs = [c for c in clubs if not any(x in g.w.clubs[c].name for x in ex)]
    if group == "/CONT":
        inn = {c for k in CONT_COMPS if k in g.comps for c in g.comps[k].clubs}
        clubs = [c for c in clubs if c in inn]
    elif group == "/NOCONT":
        inn = {c for k in CONT_COMPS if k in g.comps for c in g.comps[k].clubs}
        clubs = [c for c in clubs if c not in inn]
    elif group == "/HOLDER":
        holder = (g.prev_rankings.get(cup_id) or [None])[0]
        clubs = [c for c in clubs if c == holder]
    elif group == "/PROMOTED":
        prev = set(g.prev_rankings.get(cid) or [])
        clubs = _promoted_order(g, cid, [c for c in clubs if c not in prev]) if prev else []
    elif group == "/SUPERCOPA":
        cup = g.prev_rankings.get("ESP-CDR") or []
        want = [c for c in cup[:2] if c in clubs]
        for c in clubs:
            if len(want) >= 4:
                break
            if c not in want:
                want.append(c)
        clubs = want
    if a or b:
        clubs = clubs[int(a) if a else None:int(b) if b else None]
    return clubs


def tiers(g, country: str) -> tuple[dict, dict]:
    """Each club's division and rank in the country (1 and 0 = the top)."""
    tier, rank = {}, {}
    leagues = sorted((info.tier or 9, cid) for cid, info in g.w.comps.items()
                     if info.country == country and info.kind == "league")
    k = 0
    for t, cid in leagues:
        for c in _ordered(g, cid):
            if c not in tier:
                tier[c], rank[c] = t, k
                k += 1
    return tier, rank


def brazil_entries(g) -> tuple[list[list[str]], dict, dict]:
    """Copa do Brasil 2026: 20 Série A clubs (fifth round), four champions (third round: the Série C and D
    champions, and for the Copa do Nordeste and Copa Verde, which the game does not play, the best club of the
    Northeast and of the North, Centre-West and Espírito Santo outside Série A), and 102 places of the state
    federations: here the Série B and C clubs and the best-placed clubs of each state's first division outside
    them (two each, more for the biggest federations). The 28 lowest-ranked of those play the first round."""
    from . import reserves, structure
    from .world import seeded
    w = g.w
    tier, rank = {}, {}
    order = []
    for t, cid in enumerate(structure.NATIONAL, start=1):
        if cid not in g.members:
            continue
        for c in _ordered(g, cid):
            if c not in tier:
                tier[c] = t
                order.append(c)
    state_first = {}
    for cid in sorted(g.members):
        p = cid.split("-")
        if len(p) == 3 and p[0] == "BRA" and p[2] == "1":
            state_first[p[1]] = [c for c in g.ranking(cid) if c in w.clubs]
    rest = [c for st in state_first.values() for c in st if c not in tier]
    for c in seeded(w, rest):
        tier[c] = 6 if "BRA-E" in g.members else 5
        order.append(c)
    rank = {c: i for i, c in enumerate(order)}
    ok = lambda c: c in w.clubs and not reserves.is_reserve(w, c)
    serie_a = [c for c in _ordered(g, "BRA-A") if ok(c)]
    taken = set(serie_a)
    champions = []
    for cid in ("BRA-C", structure.last_national(g.members) or "BRA-D"):
        win = next((c for c in (g.prev_rankings.get(cid) or [])[:1] if ok(c) and c not in taken), None)
        if win:
            champions.append(win)
            taken.add(win)
    regions = [{"AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"},
               {"AC", "AM", "AP", "PA", "RO", "RR", "TO", "DF", "GO", "MS", "MT", "ES"}]
    for states in regions:
        c = next((c for c in order if ok(c) and c not in taken and (w.clubs[c].state or "") in states), None)
        if c:
            champions.append(c)
            taken.add(c)
    berths = getattr(g, "regional_places", {})
    for c in berths.get("third", []) + berths.get("cup", []):
        if ok(c) and c not in tier:
            tier[c], rank[c] = 6, len(rank)
    for c in berths.get("third", []):
        if ok(c) and c not in taken:
            # Use one of the two regional placeholder places for the actual champion.
            if len(champions) >= 4:
                taken.remove(champions.pop())
            champions.append(c)
            taken.add(c)
    others = [c for c in order if tier[c] in (2, 3) and ok(c) and c not in taken]
    for c in berths.get("cup", []):
        if ok(c) and c not in taken and c not in others:
            others.append(c)
    taken.update(others)
    places = {uf: 2 for uf in state_first}
    for uf in ("SP", "RJ", "MG", "RS", "PR", "SC", "BA", "PE", "GO", "CE"):
        if uf in places:
            places[uf] += 1
    for uf, ranking in state_first.items():
        k = 0
        for c in ranking:
            if k >= places[uf] or len(others) >= 102:
                break
            if ok(c) and c not in taken:
                others.append(c)
                taken.add(c)
                k += 1
    others.sort(key=rank.get)
    return [others[-28:], others[:-28], champions, [], serie_a, [], [], [], []], tier, rank


# ------------------------------------------------------------------------------------------------ build
def _targets(spec: dict, rounds: list[dict], year: int, group_slots: int = 0) -> list[tuple[date, bool]]:
    season = spec["season"]
    out = []
    gdays = (spec.get("groups") or {}).get("days")
    if group_slots:
        if isinstance(gdays, tuple):
            a, b = (game_day(x, season, year) for x in gdays)
            out += [(a + timedelta(round(i * (b - a).days / max(1, group_slots - 1))), False)
                    for i in range(group_slots)]
        else:
            days = [game_day(x, season, year) for x in gdays]
            out += [(days[min(i, len(days) - 1)] + timedelta(7 * max(0, i - len(days) + 1)), False)
                    for i in range(group_slots)]
    for k, r in enumerate(rounds):
        final = k == len(rounds) - 1
        d1 = game_day(r["when"], season, year)
        out.append((d1, final and r.get("legs", 1) == 1))
        if r.get("legs", 1) == 2:
            d2 = game_day(r["when2"], season, year) if r.get("when2") else d1 + timedelta(7)
            out.append((max(d2, d1 + timedelta(GAP)), final))
    return out


def _rounds(spec: dict) -> list[dict]:
    out = []
    for r in spec["rounds"]:
        x = dict(r)
        for k in ("et", "host", "draw"):
            if x.get(k) is None:
                x[k] = spec.get(k)
        out.append(x)
    return out


def build(g, cup_id: str, spec: dict) -> Optional[CupCompetition]:
    """This season's edition of a cup, or None when the world has too few of its clubs."""
    if spec.get("special") == "russia":
        return russian_cup(g, cup_id, spec)
    rounds = _rounds(spec)
    if spec.get("special") == "brazil":
        entries, tier, rank = brazil_entries(g)
    else:
        tier, rank = tiers(g, spec["country"])
        entries = [[] for _ in rounds]
        taken: set = set()
        for k in range(len(rounds) - 1, -1, -1):
            for token in rounds[k].get("enter") or []:
                got = select(g, cup_id, spec, token, taken)
                entries[k] += got
                taken.update(got)
    stages = []
    group_slots = 0
    gs = spec.get("groups")
    if gs:
        pool = []
        taken = {c for e in entries for c in e}
        for token in gs["enter"]:
            pool += [c for c in select(g, cup_id, spec, token, taken) if c not in pool]
        if len(pool) >= 3:
            pool.sort(key=lambda c: rank.get(c, 10 ** 6))
            groups = chunk_groups(pool, gs["size"], pots=True)
            n = len(groups)
            adv = gs.get("advance", 2)
            # how many go through: the first `advance` of each group and the best of the next place, as many of
            # those as the real cup sends per group; with fewer groups than the real cup, the number that makes the
            # knockout whole (with the clubs entering there) when one is near
            extra = round(gs.get("real_extra", 0) * n / max(1, gs.get("real_groups", n)))
            byes = sum(1 for c in entries[0] if not c.startswith("?"))
            fits = [p - byes for p in (2, 4, 8, 16, 32, 64) if adv * n <= p - byes <= min(len(pool) - 1, (adv + 1) * n)]
            if fits and adv * n + extra + byes not in (2, 4, 8, 16, 32, 64):
                q = min(fits, key=lambda x: (abs(x - adv * n - extra), x))
                extra = q - adv * n
            st_cls = ShootoutGroups if gs.get("shootouts") else RoundRobinStage
            st = st_cls("Group stage", groups, gs["legs"], advance=adv, best_extra=extra)
            q = adv * n + extra
            stages.append(st)
            entries[0] = [f"?{i}" for i in range(q)] + entries[0]
            group_slots = st.slots()
        else:
            entries[0] = pool + entries[0]
    if sum(len(e) for e in entries) < 2:
        return None
    rounds, entries, ties, need = normalise_cup(rounds, entries, lambda c: rank.get(c, 10 ** 6))
    ko = CupStage("Knockout" if stages else spec["name"], rounds, entries, tier, rank, ties, need, key=str(g.year))
    if spec.get("group_seed") and stages:
        ko.group_seed = True
    stages.append(ko)
    clubs = sorted({c for e in entries for c in e if not c.startswith("?")} |
                   {c for s in stages[:-1] for grp in s.groups for c in grp}, key=lambda c: rank.get(c, 10 ** 6))
    comp = CupCompetition(cup_id, spec["name"], spec["country"], clubs, stages,
                          _targets(spec, rounds, g.year, group_slots))
    return comp


def russian_cup(g, cup_id: str, spec: dict) -> Optional[CupCompetition]:
    from . import reserves
    tier, rank = tiers(g, "Russia")
    clubs = [c for c in _ordered(g, "RUS-1") if not reserves.is_reserve(g.w, c)]
    if len(clubs) < 16:
        return None
    clubs = clubs[:16]
    groups = chunk_groups(clubs, 4, pots=True)
    grp = ShootoutGroups("RPL Path: group stage", groups, 2, advance=2)
    rpl_rounds = [R("RPL Path: quarter-finals", "03-03", legs=2, when2="03-17", host="higher", draw="pots"),
                  R("RPL Path: semi-finals", "04-07", legs=2, when2="04-21", host="draw", draw="open"),
                  R("RPL Path: final", "04-29", legs=2, when2="05-07", host="draw", draw="open")]
    rpl = CupStage("RPL Path", rpl_rounds, [[f"?{i}" for i in range(8)], [], []], tier, rank,
                   *cup_plan([8, 0, 0])[:2], key=str(g.year))
    reg_rounds = [R("Regions Path: quarter-finals", "03-25", host="draw", draw="open"),
                  R("Regions Path: semi-finals, stage 1", "04-14", host="draw", draw="open"),
                  R("Regions Path: semi-finals, stage 2", "04-28", host="draw", draw="open"),
                  R("Regions Path: final", "05-06", host="draw", draw="open")]
    reg = CupStage("Regions Path", reg_rounds, [[f"?{i}" for i in range(8)], [], ["?a", "?b"], []], tier, rank,
                   *cup_plan([8, 0, 2, 0])[:2], key=str(g.year))
    reg.wait = {2: 2}
    fin = CupStage("Final", [R("Final", "05-24", host="draw", draw="open", et=True)], [["?a", "?b"]], tier, rank,
                   [1], [1], key=str(g.year))
    stages = [grp, rpl, reg, fin]
    season = spec["season"]
    tg = [(game_day(x, season, g.year), False) for x in ("07-22", "08-05", "08-19", "10-14", "10-28", "11-25")]
    for rr in (rpl_rounds, reg_rounds):
        for r in rr:
            d1 = game_day(r["when"], season, g.year)
            tg.append((d1, False))
            if r["legs"] == 2:
                tg.append((game_day(r["when2"], season, g.year), False))
    tg.append((game_day("05-24", season, g.year), True))
    comp = RussianCup(cup_id, spec["name"], spec["country"], clubs, stages, tg)
    return comp


def assign(g, comp: CupCompetition, exclude) -> None:
    """Dates for every match slot, in order, off the days of the country's other cups (the Russian Cup's paths
    run side by side, each round after the rounds that feed it)."""
    busy = _busy(g, comp)
    exclude = set(exclude) | _cup_days(g, comp)
    if isinstance(comp, RussianCup):
        # the paths start after the group stage, side by side; the Regions Path's quarter-finals wait for the RPL
        # Path's (their losers drop into them), its second semi-final stage for the RPL Path's semi-finals; the
        # final waits for both path finals
        n0, n1, n2 = (st.slots() for st in comp.stages[:3])
        t = comp.targets
        groups = pick_days(t[:n0], g.year, exclude, busy)
        rpl = pick_days(t[n0:n0 + n1], g.year, exclude, busy, max(groups) + timedelta(GAP))
        reg: list[date] = []
        for j, target in enumerate(t[n0 + n1:n0 + n1 + n2]):
            floor = reg[-1] + timedelta(GAP) if reg else rpl[min(1, n1 - 1)] + timedelta(GAP)
            if j == 2 and n1 > 3:
                floor = max(floor, rpl[3] + timedelta(GAP))
            reg += pick_days([target], g.year, exclude, busy, floor)
        final = pick_days(t[n0 + n1 + n2:], g.year, exclude, busy, max(rpl + reg) + timedelta(GAP))
        dates = groups + rpl + reg + final
    else:
        dates = pick_days(comp.targets, g.year, exclude, busy)
    comp.assign_dates(dates)


def _busy(g, comp) -> set:
    """Days within two of a matchday of a league (or state league) that has clubs in the cup."""
    entrants = set(comp.clubs)
    for st in comp.stages:
        for e in getattr(st, "entries", []) or []:
            entrants.update(c for c in e if not c.startswith("?"))
    out = set()
    for cid, other in g.comps.items():
        if other is comp or other.kind not in ("league", "state") or not entrants & set(other.clubs):
            continue
        for ds in other.dates:
            for d in ds or []:
                if d:
                    out.update(d + timedelta(k) for k in range(-(MIN_GAP - 1), MIN_GAP))
    return out


def _cup_days(g, comp) -> set:
    """Days within two of a match day of the country's cups already dated that share clubs with this one: never
    used (two cups cannot push each other aside, so the Supercopa keeps clear of the Copa del Rey)."""
    entrants = set(comp.clubs)
    out = set()
    for cid, other in g.comps.items():
        if other is comp or other.kind != "cup" or cid not in CUPS or not entrants & set(other.clubs):
            continue
        for ds in other.dates:
            for d in ds or []:
                if d:
                    out.update(d + timedelta(k) for k in range(-(MIN_GAP - 1), MIN_GAP))
    return out


def mine(g) -> dict:
    """The national cups of this game: the men's, or in a women's career the women's."""
    from .women import women
    w = women(g)
    return {k: v for k, v in CUPS.items() if k.startswith("W-") == w}


def build_all(g) -> dict:
    out = {}
    for cup_id, spec in mine(g).items():
        if not any(info.country == spec["country"] and info.kind == "league" for info in g.w.comps.values()):
            continue
        comp = build(g, cup_id, spec)
        if comp is not None:
            out[cup_id] = comp
    return out


def is_cup(cid: str) -> bool:
    return cid.split("#")[0] in CUPS


# ------------------------------------------------------------------------------------------------ worth
LEAGUE_CUPS = {"W-ENG-LC", "ENG-EFL", "POR-TL", "SCO-LC", "JPN-LC"}
SUPER_CUPS = {"ESP-SUP"}
# prize money for the winner (EUR, the competition's own money; gate receipts come with each home match)
PRIZE = {"W-ENG-FAC": 0.5e6, "W-ENG-LC": 0.1e6, "W-GER-POK": 0.15e6, "W-ESP-CDR": 0.1e6, "W-FRA-CDF": 0.1e6,
         "W-ITA-CI": 0.1e6, "W-NED-KNVB": 0.05e6, "W-SWE-CUP": 0.05e6, "W-NOR-CUP": 0.05e6, "W-JPN-EC": 0.05e6,
         "W-BRA-CUP": 0.2e6, "ENG-FAC": 4e6, "ESP-CDR": 2e6, "GER-POK": 4.5e6, "ITA-CI": 5e6, "FRA-CDF": 1.5e6, "POR-TP": 1.2e6,
         "NED-KNVB": 1e6, "BEL-CUP": 0.6e6, "TUR-CUP": 2e6, "RUS-CUP": 1e6, "SCO-SC": 0.6e6, "SUI-CUP": 0.6e6,
         "KSA-KC": 2.5e6, "ARG-CUP": 1.2e6, "USA-USOC": 0.55e6, "JPN-EC": 0.9e6, "CHN-FAC": 1e6,
         "ENG-EFL": 0.5e6, "POR-TL": 1e6, "SCO-LC": 0.3e6, "JPN-LC": 0.9e6, "ESP-SUP": 3e6}


def prize(cid: str) -> float:
    if cid == "BRA-CUP" or cid not in CUPS:
        return 0.0
    return PRIZE.get(cid, 0.3e6)


def title_points(cid: str) -> float:
    """What winning the cup is worth to a club's name: a share of its country's top league."""
    from .exposure import TOP_LEAGUE_PRESTIGE
    if cid not in CUPS or cid == "BRA-CUP":
        return 0.0
    if cid.startswith("W-"):
        from .exposure import W_PRESTIGE
        base = W_PRESTIGE.get("W-" + cid.split("-")[1] + "-1", 40)
    else:
        base = TOP_LEAGUE_PRESTIGE.get(CUPS[cid]["country"], 40)
    return round(base * (0.25 if cid in SUPER_CUPS else 0.35 if cid in LEAGUE_CUPS else 0.6), 1)


# ------------------------------------------------------------------------------------------------ mid-season
MIDSEASON = ("ESP-CDR", "ESP-SUP")      # added to a season drawn before they existed (the user's 2039 save)


def add_midseason(g, ids=MIDSEASON) -> list[str]:
    """A season drawn before these cups existed gets them when the save is loaded: each is built as at the start
    of the season; the rounds already past are played at once among the other clubs; the round where the user's
    club enters, and every round after it, is dated from tomorrow on if its day has gone. Returns the cups added."""
    from . import intl, spacing
    if not getattr(g, "comps", None) or g.date.month == 12 or g.season_over():
        return []
    if ids is MIDSEASON:
        ids = [c for c in ids if c in mine(g)]
    added = []
    for cid in ids:
        spec = CUPS[cid]
        if cid in g.comps or spec.get("special") or \
                not any(info.country == spec["country"] and info.kind == "league" and k in g.comps
                        for k, info in g.w.comps.items()):
            continue
        comp = build(g, cid, spec)
        if comp is None:
            continue
        exclude = intl.club_exclude(g, cid, "cup", intl.comp_conf(g, cid, comp)) | _cup_days(g, comp)
        busy = _busy(g, comp)
        dates = pick_days(comp.targets, g.year, exclude, busy)
        st = comp.stages[-1]
        enter = next((r for r, e in enumerate(st.entries) if g.user in e), None)
        if enter is not None and len(comp.stages) == 1:
            k = sum(st.rules[r].get("legs", 1) for r in range(enter))
            if dates[k] <= g.date:
                gone = {g.date - timedelta(i) for i in range(400)}
                dates = dates[:k] + pick_days(comp.targets[k:], g.year, set(exclude) | gone, busy)
        comp.assign_dates(dates)
        g.comps[cid] = comp
        while True:                      # the rounds already past
            past = [f for f in comp.fixtures if not f.played and f.date < g.date]
            if not past or any(g.user in (f.home, f.away) for f in past):
                break
            for f in past:
                g.play(comp, f)
            comp.after_matches()
        added.append(cid)
    if added:
        spacing.resolve(g)
        names = " and the ".join(CUPS[c]["name"] for c in added)
        his = [CUPS[c]["name"] for c in added if g.user in g.comps[c].clubs]
        from . import messages
        messages.note(g, "competitions", f"the {names} join this season's calendar"
                      + (f"; {g.w.clubs[g.user].name} are in the {' and the '.join(his)}." if his else "."),
                      subject="New cups this season")
    return added
