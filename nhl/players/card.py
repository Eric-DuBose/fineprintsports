"""One-page NHL player card, on demand.

python3 nhl/players/card.py "Vasilevskiy" [--out DIR]   ->  DIR/<name>-<date>.png (2400 x 3000) and .json (the facts)
Goalies and skaters share one layout. Every number comes from card_facts.py. Posts nothing.
House rules: Inter only, no bar, pie or ring charts, exact logo colors, each headline stat with its rank and last-10 trend.
"""
import argparse, datetime as dt, html, json, math, pathlib, re, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE)]
import brand, logo_ink  # noqa: E402
import card_facts as CF  # noqa: E402

INK, MUTE, RULE, GOOD, BAD, PAPER = "#1A1612", "#5A5147", "#1A161226", "#1E7A4C", "#B4361B", "#F4EFE6"
TEAM = {"ANA": "Anaheim Ducks", "BOS": "Boston Bruins", "BUF": "Buffalo Sabres", "CAR": "Carolina Hurricanes", "CBJ": "Columbus Blue Jackets", "CGY": "Calgary Flames",
        "CHI": "Chicago Blackhawks", "COL": "Colorado Avalanche", "DAL": "Dallas Stars", "DET": "Detroit Red Wings", "EDM": "Edmonton Oilers", "FLA": "Florida Panthers",
        "LAK": "Los Angeles Kings", "MIN": "Minnesota Wild", "MTL": "Montréal Canadiens", "NJD": "New Jersey Devils", "NSH": "Nashville Predators", "NYI": "New York Islanders",
        "NYR": "New York Rangers", "OTT": "Ottawa Senators", "PHI": "Philadelphia Flyers", "PIT": "Pittsburgh Penguins", "SEA": "Seattle Kraken", "SJS": "San Jose Sharks",
        "STL": "St. Louis Blues", "TBL": "Tampa Bay Lightning", "TOR": "Toronto Maple Leafs", "UTA": "Utah Mammoth", "VAN": "Vancouver Canucks", "VGK": "Vegas Golden Knights",
        "WPG": "Winnipeg Jets", "WSH": "Washington Capitals"}
POS = {"C": "Center", "L": "Left wing", "R": "Right wing", "D": "Defense", "G": "Goalie"}

ordinal = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
signed = lambda v, nd=1: (f"{0:.{nd}f}" if round(v, nd) == 0 else f"{'+' if v > 0 else '−'}{abs(v):.{nd}f}")
pct3 = lambda v: "–" if v is None or math.isnan(v) else f"{v:.3f}".lstrip("0")
whole = lambda v: f"{v:.0f}"
share = lambda v: "–" if math.isnan(v) else f"{v:.0%}"
plural = lambda n, w: f"{n} {w}{'' if n == 1 else 's'}"
# key -> (name, table header, format)
STAT = {"gsae": ("Goals saved above expected", "Goals saved<br>above exp.", signed), "svp": ("Save percentage", "Save %", pct3),
        "hqsv": ("Save % on the best chances", "Save % on<br>best chances", pct3), "strong": ("Starts better than expected", "Starts better<br>than expected", share),
        "p": ("Points", "Points", whole), "g": ("Goals", "Goals", whole), "a": ("Assists", "Assists", whole), "ixg": ("Expected goals", "Expected<br>goals", lambda v: f"{v:.1f}"),
        "p60": ("Points per 60 minutes", "Points<br>per 60", lambda v: f"{v:.2f}"), "toi": ("Ice time", "Ice time", lambda v: f"{int(v)}:{int(v % 1 * 60):02d}"),
        "fin": ("Goals above expected", "Goals above<br>expected", signed)}

CSS = f"""
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:1200px;background:{PAPER}}}
body{{font-family:Inter,sans-serif;color:{INK};-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}}
.page{{width:1200px;height:1500px;padding:16px 44px 14px;display:flex;flex-direction:column;justify-content:space-between;overflow:hidden}}
.who{{display:flex;align-items:center;gap:26px}} .who h1{{font-size:68px;line-height:1;font-weight:800;letter-spacing:-.025em;white-space:nowrap}}
.who p{{font-size:18px;font-weight:500;margin-top:9px;white-space:nowrap}} .who p b{{font-weight:700}}
.story{{border-top:3px double {INK};padding-top:12px}} .story b{{display:block;font-size:27px;font-weight:750;letter-spacing:-.012em;line-height:1.2}}
.story span{{display:block;font-size:19px;margin-top:5px;line-height:1.35}}
.big{{display:grid;grid-template-columns:repeat(4,1fr);border-top:4px solid {INK};border-bottom:1px solid {INK}}}
.big>div{{padding:11px 0 12px 20px;border-left:1px solid {RULE}}} .big>div:first-child{{padding-left:0;border:0}}
.big h3{{font-size:16px;font-weight:650;white-space:nowrap}} .big .v{{font-size:58px;font-weight:800;letter-spacing:-.03em;line-height:1.08}}
.big .r{{font-size:19px;font-weight:700}} .big .r i{{font-style:normal;font-weight:500;color:{MUTE}}} .big .l{{font-size:16px;margin-top:3px;font-weight:500;white-space:nowrap}}
.two{{display:grid;grid-template-columns:1fr 452px;gap:38px}} .panel{{border-top:4px solid {INK};padding-top:7px}}
.ph{{display:flex;justify-content:space-between;align-items:baseline;gap:14px}} .ph h2{{font-size:21px;font-weight:750;white-space:nowrap}}
.ph em{{font-style:normal;font-size:15px;color:{MUTE};font-weight:500;text-align:right}}
table{{border-collapse:collapse;width:100%}} th{{font-size:14.5px;font-weight:650;line-height:1.2;text-align:center;vertical-align:bottom;padding:2px 4px 6px;border-bottom:1.5px solid {INK}}}
td{{font-size:18px;font-weight:600;text-align:center;padding:4.5px 4px;border-bottom:1px solid {RULE};white-space:nowrap}} th:first-child,td:first-child{{text-align:left}}
tr.now td{{font-weight:800}} .chip{{display:inline-block;width:52px;margin-left:9px;padding:3px 0;border-radius:4px;font-size:15px;font-weight:700;text-align:center}}
.val{{display:inline-block;width:58px;text-align:right}}
.ten{{display:grid;grid-template-columns:repeat(10,1fr);margin-top:6px}} .ten>div{{text-align:center;border-left:1px solid {RULE};padding:2px 0}} .ten>div:first-child{{border:0}}
.ten .d{{font-size:14px;color:{MUTE};font-weight:500}} .ten .s{{font-size:15.5px;font-weight:650;white-space:nowrap}} .ten .m{{font-size:20px;font-weight:800;margin-top:4px;white-space:nowrap}}
.ten .n{{font-size:14.5px;font-weight:500;margin-top:2px;white-space:nowrap}}
.fine{{border-top:1px solid {INK};padding-top:8px;font-size:14.5px;line-height:1.45}} .fine b{{font-weight:750}}
"""


def tint(c, a):
    """Chip colors: the team color at strength a on paper, with text that reads on it."""
    rgb = [int(c[i:i + 2], 16) for i in (1, 3, 5)]; bg = [int(PAPER[i:i + 2], 16) for i in (1, 3, 5)]
    m = [x * a + y * (1 - a) for x, y in zip(rgb, bg)]
    lum = sum(w * (v / 255) ** 2.2 for w, v in zip((.2126, .7152, .0722), m))
    return f"background:rgb({','.join(f'{v:.0f}' for v in m)});color:{'#fff' if lum < .2 else INK}"


def chip(rank, c):
    if not rank: return '<span class="chip"></span>'
    r, n = rank
    return f'<span class="chip" style="{tint(c, .06 + .86 * (1 - (r - 1) / max(n - 1, 1)) ** 2.2)}">{ordinal(r)}</span>'


def bio(F):
    b, out = F["bio"], []
    if b.get("birth_date"):
        born, on = dt.date.fromisoformat(b["birth_date"]), dt.date.fromisoformat(F["through"])
        out.append(f"Age {on.year - born.year - ((on.month, on.day) < (born.month, born.day))}")
    if b.get("height_in"): out.append(f"{int(b['height_in']) // 12}'{int(b['height_in']) % 12}\", {int(b['weight_lb'])} lb")
    if F["hand"] in ("L", "R"): out.append(("Catches " if F["goalie"] else "Shoots ") + {"L": "left", "R": "right"}[F["hand"]])
    if b.get("draft_pick"): out.append(f"Drafted {ordinal(int(b['draft_pick']))} in {int(b['draft_year'])} ({b['draft_team']})")
    elif b: out.append("Undrafted")
    return " · ".join(out)


def story(F):
    """A headline and one line under it, built from the facts."""
    L, last, runs, gp = F["line"], F["name"].split(" ", 1)[-1], F["runs"], F["line"]["gp"]
    prev = next((r["y"] for r in runs[:-1][::-1][:1] if len(r["y"]) > gp), None)
    if F["goalie"]:
        v, rk = L["gsae"], F["stats"]["gsae"]["rank"]; n = round(abs(v))
        a = (f"{last} has allowed {n} {'fewer' if v > 0 else 'more'} goal{'' if n == 1 and v < 0 else 's'} than an average goalie on the same shots" if n else
             f"{last} has allowed about as many goals as an average goalie on the same shots")
        s = [f"That ranks {ordinal(rk[0])} of {rk[1]} goalies this season."] if rk else [f"He needs {CF.MIN_NOW} games to be ranked."]
        if prev:
            q = round(prev[gp]); s.append(f"After {gp} games last season he was {'even with' if not q else f'{abs(q)} ' + ('better than' if q > 0 else 'worse than')} average.")
        return a, " ".join(s)
    p, rk = int(L["p"]), F["stats"]["p"]["rank"]
    a = f"{last} has {plural(p, 'point')} in {plural(gp, 'game')}" + (f", {ordinal(rk[0])} among {F['group']}" if rk else "")
    s = []
    if prev:
        q = p - int(prev[gp]); s.append(f"He had {int(prev[gp])} after {plural(gp, 'game')} last season{', the same pace' if not q else ''}.")
    d = round(L["fin"]); n = abs(d)
    s.append(f"Empty nets aside, he has {'about as many goals as' if not n else f"{n} {'more' if d > 0 else 'fewer'} goal{'s' if n > 1 or d < 0 else ''} than"} an average shooter on the same shots.")
    return a, " ".join(s)


def big(F, c):
    o = ""
    for k in (("gsae", "svp", "hqsv", "strong") if F["goalie"] else ("p", "g", "ixg", "p60")):
        s, f = F["stats"][k], STAT[k][2]
        ar = {"up": f'<b style="color:{GOOD}">▲</b>', "down": f'<b style="color:{BAD}">▼</b>', "flat": f'<b style="color:{MUTE}">▬</b>', None: ""}[s["arrow"]]
        r = f'{ordinal(s["rank"][0])} <i>of {s["rank"][1]}</i>' if s["rank"] else "<i>Not ranked yet</i>"
        l10 = f'{int(F["l10"]["n_strong"])} of {int(F["l10"]["starts"])}' if k == "strong" else f(s["l10"])
        o += f'<div><h3>{STAT[k][0]}</h3><div class="v" style="color:{c}">{f(s["v"])}</div><div class="r">{r}</div><div class="l">Last 10: <b>{l10}</b> {ar}</div></div>'
    return f'<div class="big">{o}</div>'


def spread(ys, gap, lo, hi):
    """Nudge label heights apart, keeping their order and staying inside lo..hi."""
    idx = sorted(range(len(ys)), key=lambda i: ys[i]); y = [ys[i] for i in idx]
    for _ in range(400):
        for i in range(len(y) - 1):
            d = gap - (y[i + 1] - y[i])
            if d > 0: y[i] -= d / 2; y[i + 1] += d / 2
        if y: y[0] = max(y[0], lo); y[-1] = min(y[-1], hi)
    out = [0] * len(ys)
    for i, v in zip(idx, y): out[i] = v
    return out


def runs(F, c, w=622, h=318):
    """Each season as one running line by games played: this season in the team color, last season in ink, older ones pale."""
    R, L0, R0, T, B = F["runs"], 40, 128, 14, 28
    lo, hi = min(min(r["y"]) for r in R), max(max(r["y"]) for r in R)
    n = max(82 if not F["goalie"] else 20, max(len(r["y"]) - 1 for r in R)); n = math.ceil(n / 10) * 10 if F["goalie"] else n
    span = max(hi - lo, 1); step = next(s for s in (1, 2, 5, 10, 20, 25, 50) if span / s <= 6)
    lo, hi = math.floor(lo / step) * step, max(math.ceil(hi / step), math.floor(lo / step) + 1) * step
    X, Y = lambda i: L0 + (w - L0 - R0) * i / n, lambda v: T + (h - T - B) * (hi - v) / (hi - lo)
    o = ""
    for v in range(lo, hi + 1, step):
        z = v == 0
        o += (f'<line x1="{L0}" x2="{w - R0}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{INK}" stroke-width="{1.5 if z else 1}" stroke-opacity="{.75 if z else .13}"/>'
              f'<text x="{L0 - 8}" y="{Y(v) + 5:.1f}" text-anchor="end" font-size="14" fill="{MUTE}">{signed(v, 0) if F["goalie"] else v}</text>')
    for i in range(0, n + 1, 10 if n <= 70 else 20):
        o += f'<text x="{X(i):.1f}" y="{h - 8}" text-anchor="middle" font-size="14" fill="{MUTE}">{f"Game {i}" if i and i + (10 if n <= 70 else 20) > n else i or ""}</text>'
    sty = lambda i: (c, 5, 1) if i == len(R) - 1 else (INK, 2.4, .8) if i == len(R) - 2 else (INK, 1.7, .3)
    ends = spread([Y(r["y"][-1]) for r in R], 19, T + 4, h - B)
    for i, r in enumerate(R):
        col, sw, op = sty(i); m = len(r["y"]) - 1
        pts = " ".join(f"{X(j):.1f},{Y(v):.1f}" for j, v in enumerate(r["y"]))
        o += f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="{sw}" stroke-opacity="{op}" stroke-linejoin="round" stroke-linecap="round"/>'
        x, y = X(m), Y(r["y"][-1]); lx = w - R0 + 14
        if i < len(R) - 1 or m > n * .9:
            o += f'<path d="M{x + 3:.1f},{y:.1f} L{lx - 4},{ends[i]:.1f}" stroke="{INK}" stroke-opacity=".22" stroke-dasharray="2 3" fill="none"/>'
    for i, r in enumerate(R):   # labels last, on top of every line
        col, sw, op = sty(i); m, v = len(r["y"]) - 1, r["y"][-1]; t = signed(v, 0) if F["goalie"] else f"{v:.0f}"
        if i == len(R) - 1:
            x, y = X(m), Y(v); o += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6.5" fill="{c}" stroke="{PAPER}" stroke-width="2"/>'
            if m <= n * .9:
                near = [Y(q["y"][k]) for q in R[:-1] for k in range(m, min(len(q["y"]), m + 14))]
                ty = max((y + 5, y - 16, y + 27, y - 34, y + 46), key=lambda u: (min([abs(u - 5 - g) for g in near] + [30]) >= 12, -abs(u - y)))
                o += f'<text x="{x + 13:.1f}" y="{ty:.1f}" font-size="18" font-weight="800" fill="{c}" stroke="{PAPER}" stroke-width="5" paint-order="stroke">Now {t}</text>'
                continue
        o += f'<text x="{w - R0 + 16}" y="{ends[i] + 5:.1f}" font-size="15" font-weight="{800 if i == len(R) - 1 else 700 if i == len(R) - 2 else 500}" fill="{col if op > .5 else MUTE}">{r["season"]}: {t}</text>'
    return f'<svg width="{w}" height="{h}" style="display:block">{o}</svg>'


def rink(F, c, w=452, h=318):
    """The attacking end, net at the top, split into the recap's five areas: goals against what an average player gives."""
    k = w / 85; cx = w / 2; top = 11 * k; X = lambda x: cx + x * k; Y = lambda y: top + y * k
    bot = (h - top) / k
    slot = [(-9, 0), (-11, 20), (11, 20), (9, 0)]
    P = {"Inner slot": slot, "High slot": [(-14, 20), (14, 20), (14, 38), (-14, 38)],
         "Left side": [(-43, -11), (0, -11), (0, 0), (-9, 0), (-11, 20), (-14, 20), (-14, 38), (-43, 38)], "Right side": [(43, -11), (0, -11), (0, 0), (9, 0), (11, 20), (14, 20), (14, 38), (43, 38)],
         "Point": [(-43, 38), (43, 38), (43, bot), (-43, bot)]}
    at = {"Inner slot": (0, 8.5), "High slot": (0, 27), "Left side": (-27, 13), "Right side": (27, 13), "Point": (0, 42)}
    o = f'<defs><clipPath id="ice"><path d="M1.5,{h} V{26 * k} A{26 * k},{26 * k} 0 0 1 {27.5 * k},1.5 H{w - 27.5 * k} A{26 * k},{26 * k} 0 0 1 {w - 1.5},{26 * k} V{h} Z"/></clipPath></defs><g clip-path="url(#ice)"><rect width="{w}" height="{h}" fill="#FBF8F2"/>'
    txt = ""
    for n, poly in P.items():
        z = F["zones"][n]; d = z["goals"] - z["avg"]; good = (d < 0) == F["goalie"]
        a = min(.5, abs(d) / max(z["avg"], 1) ** .5 * .17)   # shaded by how unusual the gap is, so a goal or two stays pale
        o += f'<polygon points="{" ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in poly)}" fill="{GOOD if good else BAD}" fill-opacity="{a:.2f}" stroke="{INK}" stroke-opacity=".35" stroke-width="1.2"/>'
        x, y = X(at[n][0]), Y(at[n][1])
        txt += (f'<text x="{x:.1f}" y="{y + 6:.1f}" text-anchor="middle" font-size="31" font-weight="800">{z["goals"]}</text>'
                f'<text x="{x:.1f}" y="{y + 25:.1f}" text-anchor="middle" font-size="15" font-weight="600">average {z["avg"]:.0f}</text>')
    o += f'<line x1="0" x2="{w}" y1="{top}" y2="{top}" stroke="{BAD}" stroke-width="1.8"/>'
    o += f'<rect x="{X(-3)}" y="{top - 3.6 * k:.1f}" width="{6 * k:.1f}" height="{3.6 * k:.1f}" rx="3" fill="{PAPER}" stroke="{INK}" stroke-width="2"/></g>'
    o += f'<path d="M1.5,{h} V{26 * k} A{26 * k},{26 * k} 0 0 1 {27.5 * k},1.5 H{w - 27.5 * k} A{26 * k},{26 * k} 0 0 1 {w - 1.5},{26 * k} V{h}" fill="none" stroke="{INK}" stroke-width="2.5"/>'
    return f'<svg width="{w}" height="{h}" style="display:block;margin-top:8px" fill="{INK}">{o}{txt}</svg>'


def years(F, c):
    G = F["goalie"]; ks = CF.RANKED[True] if G else ["p", "g", "a", "ixg", "fin", "p60", "toi"]
    h = "<th>Season</th><th>Games</th>" + ("<th>Record</th>" if G else "") + "".join(f"<th>{STAT[k][1]}</th>" for k in ks) + ("<th>Shots faced<br>per 60</th>" if G else "")
    b = ""
    for i, s in enumerate(F["seasons"][::-1]):
        b += (f'<tr class="{"" if i else "now"}"><td>{s["season"]}</td><td>{int(s["gp"])}</td>' + (f'<td>{s["record"]}</td>' if G else "") +
              "".join(f'<td><span class="val">{STAT[k][2](s[k])}</span>{chip(s["rank"][k], c)}</td>' for k in ks) + (f'<td>{s["sa60"]:.1f}</td>' if G else "") + "</tr>")
    return f"<table><tr>{h}</tr>{b}</table>"


def ten(F):
    o = ""
    for g in F["last"]:
        won = g["us"] > g["them"]; d = dt.date.fromisoformat(g["date"])
        head = f'<div class="d">{d:%b} {d.day}</div>{brand.team_logo("nhl", g["opp"], 40, tight=True)}<div class="s"><span style="color:{GOOD if won else BAD}">{"W" if won else "L"}</span> {g["us"]}-{g["them"]}{" " + g["extra"] if g["extra"] else ""}</div>'
        if F["goalie"]:
            o += f'<div>{head}<div class="m" style="color:{GOOD if g["gsae"] > .05 else BAD if g["gsae"] < -.05 else INK}">{signed(g["gsae"])}</div><div class="n">{g["sa"] - g["ga"]} of {g["sa"]}{" (relief)" if g["relief"] else ""}</div></div>'
        else:
            m = " ".join(f"{v}{t}" for v, t in ((g["g"], "G"), (g["a"], "A")) if v) or "–"
            o += f'<div>{head}<div class="m">{m}</div><div class="n">{plural(g["sog"], "shot")}</div></div>'
    return f'<div class="ten">{o}</div>'


def fine(F):
    x = "<b>Expected goals</b>: what an average shooter scores on the same shots, judged by location, shot type and the play before it. Empty-net shots are left out of it and of every comparison with it. "
    if F["goalie"]:
        return (x + f"<b>Best chances</b>: shots with a {CF.HQ:.0%} or better chance to score. "
                "<b>How far to trust it</b>: goals saved above expected barely carries over from one season to the next, so read several seasons together. "
                f"<b>Ranks</b>: goalies with {CF.MIN_NOW}+ games this season, {CF.MIN_G}+ in earlier ones. Data: NHL.")
    return (x + "<b>How far to trust it</b>: a skater's expected goals mostly carry over from one season to the next, and finishing above them mostly doesn't. "
            f"<b>Ranks</b>: {F['group']} with {CF.MIN_NOW}+ games this season, {CF.MIN_S}+ in earlier ones. Data: NHL.")


def page(F):
    G, c = F["goalie"], logo_ink.NHL[F["team"]][0]
    a, s = story(F); th = dt.date.fromisoformat(F["through"]); C = F.get("career")
    car = "" if not C else f'Career: {C["wins"]} wins in {plural(C["gp"], "game")}' if G else f'Career: {plural(C["g"], "goal")}, {C["p"]:,} {"point" if C["p"] == 1 else "points"} in {plural(C["gp"], "game")}'
    num = f' No. {int(F["bio"]["number"])}' if F["bio"].get("number") else ""
    name = html.escape(F["name"]); fs = min(68, int(900 / max(len(F["name"]) * .56, 1)))
    ph = lambda t, n="": f'<div class="ph"><h2>{t}</h2><em>{n}</em></div>'
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page">
{brand.masthead_html("hockey", center=f"Games through {th:%B} {th.day}, {th.year}")}
<div class="who">{brand.team_logo("nhl", F["team"], 118, tight=True)}<div><h1 style="color:{c};font-size:{fs}px">{name}</h1>
<p><b>{TEAM[F["team"]]}{num}, {POS[F["pos"]].lower()}</b> · {car}</p><p style="margin-top:4px">{bio(F)}</p></div></div>
<div class="story"><b>{a}</b><span>{s}</span></div>
{big(F, c)}
<div class="two"><div class="panel">{ph("The running total", "Goals saved above expected, by game" if G else "Points, by game")}{runs(F, c)}</div>
<div class="panel">{ph("Goals by area", f"Since {F['zones_since']}, vs. an average {'goalie' if G else 'shooter'}")}{rink(F, c)}</div></div>
<div class="panel">{ph("Year by year", f"Chip = rank among {F['group']}, darker is better")}{years(F, c)}</div>
<div class="panel">{ph("Last 10 games", "Goals saved above expected, then saves" if G else "Goals and assists, then shots on goal")}{ten(F)}</div>
<div class="fine">{fine(F)}</div></div>
<script>document.fonts.ready.then(()=>{{const p=document.querySelector('.page'),k=[...p.children],bad=[];
const need=k.reduce((s,e)=>s+e.getBoundingClientRect().height,0)+30;if(need>1500)bad.push('page is '+Math.round(need-1500)+' px too tall');
for(const e of p.querySelectorAll('h1,h2,h3,p,td,.v,.r,.l,.s,.m,.n,.story b')){{const b=e.getBoundingClientRect();if(b.right>1157||e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).display!='inline')bad.push('cut off: '+e.textContent.slice(0,40))}}
for(const i of document.images)if(!i.naturalWidth)bad.push('missing logo');document.body.dataset.fit=bad.join(' | ')||'ok'}})</script></body></html>"""


def check(F):
    """Facts that must hold before a card is drawn. The NHL's own season line is the reference when it covers the same games."""
    o, L, bad = F.get("official") or {}, F["line"], []
    if o.get("gp") == L["gp"]:
        if F["goalie"] and abs(o["sv_pct"] - L["svp"]) > .0006: bad.append(f"save % {L['svp']:.4f}, NHL has {o['sv_pct']}")
        if not F["goalie"] and (o["goals"], o["assists"]) != (L["g"], L["a"]): bad.append(f"goals and assists {L['g']:.0f}, {L['a']:.0f}, NHL has {o['goals']}, {o['assists']}")
    if len(F["last"]) < min(10, L["gp"]): bad.append("last-10 games are missing")
    if bad: raise SystemExit(f"{F['name']}: " + "; ".join(bad))


def render(who, out):
    F = CF.facts(who); check(F)
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^a-z]+", "-", CF.plain(F["name"])).strip("-") + "-" + F["through"]
    h, png = out / f"{stem}.html", out / f"{stem}.png"
    h.write_text(page(F))
    base = ["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=3000"]
    dom = subprocess.run(base + ["--window-size=1200,1500", "--dump-dom", h.as_uri()], capture_output=True, text=True).stdout
    fit = re.search(r'data-fit="([^"]*)"', dom)
    if not fit or fit[1] != "ok": raise SystemExit(f"{F['name']}: card held, {fit[1] if fit else 'the page did not load'} ({h})")
    subprocess.run(base + ["--force-device-scale-factor=2", "--window-size=1200,1500", f"--screenshot={png}", h.as_uri()], check=True, capture_output=True)
    (out / f"{stem}.json").write_text(json.dumps(F, indent=1, default=float)); h.unlink()
    return png


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("who", nargs="+"); ap.add_argument("--out", default=str(HERE / "out" / "cards"))
    a = ap.parse_args()
    print(render(" ".join(a.who), a.out))
