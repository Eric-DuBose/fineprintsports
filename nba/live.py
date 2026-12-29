"""Automatic NBA postgame recaps: find games that just ended, add them to the season tables, render the recap,
have Claude write the copy, check it, and queue it to post. Run by .github/workflows/nba-live.yml.

  python nba/live.py candidates     prints ESPN event ids of finals from today/yesterday (ET) with no recap yet
  python nba/live.py ingest IDS     downloads those games and adds them to nba/data (used by this run only)
  python nba/live.py publish IDS    renders each recap, writes the copy, checks it, writes the caption
                                    graphics/nba/<date>/<id>.json with status "auto" or "held: <why>"
  python nba/live.py next-post      prints "<id> <date>" for the oldest checked recap not yet posted
  python nba/live.py held           prints any recap from the last day still held, one per line (the workflow then ends red)
  python nba/live.py caption ID     prints the post text (for a look before anything goes out)

Game of the Night: nba/tonight.py writes nba/data/gotn_<date>.json each morning; that game's recap gets the
GAME OF THE NIGHT label on the graphic and leads its post with it.
"""
import datetime as dt, gzip, json, pathlib, re, subprocess, sys, time, urllib.request
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from cup import is_cup_final, neutral  # noqa: E402
REPO = ROOT.parent
GFX = REPO / "graphics/nba"
RAW = ROOT / "raw/espn"
ET = ZoneInfo("America/New_York")
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
HDR = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
# A recap held for one of these is built again on every run until it passes: the page did not fit (recap.py now squeezes to
# fit), or ESPN's play-by-play was missing plays, which ESPN often fills in within hours. Neither retry makes a paid call.
RETRY = ("held: fits on the page", "held: play-by-play final")
WAIT_MIN = 8          # minutes after the final before building: ESPN finishes its box score and play-by-play
NORM = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH", "PHO": "PHX", "BRK": "BKN"}


def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=30) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                print(f"failed {url}: {e}", file=sys.stderr)
                return None
            time.sleep(3 * (i + 1))


def finals():
    """Completed regular-season events from yesterday and today (ET): [(event id, ET date, minutes since final)]."""
    now = dt.datetime.now(ET)
    out = []
    for d in (now.date() - dt.timedelta(days=1), now.date()):
        b = get(f"{ESPN}/scoreboard?dates={d:%Y%m%d}")
        if not b:
            continue
        for ev in json.loads(b).get("events", []):
            st = ev["competitions"][0]["status"]["type"]
            if not st.get("completed") or (ev.get("season", {}).get("type") != 2 and not is_cup_final(ev)):
                continue
            start = dt.datetime.fromisoformat(ev["date"].replace("Z", "+00:00")).astimezone(ET)
            out.append((ev["id"], str(start.date()), start))
    return out


def has_recap(gid, day):
    f = GFX / day / f"{gid}.json"
    if not f.exists():
        return False
    try:
        c = json.loads(f.read_text()); sys.path.insert(0, str(REPO / "social")); import held as holds
        return not c.get("status", "").startswith(RETRY) and not holds.redraw_pending(f"nba-{gid}", c)
    except json.JSONDecodeError:
        return True


def candidates():
    now = dt.datetime.now(ET)
    ids = []
    for gid, day, start in finals():
        # a final needs ~2h of game first; WAIT_MIN more lets ESPN settle the box score
        # ...and only games that tipped off in the last 7 hours, so a late start never back-fills a stale slate
        age = (now - start).total_seconds() / 60
        if has_recap(gid, day) or age < 120 + WAIT_MIN or age > 30 * 60:
            continue
        ids.append(gid)
    print(" ".join(ids))


def ingest(ids):
    sys.path.insert(0, str(ROOT))
    import parse
    RAW.mkdir(parents=True, exist_ok=True)
    files = []
    for gid in ids:
        b = get(f"{ESPN}/summary?event={gid}")
        if not b:
            continue
        f = RAW / f"summary_{gid}.json.gz"
        f.write_bytes(gzip.compress(b))
        files.append(f)
    if files:
        parse.main(files)


def gotn(day):
    f = ROOT / "data" / f"gotn_{day}.json"
    if not f.exists():
        return None
    d = json.loads(f.read_text())
    return {NORM.get(d["away"], d["away"]), NORM.get(d["home"], d["home"])}


def tag(team, nick):
    """The team's official slogan hashtag (nba/ref/hashtags.json), else its nickname."""
    f = ROOT / "ref/hashtags.json"
    official = json.loads(f.read_text()).get(team) if f.exists() else None
    return "#" + (official or re.sub(r"[^A-Za-z0-9]", "", nick))


def caption(gid):
    import pandas as pd
    g = pd.read_csv(ROOT / "data/games.csv", dtype={"game_id": str}).set_index("game_id").loc[gid]
    day = (pd.to_datetime(g.date) - pd.Timedelta(hours=5)).date().isoformat()
    st = json.loads((ROOT / f"stories/{gid}.json").read_text()) if (ROOT / f"stories/{gid}.json").exists() else {}
    hw = g.home_score > g.away_score
    W, L = (g.home_nick, g.away_nick) if hw else (g.away_nick, g.home_nick)
    WT, LT = (g.home, g.away) if hw else (g.away, g.home)
    ws, ls = (g.home_score, g.away_score) if hw else (g.away_score, g.home_score)
    line1 = f"{W} {int(ws)}, {L} {int(ls)}"
    hook = st.get("post") or (st.get("deck", "").split(". ")[0].rstrip(".") + "." if st.get("deck") else "")
    if len(hook) > 170:
        hook = hook[:167].rsplit(" ", 1)[0] + "…"
    feat = gotn(day) == {g.home, g.away}
    cupf = neutral(day, g.home, g.away)
    tags = f"#FinePrintSports #NBA {tag(WT, W)} {tag(LT, L)}"
    text = "\n\n".join(x for x in ["NBA Cup final" if cupf else "Game of the Night" if feat else "", line1, hook, "The Fine Print ⬇️", tags] if x)
    alt = (f"The Fine Print NBA recap: {line1}. Win-chance chart with the biggest swings, a court map of where the points came from, "
           f"and how often each team wins with average shooting. " + st.get("deck", ""))
    sys.path.insert(0, str(ROOT.parent / "social"))
    from copyedit import compact
    ff = ROOT / f"raw/facts/{gid}.json"
    facts = {**(compact(json.loads(ff.read_text())) if ff.exists() else {}), **{k: st[k] for k in ("deck", "kicker") if st.get(k)}}
    return {"text": text, "alt": alt[:1000], "day": day, "gotn": feat, "facts": facts, "headline": line1}


def run(cmd):
    r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
    print((r.stdout or "")[-1200:], (r.stderr or "")[-1200:], sep="\n")
    return r


def publish(ids):
    import pandas as pd
    games = pd.read_csv(ROOT / "data/games.csv", dtype={"game_id": str}).set_index("game_id")
    ready = []
    for gid in ids:
        if gid not in games.index:
            print(f"{gid}: not in the season tables (download failed?)"); continue
        r = run([sys.executable, "nba/recap.py", gid, "--cards"])
        if r.returncode == 3:   # recap.py held it: the play-by-play does not add up to the official final
            day = str((pd.to_datetime(games.loc[gid, "date"]) - pd.Timedelta(hours=5)).date())
            (GFX / day).mkdir(parents=True, exist_ok=True)
            (GFX / day / f"{gid}.json").write_text(json.dumps(
                {"status": "held: play-by-play final does not match the official final",
                 "png": f"NBA Recap {games.loc[gid, 'away']} at {games.loc[gid, 'home']}.png", "detail": (r.stderr or "").strip()[-400:]},
                indent=1) + "\n")
            print(f"{gid}: HELD, play-by-play final does not match the official final"); continue
        if r.returncode:
            print(f"{gid}: render failed"); continue
        hand = (ROOT / f"stories/{gid}.json").exists()
        if not hand:
            if run([sys.executable, "nba/write_story.py", gid]).returncode == 0:
                run([sys.executable, "social/fact_lock.py", "nba", gid])   # cut every sentence the game doesn't confirm
                r = run([sys.executable, "nba/recap.py", gid, "--cards"])
            else:
                print(f"{gid}: no Claude copy, posting with the automatic copy")
        cap = caption(gid)
        day = cap.pop("day")
        g = games.loc[gid]
        png = GFX / day / f"NBA Recap {g.away} at {g.home}.png"
        ov = re.findall(r"overlap px (-?[\d.]+)", r.stdout or "")
        checks = {
            "graphic exists": png.exists() and png.stat().st_size > 200_000,
            "fits on the page": bool(ov) and float(ov[-1]) <= -1,
            "caption fits X": len(cap["text"]) + cap["text"].count("⬇") <= 280,
            "final score in caption": f"{int(g.home_score)}" in cap["text"] and f"{int(g.away_score)}" in cap["text"],
        }
        ff = ROOT / f"raw/facts/{gid}.json"   # claim checks from recap.py (social/claims.py)
        for f_ in (json.loads(ff.read_text()).get("claim_fails", []) if ff.exists() else []):
            checks[f_] = False
        bad = [k for k, ok in checks.items() if not ok]
        cap.update(png=png.name, built_at=dt.datetime.now(dt.timezone.utc).isoformat(), status="held: " + ", ".join(bad) if bad else "auto")
        (GFX / day).mkdir(parents=True, exist_ok=True)
        sys.path.insert(0, str(REPO))
        from visual.phone import recap_cards
        cap["cards"] = recap_cards.publish(ROOT / f"raw/cards/{gid}.json", GFX / day, gid)   # these post; the full page is still saved
        (GFX / day / f"{gid}.json").write_text(json.dumps(cap, indent=1, ensure_ascii=False) + "\n")
        if bad:
            print(f"{gid}: HELD, failed checks: {', '.join(bad)}"); continue
        ready.append(f"{gid} {day}")
    print("ready:", *ready, sep="\n  ") if ready else print("nothing ready")


def held(today=None):
    """Recaps from today or yesterday (ET) that our own checks are still holding: ["<id> <day> <why>"]."""
    today = today or dt.datetime.now(ET).date()
    out = []
    for d in (today - dt.timedelta(days=1), today):
        for f in sorted((GFX / str(d)).glob("*.json")):
            c = json.loads(f.read_text())
            if str(c.get("status", "")).startswith("held"):
                out.append(f"{f.stem} {d} {c.get('detail') or c['status']}")
    return out


def next_post():
    """Oldest checked recap not yet posted, Game of the Night first within a day. One per run."""
    sys.path.insert(0, str(REPO / "social"))
    from fresh import finished, pick
    import held
    due = []
    for c in sorted(GFX.glob("20*/*.json")):
        try:
            cap = json.loads(c.read_text())
        except json.JSONDecodeError:
            continue
        mk = REPO / f"graphics/posted/nba-{c.stem}.json"
        try:
            done = json.loads(mk.read_text()) if mk.exists() else {}
        except json.JSONDecodeError:
            done = {}
        if cap.get("status") != "auto" or finished(done, c.parent.name):
            continue   # a recap missing one platform stays due (X only while it's current): post.py fills the missing one
        if dt.date.fromisoformat(c.parent.name) < dt.date.today() - dt.timedelta(days=2):
            continue
        if held.redraw_pending(f"nba-{c.stem}", cap): continue   # being drawn again
        if held.blocked(f"nba-{c.stem}", held.shown(cap, c.parent)):   # held for its graphic: let the next game go
            continue
        due.append((bool(done), c.parent.name, not cap.get("gotn"), c.stem))  # never-posted first
    print("{3} {1}".format(*pick(due)) if due else "")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "candidates": candidates()
    elif cmd == "ingest": ingest(args)
    elif cmd == "publish": publish(args)
    elif cmd == "next-post": next_post()
    elif cmd == "held": print("\n".join(held()))
    elif cmd == "caption": print(caption(args[0])["text"])
