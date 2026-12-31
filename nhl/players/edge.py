"""The NHL's own skating and shot tracking for every skater this season, for the rating cards (cards.py --track DIR).

    python3 nhl/players/edge.py OUT_DIR          about five minutes; runs in GitHub Actions, this repo's workspace can't reach the NHL

Three pages a skater: speed, bursts and shot speed; even-strength zone time; even-strength distance per 60 minutes. Writes OUT_DIR/edge.json and prints counts only.
Private until Eric and Rights and Compliance say otherwise: the file is never committed, printed or uploaded in the open. A stat the NHL doesn't give for a player is left out, never filled in.
"""
import json, pathlib, sys
from concurrent.futures import ThreadPoolExecutor
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "nhl/game")]
import fetch_pbp   # noqa: E402

SEASON, API = "20262027", f"{fetch_pbp.API}/edge"; LEAST = .8       # below this share of skaters with a speed, the pull counts as failed


def even(rows): return next((r for r in rows if r.get("strengthCode") == "es"), {}) if isinstance(rows, list) else {}
def imperial(d): v = (d or {}).get("imperial"); return float(v) if v else None      # the NHL sends 0 for "nothing measured"


def read(main, zone, dist):
    """One skater's {games, stats} from the three pages, or None when the first one has nothing. Units as on the card: mph, miles, percent."""
    if not main or not (main.get("player") or {}).get("gamesPlayed"): return None
    sk, sh = main.get("skatingSpeedDetails") or {}, main.get("shotSpeedDetails") or {}; speed = imperial(sk.get("maxSkatingSpeed")); oz = even((zone or {}).get("zoneTimeDetails")).get("offensiveZonePctg")
    s = dict(speed=speed, bursts=None if speed is None or "bursts20To22" not in sk else sk["bursts20To22"] + sk.get("burstsOver22", 0), shot=imperial(sh.get("avgShotSpeed")), oz=100 * oz if oz else None, miles60=imperial(even((dist or {}).get("skatingDistanceDetails")).get("distancePer60")))
    return dict(games=int(main["player"]["gamesPlayed"]), stats={k: round(v, 4) for k, v in s.items() if v is not None})


def pull(pid):
    get = lambda kind: fetch_pbp.get(f"{API}/{kind}/{pid}/{SEASON}/2", tries=3); main = get("skater-comparison"); return pid, read(main, *(get(k) if main else None for k in ("skater-zone-time", "skater-skating-distance-detail")))


def run(out):
    L = pd.read_csv(ROOT / f"nhl/game/data/lineups_{SEASON}.csv.gz"); ids = sorted(int(i) for i in L.player_id[L.pos != "G"].unique())
    with ThreadPoolExecutor(6) as ex: P = {str(i): v for i, v in ex.map(pull, ids) if v}
    n = {k: sum(k in v["stats"] for v in P.values()) for k in ("speed", "bursts", "shot", "oz", "miles60")}; print(f"{len(ids)} skaters asked for, {len(P)} answered; with each number: {n}")
    if n["speed"] < LEAST * len(ids): sys.exit("too little tracking came back")
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); (out / "edge.json").write_text(json.dumps(dict(players=P)))


if __name__ == "__main__": run(sys.argv[1])
