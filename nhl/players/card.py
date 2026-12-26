"""One-page NHL player card, on demand.

python3 nhl/players/card.py "Vasilevskiy" [--out DIR]   ->  DIR/<name>-<date>.png (2400 x 3200) and .json (the facts)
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
ICE, SHOT = "#FBF8F2", "#DCD3C3"            # a rink cell nobody shot from, and one with shots but no goal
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
.page{{width:1200px;height:1600px;padding:16px 44px 14px;display:flex;flex-direction:column;justify-content:space-between;overflow:hidden}}
.who{{display:grid;grid-template-columns:auto auto 1fr auto;align-items:center;gap:14px}} .spot{{justify-self:center;display:grid;gap:14px;width:205px}} .spot.wide{{width:232px}} .spot b.out{{font-size:22px;line-height:1.35}} .spot>div{{border-top:3px solid {INK};padding-top:4px}}
.spot .k{{font-size:14px;font-weight:700;white-space:nowrap}} .spot b{{display:block;font-size:27px;font-weight:800;letter-spacing:-.02em;line-height:1.1;white-space:nowrap}} .spot .t{{font-size:13px;font-weight:500;white-space:nowrap;line-height:1.25}} .who h1{{font-size:58px;line-height:1;font-weight:800;letter-spacing:-.025em;white-space:nowrap}}
.who p{{font-size:17px;font-weight:500;margin-top:5px;white-space:nowrap}} .who p b{{font-weight:700}} .who.snug p{{font-size:16px}}
.story{{border-top:3px double {INK};padding-top:12px}} .story b{{display:block;font-size:27px;font-weight:750;letter-spacing:-.012em;line-height:1.2}}
.deal{{width:auto}} .deal th{{font-size:14px;line-height:1.15;padding:0 0 4px 18px;text-align:right;vertical-align:bottom}} .deal td{{font-size:15px;line-height:1.2;padding:3px 0 3px 18px;text-align:right}}
.deal th:first-child,.deal td:first-child{{padding-left:0;font-weight:500}} .deal th:first-child{{font-size:17px;font-weight:750}} .deal tr.pay td{{font-size:19px;font-weight:800}} .deal tr.pay td:first-child{{font-size:15px;font-weight:500}}
.deal.tight th{{font-size:13.5px;padding-left:12px}} .deal.tight td{{font-size:14px;padding-left:12px}} .deal.tight tr.pay td{{font-size:16px}} .deal.tight tr.pay td:first-child{{font-size:14px}} .deal th.comp,.deal td.comp{{color:{MUTE}}}
.ice{{display:grid;grid-template-columns:auto 1fr;gap:8px;margin-top:6px;align-items:stretch}} .types{{display:grid;grid-template-rows:repeat(5,1fr);gap:3px}}
.types>div,.boxes>div{{border:1.5px solid {INK};border-radius:4px;text-align:center}} .types>div{{display:flex;flex-direction:column;justify-content:center}}
.types h4{{font-size:13px;font-weight:650;white-space:nowrap;line-height:1.1}} .types b{{font-size:18px;font-weight:800;line-height:1.1}} .types span{{font-size:13px;font-weight:550;white-space:nowrap;line-height:1.1}}
.less .types>div{{display:block}} .less .types h4{{margin-top:3px}} .less .types span{{margin-left:6px}}
.key{{display:flex;align-items:center;gap:5px;font-size:13.5px;font-weight:550;margin-top:5px;white-space:nowrap}} .key i{{display:inline-block;width:13px;height:13px;border:1px solid {INK}55;border-radius:2px;margin-left:7px}} .key i:first-child{{margin-left:0}}
.ph em .sw{{display:inline-block;width:12px;height:12px;border-radius:2px;margin:0 4px 0 9px;vertical-align:-1px}}
.vs{{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;margin-top:10px}} .vs>div{{padding:0 10px 0 16px;border-left:1px solid {RULE}}} .vs>div:first-child{{padding-left:0;border:0}}
.vs .k{{font-size:15px;font-weight:500;line-height:1.25;white-space:nowrap}} .vs .x{{font-size:30px;font-weight:800;letter-spacing:-.02em;line-height:1.2;white-space:nowrap}} .vs .x i{{font-style:normal;font-size:16px;font-weight:700;letter-spacing:0;margin-left:7px}}
.like{{width:100%;table-layout:fixed;border-top:1px solid {INK}}} .like th,.like td{{text-align:left;white-space:nowrap;width:19.5%;border:0;padding:1.5px 6px 1.5px 0;font-size:16px;font-weight:650;line-height:1.3}} .like th:first-child,.like td:first-child{{width:22%;font-weight:500;font-size:15px}}
.like th{{padding-top:8px;font-size:17px;font-weight:750}} .like th:first-child{{font-size:17px;font-weight:750}} .like i.none{{margin-left:0}} .like i{{font-style:normal;font-size:13.5px;font-weight:500;color:{MUTE};margin-left:7px}}
.boxes{{display:grid;grid-template-columns:repeat(5,1fr);gap:5px;margin-top:5px}} .boxes>div{{padding:3px 0 4px}}
.boxes h4{{font-size:14px;font-weight:650;white-space:nowrap}} .boxes b{{display:block;font-size:25px;font-weight:800;line-height:1.12}} .boxes span{{display:block;font-size:14px;font-weight:550;white-space:nowrap}}
.big{{display:grid;grid-template-columns:repeat(4,1fr);border-top:4px solid {INK};border-bottom:1px solid {INK}}}
.big>div{{padding:8px 0 9px 20px;border-left:1px solid {RULE}}} .big>div:first-child{{padding-left:0;border:0}}
.big h3{{font-size:16px;font-weight:650;white-space:nowrap}} .big .v{{font-size:52px;font-weight:800;letter-spacing:-.03em;line-height:1.08}}
.big .r{{font-size:19px;font-weight:700}} .big .r i{{font-style:normal;font-weight:500;color:{MUTE}}} .big .l{{font-size:16px;margin-top:3px;font-weight:500;white-space:nowrap}}
.two{{display:grid;grid-template-columns:1fr 452px;gap:38px}} .panel{{border-top:4px solid {INK};padding-top:7px}}
.ph{{display:flex;justify-content:space-between;align-items:baseline;gap:14px}} .ph h2{{font-size:21px;font-weight:750;white-space:nowrap}}
.ph em{{font-style:normal;font-size:15px;color:{MUTE};font-weight:500;text-align:right}}
table{{border-collapse:collapse;width:100%}} th{{font-size:14.5px;font-weight:650;line-height:1.2;text-align:center;vertical-align:bottom;padding:2px 4px 6px;border-bottom:1.5px solid {INK}}}
td{{font-size:18px;font-weight:600;text-align:center;padding:3px 4px;border-bottom:1px solid {RULE};white-space:nowrap}} th:first-child,td:first-child{{text-align:left}}
tr.now td{{font-weight:800}} .chip{{display:inline-block;width:52px;margin-left:9px;padding:3px 0;border-radius:4px;font-size:15px;font-weight:700;text-align:center}}
.val{{display:inline-block;width:58px;text-align:right}}
.ten{{display:grid;grid-template-columns:repeat(10,1fr);margin-top:6px}} .ten>div{{text-align:center;border-left:1px solid {RULE};padding:2px 0}} .ten>div:first-child{{border:0}}
.ten .d{{font-size:14px;color:{MUTE};font-weight:500}} .ten .s{{font-size:15.5px;font-weight:650;white-space:nowrap}} .ten .m{{font-size:20px;font-weight:800;margin-top:4px;white-space:nowrap}}
.ten .n{{font-size:14.5px;font-weight:500;margin-top:2px;white-space:nowrap}}
.fine{{border-top:1px solid {INK};padding-top:8px;font-size:14px;line-height:1.4}} .fine b{{font-weight:750}}
"""


def tint(c, a):
    """Chip colors: the team color at strength a on paper, with text that reads on it."""
    rgb = [int(c[i:i + 2], 16) for i in (1, 3, 5)]; bg = [int(PAPER[i:i + 2], 16) for i in (1, 3, 5)]
    m = [x * a + y * (1 - a) for x, y in zip(rgb, bg)]
    lum = sum(w * (v / 255) ** 2.2 for w, v in zip((.2126, .7152, .0722), m))
    return f"background:rgb({','.join(f'{v:.0f}' for v in m)});color:{'#fff' if lum < .2 else INK}"


CLOSE = {"VAN", "WPG"}                          # two dark logo colors too near each other to mark the two ends of a scale


def second(team):
    """A second color from the team's logo for scales, or gray when the logo has one color (or only black beside it), or two that look alike."""
    if team in CLOSE: return MUTE
    two = [x for x in logo_ink.NHL[team][1:] if x != "#010101"]
    return two[0] if two else logo_ink.PALE["nhl"].get(team, MUTE)


def chip(rank, c, c2):
    """Rank chips run from the team's second color (bottom of the league) through pale (middle) to its main color (top)."""
    if not rank: return '<span class="chip"></span>'
    r, n = rank; t = 1 - 2 * (r - 1) / max(n - 1, 1)                           # +1 first, 0 middle, -1 last
    return f'<span class="chip" style="{tint(c if t >= 0 else c2, .05 + .87 * abs(t) ** 1.5)}">{ordinal(r)}</span>'


def bio(F):
    b, out = F["bio"], []
    if b.get("birth_date"):
        born, on = dt.date.fromisoformat(b["birth_date"]), dt.date.fromisoformat(F["through"])
        out.append(f"Age {on.year - born.year - ((on.month, on.day) < (born.month, born.day))}")
    if b.get("height_in"): out.append(f"{int(b['height_in']) // 12}'{int(b['height_in']) % 12}\", {int(b['weight_lb'])} lb")
    if F["hand"] in ("L", "R"): out.append(("Catches " if F["goalie"] else "Shoots ") + {"L": "left", "R": "right"}[F["hand"]])
    if b.get("draft_pick"): out.append(f"Drafted {ordinal(int(b['draft_pick']))} in {int(b['draft_year'])} ({b['draft_team']})")
    elif b: out.append("Undrafted")
    return " · ".join(out[:-1]), out[-1] if out else ""


def story(F):
    """The headline, built from the facts."""
    L, last, gp = F["line"], F["name"].split(" ", 1)[-1], F["line"]["gp"]
    if F["goalie"]:
        v, rk = L["gsae"], F["stats"]["gsae"]["rank"]; n = round(abs(v))
        return (f"{last} has allowed {n} {'fewer' if v > 0 else 'more'} goal{'' if n == 1 and v < 0 else 's'} than an average goalie on the same shots" if n else
                f"{last} has allowed about as many goals as an average goalie on the same shots")
    p, rk = int(L["p"]), F["stats"]["p"]["rank"]
    return f"{last} has {plural(p, 'point')} in {plural(gp, 'game')}" + (f", {ordinal(rk[0])} among {F['group']}" if rk else "")


def versus(F):
    """The headline number against four yardsticks: three at the same number of games, and the leader's total so far."""
    G, C = F["goalie"], F["compare"]; me = round(F["line"]["gsae" if G else "p"])
    show = (lambda v: signed(v, 0)) if G else whole
    def cell(k, v, gap=True):
        d = me - round(v); col = GOOD if d > 0 else BAD if d < 0 else MUTE
        g = f'<i style="color:{col}">{"even" if not d else f"he is {abs(d)} " + ("ahead" if d > 0 else "behind")}</i>' if gap else ""
        return f'<div><div class="k">{k}</div><div class="x">{show(round(v))}{g}</div></div>'
    o = ""
    if "last" in C: o += cell("Same point last season", C["last"])
    if "own" in C: o += cell(f"His average, last {C['own']['n']} seasons", C["own"]["v"])
    if G or F.get("role"): o += cell(f"Typical {C['peer']}", C["typical"])      # a call-up with no line yet has no peers to sit beside
    b = C["best"]; o += cell(("Next best: " if b["first"] else "Leader: ") + html.escape(b["name"].split(" ", 1)[-1]), b["v"])
    return f'<div class="vs">{o}</div>'


money = lambda v: next(f"${v:.{d}f}M" for d in (1, 2, 3) if d == 3 or abs(v * 10 ** d - round(v * 10 ** d)) < 1e-6)
span = lambda a, n: CF.season_name(a * 10000 + a + 1) if n == 1 else f"{CF.season_name(a * 10000 + a + 1)} to {CF.season_name((a + n - 1) * 10000 + a + n)}"


def deal(F):
    """The contract table: the deal he is on and the next one if it is signed. The model's numbers sit in the spot beside it."""
    D = F["contract"]
    if not D["now"]: return "<div></div>"                                     # the website can show a player whose deal is not on file; a card is held
    now, nxt, m, cols = D["now"], D["next"], D["model"], []
    then = lambda ufa, age: f"{'UFA' if ufa else 'RFA'} at {int(age)}"
    col = lambda head, d, cap, cls="": (head, f"{d['years']} x {money(d['aav'])}" if d["aav"] else f"{plural(d['years'], 'year')}", f"{d['aav'] / cap:.1%}" if d["aav"] else "Pay not reported", f"{d['start']} to {d['start'] + d['years']}", then(d["ufa"], d["age"]), cls)
    cols.append(col("Now", now, D["cap_now"]))
    if nxt: cols.append(col("Next deal,<br>signed", nxt, nxt["cap"]))
    rows = ["Deal", "Share of cap", "Runs", "Then"]
    keep = [i for i in range(4) if i != 1 or not rest(F)]                      # the year by year table below already has the share
    h = "<th>Contract</th>" + "".join(f'<th class="{x[-1]}">{x[0]}</th>' for x in cols)
    b = "".join(f'<tr class="{"" if i else "pay"}"><td>{r}</td>' + "".join(f'<td class="{x[-1]}">{x[i + 1]}</td>' for x in cols) + "</tr>" for i, r in enumerate(rows) if i in keep)
    return f'<table class="deal{" tight" if len(cols) > 3 else ""}"><tr>{h}</tr>{b}</table>'


# Players retire (Eric, Dec 26). OUT: on unseen earlier seasons, skaters given 20 to 35% lasted 32% of the time [26, 39], so under this no price prints. The later seasons
# hold too few such players to confirm it (21 players, 49% [27, 71]). UNSURE: up to here the price prints with the chance beside it, since the replays could not tell those
# players from a coin flip (nhl/contracts/later.py --odds).
OUT, UNSURE = .35, .65
gone = lambda m: m.get("still", 1) < OUT


def spot(F):
    """The two numbers Eric wants at the top (Dec 25): what he is worth, and what we think he gets paid."""
    D = F["contract"]; m = D.get("model"); left = D.get("left")
    if not (D["now"] and (m or left)): return ""
    o = ""
    w = F.get("worth")
    if w and w["dollars"] is not None:
        sub = "this season, the most a deal can pay" if w["at_max"] else "this season, the least a deal can pay" if w.get("at_min") else "this season"       # one number, no range, never above 20% of the cap (Eric, Dec 26)
        o += f'<div><div class="k">What he is worth</div><b>{w["printed"]}</b><div class="t">{sub}</div></div>'
    head = "What we think he gets"
    if left:
        if left[0]["worth"] is None: return ""                                 # goalies: no dollar worth yet
        near = left[:4]; n = len(near); paid = "" if any(y["paid"] is None for y in near) else f', paid {money(round(sum(y["paid"] for y in near) / n, 2))}'    # this season and three more: as far as aging has been tested
        o += f'<div><div class="k">His average worth</div><b>${sum(y["worth"] for y in near) / n:.1f}M</b><div class="t">a year through {near[-1]["season"] + 1}{paid}</div></div>'
    elif gone(m): o += f'<div><div class="k">{head}</div><b class="out">Likely out of the NHL</b><div class="t">{max(m["still"], .01):.0%} chance he plays at {int(m["age"])}</div></div>'
    else: o += f'<div><div class="k">{head}</div><b>{m["years"]} x ${m["aav"]:.2f}M</b><div class="t">{m["start"]} to {m["start"] + m["years"]}{f", {m['still']:.0%} chance he plays" if m.get("still", 1) < UNSURE else f", {m['share']:.1%} of cap"}</div></div>'
    return f'<div class="spot{" wide" if "the most a" in o or "the least a" in o or "chance" in o or "through" in o and D["next"] else ""}">{o}</div>'


def rest(F):
    """What he is worth against what he is paid, as shares of the cap, for each year left on his deal (Eric, Dec 26: in place of a next deal nobody can see yet).
    No green or red: on 85% of current deals the pay sits inside worth's own likely range (Model Reviewer)."""
    left = F["contract"].get("left")
    if not left: return ""
    w = 78 / max(len(left), 4); td = lambda v: f'<td style="width:{w:.2f}%">{v}</td>'; pct = lambda v: f"{v:.1%}"; o = ""; pad = "<td></td>" * (4 - len(left))   # two or three years keep the same columns as four
    if left[0]["worth"] is not None: o += "<tr><td>Worth, share of cap</td>" + "".join(td(pct(y["worth"] / y["cap"])) for y in left) + pad + "</tr>"
    if left[0]["share"] is not None: o += "<tr><td>Paid, share of cap</td>" + "".join(td(pct(y["share"]) if y["share"] else "–") for y in left) + pad + "</tr>"
    return "" if not o else '<table class="like"><tr><th>Years left on his deal</th>' + "".join(f'<th style="width:{w:.2f}%">{CF.season_name(y["season"] * 10000 + y["season"] + 1)}</th>' for y in left) + pad.replace("td", "th") + f"</tr>{o}</table>"


def likes(F):
    """The four players most like him when they signed: each deal as signed, then what its share of the cap pays this season and in the season his own next deal starts."""
    c = F["contract"]["comps"]
    if not c: return ""
    yr = CF.season_name(c[0]["season"] * 10000 + c[0]["season"] + 1)
    now = F["contract"]["cap_now"]; cur = CF.season_name(CF.CUR)
    rows = [("Deal he signed", [f'{x["years"]} x {money(x["aav"])}<i>from {x["start"]}</i>' for x in c]), (f"In {cur} dollars", [f"${x['share'] * now:.1f}M" for x in c])]
    m = F["contract"].get("model")
    if yr != cur and m and not gone(m): rows.append((f"In {yr} dollars", [f"${x['today']:.1f}M" for x in c]))
    if any(x.get("worth") for x in c): rows.append(("Worth this season", [x.get("worth") or '<i class="none">no games</i>' for x in c]))
    o = '<tr><th>Players most like him</th>' + "".join(f'<th>{html.escape(x["name"].split(" ", 1)[-1])}</th>' for x in c) + "</tr>"
    o += "".join(f"<tr><td>{k}</td>" + "".join(f"<td>{v}</td>" for v in vs) + "</tr>" for k, vs in rows)      # each label once, down the left (Eric, Dec 26: the top was too busy)
    return f'<table class="like">{o}</table>'


def role(F):
    """One line for how his team uses him, read from shift reports."""
    r = F.get("role")
    if not r: return ""
    return f"{r['slot'].replace(' ', '-')} {'' if r['kind'] == 'even-strength' else r['kind'] + ' '}{'forward' if F['group'] == 'forwards' else 'defenseman'}"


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


def runs(F, c, w=622, h=344):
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
    sty = lambda i: (c, 5, 1) if i == len(R) - 1 else (INK, 2.2, .55) if i == len(R) - 2 else (INK, 1.6, .2)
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


def rink(F, c, w=318, h=250):
    """The attacking end, net at the top, every six-sided cell drawn. Cells with goals run from the team's second color (one goal) to its main color (the most).
    Beside it, goals by shot type; under it, goals by area. Those boxes are green when he beats the average on the same shots and red when he trails it."""
    G = F["goalie"]; k = w / 85; cx = w / 2; top = 11 * k; X = lambda x: cx - x * k; Y = lambda y: top + y * k   # the shooter faces the net, so his left is on the left
    r = CF.CELL * k / 3 ** .5; hexa = lambda x, y: " ".join(f"{x + r * math.sin(math.pi / 3 * i):.1f},{y + r * math.cos(math.pi / 3 * i):.1f}" for i in range(6))
    big = max([q[3] for q in F["cells"]] + [1]); wall = f"M1.5,{h} V{26 * k} A{26 * k},{26 * k} 0 0 1 {27.5 * k},1.5 H{w - 27.5 * k} A{26 * k},{26 * k} 0 0 1 {w - 1.5},{26 * k} V{h}"
    c2 = second(F["team"]); mix = lambda a, b, t: "#" + "".join(f"{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02x}" for i in (1, 3, 5))
    low = mix(ICE, c2, .62); heat = lambda g: low if big == 1 else mix(low, c, ((g - 1) / (big - 1)) ** .7)
    have = {(round(y, 3), round(x, 3)): (n, g) for y, x, n, g in F["cells"]}; dy = CF.CELL * .75 ** .5
    o = f'<defs><clipPath id="ice"><path d="{wall} Z"/></clipPath></defs><g clip-path="url(#ice)"><rect width="{w}" height="{h}" fill="{ICE}"/>'
    for row in range(-3, int((h - top) / k / dy) + 2):
        for i in range(-10, 11):
            y, x = round(row * dy, 3), round((i + (row % 2) / 2) * CF.CELL, 3); n, g = have.get((y, x), (0, 0))
            o += f'<polygon points="{hexa(X(x), Y(y))}" fill="{heat(g) if g else SHOT if n else ICE}" stroke="{INK}" stroke-opacity=".17" stroke-width=".8"/>'
    o += f'<line x1="0" x2="{w}" y1="{top}" y2="{top}" stroke="{INK}" stroke-opacity=".55" stroke-width="1.6"/>'
    for sgn in (-22, 22): o += f'<circle cx="{X(sgn)}" cy="{Y(20)}" r="{15 * k:.1f}" fill="none" stroke="{INK}" stroke-opacity=".3" stroke-width="1.3"/>'
    o += f'<rect x="{X(3)}" y="{top - 3.6 * k:.1f}" width="{6 * k:.1f}" height="{3.6 * k:.1f}" rx="3" fill="{PAPER}" stroke="{INK}" stroke-width="2"/></g><path d="{wall}" fill="none" stroke="{INK}" stroke-width="2.5"/>'
    def box(z):
        d = z["goals"] - z["avg"]; good = (d < 0) == G
        a = min(.42, abs(d) / max(z["avg"], 1) ** .5 * .15)   # shaded by how unusual the gap is, so a goal or two stays pale
        return f'<div style="background:{GOOD if good else BAD}{round(a * 255):02x}"><h4>{z.get("name", "")}</h4><b>{z["goals"]}</b><span>average {z["avg"]:.0f}</span></div>'
    types = "".join(box(z) for z in F["shot_types"]); areas = "".join(box(dict(F["zones"][n], name=n)) for n in ("Left side", "Inner slot", "High slot", "Right side", "Point"))
    key = (f'<div class="key"><i style="background:{ICE}"></i>No shot<i style="background:{SHOT}"></i>Shot<i style="background:{heat(1)}"></i>1 goal' +
           (f'<i style="background:{heat((1 + big) / 2)}"></i><i style="background:{heat(big)};margin-left:0"></i>up to {big}' if big > 1 else "") + "</div>")
    note = f'<div class="key" style="margin-top:4px"><i style="background:{GOOD}66"></i>{"Fewer" if G else "More"} goals than average on the same shots<i style="background:{BAD}66"></i>{"More" if G else "Fewer"}</div>'
    return f'<div class="ice{" less" if w < 318 else ""}"><svg width="{w}" height="{h}" style="display:block">{o}</svg><div class="types">{types}</div></div>{key}<div class="boxes">{areas}</div>{note}'


def years(F, c):
    G = F["goalie"]; c2 = second(F["team"]); ks = CF.RANKED[True] if G else ["p", "g", "a", "ixg", "fin", "p60", "toi"]
    h = "<th>Season</th><th>Games</th>" + ("<th>Record</th>" if G else "") + "".join(f"<th>{STAT[k][1]}</th>" for k in ks) + ("<th>Shots faced<br>per 60</th>" if G else "")
    b = ""
    for i, s in enumerate(F["seasons"][::-1]):
        b += (f'<tr class="{"" if i else "now"}"><td>{s["season"]}</td><td>{int(s["gp"])}</td>' + (f'<td>{s["record"]}</td>' if G else "") +
              "".join(f'<td><span class="val">{STAT[k][2](s[k])}</span>{chip(s["rank"][k], c, c2)}</td>' for k in ks) + (f'<td>{s["sa60"]:.1f}</td>' if G else "") + "</tr>")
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
    """Two or three lines (Eric, Dec 25 2026: no wall of detail). The method is in docs/whitepapers/nhl-resign-cost.md."""
    G, D = F["goalie"], F["contract"]; m = D["model"]; g = "goalies" if G else "defensemen" if F["pos"] == "D" else "forwards"; o = ""
    w = F.get("worth"); left = D.get("left")
    if left and w and w["dollars"] is not None: o += "<b>Worth</b>: our estimate from his play, which could be off by several million dollars. Later years age him as others have aged, on the projected cap, and count the chance he leaves the league. " + ("Past five years they likely run high. " if len(left) > 6 else "Past three years is a rough guide. " if len(left) > 4 else "")
    if m:
        if w and w["dollars"] is not None: o += "<b>What he is worth</b>: our estimate from his play" + (", held to the most a contract can pay," if w["at_max"] else "") + " and it could be off by several million dollars. "
        if gone(m): o += f"<b>What we think he gets</b>: from how long players of his age, rank and position have lasted since 2005-06. He ranks {ordinal(m['rank'])} among {g} now. The chance ignores his contract"
        else:
            then = f", {ordinal(m['rank_then'])} by {m['start']} if he ages like others" if not D["next"] and not G and m["rank_then"] != m["rank"] else f", aged to {m['start']} the way others have" if not D["next"] and G else ""
            o += f"<b>What we think he gets</b>: {'he was' if D['next'] else 'he ranks'} {ordinal(m['rank'])} among {g}{then}, priced from {m['deals']} deals since 2024. Typical miss: ${m['miss']:.1f}M a year" + (" or more" if m.get("far") else "") + (". The chance ignores his contract" if m.get("still", 1) < UNSURE else "")
        far = "" if m.get("cap_known", True) or gone(m) else "That cap is projected. "
        if G and not gone(m) and m["aav"] > m["highest"]: o += f", and no goalie price above {money(m['highest'])} has been tested"
        o += ". "
        if m["refused"] and not gone(m): o += f"Raised from {money(round(m['market'], 1))} because he reportedly turned down ${m['refused']:g}M. "
        if m["limit"] and not gone(m): o += "That is the league maximum. "
        o += far
    if D["comps"]: o += "<b>Most like him</b>: closest in " + ("saves above expected and workload" if G else "scoring, chances and ice time") + " when they signed, each deal repriced by share of the cap. "
    if F.get("role"): o += "<b>Role</b>: ice time and special-teams use, last 20 games. "
    return o + "<b>Expected goals</b>: what an average shooter scores on the same shots. Data: NHL. Contracts: news reports."


def page(F):
    G, c = F["goalie"], logo_ink.NHL[F["team"]][0]
    a = story(F); th = dt.date.fromisoformat(F["through"]); C = F.get("career")
    car = "" if not C else f'Career: {C["wins"]} wins in {plural(C["gp"], "game")}' if G else f'Career: {plural(C["g"], "goal")}, {C["p"]:,} {"point" if C["p"] == 1 else "points"} in {C["gp"]:,} {"game" if C["gp"] == 1 else "games"}'
    num = f' No. {int(F["bio"]["number"])}' if F["bio"].get("number") else ""
    n = 1 + bool(F["contract"]["next"]) if F["contract"]["now"] else 0
    name = html.escape(F["name"]); fs = min(58, int((960 - (0 if not n else 100 + n * 142) - (246 if "wide" in spot(F) else 219 if spot(F) else 0)) / max(len(F["name"]) * .58, 1)))
    less = bool(rest(F))                                                       # the years left on his deal take two lines from the chart and the rink
    c2 = second(F["team"]); sw = lambda col, a: f'<span class="sw" style="{tint(col, a)}"></span>'
    ph = lambda t, n="": f'<div class="ph"><h2>{t}</h2><em>{n}</em></div>'
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="page">
{brand.masthead_html("hockey", center=f"Games through {th:%B} {th.day}, {th.year}")}
<div class="who{" snug" if n > 2 else ""}">{brand.team_logo("nhl", F["team"], 72, tight=True)}<div><h1 style="color:{c};font-size:{fs}px">{name}</h1>
<p><b>{TEAM[F["team"]]}{num}, {POS[F["pos"]].lower()}</b></p>{f"<p><b>{role(F)}</b></p>" if role(F) else ""}<p>{bio(F)[0]}</p><p>{car}</p></div>{spot(F) or "<div></div>"}{deal(F)}</div>
{rest(F)}
{likes(F)}
<div class="story"><b>{a}</b>{versus(F)}</div>
{big(F, c)}
<div class="two"><div class="panel">{ph("The running total", "Goals saved above expected, by game" if G else "Points, by game")}{runs(F, c, h=320 if less else 344)}</div>
<div class="panel">{ph("Goals against" if G else "Where he scores", f"Since {F['zones_since']}")}{rink(F, c, *(300, 236) if less else ())}</div></div>
<div class="panel">{ph("Year by year", f"Rank among {F['group']}:{sw(c, .92)}top{sw(c, .05)}middle{sw(c2, .92)}bottom")}{years(F, c)}</div>
<div class="panel">{ph("Last 10 games", "Goals saved above expected, then saves" if G else "Goals and assists, then shots on goal")}{ten(F)}</div>
<div class="fine">{fine(F)}</div></div>
<script>Promise.all([document.fonts.ready,...[...document.images].map(i=>i.decode().catch(()=>0))]).then(()=>{{const p=document.querySelector('.page'),k=[...p.children],bad=[];
const need=k.reduce((s,e)=>s+e.getBoundingClientRect().height,0)+30;if(need>1600)bad.push('page is '+Math.round(need-1600)+' px too tall');document.body.dataset.room=Math.round(1600-need);
for(const e of p.querySelectorAll('h1,h2,h3,p,td,.v,.r,.l,.s,.m,.n,.story b,.k,.x,h4,.key,.types span,th,.spot .k,.spot b,.spot .t')){{const b=e.getBoundingClientRect();if(b.right>1157||e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).display!='inline')bad.push('cut off: '+e.textContent.slice(0,40))}}
const w=[...document.querySelectorAll('.who>*')];w.forEach((e,i)=>{{const r=Math.max(...[e,...e.querySelectorAll('h1,b,.k,.t,td')].map(x=>x.getBoundingClientRect().right));if(w[i+1]&&r>w[i+1].getBoundingClientRect().left+1)bad.push('header overlaps: '+w[i+1].textContent.slice(0,30))}});
for(const i of document.images)if(!i.naturalWidth)bad.push('missing logo');document.body.dataset.fit=bad.join(' | ')||'ok'}})</script></body></html>"""


def check(F):
    """Facts that must hold before a card is drawn. The NHL's own season line is the reference when it covers the same games."""
    o, L, bad = F.get("official") or {}, F["line"], []
    if o.get("gp") == L["gp"]:
        if F["goalie"] and abs(o["sv_pct"] - L["svp"]) > .0006: bad.append(f"save % {L['svp']:.4f}, NHL has {o['sv_pct']}")
        if not F["goalie"] and (o["goals"], o["assists"]) != (L["g"], L["a"]): bad.append(f"goals and assists {L['g']:.0f}, {L['a']:.0f}, NHL has {o['goals']}, {o['assists']}")
    if len(F["last"]) < min(10, L["gp"]): bad.append("last-10 games are missing")
    if "contract" in F and not F["contract"]["now"]: bad.append("his current deal is not on file. Look it up in a news story and add it to nhl/contracts/contracts.csv")
    if bad: raise SystemExit(f"{F['name']}: " + "; ".join(bad))


def render(who, out):
    F = CF.facts(who); check(F)
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^a-z]+", "-", CF.plain(F["name"])).strip("-") + "-" + F["through"]
    h, png = out / f"{stem}.html", out / f"{stem}.png"
    h.write_text(page(F))
    base = ["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=3000"]
    dom = subprocess.run(base + ["--window-size=1200,1600", "--dump-dom", h.as_uri()], capture_output=True, text=True).stdout
    fit = re.search(r'data-fit="([^"]*)"', dom)
    if not fit or fit[1] != "ok": raise SystemExit(f"{F['name']}: card held, {fit[1] if fit else 'the page did not load'} ({h})")
    subprocess.run(base + ["--force-device-scale-factor=2", "--window-size=1200,1600", f"--screenshot={png}", h.as_uri()], check=True, capture_output=True)
    (out / f"{stem}.json").write_text(json.dumps(F, indent=1, default=float)); h.unlink()
    return png


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("who", nargs="+"); ap.add_argument("--out", default=str(HERE / "out" / "cards"))
    a = ap.parse_args()
    print(render(" ".join(a.who), a.out))
