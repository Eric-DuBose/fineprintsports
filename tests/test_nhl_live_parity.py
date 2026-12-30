"""The live game pages score shots in the browser (site/public/app/nhl-live-model.js). Every shot must get Python's number.

pytest fits the house model on the games in nhl/game/data/live, exports it the way the site build does, and runs every saved play-by-play
in nhl/game/data/target through both. `python3 tests/test_nhl_live_parity.py` rewrites the small fixture site/tests/live.test.mjs reads."""
import copy, glob, json, pathlib, random, shutil, subprocess, sys
import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "nhl/game"), str(ROOT / "site/scripts/export")]
import fetch_pbp, nhl_live, xg  # noqa: E402

FIXTURE = ROOT / "site/tests/fixtures/nhl-live.json"
SCORE = """
import fs from "node:fs"; import { events, load, scored } from "%s";
const [model, games] = process.argv.slice(1).map((f) => JSON.parse(fs.readFileSync(f))), M = load(model);
fs.writeSync(1, JSON.stringify(games.map((g) => scored(events(g), M).map((s) => [s.idx, s.xg]))));
""" % (ROOT / "site/public/app/nhl-live-model.js").as_uri()


def python_side(pbp, m):
    e = pd.DataFrame(list(fetch_pbp.rows(pbp["id"], xg.season_of(pbp["id"]), pbp)), columns=fetch_pbp.COLS)
    for c in ("x", "y", "team_id", "p1", "p2", "goalie_id"): e[c] = pd.to_numeric(e[c], errors="coerce")
    e["home_def_side"] = e.home_def_side.where(e.home_def_side != "")
    q = xg.features(e)
    return [[int(i), float(v)] for i, v in zip(q.idx, xg.predict(m, q))]


def spoiled(games):
    """Copies with what a live feed can leave out: the side each team defends, half a location, strength, the shooter, the shot type."""
    rnd = random.Random(5)
    for g in rnd.sample(games, 25):
        g = copy.deepcopy(g)
        for p in g["plays"]:
            d = p.get("details") or {}
            p.pop("homeTeamDefendingSide", None)
            for key, holder in (("yCoord", d), ("situationCode", p), ("shootingPlayerId", d), ("shotType", d), ("zoneCode", d), ("xCoord", d)):
                if rnd.random() < 0.05: holder.pop(key, None)
        yield g


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_every_shot_matches_python(tmp_path):
    m = xg.fit(xg.features(pd.concat([pd.read_csv(f, low_memory=False) for f in sorted((xg.DATA / "live").glob("*.csv.gz"))])))
    games = [json.loads(pathlib.Path(f).read_text()) for f in sorted(glob.glob(str(xg.DATA / "target/*_pbp.json")))]
    assert len(games) >= 100
    games += list(spoiled(games))
    want = [python_side(g, m) for g in games]
    (tmp_path / "model.json").write_text(json.dumps(nhl_live.model_json(m))); (tmp_path / "games.json").write_text(json.dumps(games))
    out = subprocess.run(["node", "--input-type=module", "-e", SCORE, tmp_path / "model.json", tmp_path / "games.json"], capture_output=True, text=True, check=True).stdout
    got = json.loads(out)
    assert [[i for i, _ in g] for g in got] == [[i for i, _ in g] for g in want]      # the same shots
    off = [(games[k]["id"], a[0], a[1], b[1]) for k, (g, w) in enumerate(zip(got, want)) for a, b in zip(g, w) if not abs(a[1] - b[1]) < 1e-6]
    assert not off, f"{len(off)} shots differ, first {off[:3]}"


def write_fixture(game=2026020588):
    from sklearn.ensemble import HistGradientBoostingClassifier
    q = xg.features(pd.concat([pd.read_csv(f, low_memory=False) for f in sorted((xg.DATA / "live").glob("*.csv.gz"))]))
    m = HistGradientBoostingClassifier(max_iter=20, max_leaf_nodes=15, min_samples_leaf=120, random_state=7).fit(q[xg.FEATS].astype(float), q.goal)
    file = nhl_live.model_json(m)
    rows = pd.read_csv(xg.DATA / f"live/{game}.csv.gz", low_memory=False, dtype=object)
    shots = q[q.game_id == game]
    used = {str(int(p)) for p in rows.p1.dropna().astype(float)}
    file["hands"] = {h: [p for p in ids if str(p) in used] for h, ids in file["hands"].items()}
    FIXTURE.parent.mkdir(exist_ok=True)
    FIXTURE.write_text(json.dumps(dict(note="One game of our stored rows and a 20-tree stand-in for the model, for the parity test. Made by tests/test_nhl_live_parity.py.",
                                       model=file, cols=list(rows.columns), rows=rows.where(rows.notna(), None).values.tolist(),
                                       want=[[int(i), float(v)] for i, v in zip(shots.idx, xg.predict(m, shots))]), separators=(",", ":")) + "\n")
    print(FIXTURE, FIXTURE.stat().st_size)


if __name__ == "__main__":
    write_fixture()
