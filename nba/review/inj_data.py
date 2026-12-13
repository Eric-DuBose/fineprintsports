"""Season tables for the injury and availability review (nba/review/injury_review.py), the same shape for prior seasons
(sportsdataverse-data releases, fetched by fetch_pbp_history.py into /tmp/nba-review/hist/) and this season (nba/data).

  load(season) -> dict(games, box, seg, quality)
     games: game_id, date, home, away, home_score, away_score, poss, net (per 100), spread (ESPN home spread, prior seasons)
     box:   game_id, date, team, player_id, name, starter, played, MIN and box stats
     seg:   lineup stretches (players.lineup_segments)
Season labels are the year the season ends (2027 = this season, 2026-27). Cached in /tmp/nba-inj/.
"""
import pathlib, pickle, sys
import numpy as np, pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
NBA = HERE.parent
sys.path.insert(0, str(NBA)); sys.path.insert(0, str(HERE))
import players as PL  # noqa: E402

HIST = pathlib.Path("/tmp/nba-review/hist")
CACHE = pathlib.Path("/tmp/nba-inj"); CACHE.mkdir(parents=True, exist_ok=True)
STATS = ["MIN", "PTS", "FGM", "FGA", "TPM", "TPA", "FTM", "FTA", "OREB", "DREB", "AST", "STL", "BLK", "TO", "PF"]


def _poss(g):
    return 0.5 * ((g.fga_h - g.orb_h + g.tov_h + 0.44 * g.fta_h) + (g.fga_a - g.orb_a + g.tov_a + 0.44 * g.fta_a))


def _hist(season):
    g = pd.read_csv(HIST / f"games_{season}.csv", dtype={"game_id": str})
    g["poss"] = _poss(g); g["poss"] = g.poss.fillna(g.poss.mean())
    b = pd.read_csv(HIST / f"player_box_full_{season}.csv", dtype={"game_id": str, "player_id": str})
    b = b[b.player_id.notna() & (b.player_id != "")]
    b["played"] = (~b.dnp.astype(str).str.lower().eq("true")) & (pd.to_numeric(b.MIN, errors="coerce").fillna(0) > 0)
    b["starter"] = b.starter.astype(str).str.lower().eq("true")
    p = pd.read_csv(HIST / f"pbp_min_{season}.csv.gz", dtype=str)
    p["_n"] = pd.to_numeric(p.game_play_number, errors="coerce")
    p = p.sort_values(["game_id", "_n"], kind="stable")
    tid = {}
    for r in p.drop_duplicates("game_id").itertuples():
        tid[(r.game_id, r.home_team_id)] = r.home_team_abbrev; tid[(r.game_id, r.away_team_id)] = r.away_team_abbrev
    sc = p.scoring_play.str.lower().eq("true")
    ev = pd.DataFrame({"game_id": p.game_id, "period": pd.to_numeric(p.period_number).astype(int),
                       "clock": p.clock_display_value, "team": [tid.get((a, b_), "") for a, b_ in zip(p.game_id, p.team_id)],
                       "type": p.type_text.fillna(""), "p1": p.athlete_id_1.fillna(""), "p2": p.athlete_id_2.fillna(""),
                       "p3": p.athlete_id_3.fillna(""),
                       "pts": np.where(sc, pd.to_numeric(p.score_value, errors="coerce").fillna(0), 0).astype(int),
                       "home": p.home_team_abbrev, "away": p.away_team_abbrev,
                       "sub_in": np.where(p.type_text.eq("Substitution"), p.athlete_id_1.fillna(""), ""),
                       "sub_out": np.where(p.type_text.eq("Substitution"), p.athlete_id_2.fillna(""), "")})
    for c in ("p1", "p2", "p3", "sub_in", "sub_out"):
        ev[c] = ev[c].str.replace(r"\.0$", "", regex=True)
    sp = p.drop_duplicates("game_id").set_index("game_id")
    hs = pd.to_numeric(sp.home_team_spread, errors="coerce")
    fav = sp.home_favorite.str.lower().eq("true")
    ok = sp.game_spread_available.str.lower().eq("true")
    # ESPN's home_team_spread is the size of the line with the favorite flag; expected home margin = +line if home favored
    g["spread"] = g.game_id.map((hs.abs() * np.where(fav, 1, -1)).where(ok))
    return g, b, ev


def _current():
    import models as M
    t = M.tg(); h = t[t.home]
    g = pd.DataFrame({"game_id": h.game_id.astype(str), "date": h.date, "home": h.team, "away": h.opp,
                      "home_score": h.pts, "away_score": h.pts_o, "poss": h.poss}).sort_values(["date", "game_id"])
    g["spread"] = np.nan
    b = M.PB.copy()
    b["played"] = (~b.dnp.astype(bool)) & (pd.to_numeric(b.MIN, errors="coerce").fillna(0) > 0)
    b["starter"] = b.starter.astype(bool)
    for c in ("FG", "3PT", "FT"):
        mk = b[c].fillna("0-0").astype(str).str.split("-", expand=True)
        a, z = {"FG": ("FGM", "FGA"), "3PT": ("TPM", "TPA"), "FT": ("FTM", "FTA")}[c]
        b[a], b[z] = pd.to_numeric(mk[0], errors="coerce"), pd.to_numeric(mk[1], errors="coerce")
    p = M.plays()
    gi = M.GAMES.set_index("game_id")
    sub = p.type.eq("Substitution")
    ev = pd.DataFrame({"game_id": p.game_id, "period": p.period.astype(int), "clock": p.clock, "team": p.team.fillna(""),
                       "type": p.type.fillna(""), "p1": p.p1.fillna(""), "p2": p.p2.fillna(""), "p3": "",
                       "pts": (pd.to_numeric(p.value, errors="coerce").fillna(0) * p.scoring.astype(str).eq("True")).astype(int),
                       "home": p.game_id.map(gi.home), "away": p.game_id.map(gi.away),
                       "sub_in": np.where(sub, p.p1.fillna(""), ""), "sub_out": np.where(sub, p.p2.fillna(""), "")})
    return g, b, ev


def load(season, refresh=False):
    f = CACHE / f"season_{season}.pkl"
    if f.exists() and not refresh:
        return pickle.loads(f.read_bytes())
    g, b, ev = _hist(season) if season != 2027 else _current()
    g["net"] = 100 * (g.home_score - g.away_score) / g.poss
    g = g[g.game_id.isin(set(ev.game_id))] if season != 2027 else g
    b = b[b.game_id.isin(set(g.game_id))].copy()
    b["date"] = b.game_id.map(dict(zip(g.game_id, g.date)))
    for c in STATS:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    b = b[["game_id", "date", "team", "player_id", "name", "starter", "played"] + STATS]
    ev = ev[ev.game_id.isin(set(g.game_id))]
    seg, q = PL.lineup_segments(ev, b)
    out = {"games": g.reset_index(drop=True), "box": b.reset_index(drop=True), "seg": seg, "quality": q}
    # minutes check: segment minutes per player-game against the box score
    on = pd.concat([seg[["game_id", "h", "dur"]].explode("h").rename(columns={"h": "player_id"}),
                    seg[["game_id", "a", "dur"]].explode("a").rename(columns={"a": "player_id"})])
    sm = on.groupby(["game_id", "player_id"]).dur.sum()
    bx = b[b.played].set_index(["game_id", "player_id"]).MIN
    j = pd.concat([sm.rename("seg"), bx.rename("box")], axis=1).fillna(0)
    out["quality"].update({"player_games": int(len(j)), "minutes_corr": round(float(j.seg.corr(j.box)), 4),
                           "within_3_min": round(float(((j.seg - j.box).abs() <= 3).mean()), 4),
                           "seg_minutes_per_game": round(float(seg.dur.sum() / max(1, seg.game_id.nunique())), 2)})
    f.write_bytes(pickle.dumps(out))
    return out


if __name__ == "__main__":
    for s in [int(x) for x in sys.argv[1:]]:
        d = load(s, refresh=True)
        print(s, len(d["games"]), "games", len(d["seg"]), "stretches", d["quality"], flush=True)
