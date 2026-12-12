"""Fetch prior seasons' play-by-play (CSV assets) and keep only what the lineup and injury review needs.

  python -I nba/review/fetch_pbp_history.py 2018 2019 ...    # seasons by end year (2018 = 2017-18)

Source: sportsdataverse-data GitHub releases (hoopR project, tag espn_nba_pbp), which republish ESPN's public
play-by-play: https://github.com/sportsdataverse/sportsdataverse-data/releases. Each season's CSV is about 500 MB; it is
streamed through curl and reduced on the fly to regular-season rows and about 25 columns, written to
/tmp/nba-review/hist/pbp_min_<season>.csv.gz. Nothing is written into the repo. Run with -I: the download is a
third-party file and this script imports nothing from the repo. Player box scores for the same seasons come from
the same release's CSV assets, with three-pointers, plus-minus and the DNP reason, as
/tmp/nba-review/hist/player_box_full_<season>.csv.
"""
import pathlib, subprocess, sys
import pandas as pd

OUT = pathlib.Path("/tmp/nba-review/hist")
BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
TEAMS30 = {"ATL", "BKN", "BOS", "CHA", "CHI", "CLE", "DAL", "DEN", "DET", "GS", "HOU", "IND", "LAC", "LAL", "MEM", "MIA",
           "MIL", "MIN", "NO", "NY", "OKC", "ORL", "PHI", "PHX", "POR", "SA", "SAC", "TOR", "UTAH", "WSH"}
KEEP = ["game_id", "season_type", "game_play_number", "period_number", "clock_display_value", "type_text", "team_id",
        "athlete_id_1", "athlete_id_2", "athlete_id_3", "home_team_id", "away_team_id", "home_team_abbrev",
        "away_team_abbrev", "home_score", "away_score", "scoring_play", "score_value", "game_date", "home_team_spread",
        "game_spread", "home_favorite", "game_spread_available", "sub_in_player_id", "sub_out_player_id",
        "end_game_seconds_remaining", "start_game_seconds_remaining"]


def pbp(season):
    out = OUT / f"pbp_min_{season}.csv.gz"
    if out.exists():
        return out
    url = f"{BASE}/espn_nba_pbp/play_by_play_{season}.csv"
    proc = subprocess.Popen(["curl", "-sSL", "--fail", url], stdout=subprocess.PIPE)
    parts = []
    head = pd.read_csv(proc.stdout, nrows=0).columns  # noqa: F841 (consumes the header line)
    cols = [c for c in KEEP if c in head]
    for ch in pd.read_csv(proc.stdout, names=list(head), usecols=cols, chunksize=200_000, low_memory=False,
                          dtype=str):
        ch = ch[ch.season_type == "2"]
        ch = ch[ch.home_team_abbrev.isin(TEAMS30) & ch.away_team_abbrev.isin(TEAMS30)]
        parts.append(ch)
    proc.wait()
    if proc.returncode:
        raise SystemExit(f"download failed for {season}")
    d = pd.concat(parts, ignore_index=True)
    tmp = out.with_suffix(".tmp")
    d.to_csv(tmp, index=False, compression="gzip"); tmp.rename(out)
    print(season, len(d), "rows", d.game_id.nunique(), "games", flush=True)
    return out


def player_box(season):
    out = OUT / f"player_box_full_{season}.csv"
    if out.exists():
        return out
    tmp = OUT / f"_pb_{season}.csv"
    subprocess.run(["curl", "-sSL", "--fail", "-o", str(tmp), f"{BASE}/espn_nba_player_boxscores/player_box_{season}.csv"], check=True)
    b = pd.read_csv(tmp, low_memory=False)
    b = b[(b.season_type == 2) & b.team_abbreviation.isin(TEAMS30)]
    pd.DataFrame({"game_id": b.game_id.astype(str), "team": b.team_abbreviation,
                  "player_id": b.athlete_id.map(lambda v: "" if v != v else str(int(v))),
                  "name": b.athlete_display_name, "starter": b.starter, "dnp": b.did_not_play.fillna(False),
                  "MIN": b.minutes, "PTS": b.points, "FGM": b.field_goals_made, "FGA": b.field_goals_attempted,
                  "TPM": b.three_point_field_goals_made, "TPA": b.three_point_field_goals_attempted,
                  "FTM": b.free_throws_made, "FTA": b.free_throws_attempted, "OREB": b.offensive_rebounds,
                  "DREB": b.defensive_rebounds, "AST": b.assists, "STL": b.steals, "BLK": b.blocks,
                  "TO": b.turnovers, "PF": b.fouls, "PM": b.get("plus_minus"),
                  "reason": b.get("reason")}).to_csv(out, index=False)
    tmp.unlink()
    print(season, "player box", len(b), flush=True)
    return out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for s in [int(x) for x in sys.argv[1:]]:
        player_box(s)
        pbp(s)
