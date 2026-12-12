"""One-off: download official NHL and NBA team logos into assets/logos/. Run from GitHub Actions (the sandbox cannot reach these hosts)."""
import pathlib, urllib.request, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent / "assets/logos"
NHL = "ANA BOS BUF CAR CBJ CGY CHI COL DAL DET EDM FLA LAK MIN MTL NJD NSH NYI NYR OTT PHI PIT SEA SJS STL TBL TOR UTA VAN VGK WPG WSH".split()
NBA = {"ATL": 1610612737, "BOS": 1610612738, "BKN": 1610612751, "CHA": 1610612766, "CHI": 1610612741, "CLE": 1610612739,
       "DAL": 1610612742, "DEN": 1610612743, "DET": 1610612765, "GSW": 1610612744, "HOU": 1610612745, "IND": 1610612754,
       "LAC": 1610612746, "LAL": 1610612747, "MEM": 1610612763, "MIA": 1610612748, "MIL": 1610612749, "MIN": 1610612750,
       "NOP": 1610612740, "NYK": 1610612752, "OKC": 1610612760, "ORL": 1610612753, "PHI": 1610612755, "PHX": 1610612756,
       "POR": 1610612757, "SAC": 1610612758, "SAS": 1610612759, "TOR": 1610612761, "UTA": 1610612762, "WAS": 1610612764}
def get(url, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    dest.write_bytes(urllib.request.urlopen(req, timeout=30).read())
bad = []
for t in NHL:
    try: get(f"https://assets.nhle.com/logos/nhl/svg/{t}_light.svg", ROOT / "nhl" / f"{t}.svg")
    except Exception as e: bad.append(f"nhl {t}: {e}")
for t, i in NBA.items():
    try: get(f"https://cdn.nba.com/logos/nba/{i}/global/L/logo.svg", ROOT / "nba" / f"{t}.svg")
    except Exception as e: bad.append(f"nba {t}: {e}")
print("\n".join(bad) or "all downloaded")
sys.exit(1 if bad else 0)
