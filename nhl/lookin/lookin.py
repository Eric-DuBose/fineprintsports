"""Live look-in: where a game stands right now by the house xG model (FP-xG), one line sheet and one name scatter per team.

    python3 nhl/lookin/lookin.py live            every game in progress right now
    python3 nhl/lookin/lookin.py TBL MIN         tonight's game for each team named
    python3 nhl/lookin/lookin.py TBL --data      numbers only, no cards (fastest)
    python3 nhl/lookin/lookin.py 2026020590      a game id (works after the game too)

Runs in GitHub Actions (the cloud workspace can't reach NHL hosts): .github/workflows/nhl-lookin.yml. Posts nothing.
Writes out/lookin/<game_id>/: <team>_line-sheet.png, <team>_scatter.png (phone cards, 3:4) and facts.json.
Raw input is the NHL play-by-play and the official time-on-ice reports; every xG number is FP-xG (nhl/game/xg.py).
5v5 = five skaters a side with both goalies in. "Off"/"for" = xG the team created with a player or group on the ice,
"Def"/"against" = xG it allowed. Shifts are published when they end, so the last minute before the cutoff can be thin.
"""
import collections, datetime as dt, html, json, pathlib, pickle, re, sys, urllib.request
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GAME = ROOT / "nhl/game"
sys.path.insert(0, str(GAME)); sys.path.insert(0, str(ROOT))
import pandas as pd  # noqa: E402
import fetch_pbp, xg  # noqa: E402

OUT = ROOT / "out/lookin"
ET = ZoneInfo("America/New_York")
MIN_TOGETHER = 90     # seconds at 5v5 before a trio or pair counts as a line
INK = "#1A1612"


# ---------- pull ----------
def game_ids(args):
    """Game ids from the arguments: ids as given, team abbreviations (their game today), or "live"."""
    now = dt.datetime.now(ET)
    games = []
    for d in {(now - dt.timedelta(hours=6)).date(), now.date()}:
        games += (fetch_pbp.get(f"{fetch_pbp.API}/score/{d}") or {}).get("games", [])
    ids = []
    for a in args or ["live"]:
        if a.isdigit(): ids.append(int(a))
        elif a.lower() == "live": ids += [g["id"] for g in games if g.get("gameState") in ("LIVE", "CRIT")]
        else: ids += [g["id"] for g in games if a.upper() in (g["awayTeam"]["abbrev"], g["homeTeam"]["abbrev"])]
    return list(dict.fromkeys(ids))


def toi_report(game_id, side):
    """{sweater number: [(period, start, end)]} from the official time-on-ice report. side: "H" or "V"."""
    y = int(str(game_id)[:4])
    url = f"https://www.nhl.com/scores/htmlreports/{y}{y + 1}/T{side}{str(game_id)[4:]}.HTM"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 fineprint-stats/0.1"}), timeout=30) as f:
            raw = f.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        print("FAIL", url, e, file=sys.stderr); return {}
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw)))
    sec = lambda t: int(t.split(":")[0]) * 60 + int(t.split(":")[1])
    out = {}
    for part in re.split(r"(?= \d+ [A-Z][^\d=/:]{2,40}? Shift # Per)", text):
        h = re.match(r" ?(\d+) [A-Z][^\d=/:]{2,40}? Shift # Per", part)
        if not h: continue
        body = part.split("G=Goal P=Penalty")[-1].split(" Per SHF AVG")[0]
        out[int(h.group(1))] = [(4 if m.group(1) == "OT" else int(m.group(1)), sec(m.group(2)), sec(m.group(3)))
                                for m in re.finditer(r"\d+ (\d|OT) (\d+:\d\d) / \d+:\d\d (\d+:\d\d) / \d+:\d\d \d\d:\d\d", body)]
    return out


# ---------- model ----------
def model():
    """The production FP-xG fit (three completed seasons plus this season to date), cached for the day."""
    f = GAME / "data/xg_model.pkl"
    if f.exists(): return pickle.load(open(f, "rb"))
    shots = xg.features(xg.load())
    m = xg.fit(shots[xg.window(shots)])
    pickle.dump(m, open(f, "wb"))
    return m


def build(game_id, pbp, shifts_h, shifts_v, m):
    H, A = pbp["homeTeam"], pbp["awayTeam"]
    hid, aid = H["id"], A["id"]
    ev = pd.DataFrame(list(fetch_pbp.rows(game_id, xg.season_of(game_id), pbp)), columns=fetch_pbp.COLS)
    for c in ("x", "y", "team_id", "p1", "p2", "goalie_id"): ev[c] = pd.to_numeric(ev[c], errors="coerce")
    ev = ev[ev.period_type != "SO"]
    sh = xg.features(ev); sh["xg"] = xg.predict(m, sh)
    sh["s5"] = (sh.own_sk == 5) & (sh.opp_sk == 5) & (~sh.empty_net)
    ros = {r["playerId"]: r for r in pbp["rosterSpots"]}
    last = lambda p: ros[p]["lastName"]["default"]
    team = {p: r["teamId"] for p, r in ros.items()}
    pos = {p: r["positionCode"] for p, r in ros.items()}
    shifts = {}
    for tid, rep in ((hid, shifts_h), (aid, shifts_v)):
        for p, r in ros.items():
            if r["teamId"] == tid and pos[p] != "G" and rep.get(r["sweaterNumber"]): shifts[p] = rep[r["sweaterNumber"]]
    missing = [last(p) for p, r in ros.items() if pos[p] != "G" and p not in shifts]
    if len(missing) > 4: print("  no shifts yet for", ", ".join(missing))
    end = (int(ev.period.max()), int(ev[ev.period == ev.period.max()].sec.max()))
    byt = {t: [p for p in shifts if team[p] == t] for t in (hid, aid)}
    ons = {}
    for per in range(1, end[0] + 1):
        for s in range(1, 1201):
            if (per, s) > end: break
            ons[(per, s)] = {t: [p for p in byt[t] if any(q == per and a < s <= b for q, a, b in shifts[p])] for t in (hid, aid)}
    five = {k for k, o in ons.items() if len(o[hid]) == 5 and len(o[aid]) == 5}
    shots5 = [(int(r.period), int(r.sec), int(r.team_id), float(r.xg), int(r.goal)) for r in sh[sh.s5].itertuples()]
    is_f = lambda p: pos[p] != "D"

    def together(t, pids):
        on = {k for k in ons if all(p in ons[k][t] for p in pids)}
        v = lambda own, i: sum(z[i] for z in shots5 if (z[0], z[1]) in on and (z[2] == t) == own)
        return dict(names=[last(p) for p in pids], first=[ros[p]["firstName"]["default"] for p in pids], pos=[pos[p] for p in pids],
                    toi=len(on & five), xgf=v(True, 3), xga=v(False, 3), gf=v(True, 4), ga=v(False, 4))

    num = lambda v: None if v in ("", None) or pd.isna(v) else float(v)
    shots = [dict(period=int(r.period), sec=int(r.sec), team=A["abbrev"] if r.team_id == aid else H["abbrev"], type=r.type, shot_type=r.shot_type,
                  who=last(int(r.p1)) if r.p1 in ros else "", xg=round(float(r.xg), 4), goal=int(r.goal), depth=num(r.depth), lat=num(r.lat), empty_net=bool(r.empty_net),
                  own_sk=int(r.own_sk), opp_sk=int(r.opp_sk), rush=int(r.rush), rebound=int(r.rebound), goalie=last(int(r.goalie_id)) if r.goalie_id in ros else "")
             for r in sh.itertuples()]
    events = [dict(period=int(r.period), sec=int(r.sec), type=r.type, team={aid: A["abbrev"], hid: H["abbrev"]}.get(r.team_id), zone=r.zone if isinstance(r.zone, str) else "",
                   who=last(int(r.p1)) if r.p1 in ros else "", situation=str(r.situation), pen_min=num(r.pen_min), pen=str(r.pen_desc or ""), reason=str(r.reason or ""))
              for r in ev.itertuples()]

    out = {}
    for t, o, tm in ((aid, hid, A), (hid, aid, H)):
        trio, pair = collections.Counter(), collections.Counter()
        for k in five:
            f = tuple(sorted(p for p in ons[k][t] if is_f(p))); d = tuple(sorted(p for p in ons[k][t] if not is_f(p)))
            if len(f) == 3: trio[f] += 1
            if len(d) == 2: pair[d] += 1

        def greedy(c, n):
            used, picked = set(), []
            for k, secs in c.most_common():
                if secs >= MIN_TOGETHER and not used & set(k) and len(picked) < n: picked.append(k); used |= set(k)
            return picked, used
        fl, uf = greedy(trio, 4); dp, ud = greedy(pair, 3)
        mine, theirs = sh[sh.team_id == t], sh[sh.team_id == o]
        rows = []
        for p in byt[t]:
            u = together(t, [p]); g = mine[mine.p1 == p]
            rows.append(dict(name=last(p), first=u["first"][0], pos=pos[p], toi5=u["toi"], xgf5=u["xgf"], xga5=u["xga"], gf5=u["gf"], ga5=u["ga"],
                             ixg=float(g.xg.sum()), ixg5=float(g[g.s5].xg.sum()), goals=int(g.goal.sum()), lined=p in uf or p in ud))
        out[tm["abbrev"]] = dict(
            name=(tm.get("commonName") or {}).get("default", tm["abbrev"]), score=tm.get("score", 0), sog=tm.get("sog", 0),
            xg_all=float(mine.xg.sum()), xga_all=float(theirs.xg.sum()), xg5=float(mine[mine.s5].xg.sum()), xga5=float(theirs[theirs.s5].xg.sum()),
            gf5=int(mine[mine.s5].goal.sum()), ga5=int(theirs[theirs.s5].goal.sum()), toi5=len(five),
            fwd=[together(t, k) for k in fl], pairs=[together(t, k) for k in dp], rows=rows)
        chk = sum(r["xgf5"] for r in rows) / 5
        print(f'{tm["abbrev"]}: xG {out[tm["abbrev"]]["xg_all"]:.2f} all, {out[tm["abbrev"]]["xg5"]:.2f} 5v5 (on-ice check {chk:.2f}), {len(rows)} skaters with shifts')
    cl = pbp.get("clock") or {}
    per = pbp.get("periodDescriptor", {}).get("number", end[0])
    nth = {1: "1st", 2: "2nd", 3: "3rd"}.get(per, "overtime")
    state = pbp.get("gameState")
    if state in ("FINAL", "OFF"): when = "Final" + ("" if per <= 3 else " (OT)" if per == 4 else " (SO)")
    elif cl.get("inIntermission"): when = f"End of {nth}" if per <= 3 else "End of overtime"
    else: when = f"Through {end[1] // 60}:{end[1] % 60:02d} of {'the ' + nth if per <= 3 else nth}"
    a, h = out[A["abbrev"]], out[H["abbrev"]]
    return dict(game_id=game_id, away=A["abbrev"], home=H["abbrev"], state=state, period=end[0], sec=end[1],
                through=f'{when}: {a["name"]} {a["score"]}, {h["name"]} {h["score"]}', teams=out, shots=shots, events=events)


# ---------- cards ----------
f2 = lambda v: f"{v:.2f}"
sg = lambda v: f"{v:+.2f}"
mm = lambda s: f"{int(s) // 60}:{int(s) % 60:02d}"
PH = 404
CSS = """.sc{font:700 16px Inter;color:#4A4239;margin:8px 0 0}
.th{display:flex;align-items:center;gap:8px;margin:2px 0 2px}.tn{font:800 26px Inter}
.tt{margin-left:auto;font:600 16px/1.15 Inter;color:#4A4239;text-align:right}.tt .big{font:700 16px Inter;color:#1A1612}.tt .big b{font:800 24px Inter}.tt b.sm{font:800 16px Inter}
h3{font:800 22px/1.1 Inter;margin:4px 0 4px}.lg{font:500 16px/1.25 Inter;color:#4A4239;margin-top:6px}
.sec{font:800 16px Inter;letter-spacing:.06em;text-transform:uppercase;color:#B3361F;margin:8px 0 2px}
.ln{display:flex;align-items:stretch;border-bottom:1px solid #D9D2C4;padding:3px 0}.ln .ps{flex:1;display:flex;gap:4px}.ln .p{flex:1;min-width:0}
.ln .p b{display:block;font:800 17px Inter;white-space:nowrap}.ln .p span{font:500 16px Inter;color:#4A4239}
.ln .u{width:156px;text-align:right}.ln .u b{display:block;font:800 22px/1 Inter}.ln .u span{font:500 16px Inter;color:#4A4239;white-space:nowrap}
.pl{position:relative;width:488px;height:%dpx;margin-top:4px;border:2px solid #1A1612;border-radius:10px;overflow:hidden}
.pl .vx{position:absolute;top:0;bottom:0;width:0;border-left:2px dashed #B9AE9A}.pl .hy{position:absolute;left:0;right:0;height:0;border-top:2px dashed #B9AE9A}
.pl .tag{position:absolute;font:800 16px Inter;letter-spacing:.03em;color:#A89C86;text-transform:uppercase}
.pl .tag i{display:block;font:600 16px/1.1 Inter;font-style:normal;letter-spacing:0;text-transform:none}
.pl .nm{position:absolute;font:800 16px/18px Inter;white-space:nowrap;transform:translate(-50%%,-50%%)}
.axx{display:flex;justify-content:space-between;font:600 16px Inter;color:#4A4239;margin-top:2px}""" % PH


def cards(facts, ab, outdir):
    from visual.cards import shell, render
    from visual.platforms import CARD_TALL as size
    from brand import team_logo
    import logo_ink
    D = facts["teams"][ab]
    color = logo_ink.NHL[ab][0]
    netc = lambda v: color if v > 0.005 else INK
    dup = collections.Counter(r["name"] for r in D["rows"])
    label = lambda name, first: f"{first[0]}. {name}" if dup[name] > 1 else name
    own = {(r["name"], r["first"]): r for r in D["rows"]}
    head = lambda title: (
        f'<div class="sc">{facts["through"]}</div><div class="th">{team_logo("nhl", ab, 40, tight=True)}<span class="tn" style="color:{color}">{D["name"]}</span>'
        f'<span class="tt"><span class="big"><b style="color:{color}">{f2(D["xg_all"])}</b> xG for &middot; <b>{f2(D["xga_all"])}</b> against</span><br>'
        f'5v5: <b class="sm" style="color:{color}">{f2(D["xg5"])}</b> for &middot; <b class="sm">{f2(D["xga5"])}</b> against</span></div><h3>{title}</h3>')

    def line(u):
        order = sorted(range(len(u["names"])), key=lambda i: "LCRD".find(u["pos"][i]))
        ps = "".join(f'<div class="p"><b>{label(u["names"][i], u["first"][i])}</b><span>{f2(own[(u["names"][i], u["first"][i])]["ixg5"])} own xG</span></div>' for i in order)
        net = u["xgf"] - u["xga"]
        return f'<div class="ln"><div class="ps">{ps}</div><div class="u"><b style="color:{netc(net)}">{sg(net)}</b><span>{mm(u["toi"])} &middot; G {u["gf"]}-{u["ga"]}</span></div></div>'
    b = head("The line sheet") + '<div class="sec">Forwards</div>' + "".join(map(line, D["fwd"])) + '<div class="sec">Defense</div>' + "".join(map(line, D["pairs"]))
    net = D["xg5"] - D["xga5"]
    b += (f'<div class="ln" style="border-top:2px solid {INK};border-bottom:0;margin-top:4px"><div class="ps"><div class="p"><b>Team at 5v5</b></div></div>'
          f'<div class="u"><b style="color:{netc(net)}">{sg(net)}</b><span>{mm(D["toi5"])} &middot; G {D["gf5"]}-{D["ga5"]}</span></div></div>')
    loose = [r for r in D["rows"] if not r["lined"]]
    if loose:
        b += f'<div class="lg" style="color:{INK};font-weight:700">No set line: ' + ", ".join(f'{label(r["name"], r["first"])} {sg(r["xgf5"] - r["xga5"])}' for r in loose[:4]) + '</div>'
    b += '<div class="lg">5v5 only. Net xG, minutes together, goals for-against. Data: NHL.</div>'
    pages = [shell("hockey", b, eyebrow="LIVE xG", source="", size=size, css=CSS)]

    # names plotted by xG created (right) and allowed (up = less), per minute on the ice, against the team's own pace
    W = 484
    pts = [(r, r["xgf5"] / max(r["toi5"], 1) * 3600, r["xga5"] / max(r["toi5"], 1) * 3600) for r in D["rows"] if r["toi5"] >= 60]
    tf, ta = D["xg5"] / max(D["toi5"], 1) * 3600, D["xga5"] / max(D["toi5"], 1) * 3600
    xm = max([p[1] for p in pts] + [tf * 1.6, 0.1]) * 1.02; ym = max([p[2] for p in pts] + [ta * 1.6, 0.1]) * 1.02
    lab = []
    for r, x, y in pts:
        nm = label(r["name"], r["first"]); w = len(nm) * 9.6 + 6
        lab.append([nm, min(max(x / xm * W, w / 2 + 4), W - w / 2 - 4), min(max(y / ym * (PH - 4), 52), PH - 54), w, r["xgf5"] - r["xga5"]])
    for _ in range(300):
        moved = False
        for i in range(len(lab)):
            for j in range(i + 1, len(lab)):
                a, c = lab[i], lab[j]
                if abs(a[1] - c[1]) < (a[3] + c[3]) / 2 and abs(a[2] - c[2]) < 19:
                    push = (19 - abs(a[2] - c[2])) / 2 + 0.5; s = 1 if a[2] >= c[2] else -1
                    a[2] = min(max(a[2] + s * push, 50), PH - 52); c[2] = min(max(c[2] - s * push, 50), PH - 52); moved = True
        if not moved: break
    plot = (f'<div class="pl"><div class="vx" style="left:{tf / xm * W:.0f}px"></div><div class="hy" style="top:{ta / ym * (PH - 4):.0f}px"></div>'
            '<div class="tag" style="left:8px;top:4px">Quiet shifts<i>less for, less against</i></div>'
            '<div class="tag" style="right:8px;top:4px;text-align:right">Winning both ways<i>more for, less against</i></div>'
            '<div class="tag" style="left:8px;bottom:4px">Under pressure<i>less for, more against</i></div>'
            '<div class="tag" style="right:8px;bottom:4px;text-align:right">Trading chances<i>more for, more against</i></div>'
            + "".join(f'<div class="nm" style="left:{x:.0f}px;top:{y:.0f}px;color:{netc(n)}">{nm}</div>' for nm, x, y, w, n in lab) + '</div>')
    b = (head("Who tilted the ice") + plot + '<div class="axx"><span>Right = more xG for</span><span>Up = less xG against</span></div>'
         '<div class="lg">5v5 xG per minute with him on the ice. Dashed lines = team pace. Colored = net positive.</div>')
    pages.append(shell("hockey", b, eyebrow="LIVE xG", source="Data: NHL. Fine Print xG model.", size=size, css=CSS))
    pngs = render(pages, outdir / ab.lower(), size=size, strict=False)
    for png, kind in zip(pngs, ("line-sheet", "scatter")): png.rename(outdir / f"{ab.lower()}_{kind}.png")


def main(args):
    quick = "--data" in args      # numbers only, no cards: the fastest refresh
    args = [a for a in args if a != "--data"]
    ids = game_ids(args)
    if not ids: print("No games match", args or ["live"]); return
    m = model()
    for gid in ids:
        pbp = fetch_pbp.get(f"{fetch_pbp.API}/gamecenter/{gid}/play-by-play")
        if not pbp or not pbp.get("plays"): print(gid, "no play-by-play yet"); continue
        if not any(p.get("typeDescKey") in ("shot-on-goal", "missed-shot", "goal") for p in pbp["plays"]): print(gid, "no shots yet"); continue      # one game just under way must not stop the rest
        facts = build(gid, pbp, toi_report(gid, "H"), toi_report(gid, "V"), m)
        d = OUT / str(gid); d.mkdir(parents=True, exist_ok=True)
        ev = {k: facts.pop(k) for k in ("shots", "events")}
        (d / "facts.json").write_text(json.dumps(facts, indent=1))
        (d / "events.json").write_text(json.dumps(ev))      # every scored shot and event, for one-off story graphics
        for ab in () if quick else (facts["away"], facts["home"]): cards(facts, ab, d)
        print(gid, facts["through"])


if __name__ == "__main__":
    main(sys.argv[1:])
