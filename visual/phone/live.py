"""Phone cards for the regular posts, approved by Eric Dec 22 2026: NHL and NBA Tonight, NHL, NBA and NFL standings.

    python -m visual.phone.live KIND DATE        # KIND: standings, tonight, nba-standings, nba-tonight, nfl-standings, nfl-schedule

Run by the posting workflows just before social/post.py. Writes out/phone/<DATE>-<KIND>_<n>.png and out/phone/<DATE>-<KIND>.json
([{"png", "alt"}], first card leads the post). Tonight cards are drawn from the games the full page printed (tonight_page.py saves
them), standings from the same data and code as the full page, so a phone card can't disagree with it. If a card fails its layout
check, or the page left no data, nothing is written and the full graphic posts alone, with a warning on the run.
"""
import datetime as dt, html, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
for p in (ROOT / "nfl", ROOT / "nba", ROOT): sys.path.insert(0, str(p))
import brand, logo_ink, tonight_page as TP   # noqa: E402
from visual.cards import shell, render   # noqa: E402
from visual.platforms import CARD, CARD_TALL   # noqa: E402

INK, PAPER, MUTE, RED, GREEN = "#1A1612", "#F4EFE6", "#4A4239", "#B4361B", "#1E7A4C"
esc = lambda s: html.escape(str(s))
minus = lambda s: str(s).replace("-", "\u2212") if str(s)[:1] == "-" else str(s)
CSS = """
.card{padding:18px 26px 12px}.src{padding-bottom:5px;line-height:1.25}.lg{object-fit:contain;flex:none}
.tm{display:flex;align-items:center;gap:9px;white-space:nowrap}
h1.t{font-size:32px;margin:10px 0 4px}
.sch td{font:700 18px Inter;padding:0;border-bottom:1px solid #1A161226;white-space:nowrap}table{width:100%;border-collapse:collapse}
.rw{display:grid;grid-template-columns:62px 1fr auto;align-items:center;border-bottom:1px solid #1A161230;flex:1;font:700 18px/1.3 Inter}
.pk{display:flex;align-items:center;gap:6px;font-weight:800;font-size:20px}
.st{table-layout:fixed}.st td,.st th{white-space:nowrap;text-align:right;padding:0 0 0 9px}.st th{font:700 16px Inter;color:#4A4239;padding-bottom:3px}
.st td{font:700 18px Inter;border-bottom:1px solid #1A161220}.st td:nth-child(1){width:26px;padding:0;text-align:center;font-size:17px;color:#4A4239}.st td:nth-child(2),.st th:nth-child(2){text-align:left;padding-left:6px}
.st tr.out td{background:#E6DED0}.st tr.cut td{border-bottom:2px solid #1A1612}.st .tm{font-weight:800;gap:7px}
.dv{font:800 19px Inter;margin:5px 0 1px}.up{color:#1E7A4C}.dn{color:#B4361B}
.sc{display:flex;align-items:center;gap:12px;font:800 38px/1.1 Inter;letter-spacing:-.02em;white-space:nowrap}.sc span:last-child{margin-left:auto}
.sec{font:800 19px Inter;border-top:3px solid #1A1612;padding-top:6px;margin-top:12px;display:flex;justify-content:space-between;align-items:baseline}.sec i{font:600 16px Inter;color:#4A4239}
.card svg{flex:none}.sec.f{border-top:0;margin-top:3px}.big{font:800 52px/1 Inter;letter-spacing:-.03em}.p{font:500 19px/1.32 Inter}
"""


def logo(lg, t, w, h):
    return TP.logo(lg, t, w, h) if lg != "nfl" else (f'<span style="width:{w}px;height:{h}px;display:inline-flex;align-items:center;justify-content:center;flex:none">' + brand.team_logo("nfl", t, h).replace("/logos/nfl/", "/logos/nfl_full/").replace(f"width:{h}px", f"width:{w}px") + "</span>")


def team(lg, t, name, ink, px=22, w=38, h=30):
    return f'<span class="tm" style="color:{ink};font-size:{px}px;font-weight:800">{logo(lg, t, w, h)}{esc(name)}</span>'


# ---------------------------------------------------------------- Tonight
T_CSS = CSS + """
.g2{display:flex;flex-direction:column;gap:2px;margin:6px 0 2px}.g2 .r{display:flex;justify-content:space-between;align-items:center}.g2 i{font:600 17px Inter;color:#4A4239}
.mw{border-top:2px solid #1A1612;border-bottom:2px solid #1A1612;padding:6px 0;margin:6px 0}.mw .k{color:#4A4239}
.n{font:500 18px/1.28 Inter;border-left:5px solid var(--c);padding-left:9px;margin:5px 0}
.s5{flex:1;display:flex;flex-direction:column;margin-top:4px}.sr{flex:1;display:grid;grid-template-columns:1fr 150px 1fr;align-items:center;border-bottom:1px solid #1A161222;font:700 16px Inter}
.sr>span{text-align:center}.c{display:flex;gap:7px;align-items:baseline;white-space:nowrap}.c b{font-size:20px;font-weight:800}.c.h{justify-content:flex-end;flex-direction:row-reverse;justify-content:flex-start}
"""


def split(rest):
    """Up to ten games on one card; a longer slate is shared out evenly, so no card is left with a single game."""
    k = -(-len(rest) // 10); n = -(-len(rest) // k) if k else 0
    return [rest[i:i + n] for i in range(0, len(rest), n)] if rest else []


def tonight(lg, sport, games, date, asof=None):
    L = lg.upper(); day = f"{L} · {date}"; g = next((x for x in games if x["gotn"]), games[0]); a, h = g["away"], g["home"]
    TP.check([g])
    arrow = lambda c: f'<span class="{ {"up": "up", "dn": "dn"}.get(c["cls"], "") }">{c["arrow"]}</span>'
    cell = lambda c, ink, k: f'<div class="c {k}"><b style="color:{ink}">{minus(c["v"])}</b><span>{c["rank"]}</span>{arrow(c)}</div>'
    fav = g[g["fav"]]
    t_ = lambda t: f'<div class="r">{team(lg, t["abbr"], t["full"], t["ink"], 26, 48, 36)}<i>{t["sub"].split(" · ")[0]}</i></div>'
    one = (f'<div class="k" style="margin-top:9px">Game of the Night · {g["time"]}{"" if g["time"].endswith("M") else " PM"} ET</div><div class="g2">{t_(a)}{t_(h)}</div>'
           f'<div class="mw"><div class="k">Modeled winner</div>{team(lg, fav["abbr"], fav["full"] + " - " + format(g["pct"], ".1f") + "%", fav["ink"], 26, 44, 34)}</div>'
           + "".join(f'<div class="n" style="--c:{t["ink"]}">{g["notes"][s]}</div>' for s, t in (("away", a), ("home", h)))
           + '<div class="s5">' + "".join(f'<div class="sr">{cell(x, a["ink"], "")}<span>{esc(l.replace(" / game", ""))}</span>{cell(y, h["ink"], "h")}</div>' for l, sh, x, y in g["stats"][:5]) + "</div>")
    pages = [shell(sport, one, eyebrow=day, source=f"{asof}. Arrow: last 10 vs. season" if asof else "Per game, league rank. Arrow: last 10 games vs. season", css=T_CSS)]
    rest = sorted([x for x in games if x is not g], key=lambda x: x["order"])
    for part in split(rest):
        rows = "".join(f'<div class="rw"><span>{x["time"].replace(" PM", "")}</span><div>{team(lg, x["away"]["abbr"], x["away"]["city"], x["away"]["ink"], 19, 32, 25)}{team(lg, x["home"]["abbr"], x["home"]["city"], x["home"]["ink"], 19, 32, 25)}</div>'
                       f'<span class="pk" style="color:{x[x["fav"]]["ink"]}">{logo(lg, x[x["fav"]]["abbr"], 34, 27)}{x["pct"]:.1f}%</span></div>' for x in part)
        pages.append(shell(sport, f'<div class="k" style="margin-top:9px;display:flex;justify-content:space-between"><span>The rest of tonight</span><span>Modeled winner</span></div><div style="flex:1;display:flex;flex-direction:column">{rows}</div>',
                           eyebrow=day, source=f"Times ET. {asof}" if asof else "Times ET, PM. Home team listed second", css=T_CSS))
    return pages


def table(head, rows, w=None):
    return f'<table class="st" style="flex:1"><tr>{"".join(f'<th style="width:{x}">{h}</th>' for h, x in zip(head, w or ["auto"] * len(head)))}</tr>{"".join(rows)}</table>'


def tr(cells, cls=""):
    return f'<tr class="{cls}">' + "".join(c if str(c).startswith("<td") else f"<td>{c}</td>" for c in cells) + "</tr>"


def nhl_standings(d):
    import build
    divs = build.compute(build.load_csv(ROOT / f"data/standings_{d}.csv")); D = dt.date.fromisoformat(d) + dt.timedelta(days=1); pages = []
    ink = lambda t: logo_ink.PAL["nhl"][t][0]
    for c in ("East", "West"):
        b = f'<h1 class="t">{c}ern Conference</h1>'
        for v in build.CONFERENCES[c]:
            rows = [tr([t["rank"], team("nhl", t["team"], t["name"], ink(t["team"]), 18, 30, 23), f'{t["w"]}-{t["l"]}-{t["otl"]}', f'<b>{t["pts"]}</b>', f'<b style="color:{RED}">{t["p321"]}</b>',
                        f'{t["adj"]} ' + (f'<span class="up">▲{t["move"]}</span>' if t["move"] > 0 else f'<span class="dn">▼{-t["move"]}</span>' if t["move"] < 0 else "")], "" if t["in_off"] else "out") for t in divs[v]]
            b += table(["", v, "Record", "PTS", f'<span style="color:{RED}">3-2-1</span>', "Rank"], rows, ["26px", "auto", "92px", "52px", "62px", "64px"])
        pages.append(shell("hockey", b, eyebrow=f"NHL · {D:%b} {D.day}", css=CSS, size=CARD_TALL, source="3-2-1: regulation wins worth 3. Shaded: out of the playoffs"))
    return pages


def nba_standings(d):
    import importlib.util as iu, season_sim
    sp = iu.spec_from_file_location("nba_st", ROOT / "nba/standings.py"); S = iu.module_from_spec(sp); sp.loader.exec_module(S)
    rows = S.load_csv(ROOT / f"nba/data/standings_{d}.csv"); confs = S.compute(rows); D = dt.date.fromisoformat(d) + dt.timedelta(days=1)
    sim = season_sim.run(D.isoformat(), {r["team"]: (r["w"], r["l"]) for r in rows}); pages = []
    for c in ("East", "West"):
        body = [tr([t["seed"], team("nba", t["team"], t["name"], logo_ink.PAL["nba"][t["team"]][0], 18, 30, 24), f'{t["w"]}-{t["l"]}', t["l10"], f'<span class="{"up" if t["streak"][0] == "W" else "dn"}">{t["streak"]}</span>', f'<b>{sim[t["team"]]["proj_w"]}-{sim[t["team"]]["proj_l"]}</b>'],
                   ("cut " if t["seed"] in (6, 10) else "") + ("out" if t["seed"] > 10 else "")) for t in confs[c]]
        pages.append(shell("basketball", f'<h1 class="t">{c}ern Conference</h1>' + table(["", "Team", "Record", "Last 10", "Streak", "Projected"], body, ["26px", "auto", "66px", "74px", "66px", "92px"]), eyebrow=f"NBA · {D:%b} {D.day}", css=CSS, size=CARD_TALL, source="Lines: top 6 are in, 7 to 10 play in. Shaded: out"))
    return pages


def nfl_standings(games):
    import weekly as W
    g = W.load(games); wk = int(g[g.done].week.max()); rec = W.records(g); W.seed(rec); TM = W.sim_for(games)["teams"]; pages = []
    for c in ("AFC", "NFC"):
        b = f'<h1 class="t" style="margin-bottom:0">{c} after Week {wk}</h1>'
        for i, v in enumerate(x for x in W.DIVS if x.startswith(c)):
            body = [tr([str(R["seed"] or ""), team("nfl", R["team"], W.NICK[R["team"]], logo_ink.PAL["nfl"][R["team"]][0], 18, 30, 24), W.wl(R), f'<span class="{"up" if R["streak"][0] == "W" else "dn"}">{R["streak"]}</span>', W.pc(TM[R["team"]]["playoffs"]), f'<b>{W.pc(TM[R["team"]]["sb"])}</b>'],
                       "" if R["seed"] and R["seed"] <= 7 else "out") for R in sorted((rec[t] for t in W.DIVS[v]), key=lambda R: R["divrank"])]
            b += table(["", v, "Record", "Streak", "Playoffs", "Title"], body, ["26px", "auto", "80px", "66px", "82px", "54px"])
        pages.append(shell("football", b, eyebrow=f"NFL · Week {wk}", css=CSS, size=CARD_TALL, source="Left: conference seed. Shaded: out today. Title: win it all"))
    return pages


TEAMS_ALT = {"standings": "NHL {c}ern Conference standings, phone size: record, points, points if regulation wins were worth 3, and the rank that gives.",
             "nba-standings": "NBA {c}ern Conference standings, phone size: record, last 10 games, streak and projected final record.",
             "nfl-standings": "{c} standings by division, phone size: record, streak, playoff chance and title chance."}


def tonight_alts(L, games):
    g = next((x for x in games if x["gotn"]), games[0]); f = g[g["fav"]]
    one = (f'{L} Game of the Night, phone size: {g["away"]["full"]} at {g["home"]["full"]}, {g["time"]} ET. Modeled winner: {f["full"]}, {g["pct"]:.1f}%. '
           + " ".join(re.sub(r"<[^>]+>", "", g["notes"][s]) for s in ("away", "home")))
    rest = sorted([x for x in games if x is not g], key=lambda x: x["order"])
    line = lambda x: f'{x["away"]["city"]} at {x["home"]["city"]}, {x["time"]}: {x[x["fav"]]["city"]} {x["pct"]:.1f}%'
    return [one] + [f"The rest of tonight in the {L}, modeled winners. " + "; ".join(line(x) for x in part) + "." for part in split(rest)]


def build(kind, date):
    prev = (dt.date.fromisoformat(date) - dt.timedelta(days=1)).isoformat(); size = CARD
    if kind in ("tonight", "nba-tonight"):
        lg = "nba" if kind.startswith("nba") else "nhl"; f = TP.saved(lg, date)
        if not f.exists(): raise FileNotFoundError(f"{f.relative_to(ROOT)}: the full page saved no games")
        d = json.loads(f.read_text()); pages = tonight(lg, "basketball" if lg == "nba" else "hockey", d["games"], d["date"].rsplit(",", 1)[0], d.get("asof"))
        alts = tonight_alts(lg.upper(), d["games"])
    elif kind == "nfl-schedule":   # drawn from the numbers the full page saved
        from visual.phone import nfl_week
        d = json.loads((ROOT / f"graphics/nfl/weekly/nfl_schedule_{date}.json").read_text()); size = CARD_TALL
        pages, alts = zip(*nfl_week.cards(d["facts"]["week"], d["cards"]))
    else:
        size = CARD_TALL
        pages = nhl_standings(prev) if kind == "standings" else nba_standings(prev) if kind == "nba-standings" else nfl_standings(str(ROOT / "nfl/raw/games.csv"))
        alts = [TEAMS_ALT[kind].format(c=c) for c in (("AFC", "NFC") if kind == "nfl-standings" else ("East", "West"))]
    out = ROOT / "out/phone" / f"{date}-{kind}"; man = out.with_suffix(".json"); man.unlink(missing_ok=True)
    pngs = render(pages, out, size=size)   # strict: text cut off, too small or past the edge stops here
    man.write_text(json.dumps([{"png": str(p.relative_to(ROOT)), "alt": a} for p, a in zip(pngs, alts)], ensure_ascii=False, indent=1) + "\n")
    return pngs


if __name__ == "__main__":
    try: print("phone cards:", *(p.name for p in build(*sys.argv[1:3])))
    except (Exception, SystemExit) as e:   # never holds the post: the full graphic goes out alone, and the run says why
        print(f"::warning title=Phone cards not built::{sys.argv[1]} {sys.argv[2]}: {type(e).__name__}: {str(e)[:400]}".replace("\n", " "))
