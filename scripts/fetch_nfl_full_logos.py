"""One-off: download full (uncropped, transparent) NFL team logos into assets/logos/nfl_full/.

The nflverse squared logos in assets/logos/nfl/ are zoomed crops, so the artwork is cut off at the edges.
Run from GitHub Actions (the sandbox cannot reach this host). Nothing reads nfl_full/ until a graphic opts in."""
import pathlib, sys, urllib.request
ROOT = pathlib.Path(__file__).resolve().parent.parent / "assets/logos/nfl_full"
TEAMS = "ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LA LAR LAC LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS".split()
ESPN = {"LA": "lar", "LAR": "lar", "WAS": "wsh"}   # ESPN's abbreviations where they differ from nflverse
ROOT.mkdir(parents=True, exist_ok=True)
bad = []
for t in TEAMS:
    url = f"https://a.espncdn.com/i/teamlogos/nfl/500/{ESPN.get(t, t.lower())}.png"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        data = urllib.request.urlopen(req, timeout=30).read()
        if data[:8] != b"\x89PNG\r\n\x1a\n" or len(data) < 2000: raise ValueError("not a PNG")
        (ROOT / f"{t}.png").write_bytes(data)
    except Exception as e:
        bad.append(f"{t}: {e}")
print("\n".join(bad) or "all downloaded")
sys.exit(1 if bad else 0)
