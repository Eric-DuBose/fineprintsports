"""One-screen player rating card (4:5): where our worth model puts a skater against the league at his position, part by part. On call only; nothing here posts.

    OMP_NUM_THREADS=1 python3 nhl/players/rating_card.py nhl/players/data/rating_8476453.json --out out/rating     # about 30 seconds

Made for Eric on Dec 30 2026 ("similar to what JFresh does, but with our model, and our values, and in our style"). The words come from the JSON; every number in {braces}
and every rating is computed here: ratings from nhl/worth (season_value, on all games to date), season stats and ranks from card_facts.py. Dollars stay off.
Ranked against players at his position with 200+ five-on-five minutes this season; the power play against those with a minute or more a game of it.
"""
import argparse, json, os, pathlib, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players"), str(ROOT / "nhl/worth")]
import pandas as pd   # noqa: E402
from brand import masthead_html, team_logo   # noqa: E402
from career import CSS, INK, MUTE, RED, shoot, talk   # noqa: E402
import card_facts as CF, ratings as B   # noqa: E402

MIN_EV, MIN_UNIT = 200, 1
nth = lambda n: f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
PAPER = "#F4EFE6"


def ratings(pid):
    """{part: (goals a season against an average player, rank, players ranked, percentile)}, plus wins above replacement as "war"."""
    M = json.loads((ROOT / "nhl/worth/data/model.json").read_text()); B.load(); d = B.C.D; on = str((d.day.max() + pd.Timedelta(days=1)).date())
    W = B.season_value(on, M["weights"], M["win"]["per_goal"])
    r = B.rates(on, M["weights"]); gm = 82 * r.share; W["pp_"], W["pk_"] = (gm * r.pp * (r.ppo + r.ptouch)).reindex(W.index), (gm * r.pk * r.pkd).reindex(W.index)
    now = d[d.season == B.CUR]; W = W[W.index.isin(now.player_id)]; W = W[W.G == W.G[pid]]; W = W[now.groupby("player_id").ev.sum().reindex(W.index) >= MIN_EV * 60]; out = {}
    for k, c, use in (("war", "war", None), ("off", "offense", None), ("def", "defense", None), ("fin", "finishing", None), ("pp", "pp_", "pp"), ("pk", "pk_", "pk"), ("pen", "penalties", None)):
        q = W if use is None else W[W[use] >= MIN_UNIT]
        if pid not in q.index: out[k] = None; continue
        v = float(q[c][pid]); rank = int((q[c] > v).sum()) + 1; out[k] = (v, rank, len(q), min(99, max(1, int(100 * (q[c] < v).mean()))))
    T = pd.read_csv(ROOT / "nhl/worth/data/test_players.csv.gz"); T = T[T.player_id == pid].sort_values("i")   # what the model said before each season began
    return out, [(f"{2021 + i}-{(22 + i) % 100}", float(w)) for i, w in zip(T.i, T.war)], str(d.day.max().date())


def shade(p, col):
    """Tile color: the team's color at the top of the league, paper in the middle, red at the bottom."""
    t = (p - 50) / 50; c = col if t >= 0 else RED; a = .06 + .94 * abs(t) ** 1.3; m = [int(c[i:i + 2], 16) * a + int(PAPER[i:i + 2], 16) * (1 - a) for i in (1, 3, 5)]
    return "background:rgb(%d,%d,%d);color:%s" % (*m, "#fff" if a > .5 else INK)


def trend(H, now, col, W=1112, HT=300):
    pts = H + [("Now", now)]; L, R = 60, 60; x = lambda i: L + (W - L - R) * i / (len(pts) - 1); top = max(v for _, v in pts); y = lambda v: HT - 50 - (HT - 102) * v / top
    s = f'<svg width="{W}" height="{HT}" style="display:block"><line x1="0" x2="{W}" y1="{y(0)}" y2="{y(0)}" stroke="{INK}" stroke-opacity=".5"/><polyline points="{" ".join(f"{x(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(pts))}" fill="none" stroke="{col}" stroke-width="5" stroke-linejoin="round"/>'
    for i, (n, v) in enumerate(pts):
        last = i == len(pts) - 1
        s += f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="8" fill="{PAPER if last else col}" stroke="{col}" stroke-width="4"/><text x="{x(i):.1f}" y="{y(v) - 19:.1f}" text-anchor="middle" font-size="26" font-weight="800" fill="{col}">{v:.1f}</text><text x="{x(i):.1f}" y="{HT - 12}" text-anchor="middle" font-size="18" font-weight="600" fill="{MUTE}">{n}</text>'
    return s + "</svg>"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("facts"); ap.add_argument("--out", default="out"); A = ap.parse_args()
    D = json.loads(pathlib.Path(A.facts).read_text()); pid, col = D["id"], D["color"]; R, H, through = ratings(pid); F = CF.facts(pid); S, last = F["stats"], F["seasons"][-2]
    group = F["group"]; G = lambda v: f"{'+' if v > 0 else '−'}{abs(v):.1f} goals"
    tiles = "".join(f'<div style="{shade(R[k][3], col)}"><u>{n}</u><b>{nth(R[k][3])}</b>{G(R[k][0])}, {nth(R[k][1])} of {R[k][2]}</div>' if R[k] else f'<div class="na"><u>{n}</u><b>n/a</b>{D["none"]}</div>' for k, n in D["tiles"])
    f = {"toi": lambda v: "%d:%02d" % divmod(round(v * 60), 60), "ixg": lambda v: f"{v:.1f}", "p60": lambda v: f"{v:.2f}"}; sh = lambda k, v: f.get(k, lambda v: f"{v:.0f}")(v)
    word = {"up": "up", "down": "down", "flat": "steady", None: ""}
    head = "".join(f"<th>{n}</th>" for _, n in D["stats"]); row = lambda n, fn, c="": f'<tr class="{c}"><td>{n}</td>' + "".join(f"<td>{fn(k)}</td>" for k, _ in D["stats"]) + "</tr>"
    table = f'<table class="now"><tr><th></th>{head}</tr>' + row("This season", lambda k: sh(k, S[k]["v"]), "vals") + row(f"Rank of {F['pool']}", lambda k: nth(S[k]["rank"][0])) + row("Last 10 games", lambda k: f"{sh(k, S[k]['l10'])}<s>{word[S[k]['arrow']]}</s>") + "</table>"
    fill = dict(war=f"{R['war'][0]:.1f}", war_rank=nth(R["war"][1]), n=R["war"][2], off_rank=nth(R["off"][1]), def_rank=nth(R["def"][1]), def_goals=f"{abs(R['def'][0]):.0f}", fin_rank=nth(R["fin"][1]), pp_rank=nth(R["pp"][1]) if R["pp"] else "", p=f"{S['p']['v']:.0f}", gp=f"{F['line']['gp']:.0f}", p_rank=nth(S["p"]["rank"][0]), last_p=f"{last['p']:.0f}", last_rank=nth(last["rank"]["p"][0]), p10=f"{S['p']['l10']:.0f}", group=group)
    st = "".join(talk(h, x, **fill) for h, x in D["bottom"]); print(through, F["through"], fill, R, H)
    html = f"""<!doctype html><meta charset=utf-8><style>{CSS}h1{{font-size:62px}}.top{{margin-bottom:12px}}.hero{{margin-left:auto;text-align:right;font:500 18px/1.3 Inter;color:{MUTE}}}.hero b{{display:block;font:800 84px/1 Inter;letter-spacing:-.05em;color:{col}}}.hero u{{display:block;text-decoration:none;font:700 20px/1.3 Inter;color:{INK}}}
.ct p{{font:500 19px/1.3 Inter;color:{INK};margin-top:4px}}.tiles{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;padding:4px 0 18px}}.tiles div{{padding:20px 20px 21px;border-radius:6px;font:600 19px/1.25 Inter}}.tiles u{{display:block;text-decoration:none;font:700 22px/1.2 Inter}}.tiles b{{display:block;font:800 62px/1.08 Inter;letter-spacing:-.04em}}.tiles .na{{border:1.5px solid {INK}55}}.tiles .na b{{color:{MUTE}}}
.now{{width:100%;border-collapse:collapse;table-layout:fixed;margin-bottom:16px}}.now th{{font:700 17px/1.2 Inter;color:{MUTE};padding:0 6px 4px;text-align:center}}.now td{{font:600 20px/1.2 Inter;text-align:center;padding:5px 6px;border-top:1px solid {INK}30;white-space:nowrap}}.now td:first-child{{text-align:left;padding-left:0;font-weight:700;font-size:19px}}.now .vals td{{font-weight:800;font-size:36px;letter-spacing:-.03em;color:{col}}}.now .vals td:first-child{{font-size:19px;letter-spacing:0;color:{INK}}}.now s{{text-decoration:none;font-size:16px;font-weight:500;color:{MUTE};margin-left:7px}}
.st div{{font-size:20px}}.st b{{font-size:25px}}</style><body>{masthead_html("hockey", center=D["center"])}
<div class="top">{team_logo("nhl", D["team"], 112, tight=True)}<div><h1 style="color:{col}">{D["title"]}</h1><div class="deck">{D["deck"].format(**fill)}</div></div><div class="hero"><b>{nth(R["war"][3])}</b><u>percentile overall</u>{fill["war_rank"]} of {R["war"][2]} {group}</div></div>
<div class="ct">{D["tiles_title"]}<p>{D["tiles_note"]}</p></div><div class="tiles">{tiles}</div>
<div class="ct">{D["now_title"]}</div>{table}
<div class="ct">{D["trend_title"]}</div>{trend(H, R["war"][0], col)}
<div class="st">{st}</div></body>"""
    shoot(html, f"{A.out}/{D['slug']}-rating-card.png")
