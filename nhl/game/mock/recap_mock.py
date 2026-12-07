"""LAYOUT MOCK of the NHL post-game recap (nhl/game/SPEC.md, item 2). Every number below is SAMPLE DATA.

Not for posting. It exists so Eric can react to the layout before any model is built.
Run from the repo root:  python3 nhl/game/mock/recap_mock.py
"""
import math, pathlib, random, subprocess, sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import build  # noqa: E402

OUT = pathlib.Path(__file__).parent / "recap_mock.png"
A, H = "CAR", "TBL"
AN, HN = "Hurricanes", "Lightning"
AC, HC = build.team_ink(A), build.team_ink(H)

# ---------- SAMPLE game ----------
# goals: (minute of game, team)
GOALS = [(8.2, A), (19.1, A), (27.5, H), (41.0, A), (48.3, H), (54.0, H), (62.4, H)]
PPS = [(14.0, H), (33.0, A), (51.0, H)]  # power-play starts (team on the PP)
random.seed(7)


def shots(team, n, bias):
    out = []
    for _ in range(n):
        t = random.uniform(0, 63)
        d = abs(random.gauss(0, 1)) * 28 + 6           # distance from net, ft
        ang = random.gauss(0, 32)
        xg = max(0.012, min(0.42, 0.55 * math.exp(-d / 13) * bias * (1 - abs(ang) / 120)))
        out.append((t, d, ang, xg))
    return sorted(out)


SA, SH = shots(A, 41, 1.3), shots(H, 29, 0.85)
GOAL_SHOT = {A: [8.2, 19.1, 41.0], H: [27.5, 48.3, 54.0, 62.4]}
XGA, XGH = sum(s[3] for s in SA), sum(s[3] for s in SH)
DTW_A = 71  # deserve-to-win %, away (sample)



def wp_series():
    """Sample live win-prob line for the home team, minute 0-62.4."""
    pts, ga, gh = [], 0, 0
    for i in range(0, 625):
        m = i / 10
        for gm, tm in GOALS:
            if abs(gm - m) < 0.05:
                ga += tm == A; gh += tm == H
        diff = gh - ga
        left = max(1.0, 60 - m)
        p = 1 / (1 + math.exp(-(0.15 + diff * 0.55 / math.sqrt(left / 60))))
        if m > 60: p = 0.54 if diff == 0 else (1.0 if diff > 0 else 0.0)
        pts.append((m, p))
    return pts


LOW = min(p for m, p in wp_series()) * 100


# ---------- SVG pieces ----------
def wp_svg(w=700, h=330):
    pl, pr, pt, pb = 40, 12, 14, 26
    X = lambda m: pl + (w - pl - pr) * m / 63
    Y = lambda p: pt + (h - pt - pb) * (1 - p)
    s = wp_series()
    line = " ".join(f"{X(m):.1f},{Y(p):.1f}" for m, p in s)
    fill_h = f"M{X(0)},{Y(.5)} " + " ".join(f"L{X(m):.1f},{Y(max(p,.5)):.1f}" for m, p in s) + f" L{X(62.4)},{Y(.5)} Z"
    fill_a = f"M{X(0)},{Y(.5)} " + " ".join(f"L{X(m):.1f},{Y(min(p,.5)):.1f}" for m, p in s) + f" L{X(62.4)},{Y(.5)} Z"
    grid = "".join(f'<line x1="{X(m)}" x2="{X(m)}" y1="{pt}" y2="{h-pb}" stroke="#1A1612" stroke-opacity=".25" stroke-dasharray="{"" if m==60 else "3 3"}"/>'
                   f'<text x="{X(m)-(0 if m < 60 else 0)}" y="{h-8}" font-size="12" font-weight="700" text-anchor="middle" fill="#3B342C">{lab}</text>'
                   for m, lab in ((0, "1st"), (20, "2nd"), (40, "3rd"), (60, "OT")))
    pp = "".join(f'<rect x="{X(m)}" y="{pt}" width="{X(m+2)-X(m)}" height="{h-pt-pb}" fill="{HC if t==H else AC}" fill-opacity=".10"/>' for m, t in PPS)
    marks = ""
    for gm, tm in GOALS:
        p = dict((round(m, 1), q) for m, q in s).get(round(gm + .2, 1), .5)
        c = HC if tm == H else AC
        marks += f'<circle cx="{X(gm)}" cy="{Y(p)}" r="6.5" fill="{c}" stroke="#F4EFE6" stroke-width="2"/>'
    lbl = (f'<text x="{pl+4}" y="{pt+14}" font-size="12.5" font-weight="800" fill="{HC}">{HN.upper()}</text>'
           f'<text x="{pl+4}" y="{h-pb-6}" font-size="12.5" font-weight="800" fill="{AC}">{AN.upper()}</text>')
    axis = "".join(f'<text x="{pl-6}" y="{Y(p)+4}" font-size="11.5" font-weight="700" text-anchor="end" fill="#3B342C">{v}</text>'
                   for p, v in ((1, "100"), (.5, "50"), (0, "100")))
    lm, lp = min(s, key=lambda q: q[1])
    note = (f'<text x="{X(lm)-10}" y="{Y(lp)+4}" font-size="12.5" font-weight="800" text-anchor="end" fill="#1A1612">Low point: {HN} {lp*100:.0f}%,</text>'
            f'<text x="{X(lm)-10}" y="{Y(lp)+19}" font-size="12.5" font-weight="700" text-anchor="end" fill="#1A1612">down two with {60-lm:.0f}:00 left</text>')
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{pp}{grid}'
            f'<path d="{fill_h}" fill="{HC}" fill-opacity=".16"/><path d="{fill_a}" fill="{AC}" fill-opacity=".16"/>'
            f'<line x1="{pl}" x2="{w-pr}" y1="{Y(.5)}" y2="{Y(.5)}" stroke="#1A1612" stroke-width="1"/>'
            f'<polyline points="{line}" fill="none" stroke="#1A1612" stroke-width="2.4"/>{marks}{lbl}{axis}{note}</svg>')


def xg_svg(w=520, h=340):
    pl, pr, pt, pb = 34, 64, 12, 26
    X = lambda m: pl + (w - pl - pr) * m / 63
    top = max(XGA, XGH) * 1.08
    Y = lambda v: pt + (h - pt - pb) * (1 - v / top)
    out = ""
    for sh, c, team, nm in ((SA, AC, A, AN), (SH, HC, H, HN)):
        acc, pts = 0, [(0, 0)]
        for t, *_ , xg in sh:
            pts.append((t, acc)); acc += xg; pts.append((t, acc))
        pts.append((62.4, acc))
        out += f'<polyline points="{" ".join(f"{X(m):.1f},{Y(v):.1f}" for m, v in pts)}" fill="none" stroke="{c}" stroke-width="3"/>'
        for g in GOAL_SHOT[team]:
            v = max(v for m, v in pts if m <= g + .01)
            out += f'<circle cx="{X(g)}" cy="{Y(v)}" r="5.5" fill="{c}" stroke="#F4EFE6" stroke-width="2"/>'
        out += f'<text x="{X(62.4)+6}" y="{Y(acc)+4}" font-size="13" font-weight="800" fill="{c}">{acc:.2f}</text>'
    grid = "".join(f'<line x1="{X(m)}" x2="{X(m)}" y1="{pt}" y2="{h-pb}" stroke="#1A1612" stroke-opacity=".25" stroke-dasharray="3 3"/>'
                   f'<text x="{X(m)}" y="{h-8}" font-size="12" font-weight="700" text-anchor="middle" fill="#3B342C">{lab}</text>'
                   for m, lab in ((0, "1st"), (20, "2nd"), (40, "3rd"), (60, "OT")))
    yax = "".join(f'<text x="{pl-6}" y="{Y(v)+4}" font-size="11.5" font-weight="700" text-anchor="end" fill="#3B342C">{v}</text>'
                  f'<line x1="{pl}" x2="{w-pr}" y1="{Y(v)}" y2="{Y(v)}" stroke="#1A1612" stroke-opacity=".12"/>' for v in (0, 1, 2, 3, 4) if v < top)
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{yax}{grid}{out}</svg>'


def rink_svg(sh, team, c, w=260, h=340):
    """Half rink, net at top. Dot area ~ xG, filled = goal."""
    cx, ny, sc = w / 2, 26, 5.2
    s = (f'<rect x="4" y="4" width="{w-8}" height="{h-8}" rx="46" fill="#FBF8F2" stroke="#1A1612" stroke-width="2.5"/>'
         f'<line x1="4" x2="{w-4}" y1="{ny}" y2="{ny}" stroke="#B4361B" stroke-width="1.5"/>'
         f'<path d="M{cx-18},{ny} A18 18 0 0 0 {cx+18},{ny}" fill="#9CC3F5" fill-opacity=".45" stroke="#B4361B" stroke-width="1.2"/>'
         f'<line x1="4" x2="{w-4}" y1="{ny+64*sc*.6}" y2="{ny+64*sc*.6}" stroke="#7FA6D9" stroke-width="3"/>'
         + "".join(f'<circle cx="{cx+dx}" cy="{ny+20*sc*.6+14}" r="34" fill="none" stroke="#B4361B" stroke-opacity=".55"/>' for dx in (-68, 68)))
    goal_idx = {min(range(len(sh)), key=lambda i: abs(sh[i][0] - g)) for g in GOAL_SHOT[team]}
    for i, (t, d, ang, xg) in enumerate(sh):
        x = cx + d * math.sin(math.radians(ang)) * sc * .8
        y = ny + d * math.cos(math.radians(ang)) * sc * .55 + 4
        if not (8 < x < w - 8 and ny < y < h - 8): continue
        r = 3 + 26 * math.sqrt(xg / math.pi)
        g = i in goal_idx
        s += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{c if g else "none"}" fill-opacity="{.95 if g else 0}" stroke="{c}" stroke-width="1.8"/>'
    return f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{s}</svg>'


def meter(pct_a):
    return (f'<div class="meter"><div class="mbar"><i style="width:{pct_a}%;background:{AC}"></i><i style="width:{100-pct_a}%;background:{HC}"></i></div>'
            f'<div class="mlab"><span style="color:{AC}">{AN} <b>{pct_a}%</b></span><span style="color:{HC}"><b>{100-pct_a}%</b> {HN}</span></div></div>')


def bar(v, c):  # percentile bar 0-100
    return f'<span class="pbar"><i style="width:{v}%;background:{c}"></i></span><b class="pv">{v}</b>'


CSS = """
:root{--paper:#F4EFE6;--ink:#1A1612;--mute:#4A4238;--red:#B4361B}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1200px;height:1500px;background:var(--paper)}
body{font-family:Inter,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:1200px;height:1500px;padding:14px 44px 10px;display:flex;flex-direction:column;position:relative}
.mock{background:var(--red);color:#fff;font-weight:800;font-size:11px;letter-spacing:.14em;padding:3px 8px;border-radius:3px;margin-left:10px}
h1,.lora,.ls td.t,.cn{font-family:Lora,serif}
.top{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px double var(--ink);padding-bottom:10px;margin-top:4px}
.kicker{font-size:13px;font-weight:800;letter-spacing:.22em;color:var(--red)}
h1{font-weight:700;font-size:50px;line-height:1.04;margin-top:4px}
h1 .v{font-style:italic;color:var(--mute);font-weight:400;font-size:36px}
.sub{font-size:14.5px;font-weight:600;margin-top:4px;color:#2A241E}
.ls{border-collapse:collapse;font-size:15px;font-weight:700}
.ls th{font-size:11px;letter-spacing:.14em;color:var(--mute);padding:0 9px 3px;text-align:center}
.ls td{padding:3px 9px;text-align:center;border-top:1px solid #1A161230}.ls td.t{text-align:left;font-size:17px}
.ls td.f{font-size:20px;font-weight:800}
.deck{font-family:Lora,serif;font-size:19px;line-height:1.35;padding:10px 0 8px}
.calls{display:grid;grid-template-columns:repeat(4,1fr);border-top:4px solid var(--ink);border-bottom:1px solid var(--ink)}
.call{padding:9px 14px 10px 0}.call+.call{border-left:1px solid #1A161230;padding-left:14px}
.call b{display:block;font-family:Lora,serif;font-size:34px;line-height:1;color:var(--red)}
.call span{font-size:13px;line-height:1.3;font-weight:600;display:block;margin-top:4px}
.row{display:flex;gap:26px;margin-top:12px}
.panel{border-top:4px solid var(--ink);padding-top:6px}
.ph{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:4px}
.ph h2{font-size:12.5px;font-weight:800;letter-spacing:.18em}.ph em{font-style:normal;font-size:12.5px;font-weight:700;color:var(--mute)}
.meter{margin-top:6px}.mbar{display:flex;height:22px;gap:3px}.mbar i{display:block;height:100%}
.mlab{display:flex;justify-content:space-between;font-size:14px;font-weight:700;margin-top:5px}.mlab b{font-size:22px;font-family:Lora,serif}
.verdict{font-family:Lora,serif;font-size:21px;font-weight:700;line-height:1.25;margin-top:12px}
.vt{font-size:13.5px;line-height:1.4;margin-top:8px;font-weight:500}
.kv{display:grid;grid-template-columns:1fr auto auto;gap:4px 14px;font-size:14px;margin-top:10px;font-weight:600}
.kv .h{font-size:11px;font-weight:800;letter-spacing:.12em;color:var(--mute)}
.kv b{font-weight:800;text-align:right}
.rinks{display:flex;gap:12px}.rinks .cap{font-size:12.5px;font-weight:800;letter-spacing:.1em;text-align:center;margin-top:2px}
.star{display:grid;grid-template-columns:30px 1fr auto;align-items:center;gap:3px 10px;padding:11px 0;border-bottom:1px solid #1A161230}
.star .n{font-family:Lora,serif;font-size:26px;font-weight:700;color:var(--red)}
.star .cn{font-size:20px;font-weight:700}.star .gs{font-family:Lora,serif;font-size:26px;font-weight:700}
.star .why{grid-column:2/4;font-size:14.5px;font-weight:600}
.pbar{display:inline-block;width:90px;height:9px;background:#1A161214;vertical-align:middle;margin-right:6px}.pbar i{display:block;height:100%}
.pv{font-size:13px}
.st td{padding:8px 6px;font-size:15px;font-weight:600;border-bottom:1px solid #1A161230}.st{border-collapse:collapse;width:100%}
.st th{font-size:11px;letter-spacing:.12em;color:var(--mute);text-align:left;padding:0 6px 3px}
.fp{background:#1A1612;color:#F4EFE6;padding:12px 16px;margin-top:10px}
.fp h3{font-size:12px;letter-spacing:.2em;font-weight:800;color:#F2B8A8}.fp p{font-family:Lora,serif;font-size:18px;line-height:1.35;margin-top:5px}
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:7px;margin-top:auto;font-size:11px;color:#3B342C;line-height:1.5}
footer b{color:var(--ink)}
"""


def page():
    stars = [("1", "Andrei Vasilevskiy", H, "3.41", "41 saves, 2.6 goals saved above expected"),
             ("2", "Sebastian Aho", A, "2.18", "2 goals, 1.4 individual xG, 7 shots"),
             ("3", "Brayden Point", H, "1.97", "OT winner, PP goal, 0.9 individual xG")]
    stars_html = "".join(f'<div class="star"><span class="n">{n}</span><span class="cn" style="color:{build.team_ink(t)}">{nm}</span>'
                         f'<span class="gs">{gs}</span><span class="why">{why}</span></div>' for n, nm, t, gs, why in stars)
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page">
  {build._mh("hockey", size=40, word=24)}
  <header class="top">
    <div><div class="kicker">DID THE RIGHT TEAM WIN? <span class="mock">LAYOUT MOCK · SAMPLE NUMBERS</span></div>
      <h1><span style="color:{HC}">{HN} 4</span> <span class="v">over</span> <span style="color:{AC}">{AN} 3</span></h1>
      <div class="sub">Overtime · Tampa · Game of the Night · Tampa Bay 17-9-2 · Carolina 20-6-3</div></div>
    <table class="ls"><tr><th></th><th>1</th><th>2</th><th>3</th><th>OT</th><th>F</th><th>SOG</th><th>xG</th></tr>
      <tr><td class="t" style="color:{AC}">CAR</td><td>2</td><td>0</td><td>1</td><td>0</td><td class="f">3</td><td>{len(SA)}</td><td>{XGA:.2f}</td></tr>
      <tr><td class="t" style="color:{HC}">TBL</td><td>0</td><td>1</td><td>2</td><td>1</td><td class="f">4</td><td>{len(SH)}</td><td>{XGH:.2f}</td></tr></table>
  </header>
  <div class="deck">Carolina had the puck, the chances and a two-goal lead. Tampa Bay had Vasilevskiy, and that was enough:
    three unanswered goals, the last 2:24 into overtime.</div>
  <div class="calls">
    <div class="call"><b>{LOW:.0f}%</b><span>Tampa Bay's win chance at its low point, down two with 12:00 left</span></div>
    <div class="call"><b>+2.6</b><span>Goals Vasilevskiy saved above expected, his best night this season</span></div>
    <div class="call"><b>41-29</b><span>Shots for Carolina. They lost anyway</span></div>
    <div class="call"><b>3rd</b><span>Comeback from two down for Tampa Bay this season</span></div>
  </div>
  <div class="row">
    <div class="panel" style="flex:0 0 700px"><div class="ph"><h2>HOW IT SWUNG</h2><em>Win chance · dots = goals · shading = power plays</em></div>{wp_svg()}</div>
    <div class="panel" style="flex:1"><div class="ph"><h2>DESERVE TO WIN</h2><em>10,000 replays</em></div>
      {meter(DTW_A)}
      <div class="verdict">Carolina deserved this one about 7 times in 10.</div>
      <div class="vt">Replaying every shot at league-average goaltending, Carolina wins 71% of the time. The difference was in goal.</div>
      <div class="kv"><span class="h"></span><span class="h" style="color:{AC}">CAR</span><span class="h" style="color:{HC}">TBL</span>
        <span>5-on-5 xG share</span><b>63%</b><b>37%</b><span>High-danger chances</span><b>14</b><b>8</b>
        <span>Power plays (goals)</span><b>1 (0)</b><b>2 (1)</b></div>
    </div>
  </div>
  <div class="row">
    <div class="panel" style="flex:0 0 520px"><div class="ph"><h2>THE SHOTS SAID</h2><em>Cumulative expected goals · dots = goals</em></div>{xg_svg()}</div>
    <div class="panel" style="flex:1"><div class="ph"><h2>WHERE THEY CAME FROM</h2><em>Circle size = xG · filled = goal</em></div>
      <div class="rinks"><div>{rink_svg(SA, A, AC)}<div class="cap" style="color:{AC}">CAROLINA · {len(SA)} shots on goal</div></div>
      <div>{rink_svg(SH, H, HC)}<div class="cap" style="color:{HC}">TAMPA BAY · {len(SH)} shots on goal</div></div></div></div>
  </div>
  <div class="row">
    <div class="panel" style="flex:0 0 520px"><div class="ph"><h2>FINE PRINT STARS</h2><em>FP Game Score</em></div>{stars_html}</div>
    <div class="panel" style="flex:1"><div class="ph"><h2>IN GOAL</h2><em>Percentile vs. all starts this season</em></div>
      <table class="st"><tr><th>Goalie</th><th>Saves</th><th>GSAx</th><th>Percentile</th></tr>
        <tr><td style="color:{HC}"><b>Vasilevskiy</b></td><td>38/41</td><td><b>+2.6</b></td><td>{bar(97, HC)}</td></tr>
        <tr><td style="color:{AC}"><b>Andersen</b></td><td>25/29</td><td><b>−0.9</b></td><td>{bar(24, AC)}</td></tr></table>
      <div class="fp"><h3>THE FINE PRINT</h3><p>Tampa Bay's comeback came on {sum(x for t,*_,x in SH if t>41):.2f} expected goals after Aho's second.
        Carolina's 3-1 lead was built on {sum(x for t,*_,x in SA if t<=41):.2f}.</p></div></div>
  </div>
  <footer><div><b>Expected goals (xG)</b>: chance a shot scores, from The Fine Print's shot model. <b>Deserve to win</b>: every shot replayed 10,000 times at average goaltending.
    <b>FP Game Score</b>: box score plus individual xG; goalies by goals saved above expected.</div>
    <div style="text-align:right;white-space:nowrap"><b>SAMPLE DATA</b> · layout mock<br>Play-by-play: TBD</div></footer>
</div></body></html>"""


if __name__ == "__main__":
    h = OUT.with_suffix(".html"); h.write_text(page())
    subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=2", "--window-size=1200,1500", f"--screenshot={OUT}", h.as_uri()],
                   check=True, capture_output=True)
    print("wrote", OUT)
