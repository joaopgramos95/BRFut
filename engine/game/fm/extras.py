"""Optional tournaments: competitions that no longer exist, brought back with the rules of their last edition, and
invented ones. A career plays them when the box is ticked on New game (or later, on the season-break card); before
each season the manager picks which of them the new season has.

  City cups ("São Paulo Cup", "London Cup", ...): the clubs of one city, for every city with at least four
      in the game; some take in the metropolitan area where the city alone has too few clubs (CITIES).
      Groups of three or four (single round robin), the top two (and the best thirds where that makes the knockout
      whole) into single-match knockout rounds, straight to penalties; a city of four to six clubs plays one group
      (the top two of four, the top four of five or six, go through). A club may send its U20 side: AI clubs in a
      continental cup do; the manager decides for his own club.
  Copa Sul-Minas (last edition 2002): 16 clubs, four each of Santa Catarina, Rio Grande do Sul, Paraná and Minas
      Gerais; a single round robin, the top four into two-legged semi-finals (1st v 4th, 2nd v 3rd) and a two-legged
      final, a tie level on aggregate decided on penalties.
  Torneio Rio-São Paulo (last edition 2002): 16 clubs, seven of Rio de Janeiro and nine of São Paulo; the same
      format (the 2002 tie-break by fair play is replaced by penalties).
  Copa Mercosul (last edition 2001): 20 clubs, Brazil 7, Argentina 6, Chile 3, Paraguay 2, Uruguay 2; five groups
      of four (double round robin), the group winners and the three best runners-up into two-legged quarter-finals,
      semi-finals and final, penalties on a level aggregate.
  Copa CONMEBOL (last edition 1999): 16 clubs that are not in this season's Libertadores or Sul-Americana: Brazil
      4, Argentina, Colombia and Uruguay 2, Venezuela, Ecuador, Peru, Paraguay, Bolivia and Chile 1 (places a
      country cannot fill go to the others); two-legged knockout from the round of 16, penalties.
  UEFA Intertoto Cup (last edition 2008): 50 clubs of the UEFA countries (one per country, more for the bigger
      ones, the best-placed not in a UEFA competition); three two-legged rounds (28 clubs in the first, 18 more in
      the second, 6 more in the third); the 11 third-round winners are the Intertoto Cup winners. (In 2008 they
      went on to the UEFA Cup, which the game's league phase, drawn in January, cannot take in: here the title is
      the end of it.) Played in February and March, the game's pre-season.
  EFL Trophy (2025-26 rules; it still exists, but the game did not have it): the 48 clubs of League One and League
      Two and 16 Premier League academy sides (here the U20 sides of the 16 strongest Premier League clubs); 16 groups
      of four, one academy side in each, single round robin, a draw goes to penalties for a bonus point (3 for a
      win, 2 for a shoot-out win, 1 for a shoot-out loss); the top two into single-match rounds from the round of
      32, straight to penalties; the final at Wembley. (The real groups and early rounds are regional.)
  State Champions Trophy (invented): drawn when the state championships are over (April), played alongside
      the Série A: 48 clubs of every state, the seats by the strength of each state championship (every state at
      least one; with the 2027 squads São Paulo 7 or 8, Rio 5, Paraná, Minas and Rio Grande do Sul 2 or 3, Bahia,
      Ceará, Goiás, Santa Catarina and Pernambuco about 2); the state champions first, then the winners of the state's other trophies (Taça Guanabara and
      Taça Rio in Rio, the Troféu do Interior in São Paulo, the Troféu Inconfidência in Minas, the Campeão do
      Interior in Rio Grande do Sul), then by the final table. Twelve groups of four (single round robin), the top
      two and the eight best thirds into a 32-club knockout (single matches to the quarter-finals, two-legged
      semi-finals and final).
  FIFA Confederations Cup (last edition 2017): in the June before a World Cup, eight national teams: the next
      World Cup's host, the world champion and the latest champions of Europe, South America, Africa, Asia, North
      America (the Gold Cup) and Oceania (the best OFC nation: the game has no Nations Cup); two groups of four,
      semi-finals and final (the 2017 third-place match is not played). All club football stops for it, from the
      day the players join (1 June) to the final, as for a World Cup.

Calendar. The dates here are where the matches would like to be; fm/extraspacing.py then moves each one as far from
its clubs' regular matches as the calendar allows, never onto the same day while another day is open. The regular
matches never move for them. A club may stay out of a cup, or send its second team or U20 side (fm/entries.py). An AI club that has another match within two
days fields the players outside its usual eleven. Juniors who play for a U20 side here are looked after as in a U20
match (energy, injuries, minutes, U20 statistics).
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from . import cups as C
from .competition import (Competition, CupCompetition, CupStage, round_robin, KnockoutStage, RoundRobinStage, ShootoutGroups, chunk_groups,
                          normalise_cup)

PREFIX = "X-"
KIND = "extra"

CATALOG = [
    ("city", "City cups", "One cup for each city with at least four clubs, some with their suburbs "
                          "(groups, then knockout). Clubs may send their U20 sides."),
    ("inicio", "Torneio Início", "Rio de Janeiro · 20 min"),
    ("sulminas", "Copa Sul-Minas", "Santa Catarina, Rio Grande do Sul, Paraná and Minas Gerais: 16 clubs, as in 2002."),
    ("riosp", "Torneio Rio-São Paulo", "Seven clubs of Rio and nine of São Paulo, as in 2002."),
    ("mercosul", "Copa Mercosul", "20 clubs of Brazil, Argentina, Chile, Paraguay and Uruguay, as in 2001."),
    ("conmebol", "Copa CONMEBOL", "16 South American clubs outside the Libertadores and Sul-Americana, as in 1999."),
    ("intertoto", "UEFA Intertoto Cup", "50 European clubs outside the UEFA competitions, three two-legged rounds, "
                                        "11 winners, as in 2008."),
    ("supercopa", "Supercopa Libertadores", "17 past winners of the Libertadores: a preliminary group, four groups "
                                            "of four, two-legged semi-finals and final, as in 1997."),
    ("cwc", "UEFA Cup Winners' Cup", "Last season's national cup winners of Europe and the holders, two-legged "
                                     "rounds and a one-match final, as in 1998-99."),
    ("efl", "EFL Trophy", "League One and League Two with 16 Premier League academy sides (2025-26 rules)."),
    ("states", "State Champions Trophy", "Invented: 48 clubs of every Brazilian state, drawn in April, played "
                                         "alongside the Série A."),
    ("confed", "FIFA Confederations Cup", "Eight national teams in the June before a World Cup, as in 2017."),
]
KEYS = [k for k, _, _ in CATALOG]

# ------------------------------------------------------------------------------------------------ the cities
# (country, Brazilian state or None, city, clubs by their names in the world). "metro": the metropolitan area
# stands in (the city alone has too few clubs in the game).
CITIES = [
    ("Brazil", "SP", "São Paulo", ["Corinthians", "Palmeiras", "São Paulo", "Portuguesa", "Juventus-SP", "Nacional-SP",
                                   "Barcelona Esportivo"]),
    ("Brazil", "RJ", "Rio de Janeiro", ["Flamengo", "Fluminense", "Botafogo", "Vasco", "America-RJ", "Bangu",
                                        "Madureira", "Bonsucesso", "Olaria", "São Cristóvão", "Portuguesa-RJ",
                                        "Campo Grande-RJ", "Santa Cruz-RJ", "7 de Abril", "FC Rio de Janeiro"]),
    ("Brazil", "MG", "Belo Horizonte", ["Atlético-MG", "Cruzeiro", "América-MG", "Villa Nova-MG", "Betim Futebol", "Coimbra-MG",
                                        "Venda Nova", "Siderúrgica"]),
    ("Brazil", "RS", "Porto Alegre", ["Grêmio", "Internacional-RS", "São José-RS", "Aimoré", "Novo Hamburgo", "Futebol Com Vida",
                                       "EC Novo Horizonte"]),
    ("Brazil", "PR", "Curitiba", ["Athletico-PR", "Coritiba", "Paraná", "Patriotas-PR", "São Joseense", "Araucária EC"]),
    ("Brazil", "BA", "Salvador", ["Bahia", "Vitória", "Galícia", "SSA FC", "Leônico", "Redenção-BA"]),
    ("Brazil", "PE", "Recife", ["Sport", "Náutico", "Santa Cruz", "América-PE", "Íbis", "Santa Fé-PE", "Retrô FC",
                                 "Jaguar", "Guarany-PE", "Ferroviário do Cabo", "Ipojuca"]),
    ("Brazil", "CE", "Fortaleza", ["Ceará", "Fortaleza", "Ferroviário", "Floresta-CE", "Atlético Cearense"]),
    ("Brazil", "GO", "Goiânia", ["Goiás", "Atlético-GO", "Vila Nova", "Goiânia", "Aparecidense", "Trindade", "Inhumas"]),
    ("Brazil", "PA", "Belém", ["Paysandu", "Remo", "Tuna Luso", "Santa Rosa"]),
    ("Brazil", "AM", "Manaus", ["Amazonas", "Manaus FC", "Nacional-AM", "Fast Clube", "Manauara EC", "CDC da Amazônia",
                                 "Cliper", "Alvorada"]),
    ("Brazil", "DF", "Brasília", ["Brasiliense", "Gama", "Ceilândia", "Real Brasília", "Capital CF", "Sobradinho",
                                  "Paranoá", "Samambaia", "Taguatinga", "Canaã", "Legião", "Brasília", "ARUC",
                                  "Candango EC"]),
    ("Brazil", "RN", "Natal", ["ABC", "América-RN", "Alecrim", "Santa Cruz de Natal", "QFC"]),
    ("Brazil", "MA", "São Luís", ["Sampaio Corrêa", "Moto Club", "Maranhão", "IAPE", "Lago Verde", "Expressinho",
                                  "São Luís FC", "Tupan", "Americano-MA"]),
    ("Brazil", "PI", "Teresina", ["River-PI", "Flamengo-PI", "Fluminense-PI", "Piauí", "Teresina EC",
                                  "Atlético Piauiense"]),
    ("Brazil", "MT", "Cuiabá", ["Cuiabá", "Mixto", "Atlético-MT", "CEOV Operário", "Uirapuru", "Paulistano-MT", "Ação"]),
    ("Brazil", "ES", "Vitória", ["Vitória-ES", "Desportiva Ferroviária", "Rio Branco-ES", "Vilavelhense", "Serra",
                                  "Porto Vitória", "Doze", "EC Tupy", "GEL"]),
    ("England", None, "London", ["Arsenal", "Chelsea", "Tottenham Hotspur", "West Ham United", "Fulham",
                                 "Crystal Palace", "Brentford", "Queens Park Rangers", "Millwall", "Charlton Athletic",
                                 "AFC Wimbledon", "Leyton Orient", "Barnet", "Bromley", "Sutton United",
                                 "AFC Hornchurch", "Wealdstone", "Dagenham & Redbridge", "Hampton & Richmond"]),
    ("Spain", None, "Madrid", ["Real Madrid", "Atlético Madrid", "Rayo Vallecano", "Getafe", "Leganés",
                               "AD Alcorcón", "Rayo Majadahonda"]),
    ("Portugal", None, "Lisbon", ["Benfica", "Sporting CP", "Casa Pia", "Estrela", "Estoril", "Alverca", "Belenenses",
                                  "Atlético CP"]),
    ("Argentina", None, "Buenos Aires", ["Boca Juniors", "River Plate", "San Lorenzo", "Huracán", "Vélez Sarsfield",
                                         "Argentinos Juniors", "Ferro Carril Oeste", "All Boys", "Atlanta",
                                         "Barracas Central", "Defensores de Belgrano", "Nueva Chicago",
                                         "Deportivo Riestra", "San Telmo"]),
    ("Uruguay", None, "Montevideo", ["Peñarol", "Nacional", "Defensor Sporting", "Danubio", "Montevideo Wanderers",
                                     "Liverpool", "Cerro", "Racing (Montevideo)", "Progreso", "Albion FC",
                                     "Central Español Fútbol Club", "Boston River", "Montevideo City Torque"]),
    ("Chile", None, "Santiago", ["Colo Colo", "Universidad de Chile", "Universidad Católica", "Audax Italiano",
                                 "Palestino", "Unión Española", "Deportes Recoleta"]),
    ("Peru", None, "Lima", ["Alianza Lima", "Universitario", "Sporting Cristal", "Sport Boys"]),
    ("Colombia", None, "Bogotá", ["Millonarios", "Independiente Santa Fe", "Internacional de Bogotá",
                                  "Fortaleza CEIF", "Tigres FC", "Bogotá FC", "Real Cundinamarca"]),
    ("Paraguay", None, "Asunción", ["Club Olimpia", "Cerro Porteño", "Libertad", "Guaraní", "Nacional Asunción",
                                    "Sportivo Trinidense", "Rubio Ñú", "Deportivo Recoleta", "Sportivo Ameliano"]),
    ("Mexico", None, "Mexico City", ["América", "Cruz Azul", "Pumas UNAM", "Atlante"]),
    ("Russia", None, "Moscow", ["CSKA Moscow", "Dinamo Moscow", "Lokomotiv Moscow", "Spartak Moscow", "Rodina Moscow"]),
    ("Egypt", None, "Cairo", ["Al Ahly", "Zamalek", "Al Mokawloon Al Arab", "Pyramids", "Ceramica Cleopatra"]),
    ("Saudi Arabia", None, "Riyadh", ["Al Hilal", "Al Nassr", "Al Shabab", "Al Riyadh", "Al Diriyah"]),
    ("Qatar", None, "Doha", ["Al-Sadd", "Al-Duhail", "Al-Gharafa", "Al-Rayyan", "Qatar SC", "Al-Arabi", "Al-Ahli",
                              "Al-Sailiya"]),
    # added on 2026-12-27: every other city with four clubs in the game, then those that have four with their suburbs
    ("Brazil", "AP", "Macapá", ["Trem", "Oratório", "Santos-AP", "São José-AP", "Ypiranga-AP", "Portuguesa-AP",
                                "Rio Norte", "Cruzeiro-AP", "São Paulo-AP", "Canário", "Lagoa", "Latitude Zero",
                                "Renovação", "Macapá", "Cristal"]),
    ("Brazil", "AC", "Rio Branco", ["Rio Branco-AC", "Atlético-AC", "Galvez EC", "Independência-AC", "Santa Cruz-AC",
                                    "Andirá-AC", "São Francisco FC"]),
    ("Brazil", "RR", "Boa Vista", ["São Raimundo-RR", "Baré", "GAS", "Atlético Roraima", "Monte Roraima"]),
    ("Brazil", "RO", "Porto Velho", ["Gazin Porto Velho EC", "Genus", "Rondoniense", "Barcelona-RO"]),
    ("Brazil", "MS", "Campo Grande", ["Operário-MS", "Comercial-MS", "FC Pantanal", "Campo Grande-MS", "Taveirópolis",
                                      "União-MS"]),
    ("Brazil", "TO", "Palmas", ["Palmas", "Capital FC", "Batalhão", "São José-TO", "Araguaia de Palmas",
                                "União de Palmas", "Taquarussú"]),
    ("Iceland", None, "Reykjavík", ["Víkingur Reykjavík", "KR Reykjavík", "Valur", "Fram Reykjavík", "Fylkir",
                                    "Þróttur Reykjavík", "ÍR Reykjavík", "Leiknir Reykjavík"]),
    ("Madagascar", None, "Antananarivo", ["Elgeco Plus", "CFFA Andoharanofotsy", "COSFA", "Mama FCA", "USCA Foot",
                                          "AS Adema", "JET Kintana"]),
    ("Argentina", None, "Córdoba", ["Belgrano (Córdoba)", "Instituto (Córdoba)", "Racing (Córdoba)",
                                    "Talleres (Córdoba)"]),
    ("Colombia", None, "Cali", ["América de Cali", "Deportivo Cali", "Boca Juniors de Cali", "Atlético FC"]),
    ("Turkey", None, "Istanbul", ["Galatasaray", "Fenerbahce", "Besiktas", "Istanbul Basaksehir", "Kasimpasa",
                                  "Eyupspor", "Fatih Karagümrük", "İstanbulspor", "Esenler Erokspor", "Sarıyer",
                                  "Ümraniyespor", "Pendikspor"]),
    ("Serbia", None, "Belgrade", ["Red Star Belgrade", "Partizan", "Čukarički", "OFK Beograd", "IMT", "Zemun"]),
    ("Hungary", None, "Budapest", ["Ferencváros", "Újpest", "MTK", "Honvéd", "Vasas"]),
    ("Sweden", None, "Gothenburg", ["BK Häcken", "GAIS", "IFK Göteborg", "Örgryte IS"]),
    ("United Arab Emirates", None, "Dubai", ["Shabab Al-Ahli", "Al-Wasl", "Al-Nasr", "Dubai United"]),
    ("Saudi Arabia", None, "Al-Hasa", ["Al Fateh", "Al Adalah", "Hajer", "Al Jeel"]),
    ("Senegal", None, "Dakar", ["ASC Jaraaf", "Génération Foot", "US Gorée", "AS Douanes"]),
    ("New Zealand", None, "Auckland", ["Auckland City", "Auckland United", "Birkenhead United", "Eastern Suburbs",
                                       "East Coast Bays", "Fencibles United"]),
    ("Brazil", "SP", "ABC Paulista", ["Santo André", "São Caetano", "São Bernardo", "EC São Bernardo", "EC Água Santa",
                                       "Mauá", "Grêmio Mauaense"]),
    ("England", None, "Manchester", ["Manchester City", "Manchester United", "Bolton Wanderers", "Stockport County",
                                     "Salford City", "Oldham Athletic", "Rochdale", "Altrincham", "Radcliffe"]),
    ("England", None, "Birmingham", ["Aston Villa", "Birmingham City", "Wolverhampton Wanderers",
                                     "West Bromwich Albion", "Walsall", "Solihull Moors"]),
    ("England", None, "Liverpool", ["Liverpool", "Everton", "Tranmere Rovers", "Marine"]),
    ("Portugal", None, "Porto", ["FC Porto", "Salgueiros", "Leixões", "Leça", "Maia Lidador", "Sousense"]),
    ("Portugal", None, "Funchal", ["Maritimo", "C.D. Nacional", "Machico", "Camacha"]),
    ("Greece", None, "Athens", ["Olympiacos", "Panathinaikos", "AEK Athens", "APS Atromitos Athinon", "AE Kifisia"]),
    ("France", None, "Paris", ["Paris Saint-Germain", "Paris FC", "Red Star FC 93", "Paris 13 Atlético", "FC Versailles"]),
    ("Spain", None, "Barcelona", ["Barcelona", "Espanyol", "CE Europa", "UE Sant Andreu", "CD Sabadell"]),
    ("Sweden", None, "Stockholm", ["AIK", "Djurgårdens IF", "Hammarby IF", "IF Brommapojkarna"]),
    ("Denmark", None, "Copenhagen", ["FC København", "Brøndby IF", "FC Nordsjælland", "Lyngby"]),
    ("Romania", None, "Bucharest", ["FCSB", "FC Dinamo București", "FC Rapid București", "FC Voluntari"]),
    ("Croatia", None, "Zagreb", ["Dinamo Zagreb", "NK Lokomotiva Zagreb", "NK Rudeš", "HNK Gorica"]),
    ("Israel", None, "Tel Aviv", ["Maccabi Tel-Aviv", "Hapoel Tel-Aviv", "Maccabi Petach-Tikva", "Hapoel Petach-Tikva",
                                  "Hapoel Ramat-Gan"]),
    ("Bolivia", None, "La Paz", ["Bolívar", "The Strongest", "ABB", "Always Ready"]),
    ("Argentina", None, "Mendoza", ["Independiente Rivadavia", "Gimnasia (Mendoza)", "Godoy Cruz Antonio Tomba",
                                    "Deportivo Maipú"]),
    # added later on 2026-12-27, when the lower state divisions came in: more metropolitan areas and conurbations
    ("Brazil", "RJ", "Baixada Fluminense", ["Nova Iguaçu", "Duque de Caxias", "Audax Rio", "Nova Cidade",
                                            "Univassouras Artsul", "Belford Roxo"]),
    ("Brazil", "SP", "Campinas", ["Guarani-SP", "Ponte Preta", "Primavera", "Rio Branco-SP", "União Barbarense",
                                  "Paulinense", "Paulínia FU"]),
    ("Brazil", "SP", "Piracicaba", ["XV de Piracicaba", "Inter de Limeira", "Velo Clube", "Capivariano", "Rio Claro",
                                    "União São João", "Independente de Limeira"]),
    ("Brazil", "SP", "São José do Rio Preto", ["Mirassol", "Rio Preto", "América-SP", "Riopretano"]),
    ("Brazil", "SP", "Alto Tietê", ["Guarulhos", "Flamengo-SP", "União Mogi", "ECUS", "Itaquaquecetuba Athletico"]),
    ("Brazil", "RS", "Caxias do Sul", ["Juventude", "Caxias", "Esportivo", "Brasil de Farroupilha", "APAFUT"]),
    ("Brazil", "RS", "Pelotas", ["GE Brasil", "Pelotas", "São Paulo-RS", "Rio Grande", "Farroupilha",
                                 "FC Riograndense"]),
    ("Brazil", "SC", "Joinville", ["Joinville", "Fluminense de Joinville", "Nação", "SC Jaraguá", "Juventus Jaraguá"]),
    ("Brazil", "SE", "Aracaju", ["Confiança", "Sergipe", "Falcon FC", "Socorrense", "Socorro", "Desportiva Aracaju",
                                 "Barra-SE"]),
    ("Brazil", "AL", "Maceió", ["CRB", "CSA", "Desportivo Aliança", "São Domingos-AL"]),
    ("Brazil", "PB", "João Pessoa", ["Botafogo-PB", "Auto Esporte", "Santa Rita-PB", "Spartax", "São Paulo Crystal"]),
    ("Brazil", "CE", "Cariri", ["Icasa", "Guarani de Juazeiro", "Cariri FC", "Crato", "Barbalha"]),
    ("Argentina", None, "Greater Buenos Aires", ["Racing Club", "Independiente", "Lanús", "Banfield", "Platense",
                                                 "Tigre", "Quilmes", "Defensa y Justicia", "Chacarita Juniors",
                                                 "Almirante Brown", "Los Andes", "Temperley", "Deportivo Morón",
                                                 "Estudiantes (Buenos Aires)", "Almagro", "San Miguel",
                                                 "Tristán Suárez", "Colegiales", "Acassuso", "Midland"]),
    ("Colombia", None, "Medellín", ["Atlético Nacional", "Independiente Medellín", "Envigado", "Itagüí Leones"]),
    ("Ecuador", None, "Quito", ["LDU", "Independiente del Valle", "Universidad Católica del Ecuador", "Aucas"]),
    ("England", None, "Newcastle", ["Newcastle United", "Sunderland", "Gateshead", "South Shields", "Hebburn Town"]),
    ("England", None, "Sheffield", ["Sheffield United", "Sheffield Wednesday", "Barnsley", "Rotherham United",
                                    "Doncaster Rovers"]),
    ("England", None, "Leeds", ["Leeds United", "Huddersfield Town", "Bradford City", "FC Halifax Town"]),
    ("Scotland", None, "Glasgow", ["Celtic", "Rangers", "St Mirren", "Motherwell"]),
    ("Germany", None, "Ruhr", ["Borussia Dortmund", "Schalke 04", "VfL Bochum", "MSV Duisburg", "Rot-Weiss Essen"]),
    ("Germany", None, "Cologne", ["FC Cologne", "Bayer Leverkusen", "Viktoria Köln", "SC Fortuna Köln"]),
    ("Italy", None, "Milan", ["Internazionale", "AC Milan", "Monza", "Giana Erminio", "Alcione"]),
    ("Italy", None, "Rome", ["AS Roma", "Lazio", "Guidonia Montecelio", "Ostiamare"]),
    ("Italy", None, "Naples", ["Napoli", "Juve Stabia", "Giugliano", "Sorrento", "Savoia"]),
    ("Portugal", None, "Santa Maria da Feira", ["Feirense", "Lusitânia Lourosa", "São João de Ver", "União de Lamas"]),
    ("Morocco", None, "Rabat", ["AS FAR Rabat", "Fath Union Sport", "Union Touarga Sport", "Wydad Sportive Témara"]),
    ("Japan", None, "Tokyo", ["FC Tokyo", "Tokyo Verdy 1969", "Machida Zelvia", "Kawasaki Frontale",
                              "Yokohama F. Marinos", "Urawa Red Diamonds", "Kashiwa Reysol",
                              "JEF United Ichihara-Chiba"]),
    ("South Korea", None, "Seoul", ["FC Seoul", "FC Anyang", "Incheon United", "Bucheon FC 1995"]),
]
METRO = {"Belo Horizonte", "Porto Alegre", "Curitiba", "Recife", "Goiânia", "Cuiabá", "Vitória", "Madrid", "Lisbon",
         "Lima", "Cairo", "Riyadh", "Doha", "ABC Paulista", "Manchester", "Birmingham", "Liverpool",
         "Porto", "Funchal", "Athens", "Paris", "Barcelona", "Stockholm", "Copenhagen", "Bucharest",
         "Zagreb", "Tel Aviv", "La Paz", "Mendoza", "Baixada Fluminense", "Campinas", "Piracicaba",
         "São José do Rio Preto", "Alto Tietê", "Caxias do Sul", "Pelotas", "Joinville", "Aracaju",
         "Maceió", "João Pessoa", "Cariri", "Greater Buenos Aires", "Medellín", "Quito", "Newcastle",
         "Sheffield", "Leeds", "Glasgow", "Ruhr", "Cologne", "Milan", "Rome", "Naples",
         "Santa Maria da Feira", "Rabat", "Tokyo", "Seoul"}
MIN_CITY = 4
# the state trophies that qualify for the State Champions Trophy (besides the state title): (state, suffix, name,
# rule for PhasedLeague.title_winner)
SP_OUT = {"Corinthians", "Palmeiras", "São Paulo", "Portuguesa", "Juventus-SP", "Nacional-SP", "Santos"}
RS_OUT = {"Grêmio", "Internacional-RS", "São José-RS"}


# ------------------------------------------------------------------------------------------------ state
def state(g) -> dict:
    s = getattr(g, "extras", None)
    if s is None:
        s = g.extras = {}
    for k, v in (("on", False), ("season", list(KEYS)), ("next", None), ("u20", []), ("year", None)):
        if k not in s:
            s[k] = list(v) if isinstance(v, list) else v
    return s


def active(g, key: str) -> bool:
    s = state(g)
    return bool(s["on"]) and key in s["season"]


def is_extra(cid) -> bool:
    return isinstance(cid, str) and cid.startswith(PREFIX)


def status(g) -> dict:
    s = state(g)
    nxt = s["next"] if s["next"] is not None else s["season"]
    return {"on": s["on"], "season": list(s["season"]), "next": list(nxt), "year": g.year,
            "catalog": [{"id": k, "name": n, "desc": d} for k, n, d in CATALOG]}


def choose(g, on=None, nxt=None):
    """The season-break card: switch the optional tournaments on or off for the career, and pick next season's."""
    s = state(g)
    if on is not None:
        s["on"] = bool(on)
    if nxt is not None:
        s["next"] = [k for k in KEYS if k in nxt]
    from . import challenges
    if (challenges.active(g) or {}).get("id") in challenges.CITY_CUPS:          # the challenge is about them: they stay
        s["on"] = True
        s["next"] = [k for k in KEYS if k == "city" or k in (s["season"] if s["next"] is None else s["next"])]


def setup(g, on: bool, keys=None):
    """New game: the box ticked, every optional tournament this season (or only `keys`)."""
    s = state(g)
    s["on"] = bool(on)
    s["season"] = list(keys or KEYS)
    from . import entries
    if on:
        entries.reset(g)                   # the federation cups had been answered without the optional ones
        season_start(g)
        from . import cupgoals, extraspacing, regional
        regional.redraw(g)                 # a club that got an international cup leaves the regional one
        entries.settle(g)
        _confed(g, clear=True)
        extraspacing.space(g, news=False)
        cupgoals.sync(g)
    entries.announce(g)


# ------------------------------------------------------------------------------------------------ helpers
def _clubs(g):
    from . import reserves
    return [c for c in g.w.clubs.values() if not c.id.startswith("NAT:") and not reserves.is_reserve(g.w, c.id)]


def _seeded(g, ids):
    from .world import seeded
    return seeded(g.w, [c for c in dict.fromkeys(ids) if c in g.w.clubs])


def _tier_of(g) -> dict:
    """Each Brazilian club's national division (1-4, or 5 with the optional Série E), else 6."""
    out = {}
    for t, cid in enumerate(("BRA-A", "BRA-B", "BRA-C", "BRA-D", "BRA-E"), 1):
        for c in g.members.get(cid, []):
            out.setdefault(c, t)
    return out


def _state_order(g, uf: str, skip=()) -> list[str]:
    """A state's clubs (but those in skip), best first: by national division, then by last season's state first division table."""
    tier = _tier_of(g)
    first = f"BRA-{uf}-1"
    rank = {c: i for i, c in enumerate(g.ranking(first))} if first in g.members else {}
    clubs = [c.id for c in _clubs(g) if c.country == "Brazil" and c.state == uf and c.id not in skip]
    return sorted(clubs, key=lambda c: (tier.get(c, 6), rank.get(c, 999), -g.w.clubs[c].reputation))


def _top_league(g, country: str) -> Optional[str]:
    best = None
    for cid, info in g.w.comps.items():
        if info.country == country and info.kind == "league" and cid in g.members:
            if best is None or (info.tier or 9) < (g.w.comps[best].tier or 9):
                best = cid
    return best


def _league_order(g, country: str, skip=()) -> list[str]:
    from . import reserves
    lg = _top_league(g, country)
    if not lg:
        return []
    return [c for c in g.ranking(lg) if c in g.w.clubs and c not in skip and not reserves.is_reserve(g.w, c)]


def _continental(g) -> set:
    return {c for k in C.CONT_COMPS if k in g.comps for c in g.comps[k].clubs}


def _ko_names(q: int) -> list[str]:
    names, n = [], 1
    while n < q:
        n *= 2
        names.append({2: "Final", 4: "Semi-finals", 8: "Quarter-finals"}.get(n, f"Round of {n}"))
    return list(reversed(names))


def _rounds(q: int, legs: list[int], et=False, host="higher", draw="seeded", neutral_final=False) -> list[dict]:
    names = _ko_names(q)
    legs = ([legs[0]] * len(names) + legs)[-len(names):] if legs else [1] * len(names)
    out = []
    for i, nm in enumerate(names):
        last = i == len(names) - 1
        out.append(dict(name=nm, when="01-01", legs=legs[i], when2=None, et=et, host=host, draw=draw,
                        neutral=bool(last and neutral_final and legs[i] == 1)))
    return out


def _comp(g, cid, name, country, stages, clubs, youth=()) -> CupCompetition:
    comp = CupCompetition(cid, name, country, list(clubs), stages, [])
    comp.kind = KIND
    comp.youth = set(youth)
    return comp


def _groups_cup(g, cid, name, country, ordered, size, group_legs, adv, ko_legs, et=False, neutral_final=False,
                shootout=False, fill=True, youth=(), groups=None):
    """Groups (best-first pots), then a CupStage seeded by the group results. fill: the best of the next place
    go through too where that makes the knockout a power of two."""
    rank = {c: i for i, c in enumerate(ordered)}
    tier = {c: 1 for c in ordered}
    groups = groups or chunk_groups(list(ordered), size, pots=True)
    n = len(groups)
    q = adv * n
    extra = 0
    if fill and n > 1:
        p = 1
        while p < q:
            p *= 2
        if 0 < p - q <= n and all(len(x) > adv for x in groups):
            extra = p - q
    q += extra
    cls = ShootoutGroups if shootout else RoundRobinStage
    gst = cls("Group stage" if n > 1 else "League", groups, group_legs, advance=adv, best_extra=extra)
    if n == 1:
        gst.name = "League" if adv > 2 else "Group stage"
    rounds = _rounds(q, ko_legs, et=et, neutral_final=neutral_final)
    entries = [[f"?{i}" for i in range(q)]] + [[] for _ in rounds[1:]]
    rounds, entries, ties, need = normalise_cup(rounds, entries, lambda c: rank.get(c, 10 ** 6))
    ko = CupStage("Knockout", rounds, entries, tier, rank, ties, need, key=f"{g.year}")
    ko.group_seed = True
    return _comp(g, cid, name, country, [gst, ko], ordered, youth)


def _ko_cup(g, cid, name, country, ordered, legs, et=False, draw="pots", neutral_final=False):
    rank = {c: i for i, c in enumerate(ordered)}
    tier = {c: 1 for c in ordered}
    rounds = _rounds(len(ordered), legs, et=et, draw=draw, neutral_final=neutral_final)
    entries = [list(ordered)] + [[] for _ in rounds[1:]]
    rounds, entries, ties, need = normalise_cup(rounds, entries, lambda c: rank.get(c, 10 ** 6))
    ko = CupStage(name, rounds, entries, tier, rank, ties, need, key=f"{g.year}")
    return _comp(g, cid, name, country, [ko], ordered)


def _spread(a: date, b: date, n: int, weekend=False) -> list:
    if n <= 0:
        return []
    if n == 1:
        return [(a, weekend)]
    return [(a + timedelta(round(i * (b - a).days / (n - 1))), weekend) for i in range(n)]


def _real(md: str, season, year: int) -> date:
    return C.game_day(md, season, year)


def _ko_targets(comp, real: list, year: int, season=None) -> list:
    """Days of the knockout's match slots: one real date (or game date as (m, d)) per leg, final at the weekend."""
    ko = comp.stages[-1]
    days = []
    for x in real:
        d = _real(x, season, year) if isinstance(x, str) else date(year, *x)
        days.append(d)
    slots = ko.slots()
    while len(days) < slots:                   # rounds the real cup did not have (more clubs here): before the rest
        days.insert(0, days[0] - timedelta(14))
    days = days[-slots:]
    return [(d, i == len(days) - 1) for i, d in enumerate(days)]


GAP = 3                      # days between two match slots of an optional competition


def _date(g, comp, targets, start: Optional[date] = None, conf: Optional[str] = None):
    """One day per match slot, in order: the target day, else the next day off the club break (and off the
    confederation's international windows) at least GAP days after the slot before; never past 20 December."""
    from . import intl
    exclude = set(intl.club_exclude(g, comp.id, KIND, conf))
    out, end = [], date(g.year, 12, 20)
    for target, _ in targets:
        d = max(target, out[-1] + timedelta(GAP) if out else (start or target))
        while d in exclude and d < end:
            d += timedelta(1)
        out.append(min(d, end))
    comp.assign_dates(out)


def _md(y, *mds) -> list:
    return [(date(y, *md), i == len(mds) - 1) for i, md in enumerate(mds)]


def city_cup_of(club):
    """(city, how many clubs its cup lists) for a club of a city cup, or None."""
    for country, uf, city, names in CITIES:
        if club.country == country and club.name in names and (not uf or (club.state or uf) == uf):
            return city, len(names)
    return None


def _group_targets(comp, a: date, b: date) -> list:
    return _spread(a, b, comp.stages[0].slots())


# ------------------------------------------------------------------------------------------------ the cups
def city_cups(g, late: bool = False, only: Optional[str] = None) -> dict:
    """only: the cup of one city (its id). late: drawn after the usual group dates (a career that switches them on mid-season): the groups right after
    the club break, the knockout from late August."""
    from . import entries
    out = {}
    cont = _continental(g)
    by_name = {}
    for c in _clubs(g):
        by_name.setdefault((c.country, c.state or "" if c.country == "Brazil" else None, c.name), c.id)
    for country, uf, city, names in CITIES:
        cid = PREFIX + "CITY-" + city.upper().replace(" ", "-")
        if only and cid != only:
            continue
        away = entries.out(g, cid)
        # (a few Brazilian clubs have no state on record)
        ids = [i for i in (by_name.get((country, uf, n)) or by_name.get((country, "", n)) for n in names) if i and i not in away]
        if len(ids) < MIN_CITY:
            continue
        ordered = _seeded(g, ids)
        youth = {c for c in ordered if c in cont}          # the clubs of a continental cup rest their first teams
        if len(ordered) <= 6:                  # one group, the top two (four of five or six) into the knockout
            comp = _groups_cup(g, cid, f"{city} Cup", country, ordered, len(ordered), 1, 2 if len(ordered) == 4 else 4,
                               [1], youth=youth, groups=[ordered])
        else:
            comp = _groups_cup(g, cid, f"{city} Cup", country, ordered, 4, 1, 2, [1], youth=youth)
        comp.city = city
        comp.late = late
        comp.metro = city in METRO
        y = g.year
        if late:
            _date(g, comp, _group_targets(comp, date(y, 7, 22), date(y, 8, 12)) +
                  _ko_targets(comp, [(8, 26), (9, 16), (10, 7), (10, 28)], y), start=g.date + timedelta(1))
        else:
            _date(g, comp, _group_targets(comp, date(y, 4, 22), date(y, 5, 27)) +
                  _ko_targets(comp, [(8, 5), (8, 26), (9, 16), (10, 7)], y))
        out[cid] = comp
    return out


def sulminas(g):
    from . import entries
    ids, away = [], entries.out(g, PREFIX + "SULMINAS")
    for uf in ("SC", "RS", "PR", "MG"):
        ids += _state_order(g, uf, away)[:4]
    if len(ids) < 8:
        return None
    ordered = _seeded(g, ids)
    comp = _groups_cup(g, PREFIX + "SULMINAS", "Copa Sul-Minas", "Brazil", ordered, len(ordered), 1, 4, [2, 2],
                       groups=[ordered])
    y = g.year
    _date(g, comp, _spread(date(y, 2, 4), date(y, 5, 3), comp.stages[0].slots()) +
          _md(y, (5, 14), (5, 24), (7, 19), (8, 2)))
    return comp


def riosp(g):
    from . import entries
    away = entries.out(g, PREFIX + "RIOSP")
    ids = _state_order(g, "RJ", away)[:7] + _state_order(g, "SP", away)[:9]
    if len(ids) < 8:
        return None
    ordered = _seeded(g, ids)
    comp = _groups_cup(g, PREFIX + "RIOSP", "Torneio Rio-São Paulo", "Brazil", ordered, len(ordered), 1, 4, [2, 2],
                       groups=[ordered])
    y = g.year
    _date(g, comp, _spread(date(y, 2, 5), date(y, 5, 4), comp.stages[0].slots()) +
          _md(y, (5, 15), (5, 25), (7, 20), (8, 3)))
    return comp


def mercosul(g):
    from . import entries
    ids, away = [], entries.out(g, PREFIX + "MERCOSUL")
    for country, k in (("Brazil", 7), ("Argentina", 6), ("Chile", 3), ("Paraguay", 2), ("Uruguay", 2)):
        ids += _league_order(g, country, away)[:k]
    if len(ids) < 8:
        return None
    ordered = _seeded(g, ids)
    groups = chunk_groups(ordered, 4, pots=True)
    comp = _groups_cup(g, PREFIX + "MERCOSUL", "Copa Mercosul", "CONMEBOL", ordered, 4, 2, 1, [2], fill=False,
                       groups=groups)
    gst = comp.stages[0]
    n = len(groups)
    if n >= 3:                                 # the group winners and the best runners-up: eight quarter-finalists
        p = 1
        while p < n:
            p *= 2
        gst.best_extra = min(n, p - n)
        q = n + gst.best_extra
        rank = {c: i for i, c in enumerate(ordered)}
        rounds = _rounds(q, [2])
        entries = [[f"?{i}" for i in range(q)]] + [[] for _ in rounds[1:]]
        rounds, entries, ties, need = normalise_cup(rounds, entries, lambda c: rank.get(c, 10 ** 6))
        ko = CupStage("Knockout", rounds, entries, {c: 1 for c in ordered}, rank, ties, need, key=f"{g.year}")
        ko.group_seed = True
        comp.stages[1] = ko
        comp.dates = [[] for _ in comp.stages]
    y = g.year
    _date(g, comp, _spread(date(y, 7, 29), date(y, 9, 30), gst.slots()) +
          _ko_targets(comp, [(10, 14), (10, 21), (11, 4), (11, 11), (11, 25), (12, 2)], y), conf="CONMEBOL")
    return comp


def conmebol(g):
    from . import entries
    out = _continental(g) | entries.out(g, PREFIX + "CONMEBOL")
    quota = [("Brazil", 4), ("Argentina", 2), ("Colombia", 2), ("Uruguay", 2), ("Venezuela", 1), ("Ecuador", 1),
             ("Peru", 1), ("Paraguay", 1), ("Bolivia", 1), ("Chile", 1)]
    pools = {c: [x for x in _league_order(g, c) if x not in out] for c, _ in quota}
    ids = []
    for c, k in quota:
        ids += pools[c][:k]
        pools[c] = pools[c][k:]
    while len(ids) < 16 and any(pools.values()):       # places a country cannot fill
        for c, _ in quota:
            if pools[c] and len(ids) < 16:
                ids.append(pools[c].pop(0))
    if len(ids) < 8:
        return None
    ordered = _seeded(g, ids)
    comp = _ko_cup(g, PREFIX + "CONMEBOL", "Copa CONMEBOL", "CONMEBOL", ordered, [2])
    _date(g, comp, _ko_targets(comp, [(10, 13), (10, 20), (11, 3), (11, 10), (11, 17), (11, 24), (12, 1), (12, 8)],
                               g.year), conf="CONMEBOL")
    return comp


class IntertotoStage(CupStage):
    """The Intertoto Cup's three rounds: the last one leaves several winners (11 of 50), each of them an
    Intertoto Cup winner."""

    def advance_if_ready(self):
        if self.winner:
            return
        super_r = len(self.rounds) - 1
        if super_r == self.n_rounds - 1 and len(self.eliminated) <= super_r:
            winners = []
            for t in range(len(self.rounds[super_r])):
                w = self.tie_winner(super_r, t)
                if w is None:
                    return
                winners.append(w)
            self.eliminated.append([c for tie in self.rounds[super_r] for c in tie if c not in winners])
            self.winners = sorted(winners + self.byes[super_r], key=self._rank)
            self.winner = self.winners[0]
            return
        super().advance_if_ready()

    def ranking(self) -> list[str]:
        if not self.winner:
            return []
        out = list(getattr(self, "winners", [self.winner]))
        for losers in reversed(self.eliminated[:-1] if len(self.eliminated) > 1 else []):
            out += sorted(losers, key=self._rank)
        out += sorted(self.eliminated[-1], key=self._rank) if self.eliminated else []
        return list(dict.fromkeys(out))


class IntertotoCup(CupCompetition):
    def titles(self) -> list[tuple]:
        st = self.stages[-1]
        ws = getattr(st, "winners", None) or []
        if not ws:
            return [(self.id, self.name, None)]
        return [(self.id if i == 0 else f"{self.id}#{i}", self.name, c) for i, c in enumerate(ws)]


def intertoto(g):
    from . import entries, nations as N
    out = _continental(g) | entries.out(g, PREFIX + "INTERTOTO")
    from . import structure
    order = [x[0].split("-")[0] for x in structure.CONTINENTAL["CHAMPIONS"]["slots"]]
    countries = []
    for cid, info in g.w.comps.items():
        if info.kind == "league" and cid in g.members and N.conf_of_country(info.country) == "UEFA" \
                and info.country not in countries:
            countries.append(info.country)
    code = {}
    for cid, info in g.w.comps.items():
        code.setdefault(info.country, cid.split("-")[0])
    countries.sort(key=lambda c: (order.index(code.get(c)) if code.get(c) in order else 99, c))
    pools = {c: [x for x in _league_order(g, c) if x not in out] for c in countries}
    ids = []
    k = 0
    while len(ids) < 50 and any(pools.values()) and k < 12:
        for c in countries:
            if pools[c] and len(ids) < 50:
                ids.append(pools[c].pop(0))
        k += 1
    if len(ids) < 50:
        return None
    ordered = _seeded(g, ids)
    rank = {c: i for i, c in enumerate(ordered)}
    tier = {c: 1 for c in ordered}
    rounds = [dict(name=nm, when="01-01", legs=2, when2=None, et=True, host="draw", draw="open", neutral=False)
              for nm in ("First round", "Second round", "Third round")]
    # 2008: 24 clubs in the first round (12 ties), 20 more in the second (16 ties), 6 more in the third (11 ties)
    entries = [ordered[26:], ordered[6:26], ordered[:6]]
    st = IntertotoStage("UEFA Intertoto Cup", rounds, entries, tier, rank, [12, 16, 11], [12, 16, 11], key=f"{g.year}")
    comp = IntertotoCup(PREFIX + "INTERTOTO", "UEFA Intertoto Cup", "UEFA", ordered, [st], [])
    comp.kind = KIND
    comp.youth = set()
    y = g.year
    _date(g, comp, [(date(y, *md), False) for md in ((2, 4), (2, 11), (2, 18), (2, 25), (3, 4), (3, 11))],
          conf="UEFA")
    return comp


def efl_trophy(g):
    from . import entries, reserves
    efl = [c for lg in ("ENG-3", "ENG-4") for c in g.ranking(lg) if c in g.w.clubs and not reserves.is_reserve(g.w, c)]
    away = entries.out(g, PREFIX + "EFLT")
    if away.intersection(efl):                 # the manager's club stays out: the best of the National League comes in
        more = [c for c in (g.ranking("ENG-5") if "ENG-5" in g.members else []) if c in g.w.clubs]
        efl = [c for c in efl if c not in away] + more[:len(away.intersection(efl))]
    pl = _seeded(g, g.members.get("ENG-1", []))[:16]
    if len(efl) < 16 or len(pl) < 4:
        return None
    k = min(16, len(efl) // 3, len(pl))
    pl = pl[:k]
    efl = _seeded(g, efl)[:3 * k]
    ordered = pl + efl                       # the academy sides one per group (pot 1)
    groups = chunk_groups(ordered, 4, pots=True)
    comp = _groups_cup(g, PREFIX + "EFLT", "EFL Trophy", "England", ordered, 4, 1, 2, [1], shootout=True,
                       neutral_final=True, youth=pl, groups=groups, fill=False)
    comp.academy = set(pl)                     # these always send their U20 sides
    y = g.year
    _date(g, comp, _md(y, (3, 10), (4, 7), (5, 5)) +
          _ko_targets(comp, [(7, 28), (8, 25), (9, 22), (10, 13), (11, 8)], y), conf="UEFA")
    return comp


# ------------------------------------------------------------------------------------------------ the states' trophies
def local_titles(g):
    """The state trophies that qualify for the State Champions Trophy, on the state first divisions (a title
    rule each; fm/competition.PhasedLeague.title_winner)."""
    name = {c.id: c.name for c in _clubs(g)}
    for uf, suffix, label, rule in (
            ("SP", "#interior", "Troféu do Interior",
             ("interior", frozenset(c for c in g.members.get("BRA-SP-1", []) if name.get(c) in SP_OUT))),
            ("RS", "#interior", "Campeão do Interior",
             ("interior", frozenset(c for c in g.members.get("BRA-RS-1", []) if name.get(c) in RS_OUT))),
            ("RJ", "#taca-rio", "Taça Rio", ("first_out", None)),
            ("MG", "#inconfidencia", "Troféu Inconfidência", ("best_out", None))):
        comp = g.comps.get(f"BRA-{uf}-1")
        rules = getattr(comp, "title_rules", None)
        if rules is None or any(r[0] == suffix for r in rules):
            continue
        if rule[1] is None:
            rule = (rule[0], len(comp.stages) - 1)
        rules.insert(len(rules) - 1, (suffix, label, rule))


def seats(g) -> dict:
    """The State Champions Trophy's 48 seats: one for every state, the rest by the strength of each state's first
    division (the mean strength of its six best clubs above the weakest state's, cubed), largest remainders."""
    from .world import strength
    idx = {}
    for cid in g.members:
        p = cid.split("-")
        if len(p) == 3 and p[0] == "BRA" and p[2] == "1":
            top = sorted((strength(g.w, c) for c in g.members[cid] if c in g.w.clubs), reverse=True)[:6]
            if top:
                idx[p[1]] = sum(top) / len(top)
    if not idx:
        return {}
    out = {uf: 1 for uf in idx}
    left = max(0, 48 - len(out))
    floor = min(idx.values()) - 1
    w = {uf: (v - floor) ** 3 for uf, v in idx.items()}
    tot = sum(w.values())
    share = {uf: left * x / tot for uf, x in w.items()}
    for uf in idx:
        out[uf] += int(share[uf])
    rest = left - sum(int(x) for x in share.values())
    for uf in sorted(idx, key=lambda u: -(share[u] - int(share[u])))[:rest]:
        out[uf] += 1
    return out


def state_qualifiers(g, uf: str) -> list[str]:
    comp = g.comps.get(f"BRA-{uf}-1")
    first = []
    if comp is not None:
        if hasattr(comp, "titles"):
            ts = comp.titles()
            first = [ts[-1][2]] + [t[2] for t in ts[:-1]]
        else:
            first = [comp.champion()]
        try:
            rest = comp.ranking()
        except Exception:
            rest = []
    else:
        rest = []
    return list(dict.fromkeys([c for c in first + rest + _state_order(g, uf) if c and c in g.w.clubs]))


def states_trophy(g):
    from . import entries
    away = entries.out(g, PREFIX + "STATES")
    alloc = seats(g)
    ids, where = [], {}
    for uf, k in sorted(alloc.items()):
        q = [c for c in state_qualifiers(g, uf) if c not in ids and c not in away][:k]
        ids += q
        where.update({c: uf for c in q})
    if len(ids) < 8:
        return None
    ordered = _seeded(g, ids)
    comp = _groups_cup(g, PREFIX + "STATES", "State Champions Trophy", "Brazil", ordered, 4, 1, 2, [1, 1, 1, 2, 2])
    comp.seats = alloc
    comp.state_of = where
    y = g.year
    start = g.date + timedelta(1)
    gs = _spread(max(start + timedelta(7), date(y, 4, 29)), date(y, 5, 27), comp.stages[0].slots())
    _date(g, comp, gs + _ko_targets(comp, [(7, 29), (8, 19), (9, 9), (9, 30), (10, 7), (11, 4), (11, 11)], y),
          start=start)
    return comp


# ------------------------------------------------------------------------------------------------ Confederations Cup
CONFED_WINDOW = ((6, 5), (6, 14))          # the players join four days before (intl.CAMP_DAYS): Europe's season is over


def confed_due(g, y: int) -> bool:
    """Is there a Confederations Cup in June of year y (this one or a later one), as chosen so far?"""
    from . import intl
    s = state(g)
    chosen = s["next"] if y > g.year and s["next"] is not None else s["season"]
    wc = next((x for x in intl.national(g) if x["id"] == "WORLDCUP"), None)
    return bool(s["on"] and "confed" in chosen and wc and y + 1 >= wc["first"] and (y + 1 - wc["first"]) % wc["every"] == 0)


def _confed(g, clear: bool = False):
    """This June's Confederations Cup, if there is one. clear: the clubs' matches are already on the calendar, so
    those on its days move."""
    if not active(g, "confed"):
        return None
    try:
        t = confed(g)
        if t and clear:
            from . import spacing
            spacing.clear_break(g, t, news=False)
        return t
    except Exception:                        # never stop a season over an optional tournament
        import traceback
        traceback.print_exc()
        return None


def migrate_confed(g):
    """Saves from before club football stopped for the Confederations Cup (2026-12-24): the matches still to play
    on its days move after it."""
    for t in (getattr(g, "intl", None) or {}).values():
        if t.base == "CONFED" and not t.done and not t.confs:
            t.confs = ("ALL",)
            if g.date <= max(b for _, b in t.windows):
                from . import spacing
                spacing.clear_break(g, t)


def confed(g):
    from . import intl
    y = g.year
    wc = next((s for s in intl.national(g) if s["id"] == "WORLDCUP"), None)
    if wc is None or (y + 1 - wc["first"]) % wc["every"] or f"CONFED-{y}" in g.intl:
        return None
    pools = intl.pool(g)
    ok = lambda n: n in g.nations and intl.eligible(g, n, pools)
    last = {}
    for h in g.intl_history:
        if h["base"] in ("WORLDCUP", "EURO", "COPA", "AFCON", "ASIANCUP", "GOLDCUP"):
            last[h["base"]] = h["winner"]
    hosts = [h for h in wc.get("hosts", {}).get(y + 1, []) if ok(h)][:1]
    teams = list(hosts)
    for base in ("WORLDCUP", "EURO", "COPA", "AFCON", "ASIANCUP", "GOLDCUP"):
        if last.get(base) and ok(last[base]) and last[base] not in teams:
            teams.append(last[base])
    ofc = [n.name for n in intl.ranked(g, "OFC") if ok(n.name)]
    if ofc and ofc[0] not in teams:
        teams.append(ofc[0])
    for n in intl.ranked(g):                      # places nobody holds (no champion yet): the best nations
        if len(teams) >= 8:
            break
        if ok(n.name) and n.name not in teams:
            teams.append(n.name)
    teams = teams[:8]
    if len(teams) < 4:
        return None
    teams.sort(key=lambda t: -g.nations[t].elo)
    cid = f"CONFED-{y}"
    name = f"FIFA Confederations Cup {y}"
    comp = intl.tournament_comp(cid, name, [g.nations[t].id for t in teams], [g.nations[h].id for h in hosts], g.rng)
    if comp is None:
        return None
    comp.assign_dates(intl._dates(y, sum(comp.slots()), CONFED_WINDOW))
    a, b = comp.fixtures[0].date, max(d for ds in comp.dates for d in ds)
    t = intl.Tournament(cid, "CONFED", name, y, comp, ("ALL",), [(a, b)], 35.0, hosts[0] if hosts else None, hosts)
    g.intl[cid] = t
    g.news.append(f"{g.date}: {name}" + (f" in {hosts[0]}" if hosts else "") + f": {len(teams)} teams, "
                  f"{a:%d %b} to {b:%d %b}.")
    return t


# ------------------------------------------------------------------------------------------------ Supercopa, Cup Winners' Cup
# Copa Libertadores winners, 1960-2025 (the clubs as the game names them; a name the game lacks is skipped)
LIBERTADORES_WINNERS = [
    ("Uruguay", "Peñarol"), ("Brazil", "Santos"), ("Argentina", "Independiente"), ("Argentina", "Racing Club"),
    ("Argentina", "Estudiantes"), ("Uruguay", "Nacional"), ("Brazil", "Cruzeiro"), ("Argentina", "Boca Juniors"),
    ("Paraguay", "Club Olimpia"), ("Brazil", "Flamengo"), ("Brazil", "Grêmio"), ("Argentina", "Argentinos Juniors"),
    ("Argentina", "River Plate"), ("Colombia", "Atlético Nacional"), ("Chile", "Colo Colo"), ("Brazil", "São Paulo"),
    ("Argentina", "Vélez Sarsfield"), ("Brazil", "Vasco"), ("Brazil", "Palmeiras"), ("Colombia", "Once Caldas"),
    ("Brazil", "Internacional-RS"), ("Ecuador", "LDU Quito"), ("Brazil", "Corinthians"), ("Brazil", "Atlético-MG"),
    ("Argentina", "San Lorenzo"), ("Brazil", "Fluminense"), ("Brazil", "Botafogo")]
ALIASES = {"Racing Club": ("Racing Club", "Racing"), "Estudiantes": ("Estudiantes", "Estudiantes de La Plata"),
           "Atlético Nacional": ("Atlético Nacional", "Atletico Nacional"), "LDU Quito": ("LDU Quito", "LDU", "Liga de Quito"),
           "Colo Colo": ("Colo Colo", "Colo-Colo"), "Once Caldas": ("Once Caldas",)}


def libertadores_winners(g) -> list[str]:
    by = {}
    for c in _clubs(g):
        by.setdefault((c.country, c.name), c.id)
    out = []
    for country, name in LIBERTADORES_WINNERS:
        for n in ALIASES.get(name, (name,)):
            if (country, n) in by:
                out.append(by[(country, n)])
                break
    for h in getattr(g, "history", []):              # the save's own winners
        w = (h.get("champions") or {}).get("LIBERTADORES")
        if w and w in g.w.clubs and w not in out:
            out.append(w)
    return out


class Supercopa(Competition):
    """The Supercopa Libertadores as in 1997: 17 past Libertadores winners. The three weakest play a preliminary
    group (double round robin) for two places; then four groups of four (double round robin), the group winners into
    two-legged semi-finals and final (a level aggregate: penalties). The group stage is drawn when the preliminary
    group is over."""

    def after_matches(self):
        pre, groups, ko = self.stages
        if pre.complete() and not groups.fixtures:
            direct = [c for c in self.clubs if c not in pre.groups[0]]
            q = pre.qualified()
            pots = _seeded_ids(self, direct) + q
            groups.groups = chunk_groups(pots, 4, pots=True)
            groups._rounds = [round_robin(x, groups.legs) for x in groups.groups]
            groups.draw(self.id, 1, self.dates[1])
        if groups.complete() and not ko.clubs:
            ko.draw(self.id, 2, self.dates[2], sorted(groups.qualified(), key=lambda c: self._rank.get(c, 99)))
        if ko.clubs:
            ko.advance_if_ready()


def _seeded_ids(comp, ids):
    return sorted(ids, key=lambda c: comp._rank.get(c, 99))


def supercopa(g):
    from . import entries
    away = entries.out(g, PREFIX + "SUPERCOPA")
    pool = [c for c in _seeded(g, libertadores_winners(g)) if c not in away][:17]
    if len(pool) < 17:
        return None
    pre = RoundRobinStage("Preliminary group", [pool[-3:]], 2, advance=2)
    groups = RoundRobinStage("Group stage", [["?a", "?b", "?c", "?d"] for _ in range(4)], 2, advance=1)
    ko = KnockoutStage("Knockout", 4, legs=2, final_legs=2)
    comp = Supercopa(PREFIX + "SUPERCOPA", "Supercopa Libertadores", "CONMEBOL", pool, [pre, groups, ko], KIND)
    comp.youth = set()
    comp._rank = {c: i for i, c in enumerate(pool)}
    y = g.year
    _date(g, comp, _spread(date(y, 7, 22), date(y, 8, 12), pre.slots()) +
          _spread(date(y, 8, 26), date(y, 10, 28), groups.slots()) +
          _md(y, (11, 4), (11, 11), (11, 25), (12, 2)), conf="CONMEBOL")
    groups.fixtures = []                       # drawn when the preliminary group is over (Supercopa.after_matches)
    return comp


CWC_NAMES = {"Round of 64": "Qualifying round", "Round of 32": "First round", "Round of 16": "Second round"}


def cup_winners(g):
    """The Cup Winners' Cup as in 1998-99: the winners of the UEFA countries' national cups last season (the
    runner-up when the winner plays in the Champions League) and the holders; two-legged rounds (qualifying round,
    first and second rounds, quarter-finals, semi-finals: extra time and penalties on a level aggregate) and a
    one-match final at a neutral ground."""
    from . import entries, nations as N
    away = entries.out(g, PREFIX + "CWC")
    champions = set(g.comps["CHAMPIONS"].clubs) if "CHAMPIONS" in g.comps else set()
    cont = _continental(g)
    ids = []
    for cup_id, spec in C.CUPS.items():
        if cup_id in C.LEAGUE_CUPS or cup_id in C.SUPER_CUPS or N.conf_of_country(spec["country"]) != "UEFA":
            continue
        if not any(i.country == spec["country"] and i.kind == "league" for i in g.w.comps.values()):
            continue
        prev = [c for c in (g.prev_rankings.get(cup_id) or []) if c in g.w.clubs and c not in away]
        pick = None
        if prev:
            pick = prev[0] if prev[0] not in champions or len(prev) < 2 else prev[1]
        else:                                   # no cup played yet in this save: the best club outside Europe
            pick = next((c for c in _league_order(g, spec["country"], away) if c not in cont), None)
        if pick and pick not in ids:
            ids.append(pick)
    holder = (g.prev_rankings.get(PREFIX + "CWC") or [None])[0]
    if holder in g.w.clubs and holder not in ids and holder not in away:
        ids.append(holder)
    if len(ids) < 8:
        return None
    ordered = _seeded(g, ids)
    comp = _ko_cup(g, PREFIX + "CWC", "UEFA Cup Winners' Cup", "UEFA", ordered, [2, 1], et=True, neutral_final=True)
    st = comp.stages[0]
    early = len(st.rules) - 3                  # before the quarter-finals: as 1998-99 named them
    names = ["Qualifying round", "First round", "Second round"] if early >= 3 else ["First round", "Second round"][:early]
    for r, nm in zip(st.rules[:early], ([""] * early + names)[-early:] if early else []):
        r["name"] = nm or r["name"]
    st.round_labels = [r["name"] for r in st.rules]
    _date(g, comp, _ko_targets(comp, [(7, 29), (8, 5), (8, 19), (8, 26), (9, 16), (9, 23), (10, 14), (10, 21),
                                      (11, 4), (11, 11), (11, 25)], g.year), conf="UEFA")
    return comp


# ------------------------------------------------------------------------------------------------ the season
from .regional import opening

BUILDERS = {"inicio": opening, "sulminas": sulminas, "riosp": riosp, "mercosul": mercosul, "conmebol": conmebol,
            "intertoto": intertoto, "efl": efl_trophy, "supercopa": supercopa, "cwc": cup_winners}
CUP_IDS = dict({k: PREFIX + k.upper() for k in BUILDERS}, efl=PREFIX + "EFLT")


def open_season(g):
    """Game.build_comps, before any club competition has its dates: the choice for this season comes into force, and
    its Confederations Cup is drawn, so that the clubs' calendars leave its days free (intl.club_exclude)."""
    s = state(g)
    if s["next"] is not None:
        s["season"], s["next"] = list(s["next"]), None
    _confed(g)


def season_start(g):
    """Game.build_comps (and New game with the box ticked): this season's optional competitions."""
    s = state(g)
    s["year"] = g.year
    if not s["on"]:
        return
    if active(g, "city"):
        for cid, comp in city_cups(g).items():
            g.comps[cid] = comp

    for key, fn in BUILDERS.items():
        if active(g, key):
            try:
                comp = fn(g)
            except Exception:                    # never stop a season over an optional cup
                import traceback
                traceback.print_exc()
                comp = None
            if comp is not None:
                g.comps[comp.id] = comp
    default_u20(g)
    if active(g, "states"):
        local_titles(g)


def default_u20(g):
    """Where the AI's big clubs send their U20 sides, the user's does too, unless the manager chose otherwise
    (Second team tab: g.extras["u20_no"])."""
    s = state(g)
    no = s.setdefault("u20_no", [])
    for cid, comp in g.comps.items():
        if is_extra(cid) and g.user in getattr(comp, "youth", ()) and cid not in s["u20"] and cid not in no:
            s["u20"].append(cid)
    s["u20"] = [k for k in s["u20"] if k in g.comps or not is_extra(k)]


def set_u20(g, comps: list, mine: set):
    """The competitions the user's U20 side plays instead of his first team: any the club is in (mine)."""
    s = state(g)
    new = [k for k in comps if k in mine]
    no = s.setdefault("u20_no", [])
    for k in mine:
        if is_extra(k):
            if k in new:
                no[:] = [x for x in no if x != k]
            elif k not in no:
                no.append(k)
    s["u20"], s["u20_club"] = new, g.user
    return new


def activate(g) -> tuple[list, list]:
    """Switch every optional tournament on in a career already under way: those whose first match is still ahead
    join this season, the rest start next season (the State Champions Trophy is drawn in April-May)."""
    s = state(g)
    s["on"], s["season"], s["next"] = True, list(KEYS), None
    start = g.date + timedelta(1)
    added, later = [], []

    def take(comp, label):
        ds = [d for x in comp.dates for d in x if d] + [f.date for f in comp.fixtures if f.date]
        if ds and min(ds) >= start:
            g.comps[comp.id] = comp
            added.append(label)
        else:
            later.append(label)

    for cid, comp in city_cups(g, late=g.date >= date(g.year, 4, 21)).items():
        if cid not in g.comps:
            take(comp, comp.name)
    for key, fn in BUILDERS.items():
        name = next(n for k, n, _ in CATALOG if k == key)
        try:
            comp = fn(g)
        except Exception:
            import traceback
            traceback.print_exc()
            comp = None
        if comp is None:
            later.append(name)
        elif comp.id not in g.comps:
            take(comp, name)
    if g.date < date(g.year, 5, 1) and PREFIX + "STATES" not in g.comps:
        local_titles(g)
        added.append("State Champions Trophy (drawn when the state championships end)")
    else:
        later.append("State Champions Trophy")
    if g.date < date(g.year, 5, 25):
        t = _confed(g, clear=True)
        (added if t else later).append("FIFA Confederations Cup" + (f" {g.year}" if t else ""))
    else:
        later.append("FIFA Confederations Cup")
    default_u20(g)
    from . import entries, extraspacing, regional
    regional.redraw(g)
    entries.settle(g)
    extraspacing.space(g, news=False)
    entries.announce(g)
    return added, later


def daily(g):
    """The State Champions Trophy is drawn once the state championships are over (by 25 April at the latest)."""
    s = getattr(g, "extras", None)
    if not s or not s.get("on") or "states" not in s.get("season", ()):
        return
    cid = PREFIX + "STATES"
    if cid in g.comps or g.date.month < 4 or g.date.month > 5 or getattr(g, "_states_tried", None) == g.year:
        return
    firsts = [c for k, c in g.comps.items() if k.startswith("BRA-") and k.endswith("-1") and k.count("-") == 2]
    if not (all(c.finished() for c in firsts) or g.date >= date(g.year, 4, 25)):
        return
    g._states_tried = g.year
    local_titles(g)
    comp = states_trophy(g)
    if comp is None:
        return
    g.comps[cid] = comp
    from . import entries
    entries.settle(g, {cid})
    entries.late_seat(g, cid)
    comp = g.comps[cid]
    default_u20(g)
    mine = g.user in comp.clubs
    g.news.append(f"{g.date}: The State Champions Trophy is drawn: {len(comp.clubs)} clubs of "
                  f"{len(comp.seats)} states" + (", your club among them." if mine else "."))
    if mine:
        from . import messages
        try:
            messages.post(g, "competitions", "State Champions Trophy", f"Your club has a seat in this year's State Champions Trophy "
                          f"({len(comp.clubs)} clubs, groups from late April, the final in November). On the Calendar "
                          "you choose who plays it, or stay out of it.", {"kind": "cups", "ref": cid})
        except Exception:
            pass


# ------------------------------------------------------------------------------------------------ the match
def user_u20(g, cid) -> bool:
    """Did the user give competition cid to his U20 side? (Outside the optional tournaments the choice is that
    club's: it does not follow him to another job.)"""
    s = state(g)
    return cid in s["u20"] and (is_extra(cid) or s.get("u20_club") == g.user)


def plays_u20(g, comp, club: str) -> bool:
    if comp is None or getattr(g, "u20", None) is None:
        return False
    if club == g.user:                                   # any competition; "second team, the next match" goes first
        from . import secondteam
        return user_u20(g, comp.id) and not secondteam.state(g)["next"]
    return club in getattr(comp, "youth", ())


_BUSY = {}


def _busy_days(g) -> dict:
    """club -> days of its other competitive matches (cached per day)."""
    key = (id(g), g.date)
    if _BUSY.get("key") != key:
        out = {}
        for cid, comp in g.comps.items():
            if getattr(comp, "kind", None) == KIND or cid == "REPLAY":
                continue
            for f in comp.fixtures:
                if f.date and abs((f.date - g.date).days) <= 2:
                    out.setdefault(f.home, set()).add(f.date)
                    out.setdefault(f.away, set()).add(f.date)
        _BUSY.clear()
        _BUSY.update(key=key, days=out)
    return _BUSY["days"]


def _short(g, club: str) -> bool:
    from . import intl
    return sum(p.available and not intl.on_duty(g, p.id, g.date) for p in g.w.squad(club)) < 11


def lineup(g, comp, f, club: str, opponent: str, home: bool):
    """The side a club fields in place of its usual one, or None: the U20 side (in any competition the manager gave
    it; an AI club sending its academy to an optional one, or without eleven players for it), or (AI) the players outside its eleven,
    in a cup it leaves to its second team (fm/entries.py) or in an optional competition when it has another match within two days."""
    if comp is None:
        return None
    if plays_u20(g, comp, club) or (club != g.user and getattr(comp, "kind", None) == KIND and _short(g, club)):
        from . import u20
        try:
            lu = u20.side_lineup(g, club, comp=comp.id)
            if len(lu.starters) >= 11:
                return lu
        except Exception:
            pass
    if club == g.user:
        return None
    if club not in getattr(comp, "second", ()) and (getattr(comp, "kind", None) != KIND or not _busy_days(g).get(club)):
        return None                              # its first team's cup, and no other match within two days: the usual side
    from .engine import pick_lineup
    from . import intl
    first = g.lineup(club, opponent, home)
    avoid = {p.id for p, _ in first.starters}
    rest = [p for p in g.w.squad(club) if p.id not in avoid and not intl.on_duty(g, p.id, g.date)]
    if len(rest) < 13:
        return None
    lu = pick_lineup(rest, first.tactic, bench_size=7, familiarity=g.w.clubs[club].familiarity.get(first.tactic.style, 0.5))
    lu.morale = getattr(first, "morale", None)
    return lu


def _card(j: dict, comp_id: str, key: str):
    if not comp_id:                                      # a friendly's cards are not carried over
        return
    bans, cards = j.setdefault("bans", {}), j.setdefault("cards", {})
    if key == "yellow":
        cards[comp_id] = cards.get(comp_id, 0) + 1
        if cards[comp_id] < 3:
            return
        cards[comp_id] = 0
    bans[comp_id] = bans.get(comp_id, 0) + 1


def after_match(g, m, res, comp_id: str = ""):
    """Juniors who played for a U20 side or the second team here (no comp_id: a friendly): energy, injuries, minutes and U20 statistics; their cards count in this
    competition (comp_id) as the professionals' do: three yellows, or a red, and they miss its next match."""
    from . import energy, u20
    P = g.w.players
    J = u20._junior_index(g, m.home, m.away)
    if not J:
        return
    u20.state(g).setdefault("tired", set()).update((m.home, m.away))      # they recover and heal from tomorrow (u20.daily)
    for pid, j in J.items():                      # a match served by those who sat it out
        ban = j.get("bans") or {}
        if ban.get(comp_id) and pid not in res.player_minutes:
            ban[comp_id] -= 1
            if not ban[comp_id]:
                del ban[comp_id]
    on_side = {}
    for s in m.sides:
        for p in list(s.lineup.bench) + [p for p, _ in s.lineup.starters]:
            on_side[p.id] = p
    for pid, mins in res.player_minutes.items():
        if pid in P or pid not in J:
            continue
        p = on_side.get(pid)
        st = u20._stats(g, pid)
        st["apps"] += 1
        st["minutes"] += mins
        st["rating_sum"] += res.ratings.get(pid, 6.0)
        u20._played(J[pid], mins, res.ratings.get(pid, 6.0))
        if p is not None:
            energy.spend(p, mins * res.pace, 1.0 if comp_id else 0.6)
            J[pid]["en"] = round(p.energy, 1)
        J[pid]["mins"] = J[pid].get("mins", 0) + mins
        J[pid]["day"] = g.date.isoformat()
    for pid in res.scorers:
        if pid not in P and pid in J:
            u20._stats(g, pid)["goals"] += 1
    for pid in res.assists:
        if pid not in P and pid in J:
            u20._stats(g, pid)["assists"] += 1
    for key, ids in (("yellow", res.yellows), ("red", res.reds)):
        for pid in ids:
            if pid not in P and pid in J:
                u20._stats(g, pid)[key] = u20._stats(g, pid).get(key, 0) + 1
                if comp_id:
                    _card(J[pid], comp_id, key)
    for pid, days in res.injuries.items():
        if pid not in P and pid in J:
            J[pid]["inj"] = max(J[pid].get("inj", 0), days)
