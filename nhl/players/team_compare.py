"""Two NHL teams side by side, every number with its percentile and rank among the 32 teams: one 16:9 slide. On call only; nothing here posts.

    python3 nhl/players/cards.py CARDS                                             # every player's rating first
    python3 nhl/players/team_compare.py table CARDS out/teams.json                 # all 32 teams (about a minute)
    python3 nhl/players/team_compare.py slide out/teams.json TBL MIN --out out/tbl-min.png

Team numbers are counted the way the season report card counts them (nhl/holiday/season.py). The roster lines add up our player ratings, wins above replacement (WAR), for each team's
12 best forwards, 6 best defensemen and its most-used goalie. A percentile is the share of the 32 teams a team beats, the player cards' rule, so the best team shows 96.
"""
import argparse, json, os, pathlib, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players"), str(ROOT / "nhl/holiday"), str(ROOT / "nhl/game")]
import numpy as np, pandas as pd   # noqa: E402

# key, name, format, 1 = low is good
ROWS = [("Results", [("rec", "Points %", "{:.1f}%", 0), ("gf", "Goals a game", "{:.2f}", 0), ("ga", "Goals against a game", "{:.2f}", 1)]),
        ("At 5-on-5", [("xg5", "Expected goals share", "{:.1f}%", 0), ("xf", "Expected goals a game", "{:.2f}", 0), ("xa", "Expected goals against", "{:.2f}", 1)]),
        ("Special teams and goal", [("pp", "Power play", "{:.1f}%", 0), ("pk", "Penalty kill", "{:.1f}%", 0), ("gsax", "Goals saved above expected", "{:+.2f}", 0)]),
        ("Roster, by our ratings", [("wF", "Top 12 forwards", "{:.1f}", 0), ("wD", "Top 6 defensemen", "{:.1f}", 0), ("wG", "Most-used goalie", "{:.1f}", 0)])]
FLAT = [r for _, g in ROWS for r in g]


def table(cards, out):
    import dig, facts as FA, season as SE, xg
    C = pathlib.Path(cards); I = json.loads((C / "index.json").read_text()); day = I["through"]; P = [json.loads((C / f"p/{x[0]}.json").read_text()) for x in I["players"]]
    G = FA.games(FA.S, day); T = FA.per_team(G); T["game_id"] = np.repeat(G.sort_values(["date", "game_id"]).game_id.values, 2); sh = dig.load(day)[0]; sh = sh[sh.game_id.isin(set(G.game_id))]
    ev = xg.load([FA.S]); T = T.merge(SE.special(ev[ev.game_id.isin(set(G.game_id))], G), on=["game_id", "team"]); ids = {**dict(zip(G.home_id, G.home)), **dict(zip(G.away_id, G.away))}
    sh = sh.assign(t=sh.team_id.map(ids)); ne = ~sh.empty_net.astype(bool); five = sh[(pd.to_numeric(sh.situation, errors="coerce") == 1551) & ne]; per = lambda d, c: d.groupby(["game_id", "t"])[c].sum()
    look = lambda s, key: np.array([s.get((g, t), 0.0) for g, t in zip(T.game_id, T[key])], float); x5, xa, gg = per(five, "xg"), per(sh[ne], "xg"), per(sh[ne], "goal")
    T["xf5"], T["xa5"], T["gs"] = look(x5, "team"), look(x5, "opp"), look(xa, "opp") - look(gg, "opp")
    calc = lambda d: dict(rec=100 * d.pts.sum() / (2 * len(d)), gf=d.gf.mean(), ga=d.ga.mean(), xg5=100 * d.xf5.sum() / (d.xf5.sum() + d.xa5.sum()), xf=d.xf5.mean(), xa=d.xa5.mean(), gsax=d.gs.mean(), pp=100 * d.ppg.sum() / d.ppo.sum(), pk=100 - 100 * d.pga.sum() / d.pko.sum())
    Y = pd.DataFrame({t: calc(d) for t, d in T.groupby("team")}).T; X = pd.DataFrame({t: calc(d.tail(10)) for t, d in T.groupby("team")}).T; war = lambda c: c["war"][-1][1]; ros = {}
    for t in Y.index:
        mine = [c for c in P if c["team"] == t and c["rated"]]; best = lambda g, n: sum(sorted((war(c) for c in mine if c["G"] == g), reverse=True)[:n]); gl = [c for c in P if c["team"] == t and c["G"] == "G"]; one = max(gl, key=lambda c: c["need"][0])
        Y.loc[t, ["wF", "wD", "wG"]] = best("F", 12), best("D", 6), war(one) if one["rated"] else np.nan
        ros[t] = [dict(name=c["name"], G=c["G"], pct=c["all"][0], rank=c["all"][1], war=war(c)) for c in sorted(mine, key=lambda c: c["all"][1])]
    res = {}
    for t in Y.index:
        d = T[T.team == t]; w = int((d.pts == 2).sum()); o = int((d.pts == 1).sum()); s = {}
        for k, _, f, low in FLAT:
            q = (Y[k] * (-1 if low else 1)).dropna()
            if t not in q.index: s[k] = None; continue
            s[k] = [f.format(Y[k][t]), min(99, max(1, int(100 * (q < q[t]).mean()))), int((q > q[t]).sum()) + 1, f.format(X[k][t]) if k in X else None, None if k not in X else float((X[k][t] - Y[k][t]) * (-1 if low else 1)), float(Y[k].std(ddof=0))]
        res[t] = dict(record=f"{w}-{len(d) - w - o}-{o}", pts=int(d.pts.sum()), gp=len(d), s=s, roster=ros[t])
    pathlib.Path(out).write_text(json.dumps(dict(through=day, n=len(res), sizes=I["n"], teams=res))); print("teams", len(res), "through", day)



CSS = """*{margin:0;box-sizing:border-box}body{width:1920px;height:1080px;padding:26px 44px 20px;background:#FBF9F5;color:%(ink)s;font-family:Inter;display:flex;flex-direction:column}
.teams{display:grid;grid-template-columns:1fr 1fr;gap:20px;margin:14px 0 14px}.team{display:flex;align-items:center;height:124px;border-radius:10px;overflow:hidden;color:#fff}.team.r{flex-direction:row-reverse;text-align:right}
.art{width:170px;height:100%%;background:#fff;display:flex;align-items:center;justify-content:center;flex:none}.nm{flex:1;padding:0 26px}.nm b{display:block;font:800 46px/1.05 Inter;letter-spacing:-.03em}.nm span{font:600 22px/1.3 Inter;opacity:.92}.lead{padding:0 28px;text-align:center;font:600 18px/1.2 Inter}.lead b{display:block;font:800 60px/1 Inter;letter-spacing:-.04em}
.main{flex:1;display:grid;grid-template-columns:400px 1fr 400px;gap:34px}h3{font:800 20px/1 Inter;padding-bottom:6px;border-bottom:3px solid %(ink)s;display:flex;justify-content:space-between;align-items:baseline}h3 span{font:500 15px/1 Inter;color:%(mute)s}
.pl{display:flex;align-items:center;height:29.5px;border-top:1px solid %(ink)s1c;font:600 18px/1 Inter}.pl:first-of-type{border-top:0}.pl u{flex:1;text-decoration:none}.pl em{font:500 16px/1 Inter;color:%(mute)s;width:64px;text-align:right;margin-right:10px}.pl i{font:800 17px/25px Inter;width:46px;text-align:center;border-radius:4px}.r .pl{flex-direction:row-reverse}.r .pl u{text-align:right}.r .pl em{text-align:left;margin:0 0 0 10px}.r h3{flex-direction:row-reverse}.box{margin-bottom:12px}
.mid h3{justify-content:center;margin-top:11px}.mid h3:first-child{margin-top:0}.row{display:grid;grid-template-columns:172px 62px 62px 1fr 62px 62px 172px;align-items:center;height:51px;border-top:1px solid %(ink)s1c;text-align:center}h3+.row{border-top:0}
.row b{font:800 27px/1 Inter;letter-spacing:-.02em}.row .v{text-align:right;padding-right:14px}.row .w{text-align:left;padding-left:14px}.row small{display:block;font:500 15px/1 Inter;color:%(mute)s;margin-top:4px}.row i{font:800 23px/38px Inter;border-radius:6px}.row em{font:600 17px/1 Inter;color:%(mute)s}.row p{font:700 20px/1.1 Inter}i,em{font-style:normal!important}
.ft{font:500 15.5px/1.3 Inter;color:%(mute)s;border-top:1.5px solid %(ink)s40;padding-top:8px}"""
JS = """const {chromium}=require("playwright");(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:1920,height:1080},deviceScaleFactor:2});await p.goto("file://"+process.argv[2]);await p.evaluate(()=>document.fonts.ready);
const o=await p.evaluate(()=>[document.documentElement.scrollHeight,document.documentElement.scrollWidth,...[...document.querySelectorAll(".pl u,.row p,.nm b,h3")].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.textContent)]);console.log(JSON.stringify(o));await p.screenshot({path:process.argv[3]});await b.close()})()"""


def slide(data, a, b, out):
    import subprocess, tempfile, datetime as dt, logo_ink; from brand import masthead_html, team_logo; from card import TEAM; from career import CSS as FONT; import rating_card as RC
    J = json.loads(pathlib.Path(data).read_text()); T = {t: J["teams"][t] for t in (a, b)}; ink = {t: logo_ink.NHL[t][0] for t in T}; sh = {t: RC.ramp(ink[t]) for t in T}; day = dt.date.fromisoformat(J["through"]); nick = {t: TEAM[t] for t in T}
    val = {t: {k: T[t]["s"][k] for k, *_ in FLAT} for t in T}; wins = {t: sum(val[t][k][2] < val[o][k][2] for k, *_ in FLAT) for t, o in ((a, b), (b, a))}
    def last(k, v):
        if v[3] is None: return ""
        z = v[4] / v[5]; return f'<small>last 10: {v[3].replace("-", chr(8722))} <span style="color:{"#1B7F3B" if z > .25 else RC.RED if z < -.25 else RC.MUTE}">{chr(9650) if z > .25 else chr(9660) if z < -.25 else ""}</span></small>'       # the arrow points up when the last ten are better than the season by a quarter of the spread between teams
    side = lambda t, k, left: (lambda v: (lambda n, c, r: n + c + r if left else r + c + n)(f'<div class="{"v" if left else "w"}"><b>{v[0].replace("-", chr(8722))}</b>{last(k, v)}</div>', f'<i style="{sh[t](v[1])}">{v[1]}</i>', f"<em>{RC.nth(v[2])}</em>"))(val[t][k])
    mid = "".join(f"<h3>{h}</h3>" + "".join(f'<div class="row">{side(a, k, True)}<p>{n}</p>{side(b, k, False)}</div>' for k, n, *_ in rows) for h, rows in ROWS)
    def roster(t):
        R = T[t]["roster"]; return "".join(f'<div class="box"><h3>{h}<span>rank of {J["sizes"][g]}, percentile</span></h3>' + "".join(f'<div class="pl"><u>{p["name"]}</u><em>{RC.nth(p["rank"])}</em><i style="{sh[t](p["pct"])}">{p["pct"]}</i></div>' for p in R if p["G"] == g) + "</div>" for g, h in (("F", "Forwards"), ("D", "Defensemen"), ("G", "Goalies")))
    team = lambda t, c: f'<div class="team {c}" style="background:{ink[t]};border:2px solid {ink[t]}"><div class="art">{team_logo("nhl", t, 104, tight=True)}</div><div class="nm"><b>{nick[t]}</b><span>{T[t]["record"]}, {T[t]["pts"]} points</span></div><div class="lead">ahead in<b>{wins[t]}</b>of {len(FLAT)}</div></div>'
    html = f"""<!doctype html><meta charset=utf-8><style>{FONT}{CSS % dict(ink=RC.INK, mute=RC.MUTE)}</style><body>{masthead_html("hockey", center=f"Games through {day:%B} {day.day}, {day.year}")}
<div class="teams">{team(a, "")}{team(b, "r")}</div><div class="main"><div>{roster(a)}</div><div class="mid">{mid}</div><div class="r">{roster(b)}</div></div>
<div class="ft">Boxes are percentiles: the share of all 32 teams, or of players at his position, that rank lower. Arrows: last 10 games better or worse than the season. Roster rows add up wins above replacement. Players without enough ice time to rate aren't listed.</div></body>"""
    d = pathlib.Path(tempfile.mkdtemp()); (d / "s.html").write_text(html); (d / "s.cjs").write_text(JS); print(subprocess.run(["node", str(d / "s.cjs"), str(d / "s.html"), str(pathlib.Path(out).resolve())], capture_output=True, text=True)); print(wins)


if __name__ == "__main__":
    if sys.argv[1] == "table": table(*sys.argv[2:4])
    else: slide(*sys.argv[2:5], sys.argv[sys.argv.index("--out") + 1])
