"""Player breakdowns for the 12 deep-dive teams: this season over last season, on one phone card per team (Eric, Dec 24 2026: "player breakdown, stats focused").

    python3 nhl/holiday/players.py 2026-12-22     # after season.py -> out/holiday/players_<date>.json and players_<date>_<TEAM>.png

Goals and xG are per 84 games so a part season compares with a full one. The read under each name comes from verdict(), never by hand:
goals five or more above xG = running hot, three or more below = due for more goals; otherwise the change in xG a game against last season, 15% either way.
"""
import concurrent.futures as cf, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "nhl/holiday")]
import dig, facts as FA   # noqa: E402
import scorecards as SC   # noqa: E402
from pictures import ball, t   # noqa: E402

DIVE = dict(TBL=["N. Kucherov", "J. Guentzel", "B. Hagel", "B. Point", "A. Cirelli", "J. Carlson"], MTL=["N. Suzuki", "C. Caufield", "J. Slafkovský", "L. Hutson", "D. Larkin", "N. Dobson"],
            TOR=["A. Matthews", "W. Nylander", "J. Tavares", "K. Marchenko", "J. Roslovic", "D. Raddysh"], NYR=["A. Lafrenière", "A. Fox", "J. Miller", "M. Zibanejad", "W. Cuylle", "P. Dorofeyev"],
            WSH=["C. Hutson", "A. Tuch", "R. Leonard", "A. Protas", "T. Wilson", "A. Ovechkin"], PHI=["M. Michkov", "C. Dvorak", "D. Barkey", "T. Zegras", "T. Konecny", "T. Foerster"],
            COL=["C. Makar", "N. MacKinnon", "A. Lehkonen", "M. Necas", "B. Nelson", "D. Toews"], STL=["R. Thomas", "J. Snuggerud", "D. Holloway", "M. McTavish", "P. Buchnevich", "P. Broberg"],
            UTA=["L. Cooley", "C. Keller", "D. Guenther", "N. Schmaltz", "A. Lee", "B. Hayton"], ANA=["C. Gauthier", "B. Sennecke", "L. Carlsson", "J. LaCombe", "M. Granlund", "A. Killorn"],
            SEA=["J. Eberle", "M. Beniers", "B. Montour", "K. Kakko", "V. Dunn", "C. Stephenson"], LAK=["A. Panarin", "A. Laferriere", "A. Kempe", "Q. Byfield", "E. Haula", "B. Clarke"])


up = lambda v, n=0: f"{int(v * 10 ** n + .5 + 1e-9) / 10 ** n:.{n}f}"   # halves round up


def verdict(p):
    a, b = p["this"], p["last"]; d = a["g_ne"] - a["xg"]
    if d >= 5: return "Running hot", SC.RED
    if d <= -3: return "Due for more goals", SC.GREEN
    if not b: return "First full season", SC.MUTE
    r = (a["xg"] / a["gp"]) / (b["xg"] / b["gp"])
    return ("Fewer good looks", SC.RED) if r <= .85 else ("Better looks", SC.GREEN) if r >= 1.15 else ("Similar looks", SC.MUTE)


def data(day, S):
    sh, L = dig.load(day); out = {}
    G = FA.games(FA.S, day); ids = {**dict(zip(G.home_id, G.home)), **dict(zip(G.away_id, G.away))}
    now = L[L.s == FA.S].sort_values("game_id").drop_duplicates("player_id", keep="last")
    for k, names in DIVE.items():
        out[k] = []
        for n in names:
            hit = now[(now.name == n) & (now.team_id.map(ids) == k)]; assert len(hit) == 1, (k, n, len(hit)); pid = hit.player_id.iloc[0]
            row = dict(n=n, pos=hit.pos.iloc[0]); s = sh[sh.p1 == pid]
            for tag, sea in (("this", FA.S), ("last", FA.P)):
                l = L[(L.player_id == pid) & (L.s == sea)]; q = s[s.game_id.isin(set(l.game_id))]; ne = ~q.empty_net.astype(bool); N = len(l)
                row[tag] = None if N < 20 else dict(gp=N, g=int(l.goals.sum()), a=int(l.assists.sum()), sog=l.sog.sum() / N, xg=float(q[ne].xg.sum()), g_ne=int((q[ne].goal).sum()), sh=100 * l.goals.sum() / max(l.sog.sum(), 1), toi=l.toi_sec.mean() / 60)
            on = next((x for x in S[k]["skaters"] if x["n"] == n and (x["pos"] == "D") == (row["pos"] == "D")), None)
            row["on"] = on["on"] if on else None; row["read"] = verdict(row); out[k].append(row)
    return out


def card(k, R, F):
    nick = SC.FULL[k].rsplit(" ", 1)[1] if k != "TOR" else "Maple Leafs"
    head = SC.sky(122, '<path d="M58,0 V18" stroke="#F3D88A" stroke-width="1.5"/>' + ball(k, 58, 58, 35) + t(108, 50, f"{nick}: player breakdown", 27, 800, a="start") + t(108, 78, "This season's pace in big type, last season's small", 17, 500, "#DCE8F3", "start"), k + "p")
    y = lambda a, b, f: f'<td class="c"><b>{f(a)}</b><span>{f(b) if b else "-"}</span></td>'; r = ""
    for p in R:
        a, b = p["this"], p["last"]
        r += (f'<tr><td><b class="nm">{p["n"]}</b><span style="color:{p["read"][1]};font-weight:700">{p["read"][0]}</span></td>' + y(a, b, lambda z: up(84 * z["g"] / z["gp"])) + y(a, b, lambda z: up(84 * z["xg"] / z["gp"]))
              + y(a, b, lambda z: up(z["sog"], 1)) + y(a, b, lambda z: up(z["sh"]) + "%") + f'<td class="c"><b>{up(p["on"])}%</b><span>&nbsp;</span></td></tr>')
    css = "<style>.pb td{padding:8px 0;font-size:16px}.pb td span{display:block;font:500 16px/1 Inter;margin-top:5px;color:#4A4239}.pb .c{text-align:right}.pb .c b{font:800 21px/1 Inter}.pb .nm{font:800 19px/1.1 Inter}.pb th{line-height:1.12;vertical-align:bottom}</style>"
    foot = '<div style="font:500 16px/1.3 Inter;color:#4A4239;margin-top:10px">Goals and xG are 84-game paces. xG is what his chances were worth, empty nets left out. On ice is his team\'s share of 5v5 xG with him out there.</div>'
    return SC.page(head + css + f'<div class="bd" style="top:120px"><table class="pb"><tr><th></th><th>Goals<br>per 84</th><th>xG<br>per 84</th><th>Shots<br>a game</th><th>Shooting</th><th>On ice</th></tr>{r}</table>{foot}</div><div class="by">Stats through Dec 22</div>', 660)


if __name__ == "__main__":
    day = sys.argv[1]; O = ROOT / "out/holiday"; S = json.loads((O / f"season_{day}.json").read_text()); R = data(day, S)
    (O / f"players_{day}.json").write_text(json.dumps(R, indent=1, ensure_ascii=False))
    for k, ps in R.items(): print(k, " | ".join(f"{p['n']} {p['read'][0]} {p['this']['g']}g({p['this']['g_ne']}) x{p['this']['xg']:.1f} on{p['on']}" for p in ps))
    with cf.ThreadPoolExecutor(4) as ex: list(ex.map(SC.one, [(card(k, ps, None), 660, O / f"players_{day}_{k}.png") for k, ps in R.items()]))
