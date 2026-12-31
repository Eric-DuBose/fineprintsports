"""Draft recaps for every NFL game that has gone final and doesn't have one yet.

Usage: python nfl/run.py                 refresh data, draft every new final from the last 4 days
       python nfl/run.py --game 2026_13_BUF_NE [--force]
       python nfl/run.py --no-download   reuse the data already in nfl/raw

For each game it writes, under graphics/nfl/<gameday>/:
  NFL Recap <AWAY> at <HOME>.png    the graphic
  <game_id>.json                    post text + alt text (see captions below), status "draft"
Hand-written copy in nfl/stories/<game_id>.json is used when present (kicker, deck, verdict, ...);
otherwise the recap falls back to its automatic copy. Nothing here posts: social/post.py --kind nfl does.
"""
import argparse, datetime as dt, json, pathlib, subprocess, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT.parent / "graphics/nfl"

# official team slogan hashtags (Eric, Dec 7 2026: use the official slogan tag whenever possible, all sports).
# Checked Dec 7 2026: ARI changed to #RiseUpRedSea (seen on @AZCardinals). Re-check each offseason.
TAG = {"ARI": "RiseUpRedSea", "ATL": "DirtyBirds", "BAL": "RavensFlock", "BUF": "BillsMafia", "CAR": "KeepPounding",
       "CHI": "DaBears", "CIN": "RuleTheJungle", "CLE": "DawgPound", "DAL": "DallasCowboys", "DEN": "BroncosCountry",
       "DET": "OnePride", "GB": "GoPackGo", "HOU": "HTownMade", "IND": "ForTheShoe", "JAX": "DUUUVAL", "KC": "ChiefsKingdom",
       "LA": "RamsHouse", "LAC": "BoltUp", "LV": "RaiderNation", "MIA": "FinsUp", "MIN": "Skol", "NE": "ForeverNE",
       "NO": "Saints", "NYG": "TogetherBlue", "NYJ": "JetUp", "PHI": "FlyEaglesFly", "PIT": "HereWeGo", "SEA": "Seahawks",
       "SF": "FTTB", "TB": "GoBucs", "TEN": "Titans", "WAS": "RaiseHail"}


def caption(gid):
    f = json.loads((ROOT / f"raw/facts/{gid}.json").read_text())
    st = json.loads((ROOT / f"stories/{gid}.json").read_text()) if (ROOT / f"stories/{gid}.json").exists() else {}
    g = pd.read_csv(ROOT / "raw/games.csv").set_index("game_id").loc[gid]
    T = pd.read_csv(ROOT / "ref/teams.csv").sort_values("season").drop_duplicates("team", keep="last").set_index("team")
    NICK = {t: T.nickname.get(t, t) for t in T.index}
    w, l = f["win"], f["lose"]
    line1 = f"{NICK[w]} {f['score'][w]}, {NICK[l]} {f['score'][l]}"
    deck = st.get("deck", "")
    hook = st.get("post") or (deck.split(". ")[0].rstrip(".") + "." if deck else "")
    if not hook:  # no story file (no API key): use the most striking auto callout
        try:
            hs = f.get("hero_auto") or []
            h = next((x for x in hs if "UPSET" in x[1]), hs[0])
            hook = f"{h[1].capitalize()}: {h[0]}. {h[2]}."
        except Exception:
            hook = ""
    if len(hook) > 170: hook = hook[:167].rsplit(" ", 1)[0] + "…"
    tags = f"#FinePrintSports #NFL #{TAG.get(w, w)} #{TAG.get(l, l)}"
    text = "\n\n".join(x for x in [line1, hook, "Today's Fine Print ⬇️", tags] if x)
    alt = (f"The Fine Print NFL recap: {line1}, Week {int(g.week)}. Win-probability chart, key plays, rarity meter, "
           f"position-by-position matchups, {'who swung it' if f.get('tie') else 'who won it'}, and Deserve to win. {f.get('verdict', '')} "
           + (st.get("deck") or ""))
    sys.path.insert(0, str(ROOT.parent / "social"))
    from copyedit import compact
    facts = {**compact(f), **{k: st[k] for k in ("deck",) if st.get(k)}}
    return {"text": text, "alt": alt[:1000], "facts": facts, "headline": line1}


def eric_card(gid, day, games):
    """The Eric Equation strip (his pick, the model's score pick, the final, the season scoreboard) as the recap's second image.
    Returns (png name, alt) or None when Eric has no pick for this game. Needs both picks only to show them; the scoreboard
    counts a game once it is final and Eric's pick was entered before kickoff."""
    import eric_picks as EP, eric_strip as ES, weekly as W
    P = EP.load(2026); P = P[P.game_id == gid]
    if P.empty: return None
    r = P.iloc[0]
    NICK = W.NICK
    away, home = r.away, r.home
    ca, ch = W.pair_colors(away, home); col = {away: ca, home: ch}
    def tup(w, ws, l, ls): return (NICK[w], int(ws), NICK[l], int(ls), col[w])
    e = tup(*(home, r.home_score, away, r.away_score) if r.home_score > r.away_score else (away, r.away_score, home, r.home_score))
    m = EP.model_score_pick(gid)
    m = tup(*m) if m else None
    g = games.loc[gid]
    f = tup(*(home, g.home_score, away, g.away_score) if g.home_score > g.away_score else (away, g.away_score, home, g.home_score))
    if g.home_score == g.away_score: f = ("Tied", f"{int(g.away_score)}-{int(g.home_score)}", "", "", "#1c1a16")
    G = pd.read_csv(ROOT / "raw/games.csv", low_memory=False)
    board = EP.board_for(G)
    name = f"NFL Eric Equation {away} at {home}.png"
    ES.render(OUT / day / name, f"{NICK[away]} at {NICK[home]}", m, e, f, board)
    alt = (f"The Eric Equation vs. The Math for {NICK[away]} at {NICK[home]}: the model picked {m[0]} {m[1]}, {m[2]} {m[3]}; " if m else
           f"The Eric Equation vs. The Math for {NICK[away]} at {NICK[home]}: ") + \
          f"Eric picked {e[0]} {e[1]}, {e[2]} {e[3]}; the final was {f'{f[0]} {f[1]}, {f[2]} {f[3]}'.strip(', ')}. Season, same games: Math {board['math']}, Eric {board['eric']}."
    return name, alt


def finals(days=4):
    p = pd.read_csv(ROOT / "raw/pbp_2026.csv.gz", low_memory=False, usecols=["game_id", "desc", "game_date"])
    done = p[p.desc.astype(str).str.contains("END GAME")].groupby("game_id").game_date.first()
    cut = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    return sorted(done[done >= cut].index)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--game"); ap.add_argument("--force", action="store_true"); ap.add_argument("--no-download", action="store_true")
    ap.add_argument("--days", type=int, default=4)
    a = ap.parse_args()
    subprocess.run([sys.executable, str(ROOT / "refresh.py")] + (["--no-download"] if a.no_download else []), check=True)
    games = pd.read_csv(ROOT / "raw/games.csv").set_index("game_id")
    todo = [a.game] if a.game else finals(a.days)
    made, failed = [], []
    for gid in todo:
        day = games.loc[gid, "gameday"]
        cap_f = OUT / day / f"{gid}.json"
        if cap_f.exists() and not a.force:
            continue
        r = subprocess.run([sys.executable, str(ROOT / "recap.py"), gid], cwd=ROOT, capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-800:])
        if r.returncode:
            hold = [x for x in (r.stderr or "").splitlines() if x.startswith("HOLD:")]
            print(f"{gid}: HELD, {hold[-1][5:].strip()}" if hold else f"{gid}: recap failed")
            failed.append(gid)
            continue
        c = caption(gid)
        qcr = json.loads((ROOT / f"raw/facts/{gid}.json").read_text()).get("qc", {"pass": False, "fails": ["no QC result"], "warns": []})
        d = json.loads((ROOT / f"raw/facts/{gid}.json").read_text())   # the number this recap prints, kept for good (play_replay.posted)
        hm = games.loc[gid, "home_team"]
        c["deserve"] = {"model": "3.0", "home": round(d["DW"] if d["win"] == hm else 1 - d["DW"], 4), "edge_home": round(d["dtw"]["edge_home"], 2),
                        "xpts": {k: round(v, 1) for k, v in d["dtw"]["xpts"].items()}, "n_poss": d["dtw"]["n_poss"], "verdict": d["verdict"]}
        if d.get("league"): c["league"] = d["league"]; c["facts"].pop("league", None)   # for social/league_check.py
        c["qc"] = qcr   # social/post.py refuses to post a recap whose model QC failed
        c.update({"game_id": gid, "status": "draft" if qcr["pass"] else "held: model QC", "png": f"NFL Recap {games.loc[gid, 'away_team']} at {games.loc[gid, 'home_team']}.png"})
        try:
            ec = eric_card(gid, day, games)
            if ec: c["png2"], c["alt2"] = ec
        except Exception as ex:   # the strip is an extra: a failure here never holds the recap
            print(f"{gid}: Eric Equation strip skipped ({ex})")
        cards_f = ROOT / f"raw/facts/{gid}_cards.json"   # written by recap.py only when all four cards pass their check
        c.pop("cards", None)
        if cards_f.exists():
            c["cards"] = json.loads(cards_f.read_text())
        cap_f.write_text(json.dumps(c, indent=1, ensure_ascii=False) + "\n")
        made.append(str(cap_f.relative_to(ROOT.parent)))
    print("drafted:", *made, sep="\n  ") if made else print("no new finals")
    if a.game and failed:
        sys.exit(1)   # live.py reads this as "not drafted" and logs the HELD line above


if __name__ == "__main__":
    main()
