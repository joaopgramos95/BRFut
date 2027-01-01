// Specification: display name, silhouette, metal, engraving, then the fittings for that silhouette.
// Classic: bowl, handles, base, lid, trim, ribbons, width. Modern: frame, ball, base, accent, radius, width.
// S silver, G gold, B bronze, C crystal, K black, E green, R red, N blue, W wood.
const trophyBook = {
  "BRA-RIO": ["Copa Rio", "copaRio", "S", "FERJ"],
  "BRA-PAULISTA": ["Copa Paulista", "copaPaulista", "G", "FPF"],
  "BRA-FGF": ["Copa FGF", "copaFgf", "S", "FGF"],
  "BRA-SSE": ["Copa Sul-Sudeste", "sulSudeste", "S", "CBF"],
  "BRA-NE": ["Copa do Nordeste", "nordeste", "G", "CBF"],
  "BRA-NORTE": ["Copa Norte", "norte", "G", "CBF"],
  "BRA-COESTE": ["Copa Centro-Oeste", "centroOeste", "S", "CBF"],
  "BRA-VERDE": ["Copa Verde", "verde", "S", "CBF"],
  "X-INICIO": ["Torneio Início", "inicio", "B", "RJ"],
  "OPG": ["Torneio Otávio Pinto Guimarães", "opg", "S", "OPG"],
  "X-SULMINAS": ["Copa Sul-Minas", "sulminas", "G", "SUL-MINAS"],
  "X-RIOSP": ["Torneio Rio-São Paulo", "riosp", "S", "RJ–SP"],
  "X-MERCOSUL": ["Copa Mercosul", "mercosul", "S", "MERCOSUL"],
  "X-CONMEBOL": ["Copa CONMEBOL", "conmebolCup", "S", "CONMEBOL"],
  "X-SUPERCOPA": ["Supercopa Libertadores", "supercopa", "S", "CSF"],
  "X-CWC": ["UEFA Cup Winners' Cup", "cupWinners", "S", "UEFA"],
  "X-INTERTOTO": ["UEFA Intertoto Cup", "intertoto", "S", "UEFA"],
  "X-EFLT": ["EFL Trophy", "eflt", "S", "EFL"],
  "X-STATES": ["State Champions Trophy", "states", "G", "BRASIL"],
  "CONFED": ["FIFA Confederations Cup", "confederations", "G", "FIFA"],
  "BRA-SP-1#interior": ["Campeonato Paulista Série A1 Troféu do Interior", "classic", "G", "FPF", "flute", "horn", "ebony", "", "S", "", 0.94],
  "BRA-RS-1#interior": ["Campeonato Gaúcho Campeão do Interior", "classic", "S", "FGF", "slab", "square", "wood", "", "G", "E", 0.9],
  "BRA-RJ-1#taca-rio": ["Campeonato Carioca Taça Rio", "classic", "S", "RIO", "bowl", "high", "ebony", "ball", "G", "", 1],
  "BRA-MG-1#inconfidencia": ["Campeonato Mineiro Troféu Inconfidência", "modern", "S", "FMF", "beams", "G", "marble", "S", 14, 0.84],
  "X-CITY-SÃO-PAULO": ["São Paulo Cup", "classic", "S", "SP", "chalice", "scroll", "ebony", "", "S", "K", 0.85],
  "X-CITY-RIO-DE-JANEIRO": ["Rio de Janeiro Cup", "classic", "G", "RIO", "urn", "loop", "wood", "ball", "G", "N", 0.89],
  "X-CITY-BELO-HORIZONTE": ["Belo Horizonte Cup", "classic", "S", "BH", "bowl", "high", "marble", "", "S", "R", 0.93],
  "X-CITY-PORTO-ALEGRE": ["Porto Alegre Cup", "classic", "S", "POA", "amphora", "swan", "ebony", "player", "G", "E", 0.97],
  "X-CITY-CURITIBA": ["Curitiba Cup", "classic", "G", "CWB", "bell", "horn", "wood", "crown", "S", "E", 0.85],
  "X-CITY-SALVADOR": ["Salvador Cup", "classic", "S", "SSA", "vase", "ear", "marble", "", "G", "N", 0.89],
  "X-CITY-RECIFE": ["Recife Cup", "classic", "G", "REC", "slab", "square", "ebony", "ball", "S", "R", 0.93],
  "X-CITY-FORTALEZA": ["Fortaleza Cup", "classic", "S", "FOR", "flute", "low", "wood", "", "G", "N", 0.97],
  "X-CITY-GOIÂNIA": ["Goiânia Cup", "classic", "G", "GYN", "chalice", "curl", "marble", "player", "S", "E", 0.85],
  "X-CITY-BELÉM": ["Belém Cup", "classic", "S", "BEL", "urn", "scroll", "ebony", "crown", "G", "R", 0.89],
  "X-CITY-MANAUS": ["Manaus Cup", "classic", "S", "MAO", "bowl", "loop", "wood", "", "S", "N", 0.93],
  "X-CITY-BRASÍLIA": ["Brasília Cup", "classic", "G", "BSB", "amphora", "high", "marble", "ball", "G", "E", 0.97],
  "X-CITY-NATAL": ["Natal Cup", "classic", "S", "NAT", "bell", "swan", "ebony", "", "S", "E", 0.85],
  "X-CITY-SÃO-LUÍS": ["São Luís Cup", "classic", "G", "SLZ", "vase", "horn", "wood", "player", "G", "R", 0.89],
  "X-CITY-TERESINA": ["Teresina Cup", "classic", "S", "THE", "slab", "ear", "marble", "crown", "S", "G", 0.93],
  "X-CITY-CUIABÁ": ["Cuiabá Cup", "classic", "G", "CGB", "flute", "square", "ebony", "", "G", "E", 0.97],
  "X-CITY-VITÓRIA": ["Vitória Cup", "classic", "S", "VIX", "chalice", "low", "wood", "ball", "S", "N", 0.85],
  "X-CITY-LONDON": ["London Cup", "classic", "S", "LDN", "urn", "curl", "marble", "", "G", "R", 0.89],
  "X-CITY-MADRID": ["Madrid Cup", "classic", "G", "MAD", "bowl", "scroll", "ebony", "player", "S", "G", 0.93],
  "X-CITY-LISBON": ["Lisbon Cup", "classic", "S", "LIS", "amphora", "loop", "wood", "crown", "G", "E", 0.97],
  "X-CITY-BUENOS-AIRES": ["Buenos Aires Cup", "classic", "G", "BUE", "bell", "high", "marble", "", "S", "N", 0.85],
  "X-CITY-MONTEVIDEO": ["Montevideo Cup", "classic", "S", "MVD", "vase", "swan", "ebony", "ball", "G", "N", 0.89],
  "X-CITY-SANTIAGO": ["Santiago Cup", "classic", "G", "SCL", "slab", "horn", "wood", "", "S", "R", 0.93],
  "X-CITY-LIMA": ["Lima Cup", "classic", "S", "LIM", "flute", "ear", "marble", "player", "G", "R", 0.97],
  "X-CITY-BOGOTÁ": ["Bogotá Cup", "classic", "S", "BOG", "chalice", "square", "ebony", "crown", "S", "G", 0.85],
  "X-CITY-ASUNCIÓN": ["Asunción Cup", "classic", "G", "ASU", "urn", "low", "wood", "", "G", "N", 0.89],
  "X-CITY-MEXICO-CITY": ["Mexico City Cup", "classic", "S", "MEX", "bowl", "curl", "marble", "ball", "S", "E", 0.93],
  "X-CITY-MOSCOW": ["Moscow Cup", "classic", "G", "MOW", "amphora", "scroll", "ebony", "", "G", "R", 0.97],
  "X-CITY-CAIRO": ["Cairo Cup", "classic", "S", "CAI", "bell", "loop", "wood", "player", "S", "K", 0.85],
  "X-CITY-RIYADH": ["Riyadh Cup", "classic", "G", "RUH", "vase", "high", "marble", "crown", "G", "E", 0.89],
  "X-CITY-DOHA": ["Doha Cup", "classic", "S", "DOH", "slab", "swan", "ebony", "", "S", "R", 0.93],
  "X-CITY-MACAPÁ": ["Macapá Cup", "classic", "G", "MCP", "flute", "scroll", "steel", "", "S", "E", 0.89],
  "X-CITY-RIO-BRANCO": ["Rio Branco Cup", "classic", "S", "RBR", "chalice", "high", "marble", "knob", "G", "G", 0.93],
  "X-CITY-BOA-VISTA": ["Boa Vista Cup", "classic", "G", "BVB", "urn", "horn", "green", "ball", "S", "N", 0.97],
  "X-CITY-PORTO-VELHO": ["Porto Velho Cup", "classic", "S", "PVH", "bowl", "square", "wood", "", "G", "E", 0.86],
  "X-CITY-CÓRDOBA": ["Córdoba Cup", "classic", "G", "COR", "amphora", "curl", "blue", "player", "S", "N", 0.91],
  "X-CITY-CALI": ["Cali Cup", "classic", "S", "CLO", "bell", "loop", "ebony", "crown", "G", "R", 0.89],
  "X-CITY-ISTANBUL": ["Istanbul Cup", "classic", "G", "IST", "vase", "swan", "red", "", "S", "R", 0.93],
  "X-CITY-BELGRADE": ["Belgrade Cup", "classic", "S", "BEG", "slab", "square", "marble", "knob", "G", "R", 0.97],
  "X-CITY-BUDAPEST": ["Budapest Cup", "classic", "G", "BUD", "flute", "curl", "green", "ball", "S", "E", 0.86],
  "X-CITY-GOTHENBURG": ["Gothenburg Cup", "classic", "S", "GOT", "chalice", "high", "wood", "", "G", "N", 0.91],
  "X-CITY-DUBAI": ["Dubai Cup", "classic", "G", "DXB", "urn", "swan", "blue", "player", "S", "E", 0.89],
  "X-CITY-AL-HASA": ["Al-Hasa Cup", "classic", "S", "HASA", "bowl", "ear", "ebony", "crown", "G", "E", 0.93],
  "X-CITY-DAKAR": ["Dakar Cup", "classic", "G", "DKR", "amphora", "low", "red", "", "S", "G", 0.97],
  "X-CITY-AUCKLAND": ["Auckland Cup", "classic", "S", "AKL", "bell", "scroll", "steel", "knob", "G", "K", 0.86],
  "X-CITY-ABC-PAULISTA": ["ABC Paulista Cup", "classic", "G", "ABC", "vase", "high", "green", "ball", "S", "R", 0.91],
  "X-CITY-MANCHESTER": ["Manchester Cup", "classic", "S", "MAN", "slab", "ear", "wood", "", "G", "N", 0.89],
  "X-CITY-BIRMINGHAM": ["Birmingham Cup", "classic", "G", "BHM", "flute", "low", "blue", "player", "S", "N", 0.93],
  "X-CITY-LIVERPOOL": ["Liverpool Cup", "classic", "S", "LIV", "chalice", "loop", "ebony", "crown", "G", "R", 0.97],
  "X-CITY-PORTO": ["Porto Cup", "classic", "G", "OPO", "urn", "high", "red", "", "S", "N", 0.86],
  "X-CITY-FUNCHAL": ["Funchal Cup", "classic", "S", "FNC", "bowl", "horn", "steel", "knob", "G", "E", 0.91],
  "X-CITY-ATHENS": ["Athens Cup", "classic", "G", "ATH", "amphora", "square", "marble", "ball", "S", "N", 0.89],
  "X-CITY-PARIS": ["Paris Cup", "classic", "S", "PAR", "bell", "curl", "wood", "", "G", "N", 0.93],
  "X-CITY-BARCELONA": ["Barcelona Cup", "classic", "G", "BCN", "vase", "loop", "blue", "player", "S", "R", 0.97],
  "X-CITY-STOCKHOLM": ["Stockholm Cup", "classic", "S", "STO", "slab", "ear", "ebony", "crown", "G", "G", 0.86],
  "X-CITY-COPENHAGEN": ["Copenhagen Cup", "classic", "G", "CPH", "flute", "low", "red", "", "S", "R", 0.91],
  "X-CITY-BUCHAREST": ["Bucharest Cup", "classic", "S", "BUC", "chalice", "curl", "steel", "knob", "G", "N", 0.89],
  "X-CITY-ZAGREB": ["Zagreb Cup", "classic", "G", "ZAG", "urn", "loop", "marble", "ball", "S", "R", 0.93],
  "X-CITY-TEL-AVIV": ["Tel Aviv Cup", "classic", "S", "TLV", "bowl", "swan", "green", "", "G", "N", 0.97],
  "X-CITY-LA-PAZ": ["La Paz Cup", "classic", "G", "LPB", "amphora", "ear", "blue", "player", "S", "G", 0.86],
  "X-CITY-MENDOZA": ["Mendoza Cup", "classic", "S", "MDZ", "bell", "low", "ebony", "crown", "G", "R", 0.91],
  "X-CITY-CAMPO-GRANDE": ["Campo Grande Cup", "classic", "G", "CGR", "vase", "high", "green", "knob", "S", "E", 0.93],
  "X-CITY-PALMAS": ["Palmas Cup", "classic", "S", "PMW", "flute", "ear", "blue", "ball", "G", "G", 0.97],
  "X-CITY-REYKJAVÍK": ["Reykjavík Cup", "classic", "S", "RVK", "urn", "horn", "blue", "crown", "S", "N", 0.91],
  "X-CITY-ANTANANARIVO": ["Antananarivo Cup", "classic", "G", "TNR", "bowl", "swan", "red", "", "G", "E", 0.89],
  "X-CITY-BAIXADA-FLUMINENSE": ["Baixada Fluminense Cup", "classic", "G", "BXD", "slab", "low", "marble", "ball", "S", "G", 0.86],
  "X-CITY-CAMPINAS": ["Campinas Cup", "classic", "S", "CPQ", "vase", "square", "steel", "player", "S", "E", 0.9],
  "X-CITY-PIRACICABA": ["Piracicaba Cup", "classic", "G", "PIR", "slab", "curl", "blue", "", "G", "K", 0.94],
  "X-CITY-SÃO-JOSÉ-DO-RIO-PRETO": ["São José do Rio Preto Cup", "classic", "S", "SJP", "flute", "loop", "wood", "crown", "G", "G", 0.97],
  "X-CITY-ALTO-TIETÊ": ["Alto Tietê Cup", "classic", "G", "ALT", "chalice", "swan", "red", "knob", "S", "N", 0.86],
  "X-CITY-CAXIAS-DO-SUL": ["Caxias do Sul Cup", "classic", "S", "CXJ", "urn", "ear", "ebony", "ball", "S", "R", 0.9],
  "X-CITY-PELOTAS": ["Pelotas Cup", "classic", "G", "PET", "bowl", "low", "green", "player", "G", "E", 0.94],
  "X-CITY-JOINVILLE": ["Joinville Cup", "classic", "S", "JOI", "vase", "low", "marble", "", "G", "R", 0.97],
  "X-CITY-ARACAJU": ["Aracaju Cup", "classic", "G", "AJU", "slab", "scroll", "steel", "crown", "S", "N", 0.86],
  "X-CITY-MACEIÓ": ["Maceió Cup", "classic", "S", "MCZ", "flute", "high", "blue", "knob", "S", "G", 0.9],
  "X-CITY-JOÃO-PESSOA": ["João Pessoa Cup", "classic", "G", "JPA", "chalice", "horn", "wood", "ball", "G", "K", 0.94],
  "X-CITY-CARIRI": ["Cariri Cup", "classic", "S", "CRI", "urn", "square", "red", "player", "G", "E", 0.97],
  "X-CITY-GREATER-BUENOS-AIRES": ["Greater Buenos Aires Cup", "classic", "G", "GBA", "vase", "curl", "ebony", "", "S", "N", 0.86],
  "X-CITY-MEDELLÍN": ["Medellín Cup", "classic", "S", "MDE", "slab", "loop", "green", "crown", "S", "G", 0.9],
  "X-CITY-QUITO": ["Quito Cup", "classic", "G", "UIO", "flute", "swan", "marble", "knob", "G", "R", 0.94],
  "X-CITY-NEWCASTLE": ["Newcastle Cup", "classic", "S", "NCL", "chalice", "ear", "steel", "ball", "G", "K", 0.97],
  "X-CITY-SHEFFIELD": ["Sheffield Cup", "classic", "G", "SHF", "vase", "scroll", "blue", "player", "S", "R", 0.86],
  "X-CITY-LEEDS": ["Leeds Cup", "classic", "S", "LBA", "slab", "high", "wood", "", "S", "G", 0.9],
  "X-CITY-GLASGOW": ["Glasgow Cup", "classic", "G", "GLA", "flute", "horn", "red", "crown", "G", "N", 0.94],
  "X-CITY-RUHR": ["Ruhr Cup", "classic", "S", "NRW", "bell", "ear", "ebony", "knob", "G", "K", 0.97],
  "X-CITY-COLOGNE": ["Cologne Cup", "classic", "G", "CGN", "amphora", "horn", "green", "ball", "S", "R", 0.86],
  "X-CITY-MILAN": ["Milan Cup", "classic", "S", "MIL", "bell", "square", "marble", "player", "S", "R", 0.9],
  "X-CITY-ROME": ["Rome Cup", "classic", "G", "ROM", "vase", "high", "steel", "", "G", "E", 0.94],
  "X-CITY-NAPLES": ["Naples Cup", "classic", "S", "NAP", "chalice", "low", "blue", "crown", "G", "N", 0.97],
  "X-CITY-SANTA-MARIA-DA-FEIRA": ["Santa Maria da Feira Cup", "classic", "G", "SMF", "amphora", "swan", "wood", "knob", "S", "N", 0.86],
  "X-CITY-RABAT": ["Rabat Cup", "classic", "S", "RBA", "slab", "curl", "red", "ball", "S", "G", 0.9],
  "X-CITY-TOKYO": ["Tokyo Cup", "classic", "G", "TYO", "urn", "horn", "ebony", "player", "G", "E", 0.94],
  "X-CITY-SEOUL": ["Seoul Cup", "classic", "S", "SEL", "bell", "scroll", "green", "", "G", "R", 0.97],
  "BRA-A": ["Campeonato Brasileiro Série A", "brasileiro", "S", "CBF"],
  "BRA-PR-1": ["Campeonato Paranaense", "modern", "G", "FPF", "beams", "none", "gold", "G", 16, 0.83],
  "BRA-MG-1": ["Campeonato Mineiro", "classic", "S", "FMF", "urn", "scroll", "wood", "", "S", "N", 0.93],
  "BRA-BA-1": ["Campeonato Baiano", "classic", "G", "FBF", "chalice", "curl", "ebony", "crown", "G", "R", 0.95],
  "BRA-SP-1": ["Campeonato Paulista Série A1", "paulista", "G", "A1"],
  "BRA-RJ-1": ["Campeonato Carioca", "classic", "G", "FERJ", "urn", "swan", "wood", "", "G", "", 0.92],
  "BRA-CE-1": ["Campeonato Cearense", "modern", "S", "FCF", "pillars", "map", "steel", "G", 10],
  "BRA-RS-1": ["Campeonato Gaúcho", "modern", "S", "FGF", "facet", "none", "steel", "S", 16, 1.05],
  "BRA-GO-1": ["Campeonato Goiano", "modern", "S", "FGF", "sweep", "map", "blue", "G", 10, 0.88],
  "BRA-B": ["Campeonato Brasileiro Série B", "modern", "G", "CBF", "prism", "low", "steel", "S", 13],
  "BRA-SC-1": ["Campeonato Catarinense", "modern", "G", "FCF", "pillars", "G", "marble", "G", 15, 0.82],
  "BRA-AL-1": ["Campeonato Alagoano", "modern", "G", "FAF", "twist", "G", "ebony", "S", 13],
  "BRA-MT-1": ["Campeonato Mato-Grossense", "classic", "S", "FMF", "slab", "square", "steel", "ball", "G", "", 0.89],
  "BRA-SP-2": ["Campeonato Paulista Série A2", "paulista", "G", "A2"],
  "BRA-PA-1": ["Campeonato Paraense", "classic", "S", "FPF", "urn", "curl", "wood", "ball", "S", "R", 0.9],
  "BRA-C": ["Campeonato Brasileiro Série C", "modern", "S", "CBF", "vessel", "G", "steel", "S", 16, 0.89],
  "BRA-RN-1": ["Campeonato Potiguar", "modern", "S", "FNF", "vessel", "G", "ebony", "G", 13, 0.88],
  "BRA-D": ["Campeonato Brasileiro Série D", "modern", "S", "CBF", "beams", "G", "steel", "S", 13, 0.75],
  "BRA-AM-1": ["Campeonato Amazonense", "modern", "G", "FAF", "cradle", "G", "blue", "S", 16, 0.81],
  "BRA-PB-1": ["Campeonato Paraibano", "modern", "G", "FPF", "sweep", "G", "gold", "G", 17, 0.87],
  "BRA-DF-1": ["Campeonato Brasiliense", "modern", "G", "FFDF", "pillars", "G", "blue", "N", 14, 0.88],
  "BRA-MA-1": ["Campeonato Maranhense", "modern", "S", "FMF", "spire", "S", "ebony", "R", 13],
  "BRA-RO-1": ["Campeonato Rondoniense", "classic", "S", "FFER", "bowl", "curl", "wood", "", "S", "E", 0.95],
  "BRA-MS-1": ["Campeonato Sul-Mato-Grossense", "modern", "G", "FFMS", "lyre", "G", "wood", "G", 15],
  "BRA-AP-1": ["Campeonato Amapaense", "modern", "G", "FAF", "pillars", "G", "wood", "G", 15],
  "BRA-PI-1": ["Campeonato Piauiense", "modern", "G", "FFP", "flame", "none", "ebony", "G", 15, 0.85],
  "BRA-RJ-2": ["Campeonato Carioca – 2ª Divisão", "classic", "G", "A2", "vase", "loop", "wood", "", "C", "", 0.85],
  "BRA-TO-1": ["Campeonato Tocantinense", "modern", "G", "FTF", "fork", "G", "ebony", "G", 15, 0.93],
  "BRA-SC-2": ["Campeonato Catarinense – 2ª Divisão", "modern", "G", "FCF", "pillars", "G", "wood", "G", 14, 0.77],
  "BRA-PE-1": ["Campeonato Pernambucano", "classic", "S", "FPF", "slab", "loop", "steel", "", "S", "", 0.99],
  "BRA-AC-1": ["Campeonato Acreano", "classic", "G", "FFAC", "bell", "scroll", "wood", "", "G", "", 0.97],
  "BRA-SE-1": ["Campeonato Sergipano", "modern", "S", "FSF", "cradle", "G", "steel", "S", 14, 0.98],
  "BRA-RR-1": ["Campeonato Roraimense", "modern", "S", "FRF", "spire", "G", "steel", "S", 14, 0.89],
  "BRA-ES-1": ["Campeonato Capixaba", "modern", "S", "FES", "spire", "hoop", "ebony", "S", 20],
  "BRA-CE-2": ["Campeonato Cearense – 2ª Divisão", "modern", "S", "FCF", "lyre", "map", "steel", "G", 9],
  "BRA-SP-3": ["Campeonato Paulista Série A3", "paulista", "G", "A3"],
  "BRA-RS-2": ["Campeonato Gaúcho – 2ª Divisão", "classic", "G", "FGF", "slab", "square", "ebony", "ball", "S", "E", 0.9],
  "BRA-PE-2": ["Campeonato Pernambucano – 2ª Divisão", "classic", "S", "FPF", "slab", "square", "green", "", "G", "N", 0.88],
  "BRA-BA-2": ["Campeonato Baiano – 2ª Divisão", "modern", "G", "FBF", "lyre", "G", "ebony", "G", 16, 0.91],
  "BRA-AM-2": ["Campeonato Amazonense – 2ª Divisão", "modern", "S", "FAF", "spire", "G", "ebony", "K", 17, 0.9],
  "BRA-GO-2": ["Campeonato Goiano – 2ª Divisão", "classic", "G", "FGF", "bowl", "loop", "blue", "knob", "G", "N", 0.94],
  "BRA-MT-2": ["Campeonato Mato-Grossense – 2ª Divisão", "modern", "G", "FMF", "sweep", "G", "steel", "S", 14, 0.86],
  "BRA-AL-2": ["Campeonato Alagoano – 2ª Divisão", "modern", "G", "FAF", "pillars", "G", "ebony", "S", 13, 0.84],
  "BRA-PR-2": ["Campeonato Paranaense – 2ª Divisão", "modern", "G", "FPF", "fork", "none", "gold", "G", 16, 0.89],
  "BRA-MG-2": ["Campeonato Mineiro – 2ª Divisão", "modern", "G", "FMF", "spire", "G", "red", "G", 12, 0.94],
  "BRA-RJ-3": ["Campeonato Carioca Série B1", "classic", "S", "B1", "bell", "loop", "wood", "knob", "S", "", 0.9],
  "BRA-SP-4": ["Campeonato Paulista Série A4", "paulista", "G", "A4"],
  "BRA-PA-2": ["Campeonato Paraense – 2ª Divisão", "modern", "G", "FPF", "vessel", "map", "ebony", "G", 8],
  "ARG-1": ["Liga Profesional", "classic", "S", "AFA", "urn", "high", "ebony", "knob", "S", "", 0.92],
  "ARG-2": ["Primera Nacional (formerly Primera B Nacional)", "classic", "S", "AFA", "chalice", "loop", "wood", "", "S", "", 0.85],
  "CHI-1": ["Liga de Primera", "classic", "S", "ANFP", "bell", "swan", "wood", "", "S", "", 0.9],
  "PER-1": ["Liga 1", "modern", "S", "LIGA1", "facet", "none", "ebony", "S", 15, 0.84],
  "BOL-1": ["División Profesional", "classic", "S", "FBF", "flute", "horn", "steel", "", "G", "N", 0.91],
  "URU-1": ["Liga AUF Uruguaya", "classic", "S", "AUF", "urn", "scroll", "wood", "knob", "S", "", 0.98],
  "VEN-1": ["Liga FUTVE", "classic", "S", "FUTVE", "amphora", "curl", "ebony", "", "S", "", 0.94],
  "PAR-1": ["División de Honor", "modern", "G", "APF", "pillars", "G", "gold", "C", 15, 0.95],
  "COL-1": ["Liga BetPlay DIMAYOR", "modern", "S", "DIMAYOR", "pillars", "S", "steel", "S", 17, 0.79],
  "USA-1": ["Major League Soccer", "mls", "S", "MLS"],
  "USA-2": ["USL Championship", "classic", "S", "USL", "chalice", "ear", "ebony", "", "S", "N", 0.89],
  "MEX-1": ["Liga MX", "ligaMX", "S", "MX"],
  "FRA-1": ["Ligue 1", "france", "G", "L1"],
  "FRA-2": ["Ligue 2", "french2", "S", "L2"],
  "GER-1": ["Bundesliga", "plate", "S", "DFB", "meister", "E", 11],
  "GER-2": ["2. Bundesliga", "plate", "S", "2.BL", "zweite", "S", 9],
  "POR-1": ["Liga Portugal", "ligaPT", "S", "LP"],
  "ESP-1": ["LaLiga", "classic", "S", "RFEF", "chalice", "horn", "ebony", "", "S", "", 1.04],
  "ESP-2": ["LaLiga Hypermotion", "classic", "S", "RFEF", "slab", "horn", "ebony", "", "S", "R", 0.93],
  "ENG-1": ["Premier League", "premier", "S", "PL"],
  "ENG-2": ["EFL Championship", "classic", "S", "EFL", "bell", "curl", "steel", "player", "S", "N", 0.88],
  "ENG-3": ["EFL League One", "classic", "S", "EFL", "urn", "ear", "steel", "", "S", "N", 0.89],
  "ENG-4": ["EFL League Two", "classic", "S", "EFL", "chalice", "swan", "ebony", "", "S", "N", 0.9],
  "ENG-5": ["National League (Vanarama)", "classic", "S", "NL", "flute", "low", "ebony", "", "S", "K", 0.88],
  "SCO-1": ["Scottish Premiership", "classic", "S", "SPFL", "slab", "square", "steel", "", "S", "", 0.96],
  "RUS-1": ["Russian Premier League", "modern", "S", "RPL", "spire", "G", "ebony", "S", 18, 0.84],
  "NED-1": ["Eredivisie", "plate", "S", "KNVB", "laurel", "S", 18],
  "TUR-1": ["Süper Lig", "modern", "S", "TFF", "lyre", "G", "steel", "G", 18, 0.91],
  "ITA-1": ["Serie A", "seriea", "G", "A"],
  "ITA-2": ["Serie B", "modern", "S", "B", "twist", "S", "steel", "S", 14, 0.87],
  "BEL-1": ["Belgian Pro League", "modern", "B", "PRO", "vessel", "none", "ebony", "B", 16, 1.03],
  "CHN-1": ["Chinese Super League", "modern", "G", "CSL", "column", "G", "green", "G", 15, 0.84],
  "RSA-1": ["Premiership", "modern", "S", "PSL", "twist", "none", "steel", "G", 14, 0.95],
  "AUS-1": ["A-League Men", "plate", "S", "A-LEAGUE", "ring"],
  "KSA-1": ["Saudi Pro League", "classic", "S", "SPL", "bell", "ear", "ebony", "ball", "G", "N", 0.86],
  "JPN-1": ["J1 League", "plate", "S", "J1", "laurel", "G", 16],
  "GER-3": ["3. Liga", "modern", "S", "3.LIGA", "sweep", "none", "green", "S", 16, 0.77],
  "SUI-1": ["Swiss Super League", "classic", "G", "SFL", "flute", "loop", "ebony", "", "S", "", 0.9],
  "POR-2": ["Liga Portugal 2", "modern", "S", "LP2", "column", "S", "steel", "S", 14],
  "ESP-3": ["Primera Federación (2 groups)", "modern", "S", "RFEF", "fan", "none", "blue", "S", 16, 0.93],
  "KSA-2": ["Saudi First Division League", "modern", "G", "YELO", "facet", "none", "green", "E", 15, 0.82],
  "ENG-FAC": ["FA Cup", "facup", "S", "FA"],
  "ENG-EFL": ["EFL Cup", "classic", "S", "EFL", "urn", "swan", "ebony", "", "S", "E", 0.92],
  "ESP-CDR": ["Copa del Rey", "classic", "S", "RFEF", "chalice", "square", "ebony", "", "S", "R", 1.02],
  "ESP-SUP": ["Supercopa de España", "classic", "S", "RFEF", "amphora", "loop", "ebony", "", "S", "", 1.02],
  "GER-POK": ["DFB-Pokal", "dfb", "G", "DFB"],
  "ITA-CI": ["Coppa Italia", "classic", "G", "FIGC", "flute", "none", "gold", "", "G", "", 0.92],
  "FRA-CDF": ["Coupe de France", "classic", "S", "FFF", "vase", "curl", "wood", "player", "S", "", 0.85],
  "POR-TP": ["Taça de Portugal", "portugal", "S", "FPF"],
  "POR-TL": ["Taça da Liga", "modern", "G", "LP", "column", "C", "ebony", "K", 17, 0.86],
  "NED-KNVB": ["KNVB Cup", "knvb", "S", "KNVB"],
  "BEL-CUP": ["Belgian Cup", "classic", "S", "RBFA", "flute", "horn", "steel", "", "S", "N", 0.83],
  "SCO-SC": ["Scottish Cup", "classic", "S", "SFA", "amphora", "curl", "steel", "player", "S", "N", 0.9],
  "SCO-LC": ["Scottish League Cup", "classic", "S", "SPFL", "bowl", "high", "ebony", "", "S", "", 1.05],
  "SUI-CUP": ["Swiss Cup", "classic", "S", "SFV", "chalice", "ear", "wood", "knob", "S", "R", 0.91],
  "TUR-CUP": ["Turkish Cup", "classic", "S", "TFF", "flute", "square", "red", "", "S", "R", 0.84],
  "RUS-CUP": ["Russian Cup", "classic", "C", "RFS", "bowl", "scroll", "ebony", "ball", "G", "R", 0.96],
  "KSA-KC": ["King's Cup", "classic", "G", "SAFF", "bell", "high", "green", "ball", "G", "E", 0.88],
  "RSA-NC": ["Nedbank Cup", "modern", "S", "NEDBANK", "sweep", "S", "green", "E", 15, 0.94],
  "BRA-CUP": ["Copa do Brasil", "brasil", "S", "CBF"],
  "COPINHA": ["Copa São Paulo de Futebol Júnior", "classic", "G", "FPF", "urn", "swan", "ebony", "crown", "G", "R", 0.96],
  "ARG-CUP": ["Copa Argentina", "modern", "S", "AFA", "fork", "S", "steel", "S", 16, 0.98],
  "CHI-CUP": ["Copa Chile", "modern", "S", "CHILE", "spire", "none", "red", "S", 14, 0.74],
  "COL-CUP": ["Copa Colombia", "modern", "B", "DIMAYOR", "sweep", "B", "blue", "G", 15, 0.87],
  "PAR-CUP": ["Copa Paraguay", "classic", "S", "APF", "bell", "horn", "steel", "", "S", "R", 0.94],
  "URU-CUP": ["Copa AUF Uruguay", "modern", "S", "AUF", "vessel", "S", "wood", "S", 18, 0.88],
  "VEN-CUP": ["Copa Venezuela", "modern", "G", "FVF", "fan", "G", "blue", "G", 13, 0.86],
  "BOL-CUP": ["Copa Bolivia", "classic", "S", "FBF", "vase", "square", "ebony", "", "S", "N", 0.9],
  "USA-USOC": ["U.S. Open Cup", "classic", "S", "USSF", "vase", "loop", "wood", "", "S", "", 1.07],
  "JPN-EC": ["Emperor's Cup", "classic", "S", "JFA", "bowl", "curl", "wood", "", "S", "", 0.99],
  "JPN-LC": ["J.League Cup", "classic", "S", "JFA", "bell", "swan", "steel", "ball", "S", "", 0.8],
  "CHN-FAC": ["Chinese FA Cup", "classic", "G", "CFA", "flute", "ear", "blue", "", "G", "R", 0.86],
  "AUS-AC": ["Australia Cup", "classic", "S", "AUS", "urn", "loop", "ebony", "knob", "S", "N", 0.89],
  "LIBERTADORES": ["Copa Libertadores", "libertadores", "S", "CONMEBOL"],
  "SUDAMERICANA": ["Copa Sul-Americana", "sudamericana", "S", "CONMEBOL"],
  "CHAMPIONS": ["Champions League", "champions", "S", "UEFA"],
  "EUROPA": ["Europa League", "europa", "S", "UEFA"],
  "CONFERENCE": ["Conference League", "conference", "S", "UEFA"],
  "CONCACAF": ["CONCACAF Champions Cup", "modern", "S", "CONCACAF", "vessel", "none", "ebony", "E", 15, 0.98],
  "AFC": ["AFC Champions League Elite", "classic", "S", "AFC", "flute", "high", "steel", "", "S", "", 0.97],
  "CAF": ["CAF Champions League", "modern", "S", "CAF", "beams", "G", "ebony", "G", 19, 0.92],
  "SUPERCUP-UEFA": ["UEFA Super Cup", "super", "S", "UEFA"],
  "RECOPA": ["Recopa Sudamericana", "recopa", "G", "CSF"],
  "WORLDCUP": ["FIFA World Cup", "world", "G", "FIFA"],
  "EURO": ["UEFA Euro", "euro", "S", "UEFA"],
  "COPA": ["Copa América", "copa", "S", "CSF"],
  "AFCON": ["Africa Cup of Nations", "afcon", "G", "CAF"],
  "ASIANCUP": ["AFC Asian Cup", "asian", "S", "AFC"],
  "GOLDCUP": ["CONCACAF Gold Cup", "classic", "G", "GOLD", "slab", "horn", "foot", "", "G", "", 1.02],
  "NATIONSLEAGUE": ["UEFA Nations League", "nations", "S", "UEFA"],
  "FINALISSIMA": ["Finalissima", "finalissima", "S", "UEFA"],
  "CLUBWC": ["FIFA Club World Cup", "clubworld", "G", "FIFA"],
  "INTERCONTINENTAL": ["FIFA Intercontinental Cup", "intercontinental", "S", "FIFA"],
  "USA-1#shield": ["Supporters' Shield", "plate", "S", "MLS", "shield", "N", 12],
  "USA-2#shield": ["Players' Shield", "plate", "S", "USL", "shield", "K", 16],
  "PER-1#apertura": ["Liga 1 Apertura", "modern", "S", "LIGA1", "facet", "none", "ebony", "S", 15, 0.84],
  "PER-1#clausura": ["Liga 1 Clausura", "modern", "S", "LIGA1", "facet", "none", "ebony", "S", 15, 0.84],
  "URU-1#apertura": ["Liga AUF Uruguaya Apertura", "classic", "S", "AUF", "amphora", "swan", "wood", "knob", "S", "N", 0.93],
  "URU-1#intermedio": ["Liga AUF Uruguaya Intermedio", "classic", "S", "AUF", "chalice", "ear", "wood", "", "S", "R", 0.93],
  "URU-1#clausura": ["Liga AUF Uruguaya Clausura", "classic", "S", "AUF", "urn", "swan", "wood", "ball", "S", "N", 0.91],
  "AUS-1#premiers": ["A-League Men Premiers' Plate", "plate", "S", "PREMIERS", "laurel", "G", 12],
  "BRA-RJ-1#tg": ["Campeonato Carioca Taça Guanabara", "classic", "S", "FERJ", "chalice", "scroll", "wood", "", "S", "", 0.94],
  "ARG-1#apertura": ["Liga Profesional Apertura", "classic", "S", "AFA", "urn", "high", "ebony", "knob", "S", "", 0.92],
  "MEX-1#clausura": ["Liga MX Clausura", "ligaMX", "S", "MX"],
  "PAR-1#apertura": ["División de Honor Apertura", "modern", "G", "APF", "pillars", "G", "gold", "C", 15, 0.95],
  "COL-1#apertura": ["Liga BetPlay DIMAYOR Apertura", "modern", "S", "DIMAYOR", "pillars", "S", "steel", "S", 17, 0.79]
};
// Each entry uses the competition ID (brackets) and the full name (saved honours).
// Match whole labels before removing season and split-tournament suffixes.
let trophySerial = 0;
const trophyNames = new Map(Object.entries(trophyBook).map(([k,[name]])=>[name,k]));
function trophyKey(value) {
  let s = String(value || "").trim().replace(/^U20-/, "");
  for (const label of [s, s.replace(/[- ]\d{4}(?:[–/-]\d{2,4})?$/, "")]) {
    if (/^X-INTERTOTO#\d+$/.test(label)) return "X-INTERTOTO";
    if (Object.hasOwn(trophyBook,label)) return label;
    if (trophyNames.has(label)) return trophyNames.get(label);
    const root = label.replace(/ (Apertura|Clausura|Finalización)$/, "");
    if (trophyNames.has(root)) return trophyNames.get(root);
  }
  return "";
}

function trophySvg(kind, size=54, metal="gold", competition="") {
  const key = trophyKey(competition);
  const [,design,finish,mark,...args] = trophyBook[key] || ["","classic",metal==="silver"?"S":"G","", "chalice","loop","ebony"];
  const uid = "prize" + ++trophySerial;
  const paints = {
    S:"425068 c5d6e1 ffffff a9bbc8 65758b e4eff0 ffffff 7b8c9b 364559 aebfca",
    G:"824115 e2a335 ffffbb f4c950 b46b13 f7c94d fff5b2 ce8f21 804015 f3bc45",
    B:"562722 ad5a30 f1b984 b7613e 8f4024 d78d65 f6ca9b 944528 6b2414",
    W:"231314 60331f 904a29 41221d 532311 844531 361919",
    K:"060e19 263544 455262 172231 0d151d 253241 060917",
    C:"497980 d9ffff ffffff 8fbfc9 528a99 d8faff 77a2ae",
    E:"05312d 077354 52c59a 096550 063d36 15957c 052222",
    R:"701b21 f85956 b20d25 81051c f73729 840f1e",
    N:"0f2053 5290cb 194687 0c2955 2274ab 081944"
  };
  const used = new Set();
  const paint = x => {
    if (!Object.hasOwn(paints,x) && !/^[SGBC][rv]$/.test(x)) return x;
    used.add(x);
    return `url(#${uid}${x})`;
  };
  function gradient(x) {
    const stops = paints[x[0]].split(" ");
    const tag = x.endsWith("r") ? "radialGradient" : "linearGradient";
    const axis = x.endsWith("r") ? 'cx=".32" cy=".24" r=".8"' : x.endsWith("v") ? 'x2="0" y2="1"' : 'x2="1" y2="0"';
    const colors = x.endsWith("r") ? ["ffffff",stops[2],stops[3],stops[1],stops[0],stops[5]] : stops;
    return `<${tag} id="${uid}${x}" ${axis}>${colors.map((v,i)=>`<stop offset="${i/(colors.length-1)}" stop-color="#${v}"/>`).join("")}</${tag}>`;
  }
  const edge="#17203398", hi="#ffffffad", shade="#111e344f";
  const p=(d,c=finish,stroke=edge,w=.52)=>`<path d="${d}" fill="${paint(c)}" stroke="${paint(stroke)}" stroke-width="${w}"/>`;
  const l=(d,c,w=1)=>p(d,"none",c,w);
  const e=(x,y,rx,ry,c,stroke=edge,w=.5)=>`<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${paint(c)}" stroke="${paint(stroke)}" stroke-width="${w}"/>`;
  const disk=(x,y,r,c,stroke=edge,w=.5)=>e(x,y,r,r,c,stroke,w);
  const bar=(y,w,h,c=finish,r=1)=>`<rect x="${50-w/2}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${paint(c)}" stroke="${edge}" stroke-width=".45"/>`;
  const g=(transform,art)=>`<g transform="${transform}">${art}</g>`;
  const at=(x,y,s,art)=>g(`translate(${x} ${y}) scale(${s})`,art);
  const pair=art=>art+g("translate(100 0) scale(-1 1)",art);
  const repeat=(n,f)=>Array.from({length:n},(_,i)=>f(i)).join("");
  const radial=(n,cy,f)=>repeat(n,i=>g(`rotate(${360*i/n} 50 ${cy})`,f(i)));
  const word=(y,t,sz=4,c="#203245",w=0)=>t ? `<text x="50" y="${y}" font-family="Arial,sans-serif" font-size="${sz}" font-weight="900" text-anchor="middle" fill="${c}" ${w?`textLength="${w}" lengthAdjust="spacingAndGlyphs"`:""}>${t}</text>`:"";
  const star=(x,y,r,c)=>at(x,y,r/10,p("M0-10 2.6-3.3 9.6-3 4 1.6 6 8 0 4.7-6 8-4 1.6-9.6-3-2.6-3.3Z",c));
  const tube=(d,c=finish,w=5)=>l(d,edge,w+.9)+l(d,c,w)+l(d,hi,w*.24);
  const badge=(y,label,r=7,c=finish)=>disk(50,y,r,c+"v")+disk(50,y,r*.8,c)+word(y+1.6,label,4,"#263443",r*1.32);
  const ball=(y,r,c=finish,pattern=true)=>disk(50,y,r,c+"r")+(pattern?at(50,y,r/20,
    p("M-2-10 6-5 4 4-6 5-10-4Z",shade)+l("M-2-10 0-17 8-18M6-5 15-7 19 0M4 4 9 11 6 18M-6 5-10 13-17 10M-10-4-17-7-14-14M-17-7-20 0M0-17-6-19M15-7 14-14M9 11 16 11M-10 13-6 19",shade,1.1)):"")+e(50-r*.38,y-r*.5,r*.28,r*.11,hi,"none");
  const globe=(y,r,c)=>ball(y,r,c,false)+at(50,y,r/20,e(0,0,10,19,"none",shade,1)+l("M-20 0H20M0-20V20M-17-10Q0-5 17-10M-17 10Q0 5 17 10",shade,1));
  const plates=(y,w,h,n,c)=>repeat(n,i=>g(`translate(${(i-(n-1)/2)*w/n} 0)`,bar(y,w/n-1.15,h,c,.4)+l(`M47.8 ${y+h*.42}h4.4m-4 1.5h3.6`,shade,.5)));
  function base(type="ebony",label=mark,c=finish) {
    const body=({wood:"W",steel:"S",gold:"G",glass:"C",green:"E",blue:"N",red:"R",marble:"K"})[type]||"K";
    if(type==="foot")return bar(95,33,4,c)+p("M34 99Q33 106 26 107H74Q67 106 66 99Z",c)+bar(107,50,4,c+"v")+bar(111,52,2,c);
    return bar(95,41,3,c)+p("M29 98H71L74 110H26Z",body)+bar(109,50,3,body)+bar(112,52,1.5,"K")
      +(type==="marble"?l("M30 108 36 106 38 102 44 99M64 99 58 103 61 104 56 108",hi,.55):"")
      +(label?bar(100,28,7,c,.6)+word(105.1,label,4.4,"#28303b",Math.min(24,label.length*3.1)):"");
  }
  const figure=(y,s,c)=>at(50,y,s,disk(-1,-9,2.3,c+"r")+p("M-3-6Q0-8 3-6L9-4 8-2 3-3 2 2 8 4 11 2 12 4 8 7 1 5-2 12H-6L-3 9-3 2-4-3-9 2-10 0Z",c));
  const ribbon=(x,y,c)=>pair(g(`translate(${x} ${y})`,p("M0 0Q-4 8-1 17T-6 45L-2 43 0 47Q8 25 4 16T6 0Z",c)+l("M2 1Q-1 6 1 15T-3 39",hi,.8)));

  // Turned metalwork. The body and its fittings are drawn on a common 60-unit rim.
  function classic(form,grip,stand,lid="",trim="",ties="",width=1) {
    const c=finish, t=trim||c;
    const forms={
      chalice:"M20 0H80Q80 41 55 49H45Q20 41 20 0Z",
      urn:"M20 0H80C66 19 90 37 56 49H44C10 37 34 19 20 0Z",
      bell:"M20 0H80C61 20 82 39 55 49H45C18 39 39 20 20 0Z",
      bowl:"M20 0H80Q77 38 55 39L53 49H47L45 39Q23 38 20 0Z",
      amphora:"M20 0H80C65 12 67 17 74 24Q85 40 55 49H45Q15 40 26 24C33 17 35 12 20 0Z",
      vase:"M20 0H80Q70 14 74 26Q74 46 55 49H45Q26 46 26 26Q30 14 20 0Z",
      slab:"M20 0H80L74 34 55 49H45L26 34Z",
      flute:"M20 0H80Q67 14 55 49H45Q33 14 20 0Z"
    };
    const grips={
      curl:"M28 12C-2-16-1 16 17 26Q28 31 32 39M17 6Q7 14 15 16",
      loop:"M24 8C-6-6 3 30 31 34",
      ear:"M28 13C9-16 3-1 9 13Q16 33 35 37",
      scroll:"M29 13C19-5 4-3 7 9S22 20 21 29Q19 37 35 39M10 6Q18 11 14 14",
      square:"M28 6 7 2 11 26 33 39",
      horn:"M27 9 5-5Q9 26 35 38",
      low:"M26 12C-2 4 11 38 35 36",
      high:"M28 9C16-18-1-8 12 16L33 39",
      swan:"M28 8C16 16 12-12 7 2C4 18 24 18 23 29Q22 35 35 40"
    };
    const top=lid?26:grip==="high"?17:11;
    const height=({bowl:46,flute:76,slab:61,bell:64,amphora:56})[form]||57;
    const h=Math.min(height,82-top), end=top+h;
    const crown=lid==="crown"?p("M22-2 18-20 32-9 40-19 50-8 60-19 68-9 82-20 78-2Z",t)+bar(-6,58,4,t+"v"):
      lid? p("M20-1Q27-13 50-13Q73-13 80-1Z",c)+bar(-5,54,2,t)+bar(-14,12,3,t)+
        (lid==="player"?figure(-19,.55,t):lid==="spire"?p("M45-13 50-23 55-13Z",t):ball(-18,4.8,t,lid==="ball")):"";
    const stem=p(`M44 ${end-3}H56Q51 89 68 94V96H32V94Q49 89 44 ${end-3}Z`)+bar(end-2,17,4,t+"v")+bar(end+3,14,2,t)+bar(92,32,3,c);
    // The narrower trumpet bowls need longer brackets to meet the stem.
    const handle = grips[grip] && (form==="flute" ? grips[grip].replace(/(?:31 34|35 36|33 39|35 38|35 37|32 39|35 39)$/, "45 39") : grips[grip]);
    const body=(handle?pair(tube(handle,t,4)):"")+p(forms[form],c)
      +pair(p(form==="flute"?"M26 3 47 46 36 4Z":"M29 5Q28 35 46 45Q34 35 36 5Z",hi,"none"))
      +l("M23 3Q50 7 77 3",shade,1.2)+bar(-1,62,3,t+"v")
      +(form==="amphora"?bar(13,42,2,t)+bar(17,42,1.5,t):"")
      +(form==="slab"?bar(32,49,2,t)+bar(35,46,1,t):"")
      +(form==="bowl"?l("M24 19Q50 27 76 19",t,2):"")
      +(mark?badge(form==="amphora"?31:20,mark.slice(0,4),form==="flute"?5.8:7,c):"");
    return base(stand,mark,c)+stem+g(`translate(50 ${top}) scale(${width} 1) translate(-50 0)`,crown+g(`scale(1 ${h/49})`,body)+(ties?ribbon(10,7,ties):""));
  }
  function plate(style,gem="G",count=8) {
    const cy=58;
    if(style==="ring")return disk(50,cy,47,"S")+disk(50,cy,44,"Sv")+disk(50,cy,39,"S")
      +disk(50,cy,35,"Sv")+disk(50,cy,31,"S")+disk(50,cy,28,"Sv")
      +disk(50,cy,24,"Gv")+disk(50,cy,21,"S")+disk(50,cy,18,"#182d43")
      +word(22,mark,4.3,"#182531",26);
    const german=style==="meister"||style==="zweite",shield=style==="shield";
    return disk(50,cy,47,finish)+disk(50,cy,45,finish+"v")+disk(50,cy,43,finish)
      +radial(72,cy,()=>l("M50 16v3",shade,.6))
      +disk(50,cy,38,"none",edge,.7)
      +radial(count,cy,()=>german?disk(50,25,4.5,"G")+disk(50,25,3,gem)+disk(49,24,.85,hi):
        shield?star(50,25,3.8,gem):p("M49 29Q42 28 43 22Q49 23 49 29M50 29Q56 26 54 22Q50 22 50 29",finish+"v"))
      +disk(50,cy,27,finish+"v")+disk(50,cy,24,finish)+radial(48,cy,()=>l("M50 35v2",shade,.7))
      +disk(50,cy,19,german?"G":finish+"v")+disk(50,cy,17,finish)
      +(style==="meister"?radial(5,cy,()=>disk(50,45,2.3,gem))+word(60,"DFB",6):
        shield?p("M38 46H62V56Q62 67 50 72Q38 67 38 56Z",gem)+word(58,mark,5,"#fff",17):
        word(60,mark,5.5,"#1d3040",26))+l("M17 32Q36 9 63 18",hi,1.6);
  }
  function modern(form,orb,stand,accent=finish,r=16,w=1) {
    const c=finish;
    const forms={
      sweep:pair(p("M14 12Q13 50 48 63L52 95H33Q43 77 28 60Q12 42 14 12Z",accent))+
        p("M79 22Q72 46 46 59Q33 66 42 94H68Q56 80 61 63Q79 44 79 22Z"),
      fork:pair(p("M16 14L28 21 49 77 46 97H29L35 75Z")+p("M16 14L34 61 27 24Z",accent)),
      flame:p("M30 96C10 57 76 50 67 8C95 44 43 60 53 96Z",accent)+p("M68 96Q69 74 46 52Q27 32 31 10C2 48 51 65 41 96Z"),
      column:p("M22 27H78L64 96H36Z")+pair(p("M22 27L43 44 49 96H36Z",accent))+p("M38 32H62L54 96H45Z"),
      pillars:pair(tube("M26 20Q20 55 40 92",c,7)+tube("M39 28Q29 58 46 94",accent,5))+bar(87,32,7,c),
      cradle:pair(p("M15 15Q14 56 44 76L37 95H57Q43 38 15 15Z",accent)+p("M18 21 41 62 27 28Z",c))+
        p("M86 9Q72 46 36 55Q63 56 44 94H64Q58 74 69 59Q83 39 86 9Z"),
      spire:pair(p("M18 17 37 38 45 94H28L32 67Z",accent))+p("M31 34 50 22 69 34 54 96H46Z")+p("M31 34 50 42 50 96 45 93Z",shade),
      twist:repeat(7,i=>g(`translate(${i*5-15} 0)`,p("M34 30C35 54 72 69 55 96H46C64 65 29 58 26 30Z",i%3===0?accent:c))),
      vessel:p("M20 14Q47 55 31 92H69Q53 55 80 14Z")+pair(p("M20 14 50 73 47 95H39Q42 55 20 14Z",accent)),
      beams:pair(p("M16 13L22 7 46 75 43 96H34L33 60Z",accent)+p("M29 21L37 27 49 67 46 94H42Z"))+bar(91,32,4,c),
      facet:p("M17 14L50 6 83 14 61 72 69 96H31L39 72Z")+pair(p("M17 14L50 41 39 72Z",accent)+p("M17 14L50 41 50 6Z",hi))+p("M50 41 60 72 50 94 40 72Z",c),
      fan:repeat(7,i=>g(`rotate(${(i-3)*7} 50 96)`,p("M46 22L55 14 54 96H46Z",i%2?c:accent))),
      lyre:pair(tube("M19 14Q14 38 34 61T37 94",c,8)+tube("M28 19Q23 39 41 61T44 94",accent,5))+bar(91,36,4,c),
      prism:p("M50 5L74 84 64 96H36L26 84Z")+p("M50 5V91L26 84Z",accent)+p("M50 5 74 84 65 80Z",hi)
    };
    const support = ({
      sweep: "M28 23Q29 49 49 60L56 60Q70 44 72 23Q59 44 28 23Z",
      cradle: "M29 21Q31 47 50 59Q68 44 71 21Q54 39 29 21Z",
      twist: "M19 27L27 38H60L68 27Z",
      fan: "M30 20L36 33H65L70 20Z",
      pillars: "M26 25Q30 41 50 42Q70 41 74 25Q54 37 26 25Z",
      fork: "M24 22Q31 47 50 47Q69 47 76 22L50 35Z",
      beams: "M26 22Q32 48 50 49Q68 48 74 22Q50 40 26 22Z",
      lyre: "M27 22Q30 45 50 45Q70 45 73 22Q52 42 27 22Z"
    })[form];
    const top=orb==="none"?"":orb==="hoop"?disk(50,30,r,"none",accent,5)+ball(30,r*.53,c):
      orb==="low"?ball(76,r,accent):orb==="map"?p("M22 15 41 9 48 15 69 12 76 18 67 32 66 47 50 54 38 41 33 26Z",c)+ball(30,r,accent):
      orb==="planet"?globe(23,r,accent):ball(23,r,orb,orb!=="C");
    return base(stand,mark,c)+bar(91,40,5,c+"v")+g(`translate(50) scale(${w} 1) translate(-50)`,forms[form])+(support && /^[SGBC]$/.test(orb) ? p(support,c) : "")+top+
      (orb==="low"?badge(47,mark,6,c):badge(80,mark,6.2,c));
  }

  function special() {
    switch(design) {
      case "confederations":
        return base("blue","FIFA","G")+bar(82,38,14,"N")+bar(80,40,3,"G")+bar(92,40,3,"G")
          +repeat(6,i=>disk(35+i*6,87.5,2.7,"G")+disk(35+i*6,87.5,1.8,["E","S","R","C","B","N"][i]))
          +p("M30 29Q55 55 33 80H67Q45 55 70 29Z","G")
          +repeat(5,i=>g("translate("+(i*4-8)+" 0)",p("M32 80C64 62 34 51 53 31L62 32C39 56 74 58 40 80Z","G")))
          +globe(23,21,"G")+p("M33 14L44 7 50 12 43 19 46 24 53 28 46 40 43 30 39 25 40 20Z M55 11L65 15 59 22 64 26 55 35 51 24 56 20 52 16Z","#fff2a866",shade);
      case "intertoto":
        return base("steel","INTERTOTO","S")+p("M31 96C56 66 32 61 32 34H68C62 56 45 60 69 96Z","S")
          +p("M31 36Q48 62 41 84Q55 62 42 39Z",hi,"none")+badge(75,"UEFA",6,"S")
          +ball(23,20,"G",false)+l("M31 17Q50 10 69 17M31 29Q50 38 69 29M43 4Q35 22 43 42M57 4Q65 22 57 42",shade,1.4)
          +word(28,"1 X 2",12,"#83531a",32);
      case "copaRio":
        return base("ebony","COPA RIO","S")+bar(90,36,6,"Sv")
          +p("M28 91Q46 83 43 70H57Q54 83 72 91Z","S")+bar(71,21,4,"Sv")
          +p("M13 12H87Q73 24 78 38C84 60 64 63 56 72H44C36 63 16 60 22 38Q27 24 13 12Z","S")
          +repeat(11,i=>{const x=(i-5)/5;return l(`M${50+26*x} 34Q${59+29*x} 52 ${48+8*x} 68`,shade,2.3)
            +l(`M${49+26*x} 34Q${57+29*x} 52 ${47+8*x} 68`,hi,1.4)})
          +bar(29,55,4,"Sv")+bar(24,54,2,"S")+e(50,12,38,6,"Sv")+e(50,12,35,4,"K")+l("M14 12Q51 20 86 12",hi,1.6);
      case "copaPaulista":
        return base("ebony","PAULISTA","G")+p("M24 96L32 84Q46 78 38 66L25 9Q50 3 75 9L62 66Q54 78 68 84L76 96Z","G")
          +pair(p("M25 12L39 69L33 49Z",shade)+tube("M26 29Q23 58 43 74","G",3))
          +e(50,9,25,4,"Gv")+l("M28 18Q50 24 72 18M33 49Q50 54 67 49",shade,1.3)
          +badge(30,"FPF",7,"G")+bar(74,29,4,"Gv")+bar(84,39,3,"Gv")+word(93,"COPA PAULISTA",4,"#653810",38);
      case "copaFgf":
        return base("marble","FGF","G")+bar(91,40,5,"Gv")
          +p("M26 10H74L65 84Q66 91 71 92H29Q34 91 35 84Z","S")
          +pair(p("M25 10L34 88L39 89L30 10Z","G"))
          +e(50,10,25,5,"Gv")+e(50,9,23,3,"K")+bar(15,49,5,"Gv")
          +p("M39 34L50 31L61 34L60 49L50 57L40 49Z","G")
          +ball(43,6,"S")+word(66,"COPA FGF",4.3,"#645022",26)+bar(82,32,3,"Gv");
      case "sulSudeste":
        return base("ebony","CBF","S")+bar(84,45,12,"K")+bar(83,44,2,"Sv")
          +p("M26 5Q50 11 74 9L69 56Q66 70 56 83H44Q33 68 31 56Z","S")
          +p("M27 5L34 14L42 73L32 54Z","N")+p("M70 12L66 53L57 75L63 13Z",shade)
          +p("M50 18Q52 34 65 35Q52 37 50 53Q48 37 35 35Q48 33 50 18Z","G","#623c15",.8)
          +p("M50 27L55 35L50 42L45 35Z","S")+l("M33 56L65 55M35 60L63 59M37 64L61 63M39 68L59 67",hi,1.4)
          +word(92,"SUL-SUDESTE",4,"#fff2d0",34);
      case "nordeste":                        // ten rings on four rods between two tall handles, as the real one
        return base("ebony","CBF","G")+p("M28 97Q34 88 40 86H60Q66 88 72 97Z","G")+bar(84,30,4,"Gv")
          +pair(tube("M37 82C24 62 8 34 14 14Q18 1 30 4Q37 7 36 17","G",3.4))
          +repeat(4,i=>bar(14,3,71,"Bv").replace("<","<g transform=\"translate("+(i*7-10.5)+" 0)\"><")+"</g>")
          +repeat(10,i=>bar(13+i*7,46-i*1.9,3.6,"G")+l(`M${29+i*.95} ${14+i*7}H${60-i}`,hi,.7));
      case "verde":                           // a silver cup held between two leaves
        return base("ebony","CBF","S")+p("M31 97Q46 91 46 82H54Q54 91 69 97Z","S")+bar(81,14,4,"Sv")
          +pair(p("M43 84C20 74 6 46 16 8C34 22 45 52 46 80Z","E")+l("M17 12Q24 50 44 80",hi,1.1)+l("M20 30L30 32M23 42L35 43M28 54L39 54",hi,.8))
          +p("M29 12Q50 17 71 12Q69 56 54 74H46Q31 56 29 12Z","S")+l("M31 17Q50 22 69 17",shade,1.2)
          +pair(p("M33 17Q35 48 46 68Q38 46 37 18Z",hi,"none"))+disk(50,42,9.5,"E","S",1.6)
          +p("M45 47Q44 37 56 36Q56 47 45 47Z",hi,"none")+word(28,"VERDE",4.4,"#1c6330",19);
      case "norte":
      case "centroOeste": {                   // a flared cup with the emblem of the tournament: the jaguar's eye, the macaw's
        const north=design==="norte", c=finish, skin=north?"#e0a33e":"#1f63b5", dark=north?"#1b1510":"#123a78";
        return base("ebony","CBF",c)+p("M30 97Q46 90 45 80H55Q54 90 70 97Z",c)+bar(79,16,4,c+"v")
          +pair(tube(north?"M27 14C6 10 6 40 33 52":"M26 12C4 20 14 50 36 58",c,3.6))
          +p("M22 6Q50 11 78 6Q76 58 56 80H44Q24 58 22 6Z",c)+l("M24 11Q50 16 76 11",shade,1.3)
          +pair(p("M26 11Q28 52 44 74Q33 52 31 12Z",hi,"none"))
          +p("M41 18H59L69 41L50 64L31 41Z","#0d0d0f")+p("M42.5 24H57.5L65.5 41L50 60L34.5 41Z",skin,"#ffffff",.9)
          +(north?repeat(6,i=>e([40,46,55,60,44,55][i],[33,28,28,34,51,51][i],1.9,1.3,dark,"none"))+p("M38 42Q48 32 62 40Q52 49 38 42Z",dark,"none")
            :p("M44 50Q50 46 57 50L50 59Z","#f2b01e","none")+l("M41 31Q50 26 59 31M39 36Q41 32 45 30",dark,1.2)+disk(50,40,6.4,"#f2b01e","none"))
          +disk(50,40.5,north?3.4:4.6,north?"#9a8f4a":"#111","none")+disk(50,40.5,1.7,"#0b0b0b","none")+disk(48.7,39,.9,"#ffffff","none")
          +word(22.6,north?"NORTE":"C-OESTE",3.2,"#ffffff",13);
      }
      case "inicio":
        return bar(106,59,7,"W")+bar(103,54,4,"B")+p("M35 103L38 47H62L65 103Z","W")
          +bar(46,28,4,"B")+bar(61,22,31,"B")+bar(63,19,27,"Sv")+word(72,"TORNEIO",3.2,"#543118",16)
          +word(78,"INÍCIO",4.2,"#543118",16)+star(50,84,3,"B")
          +bar(43,25,4,"W")+ball(38,5,"B")+disk(52,9,4.6,"Br")
          +p("M48 14L54 13L58 17L64 24L62 26L55 21L56 27L53 32L56 43H51L48 31L43 36L40 33L46 25L46 19L40 24L36 22L44 15Z","B");
      case "opg":
        return base("wood","OPG","G")+bar(88,35,8,"W")+bar(85,36,4,"Sv")
          +p("M32 85Q47 78 45 70H55Q53 78 68 85Z","S")+bar(70,18,5,"Sv")
          +p("M23 12H77Q57 24 70 36C82 49 62 64 55 71H45C38 64 18 49 30 36Q43 24 23 12Z","S")
          +e(50,12,27,5,"Sv")+e(50,11,24,3,"K")+bar(30,36,3,"Sv")+bar(34,42,2,"Gv")
          +repeat(9,i=>l(`M${34+i*4} 38Q${27+i*5.7} 50 ${45+i*1.25} 68`,i%2?hi:shade,1.45))
          +bar(66,19,3,"Sv")+bar(90,27,3,"G");
      case "sulminas":
        return base("ebony","SUL-MINAS","G")+bar(85,40,11,"K")+bar(82,36,4,"Gv")
          +p("M29 33H71L60 83H40Z","G")+pair(tube("M27 29L40 81","G",3))
          +p("M43 40H57L53 79H47Z","B")+star(50,56,5,"G")+bar(37,43,3,"Gv")+ball(22,19,"G");
      case "riosp":
        return classic("urn","scroll","wood","player","S","",.98)
          +pair(tube("M27 36Q6 21 11 41T33 62","S",2.3)+l("M30 49Q31 62 42 66L36 56",shade,1.2))
          +bar(33,48,2,"Sv")+bar(69,31,2,"Sv")+pair(repeat(4,i=>disk(34+i*4,38,1.4,"Sr")));
      case "states":
        return base("green","BRASIL","G")+p("M31 95Q57 62 22 24L50 46 78 24Q43 62 69 95Z","G")
          +pair(tube("M35 88Q62 56 12 29Q24 69 57 71","E",4))
          +disk(50,32,29,"G")+disk(50,32,26,"N")+radial(27,32,()=>star(50,9,2.2,"#fff7ca"))
          +ball(32,17,"G")+star(50,77,7,"G");
      case "eflt":
        return classic("bell","high","steel","","S","",.88)
          +ribbon(12,16,"#0b9e9d")+pair(l("M15 17Q12 28 15 36T11 58","#e5ffff",1.3))
          +bar(26,40,2,"Sv")+bar(75,17,2,"Sv");
      case "mercosul":
        return base("wood",mark,"G")+bar(85,42,11,"W")+bar(81,39,4,"Sv")
          +p("M31 7H69C61 35 49 55 67 81H33C51 55 39 35 31 7Z","S")
          +pair(tube("M17 5Q17 45 50 71","S",6)+tube("M16 6Q29 61 62 73","G",2))
          +bar(2,39,5,"Sv")+ball(22,19,"S")+star(50,54,5,"G")+bar(77,31,4,"Gv");
      case "conmebolCup":
        return base("wood","","G")+bar(84,47,13,"W")+bar(81,49,4,"Sv")
          +repeat(11,i=>g("translate("+((i-5)*4)+" 0)",bar(26+Math.abs(i-5),3.2,56-Math.abs(i-5),"S")))
          +ball(24,22,"S")+bar(43,43,2,"Sv")+bar(77,45,4,"S")
          +bar(86,38,8,"G")+word(92,"COPA CONMEBOL",4,"#452710",34);
      case "supercopa":
        return bar(90,36,13,"W")+bar(90,38,3,"B")+bar(102,39,4,"W")+bar(106,41,7,"W")+bar(109,41,1,"B")
          +plates(94,35,7,3,"G")+p("M44 66H56C56 74 63 71 65 90H35C37 71 44 74 44 66Z")
          +bar(84,28,3,"Sv")+bar(77,23,2,"S")+e(50,64,8.5,6,"S")
          +pair(tube("M36 45Q24 47 21 32L33 28","S",2.5)+tube("M21 32L20.5 29","S",1.4)+disk(20.5,28.5,1.55,"Sr")
            +p("M21 33Q22 29 33 28Q27 36 21 33Z")+l("M23 32L31 29",hi,.8))
          +p("M31 23H69L64 45Q64 56 57 60H43Q36 56 36 45Z")
          +pair(p("M35 25Q40 42 39 49L42 55 39 25Z",hi,"none")
            +tube("M50 38C45 38 44 46 39 42","S",1.4))
          +bar(46,29,1,"Sv")+word(52,"SUPERCOPA",3.1,"#374257",21)
          +p("M31 22Q31 15 39 13L50 9 61 13Q69 15 69 22Z")+bar(21,39,4,"Sv")
          +bar(18,37,1,"S")+bar(8,4,3,"S")
          +pair(tube("M50 9Q43 7 47 1","S",1.2)+repeat(3,i=>e(45.6,3+i*1.6,.9,.55,"Sr")));
      case "cupWinners":
        return e(50,109,24,5,"W")+bar(96,46,14,"W")+e(50,96,23,4,"W")+e(50,94,24,4,"W")
          +bar(101,23,6,"S")+word(105.5,"UEFA",4)
          +pair(tube("M26 10C8-2 8 13 13 20Q16 28 29 34L36 47","S",2.5)
            +tube("M24 9Q17 5 17 12Q18 15 20 12M29 34Q24 33 25 37","S",1.6))
          +p("M42 63H58Q50 86 68 92Q50 99 32 92Q50 86 42 63Z")
          +pair(repeat(3,i=>l("M"+(45+i*2)+" 68Q46 84 "+(35+i*5)+" 92",shade,.8)))
          +e(50,93,18,2.7,"Sv")+bar(64,15,3,"Sv")+e(50,62,10,3,"S")
          +p("M22 8H78Q73 42 57 61H43Q27 42 22 8Z")
          +pair(p("M27 10Q33 39 45 59Q37 40 33 10Z",hi,"none")+l("M36 10Q38 41 46 58",shade,.9))
          +e(50,8,29,4,"Sv")+e(50,7.5,27,2.6,"K")+l("M23 9Q50 15 77 9",hi,1)
          +word(31,"UEFA",4,"#303845")+word(35,"CUP WINNERS",2.6,"#303845",21);
      case "knvb":
        return base("ebony","KNVB")+p("M42 62H58Q49 84 68 94H32Q51 84 42 62Z","S")
          +p("M33 9Q50 0 67 9Q85 43 54 69H46Q15 43 33 9Z","S")
          +repeat(8,j=>repeat(5,i=>at(50+(i-2)*(j<2?7:10-j*.62),11+6*j+(i%2)*2,.92,
            p("M-4 0Q0-4 4 0L0 8Z","Sv"))))+bar(65,16,5,"Sv")+bar(90,34,4,"S");
      case "asian":
        return base("steel","AFC")+pair(tube("M32 31C28 2 6-2 12 22Q18 38 36 47","S",3.3))
          +p("M24 13Q50 17 76 13Q65 38 55 62Q48 80 70 94H30Q52 80 45 62Z","S")
          +repeat(5,i=>g(`rotate(${(i-2)*12} 50 64)`,p("M50 63Q37 32 50 9Q63 32 50 63Z","S")))
          +bar(87,26,4,"Sv")+badge(38,"AFC",8,"S");
      case "super":
        return bar(105,52,6,"Sv")+bar(99,47,6,"S")+pair(tube("M27 20Q-3 8 15 36L37 55","S",4.8))
          +p("M18 8H82Q76 40 58 59C50 71 60 86 73 99H27C40 86 50 71 42 59Q24 40 18 8Z","S")
          +bar(7,65,4,"Sv")+pair(p("M24 13Q32 40 45 53L33 12Z",hi,"none"))
          +word(30,"UEFA",6)+word(36,"SUPER CUP",4);
      case "french2":
        return base("steel","LIGUE 2")+p("M22 31L37 14 60 14 78 30 78 53 50 78H78V94H22V76L59 44V34H42V51H22Z","S")
          +p("M22 31L37 14H60L78 30H58L41 31Z","Sv")+p("M22 76L59 44 78 53 50 78Z","Cv")
          +ball(21,16,"S",false)+bar(85,55,9,"S");
      case "ligaPT":
        return base("steel",mark)+pair(tube("M27 29Q11 15 14 42T38 72","S",4))
          +p("M21 21H79L70 62Q57 74 67 95H33Q43 74 30 62Z","S")
          +ball(24,20,"S",false)+bar(31,55,4,"Sv")+bar(66,35,3,"Sv")+badge(48,"LP",8,"S")
          +pair(l("M30 38L36 61",hi,2.8));
      case "libertadores":
        return bar(66,42,6,"W")+repeat(5,i=>bar(70+i*8,46+i*2,9,"W")+plates(71+i*8,44+i*2,6.4,7,"S"))
          +bar(109,58,4,"W")+bar(66,44,2,"S")+p("M32 66Q48 61 42 53H58Q52 61 68 66Z","S")
          +pair(tube("M30 29Q20 36 33 45","S",2.8))+ball(37,20.5,"S",false)+bar(33,43,8,"S")+word(38.6,"LIBERTADORES",4,"#37475a",35)
          +bar(15,14,3,"S")+figure(9,.59,"S");
      case "sudamericana":
        return base("wood","CONMEBOL")+bar(80,48,15,"W")+plates(82,45,10,6,"S")+bar(78,50,4,"S")
          +pair(tube("M28 24Q21 49 41 78","S",6)+tube("M38 33L45 77","S",3))
          +p("M35 39H65L54 76H46Z","S")+ball(25,20,"S",false)+star(50,21,7,"G")+bar(29,40,6,"Sv")+word(33.5,"SUDAMERICANA",3.2,"#26364b",34)+bar(44,35,4,"S");
      case "recopa":
        return base("ebony","RECOPA")+bar(82,45,14,"K")+bar(85,38,8,"G")+word(91,"CONMEBOL",5,"#3a240d")
          +bar(78,50,5,"G")+pair(tube("M27 23V75H38","G",5)+tube("M35 40V78","G",3))
          +bar(40,47,6,"G")+bar(51,10,27,"G")+ball(24,20,"G");
      case "brasileiro":
        return base("steel","BRASILEIRÃO","G")+bar(89,37,6,"S")+pair(p("M8 13L22 19Q26 44 50 56L57 91H36Q38 78 28 66Q10 40 8 13Z","S")
          +p("M10 16L16 19Q25 52 47 69Q20 55 10 16Z","G"))
          +ball(33,20.5,"G")+p("M9 13Q35 74 91 13Q76 48 51 66Q30 57 9 13Z","S")
          +p("M10 14Q44 70 90 14Q58 82 10 14Z","G")+p("M34 56Q50 68 66 56L59 90H41Z","S")
          +badge(76,"CBF",7,"G");
      case "brasil":
        return base("ebony","COPA DO BRASIL","S")+pair(p("M9 12Q12 52 37 64L43 93H54L50 55Q21 34 9 12Z","S"))
          +p("M14 11H86Q77 37 54 55H46Q23 37 14 11Z","S")+bar(9,76,4,"Sv")
          +pair(p("M19 14Q27 35 48 50L36 14Z",hi,"none"))+badge(25,"CBF",7,"S")+word(37,"COPA DO BRASIL",3.5,"#203245",28)
          +pair(p("M18 43L50 62V94H35Q44 71 18 43Z","S"))+p("M39 59L50 65 61 59 50 81Z","K")+bar(91,36,5,"S")+ribbon(9,11,"E");
      case "paulista":
        return base("gold",mark)+bar(89,46,6,"G")+pair(p("M19 21Q25 69 39 88H50V31Z","G")
          +l("M24 27L40 86","Gv",3))+p("M28 18H72L57 91H43Z","G")
          +repeat(7,i=>l(`M${30+i*6.65} 18L${42+i*2.65} 86`,"#6d380ba0",1.2))
          +bar(18,58,6,"Gv")+p("M23 19L20 6 30 12 36 5 43 12 50 3 57 12 64 5 70 12 80 6 77 19Z","G")
          +p("M35 30H65L62 49 50 58 38 49Z","Gv")+word(44,"FPF",8,"#663408")+bar(70,28,7,"G")+word(75,mark,4,"#6e390a");
      case "premier":
        return bar(80,48,6,"S")+p("M26 85H74L79 110H21Z","K")+bar(109,60,4,"S")
          +repeat(4,i=>plates(86+i*5.5,46+i*2,4.8,6,"S"))+bar(94,30,7,"N")+word(99,"Premier League",3.5,"white",27)
          +p("M41 64H59Q53 73 69 80H31Q47 73 41 64Z","S")
          +pair(tube("M28 32C-3 15 8 56 34 60","S",6)+disk(15,30,6,"Sr")+p("M10 28L7 24 13 25 18 23 20 33 13 39Z","S"))
          +p("M23 26H77Q77 58 54 68H46Q23 58 23 26Z","S")+bar(24,58,4,"Sv")
          +p("M26 24L20 7 32 16 39 7 45 16 50 3 55 16 61 7 68 16 80 7 74 24Z","G")+bar(20,50,4,"Gv")
          +bar(52,39,5,"S")+word(45,"PREMIER",4)+word(50,"LEAGUE",4)+ribbon(10,33,"N");
      case "champions":
        return pair(tube("M29 29C18-9 0 5 7 23Q10 36 30 48","S",5.2))
          +p("M43 63H57Q50 87 69 99L74 106H26L31 99Q50 87 43 63Z","S")+bar(105,49,6,"Sv")
          +p("M20 18H80C73 31 86 57 56 69H44C14 57 27 31 20 18Z","S")+bar(16,62,4,"Sv")
          +pair(p("M27 22Q24 58 45 64Q33 54 36 22Z",hi,"none"))+l("M24 25Q50 29 76 25",shade)
          +word(36,"COUPE",4)+word(40,"DES CLUBS",3.5)+word(44,"CHAMPIONS",3.6)+word(48,"EUROPÉENS",3.7)
          +p("M45 51H55L53 56 56 60H44L47 56Z","Sv")+bar(94,28,3,"Sv");
      case "europa":
        return bar(97,37,15,"B")+bar(110,40,3,"B")+l("M32 108L45 100L58 104L68 98M56 112L63 103",hi,.8)
          +p("M23 6H77L62 68H38Z","S")+repeat(12,i=>p(`M${23+i*4.5} 6l4.5 0L${40+i*2} 68h-2Z`,i%2?"#19273b53":hi,"none"))
          +repeat(5,i=>g(`translate(${(i-2)*6.3})`,disk(50,71,3,"Sr")+p("M46 67 50 76 54 67 52 81 54 97H46L48 81Z","S")))
          +bar(93,34,5,"S")+badge(29,"UEFA",7,"S");
      case "conference":
        return bar(95,39,16,"K")+word(104,"UEFA",5,"white")+repeat(23,i=>{
          const x=20+i*2.7, b=33+i*1.55;
          return l(`M${x} 7Q${x-6} 42 ${b} 95`,i%3===0?"#405368":i%3===1?"#eaf6ff":"#98aebe",2.9);
        })+e(50,7,31,3,"Sv")+bar(93,38,3,"S")+badge(29,"UEFA",6.5,"S");
      case "world":
        return bar(93,41,19,"G")+bar(96,42,4,"E")+bar(107,43,3,"E")+word(105.3,"FIFA WORLD CUP",4,"#432910",35)
          +p("M29 95Q47 71 30 49L41 39H61Q50 65 70 95Z","G")+ball(26,22,"G",false)
          +at(50,26,1,p("M-20-5L-16-12-12-15-6-14-8-10-13-8-14-5-18-4-16 0-13 1-11 5-14 10-14 14-18 8-19 2ZM-8-17L-3-20 1-18-5-14ZM-3-7L2-10 3-14 7-15 9-12 14-13 19-7 17-3 13-4 11 0 9-3 6-2 9 4 5 10 4 14 1 16-2 9-3 5-7 5-9 1-7-4-3-5 1-3 3-6Z","Gv"))
          +pair(disk(31,48,5,"Gr")+p("M24 28C23 54 54 47 60 95H31C53 67 18 61 24 28Z","G"))
          +p("M27 45Q48 58 73 33Q69 49 55 58L43 89L44 59Z","Gv")+l("M31 46Q61 66 38 91",hi,2);
      case "clubworld":
        return bar(101,46,10,"G")+bar(109,55,4,"Gv")+p("M39 84H61L68 102H32Z","G")
          +disk(50,49,46,"G")+disk(50,49,44,"Gv")+disk(50,49,42,"G")
          +radial(48,49,()=>p("M48 8L51 8 49 16 46 16Z","#7e521a73","none"))
          +disk(50,49,34,"Gv")+disk(50,49,31,"G")+radial(24,49,()=>star(50,21,1.5,"#8b590c"))
          +globe(49,24,"G")+g("rotate(-32 50 49)",e(50,49,46,19,"none","#714409",5)+e(50,49,46,19,"none","G",4))
          +bar(43,29,11,"G")+word(52,"FIFA",9,"#7f4b11")+word(108,"CLUB WORLD CUP",3.8,"#583008",36);
      case "copa":
        return repeat(4,i=>bar(71+10*i,40+6*i,11,"W")+plates(72+i*10,38+6*i,7,6,"S"))
          +bar(110,62,4,"W")+bar(67,41,5,"Sv")+p("M23 6H77C65 18 68 24 74 34Q82 51 58 59L62 67H38L42 59Q18 51 26 34C32 24 35 18 23 6Z","S")
          +bar(5,56,4,"Sv")+bar(15,43,3,"S")+bar(21,41,4,"Sv")+bar(29,46,3,"S")
          +badge(44,"CSF",9,"S")+pair(l("M30 36Q28 46 40 52",hi,2));
      case "euro":
        return pair(tube("M34 26C24 4 6 7 20 27L32 42","S",4.6))
          +p("M26 6H74Q63 21 71 34C88 61 71 75 57 83Q50 90 72 103H28Q50 90 43 83C29 75 12 61 29 34Q37 21 26 6Z","S")
          +bar(4,50,4,"Sv")+bar(22,40,3,"Sv")+bar(30,42,2,"Sv")+bar(101,45,6,"S")+bar(107,51,5,"Sv")
          +word(47,"UEFA",6)+word(53,"EUROPEAN",3.6)+word(58,"CHAMPIONSHIP",3.6)+pair(l("M30 40Q24 58 37 70",hi,3));
      case "nations":
        return bar(100,35,12,"Sv")+repeat(8,i=>p(`M${18+i*7} ${8+i*2}l8 -2Q${4+i*6} 58 ${43+i*3} 101H${39+i*3}Q${-3+i*6} 58 ${18+i*7} ${8+i*2}Z`,i%2?"S":"Sv"))
          +p("M16 9L38 3 83 24 69 31Z","S")+word(108,"UEFA",4);
      case "dfb":
        return p("M26 7H74Q72 45 57 65Q49 73 68 92L71 111H29L32 92Q51 73 43 65Q28 45 26 7Z","G")
          +bar(5,50,4,"Gv")+bar(64,23,4,"G")+bar(91,38,4,"Gv")+bar(108,45,4,"Gv")
          +repeat(4,j=>repeat(5,i=>disk(50+(i-2)*(9-j),15+j*13,2.1,"E")))
          +disk(50,33,10,"Gv")+disk(50,33,8,"E")+word(35,"DFB",5,"white")
          +repeat(3,i=>l(`M33 ${97+4*i}h34`,shade,.65));
      case "seriea":
        return bar(80,42,31,"N")+bar(81,38,26,"Cv")+bar(85,27,17,"N")+word(98,"A",15,"white")
          +bar(109,48,4,"G")+bar(77,45,5,"G")+p("M24 6H76C70 47 47 52 66 77H34C53 52 30 47 24 6Z","G")
          +bar(5,54,4,"Gv")+bar(44,23,5,"Gv")+p("M43 19H57L56 29 50 34 44 29Z","R")+p("M43 19H52L51 33 44 29Z","#fff")+p("M43 19H48V32L44 29Z","E");
      case "france":
        return base("ebony",mark)+bar(85,43,12,finish)+repeat(6,i=>p(`M${17+i*11} 31l9 -6L${38+i*6} 87h-6Z`,finish))
          +ball(22,17,finish,false)+p("M37 51L51 39H58V87H47V54L38 60Z",finish+"v")+word(75,mark,4);
      case "mls":
        return base("ebony","MLS CUP")+bar(77,44,19,"K")+plates(80,43,11,6,"S")+bar(74,46,5,"S")
          +pair(tube("M30 21Q-9 14 32 48Q45 56 41 75","S",7))+p("M23 17H77Q75 59 54 63L62 75H38L46 63Q25 59 23 17Z","S")
          +ball(15,11,"G")+bar(17,57,4,"Sv")+badge(38,"MLS",9,"S");
      case "intercontinental":
        return base("steel","FIFA","G")+globe(23,19,"G")+pair(p("M25 18Q24 39 44 53L39 95H30Q38 72 30 48Z","S")
          +tube("M31 37Q46 56 45 94","G",3))+p("M37 40H63L50 94Z","G")+bar(91,40,5,"G");
      case "afcon":
        return base("ebony","CAF","G")+globe(24,20,"G")+at(50,24,.84,p("M-17-3L-9-15 5-15 12-5 18-4 10 4 6 17 1 19-4 4-13 3Z","Gv"))
          +pair(tube("M27 20Q29 46 48 52L35 94","G",6))+p("M30 94Q49 64 38 50L50 41 62 50Q51 64 70 94Z","G")
          +bar(85,35,6,"Gv")+badge(64,"CAF",6,"G");
      case "ligaMX":
        return base("ebony","CAMPEÓN","G")+bar(84,48,14,"K")+plates(85,46,9,7,"S")
          +p("M24 25Q24 47 46 58Q53 71 30 84H70Q47 71 54 58Q76 47 76 25Z","S")
          +ball(27,23,"S")+bar(52,17,5,"Sv")+word(79,"LIGA MX",4);
      case "finalissima":
        return base("ebony","FINALISSIMA")+pair(disk(34,58,5,"Sr")+p("M23 38Q24 60 47 64L49 93H30Q43 71 30 61Z","S"))
          +p("M17 8H83Q80 45 50 56Q20 45 17 8Z","S")+bar(7,67,4,"Sv")+word(30,"FINALISSIMA",5)+bar(90,44,5,"S");
      case "portugal":
        return base("wood","FPF")+bar(88,44,8,"W")+pair(tube("M24 12C-1-2 5 32 31 43","S",5)+tube("M21 13C10 11 11 22 17 21","S",2))
          +p("M21 9H79C74 26 67 49 54 56Q50 75 68 87H32Q50 75 46 56C33 49 26 26 21 9Z","S")
          +bar(8,60,3,"Sv")+bar(19,53,3,"Sv")+bar(56,16,5,"S")+badge(33,"FPF",7,"S")+ribbon(10,14,"E");
      case "facup":
        return base("steel","FA CUP")+bar(89,46,7,"Sv")+pair(tube("M31 31C2 5 4 44 23 52L37 60","S",4.8)+tube("M14 25Q8 31 18 37","S",2.5))
          +p("M25 20H75C63 41 87 49 55 70L53 79Q58 86 69 90H31Q42 86 47 79L45 70C13 49 37 41 25 20Z","S")
          +p("M24 20Q29 10 50 10Q71 10 76 20Z","S")+bar(17,55,4,"Sv")+figure(8,.45,"S")+bar(26,47,2,"Sv")
          +bar(34,42,2,"S")+bar(70,14,3,"Sv")+badge(47,"FA",7,"S")+pair(repeat(4,i=>l(`M${29+i*4} 49l6 11`,shade,1)));
      default: throw new Error("Unknown trophy design " + design);
    }
  }
  const art = design==="classic"?classic(...args):design==="modern"?modern(...args):design==="plate"?plate(...args):special();
  return `<svg class="prize" ${key?'data-cup="'+key+'"':""} width="${Math.round(size*100/116)}" height="${size}" viewBox="0 0 100 116" aria-hidden="true"><defs>${Array.from(used,gradient).join("")}</defs><g stroke-linejoin="round" stroke-linecap="round">${art}</g></svg>`;
}
