"""NBA team reference: abbreviations, display names, colours, and the house team-ink rule."""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import logo_ink   # noqa: E402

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


def team_ink(abbr_, target=4.5, alt=False):
    """The exact logo color a team's name prints in (logo_ink.py); alt=True is its second logo color, if it has one."""
    p = logo_ink.NBA.get(ESPN_ABBR.get(abbr_, abbr_), ("#1A1612",))
    return p[-1 if alt else 0]


def team_inks(a, h):
    """(away, home) text colors for one game, both from the two logos and never too close (logo_ink.py has the rule)."""
    return logo_ink.inks("nba", ESPN_ABBR.get(a, a), ESPN_ABBR.get(h, h))
