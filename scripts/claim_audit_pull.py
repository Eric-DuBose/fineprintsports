"""Pull what a claim audit needs: ESPN's game summary for every recap we posted, and our own posts as they stand on Bluesky.

    python scripts/claim_audit_pull.py OUT      (runs in GitHub Actions: .github/workflows/claim-audit.yml; free, posts nothing)
"""
import csv, glob, gzip, json, pathlib, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "social"))
import league_check as LC  # noqa: E402
import game_truth as T  # noqa: E402

BSKY = "https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor=fineprintsports.bsky.social&limit=100"


def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r: return json.load(r)
        except Exception as e:  # noqa: BLE001
            print(url[:120], e); time.sleep(3 * (i + 1))


def games():
    """(sport, our id, day, away, home) of every recap with a record of going out."""
    sched = {r["game_id"]: r["home"] for f in glob.glob(str(ROOT / "nhl/game/data/games_*.csv")) for r in csv.DictReader(open(f))}
    for f in sorted(glob.glob(str(ROOT / "graphics/posted/nba-4*.json"))):
        yield "nba", pathlib.Path(f).stem[4:], None, None, None
    for f in sorted(glob.glob(str(ROOT / "graphics/posted/nhl-game-*.json"))):
        g = pathlib.Path(f).stem[9:]; c = glob.glob(str(ROOT / f"graphics/nhl/recaps/*/{g}.json"))
        if c and g in sched: yield "nhl", g, pathlib.Path(c[0]).parent.name, None, sched[g]
    for f in sorted(glob.glob(str(ROOT / "graphics/posted/nfl-2026_*.json"))):
        g = pathlib.Path(f).stem[4:]; c = glob.glob(str(ROOT / f"graphics/nfl/20*/{g}.json"))
        if c and len(g.split("_")) == 4: yield "nfl", g, pathlib.Path(c[0]).parent.name, *g.split("_")[2:4]


def live_images(out):
    """The first image of each flagged post, as Bluesky serves it now, shrunk, so an error is confirmed on the post and not on our copy."""
    import io
    from PIL import Image
    want = json.loads((ROOT / "scripts/claim_audit_images.json").read_text()); (out / "live").mkdir(exist_ok=True)
    posts = {p["uri"].split("/")[-1]: p for p in json.loads((out / "bluesky.json").read_text())}
    for k in want:
        d = json.loads((ROOT / f"graphics/posted/{k.replace('nhl-', 'nhl-game-')}.json").read_text()); p = posts.get(str(d.get("bluesky")).split("/")[-1])
        if not p: print(k, "not live"); continue
        e = p["embed"]; e = e.get("media", e); cid = e["images"][0]["image"]["ref"]["$link"]; did = p["uri"].split("/")[2]
        for i in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"https://cdn.bsky.app/img/feed_fullsize/plain/{did}/{cid}@jpeg", headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r:
                    im = Image.open(io.BytesIO(r.read())).convert("RGB")
                break
            except Exception as x: print(k, x); im = None; time.sleep(3)  # noqa: BLE001
        if im: im.thumbnail((1100, 2000)); im.save(out / "live" / f"{k}.jpg", quality=55)


def rails(out):
    """The NHL's own team counts for every recap we posted (power plays, shots), to compare with ESPN's and with what we printed."""
    r = {}
    for f in sorted(glob.glob(str(ROOT / "graphics/posted/nhl-game-*.json"))):
        g = pathlib.Path(f).stem[9:]; d = get(f"https://api-web.nhle.com/v1/gamecenter/{g}/right-rail"); r[g] = (d or {}).get("teamGameStats"); time.sleep(.1)
    (out / "rails.json").write_text(json.dumps(r)); print(len(r), "right rails")


def main(out):
    if sys.argv[2:] == ["rails"]: return rails(pathlib.Path(out))
    if sys.argv[2:] == ["images"]: return live_images(pathlib.Path(out))
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); index, boards, truth = {}, {}, {}
    for sport, gid, day, away, home in games():
        eid = gid
        if sport != "nba":
            b = boards.setdefault((sport, day), LC.board(sport, day))
            want = lambda g: g["home"] == LC.code(sport, home)
            eid = next((g["id"] for g in b if want(g)), None)
            if not eid: print("no ESPN game for", gid, day, home, [g["names"][g["home"]] for g in b][:20]); continue
        d = get(f"https://site.api.espn.com/apis/site/v2/sports/{LC.PATHS[sport]}/summary?event={eid}")
        if not d: continue
        try: truth[f"{sport}-{gid}"] = T.normalize(sport, d)
        except Exception as e: print("could not read", sport, gid, type(e).__name__, e)  # noqa: BLE001
        index[f"{sport}-{gid}"] = eid; time.sleep(.15)
    posts, cur = [], None
    for _ in range(40):
        r = get(BSKY + (f"&cursor={urllib.parse.quote(cur)}" if cur else ""))
        if not r: break
        posts += [p["post"] for p in r["feed"]]; cur = r.get("cursor")
        if not cur: break
    for sp in ("nhl", "nba", "nfl"):   # facts only, none of ESPN's sentences
        (out / f"{sp}.json.gz").write_bytes(gzip.compress(json.dumps({k: v for k, v in truth.items() if k.startswith(sp)}, separators=(",", ":")).encode(), mtime=0))
    (out / "bluesky.json").write_text(json.dumps([{"uri": p["uri"], "at": p["record"].get("createdAt"), "text": p["record"].get("text"), "embed": p["record"].get("embed"),
                                                  "reply": bool(p["record"].get("reply"))} for p in posts], ensure_ascii=False))
    x = {}   # X's public embed page for each recap: the words as they stand, or 404 when it's gone. Free, no sign-in.
    for f in sorted(glob.glob(str(ROOT / "graphics/posted/n*.json"))):
        d = json.loads(pathlib.Path(f).read_text()); u = d.get("x") if isinstance(d, dict) else None
        if not str(u).startswith("https://x.com/") or "preview" in f: continue
        try:
            with urllib.request.urlopen("https://publish.twitter.com/oembed?omit_script=1&dnt=1&url=" + urllib.parse.quote(u.replace("/i/status/", "/FinePrintSports/status/")), timeout=20) as r:
                x[pathlib.Path(f).stem] = {"url": u, "html": json.load(r)["html"]}
        except urllib.error.HTTPError as e: x[pathlib.Path(f).stem] = {"url": u, "gone": e.code}
        except Exception as e: x[pathlib.Path(f).stem] = {"url": u, "error": str(e)[:100]}  # noqa: BLE001
        time.sleep(.2)
    (out / "x.json").write_text(json.dumps(x, ensure_ascii=False)); print(len(x), "X posts read")
    (out / "index.json").write_text(json.dumps(index)); print(len(index), "games,", len(posts), "posts")


if __name__ == "__main__":
    main(sys.argv[1])
