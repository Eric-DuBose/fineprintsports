"""Phone-first NHL mockups for Eric's two-week evaluation (Dec 18 2026). Posts nothing, changes nothing live.

    OMP_NUM_THREADS=1 python3 -m visual.mock.phone_first_nhl --date 2026-12-18 --out out/mock/after

Renders the "after" version of each NHL post type from the same data the live posts used:
  standings  visual.phone.nhl_standings (3 cards)
  tonight    visual.phone.nhl_tonight (3 cards)
  preview    visual.phone.nhl_preview_xg inventory for the Game of the Night; the post uses 2 cards (pick + one story)
  recap      visual.phone.nhl_recap (2 cards) ahead of the full recap
Two mockup-only changes, both proposals for Eric:
  - the card footer points to the website for the deep dive instead of repeating our handles
  - the team-colour clash check is stricter (min_dist 45, live code uses 20), so near-matches such as
    Carolina red and Colorado burgundy switch one team to its alternate colour
"""
import argparse, json, pathlib, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nhl" / "game"))
import build   # noqa: E402
from visual import cards   # noqa: E402

FOOTER = "The full breakdown lives at fineprintsports.com"
_shell, _inks = cards.shell, build.team_inks


def shell(sport, body, eyebrow="", footer_left=None, source="", size=cards.CARD, css=""):
    return _shell(sport, body, eyebrow=eyebrow, footer_left=footer_left or FOOTER, source=source, size=size, css=css)


cards.shell = shell
build.team_inks = lambda a, h, min_dist=45: _inks(a, h, min_dist=max(min_dist, 45))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--preview", help="preview folder with facts.json + copy.json (Game of the Night)")
    ap.add_argument("--preview-copy", help="json of copy keys to override for the after card")
    ap.add_argument("--recap", help="recap facts json"); ap.add_argument("--recap-date", default="")
    a = ap.parse_args(argv)
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    import datetime as dt
    through = (dt.date.fromisoformat(a.date) - dt.timedelta(days=1)).isoformat()
    from visual.phone import nhl_standings, nhl_tonight, nhl_recap, nhl_preview_xg
    nhl_standings.main([str(ROOT / f"data/standings_{through}.csv"), "--through", through, "--out", str(out / "standings")])
    nhl_tonight.main([str(ROOT / f"configs/tonight_{a.date}.py"), "--out", str(out / "tonight")])
    if a.recap:
        nhl_recap.main([a.recap, "--out", str(out / "recap"), "--date", a.recap_date, "--footer", FOOTER])
    if a.preview:
        src = pathlib.Path(a.preview); dst = out / "preview"
        dst.mkdir(exist_ok=True)
        shutil.copy(src / "facts.json", dst / "facts.json")
        C = json.loads((src / "copy.json").read_text())
        if a.preview_copy:
            C.update(json.loads(pathlib.Path(a.preview_copy).read_text()))
        (dst / "copy.json").write_text(json.dumps(C, indent=1))
        nhl_preview_xg.main([str(dst), "--inventory"])


if __name__ == "__main__":
    main()
