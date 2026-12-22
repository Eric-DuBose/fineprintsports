"""NBA team reference: abbreviations, display names, colours, and the house team-ink rule."""
import colorsys, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import team_colors   # noqa: E402

PAPER = "#F4EFE6"

# abbr: (display name, conference, ESPN full name)
TEAMS = {
    "ATL": ("Atlanta", "East", "Atlanta Hawks"), "BOS": ("Boston", "East", "Boston Celtics"),
    "BKN": ("Brooklyn", "East", "Brooklyn Nets"), "CHA": ("Charlotte", "East", "Charlotte Hornets"),
    "CHI": ("Chicago", "East", "Chicago Bulls"), "CLE": ("Cleveland", "East", "Cleveland Cavaliers"),
    "DET": ("Detroit", "East", "Detroit Pistons"), "IND": ("Indiana", "East", "Indiana Pacers"),
    "MIA": ("Miami", "East", "Miami Heat"), "MIL": ("Milwaukee", "East", "Milwaukee Bucks"),
    "NYK": ("New York", "East", "New York Knicks"), "ORL": ("Orlando", "East", "Orlando Magic"),
    "PHI": ("Philadelphia", "East", "Philadelphia 76ers"), "TOR": ("Toronto", "East", "Toronto Raptors"),
    "WAS": ("Washington", "East", "Washington Wizards"),
    "DAL": ("Dallas", "West", "Dallas Mavericks"), "DEN": ("Denver", "West", "Denver Nuggets"),
    "GSW": ("Golden State", "West", "Golden State Warriors"), "HOU": ("Houston", "West", "Houston Rockets"),
    "LAC": ("LA Clippers", "West", "LA Clippers"), "LAL": ("LA Lakers", "West", "Los Angeles Lakers"),
    "MEM": ("Memphis", "West", "Memphis Grizzlies"), "MIN": ("Minnesota", "West", "Minnesota Timberwolves"),
    "NOP": ("New Orleans", "West", "New Orleans Pelicans"), "OKC": ("Oklahoma City", "West", "Oklahoma City Thunder"),
    "PHX": ("Phoenix", "West", "Phoenix Suns"), "POR": ("Portland", "West", "Portland Trail Blazers"),
    "SAC": ("Sacramento", "West", "Sacramento Kings"), "SAS": ("San Antonio", "West", "San Antonio Spurs"),
    "UTA": ("Utah", "West", "Utah Jazz"),
}
BY_FULL = {v[2]: k for k, v in TEAMS.items()}
BY_FULL["Los Angeles Clippers"] = "LAC"
# ESPN's short codes that differ from ours
ESPN_ABBR = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS", "PHO": "PHX", "BRK": "BKN", "CHO": "CHA"}


def abbr(code_or_name):
    s = code_or_name.strip()
    if s in TEAMS:
        return s
    if s in ESPN_ABBR:
        return ESPN_ABBR[s]
    return BY_FULL[s]


# Primary, secondary: exact hexes from teamcolorcodes.com (NBA page, checked Dec 9 2026). Utah isn't updated there for the
# 2025 rebrand, so it keeps ESPN's current purple and light blue. Used only to tint team names (no logos, per house rules).
COLORS = {
    "ATL": ("#E03A3E", "#C1D32F"), "BOS": ("#007A33", "#BA9653"), "BKN": ("#000000", "#FFFFFF"),
    "CHA": ("#1D1160", "#00788C"), "CHI": ("#CE1141", "#000000"), "CLE": ("#860038", "#041E42"),
    "DAL": ("#00538C", "#002B5E"), "DEN": ("#0E2240", "#FEC524"), "DET": ("#C8102E", "#1D42BA"),
    "GSW": ("#1D428A", "#FFC72C"), "HOU": ("#CE1141", "#000000"), "IND": ("#002D62", "#FDBB30"),
    "LAC": ("#C8102E", "#1D428A"), "LAL": ("#552583", "#FDB927"), "MEM": ("#5D76A9", "#12173F"),
    "MIA": ("#98002E", "#F9A01B"), "MIL": ("#00471B", "#EEE1C6"), "MIN": ("#0C2340", "#236192"),
    "NOP": ("#0C2340", "#C8102E"), "NYK": ("#006BB6", "#F58426"), "OKC": ("#007AC1", "#EF3B24"),
    "ORL": ("#0077C0", "#C4CED4"), "PHI": ("#006BB6", "#ED174C"), "PHX": ("#1D1160", "#E56020"),
    "POR": ("#E03A3E", "#000000"), "SAC": ("#5A2D81", "#63727A"), "SAS": ("#C4CED4", "#000000"),
    "TOR": ("#CE1141", "#000000"), "UTA": ("#4E008E", "#79A3DC"), "WAS": ("#002B5C", "#E31837"),
}


def _lum(hx):
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(a, b=PAPER):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _neutral(hx):
    c = [int(hx[i:i + 2], 16) for i in (1, 3, 5)]
    return max(c) - min(c) < 24


def team_ink(abbr_, target=4.5, alt=False):
    """Brand colour as is, darkened in HSL only as far as needed for 4.5:1 on Paper (no brightening, no neon).
    Black or silver primaries use the secondary; all-neutral teams (Spurs, Nets) print in ink. alt=True uses the secondary."""
    abbr_ = ESPN_ABBR.get(abbr_, abbr_)
    prim, sec = COLORS.get(abbr_, ("#1A1612", "#1A1612"))
    base = sec if (alt or _neutral(prim)) and not _neutral(sec) else prim
    if _neutral(base):
        return "#1A1612"
    r, g, b = (int(base[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    c = base
    while _contrast(c) < target and l > 0.05:
        l -= 0.02
        c = "#" + "".join(f"{round(v * 255):02X}" for v in colorsys.hls_to_rgb(h, l, s))
    return c


def team_inks(a, h):
    """(away, home) text colours for one game: both teams' usual colours unless they clash (team_colors.py has the rule)."""
    a, h = ESPN_ABBR.get(a, a), ESPN_ABBR.get(h, h)
    return team_colors.pick(*(team_colors.options(team_ink(t), COLORS.get(t, ()), extra=("#C4CED4",) if t == "SAS" else ())
                              for t in (a, h)))
