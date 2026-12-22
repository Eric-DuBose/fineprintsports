"""One color rule for every team name we print (Eric, Dec 22 2026: St. Louis' text did not look like its logo; "consistent
amongst all teams in both leagues"). A name prints only in an exact color a reader can see in that team's logo: no darkened,
brightened or borrowed shades. Lists are in order of preference; each color covers at least 3% of the drawn logo and reads on Paper (3:1)."""
import team_colors as TC

NHL = {"ANA": ("#CF4520", "#010101"), "BOS": ("#010101",), "BUF": ("#003087",), "CAR": ("#CD001A", "#010101"), "CBJ": ("#041E42", "#C8102E"), "CGY": ("#C8102E",),
       "CHI": ("#C8102E", "#010101"), "COL": ("#862633", "#236192"), "DAL": ("#00843D", "#010101"), "DET": ("#C8102E",), "EDM": ("#00205B", "#CF4520"),
       "FLA": ("#041E42", "#C8102E"), "LAK": ("#010101",), "MIN": ("#154734", "#A6192E"), "MTL": ("#A6192E", "#001E62"), "NJD": ("#CD001A", "#010101"),
       "NSH": ("#041E42",), "NYI": ("#003087", "#FC4C02"), "NYR": ("#0033A0", "#C8102E"), "OTT": ("#C8102E", "#010101"), "PHI": ("#DC4405", "#010101"),
       "PIT": ("#010101",), "SEA": ("#041C2C",), "SJS": ("#00778B", "#010101"), "STL": ("#006AC6",), "TBL": ("#00205B",), "TOR": ("#00205B",),
       "UTA": ("#010101",), "VAN": ("#00205B", "#041C2C"), "VGK": ("#333F48", "#010101"), "WPG": ("#041E42", "#53565A"), "WSH": ("#041E42", "#C8102E")}
NBA = {"ATL": ("#C8102E",), "BKN": ("#000000",), "BOS": ("#008348", "#000000"), "CHA": ("#1D1160", "#00788C"), "CHI": ("#CE1141", "#000000"), "CLE": ("#860038", "#000000"),
       "DAL": ("#0064B1", "#061922"), "DEN": ("#0D2240", "#8B2332"), "DET": ("#C8102E", "#1D428A"), "GSW": ("#1D428A",), "HOU": ("#CE0E2D", "#061922"), "IND": ("#002D62",),
       "LAC": ("#C8102E", "#12173F"), "LAL": ("#542C81",), "MEM": ("#5D76A9", "#12173F"), "MIA": ("#98002E", "#000000"), "MIL": ("#00471B",), "MIN": ("#1D428A", "#009A44"),
       "NOP": ("#001C44",), "NYK": ("#1D428A",), "OKC": ("#007AC1", "#002D62", "#F05133"), "ORL": ("#0050B5", "#061922"), "PHI": ("#1D428A",), "PHX": ("#E56020", "#000000"),
       "POR": ("#CF0A2C", "#000000"), "SAC": ("#592D81", "#63717A"), "SAS": ("#000000",), "TOR": ("#BD1B21", "#000000"), "UTA": ("#4E008E",), "WAS": ("#0D2240", "#CF0A2C")}
NFL = {"ARI": ("#96223E", "#000000"), "ATL": ("#A71930", "#000000"), "BAL": ("#241773", "#000000"), "BUF": ("#00338D", "#C60C3D"), "CAR": ("#0085CA", "#000000"),
       "CHI": ("#0B162A", "#C73702"), "CIN": ("#FB4E13", "#000000"), "CLE": ("#FE3B00", "#301C00"), "DAL": ("#002244",), "DEN": ("#FB4F14", "#002244"),
       "DET": ("#0076B6",), "GB": ("#1F3630",), "HOU": ("#03202F", "#A71930"), "IND": ("#002C5F",), "JAX": ("#006778", "#000000"), "KC": ("#E31837", "#000000"),
       "LA": ("#003594",), "LAC": ("#0080C6",), "LV": ("#000000",), "MIA": ("#008E97", "#FC4B01"), "MIN": ("#4F2683", "#000000"), "NE": ("#002244", "#C60C30"),
       "NO": ("#000000",), "NYG": ("#0B2265",), "NYJ": ("#11563F",), "PHI": ("#004C54", "#000000"), "PIT": ("#000000",), "SEA": ("#002244",),
       "SF": ("#A90000", "#000000"), "TB": ("#D50909", "#000000"), "TEN": ("#16243E", "#4B92DB"), "WAS": ("#591313",)}
PAL = {"nhl": NHL, "nba": NBA, "nfl": NFL}
# Too pale to read as text. Only when two teams would otherwise both print black: the logo's own gold, silver or ice blue, darkened until it reads.
PALE = {"nhl": {"BOS": "#FFB81C", "PIT": "#FFB81C", "NSH": "#FFB81C", "LAK": "#A2AAAD", "SEA": "#6BA4B8", "UTA": "#6CACE4", "VGK": "#B9975B"},
        "nba": {"SAS": "#C4CED4", "IND": "#FDBB30", "NOP": "#BA9D69"},
        "nfl": {"NO": "#D3BC8D", "PIT": "#EEAC1D", "LV": "#A4ABAE", "WAS": "#FEB511", "GB": "#FFB711", "SEA": "#69BE28", "MIN": "#FFC52E", "BAL": "#BB9334", "DAL": "#B0B7BC", "PHI": "#A4ABAE"}}


def inks(lg, a, h):
    """(away, home): each team's first color, or the nearest pair from the two logos a reader can tell apart.
    Two logos with nothing but close colors (navy against navy) keep one team in its own color and print the other in black."""
    opt = lambda t: [(c, i) for i, c in enumerate(PAL[lg][t])]
    x, y = TC.pick(opt(a), opt(h))
    if not TC.clash(x, y): return x, y
    x, y = max(((p, q) for p, q in ((TC.INK, y), (x, TC.INK), (x, y))), key=lambda c: TC.diff(*c))
    if not TC.clash(x, y): return x, y
    pale = lambda t: [TC.readable(PALE[lg][t], target=3.6)] if t in PALE[lg] else []
    pairs = [(p, PAL[lg][h][0]) for p in pale(a)] + [(PAL[lg][a][0], q) for q in pale(h)] + [(p, q) for p in pale(a) for q in pale(h)]
    return max(pairs, key=lambda c: (not TC.clash(*c), TC.diff(*c))) if pairs else (x, y)
