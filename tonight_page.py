"""One 'Tonight' page for every league (approved by Eric, Dec 22 2026). The league files (tonight.py, nba/tonight.py) prepare the
numbers; this file owns the layout, so NHL and NBA can't drift apart.

A game is a dict:
  time, tv, tags [text], gotn bool, away/home {abbr, city, full, nick, sub, ink}, fav 'away'|'home', pct 63.7,
  notes {'away': html, 'home': html, 'both': html or None}      a callout for each team, every time (checked below)
  box {'title', 'sub', 'rows': [(name, ink, html)]}             goalies in hockey, who is out in basketball
  stats [(label, short label, cell, cell)] with cell = {v, rank, l10, cls, arrow}
"""
import datetime, html, json, pathlib, re, subprocess

import brand

ROOT = pathlib.Path(__file__).resolve().parent
ordn = lambda n: f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
esc = lambda s: html.escape(str(s))
minus = lambda s: s.replace("-", "\u2212") if s[:1] == "-" else s

CSS = """
:root{--paper:#F4EFE6;--ink:#1A1612;--mute:#6E655A;--red:#B4361B;--green:#1E7A4C}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1200px;height:1500px;background:var(--paper)}
body{font-family:Inter,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:1200px;height:1500px;padding:16px 46px 10px;display:flex;flex-direction:column}
.lg{object-fit:contain;flex:none}
.top{display:flex;justify-content:space-between;align-items:flex-end;border-bottom:3px double var(--ink);padding-bottom:9px}
.kicker{font-size:13px;font-weight:800;letter-spacing:.22em;color:var(--red)}
h1{font-weight:700;font-size:44px;line-height:1.04;margin-top:3px;white-space:nowrap}h1 em{color:var(--red);font-style:normal}
.meta{text-align:right;white-space:nowrap}.meta .d{font-weight:700;font-size:25px}.meta .s{color:var(--mute);font-size:14px;margin-top:3px}
.strip{display:grid;grid-template-columns:1fr 1fr 1fr;border-bottom:1px solid var(--ink)}
.strip div{display:flex;align-items:center;gap:12px;padding:7px 16px 7px 0}.strip div+div{border-left:1px solid #1A161230;padding-left:16px}
.strip b{font-weight:700;font-size:38px;line-height:1;color:var(--red);white-space:nowrap}.strip span{font-size:14px;line-height:1.3;color:#3B342C}
.big{flex:1;display:flex;flex-direction:column;margin-top:5px}
.card{flex:1;border-top:2px solid var(--ink);padding:8px 0 7px;display:grid;grid-template-columns:47% 1fr;column-gap:24px}
.card.gotn{border-top:5px solid var(--ink);background:linear-gradient(180deg,#B4361B0D,transparent 60%)}
.info{min-width:0;display:flex;flex-direction:column}
.crow{display:flex;align-items:center;gap:10px;min-height:25px}
.tag{font-size:12px;font-weight:800;letter-spacing:.14em;color:var(--mute);border:1px solid #6E655A66;border-radius:3px;padding:3px 8px;white-space:nowrap}
.tag.on{color:#fff;background:var(--red);border-color:var(--red)}
.time{font-weight:700;font-size:20px;display:flex;align-items:baseline;gap:5px;white-space:nowrap}.crow .time{margin-left:auto}
.time em{font-style:normal;font-size:11px;color:var(--mute);font-weight:700;letter-spacing:.08em}
.tv{font-size:11.5px;font-weight:800;letter-spacing:.08em;color:#fff;background:var(--ink);border-radius:3px;padding:3px 6px;margin-left:4px;align-self:center}
.teams{margin-top:5px;display:flex;flex-direction:column;gap:4px}
.tm{display:flex;align-items:center;gap:10px;white-space:nowrap;line-height:1.15}.tm b{font-size:27px;font-weight:800}.tm i{font-style:normal;font-size:14px;font-weight:600;color:var(--mute);padding-top:6px}
.bl{list-style:none;margin:8px 0 6px}
.bl li{position:relative;font-size:15px;line-height:1.3;padding:2px 0 2px 15px;color:#3B342C}
.bl li::before{content:"";position:absolute;left:0;top:8px;width:7px;height:7px;background:var(--c)}
.box{margin-top:auto}
.bh{display:flex;justify-content:space-between;font-size:11px;font-weight:700;letter-spacing:.09em;color:var(--mute);border-bottom:1px solid #1A161230;padding-bottom:3px}
.br{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:4px 0;border-bottom:1px solid #1A161212;font-size:15px;white-space:nowrap}
.br>b{font-size:16px;font-weight:800;overflow:hidden;text-overflow:ellipsis}
.side{border-left:1px solid #1A161230;padding-left:22px;display:flex;flex-direction:column}
.k{font-size:11px;font-weight:700;letter-spacing:.14em;color:var(--mute)}
.mw{display:flex;align-items:center;gap:9px;font-size:23px;font-weight:800;line-height:1.15;margin:3px 0 9px;white-space:nowrap}
.sh{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;font-size:15px;font-weight:800;padding-bottom:4px;border-bottom:1px solid #1A161240}
.sh span:last-child{text-align:right}.sh .m{font-size:10.5px;letter-spacing:.09em;font-weight:700;color:var(--mute)}
.sr{flex:1;display:grid;grid-template-columns:1fr 150px 1fr;align-items:center;padding:3px 0;border-bottom:1px solid #1A161214}
.sr>.l{text-align:center;font-size:13px;font-weight:700}
.c{display:grid;grid-template-columns:62px 36px 1fr;align-items:baseline;white-space:nowrap}
.c b{font-size:19px;font-weight:800}.c .r{font-size:13px;font-weight:700;color:var(--mute)}
.t{font-size:13px;font-weight:700}.t.up{color:var(--green)}.t.dn{color:var(--red)}.t.fl{color:var(--mute)}
.sr .c:last-child{grid-template-columns:1fr 62px 36px 64px}.sr .c:last-child b{grid-column:2;text-align:left}
.br .c{grid-template-columns:auto 34px 66px;column-gap:8px}.br .t{text-align:right}
.rows{border-top:2px solid var(--ink)}
.row{display:grid;grid-template-columns:84px 228px 206px 1fr;align-items:center;border-top:1px solid #1A161230;min-height:var(--rh);padding:3px 0}
.row.hd{border-top:none;min-height:0;padding:5px 0 3px}.row.hd .g b{font-size:10.5px;letter-spacing:.06em;color:var(--mute);font-weight:700}
.row .time{font-size:17px;flex-wrap:wrap;row-gap:2px}.row .tv{margin-left:0;font-size:9.5px;padding:2px 5px}
.row .tm{gap:7px;line-height:1.25}.row .tm b{font-size:16px}.row .tm i{font-size:12px;padding-top:2px}
.row .k{font-size:9.5px}.row .mw{font-size:16px;gap:6px;margin:2px 0 0}
.gs{display:grid;grid-template-columns:repeat(6,1fr);line-height:1.5}
.g{display:flex;align-items:baseline;justify-content:center;gap:4px;white-space:nowrap}.g b{font-size:15px;font-weight:800}.g .t{font-size:11.5px}
footer{display:flex;align-items:flex-start;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:7px;margin-top:4px;font-size:11.5px;color:var(--mute);line-height:1.45}
footer b{color:var(--ink)}
"""


ESPN_NBA = {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}   # box-score codes -> our logo files


def logo(lg, t, w, h):
    """The mark, drawn from a copy with the empty border cut off (assets/logos_tight), so its colors show at this size."""
    f = ROOT / "assets/logos_tight" / lg / f"{ESPN_NBA.get(t, t) if lg == 'nba' else t}.svg"
    return f'<span style="width:{w}px;height:{h}px;display:inline-flex;align-items:center;justify-content:center;flex:none"><img src="{f.as_uri()}" alt="" style="width:100%;height:100%;object-fit:contain"></span>'


def trend(cell):
    return f'<span class="t {cell["cls"]}">{cell["arrow"]} {minus(cell["l10"])}</span>' if cell.get("l10") else ""


def full_cell(c, ink):
    return f'<div class="c"><b style="color:{ink}">{minus(c["v"])}</b><span class="r">{c["rank"]}</span>{trend(c)}</div>'


def winner(g, lg, small=False):
    if g["pct"] is None: return '<div class="k">MODELED WINNER</div><div class="mw">Win chance unavailable</div>'
    t = g[g["fav"]]
    name, (w, h) = (t["city"], (28, 22)) if small else (t["full"], (44, 34))
    return (f'<div class="k">MODELED WINNER</div><div class="mw" style="color:{t["ink"]}">{logo(lg, t["abbr"], w, h)}'
            f'<span>{esc(name)} {"" if small else "- "}{g["pct"]:.1f}%</span></div>')


def when(g):
    return f'<span class="time">{g["time"]} <em>ET</em>{f"""<span class="tv">{esc(g["tv"])}</span>""" if g["tv"] else ""}</span>'


def card(g, lg):
    a, h = g["away"], g["home"]
    team = lambda t: f'<div class="tm" style="color:{t["ink"]}">{logo(lg, t["abbr"], 54, 40)}<b>{esc(t["city"])}</b><i>{t["sub"]}</i></div>'
    tags = "".join(f'<span class="tag{" on" if x.startswith(("GAME OF", "NBA CUP")) else ""}">{esc(x)}</span>' for x in g["tags"])
    li = "".join(f'<li style="--c:{c}">{n}</li>' for n, c in ((g["notes"]["away"], a["ink"]), (g["notes"]["home"], h["ink"]), *((x, "#6E655A") for x in g["notes"]["both"])))
    b = g["box"]
    rows = "".join(f'<div class="br"><b style="color:{ink}">{esc(n)}</b>{v}</div>' for n, ink, v in b["rows"]) if b else ""
    st = "".join(f'<div class="sr">{full_cell(x, a["ink"])}<span class="l">{esc(l)}</span>{full_cell(y, h["ink"])}</div>' for l, _, x, y in g["stats"])
    return (f'<div class="card{" gotn" if g["gotn"] else ""}"><div class="info"><div class="crow">{tags}{when(g)}</div>'
            f'<div class="teams">{team(a)}{team(h)}</div><ul class="bl">{li}</ul>'
            + (f'<div class="box"><div class="bh"><span>{b["title"]}</span><span>{b["sub"]}</span></div>{rows}</div>' if b else "") + '</div>'
            f'<div class="side">{winner(g, lg)}<div class="sh"><span style="color:{a["ink"]}">{esc(a["city"])}</span>'
            f'<span class="m">SEASON · LEAGUE RANK · LAST 10</span><span style="color:{h["ink"]}">{esc(h["city"])}</span></div>{st}</div></div>')


def row(g, lg):
    a, h = g["away"], g["home"]
    team = lambda t: f'<div class="tm" style="color:{t["ink"]}">{logo(lg, t["abbr"], 32, 25)}<b>{esc(t["city"])}</b><i>{t["subs"]}</i></div>'
    line = lambda t, i: '<div class="gs">' + "".join(f'<span class="g"><b style="color:{t["ink"]}">{minus(s[i]["v"])}</b>{trend(s[i]).replace("> ", ">", 1).replace(s[i]["arrow"] + " ", s[i]["arrow"])}</span>' for s in g["short"]) + "</div>"
    return f'<div class="row">{when(g)}<div>{team(a)}{team(h)}</div><div>{winner(g, lg, True)}</div><div>{line(a, 2)}{line(h, 3)}</div></div>'


def check(games):
    """Every team on a full card gets its own callout, and both teams must be readable next to each other."""
    bad = [f'{g["away"]["city"]} at {g["home"]["city"]}: no callout for {g[s]["city"]}' for g in games for s in ("away", "home") if not g["notes"].get(s)]
    if bad:
        raise SystemExit("Tonight page: " + "; ".join(bad))


def saved(lg, day):
    """Where the games behind one night's page are kept, so the phone cards print exactly the same numbers."""
    return ROOT / ("nba/data" if lg == "nba" else "data") / f"tonight/{lg}_{day}.json"


CHROME = ["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars"]
# writes where the footer ends, so render() can see whether the whole page fits before it takes the picture
MEASURE = "<script>addEventListener('load',()=>{document.body.dataset.end=Math.ceil(document.querySelector('footer').getBoundingClientRect().bottom)})</script>"


def page_end(f, tall):
    """How far down the page really runs, in page pixels."""
    dom = subprocess.run(CHROME + [f"--window-size=1200,{tall}", "--dump-dom", f.as_uri()], check=True, capture_output=True, text=True).stdout
    m = re.search(r'data-end="(\d+)"', dom)
    if not m:
        raise SystemExit("Tonight page: could not measure the page height")
    return int(m.group(1))


def render(out, lg, sport, kicker, headline, date, through, strip, games, foot, right, nbig=None):
    """games: strongest first (Game of the Night on top). The first few get full cards, the rest one row each.
    When the full cards run past the bottom edge, the last one drops to a row until everything fits (Dec 28 2026: four games
    with long notes ran 150 px over and the fourth was cut off)."""
    n = len(games); tall = {1: 640, 2: 1060}.get(n, 1500); out = pathlib.Path(out).resolve()
    nbig = nbig or (n if n <= 4 else 3 if n <= 6 else 2 if n <= 10 else 1)
    while True:
        f = write_page(out, lg, sport, kicker, headline, date, through, strip, games, foot, right, nbig, tall)
        end = page_end(f, tall)
        if end <= tall:
            break
        if nbig <= 1:
            raise SystemExit(f"Tonight page: the content runs to {end}px on a {tall}px page")
        nbig -= 1
        print(f"Tonight page: ran to {end}px of {tall}px; trying {nbig} full card{'' if nbig == 1 else 's'}")
    subprocess.run(CHROME + ["--force-device-scale-factor=2", f"--window-size=1200,{tall}", f"--screenshot={out}", f.as_uri()], check=True, capture_output=True)
    day = datetime.datetime.strptime(date.replace(".", ""), "%b %d, %Y" if len(date.split()[0]) == 3 else "%B %d, %Y").date()
    s = saved(lg, day); s.parent.mkdir(parents=True, exist_ok=True)
    s.write_text(json.dumps({"date": date, "games": games}, ensure_ascii=False) + "\n")
    return out, f


def write_page(out, lg, sport, kicker, headline, date, through, strip, games, foot, right, nbig, tall):
    """The page as HTML next to the picture: nbig full cards, the rest as rows."""
    big, rest = games[:nbig], sorted(games[nbig:], key=lambda g: g["order"])
    check(big)
    hd = ""
    if rest:
        hd = ('<div class="row hd"><span></span><span></span><span></span><div class="gs">' +
              "".join(f'<span class="g"><b>{esc(s[1])}</b></span>' for s in rest[0]["short"]) + "</div></div>")
    page = f"""<!doctype html><html><head><meta charset="utf-8"><style>{CSS}.page{{height:{tall}px;--rh:{66 if len(rest) <= 8 else 54}px}}</style></head><body><div class="page">
    {brand.masthead_html(sport, size=40, word=24)}
    <header class="top"><div><div class="kicker">{kicker}</div><h1>{headline}</h1></div><div class="meta"><div class="d">{date}</div><div class="s">Standings through {through}</div></div></header>
    <div class="strip">{"".join(f"<div><b>{v}</b><span>{t}</span></div>" for v, t in strip)}</div>
    <div class="big">{"".join(card(g, lg) for g in big)}</div>
    {f'<div class="rows">{hd}{"".join(row(g, lg) for g in rest)}</div>' if rest else ""}
    <footer><div>{foot}</div><div style="text-align:right;white-space:nowrap">{right}</div></footer></div>{MEASURE}</body></html>"""
    f = out.with_suffix(".html"); f.write_text(page)
    return f
