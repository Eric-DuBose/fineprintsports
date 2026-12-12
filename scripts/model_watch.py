#!/usr/bin/env python3
"""Daily model watch (Eric, Dec 12): grade the win chances we posted against results and the betting market, keep a
rolling calibration, and raise flags so problems come to Eric instead of him having to look. No model calls.

    python3 scripts/model_watch.py [--date YYYY-MM-DD]   # the slate to grade; default yesterday (ET)

Reads
  data/models/nhl_pregame_ledger.csv            what the tonight card posted (tonight.py writes it at render time)
  data/models/nhl_pregame_backtest_20262027.csv walk-forward v3 (projected goalies) for games before the ledger began
  nhl/game/data/games_*.csv                     results
  data/external/odds/nhl.csv.gz                 optional: The Odds API history (pull/odds.py; gitignored, the workflow
                                                restores it from the data-pull artifact). Benchmark only.
Writes logs/model-watch/<date>.md and prints the flag lines. Exit 0 always: flags are for people, not CI.

Market terms: The Odds API bars republishing its data as a feed or file, and this repo is public, so the report shows
only the gap between our number and the market in points, never a price or a market probability.

Flags (thresholds from the definition of done, docs/models/REFINEMENT.md):
  GAP    a posted game 8+ points away from the no-vig market
  CALIB  rolling 30-day calibration slope with a 95% interval that excludes 1 (needs 60+ games)
  WORSE  rolling 30-day log loss worse than a coin flip (0.693)
  SHARP  trailing 30-day spread of our numbers (SD of logit) more than 20% away from the market's (needs 60+ games)
"""
import argparse, glob, pathlib, sys
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/models/nhl_pregame_ledger.csv"
BACKTEST = sorted(ROOT.glob("data/models/nhl_pregame_backtest_*.csv"))
ODDS = ROOT / "data/external/odds/nhl.csv.gz"
OUT = ROOT / "logs/model-watch"
GAP_PTS, WINDOW, MIN_N, SHARP_BAND = 8.0, 30, 60, 0.20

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
    G = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(str(ROOT / "nhl/game/data/games_*.csv")))], ignore_index=True)
    G["game"] = G.away + "@" + G.home
    fin = G.state.isin(["OFF", "FINAL"]) & G.home_score.notna()
    G["hw"] = np.where(fin, (G.home_score > G.away_score).astype(float), np.nan)
    G["final"] = np.where(fin, G.away + " " + G.away_score.fillna(0).astype(int).astype(str) + ", " + G.home + " "
                          + G.home_score.fillna(0).astype(int).astype(str)
                          + np.where(G.last_period.isin(["OT", "SO"]), " (" + G.last_period.astype(str) + ")", ""), "")
    return G[["date", "game", "start_utc", "hw", "final"]]


def posted():
    """Posted numbers, with the walk-forward backtest filling dates before the ledger began."""
    L = pd.read_csv(LEDGER) if LEDGER.exists() else pd.DataFrame(columns=["date", "game", "model", "p_home", "starters"])
    L = L[pd.to_numeric(L.p_home, errors="coerce").notna()].assign(source="posted")
    B = pd.concat([pd.read_csv(f) for f in BACKTEST], ignore_index=True) if BACKTEST else pd.DataFrame(columns=["date", "game", "p_home"])
    B = B[~B.date.isin(set(L.date))].assign(model="v3", starters="projected", source="backtest")
    D = pd.concat([B, L], ignore_index=True)
    D["p_home"] = D.p_home.astype(float)
    return D[["date", "game", "model", "p_home", "starters", "source"]]


def market():
    """No-vig home win chance per game from the last snapshot before puck drop, median across books."""
    if not ODDS.exists():
        return None
    o = pd.read_csv(ODDS)
    o = o[(o.market == "h2h") & o.price.notna()]
    o = o[pd.to_datetime(o.pulled_utc, utc=True) < pd.to_datetime(o.commence_utc, utc=True)]
    if o.empty:
        return None
    o["imp"] = np.where(o.price > 0, 100 / (o.price + 100), -o.price / (-o.price + 100))
    last = o.sort_values("pulled_utc").groupby(["event_id", "book", "outcome"]).tail(1)
    w = last.pivot_table(index=["event_id", "book", "home", "away", "commence_utc"], columns="outcome", values="imp").reset_index()
    w["p"] = [r[r.home] / (r[r.home] + r[r.away]) if r.home in r and r.away in r else np.nan for _, r in w.iterrows()]
    m = w.groupby(["home", "away", "commence_utc"]).p.median().reset_index()
    m["game"] = m.away.map(NAME) + "@" + m.home.map(NAME)
    m["date"] = pd.to_datetime(m.commence_utc, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    return m.dropna(subset=["game", "p"])[["date", "game", "p"]].rename(columns={"p": "p_mkt"})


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


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--date")
    a = ap.parse_args()
    day = a.date or (datetime.now(ZoneInfo("America/New_York")) - timedelta(days=1)).strftime("%Y-%m-%d")
    D = posted().merge(results(), on=["date", "game"], how="left")
    M = market()
    if M is not None:
        D = D.merge(M, on=["date", "game"], how="left")
    else:
        D["p_mkt"] = np.nan
    flags, lines = [], [f"# NHL model watch, slate of {day}", ""]

    s = D[D.date == day]
    if s.empty:
        lines += ["No posted NHL win chances for this date.", ""]
    else:
        lines += ["| Game | Ours (home) | Gap to market | Result |", "|---|---|---|---|"]
        for r in s.itertuples():
            gap = "" if pd.isna(r.p_mkt) else f"{100 * (r.p_home - r.p_mkt):+.1f} pts"
            lines.append(f"| {r.game} | {100 * r.p_home:.1f}% ({r.model}, {r.starters}{", backtest" if r.source == "backtest" else ""}) | {gap or 'no line'} | {r.final or 'not final'} |")
            if not pd.isna(r.p_mkt) and abs(r.p_home - r.p_mkt) * 100 >= GAP_PTS:
                flags.append(f"GAP {day} {r.game}: our home win chance is {100 * abs(r.p_home - r.p_mkt):.1f} points "
                             f"{'above' if r.p_home > r.p_mkt else 'below'} the no-vig market")
        g = s.dropna(subset=["hw"])
        if len(g):
            y, p = g.hw.values, g.p_home.values
            ll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
            fav = int(((p >= .5) == (y == 1)).sum())
            lines += ["", f"Slate: favorites {fav}-{len(g) - fav}, log loss {ll:.3f} (coin flip 0.693). One slate is noise; the rolling numbers below are what count."]
        lines.append("")

    end = pd.Timestamp(day); start = end - pd.Timedelta(days=WINDOW - 1)
    R = D[(pd.to_datetime(D.date) >= start) & (pd.to_datetime(D.date) <= end)].dropna(subset=["hw"])
    if len(R):
        y, p = R.hw.values, R.p_home.values
        ll = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)); br = np.mean((p - y) ** 2)
        lines += [f"## Last {WINDOW} days ({len(R)} games, {int((R.source == 'posted').sum())} posted, the rest walk-forward backtest)", "",
                  f"- Log loss {ll:.4f}, Brier {br:.4f} (coin flip 0.6931 / 0.2500)."]
        if ll > 0.6931:
            flags.append(f"WORSE: last {WINDOW} days log loss {ll:.4f} is worse than a coin flip")
        if len(R) >= MIN_N:
            sl, ic = cal_slope(p, y); lo, hi = slope_ci(p, y)
            lines.append(f"- Calibration slope {sl:.2f} [{lo:.2f}, {hi:.2f}], intercept {ic:+.2f} (1 and 0 are perfect; slope under 1 means too confident).")
            if not lo <= 1 <= hi:
                flags.append(f"CALIB: last {WINDOW} days calibration slope {sl:.2f} [{lo:.2f}, {hi:.2f}] excludes 1 "
                             f"({'too confident' if hi < 1 else 'not confident enough'})")
            fav = np.maximum(p, 1 - p); fw = np.where(p >= .5, y, 1 - y)
            for lo_, hi_ in ((.5, .6), (.6, .7), (.7, 1.01)):
                k = (fav >= lo_) & (fav < hi_)
                if k.sum():
                    lines.append(f"- Favorites at {100 * lo_:.0f}-{min(100, 100 * hi_):.0f}%: predicted {100 * fav[k].mean():.1f}%, won {100 * fw[k].mean():.1f}% (n={k.sum()})")
        Rm = R.dropna(subset=["p_mkt"])
        if len(Rm) >= MIN_N:
            so, sm = logit(Rm.p_home.values).std(), logit(Rm.p_mkt.values).std()
            lines.append(f"- Spread of our numbers vs the market (SD of logit): ratio {so / sm:.2f} on {len(Rm)} games.")
            if abs(so / sm - 1) > SHARP_BAND:
                flags.append(f"SHARP: our numbers are {'more' if so > sm else 'less'} spread out than the market's (ratio {so / sm:.2f}, last {WINDOW} days)")
        elif M is None:
            lines.append("- No market history here (needs the ODDS_API_KEY secret and the data-pull artifact): market checks skipped.")
        else:
            lines.append(f"- Market comparison starts at {MIN_N} games with lines ({len(Rm)} so far).")
        lines.append("")

    lines += ["## Flags", ""] + ([f"- {f}" for f in flags] or ["- None."])
    lines += ["", "Flags call in the Model Reviewer (.claude/agents/model-reviewer.md). Betting lines are a benchmark only."]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{day}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"MODEL WATCH {day}: " + ("; ".join(flags) if flags else "no flags"))


if __name__ == "__main__":
    main()
