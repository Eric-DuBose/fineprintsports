"""Shadow logger for live game feeds (Eric green light, Dec 22 2026). Posts nothing, commits nothing.

Every INTERVAL seconds, for MINUTES minutes, polls one scoreboard call per league (NHL api-web, ESPN NBA/NFL/NHL).
For games that are in progress it also pulls the detail feed. Raw JSON goes to OUT (a GitHub Actions artifact, never
the repo: public repo, feed terms). One summary.csv row per poll records status, period, clock, score, HTTP code,
latency and payload size, so we can measure lag and field stability. cdn.nba.com is NOT polled (its terms bar near-live
use). Credit if ever shown: "Data: ESPN", "Data: NHL".
"""
import argparse, csv, datetime as dt, json, pathlib, time, zoneinfo
import requests

ET = zoneinfo.ZoneInfo("America/New_York")
UA = {"User-Agent": "FinePrintShadowLog/1.0"}
ESPN = "https://site.api.espn.com/apis/site/v2/sports"
FEEDS = {"nba": f"{ESPN}/basketball/nba", "nfl": f"{ESPN}/football/nfl", "nhl_espn": f"{ESPN}/hockey/nhl"}
NHL = "https://api-web.nhle.com/v1"
LIVE_ESPN = {"in"}
LIVE_NHL = {"LIVE", "CRIT"}


def get(url, out, name):
    t0 = time.time()
    try:
        r = requests.get(url, headers=UA, timeout=20)
        ms = int((time.time() - t0) * 1000)
        if r.status_code == 429:
            time.sleep(30)
        if r.ok:
            (out / name).write_bytes(r.content)
            return r.status_code, ms, len(r.content), r.json()
        return r.status_code, ms, 0, None
    except Exception as e:
        return f"err:{type(e).__name__}", int((time.time() - t0) * 1000), 0, None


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
    w.writerow("ts_utc,source,league,game,kind,http,ms,bytes,state,period,clock,away,home".split(","))
    end = time.time() + a.minutes * 60
    while time.time() < end:
        now = dt.datetime.now(dt.timezone.utc)
        stamp = now.strftime("%H%M%S")
        day = out / now.strftime("%Y-%m-%d"); day.mkdir(exist_ok=True)

        def row(*x): w.writerow([now.isoformat(timespec="seconds"), *x]); f.flush()

        for lg, base in FEEDS.items():
            if lg.split("_")[0] not in want:
                continue
            code, ms, n, js = get(f"{base}/scoreboard", day, f"{lg}_scoreboard_{stamp}.json")
            row("espn", lg, "", "scoreboard", code, ms, n, "", "", "", "", "")
            for ev in (js or {}).get("events", []):
                st = ev.get("status", {}); ty = st.get("type", {})
                comp = (ev.get("competitions") or [{}])[0].get("competitors", [])
                sc = {c.get("homeAway"): c.get("score") for c in comp}
                row("espn", lg, ev.get("id"), "scoreboard_game", code, "", "", ty.get("state"), st.get("period"),
                    st.get("displayClock"), sc.get("away"), sc.get("home"))
                if ty.get("state") in LIVE_ESPN:
                    c2, m2, n2, _ = get(f"{base}/summary?event={ev['id']}", day, f"{lg}_{ev['id']}_summary_{stamp}.json")
                    row("espn", lg, ev["id"], "summary", c2, m2, n2, ty.get("state"), st.get("period"), st.get("displayClock"), "", "")
        if "nhl" in want:
            d = now.astimezone(ET).strftime("%Y-%m-%d")
            code, ms, n, js = get(f"{NHL}/score/{d}", day, f"nhl_score_{stamp}.json")
            row("nhl", "nhl", "", "score", code, ms, n, "", "", "", "", "")
            for g in (js or {}).get("games", []):
                row("nhl", "nhl", g.get("id"), "score_game", code, "", "", g.get("gameState"),
                    (g.get("periodDescriptor") or {}).get("number"), (g.get("clock") or {}).get("timeRemaining"),
                    (g.get("awayTeam") or {}).get("score"), (g.get("homeTeam") or {}).get("score"))
                if g.get("gameState") in LIVE_NHL:
                    for kind in ("play-by-play", "boxscore"):
                        c2, m2, n2, _ = get(f"{NHL}/gamecenter/{g['id']}/{kind}", day, f"nhl_{g['id']}_{kind}_{stamp}.json")
                        row("nhl", "nhl", g["id"], kind, c2, m2, n2, g.get("gameState"), "", "", "", "")
        time.sleep(a.interval)
    f.close()


if __name__ == "__main__":
    main()
