"""Player deep dive visuals (house style: paper, ink, one font (Inter), team color for the player, no bars/pies/donuts).

python3 nhl/players/visuals.py 8478010 --team TBL --facts DIR --out DIR
Reads DIR/facts.json and DIR/shots.csv.gz from deep_dive.py. Writes 1200 px wide PNGs at 2x:
  01_streak.png      this season game by game: goals vs house xG, the streak shaded, odds of a dry spell this long
  02_stat_sheet.png  number, league rank and last-10 trend for each window (house stat rule)
  03_engines.png     three small line charts by season: chances, finishing, trips to the slot, league median dashed
  04_shot_maps.png   where his unblocked shots came from: peak window vs this season (per game, shaded zones)
  05_shot_mix.png    wrist and wrist+snap share vs league by season (the scorer-tagging check)
  06_usage.png       linemates, 5v5 and PP time, on-ice 5v5 xG share by season
"""
import argparse, asyncio, base64, glob, json, math, pathlib, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import brand, build
from playwright.async_api import async_playwright

PAPER, INK, MUTE, RED, RULE = "#F4EFE6", "#1A1612", "#5A5148", "#B4361B", "#CFC6B8"
def ss(s): s = str(s); return f"{s[2:4]}-{s[6:8]}"
def ordn(n): n = int(n); return f"{n}{'th' if 10 <= n % 100 <= 20 else {1:'st',2:'nd',3:'rd'}.get(n % 10,'th')}"

BASE = f"""<!doctype html><html><head><meta charset="utf-8"><style>*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:{PAPER};font-family:Inter,sans-serif;color:{INK};-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}}
.card{{width:1200px;padding:36px 48px 26px}}
.kick{{font-weight:800;font-size:15px;letter-spacing:.18em;color:{RED};text-transform:uppercase;margin-top:6px}}
h1{{font-weight:800;font-size:44px;letter-spacing:-.02em;line-height:1.08;margin:8px 0 10px}}
.dek{{font-size:20px;color:#2E2822;line-height:1.42;max-width:1080px}}
.rule{{border-top:3px solid {INK};margin:20px 0 0}}
.foot{{display:flex;justify-content:space-between;gap:24px;border-top:2px solid {INK};margin-top:18px;padding-top:10px;font-size:14px;color:{MUTE};line-height:1.5}}
.foot b{{color:{INK}}}
svg text{{font-family:Inter,sans-serif}}
</style></head><body><div class="card">"""


def page(kick, title, dek, body, note):
    return (BASE + brand.masthead_html("hockey") + f'<div class="kick">{kick}</div><h1>{title}</h1><div class="dek">{dek}</div>'
            f'<div class="rule"></div>{body}<div class="foot"><div>{note}</div><div style="text-align:right;white-space:nowrap">'
            f'<b>The Fine Print</b><br>Data: NHL. xG: house model</div></div></div></body></html>')


# ---------------------------------------------------------------- 1. streak
def streak_chart(F, games, C):
    W, H, L, R, T, B = 1104, 430, 60, 150, 30, 50
    n = len(games); cg = games.goals.cumsum().values; cx = games.xg.cumsum().values
    ymax = math.ceil(max(cg.max(), cx.max()) + 1)
    X = lambda i: L + (W - L - R) * i / n
    Y = lambda v: T + (H - T - B) * (1 - v / ymax)
    k = F["streak"]["games"]
    svg = f'<svg width="{W}" height="{H}">'
    svg += f'<rect x="{X(n-k)}" y="{T}" width="{X(n)-X(n-k)}" height="{H-T-B}" fill="#E6DCCB"/>'
    svg += f'<text x="{(X(n-k)+X(n))/2}" y="{T+24}" text-anchor="middle" font-size="16" font-weight="800" fill="{INK}">THE STREAK: {k} GAMES</text>'
    for v in range(0, ymax + 1, 2):
        svg += f'<line x1="{L}" x2="{W-R}" y1="{Y(v)}" y2="{Y(v)}" stroke="{RULE}" stroke-width="1"/><text x="{L-10}" y="{Y(v)+5}" text-anchor="end" font-size="14" fill="{MUTE}">{v}</text>'
    def step(vals):
        pts = [(X(0), Y(0))]
        for i, v in enumerate(vals):
            pts += [(X(i), Y(vals[i-1] if i else 0)), (X(i), Y(v)), (X(i+1), Y(v))]
        return " ".join(f"{a:.1f},{b:.1f}" for a, b in pts)
    svg += f'<polyline points="{step(cx)}" fill="none" stroke="{MUTE}" stroke-width="3" stroke-dasharray="7 5"/>'
    svg += f'<polyline points="{step(cg)}" fill="none" stroke="{C}" stroke-width="4"/>'
    svg += f'<text x="{W-R+10}" y="{Y(cx[-1])+6}" font-size="17" font-weight="700" fill="{INK}">{cx[-1]:.1f} expected</text>'
    svg += f'<text x="{W-R+10}" y="{Y(cg[-1])+6}" font-size="17" font-weight="800" fill="{INK}">{int(cg[-1])} goals</text>'
    svg += f'<circle cx="{W-R+0}" cy="{Y(cg[-1])}" r="6" fill="{C}" stroke="{PAPER}" stroke-width="2"/>'
    for i in range(0, n + 1, 5):
        svg += f'<text x="{X(i)}" y="{H-B+24}" text-anchor="middle" font-size="14" fill="{MUTE}">{i}</text>'
    svg += f'<text x="{(L+W-R)/2}" y="{H-6}" text-anchor="middle" font-size="14" fill="{MUTE}">Games played this season</text>'
    svg += '</svg>'
    return svg


# ---------------------------------------------------------------- 2. stat sheet
def stat_sheet(F, C):
    rows = [("g60", "Goals per 60", "{:.2f}"), ("ixg60", "House xG per 60 (chances)", "{:.2f}"), ("gax", "Goals above xG", "{:+.1f}"),
            ("sh_pct", "Shooting %", "{:.1%}"), ("sog60", "Shots on goal per 60", "{:.1f}"), ("slot_gp", "In-tight shots per game", "{:.2f}"),
            ("xg_shot", "xG per shot (shot quality)", "{:.3f}"), ("pp_ixg_gp", "Power-play xG per game", "{:.2f}"), ("toi_gp", "Ice time per game", "{:.1f}")]
    order = ["This season", "Last season", "Prior 3 seasons", "Prior 5 seasons"]
    l10 = F["last10"]
    arrow = {"up": "&#9650; up", "down": "&#9660; down", "flat": "&#9654; flat"}
    th = "".join(f'<th>{w}<div class="sub">{ss(F["windows"][w]["seasons"][0])}{"" if len(F["windows"][w]["seasons"])==1 else " to " + ss(F["windows"][w]["seasons"][-1])}</div></th>' for w in order)
    body = f'<table><tr><th style="text-align:left">Per game or per 60, all situations</th>{th}<th>Last 10</th></tr>'
    for m, lab, fmt in rows:
        tds = ""
        for w in order:
            r = F["windows"][w]["ranks"][m]
            top = r["rank"] <= r["of"] * .1; bot = r["rank"] > r["of"] * .75
            col = C if top else (RED if bot else INK)
            tds += f'<td><div class="v">{fmt.format(r["value"])}</div><div class="rk" style="color:{col}">{ordn(r["rank"])} of {r["of"]}</div></td>'
        t = l10.get(m)
        tds += f'<td class="l10">{arrow[t["arrow"]] if t else "&mdash;"}</td>'
        body += f'<tr><td class="lab">{lab}</td>{tds}</tr>'
    body += '</table>'
    css = f"""<style>table{{width:100%;border-collapse:collapse;margin-top:8px}}th{{font-size:14px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;
    color:{INK};text-align:right;padding:12px 10px 10px;border-bottom:2px solid {INK};vertical-align:bottom}}th .sub{{font-weight:600;color:{MUTE};letter-spacing:0;text-transform:none;font-size:14px;margin-top:2px}}
    td{{text-align:right;padding:10px 10px;border-bottom:1px solid {RULE};vertical-align:middle}}.lab{{text-align:left;font-size:18px;font-weight:700}}
    .v{{font-size:21px;font-weight:800}}.rk{{font-size:14px;font-weight:700;margin-top:2px}}.l10{{font-size:16px;font-weight:700;white-space:nowrap}}</style>"""
    return css + body


# ---------------------------------------------------------------- 3. engines (small multiples)
def small_line(vals, med, labels, title, sub, fmt, C, zero=False, ylo=None, yhi=None, medlab="NHL median forward"):
    W, H, L, R, T, B = 340, 330, 46, 24, 70, 40
    lo = min(min(vals), min(med), 0 if zero else min(vals)) if ylo is None else ylo
    hi = max(max(vals), max(med)) if yhi is None else yhi
    pad = (hi - lo) * .12; lo -= pad; hi += pad
    X = lambda i: L + (W - L - R) * i / (len(vals) - 1)
    Y = lambda v: T + (H - T - B) * (1 - (v - lo) / (hi - lo))
    s = f'<svg width="{W}" height="{H}"><text x="0" y="24" font-size="20" font-weight="800" fill="{INK}">{title}</text><text x="0" y="48" font-size="15" fill="{MUTE}">{sub}</text>'
    if zero:
        s += f'<line x1="{L}" x2="{W-R}" y1="{Y(0)}" y2="{Y(0)}" stroke="{MUTE}" stroke-width="2" stroke-dasharray="6 5"/>'
        s += f'<text x="{L}" y="{Y(0)-8}" font-size="13" fill="{MUTE}">{medlab}</text>'
    else:
        s += f'<polyline points="{" ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(med))}" fill="none" stroke="{MUTE}" stroke-width="2" stroke-dasharray="6 5"/>'
        s += f'<text x="{L-6}" y="{Y(med[0])+ (22 if med[0] < vals[0] else -12)}" font-size="13" fill="{MUTE}">{medlab}</text>'
    s += f'<polyline points="{" ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals))}" fill="none" stroke="{C}" stroke-width="3.5"/>'
    for i, v in enumerate(vals):
        s += f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="5.5" fill="{C}" stroke="{PAPER}" stroke-width="2"/>'
        if i in (0, len(vals) - 1):
            below = (v < vals[i - 1]) if zero else (v < med[i])
            s += f'<text x="{X(i) + (-10 if i == len(vals) - 1 else 8):.1f}" y="{Y(v) + (26 if below else -12):.1f}" text-anchor="middle" font-size="15" font-weight="800" fill="{INK}">{fmt.format(v)}</text>'
    for i, lab in enumerate(labels):
        s += f'<text x="{X(i):.1f}" y="{H-12}" text-anchor="middle" font-size="13" fill="{MUTE}">{lab}</text>'
    return s + "</svg>"


def engines(F, C):
    S = F["seasons"]; ks = sorted(S); lab = [ss(k) for k in ks]
    a = small_line([S[k]["ixg60"] for k in ks], [S[k]["league_median"]["ixg60"] for k in ks], lab, "1. The chances", "House xG per 60", "{:.2f}", C, ylo=0.5, yhi=1.5)
    b = small_line([S[k]["gax"] / S[k]["gp"] * 82 for k in ks], [S[k]["league_median"]["gax"] / 1 * 0 for k in ks], lab, "2. The finish",
                   "Goals above xG, per 82 games", "{:+.0f}", C, zero=True, medlab="Finishes exactly as expected")
    c = small_line([S[k]["slot_shots_gp"] for k in ks], [S[k]["league_median"]["slot_gp"] for k in ks], lab, "3. Getting inside", "Shots from in tight, per game", "{:.1f}", C, ylo=0.5)
    return f'<div style="display:flex;justify-content:space-between;margin-top:20px">{a}{b}{c}</div>'


# ---------------------------------------------------------------- 4. shot maps
def rink_half(shots, gp, C, title, sub, vmax):
    """Offensive zone, net at top. Shaded 6x6 ft zones, shade = unblocked shots per game from that zone."""
    S = 9.0; W, H = 520, 470; cx = W / 2; top = 40
    px = lambda lat: cx + lat * S / 1.0 * .6
    py = lambda depth: top + (depth + 11) * S * .6
    s = f'<svg width="{W}" height="{H+60}"><text x="{cx}" y="22" text-anchor="middle" font-size="20" font-weight="800" fill="{INK}">{title}</text>'
    s += f'<text x="{cx}" y="{H+48}" text-anchor="middle" font-size="16" fill="{MUTE}">{sub}</text>'
    g = shots[(shots.depth > -8) & (shots.depth < 64) & (shots.lat.abs() < 42)]
    b = 6
    hb = np.floor(g.lat / b).astype(int); vb = np.floor(g.depth / b).astype(int)
    cnt = pd.crosstab(vb, hb) / gp
    for d, row in cnt.iterrows():
        for l, v in row.items():
            if v <= 0: continue
            a = min(v / vmax, 1) ** .7
            s += f'<rect x="{px(l*b):.1f}" y="{py(d*b):.1f}" width="{b*S*.6-1:.1f}" height="{b*S*.6-1:.1f}" fill="{C}" fill-opacity="{a*.92:.2f}"/>'
    # rink lines: goal line, net, crease, faceoff dots, blue line (64 ft from goal line), slot box
    s += f'<line x1="{px(-42)}" x2="{px(42)}" y1="{py(0)}" y2="{py(0)}" stroke="{RED}" stroke-width="2"/>'
    s += f'<line x1="{px(-42)}" x2="{px(42)}" y1="{py(64)}" y2="{py(64)}" stroke="#2F5DA8" stroke-width="5"/>'
    s += f'<rect x="{px(-3)}" y="{py(-3.3)}" width="{6*S*.6}" height="{3.3*S*.6}" fill="none" stroke="{INK}" stroke-width="2"/>'
    s += f'<path d="M{px(-4)},{py(0)} L{px(-4)},{py(4.5)} A{4*S*.6},{4*S*.6} 0 0 0 {px(4)},{py(4.5)} L{px(4)},{py(0)}" fill="none" stroke="{RED}" stroke-width="1.5"/>'
    for l in (-22, 22):
        s += f'<circle cx="{px(l)}" cy="{py(20)}" r="{15*S*.6}" fill="none" stroke="{RED}" stroke-width="1.2" opacity=".55"/><circle cx="{px(l)}" cy="{py(20)}" r="3.5" fill="{RED}"/>'
    s += f'<rect x="{px(-12)}" y="{py(0)}" width="{24*S*.6}" height="{20*S*.6}" fill="none" stroke="{INK}" stroke-width="2.5" stroke-dasharray="7 5"/>'
    s += f'<text x="{px(-12)}" y="{py(20)+18}" font-size="14" font-weight="700" fill="{INK}">in tight</text>'
    return s + "</svg>"


def shot_maps(sh, F, C, peak, cur):
    a = sh[sh.season.isin(peak) & ~sh.empty_net]; b = sh[(sh.season == cur) & ~sh.empty_net]
    gpa = sum(F["seasons"][str(s)]["gp"] for s in peak); gpb = F["seasons"][str(cur)]["gp"]
    def share(x): return ((x.dist <= 20) & (x.lat.abs() <= 12)).mean()
    m1 = rink_half(a, gpa, C, f"Peak: {ss(peak[0])} to {ss(peak[-1])}", f"{len(a)/gpa:.1f} unblocked shots a game, {share(a):.0%} from in tight", .22)
    m2 = rink_half(b, gpb, C, f"This season", f"{len(b)/gpb:.1f} unblocked shots a game, {share(b):.0%} from in tight", .22)
    key = (f'<div style="display:flex;align-items:center;gap:10px;font-size:15px;color:{MUTE};margin-top:4px">Each square is 6 by 6 feet. Darker = more shots per game from there.'
           f'<span style="display:inline-flex;gap:2px;margin-left:8px">' + "".join(f'<span style="width:22px;height:14px;background:{C};opacity:{o}"></span>' for o in (.15, .35, .6, .92)) + '</span></div>')
    return f'<div style="display:flex;justify-content:space-around;margin-top:18px">{m1}{m2}</div>{key}'


# ---------------------------------------------------------------- 5. shot mix
def shot_mix(F, C):
    S = F["seasons"]; ks = sorted(S); lab = [ss(k) for k in ks]
    a = small_line([S[k]["wrist"] * 100 for k in ks], [S[k]["league_wrist"] * 100 for k in ks], lab, "Wrist shots", "Share of unblocked shots, %", "{:.0f}%", C, ylo=30, yhi=70, medlab="NHL, all shooters")
    b = small_line([(S[k]["wrist"] + S[k]["snap"]) * 100 for k in ks], [(S[k]["league_wrist"] + S[k]["league_snap"]) * 100 for k in ks], lab,
                   "Wrist + snap shots", "Share of unblocked shots, %", "{:.0f}%", C, ylo=30, yhi=80, medlab="NHL, all shooters")
    c = small_line([S[k]["snap"] * 100 for k in ks], [S[k]["league_snap"] * 100 for k in ks], lab, "Snap shots", "Share of unblocked shots, %", "{:.0f}%", C, ylo=0, yhi=40, medlab="NHL, all shooters")
    
    return f'<div style="display:flex;justify-content:space-between;margin-top:20px">{a}{c}{b}</div>'


# ---------------------------------------------------------------- 6. usage
def usage(F, C):
    U = F["usage"]; S = F["seasons"]
    body = (f'<table><tr><th style="text-align:left">Season</th><th style="text-align:left">Most-used 5-on-5 linemates (share of his 5v5 time)</th>'
            f'<th>5v5 min / game</th><th>PP min / game</th><th>Share of team PP time</th><th>On-ice 5v5 xG share</th><th>On-ice 5v5 goals</th></tr>')
    for k in sorted(U):
        u = U[k]; mates = ", ".join(f'{m["name"].split(" ",1)[-1]} {m["share"]:.0%}' for m in u["mates"][:2])
        col = C if u["xg_pct"] >= .53 else INK
        body += (f'<tr><td class="lab">{ss(k)}{"" if u["gp"] == int(S[k]["gp"]) else f"<div class=sub>{u[chr(103)+chr(112)]} of {int(S[k][chr(103)+chr(112)])} games</div>"}</td>'
                 f'<td style="text-align:left;font-size:17px">{mates}</td><td>{u["toi5_gp"]:.1f}</td><td>{u["toipp_gp"]:.1f}</td><td>{u["pp_share"]:.0%}</td>'
                 f'<td style="color:{col};font-weight:800">{u["xg_pct"]:.1%}</td><td>{u["gf"]}-{u["ga"]}</td></tr>')
    css = f"""<style>table{{width:100%;border-collapse:collapse;margin-top:8px}}th{{font-size:13px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;
    color:{INK};text-align:right;padding:12px 8px 10px;border-bottom:2px solid {INK};vertical-align:bottom;line-height:1.3}}
    td{{text-align:right;padding:12px 8px;border-bottom:1px solid {RULE};font-size:19px;font-weight:700}}.lab{{text-align:left;font-weight:800}}
    .sub{{font-size:13px;font-weight:600;color:{MUTE}}}</style>"""
    return css + body + "</table>"


async def shoot(pages, out):
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path="/opt/pw-browsers/chromium" if pathlib.Path("/opt/pw-browsers/chromium").is_file() else None); pg = await b.new_page(viewport={"width": 1200, "height": 800}, device_scale_factor=2)
        for name, html in pages.items():
            await pg.set_content(html); await pg.wait_for_timeout(250)
            await pg.locator(".card").screenshot(path=str(out / name))
        await b.close()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("pid", type=int); ap.add_argument("--team", default="TBL")
    ap.add_argument("--facts"); ap.add_argument("--out"); ap.add_argument("--peak", default="20222023,20232024,20242025")
    ap.add_argument("--only", default=None)
    a = ap.parse_args()
    D = pathlib.Path(a.facts); out = pathlib.Path(a.out or D); out.mkdir(parents=True, exist_ok=True)
    F = json.load(open(D / "facts.json")); sh = pd.read_csv(D / "shots.csv.gz")
    C = build.COLORS.get(a.team, ("#002868",))[0]
    name = F["player"]["name"]; last = name.split(" ", 1)[-1]; cur = max(int(k) for k in F["seasons"])
    lu = pd.concat([pd.read_csv(f) for f in glob.glob(str(ROOT / "nhl/game/data/lineups_*.csv.gz"))])
    gm = pd.concat([pd.read_csv(f) for f in glob.glob(str(ROOT / "nhl/game/data/games_*.csv"))])[["game_id", "date", "season"]]
    g = lu[lu.player_id == a.pid].merge(gm, on="game_id"); g = g[g.season == cur].sort_values("date")
    g["xg"] = g.game_id.map(sh[~sh.empty_net].groupby("game_id").xg.sum()).fillna(0)
    St = F["streak"]; peak = [int(x) for x in a.peak.split(",")]
    odds = round(1 / St["p_zero_house"])
    pages = {
        "01_streak.png": page("Player deep dive", "The chances are there. The goals aren't.",
            f"{name} has gone {St['games']} games without a goal. In those games he took {St['unblocked']} unblocked shots worth {St['ixg']:.1f} expected goals. "
            f"A shooter who finishes like the league average comes up empty on that set of shots about 1 time in {odds}.",
            streak_chart(F, g, C), f"Cumulative goals (solid) and house expected goals (dashed), this season through {F['data_through']}. Empty-net shots left out."),
        "02_stat_sheet.png": page("Player deep dive", f"{name}: the numbers, four ways",
            f"Each cell shows the value and where it ranks among NHL forwards. Blue marks the top 10%, red the bottom 25%. Last 10 compares his last 10 games with the rest of this season.",
            stat_sheet(F, C), f"Forwards with at least {F['method']['min_gp']['This season']} games this season, {F['method']['min_gp']['Last season']} last season, "
            f"{F['method']['min_gp']['Prior 3 seasons']} over three seasons and {F['method']['min_gp']['Prior 5 seasons']} over five. In tight: within 20 feet of the net and 12 feet of the middle."),
        "03_engines.png": page("Player deep dive", "What made him elite, and which part changed",
            "Three things drove his 40-goal seasons: lots of good chances, finishing well above expected, and living in front of the net. Here is each one by season.",
            engines(F, C), "Dashed line: the median NHL forward that season; in the middle chart, zero (finishing exactly as expected). Per 60 uses all-situations ice time. Empty-net shots left out."),
        "04_shot_maps.png": page("Player deep dive", "He's shooting from farther out",
            "Where his unblocked shots came from, per game. The dashed box is the in-tight area right in front of the net, where his goals used to come from.",
            shot_maps(sh, F, C, peak, cur), "Unblocked shots (on goal, missed, goals), all situations, empty-net shots left out. Shots are drawn on one end, net at top."),
        "05_shot_mix.png": page("Player deep dive", "Fewer wrist shots? Check the label first",
            "His wrist-shot share fell. So did the whole league's, as scorers started calling more shots snap shots. Put wrist and snap together and his mix has barely moved.",
            shot_mix(F, C), "Share of unblocked shots by the shot type the NHL scorer recorded. NHL line covers every shooter that season."),
        "06_usage.png": page("Player deep dive", "Same linemates, same power-play job",
            "His 5-on-5 minutes dipped about a minute and a half a game from his peak. Otherwise the role is the same: top wingers, about three quarters of the power-play time, and the puck goes the right way when he is out there.",
            usage(F, C), "5-on-5 and power-play time from NHL shift charts. On-ice xG share: house xG for vs against while he is on the ice at 5-on-5. Some games have no shift chart from the NHL."),
    }
    if a.only: pages = {k: v for k, v in pages.items() if k.startswith(a.only)}
    asyncio.run(shoot(pages, out))
    print("wrote", ", ".join(pages))


if __name__ == "__main__":
    main()
