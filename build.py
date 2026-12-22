import team_colors
from brand import brand_html as _bh, masthead_html as _mh, team_logo as _logo
"""NHL Official vs 3-2-1 standings graphic.

Usage:
  python build.py --csv data/standings_2026-11-12.csv --through 2026-11-12   # offline snapshot
  python build.py --live                                                      # NHL API (needs network)

3-2-1 system: regulation win = 3, OT/SO win = 2, OT/SO loss = 1, regulation loss = 0.
Ties break NHL-style (official_key / key_321): fewer games played, then regulation wins, then regulation plus overtime
wins (ROW), then total wins; the 3-2-1 table puts official points after regulation wins. Head-to-head points and goal
differential, the NHL's later tiebreakers, are not modeled.
"""
import argparse, csv, datetime as dt, html, json, re, subprocess, pathlib, urllib.request

ROOT = pathlib.Path(__file__).parent
DIV_ORDER = ["Atlantic", "Metropolitan", "Central", "Pacific"]

# Team colours (primary, secondary), taken from the fills in each team's own logo file (assets/logos/nhl), so a name printed in
# the team's colour matches the mark beside it (Eric, Dec 21 2026). tests/test_team_colors.py checks the two stay in step.
COLORS = {
    "ANA": ("#CF4520", "#010101"), "BOS": ("#010101", "#FFB81C"), "BUF": ("#003087", "#FFB81C"),
    "CAR": ("#CD001A", "#010101"), "CBJ": ("#041E42", "#C8102E"), "CGY": ("#C8102E", "#F1BE48"),
    "CHI": ("#C8102E", "#010101"), "COL": ("#862633", "#236192"), "DAL": ("#00843D", "#010101"),
    "DET": ("#C8102E", "#FFFFFF"), "EDM": ("#00205B", "#CF4520"), "FLA": ("#041E42", "#C8102E"),
    "LAK": ("#010101", "#A2AAAD"), "MIN": ("#154734", "#A6192E"), "MTL": ("#A6192E", "#001E62"),
    "NJD": ("#CD001A", "#010101"), "NSH": ("#041E42", "#FFB81C"), "NYI": ("#003087", "#FC4C02"),
    "NYR": ("#0033A0", "#C8102E"), "OTT": ("#C8102E", "#010101"), "PHI": ("#DC4405", "#010101"),
    "PIT": ("#010101", "#FFB81C"), "SEA": ("#041C2C", "#C8102E"), "SJS": ("#00778B", "#E57200"),
    "STL": ("#006AC6", "#FFB81C"), "TBL": ("#00205B", "#FFFFFF"), "TOR": ("#00205B", "#FFFFFF"),
    "UTA": ("#6CACE4", "#010101"), "VAN": ("#00205B", "#00843D"), "VGK": ("#B9975B", "#333F48"),
    "WPG": ("#041E42", "#A6192E"), "WSH": ("#041E42", "#C8102E"),
}


# ---------- data ----------
def load_csv(path):
    rows = []
    for r in csv.DictReader(open(path)):
        t = {k: (int(v) if k not in ("team", "name", "division") else v) for k, v in r.items()}
        rows.append(t)
    return rows


def load_live():
    """Pull from api-web.nhle.com. standings/now gives the RW / ROW / SO splits we need."""
    with urllib.request.urlopen("https://api-web.nhle.com/v1/standings/now", timeout=20) as f:
        return parse_live(json.load(f))


def parse_live(js):
    """(rows, date) from the NHL's standings JSON."""
    rows = []
    for s in js["standings"]:
        rw, row, w = s["regulationWins"], s["regulationPlusOtWins"], s["wins"]
        so_w, so_l = s.get("shootoutWins", w - row), s.get("shootoutLosses", 0)
        rows.append(dict(
            team=s["teamAbbrev"]["default"], name=s["placeName"]["default"],
            division=s["divisionName"], gp=s["gamesPlayed"], w=w, l=s["losses"],
            otl=s["otLosses"], pts=s["points"], rw=rw, ot_w=row - rw, so_w=so_w,
            ot_l=s["otLosses"] - so_l, so_l=so_l,
        ))
    return rows, js["standings"][0].get("date")


def apply_games(rows, games_csv):
    """Game-log logic: roll final scores forward onto a standings snapshot.
    decision = REG | OT | SO for each game."""
    by = {t["team"]: t for t in rows}
    for g in csv.DictReader(open(games_csv)):
        a, h = by[g["away"]], by[g["home"]]
        ag, hg, dec = int(g["away_goals"]), int(g["home_goals"]), g["decision"].upper()
        win, lose = (a, h) if ag > hg else (h, a)
        for t in (win, lose):
            t["gp"] += 1
        win["w"] += 1
        win["pts"] += 2
        if dec == "REG":
            win["rw"] += 1
            lose["l"] += 1
        else:
            k = "ot" if dec == "OT" else "so"
            win[f"{k}_w"] += 1
            lose[f"{k}_l"] += 1
            lose["otl"] += 1
            lose["pts"] += 1
    return rows


def official_key(t):
    """NHL division and wild-card order: points, fewer games played, regulation wins, ROW, total wins."""
    return (-t["pts"], t["gp"], -t["rw"], -(t["rw"] + t["ot_w"]), -t["w"])


def key_321(t):
    """3-2-1 order: 3-2-1 points, fewer games played, regulation wins, official points, ROW, total wins."""
    return (-t["p321"], t["gp"], -t["rw"], -t["pts"], -(t["rw"] + t["ot_w"]), -t["w"])


def compute(rows):
    for t in rows:
        t["p321"] = 3 * t["rw"] + 2 * (t["ot_w"] + t["so_w"]) + (t["ot_l"] + t["so_l"])
        t["reg"] = f'{t["rw"]}-{t["l"]}'
    divs = {}
    for d in DIV_ORDER:
        team = [t for t in rows if t["division"] == d]
        team.sort(key=official_key)
        alt = sorted(team, key=key_321)
        for i, t in enumerate(team, 1):
            t["rank"] = i
        for i, t in enumerate(alt, 1):
            t["adj"] = i
            t["move"] = t["rank"] - i  # + = climbs under 3-2-1
        divs[d] = team
    seed_playoffs(divs, "pts", official_key, "in_off")
    seed_playoffs(divs, "p321", key_321, "in_321")
    return divs


CONFERENCES = {"East": ("Atlantic", "Metropolitan"), "West": ("Central", "Pacific")}


def seed_playoffs(divs, _metric, key, flag):
    """NHL format: top 3 in each division qualify, plus the next 2 best records in each conference."""
    for div_a, div_b in CONFERENCES.values():
        pool = []
        for d in (div_a, div_b):
            ranked = sorted(divs[d], key=key)
            for i, t in enumerate(ranked):
                t[flag] = i < 3
            pool += ranked[3:]
        for i, t in enumerate(sorted(pool, key=key)):
            t[flag] = i < 2


# ---------- render ----------
THEMES = {
    # name: css file, background the team names sit on, header layout
    "midnight": dict(css="style.css", bg="#0E1626", header="standard"),
    "pressbox": dict(css="pressbox.css", bg="#F4EFE6", header="standard"),
    "rink": dict(css="rink.css", bg="#FFFFFF", header="standard"),
    "heatcheck": dict(css="heatcheck.css", bg="#14161B", header="standard"),
    "classic": dict(css="classic.css", bg="#FFFFFF", header="classic"),
}
PANEL_BG = THEMES["midnight"]["bg"]


def _lum(hx):
    r, g, b = (int(hx[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _contrast(a, b=None):
    b = b or PANEL_BG
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _is_neutral(hx):
    c = [int(hx[i:i + 2], 16) for i in (1, 3, 5)]
    return max(c) - min(c) < 24  # white / black / grey carry no team identity


PRINTS_BLACK = {"PIT"}   # on paper the logo gold turns brown, so Eric wants these teams in their logo black


def team_ink(abbr, target=4.5, alt=False):
    """Team's primary colour, made legible on the theme's panel: keep its hue and saturation,
    move lightness (up on dark panels, down on light ones) only until it clears WCAG AA (4.5:1).
    Neutral primaries (black/white) fall back to the secondary colour."""
    import colorsys
    prim, sec = COLORS.get(abbr, ("#94A3B8", "#94A3B8"))
    if abbr in PRINTS_BLACK and not alt and _lum(PANEL_BG) > 0.2:
        return prim
    base = sec if (_is_neutral(prim) or alt) and not _is_neutral(sec) else prim
    r, g, b = (int(base[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, l, sat = colorsys.rgb_to_hls(r, g, b)
    if _lum(PANEL_BG) < 0.2 and sat > 0.15: sat = max(sat, 0.55)   # dark panels only; on paper keep the brand colour as is
    hexof = lambda L: "#" + "".join(f"{round(v * 255):02X}" for v in colorsys.hls_to_rgb(h, L, sat))
    c = base
    step = 0.02 if _lum(PANEL_BG) < 0.2 else -0.02
    while _contrast(c) < target and 0.05 < l < 0.95:
        l += step
        c = hexof(l)
    return c


def team_inks(a, h):
    """(away, home) text colours for one game: both teams' usual colours unless they clash (team_colors.py has the rule)."""
    if _lum(PANEL_BG) < 0.2:   # the old dark theme never pairs teams on black, so it keeps the usual colours
        return team_ink(a), team_ink(h)
    worn = lambda t: COLORS.get(t, ("#94A3B8",) * 2) + (("#000000",) if t == "TBL" else ())   # Tampa Bay's third jersey is black
    return team_colors.pick(*(team_colors.options(team_ink(t), worn(t), PANEL_BG) for t in (a, h)))


def move_html(m):
    if m > 0:
        return f'<span class="mv up">▲{m}</span>'
    if m < 0:
        return f'<span class="mv dn">▼{-m}</span>'
    return '<span class="mv eq">–</span>'


def panel(div, teams):
    lead = teams[0]
    bg = COLORS[lead["team"]][0]
    rows = []
    for t in teams:
        # Shade = outside a playoff spot in the OFFICIAL standings.
        # Star = playoff status would flip (in<->out) under 3-2-1.
        cls = "row" if t["in_off"] else "row out"
        flag = '<span class="flip">★</span>' if t["in_off"] != t["in_321"] else ""
        rows.append(f"""
        <tr class="{cls}">
          <td class="rk">{t['rank']}</td>
          <td class="tm">{_logo("nhl", t["team"], 28)}<span class="city" style="margin-left:6px;color:{team_ink(t['team'])}">{html.escape(t['name'])}</span>{flag}</td>
          <td class="rec">{t['w']}-{t['l']}-{t['otl']}</td>
          <td class="num">{t['rw']}</td>
          <td class="pts" style="--h:{t['h_pts']:.3f}">{t['pts']}</td>
          <td class="p321" style="--h:{t['h_321']:.3f}">{t['p321']}</td>
          <td class="sub">{t['reg']}</td>
          <td class="sub">{t['ot_w']}-{t['ot_l']}</td>
          <td class="sub">{t['so_w']}-{t['so_l']}</td>
          <td class="adj"><span class="adjn">{t['adj']}</span>{move_html(t['move'])}</td>
        </tr>""")
    return f"""
    <section class="panel" style="--lead:{bg}">
      <header class="ph">
        <div class="hcol">
          <div class="big">{div}</div>
        </div>
        <div class="hcol right">
          <div class="big lname" style="color:{team_ink(lead['team'])}">{html.escape(lead['name'])}</div>
          <div class="eyebrow gold">{lead['pts']} PTS <i>·</i> {lead['p321']} 3-2-1</div>
        </div>
      </header>
      <table>
        <thead><tr>
          <th>#</th><th class="tm">Team</th><th>W-L-OTL</th><th>RW</th>
          <th class="pts">PTS</th><th class="p321">3-2-1</th>
          <th>REG</th><th>OT</th><th>SO</th><th>RANK</th>
        </tr></thead>
        <tbody>{''.join(rows)}</tbody>
      </table>
    </section>"""


def movers(divs):
    allt = [t for ts in divs.values() for t in ts]
    up = [t for t in allt if t["move"] > 0]
    dn = [t for t in allt if t["move"] < 0]
    fmt = lambda t: f'<b style="color:{team_ink(t["team"])}">{html.escape(t["name"])}</b>&nbsp;{t["rank"]}→{t["adj"]}'
    return (" ".join(f'<span class="mvr">{fmt(t)}</span>' for t in up),
            " ".join(f'<span class="mvr">{fmt(t)}</span>' for t in dn))


FIT_JS = """<script>addEventListener('load',()=>setTimeout(()=>{const bad=[];
document.querySelectorAll('.panel').forEach(p=>{const r=p.getBoundingClientRect(),name=p.querySelector('.big').textContent;
p.querySelectorAll('td,th').forEach(c=>{const e=document.createRange();e.selectNodeContents(c);const b=e.getBoundingClientRect();
if(b.right>r.right+1||b.bottom>r.bottom+1)bad.push(name+': '+c.textContent.trim())})});
document.querySelectorAll('.movers,footer').forEach(e=>{if(e.getBoundingClientRect().bottom>1500)bad.push('page: '+e.className+e.tagName)});
document.body.setAttribute('data-fit-problems',bad.join('; '))},300))</script>"""


def check_fit(html_path):
    """Stop the render if any standings cell falls outside its panel or the page runs past the bottom edge."""
    page = html_path.read_text()
    probe = html_path.with_suffix(".fit.html")
    probe.write_text(page.replace("</body>", FIT_JS + "</body>"))
    try:
        dom = subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=2000",
                              "--window-size=1200,1500", "--dump-dom", probe.as_uri()],
                             check=True, capture_output=True, text=True).stdout
    finally:
        probe.unlink()
    m = re.search(r'data-fit-problems="([^"]*)"', dom)
    if not m:
        raise SystemExit("Standings layout check did not run")
    if m.group(1):
        raise SystemExit(f"Standings layout check failed, text cut off: {m.group(1)[:400]}")


def render(divs, through, out_png, theme="midnight"):
    global PANEL_BG
    th = THEMES[theme]
    PANEL_BG = th["bg"]
    css = (ROOT / "templates" / "style.css").read_text()  # base layout
    if th["css"] != "style.css":
        css += "\n" + (ROOT / "templates" / th["css"]).read_text()  # theme overrides
    if theme == "pressbox":
        css += "\n" + (ROOT / "templates/nhl_standings.css").read_text()   # this graphic only; NBA and NFL share pressbox.css
    allt = [t for ts in divs.values() for t in ts]
    for key, hk in (("pts", "h_pts"), ("p321", "h_321")):
        lo, hi = min(t[key] for t in allt), max(t[key] for t in allt)
        for t in allt:
            t[hk] = (t[key] - lo) / ((hi - lo) or 1)
    up, dn = movers(divs)
    n_out = sum(t["in_off"] != t["in_321"] for ts in divs.values() for t in ts) or "none today"
    thr = dt.date.fromisoformat(through)
    pub = thr + dt.timedelta(days=1)
    if th["header"] == "classic":
        header = f"""
      <header class="top">
        <h1>NHL STANDINGS</h1>
        <div class="banner">Points vs. 3-2-1 <span>|</span> {pub:%B} {pub.day}, {pub.year}</div>
        <div class="subline">2026-27 regular season <span>|</span> Games through {thr:%b} {thr.day}
          <em>What if regulation wins were worth 3?</em></div>
      </header>"""
    else:
        header = f"""
      <header class="top">
        <div>
          <div class="kicker">WHAT IF REGULATION WINS WERE WORTH 3? · 2026–27</div>
          <h1>NHL Standings <span class="vs">vs</span> <span class="hl">3-2-1</span></h1>
        </div>
        <div class="meta">
          <div class="date">{pub:%b} {pub.day}, {pub.year}</div>
          <div class="thr">Games through {thr:%b} {thr.day}</div>
        </div>
      </header>"""
    body = f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>
    <div class="card theme-{theme}">{_mh("hockey")}{header}
      <div class="grid">
        {''.join(panel(d, divs[d]) for d in DIV_ORDER)}
      </div>
      <div class="movers">
        <div><span class="lbl up">CLIMB UNDER 3-2-1</span>{up}</div>
        <div><span class="lbl dn">SLIP UNDER 3-2-1</span>{dn}</div>
      </div>
      <footer>
        <div><b>3-2-1:</b> Regulation W = 3 · OT/SO W = 2 · OT/SO L = 1 · Regulation L = 0<br>
          <span class="outkey"></span>Outside a playoff spot (official) · <span class="flipkey">★</span>Playoff status flips under 3-2-1 ({n_out})</div>
        <div style="text-align:right"><b>RW</b> regulation wins · <b>REG/OT/SO</b> W-L in each game state<br>Data: NHL</div>
      </footer>
    </div></body></html>"""
    html_path = out_png.with_suffix(".html")
    html_path.write_text(body)
    check_fit(html_path)
    subprocess.run([
        "google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
        "--force-device-scale-factor=2", "--window-size=1200,1500",
        f"--screenshot={out_png}", html_path.as_uri(),
    ], check=True, capture_output=True)
    return html_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--through")
    ap.add_argument("--games", nargs="*", default=[], help="game-log CSVs applied on top of --csv")
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--out", default="out/nhl_321.png")
    ap.add_argument("--theme", default="pressbox", choices=list(THEMES) + ["all"])
    a = ap.parse_args()
    if a.live:
        rows, date = load_live()
        through = a.through or (dt.date.fromisoformat(date) - dt.timedelta(days=1)).isoformat()
    else:
        rows, through = load_csv(a.csv), a.through
        for g in a.games:
            apply_games(rows, g)
    divs = compute(rows)
    out = ROOT / a.out
    json.dump({d: ts for d, ts in divs.items()}, open(out.with_suffix(".json"), "w"), indent=1)
    themes = list(THEMES) if a.theme == "all" else [a.theme]
    for th in themes:
        o = out if len(themes) == 1 else out.with_name(f"{out.stem}_{th}.png")
        render(divs, through, o, th)
        print("wrote", o)
