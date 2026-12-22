"""Shadow logger for live game feeds (Eric green light, Dec 22 2026). Posts nothing, commits nothing.

Every INTERVAL seconds, for MINUTES minutes, polls one scoreboard call per league (NHL api-web, ESPN NBA/NFL/NHL).
For games that are in progress it also pulls the detail feed. The raw feed is NOT stored anywhere: artifacts on a public
repo can be downloaded by any signed-in GitHub user, so only our own measurements are kept. One summary.csv row per poll
records status, period, clock, score, HTTP code, latency, payload size, a hash of the payload's field layout (to spot
format changes) and the play count. The summary is also printed to the job log, which the cloud sandbox can read. cdn.nba.com is NOT polled (its terms bar near-live
use). Credit if ever shown: "Data: ESPN", "Data: NHL".
"""
import argparse, csv, datetime as dt, hashlib, json, pathlib, time, zoneinfo
import requests

ET = zoneinfo.ZoneInfo("America/New_York")
UA = {"User-Agent": "FinePrintShadowLog/1.0"}
ESPN = "https://site.api.espn.com/apis/site/v2/sports"
FEEDS = {"nba": f"{ESPN}/basketball/nba", "nfl": f"{ESPN}/football/nfl", "nhl_espn": f"{ESPN}/hockey/nhl"}
NHL = "https://api-web.nhle.com/v1"
LIVE_ESPN = {"in"}
LIVE_NHL = {"LIVE", "CRIT"}


def layout(o, pre="", acc=None):
    """Sorted set of key paths (lists collapsed), hashed: changes when the feed's fields change."""
    acc = set() if acc is None else acc
    if isinstance(o, dict):
        for k, v in o.items():
            acc.add(pre + "/" + k); layout(v, pre + "/" + k, acc)
    elif isinstance(o, list):
        for v in o[:50]:
            layout(v, pre + "[]", acc)
    return acc


def plays(js):
    if not isinstance(js, dict):
        return ""
    for k in ("plays", "playByPlay"):
        if isinstance(js.get(k), list):
            return len(js[k])
    return len(js.get("plays", {}).get("items", [])) if isinstance(js.get("plays"), dict) else ""


def get(url, out, name):
    t0 = time.time()
    try:
        r = requests.get(url, headers=UA, timeout=20)
        ms = int((time.time() - t0) * 1000)
        if r.status_code == 429:
            time.sleep(30)
        if r.ok:
            js = r.json()
            return r.status_code, ms, len(r.content), js
        return r.status_code, ms, 0, None
    except Exception as e:
        return f"err:{type(e).__name__}", int((time.time() - t0) * 1000), 0, None


def summarize(path):
    rows = list(csv.DictReader(open(path)))
    by = {}
    for r in rows:
        if r["kind"] in ("scoreboard", "score", "summary", "play-by-play", "boxscore"):
            by.setdefault((r["source"], r["league"], r["kind"]), []).append(r)
    out = ["LAG SUMMARY: source/league/kind: polls, ok, median ms, layouts seen"]
    for k, v in sorted(by.items()):
        ms = sorted(int(x["ms"]) for x in v if x["ms"])
        ok = sum(1 for x in v if str(x["http"]) == "200")
        out.append(f"{'/'.join(k)}: {len(v)} polls, {ok} ok, median {ms[len(ms)//2] if ms else '-'} ms, layouts {sorted({x['layout'] for x in v if x['layout']})}")
    live = [r for r in rows if r["kind"].endswith("_game") and r["state"] in ("in", "LIVE", "CRIT")]
    out.append(f"live game rows seen: {len(live)}")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=int, default=300)
    ap.add_argument("--interval", type=int, default=150)
    ap.add_argument("--leagues", default="nba,nhl,nfl")
    ap.add_argument("--out", default="live-shadow")
    a = ap.parse_args()
    want = set(a.leagues.split(","))
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    f = open(out / "summary.csv", "w", newline="")
    w = csv.writer(f)
    w.writerow("ts_utc,source,league,game,kind,http,ms,bytes,state,period,clock,away,home,layout,plays".split(","))
    end = time.time() + a.minutes * 60
    while time.time() < end:
        now = dt.datetime.now(dt.timezone.utc)
        stamp = now.strftime("%H%M%S")
        day = None

        def row(*x, js=None):
            extra = [hashlib.md5("|".join(sorted(layout(js))).encode()).hexdigest()[:8], plays(js)] if js is not None else ["", ""]
            w.writerow([now.isoformat(timespec="seconds"), *x, *extra]); f.flush()

        for lg, base in FEEDS.items():
            if lg.split("_")[0] not in want:
                continue
            code, ms, n, js = get(f"{base}/scoreboard", day, f"{lg}_scoreboard_{stamp}.json")
            row("espn", lg, "", "scoreboard", code, ms, n, "", "", "", "", "", js=js)
            for ev in (js or {}).get("events", []):
                st = ev.get("status", {}); ty = st.get("type", {})
                comp = (ev.get("competitions") or [{}])[0].get("competitors", [])
                sc = {c.get("homeAway"): c.get("score") for c in comp}
                row("espn", lg, ev.get("id"), "scoreboard_game", code, "", "", ty.get("state"), st.get("period"),
                    st.get("displayClock"), sc.get("away"), sc.get("home"))
                if ty.get("state") in LIVE_ESPN:
                    c2, m2, n2, j2 = get(f"{base}/summary?event={ev['id']}", day, f"{lg}_{ev['id']}_summary_{stamp}.json")
                    row("espn", lg, ev["id"], "summary", c2, m2, n2, ty.get("state"), st.get("period"), st.get("displayClock"), "", "", js=j2)
        if "nhl" in want:
            d = now.astimezone(ET).strftime("%Y-%m-%d")
            code, ms, n, js = get(f"{NHL}/score/{d}", day, f"nhl_score_{stamp}.json")
            row("nhl", "nhl", "", "score", code, ms, n, "", "", "", "", "", js=js)
            for g in (js or {}).get("games", []):
                row("nhl", "nhl", g.get("id"), "score_game", code, "", "", g.get("gameState"),
                    (g.get("periodDescriptor") or {}).get("number"), (g.get("clock") or {}).get("timeRemaining"),
                    (g.get("awayTeam") or {}).get("score"), (g.get("homeTeam") or {}).get("score"))
                if g.get("gameState") in LIVE_NHL:
                    for kind in ("play-by-play", "boxscore"):
                        c2, m2, n2, j2 = get(f"{NHL}/gamecenter/{g['id']}/{kind}", day, f"nhl_{g['id']}_{kind}_{stamp}.json")
                        row("nhl", "nhl", g["id"], kind, c2, m2, n2, g.get("gameState"), "", "", "", "", js=j2)
        time.sleep(a.interval)
    f.close()
    print(summarize(out / "summary.csv"))


if __name__ == "__main__":
    main()
