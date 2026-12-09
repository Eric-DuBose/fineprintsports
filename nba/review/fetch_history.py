"""Fetch and flatten prior NBA seasons for out-of-sample tests (review only; nothing here feeds a post).

  python -I nba/review/fetch_history.py                    # everything (games and play-by-play need a parquet engine)
  python -I nba/review/fetch_history.py --player-box-only  # player box scores only, from CSV

Source: sportsdataverse-data GitHub releases (hoopR project), which republish ESPN's public box scores and
play-by-play: https://github.com/sportsdataverse/sportsdataverse-data/releases (tags espn_nba_team_boxscores,
espn_nba_pbp, espn_nba_player_boxscores). Season labels are the year the season ends (2026 = 2025-26).
Downloads go to /tmp/nba-review/ext/, flattened CSVs to /tmp/nba-review/hist/. Run with -I: the downloads are
third-party files and this script imports nothing from the repo.
"""
import pathlib, subprocess
import pandas as pd

EXT, OUT = pathlib.Path("/tmp/nba-review/ext"), pathlib.Path("/tmp/nba-review/hist")
BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
SEASONS = [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]
PBP_SEASONS = [2026]
PLAYER_SEASONS = [2023, 2024, 2025, 2026]   # player box scores (injury test, upgrades_check.py), from the CSV assets
TEAMS30 = {"ATL", "BKN", "BOS", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GS", "HOU", "IND", "LAC", "LAL", "MEM", "MIA",
           "MIL", "MIN", "NO", "NY", "OKC", "ORL", "PHI", "PHX", "POR", "SA", "SAC", "TOR", "UTAH", "WSH"}


def get(tag, name):
    f = EXT / name
    if not f.exists() or f.stat().st_size < 1000:
        EXT.mkdir(parents=True, exist_ok=True)
        subprocess.run(["curl", "-sSL", "--fail", "-o", str(f), f"{BASE}/{tag}/{name}"], check=True)
    return f


def games(season):
    t = pd.read_parquet(get("espn_nba_team_boxscores", f"team_box_{season}.parquet"))
    t = t[(t.season_type == 2) & t.team_abbreviation.isin(TEAMS30) & t.opponent_team_abbreviation.isin(TEAMS30)]
    keep = {"team_abbreviation": "team", "team_score": "pts", "field_goals_made": "fgm", "field_goals_attempted": "fga",
            "three_point_field_goals_made": "tpm", "three_point_field_goals_attempted": "tpa", "free_throws_made": "ftm",
            "free_throws_attempted": "fta", "offensive_rebounds": "orb", "defensive_rebounds": "drb", "total_turnovers": "tov"}
    h = t[t.team_home_away == "home"][["game_id", "game_date"] + list(keep)].rename(columns=keep)
    a = t[t.team_home_away == "away"][["game_id"] + list(keep)].rename(columns=keep)
    g = h.merge(a, on="game_id", suffixes=("_h", "_a"))
    g = g.rename(columns={"team_h": "home", "team_a": "away", "pts_h": "home_score", "pts_a": "away_score", "game_date": "date"})
    g["date"] = pd.to_datetime(g.date).dt.date.astype(str)
    g = g[g.home_score != g.away_score].drop_duplicates("game_id").sort_values(["date", "game_id"])
    g["season"] = season
    return g


def pbp(season):
    p = pd.read_parquet(get("espn_nba_pbp", f"play_by_play_{season}.parquet"))
    p = p[p.season_type == 2].copy()
    tid = {}
    for r in p.drop_duplicates("game_id").itertuples():
        tid[(r.game_id, r.home_team_id)] = r.home_team_abbrev; tid[(r.game_id, r.away_team_id)] = r.away_team_abbrev
    p["team"] = [tid.get((g, int(t)) if t == t else None, "") for g, t in zip(p.game_id, p.team_id)]
    idc = lambda s: s.map(lambda v: "" if v != v else str(int(v)))
    out = pd.DataFrame({"game_id": p.game_id.astype(str), "seq": p.sequence_number, "period": p.period_number,
                        "clock": p.clock_display_value, "team": p.team, "type": p.type_text, "text": p.text,
                        "home_score": p.home_score, "away_score": p.away_score, "scoring": p.scoring_play,
                        "value": p.score_value, "shooting": p.shooting_play, "pts_att": p.points_attempted,
                        "p1": idc(p.athlete_id_1), "p2": idc(p.athlete_id_2), "x": p.coordinate_x_raw,
                        "y": p.coordinate_y_raw, "wallclock": p.wallclock, "date": pd.to_datetime(p.game_date).dt.date.astype(str),
                        "home": p.home_team_abbrev, "away": p.away_team_abbrev, "home_spread": p.home_team_spread,
                        "spread_ok": p.game_spread_available})
    out = out[out.home.isin(TEAMS30) & out.away.isin(TEAMS30)]
    # file order as ESPN gives it (game_play_number), the same order nba/parse.py keeps
    return out


def player_box(season):
    """Read from the release's CSV asset, so no parquet engine is needed."""
    b = pd.read_csv(get("espn_nba_player_boxscores", f"player_box_{season}.csv"), low_memory=False)
    b = b[(b.season_type == 2) & b.team_abbreviation.isin(TEAMS30)]
    return pd.DataFrame({"game_id": b.game_id.astype(str), "team": b.team_abbreviation,
                         "player_id": b.athlete_id.map(lambda v: "" if v != v else str(int(v))),
                         "name": b.athlete_display_name, "starter": b.starter, "dnp": b.did_not_play.fillna(False),
                         "MIN": b.minutes, "PTS": b.points, "FGM": b.field_goals_made, "FGA": b.field_goals_attempted,
                         "FTM": b.free_throws_made, "FTA": b.free_throws_attempted, "OREB": b.offensive_rebounds,
                         "DREB": b.defensive_rebounds, "AST": b.assists, "STL": b.steals, "BLK": b.blocks,
                         "TO": b.turnovers, "PF": b.fouls})


if __name__ == "__main__":
    import sys
    OUT.mkdir(parents=True, exist_ok=True)
    if "--player-box-only" not in sys.argv:          # games and play-by-play come as parquet (needs a parquet engine)
        for s in SEASONS:
            g = games(s); g.to_csv(OUT / f"games_{s}.csv", index=False); print(s, len(g), "games")
        for s in PBP_SEASONS:
            p = pbp(s); p.to_csv(OUT / f"plays_{s}.csv.gz", index=False, compression="gzip"); print(s, len(p), "plays", p.game_id.nunique(), "games")
    for s in PLAYER_SEASONS:
        b = player_box(s); b.to_csv(OUT / f"player_box_{s}.csv", index=False); print(s, len(b), "player rows")
