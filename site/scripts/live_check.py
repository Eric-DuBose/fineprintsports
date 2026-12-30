"""Does the live game page show the same numbers our recap would? One command per night.

    python3 site/scripts/live_check.py 2026020628          one game, after it ends (or during)
    python3 site/scripts/live_check.py yesterday           every game of that day ("today", or YYYY-MM-DD)
    python3 site/scripts/live_check.py live --watch 60     follow the games in progress for an hour, a reading a minute

Runs the page's own JavaScript (site/public/app/nhl-live-*.js) and the recap's Python (nhl/game/xg.py, nhl/lookin/lookin.py) on
the same play-by-play and prints any difference, then sets both beside the xG we posted. --watch also logs what the NHL took back
or changed while the game was on. Lines and pairs are checked when the NHL's ice time reports can be read.
The cloud workspace can't reach the NHL, so there it uses the play-by-play saved with each recap (nhl/game/data/target/). On the real feed it also says which shots the NHL changed
after our recap read the game. For the
rest, run the workflow "Live page check" (.github/workflows/site-live-check.yml). Nothing is posted, and no NHL file is kept.
"""
import argparse, contextlib, csv, datetime as dt, io, json, pathlib, subprocess, sys, tempfile, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
for p in (ROOT / "site/scripts/export", ROOT / "nhl/lookin", ROOT / "nhl/game", ROOT): sys.path.insert(0, str(p))
import pandas as pd  # noqa: E402
import fetch_pbp, lookin, nhl_live, xg  # noqa: E402

API, SAVED = fetch_pbp.API, ROOT / "nhl/game/data/target"
KEYS = (("goals", "goals"), ("sog", "shots on goal"), ("blocks", "blocks"), ("turnovers", "turnovers"), ("xg", "xG"))
SEEN = {}      # game id -> the last reading, for --watch


def pbp_of(gid, online):
    saved = SAVED / f"{gid}_pbp.json"
    p = fetch_pbp.get(f"{API}/gamecenter/{gid}/play-by-play", tries=2) if online else None
    return p or (json.loads(saved.read_text()) if saved.exists() else None)


def page(tmp, gid, pbp, reports):
    """The page's numbers, by running its own code."""
    f = tmp / f"{gid}.json"; f.write_text(json.dumps(pbp)); files = [str(tmp / "model.json"), str(f)]
    if reports:
        for side, text in zip("HV", reports): (tmp / f"{gid}{side}.html").write_text(text); files.append(str(tmp / f"{gid}{side}.html"))
    r = subprocess.run(["node", str(ROOT / "site/scripts/live-numbers.mjs"), *files], capture_output=True, text=True)
    if r.returncode: raise SystemExit(r.stderr)
    return json.loads(r.stdout)


def recap(gid, pbp, m):
    """The same numbers through the recap's Python."""
    ev = pd.DataFrame(list(fetch_pbp.rows(gid, xg.season_of(gid), pbp)), columns=fetch_pbp.COLS)
    for c in ("x", "y", "team_id", "p1", "p2", "goalie_id", "situation"): ev[c] = pd.to_numeric(ev[c], errors="coerce")
    c, out = nhl_live.compact(ev, m), {}
    for side in ("awayTeam", "homeTeam"):
        us = int(side == "homeTeam"); s = [x for x in c["shots"] if x[1] == us]; ours = [x for x in s if not x[5]]
        out[pbp[side]["abbrev"]] = dict(goals=sum(x[4] for x in s), sog=sum(x[3] for x in ours), xg=sum(x[2] or 0 for x in ours),
                                        blocks=sum(x[1] == us for x in c["blocks"]), turnovers=sum(x[1] == us for x in c["turnovers"]))
    return out


def why(gid, pbp, js, m):
    """(real, rounding): the shots the two score differently and the inputs behind each, and how many differ only because an angle sits on
    one of the model's cuts. Processors round the last digit of an angle differently, so a model fitted on one machine can send such a
    shot the other way on the next. The page always goes with the machine that fitted it."""
    ev = pd.DataFrame(list(fetch_pbp.rows(gid, xg.season_of(gid), pbp)), columns=fetch_pbp.COLS)
    for c in ("x", "y", "team_id", "p1", "p2", "goalie_id", "situation"): ev[c] = pd.to_numeric(ev[c], errors="coerce")
    q = xg.features(ev); q["xg"] = xg.predict(m, q); q["low"] = xg.predict(m, q.assign(angle=q.angle * (1 - 1e-9))); page_, out, rounding = {i: (x, f) for i, x, f in js["inputs"]}, [], 0
    for _, r in q.iterrows():
        x, f = page_.pop(r.idx, (None, {}))
        if x is not None and abs(x - r.xg) > 1e-6 and abs(x - r.low) < 1e-6: rounding += 1
        elif x is None or abs(x - r.xg) > 1e-6:
            off = {k: (f.get(k), float(r[k])) for k in xg.FEATS if x is not None and abs((f.get(k) if f.get(k) is not None else 1e9) - float(r[k])) > 0}
            e = pbp["plays"][r.idx]; out.append(f"shot {r.idx} (P{r.period} {r.sec}s) page {x}, recap {r.xg}; inputs that differ: {off or 'none'}; at {r.x},{r.y}, side {e.get('homeTeamDefendingSide')}, {r.shot_type}, distance {r.dist!r}, angle {r.angle!r}, speed {r.speed!r}")
    return out + [f"shot {i} is only on the page" for i in page_], rounding


def shapes(o, pre=""):
    """Field names only, never values: to see what a live feed carries that a finished one doesn't."""
    if isinstance(o, dict): return {x for k, v in o.items() for x in {f"{pre}{k}"} | shapes(v, f"{pre}{k}.")}
    return {x for v in o for x in shapes(v, pre)} if isinstance(o, list) else set()


def reading(gid, pbp, js):
    """What changed since the last look, for --watch: shots that vanished or were rescored by a new spot or type."""
    was, now = SEEN.get(gid), {(p, s, t): round(x, 4) for p, s, t, x in js["shots"]}
    SEEN[gid] = now
    if was is None: return ""
    gone = [k for k in was if k not in now]; moved = [k for k in now if k in was and now[k] != was[k]]
    late = [k for k in now if k not in was and was and (k[0], k[1]) < max((q[0], q[1]) for q in was)]
    f = lambda q: ", ".join(f"{t} P{p} {s // 60}:{s % 60:02d}" for p, s, t in q[:4])
    return "".join(f"; {len(q)} {w} ({f(q)})" for q, w in ((gone, "gone or moved"), (moved, "rescored"), (late, "added late")) if q)


def check(gid, tmp, m, online, say_all=True):
    pbp = pbp_of(gid, online)
    if not pbp or not pbp.get("plays"): print(f"{gid}: no play-by-play yet"); return True
    A, H = pbp["awayTeam"]["abbrev"], pbp["homeTeam"]["abbrev"]
    reports = None
    if online:
        import urllib.request
        with contextlib.suppress(Exception):
            y = int(str(gid)[:4])
            reports = [urllib.request.urlopen(urllib.request.Request(f"https://www.nhl.com/scores/htmlreports/{y}{y + 1}/T{s}{str(gid)[4:]}.HTM", headers={"User-Agent": "Mozilla/5.0 fineprint-stats/0.1"}), timeout=30).read().decode("utf-8", "replace") for s in "HV"]
    js, py = page(tmp, gid, pbp, reports), recap(gid, pbp, m)
    bad = [f"{t} {name}: page {js['teams'][t][k]:.4g}, recap code {py[t][k]:.4g}" for t in (A, H) for k, name in KEYS if abs(js["teams"][t][k] - py[t][k]) > (0.001 if k == "xg" else 1e-9)]
    c = pbp.get("clock") or {}
    print(f"{gid} {A} at {H} | {pbp.get('gameState')} {js['status'].get('text')} | feed clock {c.get('timeRemaining')} running={c.get('running')} break={c.get('inIntermission')} | "
          + " | ".join(f"{t} {js['score'][t]}, {js['teams'][t]['sog']} shots (NHL {js['official'].get(t, 'not yet')}), {js['teams'][t]['blocks']} blocks, {js['teams'][t]['xg']:.2f} xG" for t in (A, H)) + reading(gid, pbp, js))
    if reports and say_all:
        with contextlib.redirect_stdout(io.StringIO()):
            lk = lookin.build(gid, pbp, *[read_shifts(r) for r in reports], m)
        n = [0, 0]
        for t in (A, H):
            L, P = js["lines"][t], lk["teams"][t]
            for mine, theirs, what in ((L["forwards"], P["fwd"], "line"), (L["pairs"], P["pairs"], "pair"), (L["skaters"], [dict(names=[r["name"]], toi=r["toi5"], xgf=r["xgf5"], xga=r["xga5"], gf=r["gf5"], ga=r["ga5"]) for r in P["rows"]], "skater")):
                key = lambda q: (*sorted(q["names"]), q.get("secs", q.get("toi")))
                a, b = sorted(mine, key=key), sorted(theirs, key=key); n[what == "skater"] += len(b)
                if [key(x) for x in a] != [key(x) for x in b]: bad.append(f"{t} {what}s differ: {[key(x) for x in a if key(x) not in map(key, b)]} vs {[key(x) for x in b if key(x) not in map(key, a)]}"); continue
                bad += [f"{t} {what} {x['names']}: {k} {x[k]:.3f} vs {y[k]:.3f}" for x, y in zip(a, b) for k in ("xgf", "xga", "gf", "ga") if abs(x[k] - y[k]) > 0.001]
        print(f"   ice time reports read: {n[0]} lines and pairs and {n[1]} skaters checked")
    post = next((ROOT / "graphics/nhl/recaps").glob(f"*/{gid}.json"), None)
    if post and say_all:
        x = (json.loads(post.read_text()).get("facts") or {}).get("xg_no_empty_net") or {}
        place = {pbp[s]["placeName"]["default"]: pbp[s]["abbrev"] for s in ("awayTeam", "homeTeam")}
        if x and all(k in place for k in x): print("   posted recap xG: " + ", ".join(f"{place[k]} {v} (page {js['teams'][place[k]]['xg']:.2f})" for k, v in x.items()))
    if online and say_all and (SAVED / f"{gid}_pbp.json").exists():      # what the NHL changed after our recap read the game
        keep, old = SEEN.get(gid), page(tmp, gid, json.loads((SAVED / f"{gid}_pbp.json").read_text()), None)
        SEEN.pop(gid); reading(gid, None, old); said = reading(gid, None, js); SEEN[gid] = keep
        if said: print("   changed by the NHL since the recap" + said + " | xG " + ", ".join(f"{t} {old['teams'][t]['xg']:.2f} to {js['teams'][t]['xg']:.2f}" for t in (A, H)))
    if any(" xG: " in b for b in bad):
        real, rounding = why(gid, pbp, js, m)
        if real: bad += real
        elif rounding: bad = [b for b in bad if " xG: " not in b and ": xgf " not in b and ": xga " not in b]; print(f"   {rounding} shot scored apart only by this machine's rounding of an angle")
    for b in bad: print("   DIFFERENT", b)
    if not bad and say_all: print("   page and recap code agree")
    return not bad


def read_shifts(text):
    """lookin.toi_report on a report already in hand."""
    real = lookin.urllib.request.urlopen
    lookin.urllib.request.urlopen = lambda *a, **k: io.BytesIO(text.encode())
    try: return lookin.toi_report(2026020001, "H")
    finally: lookin.urllib.request.urlopen = real


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("games", nargs="+"); ap.add_argument("--watch", type=int, default=0, metavar="MINUTES")
    ap.add_argument("--fields", action="store_true", help="also list feed fields that no finished game on file has")
    a = ap.parse_args(); now = dt.datetime.now(lookin.ET); day = {"today": now.date(), "yesterday": now.date() - dt.timedelta(1)}
    online = fetch_pbp.get(f"{API}/score/{now.date()}", tries=1); ids = []
    for g in a.games:
        d = str(day.get(g, g))
        if g.isdigit(): ids.append(int(g))
        elif g == "live": ids += lookin.game_ids(["live"])
        else: ids += [x["id"] for x in ((fetch_pbp.get(f"{API}/score/{d}") or {}).get("games", []) if online else [dict(id=int(r["game_id"])) for r in csv.DictReader(open(xg.DATA / "games_20262027.csv")) if r["date"] == d])]
    if online: print("score feed:", {s: sum(g.get("gameState") == s for g in online["games"]) for s in {g.get("gameState") for g in online["games"]}}, "fields:", " ".join(sorted(k for k in shapes(online["games"]) if k.count(".") < 2 and "Name" not in k)))
    if not ids: print("No games match", a.games); return
    m, ok = lookin.model(), True
    with tempfile.TemporaryDirectory() as t:
        tmp = pathlib.Path(t); (tmp / "model.json").write_text(json.dumps(nhl_live.model_json(m)))
        if a.fields and online:
            known = {x for f in sorted(SAVED.glob("*_pbp.json"))[-20:] for x in shapes(json.loads(f.read_text()))}
            for i in ids[:4]: p = pbp_of(i, True) or {}; print(i, "fields new to us:", sorted(shapes(p) - known) or "none", "| missing:", sorted(k for k in known - shapes(p) if k.count(".") < 2) or "none")
        for i in ids: ok &= check(i, tmp, m, bool(online))
        over = set() if not online else {g["id"] for g in online["games"] if g.get("gameState") in ("OFF", "FINAL")} | {i for i in ids if i not in {g["id"] for g in online["games"]}}
        stop = time.time() + 60 * a.watch
        while time.time() < stop:
            time.sleep(60); print(f"-- {dt.datetime.now(lookin.ET):%I:%M:%S %p} ET")
            for i in ids:
                if i not in over: ok &= check(i, tmp, m, True, say_all=False)
        if a.watch:
            for i in ids: ok &= i in over or check(i, tmp, m, True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
