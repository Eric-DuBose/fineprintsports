"""'Tonight' preview graphic. This file holds the night's games and the NHL numbers; tonight_page.py owns the layout, shared
with the NBA (approved by Eric, Dec 22 2026), and tonight_notes.py writes a callout for both teams in every game.

Each game: modeled winner (logo, full name, xx.x%), a callout per team, the season series, one standings line when tonight can
move a team, both goalies, and six numbers with league rank and last 10. Small rows on big slates.
Which of a game's config lines print: the first IF line that isn't "Either result". WATCH, NOTE and the 3-2-1 line stay in the
config for gotn.py and the daily log.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import build
import logo_ink
import tonight_page as TP
sys.path.insert(0, str(pathlib.Path(__file__).parent / "nhl" / "game"))
import pregame
from pandas import Timestamp as pd_ts

ROOT = pathlib.Path(__file__).parent
DATE_LABEL, DATE_LONG, THROUGH = "SATURDAY, JAN 2", "Jan 2, 2027", "Jan 1"
SNAP = "data/standings_2027-01-01.csv"
HEADLINE = "Washington Goes for <em>6</em> Straight"
build.PANEL_BG = "#F4EFE6"
teams = {t["team"]: t for ts in build.compute(build.load_csv(ROOT / SNAP)).values() for t in ts}
DIV = {"Atlantic": "ATLANTIC", "Metropolitan": "METROPOLITAN", "Central": "CENTRAL", "Pacific": "PACIFIC"}
ORD = {1: "1st", 2: "2nd", 3: "3rd"}

# away, home, time ET, national TV, home win %, IF, WATCH, NOTE, ★ (or None)
HERO = None
GOTN = {"OTT@WSH"}
GAMES = [
    ("MTL", "FLA", "1:00", "ESPN+", None,
     ["<b>Panthers win</b> → take 1st in the Atlantic if Ottawa loses in regulation",
      "<b>Either result</b> → Montreal stays 3rd in the Atlantic"],
     None, "<b>Florida</b> lost 4-3 in a shootout in Nashville on Friday", None),
    ("EDM", "DET", "3:30", "ESPN+", None,
     ["<b>Either result</b> → Edmonton stays 1st in the Pacific", "<b>Either result</b> → Detroit stays 7th in the Atlantic"],
     None, "<b>Detroit</b> has lost 2 straight. Edmonton won 4-1 in Boston on Wednesday", None),
    ("BUF", "TBL", "7:00", "ESPN+", None,
     ["<b>Lightning win in regulation</b> → take Buffalo's wild-card spot for now",
      "<b>Sabres win</b> → stay in a wild-card spot"],
     None, "<b>Tampa Bay</b> has lost 6 straight. Buffalo has lost 2 straight", None),
    ("OTT", "WSH", "7:00", "ESPN+", None,
     ["<b>Capitals get a point</b> → into 3rd in the Metro",
      "<b>Senators get a point</b> → stay 1st in the Atlantic"],
     None, "<b>Washington</b> has won 5 straight, 8-3 in Columbus on Thursday", None),
    ("NSH", "CAR", "7:00", "ESPN+", None,
     ["<b>Predators get a point</b> → stay 2nd in the Central", "<b>Either result</b> → Carolina stays 1st in the Metro"],
     None, "<b>Carolina</b> has won 4 straight. Nashville beat Florida 4-3 in a shootout on Friday", None),
    ("BOS", "CBJ", "7:00", "ESPN+", None,
     ["<b>Either result</b> → Boston stays 6th in the Atlantic", "<b>Either result</b> → Columbus stays 6th in the Metro"],
     None, "<b>Boston</b> has lost 2 straight, 3-2 in Chicago on Friday", None),
    ("STL", "MIN", "7:00", "ESPN+", None,
     ["<b>Blues win</b> → stay in a wild-card spot", "<b>Either result</b> → Minnesota stays 1st in the Central"],
     None, "<b>Minnesota</b> has won 2 straight. St. Louis won 4-2 in Vegas on Thursday", None),
    ("CGY", "WPG", "7:00", "ESPN+", None,
     ["<b>Jets get a point</b> → Calgary stays 7th in the Pacific", "<b>Either result</b> → Winnipeg stays 7th in the Central"],
     None, "<b>Calgary</b> has won 3 straight, 5-2 over Winnipeg on Thursday", None),
    ("TOR", "SJS", "7:00", "ESPN+", None,
     ["<b>Either result</b> → San Jose stays 3rd in the Pacific", "<b>Either result</b> → Toronto stays 8th in the Atlantic"],
     None, "<b>San Jose</b> has lost 2 straight, 2-1 to Philadelphia on Friday",
     "Under 3-2-1, San Jose is out of a playoff spot whatever happens tonight"),
    ("CHI", "DAL", "8:00", "ESPN+", None,
     ["<b>Stars lose in regulation</b> → stay out of a playoff position", "<b>Either result</b> → Chicago stays 8th in the Central"],
     None, "<b>Dallas</b> has lost 3 straight. Chicago beat Boston 3-2 on Friday", None),
    ("NJD", "LAK", "9:00", "ESPN+", None,
     ["<b>Kings win in regulation</b> → stay 5th in the Pacific", "<b>Either result</b> → New Jersey stays 2nd in the Metro"],
     None, "<b>New Jersey</b> has lost 6 straight. Los Angeles has won 4 straight", None),
    ("VAN", "UTA", "10:00", "ESPN+", None,
     ["<b>Utah wins</b> → stays in a wild-card spot", "<b>Either result</b> → Vancouver stays 8th in the Pacific"],
     None, "<b>Utah</b> has won 2 straight, 2-1 over Colorado on Thursday", None),
    ("COL", "VGK", "10:00", "ESPN+", None,
     ["<b>Golden Knights win</b> → Colorado stays 3rd in the Central", "<b>Either result</b> → Vegas stays 2nd in the Pacific"],
     None, "<b>Colorado</b> lost 2-1 in Utah on Thursday. Vegas lost 4-2 to St. Louis", None),
    ("NYI", "SEA", "10:00", "ESPN+", None,
     ["<b>Kraken get a point</b> → the Islanders stay out of a playoff position", "<b>Either result</b> → Seattle stays out of a playoff position"],
     None, "<b>The Islanders</b> lost 4-2 to Washington on Wednesday. Seattle lost 3-1 in Vancouver", None),
]
STATS = [("6", "<strong>Straight losses</strong> each for Tampa Bay and New Jersey."),
         ("5", "<strong>Straight wins</strong> for Washington, at home to Ottawa tonight."),
         ("4", "<strong>Straight wins</strong> each for Carolina and Los Angeles.")]
BUZZ = {"MTL@FLA": "Atlantic Clash", "EDM@DET": "Cross-Conference", "BUF@TBL": "Wild Card Race", "OTT@WSH": "East Leaders",
        "NSH@CAR": "Cross-Conference", "BOS@CBJ": "East Race", "STL@MIN": "Central Clash", "CGY@WPG": "Western Race",
        "TOR@SJS": "Cross-Conference", "CHI@DAL": "Central Clash", "NJD@LAK": "Cross-Conference", "VAN@UTA": "Western Race",
        "COL@VGK": "West Heavyweights", "NYI@SEA": "Cross-Conference"}
_t = lambda g: (lambda h, m: ((h + 12) if h < 11 else h, m))(*map(int, g[2].split(":")))  # "12:30" is noon; 1:00-10:59 are PM


def later_games():
    """Game ids on or after the slate's date."""
    import csv, glob
    day = str(pd_ts(DATE_LONG).date())
    return {int(r["game_id"]) for f in glob.glob(str(ROOT / "nhl/game/data/games_*.csv")) for r in csv.DictReader(open(f)) if r["date"] >= day}


def check_slate():
    """Stop here if GAMES differs from the league schedule: a game missing, home and away swapped, or a wrong start time."""
    import csv, glob
    sys.path.insert(0, str(ROOT / "social"))
    import claims
    day = str(pd_ts(DATE_LONG).date()); et = lambda s: pd_ts(s).tz_convert("America/New_York").strftime("%-I:%M")
    real = [(r["away"], r["home"], et(r["start_utc"])) for f in glob.glob(str(ROOT / "nhl/game/data/games_*.csv")) for r in csv.DictReader(open(f))
            if r["date"] == day and r["state"] not in ("PPD", "CNCL")]
    bad = claims.slate([g[:3] for g in GAMES + ([HERO] if HERO else [])], real)
    if bad: raise SystemExit("Tonight card not built. Fix GAMES (away team first, then home) and rerun:\n  " + "\n  ".join(bad))


check_slate()
try:   # the stat panel (league rank, last 10) needs the season's xG; without it there is no card to render
    _ev, _late = pregame._season_events(), later_games()   # a rerun after puck drop must not see tonight's results
    pregame._season_events = lambda: _ev[~_ev.game_id.isin(_late)]
    _ST, _LG = pregame.team_stats(); _T = pregame.table()
except Exception as e:
    raise SystemExit(f"Tonight card: team stats unavailable ({type(e).__name__}: {e}). Rebuild nhl/game/data/xg_model.pkl "
                     "with python nhl/game/xg.py, then rerun.")
MODEL, MODEL_ERROR, MODEL_V, NEWS = {}, None, None, {}
ALLOW_V2 = False   # True only on purpose: post the older model's win chances when the current one cannot run
STARTERS = {}   # overrides only: starters the desk saw confirmed, {"BOS": "Michael DiPietro"}. Everyone else comes from ESPN's
                # published starters (nhl/game/news.py); a team without one prints "Not announced" and nobody is guessed
try:   # our own pregame model v3 (nhl/game/pregame_v3.py, adopted Dec 11): 5v5 xG share, starting goalie, special teams,
       # lineup vs usual (injuries, scratches), back-to-back -> win chance. _R (v2's xG rating) stays for the stat panel.
    import pregame_v3
    _R = pregame.ratings(_T)
    _ids = {v: k for k, v in pregame.ID.items()}
    _P, _DET = pregame_v3.slate(str(pd_ts(DATE_LONG).date()), [(g[0], g[1]) for g in GAMES + ([HERO] if HERO else [])], STARTERS)
    NEWS = _DET.get("news") or {}
    print(f"pregame v3 {NEWS.get('status', 'news not run')}; "
          f"{'posted number uses it' if NEWS.get('used') else 'posted number does not use it (shadow only)'}", file=sys.stderr)
    MODEL = {k: (100 * p, _R[_ids[k[:3]]], _R[_ids[k[4:]]]) for k, p in _P.items()}   # all games or none
    MODEL_V = "v3"
except Exception as e:
    if not ALLOW_V2:   # Dec 28 2026: a backwards slate made v3 fail, v2 took over without a word and the page went out wrong
        raise SystemExit(f"Tonight card: the win-chance model could not run ({type(e).__name__}: {e}). Nothing built. Fix the cause and "
                         "rerun; set ALLOW_V2 = True in tonight.py only to post the older model's numbers on purpose.")
    print(f"WARNING: pregame v3 unavailable ({type(e).__name__}: {e}); trying v2.", file=sys.stderr)
    try:   # v2: 5v5 xG share shrunk toward last season's (the house model until Dec 11)
        _R = pregame.ratings(_T); _LR, _N = pregame.fit(_T)
        _M = {}
        for g in GAMES + ([HERO] if HERO else []):
            a, h = g[0], g[1]; ia, ih = [k for k, v in pregame.ID.items() if v == a][0], [k for k, v in pregame.ID.items() if v == h][0]
            _M[f"{a}@{h}"] = (100 * pregame.win_prob(_LR, _R, ih, ia), _R[ia], _R[ih])
        MODEL, MODEL_V = _M, "v2"
    except Exception as e2:   # never publish a stand-in number: the card says the win chance is unavailable
        MODEL_ERROR = f"{type(e2).__name__}: {e2}"
        print(f"WARNING: Fine Print pregame model unavailable ({MODEL_ERROR}). The card shows 'win chance unavailable' and "
              "Game of the Night gives every game the same half credit for closeness. Fix the error above and rerun "
              "(after a fresh checkout, rebuild nhl/game/data/xg_model.pkl with python nhl/game/xg.py).", file=sys.stderr)


def goalies():
    """Tonight's published starters, the same ones the win chance uses (None for a team that hasn't announced): goals saved above expected per game, league rank among goalies with
    10+ games this season, last 10 games. Written into the stat panel as metric "gk"."""
    B = pregame_v3._B["B"]; gg = pregame_v3.goalie_games(B["sh"]); gg = gg[gg.season == gg.season.max()]
    day = pd_ts(DATE_LONG); t = B["G"].set_index("gid").day
    gg = gg[gg.game_id.map(t) < day].sort_values("game_id"); gg["sv"] = gg.xga - gg.ga
    d = gg.groupby("goalie_id").sv.agg(["mean", "size"]); q = d[d["size"] >= 10]["mean"]; out = {}
    names = B["LU"].drop_duplicates("player_id", keep="last").set_index("player_id").name
    for k, v in _DET["games"].items():
        for t_, side in ((k[:3], "away"), (k[4:], "home")):
            g_ = v["starters"][side]
            if g_ != g_:
                if not ((NEWS.get("teams") or {}).get(t_) or {}).get("goalies_read"):   # "Not announced" only when the list was read and has no name
                    sys.exit(f"ESPN's starting goalies could not be read ({NEWS.get('status')}). Nothing built: run again in a few minutes.")
                out[t_] = None; continue
            g_ = int(g_); m = d["mean"].get(g_, float("nan")); n_ = int(d["size"].get(g_, 0))
            out[t_] = dict(name=str(names.get(g_) or ((NEWS.get("teams") or {}).get(t_) or {}).get("starter_name") or g_), sure=t_ in v["known"], v=m if n_ else 0.0, n=n_, l10=gg[gg.goalie_id == g_].sv.tail(10).mean() if n_ else 0.0,
                           rank=1 + int((q > m).sum()) if n_ >= 10 else None)
    return out, (float(q.min()), float(q.max()))


GK = {}
if MODEL_V == "v3":   # v2 has no goalies: the page then goes out without the goalie box
    GK, _LG["gk"] = goalies()
    for _k, _v in GK.items():
        if _v: _ST[_k]["gk"] = (_v["v"], _v["l10"])
MODEL_NOTE = ("<b>Win chance</b> is our model: xG share, starting goalies, special teams, last game's lineup, back-to-backs, home ice." if MODEL_V != "v2" else
              "<b>Win chance</b> is our model: 5v5 FP-xG share this season, leaning on last season's early on, plus home ice.")
_hp = lambda g: MODEL[f"{g[0]}@{g[1]}"][0] if MODEL else None
GAMES[:] = [g[:4] + (_hp(g),) + g[5:] for g in GAMES]
HERO = HERO[:4] + (_hp(HERO),) + HERO[5:] if HERO else HERO
GAMES.sort(key=_t)  # start-time order, filled left to right, row by row


def side(t, ink):
    x = teams[t]; r = f'{x["w"]}-{x["l"]}-{x["otl"]}'
    return dict(abbr=t, city=x["name"], full=N.FULL[t], ink=ink, subs=r,
                sub=f'{r} · {x["pts"]} pts · {TP.ordn(x["rank"])} {x["division"].replace("Metropolitan", "Metro")}')


def tcell(k, fmt, low, t):
    if k == "gk" and not GK[t]: return dict(v="–", rank="", l10="", cls="fl", arrow="")   # no starter published
    r = rank(k, t, low); cls, arrow = trend(k, t, low)
    return dict(v=fmt.format(_ST[t][k][0]), rank=TP.ordn(r) if r else f'{GK[t]["n"]} gm', l10=fmt.format(_ST[t][k][1]), cls=cls, arrow=arrow)


METRICS = [("gk", "Goals saved vs expected", "GOALIE", "{:+.2f}", False), ("gf", "Goals for / game", "GF/GAME", "{:.2f}", False),
           ("ga", "Goals against / game", "GA/GAME", "{:.2f}", True), ("sf", "Shots / game", "SHOTS", "{:.1f}", False),
           ("pp", "Power play %", "PP%", "{:.1f}", False), ("pk", "Penalty kill %", "PK%", "{:.1f}", False),
           ("xg", "xG share, 5-on-5", "xG SHARE", "{:.1f}", False)]


def rank(k, t, low):
    """League rank (1 = best of 32) by year-to-date value; goalies among those with 10+ games."""
    if k == "gk": return GK[t]["rank"]
    vals = sorted((v[k][0] for v in _ST.values()), reverse=not low)
    return 1 + vals.index(_ST[t][k][0])


def trend(k, t, low):
    """Last-10 vs year-to-date, in the better direction: up, down or flat (within 4% of the league range)."""
    lo, hi = _LG[k]; y, l = _ST[t][k]; d = (y - l if low else l - y) / (hi - lo)
    return ("up", "▲") if d > .04 else ("dn", "▼") if d < -.04 else ("fl", "▬")


def game(g):
    a, h, tm, tv, hp, ifs, *_ = g
    ca, ch = logo_ink.inks("nhl", a, h); key = f"{a}@{h}"; on = key in GOTN or g is HERO
    st = [(l, s, tcell(k, f, low, a), tcell(k, f, low, h)) for k, l, s, f, low in METRICS if k != "gk" or GK]
    stake = next((x for x in (ifs if isinstance(ifs, list) else [ifs]) if x and "Either result" not in x), None)
    box = GK and dict(title="STARTING GOALIES" if all(GK[t] and GK[t]["sure"] for t in (a, h)) else "EXPECTED GOALIES", sub="GOALS SAVED VS EXPECTED / GAME",
                      rows=[(GK[t]["name"], c, TP.full_cell(tcell("gk", "{:+.2f}", False, t), c)) if GK[t] else ("Not announced", c, "") for t, c in ((a, ca), (h, ch))])
    return dict(time=tm, order=_t(g), tv="" if tv == "ESPN+" else tv, gotn=on, tags=(["GAME OF THE NIGHT"] if on else []) + [BUZZ[key].upper()],
                away=side(a, ca), home=side(h, ch), fav="home" if (hp or 0) >= 50 else "away", pct=None if hp is None else max(hp, 100 - hp),
                notes=dict(away=N.callout(a, False), home=N.callout(h, True), both=[N.series(a, h)] + ([stake] if stake else [])),
                box=box, stats=[x for x in st if x[1] != "GOALIE"], short=[x for x in st if x[1] != "SHOTS" or not GK])


def render(out):
    global N
    import tonight_notes as N
    N.load(pd_ts(DATE_LONG), teams, _T)
    pts = lambda g: teams[g[0]]["pts"] + teams[g[1]]["pts"]
    slate = GAMES + ([HERO] if HERO else []); n = len(slate)
    gs = [game(g) for g in sorted(slate, key=lambda g: (g is not HERO and f"{g[0]}@{g[1]}" not in GOTN, -pts(g)))]
    out, _ = TP.render(out, "nhl", "hockey", f"TONIGHT IN THE NHL · {DATE_LABEL} · {n} GAME{'' if n == 1 else 'S'}", HEADLINE, DATE_LONG, THROUGH, STATS, gs,
                       MODEL_NOTE + " <b>Last 10</b>: ▲ better than the season, ▼ worse, ▬ about the same."
                       + (" <b>Goalie</b>: goals saved per game against our expected goals (xG), ranked among goalies with 10+ games." if GK else ""),
                       "<b>TV</b> national only, the rest on ESPN+<br>Data: NHL")
    print("wrote", out, n, "games")
    log_model()


LEDGER = ROOT / "data" / "models" / "nhl_pregame_ledger.csv"


def _release():
    """Exact model version for the ledger (v3.1, not just v3); v2 when the card fell back to it."""
    pv = globals().get("pregame_v3")
    return (pv.RELEASES if pv else {"v2": "v2"}).get(MODEL_V, "none")


def log_model():
    """Record the win chances this card shows (data/models/nhl_pregame_ledger.csv), one row per game, replacing any
    earlier rows for the date. scripts/model_watch.py grades them against results and the market the next morning."""
    import csv, datetime
    date = str(pd_ts(DATE_LONG).date())
    rows = [r for r in (csv.DictReader(open(LEDGER)) if LEDGER.exists() else []) if r["date"] != date]
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for g in GAMES + ([HERO] if HERO else []):
        k = f"{g[0]}@{g[1]}"
        rows.append(dict(date=date, game=k, model=_release(), p_home="" if g[4] is None else f"{g[4] / 100:.4f}",
                         starters=";".join(f"{t}={GK[t]['name']}" for t in (g[0], g[1]) if GK.get(t)) or "none published",
                         logged_utc=now))
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "game", "model", "p_home", "starters", "logged_utc"])
        w.writeheader(); w.writerows(sorted(rows, key=lambda r: (r["date"], r["game"])))
    log_news(date, now)


SHADOW = ROOT / "data" / "models" / "nhl_pregame_news_shadow.csv"


def log_news(date, now):
    """The news-aware number next to the posted one (pregame_v3.USE_NEWS off: shadow only), one row per game, for the
    forward comparison in docs/whitepapers/review/nhl-injuries.md. Names come from our own player file; the ESPN
    report itself is not stored in the repo."""
    import csv
    if not NEWS.get("p_home"): return
    by = NEWS.get("teams") or {}
    who = lambda t, k: "|".join(by.get(t, {}).get("names", {}).get(p, str(p)) for p in by.get(t, {}).get(k, []))
    rows = [r for r in (csv.DictReader(open(SHADOW)) if SHADOW.exists() else []) if r["date"] != date]
    for g in GAMES + ([HERO] if HERO else []):
        k = f"{g[0]}@{g[1]}"
        if k not in NEWS["p_home"]: continue
        rows.append(dict(date=date, game=k, p_posted="" if g[4] is None else f"{g[4] / 100:.4f}",
                         p_news=f"{NEWS['p_home'][k]:.4f}", used=int(bool(NEWS.get("used"))),
                         away_out=who(g[0], "out") + ("|G:" + who(g[0], "goalies_out") if by.get(g[0], {}).get("goalies_out") else ""),
                         home_out=who(g[1], "out") + ("|G:" + who(g[1], "goalies_out") if by.get(g[1], {}).get("goalies_out") else ""),
                         away_back=who(g[0], "back"), home_back=who(g[1], "back"), status=NEWS.get("status", ""), logged_utc=now))
    with open(SHADOW, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["date", "game", "p_posted", "p_news", "used", "away_out", "home_out",
                                          "away_back", "home_back", "status", "logged_utc"])
        w.writeheader(); w.writerows(sorted(rows, key=lambda r: (r["date"], r["game"])))


if __name__ == "__main__":
    render(ROOT / "out/tonight_2027-01-02.png")
