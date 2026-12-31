"""One-screen player rating card (4:5): where our worth model puts a player against the league at his position, part by part. On call only; nothing here posts.

    OMP_NUM_THREADS=1 python3 nhl/players/rating_card.py nhl/players/data/rating_8476453.json --out out/rating     # about 45 seconds

Made for Eric on Dec 30 2026 ("similar to what JFresh does, but with our model, and our values, and in our style"). The words come from the JSON; every number in {braces}
and every rating is computed here: ratings from nhl/worth (season_value, on all games to date), season stats and ranks from card_facts.py, the skill grid from skills.py,
which picks the six blocks from the player's job. Goalies get their own version (goalie_skills.py). The boxes run from the team's color (best) to a pale tint of it (worst), as Eric asked. "photo" in the JSON (a file kept out of the public repo) replaces the logo panel.
Every rank is among players at his position with 200+ five-on-five minutes this season, one group for the whole card (Eric, Dec 30: say its size once). Power play rates
leave out those with under a minute a game of it. data/private/edge_<id>.json (never committed) holds the NHL's own tracking numbers and percentiles, copied by hand from its EDGE feed on the date given:
get Rights and Compliance's OK before a card with them is posted. Contract value: worth.py's price of a win and 20% maximum, put on each season's own cap.
"""
import argparse, json, os, pathlib, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players"), str(ROOT / "nhl/worth"), str(ROOT / "nhl/contracts")]
import pandas as pd   # noqa: E402
from brand import masthead_html, team_logo   # noqa: E402
from career import CSS, INK, MUTE, shoot   # noqa: E402
import card_facts as CF, card_guide as CG, goalie_skills as GS, parts as VP, ratings as B, resign as RS, skills as SK   # noqa: E402

MIN_EV = 200
full = lambda s: f"{s // 10000 % 100}-{s % 100:02d}"
nth = lambda n: f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
signed = lambda v: f"{v + 0.:+.1f}".replace("-", "\u2212") if abs(v) >= .05 else "0.0"
BLUE, RED = "#0B4EA2", "#C0311E"
FIVE = [("offense", "Offense"), ("passing", "Passing"), ("finishing", "Finishing"), ("defense", "Defense"), ("transition", "Transition")]
FOUR = [("offense", "Offense"), ("touch", "Pass + finish"), ("defense", "Defense"), ("transition", "Transition")]   # defensemen: neither half predicts on its own (Model Reviewer, Dec 31 2026), so one box, goals only
REST = [("penalties", "Penalties"), ("pp_", "Power play"), ("pk_", "Penalty kill")]
STATS = [("g", "Goals"), ("a", "Assists"), ("p", "Points"), ("p60", "Points per 60"), ("ixg", "Expected goals"), ("toi", "Ice time")]
PLAIN = f"background:#fff;color:{INK};box-shadow:inset 0 0 0 1.5px {INK}55"
TITLES = {False: ("How he rates <span>percentile, goals added a season against an average player, and rank</span>", "Skill by skill <span>this season only, with percentile. Darker is better, outlined is neither good nor bad.</span>"),
          True: ("Where he stops them <span>percentile, save percentage or goals saved per 100 shots, and rank</span>", "Skill by skill <span>this season only, with percentile. Darker is better, outlined is neither good nor bad.</span>")}
GOALIE = ".tiles{grid-template-columns:repeat(5,1fr)!important}.grid i{line-height:46px!important}"


def place(q, pid):
    v = float(q[pid]); return v, int((q > v).sum()) + 1, len(q), min(99, max(1, int(100 * (q < v).mean())))


def ratings(pid):
    """parts: {part: (goals a season against an average player, rank, players ranked, percentile)}, with wins above replacement as "war"; the pool of ids they are ranked in;
    and what the model said after each season: 5-on-5 percentiles, wins, and (worth, paid) in $M. The last season is the one being played, so far."""
    M = json.loads((ROOT / "nhl/worth/data/model.json").read_text()); B.load(); d = B.C.D; seasons = sorted(d.season.unique()); W = VP.now(str((d.day.max() + pd.Timedelta(days=1)).date())); W = W[W.G == W.G[pid]]
    out = {k: place(W[k], pid) for k in ["war", *VP.PARTS]}; out["pk_"] = out["pk_"] if W.pk[pid] >= 1 else None; out["pp_"] = out["pp_"] if W.pp[pid] >= 1 else None
    H = pd.read_csv(VP.SEASONS); H = H[H.G == W.G[pid]].set_index("player_id"); H = [(full(s), {k: place(h[k], pid)[3] for k in ("offense", "defense")}) for s, h in H.groupby("season")]
    wins, cost = money(pid, seasons, out["war"][0], M); assert [k for k, _ in H] == [k for k, _ in wins[:-1]], "a season is missing"; H.append((full(seasons[-1]), {k: out[k][3] for k in ("offense", "defense")}))
    return dict(parts=out, total=float(W["all"][pid]), pool=W.index, table=W, percentiles=H, wins=wins, cost=cost, games=d[d.season == B.CUR], through=str(d.day.max().date()))


def money(pid, seasons, war, M):
    """Wins above replacement after each season, and (season, worth, paid) in $M at that season's cap. The last season is the one being played."""
    T = pd.read_csv(ROOT / "nhl/worth/data/test_players.csv.gz"); T = T[T.player_id == pid].sort_values("i"); wins = [(full(seasons[int(i) - 1]), float(w)) for i, w in zip(T.i, T.war)] + [(full(seasons[-1]), war)]
    k = pd.concat([pd.read_csv(ROOT / "nhl/contracts" / f) for f in ("contracts.csv", "signings.csv")]).query("player_id == @pid and aav == aav"); cost = []
    for s, (n, w) in zip(seasons, wins):
        y = s // 10000; cap = RS.ceiling(y, RS.PAST | RS.NOW); c = k[(k.start <= y) & (y < k.start + k.years)].sort_values("start"); assert len(c), f"no contract on file for {n}"
        cost.append((n, float(min(cap * (RS.FLOOR / RS.NOW[2026] + M["price"]["share"] * max(w, 0)), RS.MAX_SHARE * cap)), float(c.aav.iloc[-1])))
    return wins, cost


def goalie(pid):
    """The same for a goalie: one rating, ranked among those with ten or more games this season."""
    M = json.loads((ROOT / "nhl/worth/data/model.json").read_text()); B.load(); d = B.C.D; seasons = sorted(d.season.unique()); K, T = GS.skills(pid); W = B.season_value(str((d.day.max() + pd.Timedelta(days=1)).date()), M["weights"], M["win"]["per_goal"]); W = W[(W.G == "G") & W.index.isin(T.index)]
    war = place(W.war, pid); wins, cost = money(pid, seasons, war[0], M); return dict(parts=dict(war=war), pool=W.index, wins=wins, cost=cost, saved=[(full(s), v) for s, v in GS.saved(pid)], through=str(d.day.max().date())), K


def formats(G):
    """{stat: how its number is printed}; anything not here gets two decimals."""
    clock = CG.clock; sign = lambda v: (f"{v:+.2f}" if abs(v) >= .005 else "0.00").replace("-", "\u2212")
    fmt = {"toi": clock, "pptoi": clock, "g": "{:.0f}".format, "a": "{:.0f}".format, "p": "{:.0f}".format, "ixg": "{:.1f}".format, "xgs": "{:.1f}%".format, "oz": "{:.1f}%".format, "qual": "{:.1f}%".format, "evtoi": clock, "rel": lambda v: (f"{v:+.0f}" if abs(v) >= .5 else "0").replace("-", "\u2212"), "lift60": lambda v: (f"{v:+.2f}" if abs(v) >= .005 else "0.00").replace("-", "\u2212"), **{k: "{:.1f}%".format for k in ("ptshare", "mine5", "ppshare", "pkshare")}, "pktoi": clock, "speed": "{:.1f}".format, "att60": "{:.1f}".format, "sa60": "{:.1f}".format, "shot": "{:.1f}".format, "bursts": "{:.0f}".format, "miles60": "{:.1f}".format, "fin": sign}
    if G: fmt = {k: (lambda v: f"{v:.3f}".lstrip("0")) for k in ("hqsv", "svp", "pksv", "mid", "inner", "long")} | {k: "{:.0f}%".format for k in ("good", "bad", "steal")} | {k: "{:,.0f}".format for k in ("starts", "gp", "w", "so", "sv", "min")} | dict(xgps="{:.1f}%".format, gsae60=sign, ev=sign, rebgsa=sign, easy=sign, sa60="{:.1f}".format, gsae=lambda v: f"{v:+.1f}".replace("-", "\u2212"), sup="{:.1f}".format)
    return fmt


def ramp(team):
    """The colors of the boxes: the team's own color at 99, fading evenly to a pale tint of it at 1 (Eric, Dec 30 2026). Text is white wherever that is easy to read."""
    rgb = [int(team[i:i + 2], 16) for i in (1, 3, 5)]; lin = lambda v: (v / 255 / 12.92) if v / 255 <= .04045 else ((v / 255 + .055) / 1.055) ** 2.4
    def shade(p):
        a = .07 + .93 * p / 99; m = [round(c * a + w * (1 - a)) for c, w in zip(rgb, (255, 255, 255))]; y = sum(k * lin(v) for k, v in zip((.2126, .7152, .0722), m)); return f"background:rgb({m[0]},{m[1]},{m[2]});color:{'#fff' if 1.05 / (y + .05) > 3.8 else INK}"
    return shade


def season(x, HT, k):
    """The year a season ended under a chart, 26-27 as 27 (Eric, Dec 31 2026: easier to read), with a tick up to the axis."""
    return f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{HT - 34}" y2="{HT - 27}" stroke="{INK}" stroke-width="2"/><text x="{x:.1f}" y="{HT - 8}" text-anchor="middle" font-size="19" font-weight="700" fill="{INK}">{k[-2:]}</text>'


def trend(lines, top, f="{:.0f}", grid=(), over=None, W=350, HT=222, lo=0):
    """lines: [(color, [(season, value)])] from lo (zero or below) to top, value beside each point; with "over" (text), the text above and the value below; the last point, the season being played, is open."""
    L, R, T, Bt = 21, 24, 34, 34; n = len(lines[0][1]); x = lambda i: L + (W - L - R) * i / (n - 1) if n > 1 else W / 2; y = lambda v: T + (HT - T - Bt) * (top - v) / (top - lo)
    if over is None and len(lines) > 1:                     # room under the lowest points for a number that has to sit below its point
        H = HT - T - Bt
        for _ in range(2): lo = min([lo] + [(v * H - 29 * top) / (H - 29) for m, (_, p) in enumerate(lines) for i, (_, v) in enumerate(p) if (0 < i < len(p) - 1 and v < min(p[i - 1][1], p[i + 1][1])) or any((o[i][1] > v or (o[i][1] == v and j < m)) and y(v) - y(o[i][1]) < 60 for j, (_, o) in enumerate(lines))])
    s = f'<svg width="{W}" height="{HT}" style="display:block;overflow:visible"><line x1="0" x2="{W}" y1="{y(0)}" y2="{y(0)}" stroke="{INK}" stroke-opacity=".45"/>' + "".join(f'<line x1="0" x2="{W}" y1="{y(v)}" y2="{y(v)}" stroke="{INK}" stroke-opacity=".15"/>' for v in grid)
    for m, (c, pts) in enumerate(lines):
        V = [v for _, v in pts]; s += f'<polyline points="{" ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(V))}" fill="none" stroke="{c}" stroke-width="4" stroke-linejoin="round"/>'
        for i, v in enumerate(V): s += f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="5.5" fill="{"#fff" if i == n - 1 else c}" stroke="{c}" stroke-width="3"/>'
        for i, v in enumerate(V):
            dip = 0 < i < n - 1 and min(y(v) - y(V[i - 1]), y(v) - y(V[i + 1])) > 14; near = [y(v) - y(o[i][1]) for j, (_, o) in enumerate(lines) if o[i][1] > v or (o[i][1] == v and j < m)]; under = (dip and (len(lines) > 1 or y(v) + 30 < HT - 34)) or any(q < 60 for q in near)   # a label sits under its point at the bottom of a dip, or when the other line is just above
            word = lambda dy, t, size, col: f'<text x="{x(i):.1f}" y="{y(v) + dy:.1f}" text-anchor="middle" font-size="{size}" font-weight="800" fill="{col}" stroke="#FBF9F5" stroke-width="5" paint-order="stroke" stroke-linejoin="round">{t}</text>'; t = f.format(v + 0.).replace("-", chr(8722)); t = t.replace(chr(8722), "") if not t.strip(chr(8722) + "0.%") else t; small = 14 if over and any(len(k) > 6 or k[0] != "$" for k in over) and min(V) < 0 else 15.5
            s += (word(42 if dip else 28, t, small + .5, c) + word(24 if dip else -13, over[i], small, INK) if over else word(26 if under else -13, t, 18, c))
    return s + "".join(season(x(i), HT, k) for i, (k, _) in enumerate(lines[0][1])) + "</svg>"


def value(rows, W=350, HT=222):
    """Worth minus pay, written as the subtraction it is, dollars first (Eric, Dec 31 2026). rows: [(season, worth $M, paid $M, worth %, paid %)], percents of that season's cap.
    The gap between the two lines is shaded, and the figures under it line up with the seasons: worth, paid, the surplus, and the same gap as a share of the cap."""
    n = len(rows); L = 76; col = (W - L) / n; x = lambda i: L + col * (i + .5); step = 23; low = HT - 4 * step - 8; T, B = 4, low - 23; top = max(v for r in rows for v in r[1:3] if v is not None) * 1.04; y = lambda v: T + (B - T) * (top - v) / top; DOWN = RED
    P = lambda j: [None if r[j] is None else (x(i), y(r[j])) for i, r in enumerate(rows)]; pts = lambda q: " ".join(f"{a:.1f},{b:.1f}" for a, b in q)
    s = f'<svg width="{W}" height="{HT}" style="display:block;overflow:visible"><line x1="{L}" x2="{W}" y1="{B}" y2="{B}" stroke="{INK}" stroke-opacity=".45"/>'
    for (a, b), (r, q) in zip(zip(rows, rows[1:]), zip(zip(P(1), P(1)[1:]), zip(P(2), P(2)[1:]))):   # the gap, blue where he is worth more than he is paid and red where he is not, cut where the lines cross
        if a[2] is None or b[2] is None: continue
        d, e = a[1] - a[2], b[1] - b[2]; cut = [0, 1] if d * e >= 0 else [0, d / (d - e), 1]; at = lambda seg, t: (seg[0][0] + t * (seg[1][0] - seg[0][0]), seg[0][1] + t * (seg[1][1] - seg[0][1]))
        for u, v in zip(cut, cut[1:]): s += f'<polygon points="{pts([at(r, u), at(r, v), at(q, v), at(q, u)])}" fill="{BLUE if d + (e - d) * (u + v) / 2 >= 0 else DOWN}" fill-opacity=".2"/>'
    for c, j in ((INK, 2), (BLUE, 1)): s += "".join(f'<polyline points="{pts([u, v])}" fill="none" stroke="{c}" stroke-width="3.5" stroke-linecap="round"/>' for u, v in zip(P(j), P(j)[1:]) if u and v) + "".join(f'<circle cx="{q[0]:.1f}" cy="{q[1]:.1f}" r="4.5" fill="{"#fff" if i == n - 1 else c}" stroke="{c}" stroke-width="2.5"/>' for i, q in enumerate(P(j)) if q)
    pc = lambda v: f"{abs(v) + 1e-9:.1f}"; sg = lambda v: "\u2212" if v <= -.05 else ""; word = lambda a, h, t, c, k=800, an="middle", z=15.5: f'<text x="{a:.1f}" y="{h:.1f}" text-anchor="{an}" font-size="{z}" font-weight="{k}" fill="{c}" letter-spacing="-.4">{t}</text>'
    row = lambda k: low + step * (k + 1) - 4; s += word(0, row(0), "Worth $M", BLUE, an="start") + word(0, row(1), "\u2212 Paid $M", INK, an="start") + f'<line x1="0" x2="{W}" y1="{row(1) + 6}" y2="{row(1) + 6}" stroke="{INK}" stroke-width="1.5"/>' + word(0, row(2), "= Surplus", INK, 900, "start") + word(0, row(3), "or % cap", INK, 900, "start")
    for i, (k, w, p, wc, pc_) in enumerate(rows):
        if p is None: s += f'<text x="{x(i):.1f}" y="{B + 17}" text-anchor="middle" font-size="17" font-weight="700" fill="{INK}">{k[-2:]}</text>' + word(x(i), row(0), pc(w), BLUE) + "".join(word(x(i), row(j), "n/a", MUTE, 600) for j in (1, 2, 3)); continue
        left = lambda a, b: round(round(a + 1e-9, 1) - round(b + 1e-9, 1), 1); g, h = left(w, p), left(wc, pc_); c = DOWN if g < 0 else INK; s += f'<text x="{x(i):.1f}" y="{B + 17}" text-anchor="middle" font-size="17" font-weight="700" fill="{INK}">{k[-2:]}</text>' + word(x(i), row(0), pc(w), BLUE) + word(x(i), row(1), pc(p), INK) + word(x(i), row(2), sg(g) + pc(g), c, 900) + word(x(i), row(3), sg(h) + pc(h), DOWN if h < 0 else INK, 900)
    return s + "</svg>"


# the condensed card's best and worst skills: playing time isn't a skill, two versions of one skill count once, and a name has to stand without its block's heading
TIME = {"evtoi", "pptoi", "ppshare", "pktoi", "pkshare", "starts", "gp"}
SAME = {"a5": "a160", "g5": "gx60", "linexg60": "lift60", "bursts": "speed", "xgs": "xgnet", "xga60": "xgnet", "xgf60": "xgnet"}
ALONE = dict(g5="5-on-5 goals", a5="5-on-5 first assists", lift60="Linemates' lift", xga60="5-on-5 xG against", xgf60="5-on-5 xG for", ppg60="Power-play goals", ppa160="Power-play assists", ppix60="Power-play xG", pkxa60="Penalty-kill xG against", pkga60="Penalty-kill goals against", pkxf60="Penalty-kill xG for", ptshare="Point on team's goals",
             otk60="Off.-zone takeaways", dtk60="Def.-zone takeaways", ogive60="Off.-zone giveaways", dgive60="Def.-zone giveaways", ga60="5-on-5 goals against", sa60="5-on-5 shots against", hqa60="Top chances allowed", speed="Top speed", bursts="Bursts over 20 mph", shot="Shot speed", miles60="Miles skated", gaa="Goals-against avg.", ev="5-on-5 saves", steal="Starts he stole", hitt60="Avoiding hits", pt60="Avoiding penalties", reb60="Rebound control", bad="Avoiding bad starts")


def extremes(blocks, K, plain, n=3):
    """The n best and n worst skills on the full card, by percentile: [(name, percentile)] twice, worst first in the second. No skill is in both."""
    seen, out = set(), []
    for k, name in sorted((x for _, rows in blocks for x in rows), key=lambda x: -(K[x[0]][1] if K[x[0]] else 0)):
        if K[k] and k not in plain and k not in TIME: out.append((SAME.get(k, k), ALONE.get(k, name), K[k][1]))
    pick = lambda L: [(a, p) for f, a, p in L if not (f in seen or seen.add(f))][:n]; best = pick(out); seen = {f for f, a, _ in out if a in {x for x, _ in best}}; return best, pick(out[::-1])


# the condensed card's skills: the same nine in the same spots for every skater, so two cards can be read against each other (Eric, Dec 31 2026). None depends on playing special teams.
NINE = [("Shooting", [("att60", "Shots taken"), ("qual", "Shot quality"), ("fin", "Goals vs. xG")]), ("Creating", [("a160", "First assists"), ("lift60", "Linemates' lift"), ("xgf60", "Team xG")]), ("Speed, defense", [("speed", "Top speed"), ("give60", "Giveaways"), ("xga60", "xG against")])]
NINE_G = [("Stopping", [("gsae60", "Saved vs. xG"), ("hqsv", "Top chances"), ("svp", "Save %")]), ("Situations", [("ev", "5-on-5"), ("pksv", "Penalty kill"), ("reb60", "Rebounds")]), ("Starts", [("good", "Good starts"), ("bad", "Bad starts"), ("steal", "Stolen starts")])]


PHONE = f""".card{{padding:18px 24px 11px!important}}.mh{{padding-bottom:6px!important}}.ft{{padding-top:6px!important;font-size:14px!important}}
.hero{{display:flex;align-items:center;margin:9px 0 8px;border-radius:8px;overflow:hidden;color:#fff;height:82px;flex:none}}.art img{{max-width:78px!important;height:auto!important;max-height:68px}}.art{{width:88px;height:100%;background:#fff;display:flex;align-items:center;justify-content:center;flex:none}}
.who{{flex:1;padding-left:13px}}.who b{{display:block;font:800 27px/1.1 Inter;letter-spacing:-.035em;white-space:nowrap}}.who span{{font:600 14px/1.25 Inter;display:block;margin-top:3px}}.all{{width:104px;text-align:center;font:600 14px/1.1 Inter}}.all b{{display:block;font:800 50px/1 Inter;letter-spacing:-.05em}}
.ts{{display:flex;flex-direction:column;gap:6px;margin-bottom:8px}}.ts section{{display:flex;gap:6px}}.ts section div{{flex:1 1 0;min-width:0;border-radius:6px;text-align:center;padding:4px 0 5px;font:600 14px/1.12 Inter}}.ts u{{text-decoration:none;display:block;font-weight:700;font-size:14.5px}}.ts b{{display:block;font:800 31px/1.02 Inter;letter-spacing:-.04em}}.ts .na{{background:#EFEBE3;color:{MUTE}}}
.ln{{display:flex;text-align:center;font:600 13.5px/1.12 Inter;color:{MUTE};background:#fff;border:1.5px solid {INK}26;border-radius:6px;padding:5px 0;margin-bottom:9px}}.ln div{{flex:1}}.ln b{{display:block;font:800 22px/1.1 Inter;letter-spacing:-.03em;color:{INK}}}
.sk,.tr{{display:grid;grid-template-columns:1fr 1fr;gap:0 20px;margin-bottom:8px}}.card h3{{font:800 15px/1 Inter;padding-bottom:4px;border-bottom:2px solid {INK};margin-bottom:3px}}.sk p{{display:flex;justify-content:space-between;align-items:center;font:500 14.5px/1 Inter;margin-bottom:2px;white-space:nowrap}}.sk i{{font:800 14px/18px Inter;width:32px;text-align:center;border-radius:4px;flex:none;font-style:normal}}
.sk.n{{grid-template-columns:repeat(3,1fr);gap:0 16px}}.sub{{display:flex;align-items:center;justify-content:space-between;font:600 14px/1.1 Inter;border-top:2px solid {INK};padding-top:5px;white-space:nowrap}}.sub b{{font:800 25px/1.08 Inter;letter-spacing:-.045em;margin-left:5px}}.sub span{{display:block;text-align:right}}.sub>i{{font:700 22px/1 Inter;font-style:normal}}"""


def phone(D, rows, line, skill, charts, note, war, n, group, deal, worth, paid, art, out):
    """The condensed version: overall, the same boxes as the full card, his season, nine skills, two charts by season, and this season's worth minus pay.
    Eric, Dec 31 2026: as much detail as JFresh's card at phone size. His labels come to about 8 points on a phone; ours are 13 px or more, about 9.5 points. visual.cards fails smaller text, but not text inside a scaled chart."""
    from visual.cards import render, shell; from visual.platforms import CARD_TALL
    size = CARD_TALL | dict(min_font=13); k, w, p, t = deal; w, p = round(w + 1e-9, 1), None if p is None else round(p + 1e-9, 1); up = p is None or w >= p; m = lambda v: f"${v:.1f}M"; box = lambda h, v, d, c: f'<div style="color:{c}">{h}<b>{v}</b><span>{d}</span></div>'
    job, _, money_ = D["deck"].partition(". "); body = f"""<div class="hero" style="background:{D["color"]};border:2px solid {D["color"]}"><div class="art">{art}</div><div class="who"><b>{D["title"].replace(chr(10), " ")}</b><span>{job}, {nth(war[1])} of {n}{"" if group == "defensemen" else " " + group}<br>{money_}</span></div><div class="all">Overall<b>{war[3]}</b></div></div>
<div class="ts">{"".join(f"<section>{r}</section>" for r in rows)}</div><div class="ln">{line}</div>{skill}<div class="tr">{"".join(f"<div><h3>{h}</h3>{c}</div>" for h, c in charts)}</div>
<div class="sub">{box("Worth", m(worth), f"{w:.1f}% of cap", BLUE)}<i>\u2212</i>{box("Paid", "n/a", "not on file", INK) if paid is None else box("Paid", f"${paid:.2f}M" if abs(paid - round(paid, 1)) > .004 else m(paid), f"{p:.1f}% of cap", INK)}<i>=</i>{box("Surplus value", "n/a", "needs his pay", INK) if paid is None else box("Surplus value", t, f"{abs(w - p):.1f}% cap space {'saved' if up else 'lost'}", INK if up else RED)}</div>"""
    render([shell("hockey", body, eyebrow=D["center"].replace("Games through ", "").replace("December", "Dec"), source=note, css=PHONE, size=size)], out, size=size)


def page_css(col, G=False):
    return f"""<!doctype html><meta charset=utf-8><style>{CSS}body{{background:#FBF9F5}}
{GOALIE if G else ""}.hero{{flex:none;display:flex;height:{204 if G else 196}px;margin:14px 0 {18 if G else 15}px;border-radius:10px;overflow:hidden;background:{col};color:#fff}}.art{{width:260px;background:#fff;border:2px solid {col};border-radius:10px 0 0 10px;display:flex;align-items:center;justify-content:center;flex:none}}.ph{{width:100%;height:100%;object-fit:cover;object-position:top}}
.who{{flex:1;padding:{22 if G else 18}px 0 0 32px}}.who h1{{font-size:62px;line-height:.98;white-space:pre-line}}.who p{{font:600 20px/1.3 Inter;margin-top:11px;opacity:.9}}.all{{width:236px;text-align:center;font:600 18px/1.3 Inter;border-left:1px solid #ffffff40;margin:18px 0}}.all b{{display:block;font:800 {108 if G else 96}px/1 Inter;letter-spacing:-.05em}}.all em{{display:block;font-style:normal;opacity:.85}}.all u{{text-decoration:none;font-weight:700;font-size:20px}}
h2{{font:800 23px/1.2 Inter;letter-spacing:-.015em;margin-bottom:9px}}h2 span{{font:500 18px/1.2 Inter;letter-spacing:0;color:{MUTE};margin-left:6px}}u{{text-decoration:none;display:block}}
.tiles{{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin-bottom:19px}}.tiles div{{padding:10px 4px 11px;border-radius:8px;text-align:center;font:600 18px/1.2 Inter}}.parts{{display:flex;gap:22px;margin-bottom:17px}}.parts .a{{flex:5}}.parts .b{{flex:3}}.parts h3{{margin-bottom:8px;font-size:18px}}.parts .tiles{{margin:0;gap:8px;grid-template-columns:repeat(5,1fr)}}.parts .f .tiles{{grid-template-columns:repeat(4,1fr)}}.parts .b .tiles{{grid-template-columns:repeat(3,1fr)}}.parts .tiles div{{font-size:17px;padding:8px 2px 9px}}.parts .tiles u{{height:auto}}.parts .tiles b{{font-size:54px}}.tiles u{{font:700 18px/1.2 Inter;height:44px;display:flex;align-items:center;justify-content:center}}.tiles b{{display:block;font:800 60px/1.08 Inter;letter-spacing:-.04em}}.tiles .na{{background:#EFEBE3;color:{MUTE}}}
.line{{display:grid;grid-template-columns:repeat(6,1fr);margin-bottom:19px;background:#fff;border:1.5px solid {INK}26;border-radius:8px;padding:10px 0}}.line div{{text-align:center;font:600 18px/1.25 Inter;color:{MUTE};border-left:1.5px solid {INK}1c}}.line div:first-child{{border:0}}.line u{{font:700 18px/1.2 Inter;color:{INK}}}.line b{{display:block;font:800 42px/1.12 Inter;letter-spacing:-.035em;color:{INK}}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:16px 30px;margin-bottom:20px}}h3{{font:800 19px/1 Inter;padding-bottom:7px;border-bottom:3px solid {INK}}}h3 span{{font:500 15px/1 Inter;color:{MUTE};margin-left:8px}}.grid td{{font:600 19px/1 Inter;padding:2.5px 0;border-top:1px solid {INK}20;text-align:right;white-space:nowrap}}.grid tr:first-child td{{border-top:0}}.grid td:first-child{{text-align:left;width:auto;font-size:18px;font-weight:500}}.grid td:nth-child(2){{width:70px;padding-right:9px}}.grid td:nth-child(3){{width:54px}}.grid i{{display:block;font:800 19px/31px Inter;text-align:center;border-radius:5px}}
.three{{display:grid;grid-template-columns:repeat(3,350px);justify-content:space-between}}.three h2{{font-size:21px;margin-bottom:2px}}.three p b{{color:{BLUE}}}.three p{{font:500 17px/1.25 Inter;color:{MUTE}}}</style>"""


def draw(D, R, K, X, val, blocks, size, group, out, small_too=False, best=False, nine=None):
    """The full card, and with small_too the condensed one. R: {part: (goals, rank, players ranked, percentile)}; K: {skill: (value, percentile, rank, n)}; val: how a skill's number prints;
    X: total, touch (a defenseman's passing and finishing), percentiles, wins, saved (goalies) and cost, where pay is None for a season without a sourced deal; size and group: who he is ranked among."""
    G = group == "goalies"
    shade = ramp(D["color"]); col = D["color"]; gray = GS.BUSY if G else SK.PLAIN; box = lambda k: f'<i style="{PLAIN if k in gray else shade(K[k][1])}">{K[k][1]}</i>' if K.get(k) else ""
    tile = lambda k, n: f'<div style="{shade(R[k][3])}"><u>{n}</u><b>{R[k][3]}</b>{signed(R[k][0])} goals<br>{nth(R[k][1])}</div>' if R.get(k) else f'<div class="na"><u>{n}</u><b>n/a</b>Does not<br>play it</div>'
    if not G:   # the two softest numbers print no percentile and no rank: one player's error is as wide as the gap between players
        dman = group == "defensemen"; third = min(2, (R["transition"][3]) * 3 // 100); ranked = tile
        rough = {"transition": (R["transition"][0], ("Bottom", "Middle", "Top")[third] + " third", shade((17, 50, 83)[third]))} | ({"touch": (X["touch"], "Too close to rank", PLAIN)} if dman else {})
        tile = lambda k, n: f'<div style="{rough[k][2]}"><u>{n}</u><b>{signed(rough[k][0])}</b>goals<br>{rough[k][1]}</div>' if k in rough else ranked(k, n)
    line = "".join(f'<div><u>{n}</u><b>{val(k)}</b>{nth(K[k][2])}</div>' for k, n in (GS.LINE if G else STATS))
    grid = "".join(f"<div><h3>{h}<span>{"" if G else CG.UNIT.get(h, "")}</span></h3><table>" + "".join(f'<tr><td>{n}</td><td>{val(k)}</td><td>{box(k)}</td></tr>' for k, n in rows) + "</table></div>" for h, rows in blocks)
    cap = lambda n: RS.ceiling(2000 + int(n[:2]), RS.PAST | RS.NOW); money_ = lambda v: ("\u2212" if v <= -.05 else "") + f"${abs(v):.1f}M"
    if G:
        tiles = "".join(f'<div style="{shade(K[k][1])}"><u>{n}</u><b>{K[k][1]}</b>{val(k)}, {nth(K[k][2])}</div>' for k, n in GS.TILES); HT = 365
        mid = f"<h2>Goals saved above expected</h2><p>by year the season ended</p>" + trend([(BLUE, X["saved"])], 30, "{:+.1f}", (30,), lo=-20, HT=HT)
    else:
        tiles = "".join(f'<div class="{c}"><h3>{h}</h3><div class="tiles">{"".join(tile(k, n) for k, n in ts)}</div></div>' for c, h, ts in (("a f" if dman else "a", "At 5-on-5", FOUR if dman else FIVE), ("b", "Special teams and penalties", REST))); HT = 208; hist = lambda k: [(s, p[k]) for s, p in X["percentiles"]]
        mid = f'<h2 style="color:{BLUE}">Offense <em style="color:{INK};font-style:normal;font-weight:500">vs</em> <em style="color:{RED};font-style:normal">defense</em></h2><p>5-on-5 percentile, by year it ended</p>' + trend([(BLUE, hist("offense")), (RED, hist("defense"))], 100, grid=(50, 100), HT=HT)
    add = "" if G else f'<em>{signed(X["total"])} goals in all</em>'; tall = max(v for _, v in X["wins"]) > 3; low = min(v for _, v in X["wins"])
    pic = D.get("photo"); art = f'<img class="ph" src="{pathlib.Path(pic).resolve().as_uri()}">' if pic else team_logo("nhl", D["team"], 138, tight=True); deal = [(n, 100 * w / cap(n), None if p is None else 100 * p / cap(n), None if p is None else money_(w - p)) for n, w, p in X["cost"]]
    html = f"""{page_css(col, G)}<body>{masthead_html("hockey", center=D["center"])}
<div class="hero"><div class="art">{art}</div><div class="who"><h1>{D["title"]}</h1><p>{D["deck"]}</p></div><div class="all"><u>Overall</u><b>{R["war"][3]}</b>{nth(R["war"][1])} of {size} {group}{add}</div></div>
<h2>{TITLES[bool(G)][0]}</h2><div class="{"tiles" if G else "parts"}">{tiles}</div>
<h2>This season <span>with rank</span></h2><div class="line">{line}</div>
<h2>{TITLES[bool(G)][1]}</h2><div class="grid">{grid}</div>
<div class="three"><div><h2>Wins above replacement</h2><p>our rating, by year the season ended</p>{trend([(INK, X["wins"])], 6 if tall else 3, "{:.1f}", (3, 6) if tall else (3,), HT=HT, lo=min(0, 1.5 * low))}</div><div>{mid}</div>
<div><h2><em style="color:{BLUE};font-style:normal">Worth</em> <em style="font-style:normal;font-weight:500">vs</em> actual pay</h2><p>$M a season. The gap is surplus value.</p>{value([(n, w, p, d[1], d[2]) for (n, w, p), d in zip(X["cost"], deal)], HT=HT)}</div></div></body>"""
    shoot(html, f"{out}/{D['slug']}-rating-card.png")
    if small_too:
        cell = lambda n, b, d, look: f'<div style="{look}"><u>{n}</u><b>{b}</b>{d}</div>'; first = lambda k: rough[k][1] if k == "transition" else "goals"
        short = (lambda k, n: cell(n, K[k][1], nth(K[k][2]), shade(K[k][1]))) if G else (lambda k, n: cell(n, signed(rough[k][0]), first(k), rough[k][2]) if k in rough else cell(n, R[k][3], nth(R[k][1]), shade(R[k][3])) if R.get(k) else f'<div class="na"><u>{n}</u><b>n/a</b>&nbsp;</div>')
        brief = {"mid": "High slot", "easy": "Other shots", "gsae": "Goals saved"}; every = [(k, brief.get(k, n)) for k, n in GS.TILES] if G else (FOUR if dman else FIVE) + REST; cut = 3 if G else 4; note = "Years: season ending" if G else f"First {'four' if dman else 'five'} boxes: 5-on-5. Years: season ending"
        rows = ["".join(short(k, n) for k, n in part) for part in (every[:cut], every[cut:])]; few = [(k, brief.get(k, n)) for k, n in GS.LINE[:5]] if G else [(k, {"p60": "Pts per 60", "ixg": "xG"}.get(k, n)) for k, n in STATS]
        pair = zip(("Best this season", "Lowest this season"), extremes(blocks, K, gray)) if best else [(h, [(n, K[k][1] if K.get(k) else None) for k, n in rows_]) for h, rows_ in nine or (NINE_G if G else NINE)]
        skill = f'<div class="sk{"" if best else " n"}">' + "".join(f"<div><h3>{h}</h3>" + "".join(f'<p>{a}<i style="{shade(p)}">{p}</i></p>' if p else f'<p>{a}<i>n/a</i></p>' for a, p in L) + "</div>" for h, L in pair) + "</div>"
        fit = lambda svg: svg.replace('width="300" height="160"', 'width="100%" viewBox="0 0 300 160"', 1); small = dict(W=300, HT=160)
        charts = [("Wins above replacement", fit(trend([(INK, X["wins"])], 6 if tall else 3, "{:.1f}", (3, 6) if tall else (3,), lo=min(0 if tall else -.6, 1.6 * low), **small))),
                  ("Goals saved above expected", fit(trend([(BLUE, X["saved"])], 30, "{:+.0f}", (30,), lo=-35, **small))) if G else (f'<em style="color:{BLUE};font-style:normal">Offense</em> vs <em style="color:{RED};font-style:normal">defense</em>', fit(trend([(BLUE, hist("offense")), (RED, hist("defense"))], 100, grid=(50, 100), **small)))]
        phone(D, rows, "".join(f"<div>{n}<b>{val(k)}</b>{nth(K[k][2])}</div>" for k, n in few), skill, charts, note, R["war"], size, group, deal[-1], X["cost"][-1][1], X["cost"][-1][2], team_logo("nhl", D["team"], 68, tight=True), f"{out}/{D['slug']}-phone")



def season_only(D, c, val, blocks, out):
    """For a player without enough ice time to rate: his season and his skills as numbers, no percentile, rank, rating or worth, and how far he is from one."""
    from visual.cards import render, shell; from visual.platforms import CARD_TALL
    G = c["G"] == "G"; col = D["color"]; have, need, what = c["need"]; art = lambda px: team_logo("nhl", D["team"], px, tight=True); size = CARD_TALL | dict(min_font=13)
    why = f"He has {have} of the {need} {what} we ask for before ranking anyone, so there is no rating or worth yet." if have != 1 or not G else f"He has 1 of the {need} games we ask for before ranking anyone, so there is no rating or worth yet."
    stats = [(k, n.replace("<br>", " ")) for k, n in c["line"]]; line = "".join(f"<div><u>{n}</u><b>{val(k)}</b></div>" for k, n in stats); rows = lambda L: "".join(f"<tr><td>{n}</td><td>{val(k)}</td></tr>" for k, n in L)
    grid = "".join(f"<div><h3>{h}<span>{'' if G else CG.UNIT.get(h, '')}</span></h3><table>{rows(L)}</table></div>" for h, L in blocks)
    shoot(f"""{page_css(col, G).replace("</style>", "")}.new{{background:#fff;border:1.5px solid {INK}26;border-radius:8px;padding:22px 26px;margin:6px 0 30px;font:500 24px/1.4 Inter}}.new b{{display:block;font:800 30px/1.2 Inter;letter-spacing:-.02em;margin-bottom:4px}}.line{{margin-bottom:34px;padding:20px 0}}.line b{{font-size:52px}}.grid{{gap:34px 30px}}.grid td{{font-size:21px!important;padding:10px 0}}.grid td:nth-child(2){{padding-right:0;font-weight:800}}</style><body>{masthead_html("hockey", center=D["center"])}
<div class="hero"><div class="art">{art(138)}</div><div class="who"><h1>{D["title"]}</h1><p>{D["deck"]}</p></div><div class="all"><u>Overall</u><b style="font-size:76px;line-height:1.3">n/a</b>Not rated yet</div></div>
<div class="new"><b>Not enough to rate yet</b>{why}</div><h2>This season</h2><div class="line">{line}</div><h2>Skill by skill <span>this season only. No percentiles until he is rated.</span></h2><div class="grid">{grid}</div></body>""", f"{out}/{D['slug']}-rating-card.png")
    job, _, money_ = D["deck"].partition(". "); short = {"p60": "Pts per 60", "ixg": "xG", "gsae": "Goals saved"}
    body = f"""<div class="hero" style="background:{col};border:2px solid {col}"><div class="art">{art(68)}</div><div class="who"><b>{D["title"].replace(chr(10), " ")}</b><span>{job}<br>{money_}</span></div><div class="all">Overall<b style="font-size:38px">n/a</b></div></div><div class="nw"><b>Not enough to rate yet</b>{why}</div><div class="ln">{"".join(f"<div>{short.get(k, n)}<b>{val(k)}</b></div>" for k, n in stats[:5 if G else 6])}</div><div class="sk big">{"".join(f"<div><h3>{h}</h3>" + "".join(f"<p>{n}<b>{val(k)}</b></p>" for k, n in L) + "</div>" for h, L in blocks[:4])}</div>"""
    render([shell("hockey", body, eyebrow=D["center"].replace("Games through ", "").replace("December", "Dec"), source="Rates are per 60 minutes" if not G else "This season only", css=PHONE + f".nw{{background:#fff;border:1.5px solid {INK}26;border-radius:6px;padding:12px 14px;margin:4px 0 12px;font:500 16px/1.35 Inter}}.nw b{{display:block;font:800 19px/1.2 Inter}}.ln{{padding:10px 0;margin-bottom:16px}}.big{{gap:14px 20px}}.big p{{margin:0;padding:6px 0;border-top:1px solid {INK}20;font-size:14px}}.big b{{font:800 15px/1 Inter}}", size=size)], f"{out}/{D['slug']}-phone", size=size)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("facts"); ap.add_argument("--out", default="out"); ap.add_argument("--phone", action="store_true", help="also draw the condensed version for a phone"); ap.add_argument("--best", action="store_true", help="with --phone: his three best and three lowest skills in place of the nine every card has"); ap.add_argument("--guide", action="store_true", help="also draw the page that explains every line"); A = ap.parse_args()
    D = json.loads(pathlib.Path(A.facts).read_text()); pid = D["id"]; G = D.get("goalie"); X, K = goalie(pid) if G else (ratings(pid), None); R, pool = X["parts"], X["pool"]
    if G: job, blocks = "goalie", GS.BLOCKS
    else:
        K, T = SK.skills(X["games"], pool, pid); job, blocks = SK.role(T, X["table"], pid); E = json.loads((ROOT / f"nhl/players/data/private/edge_{pid}.json").read_text()); K |= {k: (v, int(p * 100), None, None) for k, (v, p) in E["stats"].items()}; assert E["games"] == len(X["games"].query("player_id == @pid")), "the NHL tracking numbers are from a different day: copy them again"
    print(X["through"], job, len(pool), {k: v for k, v in X.items() if k not in ("games", "table", "pool")}, K, sep="\n"); assert all(v[2] == len(pool) for v in R.values() if v), "ranked in different groups"
    fmt = formats(G); val = lambda k: fmt.get(k, "{:.2f}".format)(K[k][0]) if K[k] else "n/a"; group = "goalies" if G else {"F": "forwards", "D": "defensemen"}[X["table"].G[pid]]
    if not G: me = X["table"].loc[pid]; X["touch"] = float(me.passing + me.finishing)
    draw(D, R, K, X, val, blocks, len(pool), group, A.out, A.phone, A.best)
    if A.guide:
        if G: facts = dict(n=len(pool))
        else:
            facts = CG.his(X["games"].query("player_id == @pid"), K["att60"][0], K["a160"][0], K["lift60"][0], K["toi"][0], T.linexg60.median(), len(pool), group)
        shoot(CG.page(masthead_html("hockey", center=D["center"]), D["title"].split("\n")[-1], blocks, val, facts, G, CSS, INK, MUTE, BLUE), f"{A.out}/{D['slug']}-card-guide.png")
