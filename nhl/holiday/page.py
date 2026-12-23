"""Private reading copy of the article: the tree, then each division's paragraphs. python3 nhl/holiday/page.py 2026-12-22 -> out/holiday/page/"""
import base64, html, pathlib, shutil, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import facts, logo_ink, paragraphs as PG, wishes as WI   # noqa: E402

INTRO = ["Merry Christmas! The NHL is off until Saturday, which makes this a good time to look under the hood of all 32 teams. Each one gets something to celebrate and one wish, by division, in the order of the standings.",
         "Two ideas come up a lot. My expected goals model looks at every shot and asks how often an average NHL shooter would score from there, given the angle, the distance and what happened just before it. Add those up and you know what a team's chances were worth, which tells you more about where it's headed than the goals alone. Turn it around and you can grade goalies the same way, by how many goals they've saved compared with an average goalie facing the same shots. Stats are through December 22."]
CSS = """:root{color-scheme:light}*{box-sizing:border-box;min-width:0}body{margin:0;background:#fff;color:#1A1612;font:18px/1.6 Inter,system-ui,sans-serif}
main{max-width:660px;margin:0 auto;padding:28px 20px 64px}h1{font-size:clamp(32px,8vw,46px);line-height:1.08;letter-spacing:-.025em;margin:0 0 12px}
main>img{width:100%;height:auto;display:block;border-radius:6px;margin:22px 0}h2{font-size:27px;line-height:1.15;margin:52px 0 8px;padding:10px 16px;background:#1E5B3E;color:#fff;border-radius:6px}
h3{display:flex;align-items:center;gap:12px;font-size:21px;line-height:1.2;margin:32px 0 6px}h3 img{width:46px;height:38px;object-fit:contain;flex:none}h3 small{font-size:16px;font-weight:500;color:#5b534a;white-space:nowrap}p{margin:0 0 14px}"""


def build(day):
    F, R = PG.load(day); WI.wishes(F, strict=False)
    out = facts.ROOT / "out/holiday/page"; shutil.rmtree(out, ignore_errors=True); out.mkdir(parents=True)
    shutil.copy(facts.ROOT / f"out/holiday/nhl_wishes_{day}_1.png", out / "tree.png")
    b, d = [], None
    for k, t in F.items():
        logo = base64.b64encode((facts.ROOT / f"assets/logos_tight/nhl/{k}.svg").read_bytes()).decode()
        if t["division"] != d: d = t["division"]; b.append(f"<h2>{d} Division</h2>")
        b.append(f'<h3 style="color:{logo_ink.PAL["nhl"][k][0]}"><img src="data:image/svg+xml;base64,{logo}" alt=""><span>{PG.FULL[k]} <small>{t["record"]}</small></span></h3>\n<p>{html.escape(PG.fill(PG.T[k], t, R[k]), quote=False)}</p>')
    (out / "index.html").write_text(
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>32 Christmas wishes for the NHL</title>'
        '<meta name="claude:search" content="A hockey article with a detailed paragraph on each of the 32 NHL teams: what to celebrate at Christmas and one wish. Grouped by division, with team logos and a graphic of four Christmas trees ranked 1 to 8.">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;700;800&display=swap">'
        f'<style>{CSS}</style></head><body><main><h1>32 Christmas wishes for the NHL</h1>' + "".join(f"<p>{x}</p>" for x in INTRO) + '<img src="tree.png" alt="Four Christmas trees in the snow, one per NHL division, with team logos as ornaments ranked from first at the top to eighth">\n' + "\n".join(b) + "\n</main></body></html>\n")
    return out


if __name__ == "__main__": print(build(sys.argv[1]))
