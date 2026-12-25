"""Flatten the ESPN game files in nba/raw/espn/ into compact season tables in nba/data/.

  data/games.csv        one row per final: date, ids, teams, scores, records, line scores
  data/team_box.csv     one row per team-game: every team box stat ESPN reports (raw display values)
  data/player_box.csv   one row per player-game: MIN FG 3PT FT OREB DREB REB AST STL BLK TO PF +/- PTS
  data/plays.csv.gz     every play: period, clock, team, type, text, score, shooting flags, first two participants, court x/y
The raw files stay out of git; these tables are small enough to keep in the repo.
"""
import gzip, json, pathlib, csv
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
RAW, OUT = ROOT / "raw/espn", ROOT / "data"


FIXES = ROOT / "ref/pbp_fixes.json"


def fix_plays(row, plays):
    """Add plays ESPN's feed left out (ref/pbp_fixes.json: each one checked by hand against the box score and a second source).
    Used only when the feed is still short and the added plays make it match the official final exactly; else the feed stands."""
    fx = json.loads(FIXES.read_text()).get(str(row["game_id"])) if FIXES.exists() else None
    total = lambda ps: tuple(sum(int(p["value"] or 0) for p in ps if p["scoring"] and p["team"] == row[k]) for k in ("home", "away"))
    want = (row["home_score"], row["away_score"])
    if not fx or total(plays) == want:
        return plays
    out = list(plays)
    for a in fx["plays"]:
        i = next((i for i, p in enumerate(out) if str(p["seq"]) == a["after"]), None)
        if i is None: return plays
        out.insert(i + 1, {**{k: "" for k in plays[0]}, **{k: v for k, v in a.items() if k != "after"}, "game_id": row["game_id"]})
    if total(out) != want: return plays
    print(f"{row['game_id']}: added {len(fx['plays'])} plays missing from ESPN's feed")
    return out


def main(files=None):
    """Rebuild every table from raw/espn, or with `files`, add just those games to the existing tables."""
    OUT.mkdir(exist_ok=True)
    G, T, P, PL = [], [], [], []
    for f in (files if files is not None else sorted(RAW.glob("summary_*.json.gz"))):
        s = json.loads(gzip.decompress(pathlib.Path(f).read_bytes()))
        comp = s["header"]["competitions"][0]
        gid = s["header"]["id"]
        row = {"game_id": gid, "date": comp.get("date", "")[:16]}
        for c in comp["competitors"]:
            k = c["homeAway"]; tm = c["team"]
            row[f"{k}_id"] = tm.get("id"); row[k] = tm.get("abbreviation"); row[f"{k}_name"] = tm.get("displayName")
            row[f"{k}_nick"] = tm.get("name") or tm.get("shortDisplayName"); row[f"{k}_color"] = tm.get("color")
            row[f"{k}_alt"] = tm.get("alternateColor"); row[f"{k}_score"] = int(c.get("score") or 0)
            recs = {r.get("type"): r.get("summary") for r in c.get("record", [])}
            row[f"{k}_record"] = recs.get("total") or next(iter(recs.values()), "")
            row[f"{k}_lines"] = "|".join(str(l.get("displayValue", "")) for l in c.get("linescores", []))
        G.append(row)
        for t in s.get("boxscore", {}).get("teams", []):
            r = {"game_id": gid, "team": t["team"].get("abbreviation")}
            for st in t.get("statistics", []):
                r[st.get("name")] = st.get("displayValue")
            T.append(r)
        for t in s.get("boxscore", {}).get("players", []):
            for blk in t.get("statistics", []):
                labels = blk.get("labels") or blk.get("names") or []
                for a in blk.get("athletes", []):
                    ath = a.get("athlete", {})
                    r = {"game_id": gid, "team": t["team"].get("abbreviation"), "player_id": ath.get("id"),
                         "name": ath.get("displayName"), "short": ath.get("shortDisplayName"),
                         "pos": (ath.get("position") or {}).get("abbreviation"), "starter": a.get("starter"),
                         "dnp": a.get("didNotPlay")}
                    r.update(dict(zip(labels, a.get("stats", []))))
                    P.append(r)
        tid = {row["home_id"]: row["home"], row["away_id"]: row["away"]}
        game = []
        for p in s.get("plays", []):
            parts = [x.get("athlete", {}).get("id") for x in p.get("participants", [])]
            game.append({"game_id": gid, "seq": p.get("sequenceNumber"), "period": (p.get("period") or {}).get("number"),
                       "clock": (p.get("clock") or {}).get("displayValue"), "team": tid.get((p.get("team") or {}).get("id"), ""),
                       "type": (p.get("type") or {}).get("text"), "text": p.get("text"),
                       "home_score": p.get("homeScore"), "away_score": p.get("awayScore"),
                       "scoring": p.get("scoringPlay"), "value": p.get("scoreValue"), "shooting": p.get("shootingPlay"),
                       "pts_att": p.get("pointsAttempted"), "p1": parts[0] if parts else "", "p2": parts[1] if len(parts) > 1 else "",
                       "x": (p.get("coordinate") or {}).get("x"), "y": (p.get("coordinate") or {}).get("y"),
                       "wallclock": p.get("wallclock", "")})
        PL += fix_plays(row, game)
    new = {"games.csv": G, "team_box.csv": T, "player_box.csv": P, "plays.csv.gz": PL}
    for name, rows in new.items():
        df = pd.DataFrame(rows)
        if files is not None and (OUT / name).exists():
            old = pd.read_csv(OUT / name, dtype=str, keep_default_na=False)
            ids = set(df.game_id.astype(str)) if len(df) else set()
            df = pd.concat([old[~old.game_id.isin(ids)], df], ignore_index=True)
        df.to_csv(OUT / name, index=False, **({"compression": "gzip"} if name.endswith(".gz") else {}))
    print(f"{len(G)} games, {len(T)} team rows, {len(P)} player rows, {len(PL)} plays")


if __name__ == "__main__":
    main()
