"""National teams: one canonical entry per nation, its confederation, flag and kit colours, and every spelling of
its nationality found in the player data (English, Portuguese, FIFA and ISO codes) mapped onto it.

Martinique, Guadeloupe and French Guiana are CONCACAF members but not FIFA members: they may play the Gold Cup,
never the World Cup. Russia is suspended from FIFA and UEFA competitions (since 2022) and enters none.
"""
from __future__ import annotations

import functools

from .search import fold

# name: (FIFA code, confederation, ISO 3166 alpha-2 for the flag ('' = none), shirt colour, shorts colour, aliases)
NATIONS = {
    # in no confederation (the CONCACAF turned its application down in 2025): a league of its own, no national-team tournaments
    "Greenland": ("GRL", "", "GL", "#ffffff", "#d00c33", ("Groenlândia", "Gronelândia", "Groenlandia", "Kalaallit Nunaat")),
    # ------------------------------------------------------------------ UEFA
    "Albania": ("ALB", "UEFA", "AL", "#e41e20", "#e41e20", ("Albânia",)),
    "Andorra": ("AND", "UEFA", "AD", "#1c2f8c", "#1c2f8c", ()),
    "Armenia": ("ARM", "UEFA", "AM", "#d90012", "#d90012", ()),
    "Austria": ("AUT", "UEFA", "AT", "#ed2939", "#ffffff", ("Áustria",)),
    "Azerbaijan": ("AZE", "UEFA", "AZ", "#ffffff", "#0092bc", ("Azerbaijão",)),
    "Belarus": ("BLR", "UEFA", "BY", "#ffffff", "#c8313e", ()),
    "Belgium": ("BEL", "UEFA", "BE", "#c8102e", "#c8102e", ("Bélgica",)),
    "Bosnia and Herzegovina": ("BIH", "UEFA", "BA", "#002395", "#002395", ()),
    "Bulgaria": ("BUL", "UEFA", "BG", "#ffffff", "#00966e", ("Bulgária",)),
    "Croatia": ("CRO", "UEFA", "HR", "#ffffff", "#ffffff", ("Croácia", "HRV")),
    "Cyprus": ("CYP", "UEFA", "CY", "#1d4ed8", "#ffffff", ()),
    "Czechia": ("CZE", "UEFA", "CZ", "#d7141a", "#ffffff", ("Czech Republic", "Tchéquia")),
    "Denmark": ("DEN", "UEFA", "DK", "#c8102e", "#ffffff", ("Dinamarca",)),
    "England": ("ENG", "UEFA", "GB-ENG", "#ffffff", "#1b2a5a", ("Inglaterra",)),
    "Estonia": ("EST", "UEFA", "EE", "#0072ce", "#000000", ()),
    "Faroe Islands": ("FRO", "UEFA", "FO", "#ffffff", "#0065bd", ("Ilhas Faroé", "Ilhas Faroe", "Islas Feroe")),
    "Finland": ("FIN", "UEFA", "FI", "#ffffff", "#002f6c", ()),
    "France": ("FRA", "UEFA", "FR", "#1b2a5a", "#ffffff", ("França",)),
    "Georgia": ("GEO", "UEFA", "GE", "#ffffff", "#ffffff", ("Geórgia",)),
    "Germany": ("GER", "UEFA", "DE", "#ffffff", "#000000", ("Alemanha", "DEU")),
    "Gibraltar": ("GIB", "UEFA", "GI", "#da291c", "#ffffff", ()),
    "Greece": ("GRE", "UEFA", "GR", "#ffffff", "#0d5eaf", ("Grécia",)),
    "Hungary": ("HUN", "UEFA", "HU", "#cd2a3e", "#ffffff", ("Hungria",)),
    "Iceland": ("ISL", "UEFA", "IS", "#02529c", "#ffffff", ("Islândia",)),
    "Israel": ("ISR", "UEFA", "IL", "#0038b8", "#ffffff", ()),
    "Italy": ("ITA", "UEFA", "IT", "#0066b2", "#ffffff", ("Itália",)),
    "Kazakhstan": ("KAZ", "UEFA", "KZ", "#00afca", "#ffd500", ()),
    "Kosovo": ("KVX", "UEFA", "XK", "#244aa5", "#244aa5", ("KOS",)),
    "Latvia": ("LVA", "UEFA", "LV", "#9e3039", "#ffffff", ()),
    "Liechtenstein": ("LIE", "UEFA", "LI", "#002b7f", "#ce1126", ()),
    "Lithuania": ("LTU", "UEFA", "LT", "#fdb913", "#006a44", ("Lituânia",)),
    "Luxembourg": ("LUX", "UEFA", "LU", "#ef3340", "#ef3340", ()),
    "Malta": ("MLT", "UEFA", "MT", "#cf142b", "#ffffff", ()),
    "Moldova": ("MDA", "UEFA", "MD", "#0046ae", "#0046ae", ("Moldávia",)),
    "Montenegro": ("MNE", "UEFA", "ME", "#c40308", "#c40308", ()),
    "Netherlands": ("NED", "UEFA", "NL", "#f36c21", "#000000", ("Holland", "Holanda", "NLD")),
    "North Macedonia": ("MKD", "UEFA", "MK", "#d20000", "#d20000", ("Macedônia do Norte",)),
    "Northern Ireland": ("NIR", "UEFA", "", "#00843d", "#ffffff", ()),
    "Norway": ("NOR", "UEFA", "NO", "#ba0c2f", "#ffffff", ("Noruega",)),
    "Poland": ("POL", "UEFA", "PL", "#ffffff", "#dc143c", ("Polônia",)),
    "Portugal": ("POR", "UEFA", "PT", "#c8102e", "#006600", ("PRT",)),
    "Republic of Ireland": ("IRL", "UEFA", "IE", "#169b62", "#ffffff", ("Ireland",)),
    "Romania": ("ROU", "UEFA", "RO", "#fcd116", "#fcd116", ("Romênia", "ROM")),
    "Russia": ("RUS", "UEFA", "RU", "#ffffff", "#0039a6", ()),
    "Scotland": ("SCO", "UEFA", "GB-SCT", "#0b2a5b", "#ffffff", ()),
    "Serbia": ("SRB", "UEFA", "RS", "#c6363c", "#0c4076", ("Sérvia",)),
    "Slovakia": ("SVK", "UEFA", "SK", "#ffffff", "#0b4ea2", ()),
    "Slovenia": ("SVN", "UEFA", "SI", "#ffffff", "#005ce6", ("Eslovênia", "SLO")),
    "Spain": ("ESP", "UEFA", "ES", "#c60b1e", "#1b2a5a", ("Espanha",)),
    "Sweden": ("SWE", "UEFA", "SE", "#fecc00", "#006aa7", ("Suécia",)),
    "Switzerland": ("SUI", "UEFA", "CH", "#d52b1e", "#ffffff", ("Suíça",)),
    "Türkiye": ("TUR", "UEFA", "TR", "#e30a17", "#ffffff", ("Turkey", "Turquia")),
    "Ukraine": ("UKR", "UEFA", "UA", "#ffd700", "#0057b7", ("Ucrânia",)),
    "Wales": ("WAL", "UEFA", "GB-WLS", "#c8102e", "#c8102e", ("País de Gales",)),
    # ------------------------------------------------------------------ CONMEBOL
    "Argentina": ("ARG", "CONMEBOL", "AR", "#75aadb", "#000000", ()),
    "Bolivia": ("BOL", "CONMEBOL", "BO", "#007934", "#ffffff", ("Bolívia",)),
    "Brazil": ("BRA", "CONMEBOL", "BR", "#ffdf00", "#002776", ("Brasil",)),
    "Chile": ("CHI", "CONMEBOL", "CL", "#d52b1e", "#0039a6", ("CHL",)),
    "Colombia": ("COL", "CONMEBOL", "CO", "#fcd116", "#003893", ("Colômbia",)),
    "Ecuador": ("ECU", "CONMEBOL", "EC", "#ffdd00", "#034ea2", ("Equador",)),
    "Paraguay": ("PAR", "CONMEBOL", "PY", "#d52b1e", "#0038a8", ("Paraguai", "PRY")),
    "Peru": ("PER", "CONMEBOL", "PE", "#ffffff", "#ffffff", ()),
    "Uruguay": ("URU", "CONMEBOL", "UY", "#5eb6e4", "#000000", ("Uruguai", "URY")),
    "Venezuela": ("VEN", "CONMEBOL", "VE", "#800020", "#ffffff", ()),
    # ------------------------------------------------------------------ CONCACAF
    "Antigua and Barbuda": ("ATG", "CONCACAF", "AG", "#ce1126", "#000000", ("Antígua e Barbuda",)),
    "Barbados": ("BRB", "CONCACAF", "BB", "#00267f", "#ffc726", ()),
    "Bermuda": ("BER", "CONCACAF", "BM", "#c8102e", "#ffffff", ()),
    "Canada": ("CAN", "CONCACAF", "CA", "#d80621", "#d80621", ()),
    "Cayman Islands": ("CAY", "CONCACAF", "KY", "#c8102e", "#ffffff", ()),
    "Costa Rica": ("CRC", "CONCACAF", "CR", "#ce1126", "#002b7f", ("CRI",)),
    "Cuba": ("CUB", "CONCACAF", "CU", "#cf142b", "#002a8f", ()),
    "Curaçao": ("CUW", "CONCACAF", "CW", "#002b7f", "#002b7f", ()),
    "Dominican Republic": ("DOM", "CONCACAF", "DO", "#002d62", "#ffffff", ("República Dominicana",)),
    "El Salvador": ("SLV", "CONCACAF", "SV", "#0047ab", "#0047ab", ()),
    "Grenada": ("GRN", "CONCACAF", "GD", "#ce1126", "#007a5e", ()),
    "Guatemala": ("GUA", "CONCACAF", "GT", "#ffffff", "#4997d0", ()),
    "Guyana": ("GUY", "CONCACAF", "GY", "#009e49", "#ffffff", ()),
    "Haiti": ("HAI", "CONCACAF", "HT", "#00209f", "#d21034", ()),
    "Honduras": ("HON", "CONCACAF", "HN", "#ffffff", "#0073cf", ()),
    "Jamaica": ("JAM", "CONCACAF", "JM", "#fed100", "#000000", ()),
    "Mexico": ("MEX", "CONCACAF", "MX", "#006847", "#ffffff", ("México",)),
    "Montserrat": ("MSR", "CONCACAF", "MS", "#00843d", "#ffffff", ()),
    "Nicaragua": ("NCA", "CONCACAF", "NI", "#0067c6", "#ffffff", ("NIC",)),
    "Panama": ("PAN", "CONCACAF", "PA", "#da121a", "#ffffff", ("Panamá",)),
    "Puerto Rico": ("PUR", "CONCACAF", "PR", "#ed0a3f", "#ffffff", ("Porto Rico",)),
    "St Kitts and Nevis": ("SKN", "CONCACAF", "KN", "#009e49", "#ffffff", ()),
    "St Lucia": ("LCA", "CONCACAF", "LC", "#65cfff", "#ffffff", ()),
    "St Vincent and Grenadines": ("VIN", "CONCACAF", "VC", "#ffffff", "#009e60", ()),
    "Suriname": ("SUR", "CONCACAF", "SR", "#ffffff", "#377e3f", ()),
    "Trinidad and Tobago": ("TRI", "CONCACAF", "TT", "#da1a35", "#000000", ()),
    "USA": ("USA", "CONCACAF", "US", "#ffffff", "#0a3161", ("United States", "Estados Unidos")),
    "Martinique": ("MTQ", "CONCACAF", "MQ", "#00a650", "#ffffff", ()),
    "Guadeloupe": ("GLP", "CONCACAF", "GP", "#c8102e", "#ffffff", ()),
    "French Guiana": ("GUF", "CONCACAF", "GF", "#ffde00", "#009739", ()),
    # ------------------------------------------------------------------ CAF
    "Algeria": ("ALG", "CAF", "DZ", "#ffffff", "#006233", ("Argélia", "DZA")),
    "Angola": ("ANG", "CAF", "AO", "#cc092f", "#000000", ("AGO",)),
    "Benin": ("BEN", "CAF", "BJ", "#fcd116", "#008751", ()),
    "Botswana": ("BOT", "CAF", "BW", "#75aadb", "#000000", ()),
    "Burkina Faso": ("BFA", "CAF", "BF", "#009e49", "#ef2b2d", ()),
    "Burundi": ("BDI", "CAF", "BI", "#ce1126", "#1eb53a", ()),
    "Cameroon": ("CMR", "CAF", "CM", "#007a5e", "#ce1126", ("Camarões",)),
    "Cape Verde": ("CPV", "CAF", "CV", "#003893", "#003893", ("Cape Verde Islands", "Cabo Verde")),
    "Central African Republic": ("CTA", "CAF", "CF", "#003082", "#ffffff", ()),
    "Chad": ("CHA", "CAF", "TD", "#002664", "#fecb00", ()),
    "Comoros": ("COM", "CAF", "KM", "#3a75c4", "#ffffff", ("Comoros Islands",)),
    "Congo": ("CGO", "CAF", "CG", "#009543", "#fbde4a", ("Republic of the Congo", "COG")),
    "DR Congo": ("COD", "CAF", "CD", "#007fff", "#007fff", ("Congo DR", "DRC", "Rep. Dem. do Congo")),
    "Egypt": ("EGY", "CAF", "EG", "#ce1126", "#ffffff", ()),
    "Equatorial Guinea": ("EQG", "CAF", "GQ", "#e32118", "#e32118", ("Guiné Equatorial",)),
    "Eritrea": ("ERI", "CAF", "ER", "#4189dd", "#ffffff", ()),
    "Eswatini": ("SWZ", "CAF", "SZ", "#3e5eb9", "#ffd900", ()),
    "Ethiopia": ("ETH", "CAF", "ET", "#078930", "#fcdd09", ("Etiópia",)),
    "Gabon": ("GAB", "CAF", "GA", "#fcd116", "#009e60", ("Gabão",)),
    "Gambia": ("GAM", "CAF", "GM", "#ce1126", "#0c1c8c", ("Gâmbia", "GMB")),
    "Ghana": ("GHA", "CAF", "GH", "#ffffff", "#ffffff", ("Gana",)),
    "Guinea": ("GUI", "CAF", "GN", "#ce1126", "#fcd116", ("Guiné", "GIN")),
    "Guinea-Bissau": ("GNB", "CAF", "GW", "#ce1126", "#009e49", ("Guiné-Bissau", "GBS")),
    "Ivory Coast": ("CIV", "CAF", "CI", "#f77f00", "#ffffff", ("Côte d'Ivoire", "Costa do Marfim")),
    "Kenya": ("KEN", "CAF", "KE", "#bb0000", "#006600", ("Quênia",)),
    "Lesotho": ("LES", "CAF", "LS", "#00209f", "#ffffff", ()),
    "Liberia": ("LBR", "CAF", "LR", "#bf0a30", "#002868", ()),
    "Libya": ("LBY", "CAF", "LY", "#e70013", "#000000", ()),
    "Madagascar": ("MAD", "CAF", "MG", "#fc3d32", "#007e3a", ("Madagáscar", "Madagascar")),
    "Malawi": ("MWI", "CAF", "MW", "#ce1126", "#ce1126", ()),
    "Mali": ("MLI", "CAF", "ML", "#14b53a", "#fcd116", ()),
    "Mauritania": ("MTN", "CAF", "MR", "#006233", "#ffc400", ("MRT",)),
    "Mauritius": ("MRI", "CAF", "MU", "#ea2839", "#ffffff", ("Maurícias",)),
    "Morocco": ("MAR", "CAF", "MA", "#c1272d", "#006233", ("Marrocos",)),
    "Mozambique": ("MOZ", "CAF", "MZ", "#d21034", "#000000", ("Moçambique",)),
    "Namibia": ("NAM", "CAF", "NA", "#003580", "#d21034", ()),
    "Niger": ("NIG", "CAF", "NE", "#e05206", "#ffffff", ("Níger", "NER")),
    "Nigeria": ("NGA", "CAF", "NG", "#008751", "#ffffff", ("Nigéria", "NGR")),
    "Rwanda": ("RWA", "CAF", "RW", "#fad201", "#00a1de", ()),
    "São Tomé and Príncipe": ("STP", "CAF", "ST", "#12ad2b", "#ffce00", ()),
    "Senegal": ("SEN", "CAF", "SN", "#ffffff", "#00853f", ()),
    "Sierra Leone": ("SLE", "CAF", "SL", "#1eb53a", "#0072c6", ()),
    "Somalia": ("SOM", "CAF", "SO", "#4189dd", "#ffffff", ()),
    "South Africa": ("RSA", "CAF", "ZA", "#ffb612", "#007749", ("África do Sul",)),
    "South Sudan": ("SSD", "CAF", "SS", "#ffffff", "#0f47af", ()),
    "Sudan": ("SDN", "CAF", "SD", "#d21034", "#ffffff", ("SUD",)),
    "Tanzania": ("TAN", "CAF", "TZ", "#1eb53a", "#00a3dd", ()),
    "Togo": ("TOG", "CAF", "TG", "#ffce00", "#006a4e", ("TGO",)),
    "Tunisia": ("TUN", "CAF", "TN", "#e70013", "#ffffff", ("Tunísia",)),
    "Uganda": ("UGA", "CAF", "UG", "#fcdc04", "#000000", ()),
    "Zambia": ("ZAM", "CAF", "ZM", "#198a00", "#198a00", ("Zâmbia", "ZMB")),
    "Zimbabwe": ("ZIM", "CAF", "ZW", "#ffd200", "#006400", ()),
    # ------------------------------------------------------------------ AFC
    "Afghanistan": ("AFG", "AFC", "AF", "#d32011", "#ffffff", ()),
    "Australia": ("AUS", "AFC", "AU", "#ffcd00", "#00843d", ()),
    "Bahrain": ("BHR", "AFC", "BH", "#ce1126", "#ffffff", ()),
    "Bangladesh": ("BAN", "AFC", "BD", "#006a4e", "#f42a41", ()),
    "China PR": ("CHN", "AFC", "CN", "#de2910", "#de2910", ("China",)),
    "Chinese Taipei": ("TPE", "AFC", "TW", "#0033a0", "#ffffff", ()),
    "Hong Kong": ("HKG", "AFC", "HK", "#de2910", "#ffffff", ()),
    "India": ("IND", "AFC", "IN", "#0047ab", "#ffffff", ()),
    "Indonesia": ("IDN", "AFC", "ID", "#ce1126", "#ffffff", ()),
    "Iran": ("IRN", "AFC", "IR", "#ffffff", "#ffffff", ("Irã",)),
    "Iraq": ("IRQ", "AFC", "IQ", "#ffffff", "#007a3d", ()),
    "Japan": ("JPN", "AFC", "JP", "#1d3b8b", "#ffffff", ("Japão",)),
    "Jordan": ("JOR", "AFC", "JO", "#ce1126", "#ffffff", ("Jordânia",)),
    "Korea Republic": ("KOR", "AFC", "KR", "#c60c30", "#000000", ("South Korea",)),
    "Lebanon": ("LBN", "AFC", "LB", "#ee161f", "#ffffff", ()),
    "Malaysia": ("MAS", "AFC", "MY", "#ffcc00", "#000000", ()),
    "Nepal": ("NEP", "AFC", "NP", "#dc143c", "#003893", ()),
    "Pakistan": ("PAK", "AFC", "PK", "#01411c", "#ffffff", ()),
    "Palestine": ("PLE", "AFC", "PS", "#ffffff", "#000000", ("Palestina", "PSE")),
    "Philippines": ("PHI", "AFC", "PH", "#0038a8", "#ffffff", ()),
    "Qatar": ("QAT", "AFC", "QA", "#8a1538", "#ffffff", ()),
    "Saudi Arabia": ("KSA", "AFC", "SA", "#ffffff", "#006c35", ("Arábia Saudita",)),
    "Sri Lanka": ("SRI", "AFC", "LK", "#8d153a", "#ffffff", ()),
    "Syria": ("SYR", "AFC", "SY", "#ce1126", "#ffffff", ()),
    "Tajikistan": ("TJK", "AFC", "TJ", "#cc0000", "#ffffff", ()),
    "Thailand": ("THA", "AFC", "TH", "#241d4f", "#241d4f", ()),
    "Turkmenistan": ("TKM", "AFC", "TM", "#00843d", "#ffffff", ()),
    "United Arab Emirates": ("UAE", "AFC", "AE", "#ffffff", "#ffffff", ()),
    "Uzbekistan": ("UZB", "AFC", "UZ", "#ffffff", "#1eb53a", ("Uzbequistão",)),
    "Yemen": ("YEM", "AFC", "YE", "#ce1126", "#ffffff", ()),
    # ------------------------------------------------------------------ OFC
    "New Zealand": ("NZL", "OFC", "NZ", "#ffffff", "#000000", ("Nova Zelândia",)),
    "Fiji": ("FIJ", "OFC", "FJ", "#ffffff", "#000000", ("FJI",)),
    "New Caledonia": ("NCL", "OFC", "NC", "#d52b1e", "#d52b1e", ()),
    "Vanuatu": ("VAN", "OFC", "VU", "#d21034", "#000000", ()),
    "Cook Islands": ("COK", "OFC", "CK", "#00247d", "#ffffff", ()),
}
NOT_FIFA = {"Martinique", "Guadeloupe", "French Guiana", "Greenland"}
SUSPENDED = {"Russia"}

# league country names (world data) that differ from the nation names above
COUNTRY_ALIASES = {"Turkey": "Türkiye", "China": "China PR", "South Korea": "Korea Republic"}


@functools.lru_cache(maxsize=1)
def _index() -> dict:
    out = {}
    for name, (code, _conf, iso2, _s, _h, aliases) in NATIONS.items():
        for key in (name, code, *aliases):
            out[fold(key)] = name
    return out


def canonical(nationality) -> str | None:
    """The nation a nationality string of the player data stands for, or None (unknown, historic, blank)."""
    if not nationality:
        return None
    return _index().get(fold(nationality))


def conf_of(name: str) -> str | None:
    n = NATIONS.get(name)
    return n[1] if n else None


def conf_of_country(country: str) -> str | None:
    """Confederation of a league's country (world data names)."""
    return conf_of(COUNTRY_ALIASES.get(country, country)) or conf_of(canonical(country) or "")


def flag(name: str) -> str:
    """The code of a nation's flag, the name of its drawing in web/static/flags: ISO 3166 alpha-2, GB-ENG, GB-SCT, GB-WLS, GB-NIR."""
    if name and name not in NATIONS and name[-5:-4] == " " and name[-4:].isdigit():   # "Brazil 1970" (fm/legends.py)
        base = name[:-5]
        name = canonical({"West Germany": "Germany"}.get(base, base)) or base
    if name == "Northern Ireland":
        return "GB-NIR"
    return (NATIONS[name][2] if name in NATIONS else "") or "none"
