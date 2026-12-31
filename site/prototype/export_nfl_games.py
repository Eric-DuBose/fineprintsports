"""Every NFL game in a set of weeks, all recap sections, plus standings/odds and previews as of each week (prototype).

    python3 site/prototype/export_nfl_games.py 13 14 OUT_DIR      (after python3 nfl/refresh.py)

Recaps: nfl/recap.py run without rendering (NO_RENDER=1); every section's numbers are kept from its globals.
As-of numbers: a copy of games.csv with every score from week W on removed, run through nfl/weekly.py and nfl/sim.py,
gives the standings and odds going into week W and the Wednesday preview for week W.
"""
import json, os, pathlib, re, runpy, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
NFL = ROOT / "nfl"
sys.path.insert(0, str(NFL))
w0, w1, out = int(sys.argv[1]), int(sys.argv[2]), pathlib.Path(sys.argv[3])
(out / "games").mkdir(parents=True, exist_ok=True); (out / "weeks").mkdir(parents=True, exist_ok=True)
os.environ["NO_RENDER"] = "1"
r = lambda v, n=3: None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), n)
strip = lambda s: re.sub(r"<[^>]+>", "", str(s or "")).replace("&nbsp;", " ")
GAMES = pd.read_csv(NFL / "raw/games.csv", low_memory=False)
wk = GAMES[(GAMES.season == 2026) & GAMES.week.between(w0, w1) & GAMES.home_score.notna()].sort_values(["gameday", "gametime"])

ONLY = [x for x in os.environ.get("ONLY", "").split(",") if x]   # rerun just these games
sys.path.insert(0, str(NFL))
import play_replay  # noqa: E402
sys.path.insert(0, str(ROOT / "site/scripts/export"))
import nfl_recap  # noqa: E402  (the approved recap page's panels and their deeper layers: site/scripts/export/nfl_recap.py)


def posted_numbers(gid, M):
    """Games through Week 15 2026 went out with the possession replay. Their page keeps the numbers and the lines that were
    posted (nfl/data/deserve_posted_2026.json); later games keep the number their recap was drafted with."""
    lk = play_replay.posted(gid)
    if not lk: return
    W_, L_, N_, T_ = M["WIN"], M["LOSE"], M["NICK"], M["TEAMS2"]; off, de, st, sg = M["offe"], M["defe"], M["ste"], M["sg"]; g = M["g"]
    M["DW"] = lk["home"] if W_ == M["HOME"] else 1 - lk["home"]
    M["DTI"] = {"xpts": lk["xpts"], "n_poss": lk["n_poss"]}
    if lk.get("verdict"): M["auto_head"] = lk["verdict"]; return   # play replay: the units come from the same recap code
    e = {"OFFENSE": max(T_, key=lambda t: off[t]), "DEFENSE": min(T_, key=lambda t: de[t]), "SPECIAL TEAMS": max(T_, key=lambda t: st[t])}
    M["ph_w"] = e; story = M["STORY"]; won = sum(v == W_ for v in e.values())
    M["auto_head"] = story.get("verdict") or {3: f"{N_[W_]} won all three units.", 2: f"{N_[W_]} won two of three units.",
                                              1: f"{N_[W_]} won one unit, and the scoreboard.", 0: f"{N_[L_]} won every unit and still lost."}[won]
    if M["TIE"]:   # nobody won: say who had the better units, and that it finished level
        n_, t_ = max((sum(v == t for v in e.values()), t) for t in T_)
        M["auto_head"] = story.get("verdict") or (f"{N_[t_]} won all three units, but it finished tied." if n_ == 3 else f"{N_[t_]} won two of three units, but it finished tied.")
    def text(ph):
        if story.get("phase", {}).get(ph): return story["phase"][ph]
        w = e[ph]; o = next(t for t in T_ if t != w)
        if ph == "OFFENSE": return f"{N_[w]} averaged {sg(off[w], 2)} EPA per play to {N_[o]}\u2019 {sg(off[o], 2)}."
        if ph == "DEFENSE":
            x = g[g.defteam == w]; k = int(x.sack.sum())   # a returner's lost fumble on a punt is not his defense's takeaway
            n = int(x.interception.sum() + ((x.fumble_lost == 1) & (x.fumble_recovery_1_team == w)).sum())
            return f"{N_[w]} allowed {sg(de[w], 2)} EPA per play. {k} sack{'s' * (k != 1)}, {n} takeaway{'s' * (n != 1)}."
        return f"Field goals {sg(M['CT'][w]['s_fg'][0])} points vs. expected; drives started at own {M['CT'][w]['s_fp'][0]:.0f} vs. {M['CT'][o]['s_fp'][0]:.0f}."
    M["ph_text"] = text


index = []
for gid in wk.game_id:
    if ONLY and gid not in ONLY:
        continue
    sys.argv = ["recap.py", gid]
    try:
        M = runpy.run_path(str(NFL / "recap.py"), run_name="proto_nfl")
    except SystemExit as e:
        print(gid, "HOLD", e); continue
    except Exception as e:
        print(gid, "FAILED", repr(e)); continue
    posted_numbers(gid, M)
    HOME, AWAY, WIN, LOSE = M["HOME"], M["AWAY"], M["WIN"], M["LOSE"]
    T2 = M["TEAMS2"]; NICK = M["NICK"]; g = M["g"]
    plays = [dict(t=r(x.t, 0), q=int(x.qtr), clock=str(x.time), pos=x.posteam if isinstance(x.posteam, str) else None, wp=r(x.home_wp_h),
                  wpa=r(x.home_wpa_h), epa=r(x.epa_h), hs=int(x.total_home_score), as_=int(x.total_away_score), desc=str(x.desc)[:220])
             for x in g[g.home_wp_h.notna()].itertuples()]
    dr = M["dr"]
    drives = [dict(team=d.team, t0=r(d.t0, 0), t1=r(d.t1, 0), res=d.res, code=c) for d, c in zip(dr.itertuples(), M["DR_LABELS"])]
    rare = []
    for lab, share, vals, v, low, sent in M["cands"]:
        if vals is None:   # "A TIE" is a count, not a measurement: there is no spread of values to draw
            continue
        lo, hi = np.percentile(vals, 1), np.percentile(vals, 99)
        h_, e_ = np.histogram(np.clip(vals, lo, hi), bins=40, range=(lo, hi))
        rare.append(dict(label=lab, share=r(share), value=r(v), low_rare=bool(low), text=sent, hist=h_.tolist(), lo=r(lo), hi=r(hi), n=len(vals)))
    for x in rare:   # the recap rounds the spread miss to a whole number; show half points the way our lines are written
        if x["label"] == "VS. THE SPREAD" and x["value"] is not None:
            hv = round(float(x["value"]) * 2) / 2
            ht = (str(int(hv)) if hv >= 1 or hv == 0 else "") + ("½" if hv % 1 else "")
            x["text"] = re.sub(r"Missed by \d+;", f"Missed by {ht};", x["text"])
    pts = M["pts"]
    who = [dict(name=x["name"], team=x.team, pos=x.pos, grp=x.grp, pct=r(x.pct, 1), wpct=r(x.wpct, 1), epa=r(x.epa, 2), wpa=r(x.wpa, 4))
           for _, x in pts.iterrows()]
    PLY = M["PLY"]
    SUF = {"Sr.", "Jr.", "II", "III", "IV"}
    def fix_name(n, t):   # the recap keeps only the last word, so "Marvin Harrison Sr." comes out as "Sr."
        parts = []
        for p_ in str(n).split(" + "):
            if p_ in SUF:
                full = [str(x) for x in PLY[PLY.team == t]["name"] if str(x).endswith(" " + p_)]
                if full: p_ = full[0].split(" ")[-2].split(".")[-1]
            parts.append(p_)
        return " + ".join(parts)
    impact = {t: [dict(name=x["name"], pos=x.pos, epa=r(x.epa, 2), wpa=r(x.wpa, 4)) for _, x in PLY[PLY.team == t].sort_values("imp", ascending=False).head(5).iterrows()] for t in T2}
    phases = {}
    for ph in ("OFFENSE", "DEFENSE", "SPECIAL TEAMS"):
        tg, low = M["SEAS"][ph]
        per = {}
        for t in T2:
            rk, _ = M["season_ctx"](ph, t)
            v = tg[tg.team == t].assign(gd=lambda x: x.game_id.map(M["_gd"])).sort_values("gd").v.values[-10:]
            per[t] = dict(rank=rk, last10=[r(-x if low else x) for x in v], stats=[(lab, M["tstat"](t, k)) for lab, k in M["PHM"][ph]])
        phases[ph] = dict(edge=M["ph_w"][ph], text=M["ph_text"](ph), teams=per)
    CT = M["CT"]
    units = [dict(group=gname, mets=[dict(label=lab, key=k, **{t: [r(CT[t][k][0], 4), r(CT[t][k][1], 1)] for t in T2}) for lab, k, _ in mets]) for gname, mets in M["groups"]]
    gm = M["gm"]
    posted = next((ROOT / "graphics/nfl").glob(f"*/{gid}.json"), None)
    pcp = json.loads(posted.read_text()) if posted else {}
    rec = dict(game_id=gid, week=int(gm.week), day=str(gm.gameday), time=str(gm.gametime), home=HOME, away=AWAY, win=WIN, lose=LOSE,
               names=NICK, places=M["LOC"], colors=M["COL"], score=M["SC"], qsc=M["qsc"], cond=M["cond_s"], scorigami=M["sgm"], vline=strip(M["vline"]),
               records={t: M["rec"](t) for t in (HOME, AWAY)}, kicker=M["STORY"].get("kicker"), deck=M["STORY"].get("deck"),
               verdict=M["auto_head"], hero=[list(h) for h in M["hero"][:4]],
               pre_w=r(M["pre_w"]), min_w=r(M["min_w"]), upset_rank=M["upset_rank"], ng=M["NG"],
               plays=plays, drives=drives, turning=[[s[0], s[1], r(s[2]), r(s[3])] for s in M["steps"]], tp_title=M["tp_title"], tp_cap=strip(M["tp_cap"]),
               rarity=rare, rows=[[pn, {t: [fix_name(v[0], t), v[1], r(v[2], 2)] for t, v in d.items()}] for pn, d in M["rows"]],
               who=who, impact=impact, phases=phases, units=units, DW=r(M["DW"]), xpts={k: r(v, 1) for k, v in M["DTI"].get("xpts", {}).items()},
               n_poss=M["DTI"].get("n_poss"), potg=[M["potg"]["name"], M["potg"].team, r(M["potg"].wpa, 4), r(M["potg"].epa, 2), M["potg_why"]],
               best_in_loss=([M["best_loss"]["name"], M["best_loss"].team, r(M["best_loss"].wpa, 4), r(M["best_loss"].epa, 2)] if M["best_loss"] is not None else None),
               posted=dict(text=pcp.get("text"), headline=pcp.get("headline"), deck=pcp.get("facts", {}).get("deck")) if pcp else None)
    try:   # the approved recap page; a game it cannot build keeps the older layout
        rec["page"] = nfl_recap.extras(M, play_replay.posted(gid), pcp.get("facts") or {}, fix_name, bool(pcp))
        del rec["plays"]   # the page's own list holds the same plays with more in each
    except Exception as e:
        import traceback; traceback.print_exc(); print(gid, "recap page FAILED, older layout kept:", repr(e)); rec.pop("page", None)
    (out / "games" / f"{gid}.json").write_text(json.dumps(rec, separators=(",", ":"), default=str))
    index.append(dict(id=gid, week=int(gm.week), day=str(gm.gameday), time=str(gm.gametime), home=HOME, away=AWAY, hs=M["SC"][HOME], as_=M["SC"][AWAY],
                      pre_w=r(M["pre_w"]), win=WIN, DW=r(M["DW"]), posted=bool(pcp)))
    print(gid, "ok", flush=True)
(out / "games_index.json").write_text(json.dumps(index, separators=(",", ":")))

# ---------- as-of standings, odds and previews
import weekly as W
if os.environ.get("NO_WEEKS"):
    sys.exit(0)
TC = pd.read_csv(NFL / "ref/teams.csv").sort_values("season").drop_duplicates("team", keep="last").set_index("team")
for week in range(w0, w1 + 2):
    G2 = GAMES.copy()
    m = (G2.season == 2026) & (G2.week >= week)
    G2.loc[m, ["home_score", "away_score", "result", "total"]] = np.nan
    p = pathlib.Path(f"/tmp/games_before_wk{week}.csv"); G2.to_csv(p, index=False)
    g = W.load(str(p)); rec = W.records(g); W.seed(rec)
    R = W.sim_for(str(p)); TM = R["teams"]
    teams = [dict(team=t, name=TC.nickname.get(t, t), loc=TC.location.get(t, t), conf=W.CONF_OF[t], div=next(d for d, ts in W.DIVS.items() if t in ts),
                  **{k: rr[k] for k in ("w", "l", "t", "pf", "pa", "diff", "dw", "dl", "cw", "cl", "streak", "divrank", "seed", "xw", "luck", "pct")},
                  odds={k: r(v, 4) for k, v in TM[t].items()}) for t, rr in rec.items()]
    games = []
    for x in [x for x in R["games"] if x["week"] == week]:
        row = g[g.game_id == x["game_id"]].iloc[0]
        wsc, lsc = W.score_pick(x, str(p)); by = round(abs(x["margin_med"]) * 2) / 2
        games.append(dict(game_id=x["game_id"], away=x["away"], home=x["home"], day=str(row.gameday), time=str(row.gametime), p_home=r(x["p_home"]),
                          fav=x["fav"], line=by if x["margin_med"] > 0 else -by, total=r(x["total_med"], 1), pick=[wsc, lsc],
                          market=r(row.spread_line, 1) if pd.notna(row.spread_line) else None, lev=r(W.leverage(x)),
                          swing={t: {k: [r(a, 4), r(b, 4)] for k, (a, b) in v.items()} for t, v in x["swing"].items()}))
    games.sort(key=lambda z: (z["day"], z["time"]))
    (out / "weeks" / f"{week}.json").write_text(json.dumps(dict(week=week, through=week - 1, sims=W.N_SIM, teams=teams, games=games), separators=(",", ":"), default=str))
    print("week", week, "ok", len(games), flush=True)
