"""Pull what a claim audit needs: ESPN's game summary for every recap we posted, and our own posts as they stand on Bluesky.

    python scripts/claim_audit_pull.py OUT      (runs in GitHub Actions: .github/workflows/claim-audit.yml; free, posts nothing)
"""
import glob, gzip, json, pathlib, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "social"))
import league_check as LC  # noqa: E402

KEEP = ("header", "boxscore", "plays", "scoringPlays", "drives", "leaders", "injuries", "rosters", "shootout", "gameInfo")
BSKY = "https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor=fineprintsports.bsky.social&limit=100"


def get(url):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30) as r: return json.load(r)
        except Exception as e:  # noqa: BLE001
            print(url[:120], e); time.sleep(3 * (i + 1))


def games():
    """(sport, our id, day, away, home) of every recap with a record of going out."""
    for f in sorted(glob.glob(str(ROOT / "graphics/posted/nba-4*.json"))):
        yield "nba", pathlib.Path(f).stem[4:], None, None, None
    for f in sorted(glob.glob(str(ROOT / "graphics/posted/nhl-game-*.json"))):
        g = pathlib.Path(f).stem[9:]; c = glob.glob(str(ROOT / f"graphics/nhl/recaps/*/{g}.json"))
        if c: yield "nhl", g, pathlib.Path(c[0]).parent.name, None, json.loads(pathlib.Path(c[0]).read_text())["facts"]["home"]
    for f in sorted(glob.glob(str(ROOT / "graphics/posted/nfl-2026_*.json"))):
        g = pathlib.Path(f).stem[4:]; c = glob.glob(str(ROOT / f"graphics/nfl/20*/{g}.json"))
        if c and "preview" not in g: yield "nfl", g, pathlib.Path(c[0]).parent.name, *g.split("_")[2:4]


def main(out):
    out = pathlib.Path(out); (out / "espn").mkdir(parents=True, exist_ok=True); index, boards = {}, {}
    for sport, gid, day, away, home in games():
        eid = gid
        if sport != "nba":
            b = boards.setdefault((sport, day), LC.board(sport, day))
            want = (lambda g: LC.key(home) in g["names"][g["home"]]) if sport == "nhl" else (lambda g: g["home"] == LC.code("nfl", home))
            eid = next((g["id"] for g in b if want(g)), None)
            if not eid: print("no ESPN game for", gid, day, home, [g["names"][g["home"]] for g in b][:20]); continue
        d = get(f"https://site.api.espn.com/apis/site/v2/sports/{LC.PATHS[sport]}/summary?event={eid}")
        if not d: continue
        (out / "espn" / f"{sport}-{gid}.json.gz").write_bytes(gzip.compress(json.dumps({k: d[k] for k in KEEP if k in d}).encode()))
        index[f"{sport}-{gid}"] = eid; time.sleep(.15)
    posts, cur = [], None
    for _ in range(40):
        r = get(BSKY + (f"&cursor={urllib.parse.quote(cur)}" if cur else ""))
        if not r: break
        posts += [p["post"] for p in r["feed"]]; cur = r.get("cursor")
        if not cur: break
    (out / "bluesky.json").write_text(json.dumps([{"uri": p["uri"], "at": p["record"].get("createdAt"), "text": p["record"].get("text"), "embed": p["record"].get("embed"),
                                                  "reply": bool(p["record"].get("reply"))} for p in posts], ensure_ascii=False))
    (out / "index.json").write_text(json.dumps(index)); print(len(index), "games,", len(posts), "posts")


if __name__ == "__main__":
    main(sys.argv[1])
