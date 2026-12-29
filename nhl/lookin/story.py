"""First period story cards: one team's period against (1) what our numbers expected and (2) its last game.

    python3 nhl/lookin/story.py <lookin dir with facts.json + events.json> <expected.json> <copy.json> <out dir>

Three versions of one story, all 3:4 phone cards: v1 table, v2 chance race, v3 rink. Posts nothing.
expected.json: {TEAM: {xg, sog, goals, hq, near, unb}, "curve": share of a first period's xG by minute, "fla": last game's first period shots}
Expected counts are opponent-adjusted first period averages (ridge fit on team, opponent, home ice), so they come from this season's games.
Empty-net shots are left out, as on the recaps. "Close" = unblocked shots within 20 feet of the net.
"""
import json, math, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from visual.cards import shell, render  # noqa: E402
from visual.platforms import CARD_TALL as SIZE  # noqa: E402
from brand import team_logo  # noqa: E402
import logo_ink  # noqa: E402

d, expf, copyf, out = map(pathlib.Path, sys.argv[1:5])
F = json.loads((d / "facts.json").read_text()); EV = json.loads((d / "events.json").read_text())
X, C = json.loads(expf.read_text()), json.loads(copyf.read_text())
ME, OPP, LAST = C["team"], C["opp"], C["last_opp"]
INK, GR = "#1A1612", "#8A8072"
cm, co = logo_ink.inks("nhl", ME, OPP); cl = logo_ink.inks("nhl", ME, LAST)[1]
S = [s for s in EV["shots"] if s["period"] == 1 and not s["empty_net"]]
over = F["period"] > 1 or "End of 1st" in F["through"] or F["through"].startswith("Final")
sec = 1200 if over else F["sec"]
k = sec / 60; i = min(int(k), 19); share = X["curve"][i] + (X["curve"][i + 1] - X["curve"][i]) * (k - i)
L = [s for s in X["fla"] if s["sec"] <= sec]


def tally(shots, t, last=False):
    q = [s for s in shots if s["team"] == t]
    return dict(goals=sum(s["goal"] for s in q), xg=sum(s["xg"] for s in q), sog=sum(s["type"] != "missed-shot" for s in q),
                near=sum(s["depth"] > 0 and math.hypot(s["depth"], s["lat"]) <= 20 for s in q))


now = {t: tally(S, t) for t in (ME, OPP)}; prev = {ME: tally(L, ME), "opp": tally(L, LAST)}
# expected so far: the full-period expectation scaled by how much of a normal first period's chances have come by this minute
want = {t: {m: X[t][m] * share for m in ("goals", "xg", "sog", "near")} for t in (ME, OPP)}
left = 1200 - sec
clock = "End of 1st" if over else f"{left // 60}:{left % 60:02d} left in the 1st"
f = lambda m, v, e=False: f"{v:.2f}" if m == "xg" else f"{v:.1f}" if e else str(int(v))
name = F["teams"][ME]["name"], F["teams"][OPP]["name"]
# goals the feed has by the cutoff, checked against the scoreboard
gl = {t: sum(s["goal"] for s in EV["shots"] if s["period"] == 1 and s["team"] == t) for t in (ME, OPP)}
score = (f'<div class="sb"><span>{team_logo("nhl", ME, 34, tight=True)}<b style="color:{cm}">{gl[ME]}</b></span><span class="cl">{clock}</span>'
         f'<span><b style="color:{co}">{gl[OPP]}</b>{team_logo("nhl", OPP, 34, tight=True)}</span></div>')
CSS = """.sb{display:flex;align-items:center;justify-content:space-between;margin-top:8px}.sb span{display:flex;align-items:center;gap:10px}.sb b{font:800 32px Inter}.sb .cl{font:700 18px Inter}
h1{font-size:31px;margin:6px 0 4px}.deck{font-size:18px;line-height:1.28;margin-bottom:6px}
table{width:100%;border-collapse:collapse;table-layout:fixed}th{font:700 16px/1.15 Inter;text-align:center;padding:4px 0;border-bottom:2px solid #1A1612;vertical-align:bottom}
th:first-child,td:first-child{text-align:left;width:186px}td{text-align:center;font:600 20px Inter;padding:5px 0;border-bottom:1px solid #D9D2C4}td:first-child{font:600 18px Inter}
td.n{font:800 25px Inter;background:#E6E0D3}th.n{background:#E6E0D3}td.g{color:#6B6256}.sec td{font:800 18px Inter!important;padding:9px 0 3px;border-bottom:1px solid #1A1612}
.lab{font:800 18px Inter;display:flex;align-items:center;gap:6px;margin:6px 0 2px}.lab i{font:600 16px Inter;font-style:normal;color:#4A4239;margin-left:auto}svg text{font-family:Inter}svg{display:block;flex:none}"""
head = lambda v: f'{score}<h1>{C[v]["h"]}</h1><div class="deck">{C[v]["d"]}</div>'
eb = "After one" if over else "Live"
SRC = "Data: NHL. Fine Print model."
P = []

# ---- v1: Saturday, should be, tonight
lab = dict(goals="Goals", xg="Expected goals", sog="Shots on goal", near="Shots within 20 ft")
sec_ = lambda title, t, p, c: (f'<tr class="sec"><td colspan="4" style="color:{c}">{title}</td></tr>' + "".join(
    f'<tr><td>{lab[m]}</td><td class="g">{f(m, p[m])}</td><td>{f(m, want[t][m], True)}</td><td class="n" style="color:{c}">{f(m, now[t][m])}</td></tr>'
    for m in ("goals", "xg", "sog", "near")))
b = head("v1") + (f'<table><tr><th></th><th>{C["last_short"] if over else C["last_same"]}</th><th>{"Expected tonight" if over else "Expected by now"}</th><th class="n">Actual tonight</th></tr>'
     + sec_(f"What the {name[0]} created", ME, prev[ME], cm) + sec_(f"What the {name[0]} gave up", OPP, prev["opp"], co) + '</table>')
P.append(shell("hockey", b, eyebrow=eb, source=C.get("note", "Data: NHL. Fine Print model."), size=SIZE, css=CSS))

# ---- v2: the chance race
W, H = 488, 178
top = max([sum(s["xg"] for s in q if s["team"] == t) for q, t in ((S, ME), (S, OPP), (L, ME), (L, LAST))] + [X[OPP]["xg"], X[ME]["xg"]]) * 1.12
px = lambda s: 8 + s / 1200 * (W - 150); py = lambda v: H - 24 - v / top * (H - 34)


def panel(t, lt, c):
    def step(shots, tm, end):
        x, v, pts, g = 0, 0, [(0, 0)], []
        for s in sorted((s for s in shots if s["team"] == tm), key=lambda s: s["sec"]):
            pts += [(s["sec"], v)]; v += s["xg"]; pts += [(s["sec"], v)]
            if s["goal"]: g.append((s["sec"], v))
        return pts + [(end, v)], g, v
    path = lambda pts: " ".join(f"{px(a):.1f},{py(b_):.1f}" for a, b_ in pts)
    a, ga, va = step(S, t, sec); z, gz, vz = step(L, lt, sec)
    e = [(60 * j, X[t]["xg"] * X["curve"][j]) for j in range(21)]
    s = "".join(f'<line x1="{px(q)}" x2="{px(q)}" y1="6" y2="{H - 24}" stroke="#D9D2C4"/><text x="{px(q)}" y="{H - 5}" font-size="16" fill="#4A4239" text-anchor="{an}">{q // 60}{" min" if q else ""}</text>'
                for q, an in ((0, "start"), (600, "middle"), (1200, "middle")))
    s += f'<line x1="8" x2="{px(1200)}" y1="{py(0)}" y2="{py(0)}" stroke="{INK}" stroke-width="2"/>'
    s += f'<polyline points="{path(z)}" fill="none" stroke="{GR}" stroke-width="3"/><polyline points="{path(e)}" fill="none" stroke="{INK}" stroke-width="2.5" stroke-dasharray="6 5"/><polyline points="{path(a)}" fill="none" stroke="{c}" stroke-width="5"/>'
    for q, v in gz: s += f'<circle cx="{px(q)}" cy="{py(v)}" r="6" fill="#F4EFE6" stroke="{GR}" stroke-width="3"/>'
    for q, v in ga: s += f'<circle cx="{px(q)}" cy="{py(v)}" r="8" fill="#F4EFE6" stroke="{c}" stroke-width="4"/>'
    ls = sorted([[py(vz), f"{C['last_word']} {vz:.2f}", "#6B6256", 700], [py(X[t]["xg"]) if over else py(want[t]["xg"]), f"Expected {want[t]['xg']:.2f}", INK, 700], [py(va), f"Tonight {va:.2f}", c, 800]])
    for j in range(1, 3): ls[j][0] = max(ls[j][0], ls[j - 1][0] + 20)
    lim = H - 26
    for j in (2, 1, 0):
        ls[j][0] = min(ls[j][0], lim); lim = ls[j][0] - 20
    return s + "".join(f'<text x="{px(1200) + 8}" y="{y + 6:.1f}" font-size="16" font-weight="{w}" fill="{col}">{tx}</text>' for y, tx, col, w in ls)


b = head("v2") + "".join(f'<div class="lab" style="color:{c}">{ti}<i>expected goals</i></div><svg width="{W}" height="{H}">{panel(t, lt, c)}</svg>'
                         for t, lt, c, ti in ((ME, ME, cm, f"{name[0]} chances"), (OPP, LAST, co, "Chances against them")))
P.append(shell("hockey", b, eyebrow=eb, source="Circles are goals. Data: NHL.", size=SIZE, css=CSS))

# ---- v3: the ice, last game over tonight. Lightning always shoot right.
RW, RH = 488, 176
sx = RW / 200; sy = RH / 85


def rink(shots, opp, c):
    s = f'<rect x="1.5" y="1.5" width="{RW - 3}" height="{RH - 3}" rx="50" fill="#FBF9F4" stroke="{INK}" stroke-width="2.5"/><line x1="{RW / 2}" x2="{RW / 2}" y1="2" y2="{RH - 2}" stroke="#D8A49A" stroke-width="3"/>'
    for g in (1, -1):
        s += (f'<line x1="{(100 + g * 25) * sx}" x2="{(100 + g * 25) * sx}" y1="2" y2="{RH - 2}" stroke="#A9BCD6" stroke-width="3"/>'
              f'<line x1="{(100 + g * 89) * sx}" x2="{(100 + g * 89) * sx}" y1="9" y2="{RH - 9}" stroke="#D8A49A" stroke-width="1.5"/>'
              f'<rect x="{(100 + g * 89) * sx - (0 if g > 0 else 7)}" y="{RH / 2 - 7}" width="7" height="14" fill="none" stroke="{INK}" stroke-width="2"/>')
    for q in sorted(shots, key=lambda q: (q["goal"], -q["xg"])):
        g = 1 if q["team"] == ME else -1; col = cm if g > 0 else c
        x = (100 + g * (89 - q["depth"])) * sx; y = (42.5 + g * q["lat"]) * sy; r = 3 + 26 * math.sqrt(q["xg"]) * .75
        s += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{col}" fill-opacity="{.95 if q["goal"] else .32}" stroke="{col}" stroke-width="2"/>'
        if q["goal"]: s += f'<text x="{x:.1f}" y="{y + 6:.1f}" font-size="16" font-weight="800" fill="#fff" text-anchor="middle">G</text>'
    return f'<svg width="{RW}" height="{RH}">{s}</svg>'


def cap(title, a, o, c, on):
    return (f'<div class="lab" style="margin-top:7px"><span style="color:{c}">{on} {o["xg"]:.2f}</span><span style="margin:auto">{title}</span><span style="color:{cm}">{name[0]} {a["xg"]:.2f}</span></div>')


b = head("v3") + cap(C["last_short"] if over else C["last_same"], prev[ME], prev["opp"], cl, C["last_name"]) + rink(L, LAST, cl) + cap("Tonight", now[ME], now[OPP], co, name[1]) + rink(S, OPP, co)
P.append(shell("hockey", b, eyebrow=eb, source="Bigger circle, better chance. G: goal.<br>Totals are expected goals. Data: NHL.", size=SIZE, css=CSS.replace("h1{font-size:31px", "h1{font-size:28px")))
# ---- v4: chance race over the table (Eric's pick, Dec 28 2026: "a combo of card 1 and 2")
# Eric's line rules, Dec 28: tonight = team color, solid, stepped shot by shot; last game = black, dotted; both axes labeled.
# Tonight against last game only: no expected line or column.
PW, PH, PL = 238, 176, 32
top4 = max([sum(s["xg"] for s in q if s["team"] == t) for q, t in ((S, ME), (S, OPP), (L, ME), (L, LAST))]) * 1.06
DOT = ' stroke-dasharray="0.1 7" stroke-linecap="round"'
qx = lambda s: PL + s / 1200 * (PW - PL - 10); qy = lambda v: PH - 42 - v / top4 * (PH - 50)


def mini(t, lt, c):
    def step(shots, tm):
        v, pts, g = 0, [(0, 0)], []
        for s in sorted((s for s in shots if s["team"] == tm), key=lambda s: s["sec"]):
            pts.append((s["sec"], v)); v += s["xg"]; pts.append((s["sec"], v))
            if s["goal"]: g.append((s["sec"], v))
        return pts + [(sec, v)], g
    line = lambda pts, col, w, dash="": f'<polyline points="{" ".join(f"{qx(a):.1f},{qy(b_):.1f}" for a, b_ in pts)}" fill="none" stroke="{col}" stroke-width="{w}"{dash}/>'
    a, ga = step(S, t); z, _ = step(L, lt)
    tick = 1.0 if top4 > 3 else 0.5
    s = ""
    for n in range(int(top4 / tick) + 1):
        y = qy(n * tick)
        s += f'<line x1="{PL}" x2="{qx(1200)}" y1="{y:.1f}" y2="{y:.1f}" stroke="{INK if n == 0 else "#D9D2C4"}" stroke-width="{2 if n == 0 else 1.5}"/><text x="{PL - 6}" y="{y + 5:.1f}" font-size="16" fill="#4A4239" text-anchor="end">{n * tick:.1f}</text>'
    s += "".join(f'<text x="{qx(60 * q):.1f}" y="{PH - 23}" font-size="16" fill="#4A4239" text-anchor="middle">{q}</text>' for q in (0, 5, 10, 15, 20))
    s += f'<text x="{(PL + qx(1200)) / 2:.1f}" y="{PH - 5}" font-size="16" fill="#4A4239" text-anchor="middle">Minutes played</text>'
    s += line(z, INK, 3.5, DOT) + line(a, c, 3.5)
    s += "".join(f'<circle cx="{qx(q):.1f}" cy="{qy(v):.1f}" r="4.5" fill="{c}"/>' for q, v in a[2:-1:2])      # one dot per shot, so the steps read
    for q, v in ga:
        s += f'<circle cx="{qx(q):.1f}" cy="{qy(v):.1f}" r="7" fill="#F4EFE6" stroke="{c}" stroke-width="4"/><text x="{min(max(qx(q), PL + 18), PW - 20):.1f}" y="{max(qy(v) - 13, 14):.1f}" font-size="16" font-weight="700" fill="{c}" text-anchor="middle">Goal</text>'
    return f'<svg width="{PW}" height="{PH}">{s}</svg>'


CSS4 = CSS + """h1{font-size:29px;margin:6px 0 4px}.deck{font-size:19px;line-height:1.25;margin-bottom:8px}.sb{margin-top:8px}
.two{display:flex;justify-content:space-between}.two .lab{margin:0 0 2px;font-size:18px;white-space:nowrap}
.key{display:flex;justify-content:center;gap:22px;font:600 16px Inter;margin:3px 0 4px}.yl{font:500 16px Inter;color:#4A4239;margin-bottom:3px}.key span{display:flex;align-items:center;gap:7px}
th{font-size:17px;padding:3px 0 5px}th:first-child,td:first-child{width:200px}th{white-space:nowrap}tr.r td{font-size:21px;padding:2px 0;border-bottom:0}tr.r td:first-child{font-size:19px}tr.r td.n{font-size:26px}
tr.sec td.n{background:#E6E0D3}tr.sec td{font-size:19px!important;padding:3px 0 0;border-bottom:0;border-top:1px solid #C9C0AF}tr.first td{border-top:0}"""
dash = lambda col, w, ds="": f'<svg width="30" height="8"><line x1="2" x2="29" y1="4" y2="4" stroke="{col}" stroke-width="{w}"{ds}/></svg>'
# Two rows a side (Eric, Dec 28: "clean up the visual a bit"): goals are in the score line, close shots stay in the facts
row4 = lambda title, t, p, c, first="", then="", now_="": f'<tr class="sec {first}"><td style="color:{c if first else INK}">{title}</td><td style="text-align:center;color:#6B6256">{then}</td><td class="n" style="color:{c}">{now_}</td></tr>' + "".join(
    f'<tr class="r"><td>{lab[m]}</td><td class="g">{f(m, p[m])}</td><td class="n" style="color:{c}">{f(m, now[t][m])}</td></tr>' for m in ("sog", "xg"))
yl = '<div class="yl">xG added up, shot by shot</div>'
b = head("v4") + (f'<div class="two"><div><div class="lab" style="color:{cm}">{name[0]} chances (xGF)</div>{yl}{mini(ME, ME, cm)}</div><div><div class="lab" style="color:{co}">Chances against (xGA)</div>{yl}{mini(OPP, LAST, co)}</div></div>'
    f'<div class="key"><span>{dash(cm, 5)}{dash(co, 5)}Tonight at {C["opp_place"]}</span><span>{dash(INK, 4, DOT)}Saturday at {C["last_place"]}</span></div>'
    + f'<table><tr><th></th><th>{C["last_short"] if over else C["last_same"]}</th><th class="n">Tonight</th></tr>'
    + row4(f"{name[0]}", ME, prev[ME], cm, "first") + row4("Against them", OPP, prev["opp"], co, then=C["last_place"], now_=C["opp_place"]) + '</table>')
P.append(shell("hockey", b, eyebrow=eb, source=C.get("note", "Data: NHL. Fine Print model."), size=SIZE, css=CSS4))
out.mkdir(parents=True, exist_ok=True)
print(F["through"], "| goals", gl, "| share", round(share, 3)); print("now", now); print("want", want); print("prev", prev)
print(render(P, out / "v", size=SIZE, strict=False))
