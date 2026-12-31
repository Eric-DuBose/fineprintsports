#!/usr/bin/env python3
"""Daily model watch (Eric, Dec 12; all three sports and posted numbers only, Dec 24): grade the win chances we posted against
results and the betting market, and raise flags so problems come to Eric instead of him having to look. No model calls.

    python3 scripts/model_watch.py [--date YYYY-MM-DD]   # the slate to grade; default yesterday (ET)

Reads
  data/models/nhl_pregame_ledger.csv            NHL: what the Tonight card posted (tonight.py writes it at render time)
  data/models/nhl_pregame_pre_ledger.csv        NHL: Dec 8 to 10, read off the posted graphics
  nba/data/availability_shadow.csv              NBA: what the Tonight card posted (column "posted" names the version)
  nfl/data/pick_ledger_*.csv                    NFL: the frozen Wednesday picks (rows marked "posted")
  results                                       nhl/game/data/games_*.csv, nba/data/games.csv, the nflverse schedule
  data/external/odds/<sport>.csv.gz             optional: The Odds API history (pull/odds.py; gitignored, the workflow
                                                restores it from the data-pull artifact). Benchmark only.
Writes logs/model-watch/<date>.md and prints the flag lines. Exit 0 always: flags are for people, not CI.

Only posted numbers count toward the rolling numbers and flags. The NHL walk-forward backtest prints on its own line as
context: mixing the two hid the Dec 11 to 22 slump (90 posted games averaged with 132 backtest games).

Market terms: The Odds API bars republishing its data as a feed or file, and this repo is public, so the report shows
only the gap between our number and the market in points, never a price or a market probability.

Flags (thresholds from the definition of done, docs/models/REFINEMENT.md), each sport on its own:
  GAP    a posted game 8+ points away from the no-vig market; 15+ for the NFL, where 38% of 2019-26 games are 8+ apart
         and 15 is the 90th percentile (Eric, Dec 28), and for the NBA, where 37% of Dec 8 to 29 games are 8+ apart
         and the 90th percentile is 14.5 (Eric, Dec 30)
  CALIB  rolling 30-day calibration slope with a 95% interval that excludes 1 (needs 60+ posted games)
  WORSE  rolling 30-day log loss worse than a coin flip (0.693; needs 60+ posted games)
  SHARP  trailing 30-day spread of our numbers (SD of logit) more than 20% away from the market's (needs 60+ games)
"""
import argparse, glob, math, pathlib, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/models/nhl_pregame_ledger.csv"
PRE_LEDGER = ROOT / "data/models/nhl_pregame_pre_ledger.csv"
BACKTEST = sorted(ROOT.glob("data/models/nhl_pregame_backtest_*.csv"))
NBA_LOG = ROOT / "nba/data/availability_shadow.csv"
NFL_GAMES = ROOT / "nfl/raw/games.csv"
NFL_URL = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
ODDS_DIR = ROOT / "data/external/odds"
OUT = ROOT / "logs/model-watch"
GAP_PTS = {"nhl": 8.0, "nba": 15.0, "nfl": 15.0}
WINDOW, MIN_N, SHARP_BAND = 30, 60, 0.20
COLS = ["date", "game", "model", "p_home", "starters"]
NBA_FIX = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}   # ESPN abbreviations to ours

NAME = {"Anaheim Ducks": "ANA", "Boston Bruins": "BOS", "Buffalo Sabres": "BUF", "Calgary Flames": "CGY",
        "Carolina Hurricanes": "CAR", "Chicago Blackhawks": "CHI", "Colorado Avalanche": "COL",
        "Columbus Blue Jackets": "CBJ", "Dallas Stars": "DAL", "Detroit Red Wings": "DET", "Edmonton Oilers": "EDM",
        "Florida Panthers": "FLA", "Los Angeles Kings": "LAK", "Minnesota Wild": "MIN", "Montréal Canadiens": "MTL",
        "Montreal Canadiens": "MTL", "Nashville Predators": "NSH", "New Jersey Devils": "NJD",
        "New York Islanders": "NYI", "New York Rangers": "NYR", "Ottawa Senators": "OTT", "Philadelphia Flyers": "PHI",
        "Pittsburgh Penguins": "PIT", "San Jose Sharks": "SJS", "Seattle Kraken": "SEA", "St Louis Blues": "STL",
        "St. Louis Blues": "STL", "Tampa Bay Lightning": "TBL", "Toronto Maple Leafs": "TOR", "Utah Mammoth": "UTA",
        "Utah Hockey Club": "UTA", "Vancouver Canucks": "VAN", "Vegas Golden Knights": "VGK",
        "Washington Capitals": "WSH", "Winnipeg Jets": "WPG"}


def results():
    """NHL results. scripts/model_lookup.py uses this too."""
    G = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(ROOT / "nhl/game/data/games_*.csv")))], ignore_index=True)
    G["game"] = G.away + "@" + G.home
    fin = G.state.isin(["OFF", "FINAL"]) & G.home_score.notna()
    G["hw"] = np.where(fin, (G.home_score > G.away_score).astype(float), np.nan)
    G["final"] = np.where(fin, G.away + " " + G.away_score.fillna(0).astype(int).astype(str) + ", " + G.home + " "
                          + G.home_score.fillna(0).astype(int).astype(str)
                          + np.where(G.last_period.isin(["OT", "SO"]), " (" + G.last_period.astype(str) + ")", ""), "")
    return G[["date", "game", "start_utc", "hw", "final"]]


def results_nba():
    G = pd.read_csv(ROOT / "nba/data/games.csv").drop_duplicates("game_id", keep="last")   # finished games only
    G["date"] = pd.to_datetime(G.date, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")   # start times are UTC
    G["away"], G["home"] = G.away.replace(NBA_FIX), G.home.replace(NBA_FIX)
    return _finals(G)


def results_nfl():
    G = pd.read_csv(NFL_GAMES if NFL_GAMES.exists() else NFL_URL)
    G = G[G.season >= 2026].rename(columns={"gameday": "date", "home_team": "home", "away_team": "away"})
    return _finals(G).assign(game_id=G.game_id)


def _finals(G):
    """date, game, hw (1 home win, 0 road win, NaN not final or a tie) and the final score as text."""
    fin = G.home_score.notna() & G.away_score.notna()
    hs, as_ = G.home_score.fillna(0).astype(int), G.away_score.fillna(0).astype(int)
    return pd.DataFrame({"date": G.date, "game": G.away + "@" + G.home,
                         "hw": np.where(fin & (hs != as_), (hs > as_).astype(float), np.nan),
                         "final": np.where(fin, G.away + " " + as_.astype(str) + ", " + G.home + " " + hs.astype(str), "")})


def posted_nhl():
    L = pd.read_csv(LEDGER) if LEDGER.exists() else pd.DataFrame(columns=COLS)
    L = L[pd.to_numeric(L.p_home, errors="coerce").notna()]
    if PRE_LEDGER.exists():
        P = pd.read_csv(PRE_LEDGER); p = P.winner_pct / 100
        P["p_home"] = np.where(P.game.str.split("@").str[1] == P.winner, p, 1 - p)
        L = pd.concat([P[~P.date.isin(set(L.date))].assign(starters="projected"), L], ignore_index=True)
    return L[COLS].astype({"p_home": float})


def posted_nba():
    S = pd.read_csv(NBA_LOG)
    p = pd.to_numeric(pd.Series(np.where(S.posted == "v3", S.p_v3, S.p_v2)), errors="coerce")
    D = pd.DataFrame({"date": S.date, "game": S.away.replace(NBA_FIX) + "@" + S.home.replace(NBA_FIX), "model": S.posted,
                      "p_home": p, "starters": ""})
    return D[D.p_home.notna()]


def posted_nfl(R):
    """Posted Wednesday picks with a win chance, dated by kickoff day (R: results_nfl())."""
    L = pd.concat([pd.read_csv(f) for f in sorted(ROOT.glob("nfl/data/pick_ledger_*.csv"))], ignore_index=True)
    L = L[(L.source == "posted") & L.win_pct.notna()]
    p = L.win_pct / 100
    D = L.assign(game=L.away + "@" + L.home, p_home=np.where(L.pick == L.home, p, 1 - p), starters="", model="week " + L.week.astype(str))
    return D.merge(R[["game_id", "date"]], on="game_id", how="inner")[COLS]


def backtest_nhl(before):
    """Walk-forward v3 on games before the posted record began: context only, never in a flag."""
    if not BACKTEST: return pd.DataFrame(columns=["date", "game", "p_home"])
    B = pd.concat([pd.read_csv(f) for f in BACKTEST], ignore_index=True)
    return B[B.date < before][["date", "game", "p_home"]]


def team_names(sport):
    """Full team name, as The Odds API writes it, to our abbreviation."""
    if sport == "nhl": return NAME
    if sport == "nba":
        G = pd.read_csv(ROOT / "nba/data/games.csv", usecols=["home", "home_name"]).drop_duplicates()
        return {**dict(zip(G.home_name, G.home.replace(NBA_FIX))), "Los Angeles Clippers": "LAC", "LA Clippers": "LAC"}
    T = pd.read_csv(ROOT / "nfl/ref/teams.csv")
    T = T[T.season == T.season.max()]
    return dict(zip(T.full, T.team))


def market(sport="nhl"):
    """No-vig home win chance per game from the last snapshot before the start, median across books."""
    f = ODDS_DIR / f"{sport}.csv.gz"
    if not f.exists():
        return None
    o = pd.read_csv(f)
    o = o[(o.market == "h2h") & o.price.notna()]
    o = o[pd.to_datetime(o.pulled_utc, utc=True) < pd.to_datetime(o.commence_utc, utc=True)]
    if o.empty:
        return None
    o["imp"] = np.where(o.price > 0, 100 / (o.price + 100), -o.price / (-o.price + 100))
    last = o.sort_values("pulled_utc").groupby(["event_id", "book", "outcome"]).tail(1)
    w = last.pivot_table(index=["event_id", "book", "home", "away", "commence_utc"], columns="outcome", values="imp").reset_index()
    w["p"] = [r[r.home] / (r[r.home] + r[r.away]) if r.home in r and r.away in r else np.nan for _, r in w.iterrows()]
    m = w.groupby(["home", "away", "commence_utc"]).p.median().reset_index()
    N = team_names(sport)
    for t in sorted((set(m.home) | set(m.away)) - set(N)): print(f"::warning::{sport} odds: unknown team name {t!r}, its games have no market check")
    m["game"] = m.away.map(N) + "@" + m.home.map(N)
    m["date"] = pd.to_datetime(m.commence_utc, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    return m.dropna(subset=["game", "p"]).drop_duplicates(["date", "game"], keep="last")[["date", "game", "p"]].rename(columns={"p": "p_mkt"})


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def cal_slope(p, y):
    """Calibration slope and intercept: logistic regression of the result on logit(p), Newton steps."""
    X = np.c_[np.ones(len(p)), logit(p)]; b = np.array([0.0, 1.0])
    for _ in range(50):
        q = 1 / (1 + np.exp(-X @ b)); W = q * (1 - q)
        step = np.linalg.solve(X.T @ (X * W[:, None]) + 1e-9 * np.eye(2), X.T @ (y - q)); b += step
        if np.abs(step).max() < 1e-8: break
    return b[1], b[0]


def slope_ci(p, y, n=500, seed=1):
    rng = np.random.default_rng(seed); s = []
    for _ in range(n):
        i = rng.integers(0, len(p), len(p)); s.append(cal_slope(p[i], y[i])[0])
    return np.percentile(s, [2.5, 97.5])


def log_loss(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def favorites(p, y):
    """Favorites that won, how many our own numbers expected, and the chance of a gap this big or bigger (either way) if
    the numbers were right (normal approximation with a half-game correction)."""
    f, w = np.maximum(p, 1 - p), np.where(p >= .5, y, 1 - y)
    won, exp, sd = int(w.sum()), f.sum(), math.sqrt((f * (1 - f)).sum())
    z = max(abs(won - exp) - .5, 0) / sd if sd else 0
    return won, exp, math.erfc(z / math.sqrt(2))


def grade(sport, D, M, day, backtest=None):
    """One sport's section and flags. D: every posted number with its result (date, game, model, p_home, starters, hw, final)."""
    S = sport.upper()
    D = D.merge(M, on=["date", "game"], how="left") if M is not None else D.assign(p_mkt=np.nan)
    D = D[D.date <= day]
    flags, lines = [], [f"## {S}", ""]

    s = D[D.date == day]
    if s.empty:
        lines += [f"No posted {S} win chances for this date.", ""]
    else:
        lines += ["| Game | Ours (home) | Gap to market | Result |", "|---|---|---|---|"]
        for r in s.itertuples():
            gap = "no line" if pd.isna(r.p_mkt) else f"{100 * (r.p_home - r.p_mkt):+.1f} pts"
            tag = ", ".join(str(t) for t in (r.model, r.starters) if isinstance(t, str) and t)
            lines.append(f"| {r.game} | {100 * r.p_home:.1f}% ({tag}) | {gap} | {r.final or 'not final'} |")
            if not pd.isna(r.p_mkt) and abs(r.p_home - r.p_mkt) * 100 >= GAP_PTS[sport]:
                flags.append(f"GAP {day} {S} {r.game}: our home win chance is {100 * abs(r.p_home - r.p_mkt):.1f} points "
                             f"{'above' if r.p_home > r.p_mkt else 'below'} the no-vig market")
        g = s.dropna(subset=["hw"])
        if len(g):
            y, p = g.hw.values, g.p_home.values
            fav = int(((p >= .5) == (y == 1)).sum())
            lines += ["", f"Slate: favorites {fav}-{len(g) - fav}, log loss {log_loss(p, y).mean():.3f} (coin flip 0.693). "
                          "One slate is noise; the rolling numbers below are what count."]
        missing = s[s.hw.isna() & (s.final == "")]
        if len(missing): lines += ["", f"No result on file for {len(missing)} of {len(s)} games."]
        lines.append("")

    start = (pd.Timestamp(day) - pd.Timedelta(days=WINDOW - 1)).strftime("%Y-%m-%d")
    R = D[D.date >= start].dropna(subset=["hw"])
    lines += [f"### Last {WINDOW} days: {len(R)} posted games", ""]
    if len(R):
        y, p = R.hw.values, R.p_home.values
        ll = log_loss(p, y).mean()
        lines.append(f"- Log loss {ll:.4f}, Brier {np.mean((p - y) ** 2):.4f} (coin flip 0.6931 / 0.2500).")
        won, exp, pr = favorites(p, y)
        lines.append(f"- Favorites won {won} of {len(R)} ({100 * won / len(R):.0f}%); our numbers expected {exp:.1f} ({100 * exp / len(R):.0f}%). "
                     f"A gap this big happens about {100 * pr:.0f}% of the time when the numbers are right.")
        if len(R) >= MIN_N:
            if ll > 0.6931:
                flags.append(f"WORSE: {S} last {WINDOW} days log loss {ll:.4f} on {len(R)} posted games is worse than a coin flip "
                             f"(favorites won {won}, expected {exp:.1f})")
            sl, ic = cal_slope(p, y); lo, hi = slope_ci(p, y)
            lines.append(f"- Calibration slope {sl:.2f} [{lo:.2f}, {hi:.2f}], intercept {ic:+.2f} (1 and 0 are perfect; slope under 1 means too confident).")
            if not lo <= 1 <= hi:
                flags.append(f"CALIB: {S} last {WINDOW} days calibration slope {sl:.2f} [{lo:.2f}, {hi:.2f}] excludes 1 "
                             f"({'too confident' if hi < 1 else 'not confident enough'})")
            fav = np.maximum(p, 1 - p); fw = np.where(p >= .5, y, 1 - y)
            for lo_, hi_ in ((.5, .6), (.6, .7), (.7, 1.01)):
                k = (fav >= lo_) & (fav < hi_)
                if k.sum():
                    lines.append(f"- Favorites at {100 * lo_:.0f}-{min(100, 100 * hi_):.0f}%: predicted {100 * fav[k].mean():.1f}%, won {100 * fw[k].mean():.1f}% (n={k.sum()})")
        else:
            lines.append(f"- Flags start at {MIN_N} posted games.")
    if M is None:
        lines.append("- No market history here (needs the ODDS_API_KEY secret and the data-pull artifact): market checks skipped.")
    else:
        Rm = R.dropna(subset=["p_mkt"])
        if len(Rm) >= MIN_N:
            d = log_loss(Rm.p_home.values, Rm.hw.values) - log_loss(Rm.p_mkt.values, Rm.hw.values)
            se = d.std(ddof=1) / math.sqrt(len(d))
            lines.append(f"- Against the market on {len(Rm)} games: our log loss is {abs(d.mean()):.4f} {'worse' if d.mean() > 0 else 'better'} "
                         f"(95% interval for ours minus the market's {d.mean() - 1.96 * se:+.4f} to {d.mean() + 1.96 * se:+.4f}).")
            so, sm = logit(Rm.p_home.values).std(), logit(Rm.p_mkt.values).std()
            lines.append(f"- Spread of our numbers vs the market (SD of logit): ratio {so / sm:.2f} on {len(Rm)} games.")
            if abs(so / sm - 1) > SHARP_BAND:
                flags.append(f"SHARP: {S} numbers are {'more' if so > sm else 'less'} spread out than the market's (ratio {so / sm:.2f}, last {WINDOW} days)")
        else:
            lines.append(f"- Market comparison starts at {MIN_N} games with lines ({len(Rm)} so far).")
    A = D.dropna(subset=["hw"])
    if len(A) > len(R):
        lines.append(f"- All posted games since {A.date.min()}: {len(A)}, log loss {log_loss(A.p_home.values, A.hw.values).mean():.4f}.")
    if backtest is not None:
        B = backtest.dropna(subset=["hw"])
        if len(B):
            lines.append(f"- Context, not posted: walk-forward backtest {B.date.min()} to {B.date.max()}, {len(B)} games, "
                         f"log loss {log_loss(B.p_home.values.astype(float), B.hw.values).mean():.4f}.")
    return lines + [""], flags


def load(sport):
    """(posted numbers joined to results, backtest or None)."""
    if sport == "nhl":
        R, P = results(), posted_nhl()
        B = backtest_nhl(P.date.min()) if len(P) else backtest_nhl("9999")
        return P.merge(R, on=["date", "game"], how="left").fillna({"final": ""}), B.merge(R, on=["date", "game"], how="left")
    if sport == "nba":
        return posted_nba().merge(results_nba(), on=["date", "game"], how="left").fillna({"final": ""}), None
    R = results_nfl()
    return posted_nfl(R).merge(R.drop(columns="game_id"), on=["date", "game"], how="left").fillna({"final": ""}), None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--date")
    a = ap.parse_args()
    day = a.date or (datetime.now(ZoneInfo("America/New_York")) - timedelta(days=1)).strftime("%Y-%m-%d")
    lines, flags = [f"# Model watch, slate of {day}", ""], []
    for sport in ("nhl", "nba", "nfl"):
        try:
            D, B = load(sport)
            l, f = grade(sport, D, market(sport), day, B)
        except Exception as e:  # noqa: BLE001  one sport's bad file never hides the others, and is itself a flag
            l, f = [f"## {sport.upper()}", "", f"Not graded: {type(e).__name__}: {str(e)[:200]}", ""], [f"BROKEN: {sport.upper()} was not graded today ({type(e).__name__}: {str(e)[:120]})"]
        lines += l; flags += f
    lines += ["## Flags", ""] + ([f"- {f}" for f in flags] or ["- None."])
    lines += ["", "Flags call in the Model Reviewer (.claude/agents/model-reviewer.md). Betting lines are a benchmark only."]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{day}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"MODEL WATCH {day}: " + ("; ".join(flags) if flags else "no flags"))


if __name__ == "__main__":
    main()
