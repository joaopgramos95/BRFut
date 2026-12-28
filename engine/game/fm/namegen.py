"""Random sponsor-company names, by language, for every country in the game (lower-league sponsors).

Each pack has sector words (the business), name words (family names, places, invented words) and templates.
Names are fictitious by construction; they are used only for small local sponsors.
"""
from __future__ import annotations

import random

PACKS = {
    "pt_BR": dict(
        sectors=["Supermercados", "Construtora", "Auto Peças", "Farmácia", "Materiais de Construção", "Transportadora",
                 "Imobiliária", "Laticínios", "Móveis", "Padaria", "Posto", "Agropecuária", "Clínica", "Ótica",
                 "Distribuidora", "Atacadão", "Calçados", "Colchões", "Frigorífico", "Cerâmica", "Telecom",
                 "Energia Solar", "Seguros", "Consórcio", "Tintas", "Eletro", "Gráfica", "Academia", "Faculdade",
                 "Hospital", "Moto Peças", "Pneus", "Rações", "Cooperativa", "Contabilidade", "Pizzaria"],
        names=["Silva", "Souza", "Oliveira", "Santos", "Pereira", "Lima", "Ferreira", "Costa", "Rodrigues", "Almeida",
               "Nascimento", "Carvalho", "Araújo", "Ribeiro", "Barbosa", "Rocha", "Moraes", "Cardoso", "Teixeira",
               "São Jorge", "Bom Jesus", "Santa Rita", "Boa Vista", "Horizonte", "Nordeste", "Pantanal", "Serrana",
               "Litoral", "Planalto", "Vale Verde", "Três Irmãos", "Progresso", "Esperança", "Aliança", "União",
               "Primavera", "Estrela", "Real", "Ideal", "Brasil"],
        coined=["Max", "Mega", "Super", "Top", "Multi", "Eco", "Agro", "Nova", "Bem", "Tec", "Vita", "Flex", "Ponto"],
        suffix=["", " Ltda", " & Filhos", " Express", " do Brasil", " Center"],
        templates=["{s} {n}", "{s} {n}", "{n} {s}", "{c}{n2}", "{s} {c}{n2}", "{n} & {m}{x}"]),
    "pt_PT": dict(
        sectors=["Construções", "Supermercados", "Transportes", "Farmácia", "Mobiliário", "Seguros", "Imobiliária",
                 "Vinhos", "Conservas", "Cerâmicas", "Têxteis", "Pastelaria", "Automóveis", "Clínica"],
        names=["Silva", "Santos", "Ferreira", "Pereira", "Oliveira", "Costa", "Martins", "Sousa", "Fernandes",
               "Gonçalves", "Minho", "Douro", "Alentejo", "Ribatejo", "Beira", "Algarve", "Atlântico", "Lusitânia"],
        coined=["Nova", "Mega", "Eco", "Agro", "Luso", "Tec"], suffix=["", " Lda", " & Filhos", " SA"],
        templates=["{s} {n}", "{n} {s}", "{c}{n2}", "{n} & {m}{x}"]),
    "es": dict(
        sectors=["Construcciones", "Supermercados", "Transportes", "Farmacia", "Inmobiliaria", "Seguros",
                 "Autopartes", "Panadería", "Muebles", "Lácteos", "Ferretería", "Distribuidora", "Clínica",
                 "Cooperativa", "Óptica", "Neumáticos", "Electro", "Bodega"],
        names=["García", "Rodríguez", "González", "Fernández", "López", "Martínez", "Sánchez", "Pérez", "Gómez",
               "Díaz", "Romero", "Álvarez", "Torres", "Ramírez", "Del Valle", "San Martín", "La Plata", "Del Sur",
               "Andina", "Pampa", "Cordillera", "Pacífico", "Austral", "La Esperanza", "El Progreso"],
        coined=["Max", "Mega", "Super", "Eco", "Agro", "Tecno", "Multi", "Nova"], suffix=["", " S.A.", " Hnos.",
                                                                                         " y Cía."],
        templates=["{s} {n}", "{n} {s}", "{c}{n2}", "{s} {c}{n2}", "{n} & {m}{x}"]),
    "en": dict(
        sectors=["Motors", "Builders", "Logistics", "Insurance", "Estates", "Plumbing", "Electrical", "Bakery",
                 "Brewery", "Furniture", "Windows", "Roofing", "Accountants", "Solicitors", "Kitchens", "Tyres",
                 "Coaches", "Haulage", "Garden Centre", "Pharmacy", "Opticians", "Print", "Security", "Taxis"],
        names=["Smith", "Jones", "Taylor", "Brown", "Wilson", "Evans", "Thomas", "Johnson", "Roberts", "Walker",
               "Wright", "Robinson", "Thompson", "Hughes", "Edwards", "Green", "Hall", "Wood", "Harris", "Clarke",
               "Northgate", "Riverside", "Oakwood", "Kingsway", "Highfield", "Westbrook", "Ashford", "Millbank"],
        coined=["Pro", "Max", "Prime", "Apex", "Core", "Vantage", "Swift", "Bright", "Clear"],
        suffix=["", " Ltd", " & Sons", " Group", " plc"],
        templates=["{n} {s}", "{n} {s}", "{n} & {m}{x}", "{c}{n2} {s}", "{c} {s}"]),
    "de": dict(
        sectors=["Bau", "Autohaus", "Elektro", "Bäckerei", "Brauerei", "Versicherungen", "Immobilien", "Logistik",
                 "Möbel", "Sanitär", "Druckerei", "Reisen", "Stahlbau", "Getränke", "Apotheke"],
        names=["Müller", "Schmidt", "Schneider", "Fischer", "Weber", "Meyer", "Wagner", "Becker", "Schulz",
               "Hoffmann", "Koch", "Richter", "Klein", "Wolf", "Neumann", "Rheinland", "Nordsee", "Alpen", "Harz"],
        coined=["Pro", "Max", "Tec", "Eco", "Multi", "Euro"], suffix=["", " GmbH", " AG", " & Söhne", " KG"],
        templates=["{n} {s}{x}", "{s} {n}{x}", "{n}-{s}", "{c}{n2}{x}"]),
    "fr": dict(
        sectors=["Bâtiment", "Transports", "Assurances", "Boulangerie", "Immobilier", "Garage", "Électricité",
                 "Meubles", "Pharmacie", "Imprimerie", "Fromagerie", "Distribution", "Voyages"],
        names=["Martin", "Bernard", "Dubois", "Thomas", "Robert", "Richard", "Petit", "Durand", "Leroy", "Moreau",
               "Simon", "Laurent", "Lefebvre", "Michel", "Garnier", "Atlantique", "Provence", "Bretagne", "Sahel",
               "Lumière", "Horizon", "Avenir"],
        coined=["Pro", "Max", "Euro", "Eco", "Multi", "Néo"], suffix=["", " SA", " SARL", " & Fils", " Groupe"],
        templates=["{s} {n}{x}", "{n} {s}", "{c}{n2}", "{n} & {m}{x}"]),
    "it": dict(
        sectors=["Costruzioni", "Trasporti", "Assicurazioni", "Panificio", "Immobiliare", "Autoricambi",
                 "Arredamenti", "Farmacia", "Caseificio", "Vini", "Elettrodomestici", "Tipografia"],
        names=["Rossi", "Russo", "Ferrari", "Esposito", "Bianchi", "Romano", "Colombo", "Ricci", "Marino", "Greco",
               "Bruno", "Gallo", "Conti", "Adriatica", "Tirrenia", "Padana", "Alpina", "Sole", "Vesuvio"],
        coined=["Euro", "Tecno", "Eco", "Multi", "Max"], suffix=["", " S.p.A.", " S.r.l.", " & Figli"],
        templates=["{s} {n}{x}", "{n} {s}", "{c}{n2}", "{n} & {m}{x}"]),
    "nl": dict(
        sectors=["Bouw", "Transport", "Verzekeringen", "Bakkerij", "Makelaardij", "Autobedrijf", "Installatie",
                 "Meubelen", "Drukkerij", "Logistiek"],
        names=["de Jong", "Jansen", "de Vries", "van den Berg", "van Dijk", "Bakker", "Visser", "Smit", "Meijer",
               "Mulder", "Bos", "Polder", "Delta", "Noorder", "Zuider", "Kempen"],
        coined=["Pro", "Max", "Eco", "Euro"], suffix=["", " B.V.", " & Zn.", " Groep"],
        templates=["{s} {n}{x}", "{n} {s}", "{c}{n2}{x}"]),
    "nordic": dict(
        sectors=["Bygg", "Transport", "Forsikring", "Bakeri", "Eiendom", "Bil", "Elektro", "Møbler", "Rør",
                 "Trykkeri", "Energi"],
        names=["Hansen", "Johansson", "Andersson", "Nielsen", "Larsen", "Karlsson", "Olsen", "Virtanen", "Berg",
               "Lind", "Nord", "Fjord", "Skog", "Sjö", "Vik", "Dal", "Strand"],
        coined=["Pro", "Max", "Eco", "Nor"], suffix=["", " AS", " AB", " Oy", " ApS"],
        templates=["{n} {s}{x}", "{n}{s}{x}", "{c}{n2}{x}"]),
    "slavic": dict(
        sectors=["Stavby", "Trans", "Pojišťovna", "Pekárna", "Reality", "Auto", "Elektro", "Nábytek", "Budowa",
                 "Gradnja", "Transport", "Osiguranje", "Energo", "Agro", "Metal"],
        names=["Novák", "Horvat", "Kovač", "Nowak", "Kowalski", "Petrović", "Jovanović", "Babić", "Marković",
               "Varga", "Tóth", "Nagy", "Kovács", "Shevchenko", "Bondarenko", "Dunav", "Sava", "Tatra", "Vistula",
               "Drava", "Morava", "Balkan", "Karpaty"],
        coined=["Euro", "Pro", "Max", "Eco", "Tehno", "Inter"], suffix=["", " d.o.o.", " s.r.o.", " Sp. z o.o.",
                                                                       " Kft.", " a.d."],
        templates=["{c}{s2}{x}", "{s} {n}{x}", "{n} {s}{x}", "{c}{n2}{x}"]),
    "el": dict(
        sectors=["Kataskeves", "Metafores", "Asfaleies", "Artopoieio", "Akinita", "Elaiolado", "Ploia", "Tourism"],
        names=["Papadopoulos", "Georgiou", "Nikolaou", "Dimitriou", "Ioannou", "Konstantinou", "Aegean", "Olympos",
               "Ionion", "Kriti", "Athina", "Makedonia"],
        coined=["Euro", "Neo", "Eco", "Pro"], suffix=["", " S.A.", " & Sia"],
        templates=["{s} {n}{x}", "{n} {s}", "{c}{n2}"]),
    "tr": dict(
        sectors=["İnşaat", "Nakliyat", "Sigorta", "Fırın", "Gayrimenkul", "Otomotiv", "Elektrik", "Mobilya",
                 "Tekstil", "Gıda", "Enerji", "Turizm"],
        names=["Yılmaz", "Kaya", "Demir", "Şahin", "Çelik", "Yıldız", "Aydın", "Öztürk", "Arslan", "Doğan",
               "Anadolu", "Ege", "Marmara", "Karadeniz", "Toros", "Bosphorus"],
        coined=["Euro", "Pro", "Mega", "Eko", "Tekno"], suffix=["", " A.Ş.", " Ltd. Şti.", " Holding"],
        templates=["{n} {s}{x}", "{c}{n2} {s}", "{n} Group"]),
    "ar": dict(
        sectors=["Contracting", "Trading", "Insurance", "Real Estate", "Logistics", "Motors", "Foods", "Energy",
                 "Steel", "Travel", "Electronics", "Holding"],
        names=["Al Rashid", "Al Faisal", "Al Mansour", "Al Hamad", "Al Saud", "Al Thani", "Al Nasser", "Ben Ali",
               "El Masry", "Gulf", "Nile", "Atlas", "Sahara", "Oasis", "Medina", "Zamzam", "Desert Rose", "Crescent"],
        coined=["Al", "Dar", "Bait", "Nour", "Rawabi"], suffix=["", " Co.", " Group", " LLC", " Est."],
        templates=["{n} {s}{x}", "{c} {n2} {s}", "{n} {s}"]),
    "fa": dict(
        sectors=["Sakhteman", "Haml-o-Naql", "Bimeh", "Naan", "Melk", "Khodro", "Petrochemical", "Foulad", "Taavoni"],
        names=["Hosseini", "Ahmadi", "Mohammadi", "Rezaei", "Karimi", "Alborz", "Zagros", "Pars", "Caspian",
               "Kavir", "Golestan", "Persepolis"],
        coined=["Pars", "Iran", "Sepahan", "Novin"], suffix=["", " Co.", " Group"],
        templates=["{n} {s}{x}", "{c} {s}", "{c}{n2}"]),
    "ja": dict(
        sectors=["Kensetsu", "Unyu", "Hoken", "Fudosan", "Denki", "Shokuhin", "Kogyo", "Shoji", "Seiyaku", "Ryokan"],
        names=["Sato", "Suzuki", "Takahashi", "Tanaka", "Watanabe", "Ito", "Yamamoto", "Nakamura", "Kobayashi",
               "Kato", "Fuji", "Sakura", "Hokuto", "Asahi", "Kansai", "Tohoku", "Midori", "Yamato"],
        coined=["Nippon", "Shin", "Dai", "Tokai", "Kyo"], suffix=["", " Co., Ltd.", " Holdings", " Group"],
        templates=["{n} {s}{x}", "{c} {n2} {s}", "{n}{x}"]),
    "ko": dict(
        sectors=["Construction", "Logistics", "Insurance", "Foods", "Electronics", "Motors", "Chemical", "Steel"],
        names=["Kim", "Lee", "Park", "Choi", "Jung", "Kang", "Han", "Hanbit", "Daehan", "Saerom", "Haneul",
               "Gwangju", "Busan", "Jeju"],
        coined=["Dae", "Han", "Sae", "Hyun", "Seo"], suffix=["", " Co.", " Group", " Holdings"],
        templates=["{n} {s}{x}", "{c}{n2} {s}", "{c}woo {s}"]),
    "zh": dict(
        sectors=["Construction", "Logistics", "Insurance", "Real Estate", "Electric", "Foods", "Pharma", "Steel",
                 "Auto", "Textiles", "Tea", "Liquor"],
        names=["Wang", "Li", "Zhang", "Liu", "Chen", "Yang", "Huang", "Zhao", "Wu", "Zhou", "Huaxia", "Changjiang",
               "Taishan", "Jinling", "Hengda", "Xinhua", "Tianyu", "Longteng"],
        coined=["Zhong", "Hua", "Xin", "Jin", "Tai"], suffix=["", " Group", " Holdings", " Co."],
        templates=["{n} {s}{x}", "{c}{n2} {s}", "{c}hua {s}"]),
    "ru": dict(
        sectors=["Stroy", "Trans", "Strakh", "Khleb", "Nedvizhimost", "Avto", "Energo", "Neft", "Metall", "Agro"],
        names=["Ivanov", "Smirnov", "Kuznetsov", "Popov", "Volga", "Ural", "Sibir", "Baikal", "Kuban", "Don",
               "Neva", "Severny", "Yuzhny"],
        coined=["Ros", "Mega", "Tekh", "Prom", "Grand"], suffix=["", " Group", " Holding", " OOO"],
        templates=["{c}{s2}{x}", "{n}{s2}", "{n} {s}{x}"]),
    "af": dict(  # francophone and anglophone Africa, mixed local names
        sectors=["Transports", "Construction", "Assurances", "Telecom", "Cimenterie", "Distribution", "Brasserie",
                 "Logistics", "Agro", "Pétrole", "Banque", "Mining"],
        names=["Diallo", "Traoré", "Koné", "Diop", "Ndiaye", "Okafor", "Adeyemi", "Mensah", "Kabila", "Mbeki",
               "Sahel", "Niger", "Congo", "Teranga", "Sankofa", "Ubuntu", "Baobab", "Kilimanjaro"],
        coined=["Afri", "Pan", "Eco", "Sen", "Nova"], suffix=["", " SA", " SARL", " Ltd", " Group"],
        templates=["{s} {n}{x}", "{n} {s}", "{c}{n2}{x}"]),
}

COUNTRY_PACK = {
    "Brazil": "pt_BR", "Portugal": "pt_PT",
    "Argentina": "es", "Chile": "es", "Peru": "es", "Bolivia": "es", "Uruguay": "es", "Venezuela": "es",
    "Paraguay": "es", "Colombia": "es", "Mexico": "es", "Spain": "es", "Ecuador": "es", "Panama": "es",
    "Costa Rica": "es",
    "England": "en", "Scotland": "en", "Wales": "en", "USA": "en", "Canada": "en", "Australia": "en",
    "New Zealand": "en", "Republic of Ireland": "en", "South Africa": "en", "India": "en", "Nigeria": "af",
    "Germany": "de", "Austria": "de", "Switzerland": "de",
    "France": "fr", "Belgium": "fr", "Italy": "it", "Netherlands": "nl",
    "Norway": "nordic", "Sweden": "nordic", "Finland": "nordic", "Denmark": "nordic",
    "Iceland": "nordic", "Faroe Islands": "nordic", "Greenland": "nordic", "Madagascar": "af",
    "Slovakia": "slavic", "Slovenia": "slavic", "Poland": "slavic", "Hungary": "slavic", "Serbia": "slavic",
    "Croatia": "slavic", "Ukraine": "slavic", "Czechia": "slavic", "Bosnia and Herzegovina": "slavic",
    "Greece": "el", "Turkey": "tr", "Russia": "ru", "China": "zh", "Japan": "ja", "South Korea": "ko",
    "Saudi Arabia": "ar", "Qatar": "ar", "United Arab Emirates": "ar", "Egypt": "ar", "Morocco": "ar", "Tunisia": "ar", "Algeria": "ar",
    "Iran": "fa",
    "Senegal": "af", "DR Congo": "af", "Ivory Coast": "af", "Cameroon": "af", "Mali": "af",
}


def company_name(country: str, rng: random.Random) -> str:
    pk = PACKS[COUNTRY_PACK.get(country, "en")]
    t = rng.choice(pk["templates"])
    n2 = rng.choice(pk["names"]).replace(" ", "")
    s = rng.choice(pk["sectors"])
    return t.format(s=s, n=rng.choice(pk["names"]), m=rng.choice(pk["names"]), n2=n2.lower() if "{c}{n2}" in t else n2,
                    c=rng.choice(pk["coined"]), x=rng.choice(pk["suffix"]), s2=s.lower()).strip()
