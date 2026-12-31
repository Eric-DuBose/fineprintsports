"""Single-game NHL previews for every game on a slate (prototype; posts nothing).

    OMP_NUM_THREADS=1 python3 nhl/game/preview_slate.py 2026-12-10 [--games BOS@TBL,VGK@OTT] [--write] [--render]

Steps, per game in configs/tonight_<date>.py (time, TV and standings stakes come from the NHL desk's config):
  1. facts   nhl/game/preview.py -> out/preview/<date>_<A>_at_<H>/facts.json (shared data computed once)
  2. copy    --write: nhl/game/write_preview.py (Claude, ANTHROPIC_API_KEY) -> copy.json, unless one is already there
             (hand edits and Storyteller drafts win)
  3. render  --render: visual/phone/nhl_preview.py -> full_1.png + phone_N.png, then ig/slide_N.jpg: the Instagram
             carousel (1080x1350 JPEG, all 4:5), cards in the copy's order and the full image last.
"""
import argparse, ast, json, pathlib, subprocess, sys
from datetime import date as Date, timedelta

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))


def slate(day):
    """[(away, home, time, tv, stakes lines)] from the day's tonight config, read without running it."""
    src = (ROOT / f"configs/tonight_{day}.py").read_text()
    for node in ast.parse(src).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "GAMES":
            games = ast.literal_eval(node.value)
            break
    else:
        raise SystemExit(f"no GAMES in configs/tonight_{day}.py")
    out = []
    for g in games:
        ifs = g[5] if isinstance(g[5], list) else [g[5]]
        out.append(dict(away=g[0], home=g[1], time=g[2], tv=g[3], stakes=[s for s in ifs + [g[6], g[7]] if s]))
    return out


def ig(folder, order_n):
    """Instagram carousel: phone cards then the full image, all 1080x1350 JPEG."""
    from PIL import Image
    d = folder / "ig"; d.mkdir(exist_ok=True)
    srcs = [folder / f"phone_{i}.png" for i in range(1, order_n + 1)] + [folder / "full_1.png"]
    for i, s in enumerate(srcs, 1):
        Image.open(s).convert("RGB").resize((1080, 1350), Image.LANCZOS).save(d / f"slide_{i}.jpg", quality=90)
    return d


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("date"); ap.add_argument("--games"); ap.add_argument("--standings")
    ap.add_argument("--write", action="store_true"); ap.add_argument("--render", action="store_true")
    a = ap.parse_args(argv)
    import preview
    prev = (Date.fromisoformat(a.date) - timedelta(days=1)).isoformat()
    standings = a.standings or f"data/standings_{prev}.csv"
    games = slate(a.date)
    if a.games:
        want = set(a.games.split(","))
        games = [g for g in games if f"{g['away']}@{g['home']}" in want]
    for g in games:
        folder = ROOT / "out" / "preview" / f"{a.date}_{g['away']}_at_{g['home']}"
        folder.mkdir(parents=True, exist_ok=True)
        F = preview.build(g["away"], g["home"], a.date, standings)
        F["listing"] = dict(time=g["time"], tv=g["tv"], stakes=g["stakes"])   # from the NHL desk's config, for the writer
        (folder / "facts.json").write_text(json.dumps(F, indent=1, default=str))
        print("facts", folder.name, f"{F['home']} {100 * F['sim']['model_home_win']:.1f}%, final {F['sim'].get('pick_final', F['sim']['most_common'])}")
        if a.write and not (folder / "copy.json").exists():
            subprocess.run([sys.executable, str(HERE / "write_preview.py"), str(folder / "facts.json")], check=False)
        if a.render and (folder / "copy.json").exists():
            r = subprocess.run([sys.executable, "-m", "visual.phone.nhl_preview", str(folder / "facts.json"),
                                "--copy", str(folder / "copy.json")], cwd=ROOT)
            if r.returncode:
                print("RENDER FAILED", folder.name); continue
            n = len(json.loads((folder / "copy.json").read_text()).get("order", [1] * 5))
            print("instagram", ig(folder, n))


if __name__ == "__main__":
    main()
