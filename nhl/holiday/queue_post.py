"""Put the approved Christmas wishes in line for Dec 25 (Eric, Dec 23 2026: Trees, then Atlantic, Metropolitan, Central, Pacific).

    python3 nhl/holiday/queue_post.py 2026-12-22 2026-12-25      # data day, posting day -> graphics/nhl/special/<posting day>.json + PNGs

social/post.py sends it in the standings slot (10:15 AM ET, catch-up 11:15) and leaves that day's standings graphic out.
"""
import json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
NOTE = """Merry Christmas from The Fine Print

Every NHL team gets one thing to celebrate and one wish. Edmonton's wish is 200 points for Connor McDavid, who is on pace for {pace}. What's on your team's list?

#FinePrintSports #NHL #LetsGoOilers"""

if __name__ == "__main__":
    day, post = sys.argv[1:3]; out = ROOT / "graphics/nhl/special"; out.mkdir(parents=True, exist_ok=True)
    rows = [tuple(r.values()) for r in json.load(open(ROOT / f"out/holiday/nhl_wishes_{day}.json"))]
    divs = list(dict.fromkeys(r[2] for r in rows)); png = []
    for i, n in enumerate(["trees", *(d.lower() for d in divs)]):
        png.append(f"{post}_{i + 1}_{n}.png"); shutil.copyfile(ROOT / f"out/holiday/nhl_wishes_{day}_{i + 1}.png", out / png[-1])
    order = lambda d: ", ".join(r[1] for r in rows if r[2] == d)
    alt = "32 Christmas wishes, one for every NHL team. Four Christmas trees in the snow, one per division, with team logos as ornaments from first place at the top to eighth. " + " ".join(f"{d}: {order(d)}." for d in divs)
    alts = [f"{d} Division wishes. " + " ".join(f"{r[1]} ({r[3]}): {r[4].rstrip('.')}. Wish: {r[5].rstrip('.')}." for r in rows if r[2] == d) for d in divs]
    edm = next(r for r in rows if r[0] == "EDM"); pace = edm[5].rsplit(" ", 1)[1]
    json.dump(dict(what="NHL Christmas wishes", approved="Eric, Dec 23 2026: all five cards, trees first, then the four divisions", png=png[0], alt=alt, text=NOTE.format(pace=pace),
                   headline="Merry Christmas from The Fine Print", plain="Every NHL team gets one thing to celebrate and one wish.",
                   facts=dict(post="A Christmas Day greeting. The first image shows the teams in division standings order; the wishes are on four more cards in a reply right below.",
                              games="There are no NHL games on Dec 23, 24 or 25.", stats_through=day, season_games=84,
                              lines={r[1]: dict(record=r[3], celebrate=r[4], wish=r[5]) for r in rows}),
                   reply_text="The full list, by division in standings order.", reply=[[p, a] for p, a in zip(png[1:], alts)]),
              open(out / f"{post}.json", "w"), indent=1, ensure_ascii=False)
    print(out / f"{post}.json", [len(a) for a in [alt, *alts]])
