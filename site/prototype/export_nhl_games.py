"""Every NHL game in a date range, all recap sections, for the site prototype (not wired).

    OMP_NUM_THREADS=2 python3 site/prototype/export_nhl_games.py 2026-12-01 2026-12-14 OUT_DIR

Uses one FP-xG v1 fit on games before the first date (out of sample for every game here), written to
nhl/game/data/xg_model.pkl (git-ignored) so the preview export uses the same model. Each game runs nhl/game/recap.py
(not rendered) and keeps its numbers, automatic copy and verdict; the posted caption is added when one exists.
"""
import json, math, os, pathlib, pickle, runpy, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nhl/game")); sys.path.insert(0, str(ROOT / "site/scripts/export"))
import xg, pregame, gamedata  # noqa: E402
import nhl_recap  # noqa: E402  (the posted recap's panels and their deeper layers: site/scripts/export/nhl_recap.py)

d0, d1, out = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
(out / "games").mkdir(parents=True, exist_ok=True)
G = pd.read_csv(ROOT / "nhl/game/data/games_20262027.csv")
DATES = dict(zip(G.game_id.astype(int), G.date))
G = G[(G.date >= d0) & (G.date <= d1) & (G.state == "OFF")].sort_values(["date", "start_utc"])
FIRST = int(G.game_id.min()); LAST = int(G.game_id.max())

EV = xg.load(); xg.load = lambda *a, **k: EV
_F = {}; _of = xg.features
def feats(df):
    if id(df) not in _F: _F[id(df)] = _of(df)
    return _F[id(df)]
xg.features = feats
SH = feats(EV)
model = xg.fit(SH[xg.window(SH, 20262027) & (SH.game_id < FIRST)])
pickle.dump(model, open(xg.DATA / "xg_model.pkl", "wb"))
os.environ["NHL_XG_MODEL"] = str(xg.DATA / "xg_model.pkl")
_W = {}; _ofw = gamedata.fit_wp
def fit_wp(ev, pre, *a, **k):   # one fit per setting: games from gamedata.LATE_FROM ask for the late-lead term, earlier ones don't
    key = (a, tuple(sorted(k.items())))
    if key not in _W: _W[key] = _ofw(ev[ev.game_id < FIRST], pre, *a, **k)
    return _W[key]
gamedata.fit_wp = fit_wp
for name in ("games", "walk_forward"):
    f0 = getattr(pregame, name); memo = {}
    def wrap(*a, _f=f0, _m=memo, **k):
        if "v" not in _m: _m["v"] = _f(*a, **k)
        return _m["v"]
    setattr(pregame, name, wrap)

r = lambda v, n=3: None if v is None else round(float(v), n)
ZONES = None

def live_wp(p, over=False):
    """A win chance while the game is on: never 0 or 1 (Eric, Dec 29 2026), so the page reads >99% or <1%."""
    return round(p, 3) if over else min(.999, max(.001, round(p, 3)))


def match_posted(rec, pf, place):
    """Where we posted this game, show the numbers the graphic printed (graphics/nhl/recaps/<date>/<id>.json "facts"), so
    the page and the post never disagree. Each key falls back to the page's own number when it is missing, since compact()
    drops long entries in busy games and older files lack the newer keys."""
    if not pf: return
    h = rec["home"]
    try:
        d = pf.get("deserve_to_win_pct") or {}
        hp = next((v for k, v in d.items() if place.get(k) == h), None)
        if hp is not None: rec["dtw_home"] = round(hp / 100, 3)
    except Exception: pass
    wp = pf.get("win_chance_after_each_goal_home_pct")
    if isinstance(wp, list) and len(wp) == len(rec["goals"]):
        for g, v in zip(rec["goals"], wp): g["wp"] = live_wp(v / 100, g["m"] >= rec["end_m"] - .03)
    xg = pf.get("xg_no_empty_net")
    if isinstance(xg, dict) and all(k in place for k in xg): rec["xg_posted"] = {place[k]: v for k, v in xg.items()}
    gl = pf.get("goalies")
    if isinstance(gl, dict):
        for t, lst in gl.items():
            mine = rec["goalies"].get(t) or []
            if len(mine) == len(lst):
                for q, pq in zip(mine, lst):
                    if pq.get("gsax") is not None: q["gsax"] = pq["gsax"]
    sg = pf.get("story_on_graphic")
    st = (rec.get("v10") or {}).get("story")
    if isinstance(sg, dict) and st is not None and sg.get("headline") and sg.get("sentence"):
        st["head"], st["body"] = sg["headline"], sg["sentence"]
    rec["matched_post"] = True

index = []
for gm in G.itertuples():
    gid = int(gm.game_id)
    sys.argv = ["recap.py", str(gid)]
    try:
        M = runpy.run_path(str(ROOT / "nhl/game/recap.py"), run_name="proto_recap")
    except Exception as e:
        print(gid, "FAILED", repr(e)); continue
    F, ab = M["F"], M["F"]["ab"]; hid, aid = F["hid"], F["aid"]
    h, a = ab[hid], ab[aid]
    zone_of = M["zone_of"]; ZONES = [(n, list(p)) for n, p, _ in M["ZONES"]]
    def shots(sh):
        out_ = []
        for m, d, ang, x, st, g in sh:
            lat, dep = d * math.sin(math.radians(ang)), d * math.cos(math.radians(ang))
            out_.append(dict(m=r(m, 2), x=r(dep, 1), y=r(lat, 1), xg=r(x), st=st, g=int(g), z=zone_of(lat, dep)))
        return out_
    name = lambda pid: F["full"](pid) if pid else None
    facts = M["facts"]()
    posted = next((ROOT / "graphics/nhl/recaps").glob(f"*/{gid}.json"), None)
    pc = json.loads(posted.read_text()) if posted else {}
    stars = []
    for s in F["stars"][:10]:
        d = dict(name=s["name"], team=ab[s["team"]], gs=r(s["gs"], 2), goalie=s["goalie"], more=M["star_more"](s), note=M["star_note"](s))
        if s["goalie"]: d.update(saves=s["saves"], sa=s["sa"], gsax=r(s["gsax"], 2))
        else: d.update({k: s[k] for k in ("g", "a", "sog", "toi", "blk", "pos", "pm", "hits")}, ixg=r(s["ixg"]))
        stars.append(d)
    rec = dict(
        game_id=gid, date=gm.date, venue=gm.venue, start_utc=gm.start_utc, home=h, away=a,
        home_name=F["H"].get("commonName", {}).get("default", h), away_name=F["A"].get("commonName", {}).get("default", a),
        home_place=M["HP"], away_place=M["AP"], ink={a: M["AC"], h: M["HC"]},
        score={h: F["H"]["score"], a: F["A"]["score"]}, sog={h: F["H"]["sog"], a: F["A"]["sog"]}, outcome=F["outcome"], end_m=r(F["end_m"], 2),
        pre_home=r(F["pre_home"]), dtw_home=r(F["dtw_home"]), dtw_home_nofo=r(F["dtw_home_nofo"]), fo_impact_home=r(F["fo_impact_home"]),
        shots={h: shots(F["SH"]), a: shots(F["SA"])},
        wp=[[r(m / 4, 2), live_wp(F["wp_at"](m / 4))] for m in range(0, int(F["end_m"] * 4) + 1)] + [[r(F["end_m"], 2), 1.0 if F["H"]["score"] > F["A"]["score"] else 0.0]],
        goals=[dict(m=r(g["m"], 2), team=ab[g["team"]], scorer=name(g["scorer"]), a1=name(g["a1"]), a2=name(g["a2"]), tag=g["tag"].strip(" ()"),
                    hs=g["hs"], as_=g["as_"], shot=g["shot"], wp=live_wp(F["wp_at"](g["m"] + .02), g["m"] >= F["end_m"] - .03)) for g in F["goals"]],
        pens=[dict(m=r(p["m"], 2), team=ab[p["team"]], who=name(p["who"]), drawn=name(p["drawn"]), desc=p["desc"], dur=p["dur"]) for p in F["pens"]],
        big=[dict(m=r(m_, 2), helped=ab[t_], text=txt, before=live_wp(F["wp_at"](m_ - .01)), after=live_wp(F["wp_at"](m_ + .02), m_ >= F["end_m"] - .03)) for m_, t_, txt in F["big"]],
        pps=[[r(s, 2), ab[t], r(e, 2)] for s, t, e in F["pps"]], stars=stars,
        goalies={ab[t]: [{k: (r(v) if isinstance(v, float) else v) for k, v in g.items() if k not in ("mine",)} | {"mine": [r(v, 2) for v in g["mine"]]}
                         for g in gl] for t, gl in F["goalies"].items()},
        fo=[dict(x=k[0], y=k[1], away=v[0], home=v[1], xg_away=r(v[2]), xg_home=r(v[3])) for k, v in F["fo_dots"].items()],
        fo_wins={ab[k]: v for k, v in F["fo_wins"].items()}, oz={ab.get(k, k): r(v, 1) for k, v in F["oz"].items()},
        ppo={ab[k]: v for k, v in F["ppo"].items()}, ppg={ab[k]: v for k, v in F["ppg"].items()},
        linescore={ab[k]: v for k, v in F["linescore"].items()}, league_gsax=[r(v, 2) for v in F["league_gsax"]],
        facts=facts, copy=M["COPY"], auto=M["auto_copy"](), auto_verdict=M["verdict_line"](), zones=ZONES,
        posted=dict(text=pc.get("text"), headline=pc.get("headline")) if pc else None)
    try:
        rec["v10"] = nhl_recap.extras(M, F, SH, LAST, DATES)
    except Exception as e:   # the page falls back to its older sections for this game
        import traceback; traceback.print_exc(); print(gid, "v10 sections FAILED", repr(e))
    match_posted(rec, (pc or {}).get("facts") or {}, {M["AP"]: a, M["HP"]: h})
    (out / "games" / f"{gid}.json").write_text(json.dumps(rec, separators=(",", ":"), default=str))
    index.append(dict(id=gid, date=gm.date, home=h, away=a, hs=F["H"]["score"], as_=F["A"]["score"], ot=F["outcome"],
                      pre_home=r(F["pre_home"]), dtw_home=r(F["dtw_home"]), xg={h: r(sum(x[3] for x in F["SH"]), 2), a: r(sum(x[3] for x in F["SA"]), 2)},
                      gsax={ab[t]: r(sum(g["gsax"] for g in gl), 2) for t, gl in F["goalies"].items()}, posted=bool(pc)))
    print(gid, gm.date, a, "at", h, F["A"]["score"], F["H"]["score"], flush=True)
(out / "games_index.json").write_text(json.dumps(index, separators=(",", ":")))
print("done", len(index))
if len(index) * 2 < len(G):   # one odd game is skipped above; most of them failing is a break in the code, so don't publish it
    sys.exit(f"only {len(index)} of {len(G)} NHL recap pages built")
