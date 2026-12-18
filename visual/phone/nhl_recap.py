"""NHL recap, phone-first: two lead cards built from the recap's facts file, posted ahead of the full graphic.

    python3 -m visual.phone.nhl_recap graphics/nhl/recaps/2026-12-17/2026020558.json --out out/visual/nhl_recap_2026020558

Card 1 the hero: final score (home team on the bottom), one big number readable at thumbnail size (Deserve to Win
for the winner, or the loser's when the loser had the better of it), and one plain line on why.
Card 2 the goalies: saves, goals saved above expected and percentile of every NHL start this season, one row each.
The full recap stays as the last image in the same post for anyone who wants every detail.
Prototype for the phone-first evaluation (Dec 18): not wired into posting.
"""
import argparse, html, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import build   # noqa: E402
build.PANEL_BG = "#F4EFE6"   # team inks are picked for contrast on the paper background
from visual.cards import shell, render   # noqa: E402

ABBR = {"Anaheim": "ANA", "Boston": "BOS", "Buffalo": "BUF", "Calgary": "CGY", "Carolina": "CAR", "Chicago": "CHI",
        "Colorado": "COL", "Columbus": "CBJ", "Dallas": "DAL", "Detroit": "DET", "Edmonton": "EDM", "Florida": "FLA",
        "Los Angeles": "LAK", "Minnesota": "MIN", "Montreal": "MTL", "Nashville": "NSH", "New Jersey": "NJD",
        "NY Islanders": "NYI", "NY Rangers": "NYR", "Ottawa": "OTT", "Philadelphia": "PHI", "Pittsburgh": "PIT",
        "San Jose": "SJS", "Seattle": "SEA", "St. Louis": "STL", "Tampa Bay": "TBL", "Toronto": "TOR", "Utah": "UTA",
        "Vancouver": "VAN", "Vegas": "VGK", "Washington": "WSH", "Winnipeg": "WPG"}

CSS = """
.k{margin-top:14px}
.sc{margin:6px 0 4px}
.tm{display:flex;justify-content:space-between;align-items:baseline;padding:6px 0;border-bottom:1px solid #1A161226}
.tm .n{font:800 34px/1.05 Inter;letter-spacing:-.02em}
.tm .n small{display:block;font:600 16px Inter;color:#4A4239;letter-spacing:0;margin-top:2px}
.tm .s{font:800 48px/1 Inter}
.hero{margin-top:18px;display:flex;align-items:baseline;gap:14px}
.hero .big{font:800 88px/0.95 Inter;letter-spacing:-.03em}
.hero .lab{font:700 20px/1.25 Inter}
.why{font:500 21px/1.35 Inter;margin-top:12px}
.why b{font-weight:800}
.g{padding:14px 0;border-bottom:1px solid #1A161226}
.g .nm{font:800 28px/1.1 Inter}
.g .nm small{font:600 16px Inter;color:#4A4239;margin-left:6px}
.g .row{display:grid;grid-template-columns:1fr 1fr 1fr;margin-top:8px}
.g .v{font:800 34px/1 Inter}
.g .l{font:600 16px/1.25 Inter;color:#4A4239;margin-top:4px}
"""


def esc(s):
    return html.escape(str(s))


def cards(d, footer):
    f = d["facts"]
    a, h = f["away"], f["home"]
    ca, ch = build.team_inks(ABBR[a], ABBR[h])
    ink = {a: ca, h: ch}
    score = {}
    for part in f["final"].split(", "):
        name, n = part.rsplit(" ", 1)
        score[name] = int(n)
    # final is "Hurricanes 0, Mammoth 1": away first, so nicknames map to cities by position
    names = [p.rsplit(" ", 1)[0] for p in f["final"].split(", ")]
    nick = {a: names[0], h: names[1]}
    rec = f["records_after"]
    line = lambda t: (f'<div class="tm"><span class="n" style="color:{ink[t]}">{esc(nick[t])}<small>{esc(rec[t])}</small></span>'
                      f'<span class="s" style="color:{ink[t]}">{score[nick[t]]}</span></div>')
    w, l = f["winner"], f["loser"]
    dtw = f["deserve_to_win_pct"]
    lead = w if dtw[w] >= dtw[l] else l
    xg, sog = f["xg_all"], f["shots_on_goal"]
    if lead == w:
        why = (f"{esc(l)} outshot {esc(w)} {sog[l]}-{sog[w]}. {esc(w)} had the better chances, "
               f"<b>{xg[w]:.2f}</b> expected goals to <b>{xg[l]:.2f}</b>.") if sog[l] > sog[w] else \
              (f"{esc(w)} had the better chances, <b>{xg[w]:.2f}</b> expected goals to <b>{xg[l]:.2f}</b>.")
    else:
        why = f"{esc(l)} had the better chances, <b>{xg[l]:.2f}</b> expected goals to <b>{xg[w]:.2f}</b>, and still lost."
    pg = f.get("pregame_win_chance_pct") or {}
    pf = max(pg, key=pg.get) if pg else None
    eyebrow = f"NHL FINAL · {esc(d.get('eyebrow_date', ''))}"
    c1 = (f'<div class="k">{"Game of the Night" if f.get("game_of_the_night") else "Last night"}</div>'
          f'<div class="sc">{line(a)}{line(h)}</div>'
          f'<div class="hero"><span class="big" style="color:{ink[lead]}">{dtw[lead]:.1f}%</span>'
          f'<span class="lab">{esc(lead)}\'s chance to win if every shot were replayed with average goaltending</span></div>'
          f'<div class="why">{why}</div>'
          + (f'<div class="why">Our model had {esc(pf)} at <b>{pg[pf]}%</b> before puck drop.</div>' if pg else ""))
    rows = []
    for team, gl in f["goalies"].items():
        city = next(c for c, ab in ABBR.items() if ab == team)
        for g in gl:
            rows.append(f'<div class="g"><div class="nm" style="color:{ink[city]}">{esc(g["name"])}<small>{esc(city)}</small></div>'
                        f'<div class="row"><div><div class="v">{g["saves"]} of {g["shots"]}</div><div class="l">saves</div></div>'
                        f'<div><div class="v">{g["gsax"]:+.1f}</div><div class="l">goals saved above expected</div></div>'
                        f'<div><div class="v">{g["pctile_vs_nhl_starts"]}th</div><div class="l">percentile of NHL starts this season</div></div></div></div>')
    total = sum(g["gsax"] for gl in f["goalies"].values() for g in gl)
    c2 = (f'<h1>Both goalies stole about two goals</h1>'
          f'<div class="deck">Together they saved {total:.1f} goals more than an average goalie would on the same shots.</div>'
          + "".join(rows))
    src = "Expected goals and saves above expected: Fine Print model"
    return [shell("hockey", c1, eyebrow=eyebrow, source="", footer_left=footer, css=CSS),
            shell("hockey", c2, eyebrow=eyebrow, source=src, footer_left=footer, css=CSS)]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("facts"); ap.add_argument("--out", required=True)
    ap.add_argument("--date", default="", help="eyebrow date, e.g. DEC 17")
    ap.add_argument("--footer", default="Every chart from this game: fineprintsports.com")
    a = ap.parse_args(argv)
    d = json.load(open(a.facts)); d["eyebrow_date"] = a.date
    outs = render(cards(d, a.footer), pathlib.Path(a.out) / "phone")
    for o in outs:
        print("wrote", o)
    return outs


if __name__ == "__main__":
    main()
