"""The Eric Equation vs. The Math: Eric's own winner-and-score picks for every NFL game, graded next to the house model.

Eric's picks live in data/eric_picks_<season>.csv (append only, entered from his chat message, one row per game).
They are compared with the model's frozen picks in data/pick_ledger_<season>.csv and never change them.
A pick counts only if its entered_utc time is before the game's kickoff (kick_et on gameday, Eastern time).

    python nfl/eric_picks.py --games nfl/raw/games.csv     # print the scoreboard
"""
import argparse, pathlib
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
PICKS = ROOT / "data/eric_picks_{season}.csv"
LEDGER = ROOT / "data/pick_ledger_{season}.csv"


def load(season):
    p = pathlib.Path(str(PICKS).format(season=season))
    return pd.read_csv(p) if p.exists() else pd.DataFrame(columns=["season", "week", "game_id", "away", "home", "away_score", "home_score", "gameday", "kick_et", "entered_utc"])


def locked(P):
    """Rows entered before kickoff. Kickoff is read as Eastern time and compared in UTC."""
    if P.empty: return P
    kick = pd.to_datetime(P.gameday + " " + P.kick_et).dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    return P[pd.to_datetime(P.entered_utc, utc=True) < kick]


def grade(P, G, ledger=None):
    """Join Eric's picks to finals and to the model's frozen winner pick. Columns: eric_pick (team), eric_su (1/0, NaN on a tie
    or unplayed), eric_miss (points the two scores missed by, summed), model_pick, model_su. Played games only get results."""
    P = locked(P)
    res = G.set_index("game_id")[["home_score", "away_score"]].rename(columns={"home_score": "fh", "away_score": "fa"})
    X = P.join(res, on="game_id")
    X["eric_pick"] = X.apply(lambda r: r.home if r.home_score > r.away_score else (r.away if r.away_score > r.home_score else ""), axis=1)
    played = X.fh.notna() & X.fa.notna() & (X.fh != X.fa)
    final_w = X.apply(lambda r: r.home if r.fh > r.fa else r.away, axis=1) if len(X) else X.get("home")
    X["eric_su"] = (X.eric_pick == final_w).astype(float).where(played)
    X["eric_miss"] = ((X.home_score - X.fh).abs() + (X.away_score - X.fa).abs()).where(X.fh.notna() & X.fa.notna())
    if ledger is not None and not ledger.empty:
        X = X.join(ledger.set_index("game_id")[["pick"]].rename(columns={"pick": "model_pick"}), on="game_id")
        X["model_su"] = (X.model_pick == final_w).astype(float).where(played & X.model_pick.notna())
    else:
        X["model_pick"], X["model_su"] = None, float("nan")
    return X


def scoreboard(X):
    """Math vs Equation on the same games only (games with a graded Eric pick and a model pick). Returns W-L strings and
    the average points missed by Eric's score picks."""
    s = X[X.eric_su.notna() & X.model_su.notna()]
    def wl(c): w = int(s[c].sum()); return f"{w}-{len(s) - w}"
    return {"games": len(s), "math": wl("model_su"), "eric": wl("eric_su"),
            "eric_miss": round(float(s.eric_miss.mean()), 1) if len(s) else None}


def model_score_pick(game_id, season=2026):
    """The model's posted score pick for a game, [winner, winner_pts, loser, loser_pts], read from the earliest saved Wednesday
    preview JSON that carries it (graphics/nfl/weekly/nfl_schedule_*.json, key score_picks). None if there is none."""
    import json
    for f in sorted((ROOT.parent / "graphics/nfl/weekly").glob("nfl_schedule_*.json")):
        sp = json.loads(f.read_text()).get("score_picks") or {}
        if game_id in sp: return sp[game_id]
    return None


def board_for(G, season=2026, week=None):
    """Season scoreboard with the model's frozen picks, including a live-posted week the ledger has not locked yet.
    With week=N, also returns that week alone under "week" (None when no graded games that week)."""
    import pick_record as PR
    L = PR.ledger(season)
    add = PR.lock_posted(season, dry=True)
    if add: L = pd.concat([L, *add.values()], ignore_index=True)
    X = grade(load(season), G, L)
    b = scoreboard(X)
    if week is not None:
        w = scoreboard(X[X.week == week]); b["week"] = w if w["games"] else None
    return b


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--games", default=str(ROOT / "raw/games.csv")); ap.add_argument("--season", type=int, default=2026)
    a = ap.parse_args()
    G = pd.read_csv(a.games, low_memory=False)
    L = pd.read_csv(str(LEDGER).format(season=a.season)) if pathlib.Path(str(LEDGER).format(season=a.season)).exists() else None
    X = grade(load(a.season), G, L)
    print(scoreboard(X) if len(X) else "no picks yet", f"({len(load(a.season)) - len(locked(load(a.season)))} picks entered after kickoff, not counted)")


if __name__ == "__main__":
    main()
