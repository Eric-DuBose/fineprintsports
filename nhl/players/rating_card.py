"""One-screen player rating card (4:5): where our worth model puts a skater against the league at his position, part by part. On call only; nothing here posts.

    OMP_NUM_THREADS=1 python3 nhl/players/rating_card.py nhl/players/data/rating_8476453.json --out out/rating     # about 30 seconds

Made for Eric on Dec 30 2026 ("similar to what JFresh does, but with our model, and our values, and in our style"). The words come from the JSON; every number in {braces}
and every rating is computed here: ratings from nhl/worth (season_value, on all games to date), season stats and ranks from card_facts.py, the skill grid from skills.py.
Dollars stay off. One color scale on every card: blue is good, red is bad, whatever the team. "photo" in the JSON (a file kept out of the public repo) replaces the logo panel.
Ranked against players at his position with 200+ five-on-five minutes this season; the power play against those with a minute or more a game of it.
"""
import argparse, json, os, pathlib, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players"), str(ROOT / "nhl/worth")]
import pandas as pd   # noqa: E402
from brand import masthead_html, team_logo   # noqa: E402
from career import CSS, INK, MUTE, shoot   # noqa: E402
import card_facts as CF, ratings as B, skills as SK   # noqa: E402

MIN_EV, MIN_UNIT = 200, 1
nth = lambda n: f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
BLUE, MID, RED = "#0B4EA2", "#E9E3D8", "#C0311E"


def rated(on, M, pid):
    """Every player at his position with enough five-on-five time in the latest season before this date, valued on the games before it."""
    d = B.C.D; W = B.season_value(on, M["weights"], M["win"]["per_goal"]); r = B.rates(on, M["weights"]); gm = 82 * r.share
    W["pp_"], W["pk_"] = (gm * r.pp * (r.ppo + r.ptouch)).reindex(W.index), (gm * r.pk * r.pkd).reindex(W.index); d = d[d.day < on]; now = d[d.season == d.season.max()]
    W = W[W.index.isin(now.player_id)]; W = W[W.G == W.G[pid]]; return W[now.groupby("player_id").ev.sum().reindex(W.index) >= MIN_EV * 60]


def place(q, pid):
    v = float(q[pid]); return v, int((q > v).sum()) + 1, len(q), min(99, max(1, int(100 * (q < v).mean())))


def ratings(pid):
    """{part: (goals a season against an average player, rank, players ranked, percentile)}, wins above replacement as "war", [(season, {part: percentile})] and [(season, wins)] going into each year."""
    M = json.loads((ROOT / "nhl/worth/data/model.json").read_text()); B.load(); d = B.C.D; out = {}; W = rated(str((d.day.max() + pd.Timedelta(days=1)).date()), M, pid)
    for k, c, use in (("war", "war", None), ("off", "offense", None), ("def", "defense", None), ("fin", "finishing", None), ("pp", "pp_", "pp"), ("pk", "pk_", "pk"), ("pen", "penalties", None)):
        q = W if use is None else W[W[use] >= MIN_UNIT]; out[k] = place(q[c], pid) if pid in q.index else None
    H = []
    for s in sorted(d.season.unique())[1:]:
        q = rated(str(d[d.season == s].day.min().date()), M, pid)
        if pid in q.index: H.append((f"{s // 10000}-{s % 100:02d}", {k: place(q[c], pid)[3] for k, c in (("war", "war"), ("off", "offense"), ("def", "defense"))}))
    T = pd.read_csv(ROOT / "nhl/worth/data/test_players.csv.gz"); T = T[T.player_id == pid].sort_values("i")   # wins as the model had them before each season, weights fitted without that season
    return out, H, [(f"{2021 + i}-{(22 + i) % 100}", float(w)) for i, w in zip(T.i, T.war)], str(d.day.max().date())


def shade(p):
    t = (p - 50) / 50; c = BLUE if t >= 0 else RED; a = abs(t) ** 1.15; m = [int(c[i:i + 2], 16) * a + int(MID[i:i + 2], 16) * (1 - a) for i in (1, 3, 5)]
    return "background:rgb(%d,%d,%d);color:%s" % (*m, "#fff" if a > .52 else INK)


def trend(lines, top=100, f="{:.0f}", W=540, HT=258):
    """lines: [(name, color, [(season, value)])] from zero to top, value above each point, the last one open."""
    L, R, T, Bt = 34, 30, 38, 42; n = len(lines[0][2]); x = lambda i: L + (W - L - R) * i / (n - 1); y = lambda v: T + (HT - T - Bt) * (top - v) / top
    s = f'<svg width="{W}" height="{HT}" style="display:block">' + "".join(f'<line x1="0" x2="{W}" y1="{y(v)}" y2="{y(v)}" stroke="{INK}" stroke-opacity="{o}"/>' for v, o in ((0, .45), (top / 2, .16), (top, .16)))
    for name, c, pts in lines:
        s += f'<polyline points="{" ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(pts))}" fill="none" stroke="{c}" stroke-width="4.5" stroke-linejoin="round"/>'
        for i, (_, v) in enumerate(pts): s += f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="6.5" fill="{"#fff" if i == n - 1 else c}" stroke="{c}" stroke-width="3.5"/><text x="{x(i):.1f}" y="{y(v) - 14:.1f}" text-anchor="middle" font-size="20" font-weight="800" fill="{c}">{f.format(v)}</text>'
    return s + "".join(f'<text x="{x(i):.1f}" y="{HT - 14}" text-anchor="middle" font-size="16" font-weight="600" fill="{MUTE}">{k}</text>' for i, (k, _) in enumerate(lines[0][2])) + "</svg>"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("facts"); ap.add_argument("--out", default="out"); A = ap.parse_args()
    D = json.loads(pathlib.Path(A.facts).read_text()); pid, col = D["id"], D["color"]; R, H, wins, through = ratings(pid); F = CF.facts(pid); S = F["stats"]; group = F["group"]; K, pool = SK.skills(pid, group)
    print(through, F["through"], R, H, wins, K, pool, sep="\n"); assert pool == int(F["pool"]), "the grid and the season line rank against different groups"
    tile = lambda k, n: f'<div style="{shade(R[k][3])}"><u>{n}</u><b>{R[k][3]}</b>{nth(R[k][1])} of {R[k][2]}</div>' if R[k] else f'<div class="na"><u>{n}</u><b>n/a</b>{D["none"]}</div>'
    f = {"toi": lambda v: "%d:%02d" % divmod(round(v * 60), 60), "ixg": lambda v: f"{v:.1f}", "p60": lambda v: f"{v:.2f}"}; sh = lambda k, v: f.get(k, lambda v: f"{v:.0f}")(v); word = {"up": "up", "down": "down", "flat": "steady", None: ""}
    line = "".join(f'<div><u>{n}</u><b>{sh(k, S[k]["v"])}</b>{nth(S[k]["rank"][0])}<br>Last 10: {sh(k, S[k]["l10"])}, {word[S[k]["arrow"]]}</div>' for k, n in D["stats"])
    val = lambda k: (f"{K[k][0]:+.2f}" if abs(K[k][0]) >= .005 else "0.00").replace("-", "\u2212") if k == "fin" else f"{K[k][0]:.0f}%" if k == "xgs" else f"{K[k][0]:.2f}"
    grid = "".join(f"<div><h3>{h}</h3><table>" + "".join(f'<tr><td>{n}</td><td>{val(k)}</td><td><i style="{shade(K[k][1])}">{K[k][1]}</i></td></tr>' for k, n in rows) + "</table></div>" for h, rows in D["skills"])
    hist = lambda k: [(s, p[k]) for s, p in H] + [("Now", R[k][3])]; pic = D.get("photo"); art = f'<img class="ph" src="{pathlib.Path(pic).resolve().as_uri()}">' if pic else team_logo("nhl", D["team"], 158, tight=True)
    html = f"""<!doctype html><meta charset=utf-8><style>{CSS}body{{background:#FBF9F5}}
.hero{{display:flex;height:248px;margin:18px 0 26px;border-radius:10px;overflow:hidden;background:{col};color:#fff}}.art{{width:290px;background:#fff;border:2px solid {col};border-radius:10px 0 0 10px;display:flex;align-items:center;justify-content:center;flex:none}}.ph{{width:100%;height:100%;object-fit:cover;object-position:top}}
.who{{flex:1;padding:30px 0 0 32px}}.who h1{{font-size:70px;line-height:.98;white-space:pre-line}}.who p{{font:600 21px/1.3 Inter;margin-top:13px;opacity:.9}}.all{{width:232px;text-align:center;padding-top:22px;font:600 19px/1.3 Inter;border-left:1px solid #ffffff40;margin:20px 0}}.all{{padding-top:2px}}.all b{{display:block;font:800 124px/1 Inter;letter-spacing:-.05em}}.all u{{text-decoration:none;font-weight:700;font-size:21px}}
h2{{font:800 24px/1.2 Inter;letter-spacing:-.015em;margin-bottom:10px}}h2 span{{font:500 19px/1.2 Inter;letter-spacing:0;color:{MUTE};margin-left:6px}}u{{text-decoration:none;display:block}}
.tiles{{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-bottom:28px}}.tiles div{{padding:13px 4px 14px;border-radius:8px;text-align:center;font:600 17px/1.2 Inter}}.tiles u{{font:700 18px/1.2 Inter;height:44px;display:flex;align-items:center;justify-content:center}}.tiles b{{display:block;font:800 68px/1.1 Inter;letter-spacing:-.04em}}.tiles .na{{background:#EFEBE3;color:{MUTE}}}
.line{{display:grid;grid-template-columns:repeat(6,1fr);margin-bottom:27px;background:#fff;border:1.5px solid {INK}26;border-radius:8px;padding:12px 0}}.line div{{text-align:center;font:600 16.5px/1.35 Inter;color:{MUTE};border-left:1.5px solid {INK}1c}}.line div:first-child{{border:0}}.line u{{font:700 18px/1.2 Inter;color:{INK}}}.line b{{display:block;font:800 44px/1.15 Inter;letter-spacing:-.035em;color:{INK}}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:30px;margin-bottom:30px}}h3{{font:800 20px/1 Inter;padding-bottom:8px;border-bottom:3px solid {INK}}}.grid td{{font:600 20px/1 Inter;padding:4px 0;border-top:1px solid {INK}20;text-align:right}}.grid tr:first-child td{{border-top:0}}.grid td:first-child{{text-align:left;width:auto;font-size:19.5px;font-weight:500;white-space:nowrap}}.grid td:nth-child(2){{width:64px;padding-right:12px}}.grid td:nth-child(3){{width:58px}}.grid i{{display:block;font:800 21px/40px Inter;text-align:center;border-radius:5px}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:32px}}</style><body>{masthead_html("hockey", center=D["center"])}
<div class="hero"><div class="art">{art}</div><div class="who"><h1>{D["title"]}</h1><p>{D["deck"]}</p></div><div class="all"><u>Overall</u><b>{R["war"][3]}</b>{nth(R["war"][1])} of {R["war"][2]} {group}</div></div>
<h2>{D["tiles_title"]}</h2><div class="tiles">{"".join(tile(k, n) for k, n in D["tiles"])}</div>
<h2>{D["now_title"].format(pool=pool)}</h2><div class="line">{line}</div>
<h2>{D["grid_title"]}</h2><div class="grid">{grid}</div>
<div class="two"><div><h2>{D["trend_title"]}</h2>{trend([("Wins", INK, wins + [("Now", R["war"][0])])], top=6, f="{:.1f}")}</div><div><h2 style="color:{BLUE}">Offense <span style="margin:0 2px">vs</span> <em style="color:{RED};font-style:normal">defense</em> <span>5-on-5 percentile</span></h2>{trend([("Offense", BLUE, hist("off")), ("Defense", RED, hist("def"))])}</div></div></body>"""
    shoot(html, f"{A.out}/{D['slug']}-rating-card.png")
