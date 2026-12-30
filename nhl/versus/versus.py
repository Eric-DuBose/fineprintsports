"""Live head-to-head card for any NHL game: all situations beside 5v5, home team on the right (asset G-113, NHL Desk Editor).

    python3 nhl/versus/versus.py all                  every game today that has started, finals included
    python3 nhl/versus/versus.py live                 only games in progress
    python3 nhl/versus/versus.py CAR TBL              tonight's game for each team named
    python3 nhl/versus/versus.py all 2026-12-28       a past date (works with team names too)
    python3 nhl/versus/versus.py 2026020630           a game id
    python3 nhl/versus/versus.py --dir DIR            redraw one saved game (facts.json and events.json), no pull

Runs in GitHub Actions, because the cloud workspace can't reach NHL hosts: workflow "NHL head-to-head cards"
(.github/workflows/nhl-versus.yml). Cards and data land on the branch versus-output under versus/<game_id>/. Posts nothing.
The headline and deck are written from the numbers by words(); --head and --deck replace them for a single game.

Eric's layout, Dec 29 2026 ("I love it"): xG in all situations on the left chart, xG at 5v5 on the right, a line per team in its
own logo color, the table split the same way, and both xG totals in large type at the bottom. No difference column or xG gap row.
High-quality % = share of unblocked shots with 15% or better odds of scoring. Turnovers = giveaways plus the other team's
takeaways. Empty-net shots are left out of xG. 5v5 = five skaters a side, both goalies in; its shots per 60 use 5v5 ice time from
the league's shift reports, or the play-by-play clock when a report is missing. The xG is the house model, the same pull as nhl/lookin/lookin.py.
"""
import argparse, datetime as dt, json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from visual.cards import shell, render  # noqa: E402
from visual.platforms import CARD_TALL as SIZE  # noqa: E402
from brand import team_logo  # noqa: E402
import logo_ink  # noqa: E402
import team_colors as TC  # noqa: E402

INK, HQ = "#1A1612", 0.15
ORD = {1: "1st", 2: "2nd", 3: "3rd"}
at = lambda s: (s["period"] - 1) * 1200 + s["sec"]      # seconds since puck drop
even = lambda s: s["own_sk"] == 5 and s["opp_sk"] == 5 and not s["empty_net"]

CSS = """.sb{display:flex;align-items:center;justify-content:space-between;margin-top:8px}.sb span{display:flex;align-items:center;gap:10px}.sb b{font:800 32px Inter}.sb .cl{font:700 18px Inter}
h1{font-size:29px;margin:6px 0 4px}.deck{font-size:19px;line-height:1.25;margin-bottom:8px}svg{display:block;flex:none}svg text{font-family:Inter}
.two{display:flex;justify-content:space-between}.lab{font:800 18px Inter;margin:0 0 2px;white-space:nowrap}.yl{font:500 16px Inter;color:#4A4239;margin-bottom:3px}
.key{display:flex;justify-content:center;gap:22px;font:600 16px Inter;margin:3px 0 4px}.key span{display:flex;align-items:center;gap:7px}
table{width:100%;border-collapse:collapse;margin-top:3px;table-layout:fixed}th{font:700 16px/1.15 Inter;text-align:center;padding:2px 0 4px;border-bottom:2px solid #1A1612;white-space:nowrap}
td{text-align:center;font:800 22px Inter;padding:0;white-space:nowrap}td:first-child,th:first-child{text-align:left}td:first-child{font:600 17px Inter}
.sp{border-left:2px solid #1A1612}tr.xl td{border-top:2px solid #1A1612;font:700 16px Inter;padding-top:4px}tr.x td{font:800 30px/1.1 Inter}tr.x td:first-child{font:700 18px Inter}
tr.tm td{font:800 18px Inter;padding:2px 0}tr.tm td:first-child{font:600 16px Inter;color:#4A4239}"""


def five_time(F, events):
    """Seconds at 5v5. The league's shift reports are the better source, but one can be missing mid-game (Detroit at the Rangers, Dec 29 2026:
    zero seconds, so 61,200 shots per 60). Then use the play-by-play: each stretch between events takes the state of the event that ends it."""
    shifts, clock, prev = F["teams"][F["home"]]["toi5"], 0, 0
    for s, _, state in sorted((at(e), i, e["situation"].split(".")[0]) for i, e in enumerate(events)):
        if s > prev: clock += (s - prev) * (state == "1551"); prev = s
    return shifts if shifts >= .85 * clock else clock


def numbers(F, E, now):
    """{"all" or "5v5": {team: {stat: value}}} from the scored shots and the play-by-play."""
    so = lambda e: str(F["game_id"])[4:6] == "02" and e["period"] > 4      # a shootout isn't play
    shots, events = [s for s in E["shots"] if not so(s)], [e for e in E["events"] if not so(e)]
    other = {F["away"]: F["home"], F["home"]: F["away"]}
    out = {}
    for k in ("all", "5v5"):
        S = [s for s in shots if k == "all" or even(s)]
        V = [e for e in events if e["team"] in other and (k == "all" or e["situation"].split(".")[0] == "1551")]
        secs = now if k == "all" else five_time(F, events)
        out[k] = {}
        for t in other:
            mine = [s for s in S if s["team"] == t]; tries = [s for s in mine if not s["empty_net"]]; sog = sum(s["type"] != "missed-shot" for s in mine)
            out[k][t] = dict(goals=sum(s["goal"] for s in mine), sog=sog, hq=100 * sum(s["xg"] >= HQ for s in tries) / max(len(tries), 1), sog60=sog / max(secs, 1) * 3600,
                             # the feed lists a blocked shot under the shooter's team, and one that hit a teammate isn't a block
                             blocks=sum(e["type"] == "blocked-shot" and e["reason"] != "teammate-blocked" and e["team"] == other[t] for e in V),
                             turnovers=sum((e["type"] == "giveaway" and e["team"] == t) or (e["type"] == "takeaway" and e["team"] == other[t]) for e in V),
                             xg=sum(s["xg"] for s in tries), line=[(at(s), s["xg"]) for s in sorted(tries, key=at)])
    return out


# logo colors that work for a line but not for text, for teams logo_ink has no pale color for
LINE = {"BUF": "#FFB81C", "CGY": "#F1BE48", "STL": "#FFB81C", "VAN": "#00843D", "WPG": "#A2AAAD"}


def line_colors(l, r):
    """Chart lines in each team's own logo colors, never a stand-in black (Eric, Dec 29 2026). Lines may use a logo's gold, silver or
    ice blue, which are too pale for the text. Two all-navy logos (Toronto at Tampa Bay) have no such pair and keep the text colors."""
    opt = lambda t: list(logo_ink.NHL[t]) + [c for c in [logo_ink.PALE["nhl"].get(t) or LINE.get(t)] if c]
    ok = [(i + j, i, a, b) for i, a in enumerate(opt(l)) for j, b in enumerate(opt(r)) if not TC.clash(a, b)]
    return min(ok)[2:] if ok else logo_ink.inks("nhl", l, r)


def card(F, E, head, deck):
    l, r = F["away"], F["home"]      # home team on the right, always (Eric, Dec 29 2026)
    per, over, final = F["period"], F["through"].startswith(("End", "Final")), F["through"].startswith("Final")
    now = per * 1200 if over and per <= 3 else (per - 1) * 1200 + F["sec"]
    span = min(per, 3) * 1200 if per <= 3 else max(3900, now)
    N = numbers(F, E, now)
    col = dict(zip((l, r), logo_ink.inks("nhl", l, r)))
    lc = dict(zip((l, r), line_colors(l, r)))
    left = 1200 - F["sec"]
    clock = F["through"].split(":")[0] if over else f"{left // 60}:{left % 60:02d} left in the {ORD[per]}" if per <= 3 else "Overtime"

    PW, PH, PL = 238, 146, 32
    top = max(N[k][t]["xg"] for k in N for t in (l, r)); top = max(top, 0.5) * 1.06      # both charts share one scale
    x = lambda s: PL + s / span * (PW - PL - 10); y = lambda v: PH - 42 - v / top * (PH - 50)

    def chart(k):
        tick, o = 0.5 if top <= 2.6 else 1.0 if top <= 5 else 2.0, ""
        for n in range(int(top / tick) + 1):
            o += (f'<line x1="{PL}" x2="{x(span)}" y1="{y(n * tick):.1f}" y2="{y(n * tick):.1f}" stroke="{INK if n == 0 else "#D9D2C4"}" stroke-width="{2 if n == 0 else 1.5}"/>'
                  f'<text x="{PL - 6}" y="{y(n * tick) + 5:.1f}" font-size="16" fill="#4A4239" text-anchor="end">{n * tick:.1f}</text>')
        for m in range(0, span // 60 + 1, 5 if span <= 1200 else 10 if span <= 2400 else 20):
            o += f'<text x="{x(60 * m):.1f}" y="{PH - 23}" font-size="16" fill="#4A4239" text-anchor="middle">{m}</text>'
        o += f'<text x="{(PL + x(span)) / 2:.1f}" y="{PH - 5}" font-size="16" fill="#4A4239" text-anchor="middle">Minutes played</text>'
        for t in (r, l):
            v, pts = 0, [(0, 0)]
            for s, g in N[k][t]["line"]: pts.append((s, v)); v += g; pts.append((s, v))
            o += f'<polyline points="{" ".join(f"{x(i):.1f},{y(j):.1f}" for i, j in pts + [(now, v)])}" fill="none" stroke="{lc[t]}" stroke-width="4.5"/>'
        return f'<svg width="{PW}" height="{PH}">{o}</svg>'

    whole, pct, two = lambda v: f"{int(v + 0.5)}", lambda v: f"{int(v + 0.5)}%", "{:.2f}".format      # 12.5 prints as 13

    def pair(k, stat, f, sp):
        return f'<td class="{sp}" style="color:{col[l]}">{f(N[k][l][stat])}</td><td style="color:{col[r]}">{f(N[k][r][stat])}</td>'
    rows = "".join(f'<tr><td>{lab}</td>{pair("all", s, f, "")}{pair("5v5", s, f, "sp")}</tr>' for s, lab, f in
                   (("goals", "Goals", whole), ("sog", "Shots on goal", whole), ("hq", "High-quality %", pct), ("sog60", "Shots per 60", whole),
                    ("blocks", "Blocks", whole), ("turnovers", "Turnovers", whole)))

    # the xG totals close the card in large type, one pair under each half (Eric, Dec 29 2026)
    big = lambda k, sp: "".join(f'<td class="{sp if t == l else ""}" style="color:{col[t]}">{two(N[k][t]["xg"])}</td>' for t in (l, r))
    rows += (f'<tr class="xl"><td></td><td colspan="2">xG, all situations</td><td colspan="2" class="sp">xG at 5v5</td></tr>'
             f'<tr class="x"><td>Expected goals</td>{big("all", "")}{big("5v5", "sp")}</tr>')
    score = lambda t: f'<b style="color:{col[t]}">{F["teams"][t]["score"]}</b>'; logo = lambda t: team_logo("nhl", t, 34, tight=True)
    dash = lambda t: f'<span style="color:{col[t]}"><svg width="30" height="8"><line x1="2" x2="29" y1="4" y2="4" stroke="{lc[t]}" stroke-width="5"/></svg>{F["teams"][t]["name"]}</span>'
    yl = '<div class="yl">xG added up, shot by shot</div>'
    heads = lambda sp: f'<th class="{sp}" style="color:{col[l]}">{l}</th><th style="color:{col[r]}">{r}</th>'
    body = (f'<div class="sb"><span>{logo(l)}{score(l)}</span><span class="cl">{clock}</span><span>{score(r)}{logo(r)}</span></div><h1>{head}</h1><div class="deck">{deck}</div>'
            f'<div class="two"><div><div class="lab">xG, all situations</div>{yl}{chart("all")}</div><div><div class="lab">xG at 5v5</div>{yl}{chart("5v5")}</div></div>'
            f'<div class="key">{dash(l)}{dash(r)}</div>'
            f'<table><colgroup><col style="width:152px">{"<col>" * 4}</colgroup><tr class="tm"><td>{"Full game" if final else "So far"}</td><td colspan="2">All situations</td><td colspan="2" class="sp">5v5</td></tr>'
            f'<tr><th></th>{heads("")}{heads("sp")}</tr>{rows}</table>')
    eyebrow = "Final" if final else {1: "After one", 2: "After two", 3: "After three"}.get(per, "Live") if over else "Live"
    return shell("hockey", body, eyebrow=eyebrow, source="Data: NHL. Fine Print model.", size=SIZE, css=CSS), N


def words(F, N):
    """Headline and deck from the numbers alone: who leads on the scoreboard, then who leads in xG."""
    a, h = F["away"], F["home"]; name = lambda t: F["teams"][t]["name"]; score = lambda t: F["teams"][t]["score"]
    final = F["through"].startswith("Final"); xa, xh = (round(N["all"][t]["xg"], 2) for t in (a, h))
    up, dn = (a, h) if score(a) > score(h) else (h, a)
    tie = score(a) == score(h)
    if tie: head = "No goals yet" if score(a) == 0 else f"Tied at {score(a)}"
    else: head = f"{name(up)} {'win' if final else 'lead'}, {score(up)}-{score(dn)}"
    if max(xa, xh) < 0.05: return head, "Barely a chance for either team so far."
    if abs(xa - xh) < 0.1: return head, f"Expected goals are close: {a} {xa:.2f}, {h} {xh:.2f}."
    top, lo = (a, h) if xa > xh else (h, a)
    also = "But the" if not tie and top == dn else "The"
    return head, f"{also} {name(top)} {'led' if final else 'lead'} on xG, {max(xa, xh):.2f} to {min(xa, xh):.2f}."


def checks(F, N):
    """The card's own counts against the league's totals and the look-in's. A shootout win adds a goal that no shot on the card has."""
    so, out = "(SO)" in F["through"], []
    for t in (F["away"], F["home"]):
        T, n = F["teams"][t], N["all"][t]
        for what, mine, theirs in (("goals", n["goals"], T["score"]), ("shots", n["sog"], T["sog"]), ("5v5 xG", N["5v5"][t]["xg"], T["xg5"]), ("5v5 goals", N["5v5"][t]["goals"], T["gf5"])):
            if abs(mine - theirs) > 0.005 and not (so and what == "goals" and theirs - mine == 1): out.append(f"CHECK {t} {what}: card {mine}, feed {theirs}")
    return out


def draw(F, E, out, head=None, deck=None):
    """One game to one PNG. Prints the numbers behind it and anything that doesn't match the feed."""
    _, N = card(F, E, "", "")
    auto = words(F, N)
    page, _ = card(F, E, head or auto[0], deck or auto[1])
    print("\n" + F["through"], "|", head or auto[0], "|", deck or auto[1])
    for k in N:
        for t in N[k]: print(" ", k, t, {s: round(v, 2) for s, v in N[k][t].items() if s != "line"})
    for c in checks(F, N): print(" ", c)
    png = render([page], out / f"{F['away'].lower()}-{F['home'].lower()}", size=SIZE)[0]      # stops if any text is small or cut off
    return png.rename(png.with_name(png.name.replace("_1.png", ".png")))


def pull(args, out):
    """Pull, score and draw every game asked for. One game failing doesn't stop the others, but the run ends red."""
    sys.path[:0] = [str(ROOT / "nhl/lookin"), str(ROOT / "nhl/game")]
    import fetch_pbp, lookin
    day = next((a for a in args if re.fullmatch(r"\d{4}-\d\d-\d\d", a)), None) or str((dt.datetime.now(lookin.ET) - dt.timedelta(hours=6)).date())
    want = [a for a in args if not re.fullmatch(r"\d{4}-\d\d-\d\d", a)] or ["all"]
    games = [] if all(a.isdigit() for a in want) else (fetch_pbp.get(f"{fetch_pbp.API}/score/{day}") or {}).get("games", [])
    ids = []
    for a in want:
        if a.isdigit(): ids.append(int(a)); continue
        hit = [g["id"] for g in games if (a.lower() == "all" and g["gameState"] not in ("FUT", "PRE")) or (a.lower() == "live" and g["gameState"] in ("LIVE", "CRIT"))
               or a.upper() in (g["awayTeam"]["abbrev"], g["homeTeam"]["abbrev"])]
        if not hit: print("No game for", a, "on", day)
        ids += hit
    m, bad = lookin.model(), []
    for gid in dict.fromkeys(ids):
        try:
            pbp = fetch_pbp.get(f"{fetch_pbp.API}/gamecenter/{gid}/play-by-play")
            if not pbp or not pbp.get("plays"): print(gid, "hasn't started"); continue
            F = lookin.build(gid, pbp, lookin.toi_report(gid, "H"), lookin.toi_report(gid, "V"), m)
            E = {k: F.pop(k) for k in ("shots", "events")}
            d = out / str(gid); d.mkdir(parents=True, exist_ok=True)
            (d / "facts.json").write_text(json.dumps(F, indent=1)); (d / "events.json").write_text(json.dumps(E))
            print(draw(F, E, d))
        except (Exception, SystemExit) as e:  # noqa: BLE001
            print(f"FAILED {gid}: {type(e).__name__} {e}"); bad.append(gid)
    if bad: sys.exit(f"{len(bad)} game(s) failed: {bad}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("games", nargs="*"); ap.add_argument("--dir", type=pathlib.Path); ap.add_argument("--head"); ap.add_argument("--deck")
    ap.add_argument("--out", type=pathlib.Path, default=ROOT / "out/versus")
    a = ap.parse_args()
    if not a.dir: return pull(a.games, a.out)
    F, E = (json.loads((a.dir / f"{n}.json").read_text()) for n in ("facts", "events"))
    print(draw(F, E, a.out, a.head, a.deck))


if __name__ == "__main__":
    main()
