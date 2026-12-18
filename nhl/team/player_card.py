"""Player card (house style): season line, then rows of number, rank among forwards (or defensemen) and last-10 trend.

python3 nhl/team/player_card.py "S. Aho" CAR --out DIR      (needs data/players.csv from players.py, lines.json)
Production rows use every game; on-ice rows use only games with NHL shift data (count printed on the card).
Ranks: skaters at the same position group with 10+ games (on-ice rows: 150+ 5v5 minutes)."""
import argparse, asyncio, json, pathlib, sys
import pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(pathlib.Path(__file__).parent))
import brand, build
from card import CSS_BASE, PAPER, INK, MUTE, RULE, GOOD, BAD, logo, ordn, tint, shoot

D = pathlib.Path(__file__).parent / "data"
ROWS = [("pts_pg", "Points per game", "{:.2f}", "All situations", False, False),
        ("g_pg", "Goals per game", "{:.2f}", "All situations", False, False),
        ("a1_pg", "Primary assists per game", "{:.2f}", "The last pass before a goal", False, False),
        ("ixg_pg", "Shot quality he creates, xG per game", "{:.2f}", "Expected goals on his own unblocked shots", False, False),
        ("xgf60", "Team chances with him on the ice, xG for per 60", "{:.2f}", "5 on 5", False, True),
        ("xga60", "Chances allowed with him on the ice, xG against per 60", "{:.2f}", "5 on 5 (lower is better)", True, True),
        ("xgpct", "Share of the chances with him on the ice", "{:.1%}", "5 on 5, xG for / (for + against)", False, True)]


def render(nm, team, P, lines, full=None):
    r = P[(P["name"] == nm) & (P.team == team)].iloc[0]; grp = r.grp; C = build.COLORS.get(team, ("#002868",))[0]
    peers = P[(P.grp == grp) & (P.gp >= 10)]; oip = peers[peers.oi_min >= 150]
    word = "defensemen" if grp == "D" else "forwards"
    rows = ""
    for k, lab, f, tip, low, oi in ROWS:
        pool = oip if oi else peers
        rank = int((pool[k] < r[k]).sum() + 1) if low else int((pool[k] > r[k]).sum() + 1)
        n = len(pool); col = GOOD if rank <= n * 0.1 else (BAD if rank > n * 0.75 else INK)
        l10 = r[k + "10"] if k + "10" in r.index else r[{"pts_pg": "pts_pg10", "g_pg": "g_pg10", "a1_pg": "a1_pg10", "ixg_pg": "ixg_pg10"}.get(k, k)]
        better = (l10 < r[k]) if low else (l10 > r[k]); flat = abs(l10 - r[k]) < (0.01 if k == "xgpct" else 0.03)
        arrow, acol = ("→", MUTE) if flat else (("▲", GOOD) if better else ("▼", BAD))
        rows += (f'<div class="row"><div class="lab">{lab}<div class="tip">{tip}</div></div><div class="val">{f.format(r[k])}</div>'
                 f'<div class="rk" style="color:{col}">{ordn(rank)} <span class="of">of {n}</span></div><div class="l10"><span style="color:{acol}">{arrow}</span> {f.format(l10)}<span class="l10s">last 10</span></div></div>')
    pr = int((peers.pts > r.pts).sum() + 1)
    xr = int((oip.xgpct > r.xgpct).sum() + 1)
    mates = ""
    for kind in ("F", "D"):
        for u in lines.get(team, {}).get(kind, []):
            if nm in u["players"]:
                others = " · ".join(x.split(" ", 1)[-1] for x in u["players"] if x != nm); net = u["xgf60"] - u["xga60"]
                mates += (f'<tr><td class="who">{"Line" if kind == "F" else "Pair"} with {others}</td><td>{int(u["toi"])}:{int(round(u["toi"] % 1 * 60)):02d}</td>'
                          f'<td>{u["xgf60"]:.2f}</td><td>{u["xga60"]:.2f}</td><td class="net" style="{tint(net)}">{net:+.2f}</td></tr>')
    if mates:
        mates = (f'<h2>His most-used unit, 5 on 5</h2><table class="lines"><tr><th class="who">Unit</th><th>TOI together</th><th>xG for / 60</th><th>xG against / 60</th><th>Net / 60</th></tr>{mates}</table>')
    pos = {"C": "Center", "L": "Left wing", "R": "Right wing", "D": "Defenseman"}.get(r.pos, r.pos)
    city = pd.read_csv(sorted((ROOT / "data").glob("standings_2026-*.csv"))[-1]).set_index("team").name.get(team, team)
    css = f"""<style>
    .hd{{display:flex;align-items:center;gap:20px;margin-top:6px}} .hd .nm{{font-weight:800;font-size:54px;letter-spacing:-.02em;line-height:1}} .hd .tm{{font-weight:800;font-size:15px;letter-spacing:.14em;text-transform:uppercase;color:{MUTE};margin-bottom:6px}}
    .hd .div{{margin-left:auto;text-align:right;font-weight:700;font-size:15px;letter-spacing:.12em;text-transform:uppercase;color:{MUTE};line-height:1.6}}
    .tiles{{display:flex;gap:14px;margin-top:18px}} .tile{{flex:1;border:2px solid {INK};padding:14px 18px}} .tile.c{{background:{C};border-color:{C};color:#fff}}
    .tile .k{{font-weight:800;font-size:13px;letter-spacing:.14em;text-transform:uppercase;opacity:.85}} .tile .v{{font-weight:800;font-size:46px;line-height:1.1;margin-top:4px}} .tile .s{{font-size:14px;font-weight:600;opacity:.85;margin-top:2px}}
    .strip{{display:flex;margin-top:16px;border-top:3px solid {INK};border-bottom:1px solid {RULE}}} .strip div{{flex:1;text-align:center;padding:12px 0}} .strip b{{display:block;font-size:34px;font-weight:800}} .strip span{{font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:{MUTE}}}
    h2{{font-weight:800;font-size:17px;letter-spacing:.14em;text-transform:uppercase;margin:22px 0 6px}}
    .row{{display:flex;align-items:center;padding:9px 0;border-bottom:1px solid {RULE}}} .lab{{flex:1;font-weight:700;font-size:20px}} .tip{{font-size:13px;font-weight:500;color:{MUTE};margin-top:1px}}
    .val{{width:130px;text-align:right;font-weight:800;font-size:30px}} .rk{{width:200px;text-align:right;font-weight:800;font-size:20px}} .of{{font-size:13px;color:{MUTE};font-weight:600}}
    .l10{{width:190px;text-align:right;font-weight:700;font-size:20px}} .l10s{{display:block;font-size:12px;font-weight:600;color:{MUTE};letter-spacing:.08em;text-transform:uppercase}}
    .colh{{display:flex;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;color:{MUTE};padding-bottom:4px;border-bottom:2px solid {INK}}}
    .lines{{width:100%;border-collapse:collapse;margin-top:8px}} .lines th{{font-size:12px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:{MUTE};text-align:right;padding:6px 10px;border-bottom:2px solid {INK}}}
    .lines td{{text-align:right;padding:9px 10px;border-bottom:1px solid {RULE};font-weight:700;font-size:20px}} .lines .who{{text-align:left}} .lines td.net{{font-weight:800;width:110px}}
    </style>"""
    m, s = divmod(round(r.toi * 60), 60)
    html = (css + f'<div class="hd">{logo(team, 84)}<div><div class="tm">{city} · {pos}</div><div class="nm">{full or nm}</div></div><div class="div">2026-27<br>season to date</div></div>'
        f'<div class="tiles"><div class="tile c"><div class="k">Points</div><div class="v">{int(r.pts)}</div><div class="s">{ordn(pr)} among {len(peers)} {word}</div></div>'
        f'<div class="tile"><div class="k">Chance share, 5 on 5</div><div class="v">{r.xgpct:.1%}</div><div class="s">{ordn(xr)} of {len(oip)} {word} · on ice, not isolated</div></div></div>'
        f'<div class="strip"><div><b>{int(r.g)}</b><span>Goals</span></div><div><b>{int(r.a)}</b><span>Assists</span></div><div><b>{int(r.gp)}</b><span>Games</span></div><div><b>{m}:{s:02d}</b><span>Ice time / game</span></div><div><b>{r.oi_min / r.oi_games:.1f}</b><span>5v5 min / game</span></div></div>'
        f'<h2>Production and impact</h2><div class="colh"><div style="flex:1">Season to date</div><div style="width:130px;text-align:right">Number</div><div style="width:200px;text-align:right">Rank vs {word}</div><div style="width:190px;text-align:right">Trend</div></div>{rows}'
        + mates +
        f'<div style="font-size:13px;color:{MUTE};margin-top:8px;line-height:1.5">On-ice rows count {int(r.oi_games)} of his {int(r.gp)} games (the ones with NHL shift data). They describe the team with him on the ice, not him alone.</div>')
    note = f"Ranks: {word} with 10+ games; on-ice rows need 150+ minutes at 5 on 5. Trend arrow compares his last 10 games with the season."
    return CSS_BASE + brand.masthead_html("hockey") + html + f'<div class="foot"><div>{note}</div><div style="text-align:right;white-space:nowrap"><b>The Fine Print</b><br>Data: NHL. xG: house model</div></div></div></body></html>'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("name"); ap.add_argument("team"); ap.add_argument("--out", required=True); ap.add_argument("--full", help="full name for the header (the lineups pull has initials)"); a = ap.parse_args()
    P = pd.read_csv(D / "players.csv"); lines = json.load(open(D / "lines.json"))
    out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    asyncio.run(shoot({f"player_{a.team}_{a.name.split(' ', 1)[-1]}.png": render(a.name, a.team, P, lines, a.full)}, out))


if __name__ == "__main__":
    main()
