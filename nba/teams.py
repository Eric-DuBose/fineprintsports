"""NBA team reference: abbreviations, display names, colours, and the house team-ink rule."""
import colorsys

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


def _lab(hx):
    c = [int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c]
    X, Y, Z = (.4124 * c[0] + .3576 * c[1] + .1805 * c[2]) / .95047, .2126 * c[0] + .7152 * c[1] + .0722 * c[2], (.0193 * c[0] + .1192 * c[1] + .9505 * c[2]) / 1.08883
    f = lambda t: t ** (1 / 3) if t > .008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(X), f(Y), f(Z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def color_diff(c1, c2):
    """CIELAB colour difference (dE76), same test as the NHL desk: about 20 or less reads as 'the same colour' to a fan."""
    return sum((p - q) ** 2 for p, q in zip(_lab(c1), _lab(c2))) ** .5


def team_inks(a, h, min_diff=20):
    """(away, home) text colours for one game, same rule as the NHL desk (build.py team_inks). Both teams keep their brand
    colour unless the two are a real lookalike; then one team switches to its secondary (a real colour preferred over black).
    If no secondary helps, both keep their brand colours rather than a washed-out version."""
    a, h = ESPN_ABBR.get(a, a), ESPN_ABBR.get(h, h)
    ca, ch = team_ink(a), team_ink(h)
    if color_diff(ca, ch) >= min_diff:
        return ca, ch
    opts = []
    for tm, other, is_away in ((a, ch, True), (h, ca, False)):
        sec = COLORS.get(tm, ("#1A1612", "#1A1612"))[1]
        alt = team_ink(tm, alt=True)
        if _neutral(sec) and _lum(sec) < .3:
            alt = "#1A1612"   # black secondary (Bulls, Rockets, Blazers...): plain ink reads better than a washed-out primary
        elif color_diff(alt, sec) > 25:
            continue          # gold/yellow secondaries turn brown once darkened for paper: that's not their colour
        if alt != team_ink(tm):
            opts.append((color_diff(alt, other) - (8 if _neutral(sec) else 0), alt, is_away))
    opts = [o for o in opts if o[0] >= min_diff]
    if opts:
        _, alt, is_away = max(opts)
        return (alt, ch) if is_away else (ca, alt)
    return ca, ch
