"""NHL preview roundup: the games that don't get their own thread, in one post of up to 4 phone cards (Eric, Dec 12).

    python3 -m visual.phone.nhl_roundup FOLDER      FOLDER holds one facts json per game (+ games.json with start times)

Each card holds ceil(games / 4) games (at most 3): matchup with logos and start time, our pick and its win chance
in the winner's color (plain text, same size as the rest), the projected final score, and one fact: the stat where the
two teams sit furthest apart in the league ranks. Writes FOLDER/cards/roundup_N.png.
"""
import json, math, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "nhl" / "game"))
from visual.cards import shell, render   # noqa: E402
from visual.phone.nhl_preview import P, ordinal, esc   # noqa: E402
from visual.phone.nhl_preview_xg import logo   # noqa: E402

FACT = {"hq5": "high-quality shot share", "xg5": "5-on-5 expected goals share", "ff5": "5-on-5 shot share",
        "pp": "power play", "pk": "penalty kill", "gsax": "goals saved above expected", "gf": "goals per game",
        "ga": "goals allowed per game"}

CSS = """
.gm{border-top:2px solid #1A1612;padding:14px 0 12px}
.gm:last-child{border-bottom:2px solid #1A1612}
.mu{display:flex;align-items:center;gap:8px;font:800 24px/1.15 Inter}
.mu .t{margin-left:auto;font:700 18px Inter;color:#4A4239;white-space:nowrap}
.ln{font:600 20px/1.3 Inter;margin-top:6px}
.ln b{font-weight:800}
.fx{font:500 18px/1.3 Inter;color:#4A4239;margin-top:6px}
.n3 .mu{font-size:21px}.n3 .ln{font-size:18px;margin-top:4px}.n3 .fx{font-size:16px;margin-top:4px}.n3.gm{padding:10px 0 9px}
"""


def fact(p):
    best = None
    for k, lbl in FACT.items():
        ra, rh = p.T[p.a]["metrics"][k]["rank"], p.T[p.h]["metrics"][k]["rank"]
        if best is None or abs(ra - rh) > best[0]:
            best = (abs(ra - rh), k, lbl, ra, rh)
    _, k, lbl, ra, rh = best
    hi, lo = (p.a, p.h) if ra < rh else (p.h, p.a)
    r = {p.a: ra, p.h: rh}
    return f'{p.col(hi, p.nm(hi))} ranks {ordinal(r[hi])} in {lbl}. {p.col(lo, p.nm(lo))} ranks {ordinal(r[lo])}.'


def block(F, when, cls):
    p = P(F, {})
    if round(p.wp) == 50:   # a coin flip: no winner to name, so the projected score is most common score near the projected total
        p.final = tuple(map(int, p.S.get("pick_final_any", p.S["most_common"]).split("-")))
        pick = "<b>even, 50-50</b>"
    else:
        pick = p.col(p.w, f"<b>{p.nm(p.w)} {round(p.wp)}%</b>")
    return (f'<div class="gm {cls}"><div class="mu">{logo(p.a, 30)}{p.col(p.a, p.nm(p.a))}<span style="font-weight:600">at</span>'
            f'{logo(p.h, 30)}{p.col(p.h, p.nm(p.h))}<span class="t">{esc(when)} ET</span></div>'
            f'<div class="ln">Our pick: {pick}</div>'
            f'<div class="ln">Projected final score: {p.final_line()}</div>'
            f'<div class="fx">{fact(p)}</div></div>')


def cards(games, day_label):
    """games: [(facts, 'h:mm PM')], already in start order. Returns HTML pages, at most 4."""
    per = min(3, max(1, math.ceil(len(games) / 4)))
    chunks = [games[i:i + per] for i in range(0, len(games), per)][:4]
    pages = []
    for i, ch in enumerate(chunks, 1):
        cls = "n3" if per == 3 else ""
        body = (f'<h1>The rest of tonight</h1><div class="deck">Our pick for every game without its own preview '
                f'({i} of {len(chunks)})</div><div style="margin-top:14px">{"".join(block(F, w, cls) for F, w in ch)}</div>')
        pages.append(shell("hockey", body, eyebrow=f"NHL preview · {esc(day_label)}", css=CSS,
                           source="Win chance and score: 10,000 simulated games · ranks of 32 · Data: NHL"))
    return pages


def main():
    folder = pathlib.Path(sys.argv[1])
    meta = json.loads((folder / "games.json").read_text())
    games = [(json.loads((folder / g["file"]).read_text()), g["when"]) for g in meta["games"]]
    outs = render(cards(games, meta["day"]), folder / "cards" / "roundup")
    print("\n".join(map(str, outs)))


if __name__ == "__main__":
    main()
