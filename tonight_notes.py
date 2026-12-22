"""The callouts on the NHL Tonight page: one per team, every game (Eric, Dec 22 2026), written from the data so a slate can
never go out with a team missing. load() once per render, then callout(team, home) and series(away, home).

A callout is how the team comes in (streak, last 10, or last result) plus a hot scorer or the habit where it ranks closest to
the top or bottom of the league. Results come from the official finals in data/games_<date>.csv: a shootout can miss its last
goal in the play-by-play (Dec 14 2026, Panthers at Flyers)."""
import glob, pathlib, sys

import pandas as pd

import tonight_page as TP

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "nhl" / "game"))
import pregame, preview   # noqa: E402

FULL = {"ANA": "Anaheim Ducks", "BOS": "Boston Bruins", "BUF": "Buffalo Sabres", "CAR": "Carolina Hurricanes", "CBJ": "Columbus Blue Jackets", "CGY": "Calgary Flames",
        "CHI": "Chicago Blackhawks", "COL": "Colorado Avalanche", "DAL": "Dallas Stars", "DET": "Detroit Red Wings", "EDM": "Edmonton Oilers", "FLA": "Florida Panthers",
        "LAK": "Los Angeles Kings", "MIN": "Minnesota Wild", "MTL": "Montreal Canadiens", "NJD": "New Jersey Devils", "NSH": "Nashville Predators", "NYI": "New York Islanders",
        "NYR": "New York Rangers", "OTT": "Ottawa Senators", "PHI": "Philadelphia Flyers", "PIT": "Pittsburgh Penguins", "SEA": "Seattle Kraken", "SJS": "San Jose Sharks",
        "STL": "St. Louis Blues", "TBL": "Tampa Bay Lightning", "TOR": "Toronto Maple Leafs", "UTA": "Utah Mammoth", "VAN": "Vancouver Canucks", "VGK": "Vegas Golden Knights",
        "WPG": "Winnipeg Jets", "WSH": "Washington Capitals"}
NICK = {t: ("Maple Leafs" if t == "TOR" else "Red Wings" if t == "DET" else "Blue Jackets" if t == "CBJ" else "Golden Knights" if t == "VGK" else v.split()[-1]) for t, v in FULL.items()}
CITY = {}
_day = _dates = _names = _goals = LT = None
_res = {}


def load(day, teams, table):
    """day: Timestamp of the slate; teams: {abbr: standings row}; table: pregame.table()."""
    global _day, _dates, _names, _goals, LT
    _day = day; CITY.update({k: v["name"] for k, v in teams.items()})
    G = pd.concat([pd.read_csv(f, usecols=["game_id", "date"]) for f in glob.glob(str(ROOT / "nhl/game/data/games_*.csv"))])
    _dates = G.drop_duplicates("game_id").set_index("game_id").date
    y = pregame.SEASON // 10000
    fs = [f for f in glob.glob(str(ROOT / "data/games_20*.csv")) if f"{y}-09" < pathlib.Path(f).stem[6:] < f"{y + 1}-08"]
    off = pd.concat([pd.read_csv(f) for f in fs])
    off = {(r.date, r.away, r.home): r.home_goals > r.away_goals for r in off.itertuples()}
    _res.clear(); T = table[table.season == table.season.max()].sort_values("gid")
    for x in T.itertuples():
        d = _dates.get(int(x.gid))
        if d is None or pd.Timestamp(d) >= day: continue   # a rerun must not see tonight's results
        a, h = pregame.ID[int(x.a)], pregame.ID[int(x.h)]; hw = off.get((d, a, h), x.hw == 1)
        if hw != (x.hw == 1):   # fixed in the shared table too, so every habit below counts it; the win chances are already made
            print(f"winner corrected from the official final: {int(x.gid)}", file=sys.stderr); table.loc[x.Index, "hw"] = float(hw)
        for t, o, gf, ga, home in ((h, a, x.hg, x.ag, True), (a, h, x.ag, x.hg, False)):
            _res.setdefault(t, []).append(dict(gid=int(x.gid), opp=o, home=home, won=bool(hw) == home, ot=x.decision != "REG",
                                               so=x.decision == "SO", gf=int(gf), ga=int(ga)))
    ev = pregame._season_events(); LT = preview.little_things(ev)
    _names = pd.read_csv(ROOT / "nhl/game/data/players.csv").drop_duplicates("player_id", keep="last").set_index("player_id").name
    _goals = ev[(ev.season == pregame.SEASON) & (ev.type == "goal") & (ev.period_type != "SO")]


def rec(rs):
    w = sum(r["won"] for r in rs); o = sum(not r["won"] and r["ot"] for r in rs)
    return f"{w}-{len(rs) - w - o}" + (f"-{o}" if o else "")


def form(t):
    """How the team comes in: a streak, a hot or cold ten games, or its last result."""
    r = _res[t]; n = lambda f: next((i for i, x in enumerate(reversed(r)) if not f(x)), len(r))
    w, l, x = n(lambda g: g["won"]), n(lambda g: not g["won"]), r[-1]
    extra = n(lambda g: not g["won"] and g["ot"])
    if w >= 3: return f"has won {w} straight"
    if extra >= 3: return f"has lost {extra} straight in overtime or a shootout"
    if l >= 3: return f"has lost {l} straight"
    wins = sum(g["won"] for g in r[-10:])
    if wins >= 7 or wins <= 3: return f"is {rec(r[-10:])} in its last 10"
    d = (_day - pd.Timestamp(_dates[x["gid"]])).days
    dy = "last night" if d == 1 else f"on {pd.Timestamp(_dates[x['gid']]):%A}" if d < 7 else f"on {pd.Timestamp(_dates[x['gid']]):%b %-d}"
    hi, lo = max(x["gf"], x["ga"]), min(x["gf"], x["ga"])
    opp = {"NYI": "the Islanders", "NYR": "the Rangers"}.get(x["opp"], CITY[x["opp"]])
    if x["so"]: return f"{'beat' if x['won'] else 'lost to'} {opp} in a shootout {dy}"
    return f"{'beat' if x['won'] else 'lost to'} {opp} {hi}-{lo}{' in overtime' if x['ot'] else ''} {dy}"


TRAIT = {  # key: (when it is a strength, when it is a weakness); v = value, n = nickname
    "trail_pct": ("{n} have trailed for {v} of game time", "{n} have trailed for {v} of game time"),
    "lead_pct": ("{n} have led for {v} of game time", "{n} have led for only {v} of game time"),
    "comeback_wins": ("{n} have {v} wins after trailing", None), "blown_leads": (None, "{n} have lost {v} games they led"),
    "trailed_after_2": ("{n} are {v} when trailing after two periods", None), "led_after_2": ("{n} are {v} when leading after two periods", "{n} are {v} when leading after two periods"),
    "win_scoring_first": ("{n} are {v} when they score first", "{n} are {v} when they score first"),
    "p3_diff": ("{n} are {v} in third-period goals", "{n} are {v} in third-period goals"), "p1_diff": ("{n} are {v} in first-period goals", "{n} are {v} in first-period goals"),
    "past_reg": ("{n} are {v} past regulation", "{n} are {v} past regulation"), "after_loss": ("{n} are {v} after a loss", "{n} are {v} after a loss"),
    "one_goal": ("{n} are {v} in one-goal games", "{n} are {v} in one-goal games"), "home": ("{n} are {v} at home", "{n} are {v} at home"), "road": ("{n} are {v} on the road", "{n} are {v} on the road")}


def trait(t, home):
    """The one habit that sets the team apart: its most extreme league rank among the plain-English ones."""
    best = None
    for k, (good, bad) in TRAIT.items():
        x = LT[t][k]
        if x["rank"] is None or k == ("road" if home else "home"): continue
        for s, d in ((good, x["rank"] - 1), (bad, 32 - x["rank"])):
            if s and (best is None or d < best[0]): best = (d, s, x, s is good)
    d, s, x, good = best
    kk = [k for k in TRAIT if LT[t][k] is x][0]
    if kk in ("trail_pct", "lead_pct"):
        least = good == (kk == "trail_pct"); return "The " + s.format(n=NICK[t], v=x["disp"]) + ", " + (TP.ordn(d + 1) + "-" if d else "the ") + ("least" if least else "most") + " in the NHL"
    ties = sum(LT[o][kk]["val"] == x["val"] for o in LT) > 1
    place = ("tied for " if ties else "") + (TP.ordn(d + 1) + "-" if d else "") + ("best in the NHL" if good else "worst in the NHL")
    return "The " + s.format(n=NICK[t], v=x["disp"]) + ", " + place


def scorer(t):
    ids = [g["gid"] for g in _res[t][-5:]]
    g = _goals[_goals.game_id.isin(ids) & (_goals.team_id == {v: k for k, v in pregame.ID.items()}[t])].p1.value_counts()
    return f"{_names[int(g.index[0])]} has {g.iloc[0]} goals in the last 5 games" if len(g) and g.iloc[0] >= 4 else None


def callout(t, home):
    return f"<b>{CITY[t]}</b> {form(t)}. {scorer(t) or trait(t, home)}."


def series(a, h):
    g = [r for r in _res[h] if r["opp"] == a]
    if not g: return "First meeting this season."
    w = sum(r["won"] for r in g); l = len(g) - w
    if len(g) == 1: return f"{CITY[h if w else a]} won the first meeting {max(g[0]['gf'], g[0]['ga'])}-{min(g[0]['gf'], g[0]['ga'])}{' in a shootout' if g[0]['so'] else ' in overtime' if g[0]['ot'] else ''}."
    if w == l: return f"The season series is tied {w}-{l}."
    return f"{CITY[h if w > l else a]} leads the season series {max(w, l)}-{min(w, l)}."
