"""Rating cards for every player this season, as data: what the interactive cards on the site and in the app draw.

    python3 nhl/players/cards.py OUT_DIR [--track DIR]          about a minute; posts nothing

The numbers, the words and the order are the approved card's (rating_card.py, skills.py, goalie_skills.py, card_guide.py), worked out once for the league. Writes, under OUT_DIR:
  index.json        every player: name, team, position, overall. The search box and the team lists
  F.json D.json G.json   every number of every forward, defenseman and goalie, as printed, with percentile and rank: the league lists behind each box
  p/<id>.json       one card
--track DIR: the NHL's tracking numbers (edge.py). They and the pay lines are private until Eric and Rights and Compliance say otherwise, so OUT_DIR is never committed,
printed to a log or uploaded in the open.

Who is rated: skaters with 200 five-on-five minutes this season, goalies with 10 games, as on the card. Everyone else gets a card with his season on it, no percentiles, no overall and no worth, and
how far he is from a rating. Pay comes from contracts/deals.py; a season with no sourced deal says so, and nothing is guessed.
"""
import argparse, datetime as dt, json, math, os, pathlib, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")
ROOT = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "nhl/players"), str(ROOT / "nhl/worth"), str(ROOT / "nhl/contracts")]
import numpy as np, pandas as pd   # noqa: E402
import card_facts as CF, card_guide as CG, deals as DL, goalie_skills as GS, logo_ink, parts as VP, ratings as B, resign as RS, skills as SK   # noqa: E402
import rating_card as RC   # noqa: E402

TRACK = ["speed", "bursts", "miles60", "oz", "shot"]
POS = dict(C="Center", L="Left wing", R="Right wing", D="Defenseman", G="Goalie"); GROUP = dict(F="forwards", D="defensemen", G="goalies"); STALE = 3        # tracking numbers more than this many games behind are left off
fin = lambda v: v is not None and math.isfinite(float(v)); lab = lambda n: n.replace("<br>", " ")
yr = lambda s: int(s) % 100                                  # 20262027 -> 27, the year the season ended


def dump(path, o): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(o, separators=(",", ":"), ensure_ascii=False, allow_nan=False))


def ranked(T, pool, low, G):
    """{stat: {id: [as printed, percentile, rank]}} for everyone in T; percentile and rank only for the pool, who are measured against each other. The same rule as skills.skills."""
    f = RC.formats(G); out = {}
    for k in T:
        v = T[k].replace([np.inf, -np.inf], np.nan).dropna(); q = v[v.index.isin(pool)].values * (-1 if k in low else 1); w = {}
        for i, x in v.items():
            s = f.get(k, "{:.2f}".format)(x); y = -x if k in low else x
            w[int(i)] = [s, min(99, max(1, int(100 * (q < y).mean()))), int((q > y).sum()) + 1] if i in pool else [s, None, None]
        out[k] = (w, len(q))
    return out


def pay_line(K, pid, age):
    """The words after his position: "$6.5M cap hit through 2031-32", "free agent July 1" when it ends this summer (a player under 27 may still belong to his team, so his says the contract is up)."""
    now = DL.paid(K, pid, 2026)
    if now is None: return None
    m = lambda v: f"${v:.3f}".rstrip("0").rstrip(".") + "M" if round(v, 1) != v else f"${v:.1f}M"; end = lambda d: int(d.start + d.years - 1); span = lambda y: f"{y}-{(y + 1) % 100:02d}"; nxt = DL.paid(K, pid, end(now) + 1); s = f"{m(now.aav)} cap hit"
    if nxt is not None: return s + f", then {m(nxt.aav)} from {span(int(nxt.start))} through {span(end(nxt))}"
    return s + (f" through {span(end(now))}" if end(now) > 2026 else ", free agent July 1" if age is not None and age >= 27 else ", contract up July 1")


def worth(war, year, M):
    cap = RS.ceiling(year, RS.PAST | RS.NOW); return float(min(cap * (RS.FLOOR / RS.NOW[2026] + M["price"]["share"] * max(war, 0)), RS.MAX_SHARE * cap))


def build(out, track=None):
    M = json.loads((ROOT / "nhl/worth/data/model.json").read_text()); B.load(); d = B.C.D; now = d[d.season == B.CUR]; sk = now[now.G != "G"]; on = str((d.day.max() + pd.Timedelta(days=1)).date()); through = str(d.day.max().date()); names = CF.league()[2].name; K = DL.book()
    late = sorted(set(now.game_id[now.G != "G"]) - set(now.game_id[now.seen]))                          # finished games whose shift report isn't out yet
    if len(late) > 6: sys.exit(f"{len(late)} games have no shift report: not rebuilding")
    sk = sk[~sk.game_id.isin(late)]; L = now.sort_values(["day", "game_id"]).groupby("player_id").tail(1).set_index("player_id"); W = VP.now(on); H = pd.read_csv(VP.SEASONS); old = pd.read_csv(ROOT / "nhl/worth/data/test_players.csv.gz"); past = B.SEASONS[:-1]
    pasts = {(int(p), past[int(i) - 1]): float(w) for p, i, w in zip(old.player_id, old.i, old.war)}; bio = pd.read_csv(CF.PD / "bios.csv").set_index("player_id"); T = SK.table(sk, sorted(sk.player_id.unique()))
    have = sk.groupby("player_id").size(); behind = {}
    if track:                                                # the NHL's own numbers; percentiles are worked out here, among the same players as the rest of the card
        E = json.loads((pathlib.Path(track) / "edge.json").read_text()); X = pd.DataFrame({int(p): v["stats"] for p, v in E["players"].items()}).T; g = pd.Series({int(p): v["games"] for p, v in E["players"].items()}); behind = (have - g).dropna(); X = X[X.index.isin(behind.index[behind.abs() <= STALE])]
        for k in TRACK: T[k] = pd.to_numeric(X[k], errors="coerce").reindex(T.index) if k in X else np.nan
    GT = GS.table(1); W0 = B.season_value(on, M["weights"], M["win"]["per_goal"]); gpool = [i for i in GT.index if GT.gp[i] >= GS.MIN_GAMES and i in W0.index]; gwar = W0.war[W0.index.isin(gpool)]; saved = CF.league()[0]; saved = saved[saved.pos == "G"]; sv = (saved.xga - saved.ga).groupby([saved.player_id, saved.season]).agg(["sum", "size"])
    out = pathlib.Path(out); index, cards, count = [], {}, dict(rated=0, new=0, paid=0, tracked=0)
    for G in "FDG":
        ids = [int(i) for i in L.index if L.G[i] == G]; pool = set(map(int, gpool if G == "G" else W.index[W.G == G])); tab = GT if G == "G" else T; tab = tab[tab.index.isin(ids)]; R = ranked(tab, pool, GS.LOW if G == "G" else SK.LOW, G == "G"); w = W[W.G == G]
        war = gwar if G == "G" else w.war; parts = {} if G == "G" else {k: {int(i): RC.place(w[k], i) for i in w.index} for k in VP.PARTS}; usual = None if G == "G" else tab[tab.index.isin(pool)].linexg60.median()
        hist = {} if G == "G" else {s: h.set_index("player_id") for s, h in H[H.G == G].groupby("season")}; hp = {s: {k: (100 * (h[k].rank(method="min") - 1) / len(h)).astype(int).clip(1, 99) for k in VP.PARTS} for s, h in hist.items()}
        dump(out / f"{G}.json", dict(through=through, group=GROUP[G], n=len(pool), of={k: n for k, (_, n) in R.items()}, st={k: {i: v for i, v in r.items() if v[1] is not None} for k, (r, _) in R.items()}, parts={k: {i: [RC.signed(v[0]), v[3], v[1]] for i, v in p.items()} for k, p in parts.items()}))
        for i in ids:
            me = L.loc[i]; team = me.home if me.team_id == me.home_id else me.away; b = bio.loc[i] if i in bio.index else None; born = pd.to_datetime(b.birth_date) if b is not None and isinstance(b.birth_date, str) else None; last = d.day.max(); age = None if born is None or pd.isna(born) else last.year - born.year - ((last.month, last.day) < (born.month, born.day))
            rated = i in pool; name = str(names.get(i, me["name"])); st = {k: r[i] for k, (r, _) in R.items() if i in r}; c = dict(id=i, name=name, team=team, pos=me.pos, G=G, age=age, num=int(b.number) if b is not None and fin(b.number) else None, job=POS[me.pos], pay=pay_line(K, i, age), through=through, group=GROUP[G], n=len(pool), rated=rated, st=st, of={k: R[k][1] for k in st})
            if c["pay"]: count["paid"] += 1
            if rated: q = RC.place(war, i); c["all"] = [q[3], q[1]]
            if G == "G":
                gp = int(GT.gp[i]) if i in GT.index else 0; c["need"] = [gp, GS.MIN_GAMES, "games"]; c["tiles"] = [[k, lab(n)] for k, n in GS.TILES]; c["line"] = [[k, lab(n)] for k, n in GS.LINE]; c["blocks"] = [[h, "", rows] for h, rows in GS.BLOCKS]; c["nine"] = RC.NINE_G; c["ex"] = dict(CG.GOALIE); c["plain"] = sorted(GS.BUSY)
                y = [(s, sv.loc[(i, s)]) for s in B.SEASONS if (i, s) in sv.index]; c["saved"] = [[yr(s), round(float(v["sum"]), 1)] for s, v in y if v["size"] >= GS.MIN_GAMES or (rated and s == B.CUR)]; seasons = [s for s, v in y if v["size"] >= GS.MIN_GAMES and s != B.CUR]
            else:
                games = sk[sk.player_id == i]; mins = games.ev.sum() / 60; c["need"] = [int(mins), VP.MIN_EV, "minutes at five-on-five"]; c["plain"] = sorted(SK.PLAIN); c["line"] = [list(x) for x in RC.STATS]; c["nine"] = RC.NINE; seasons = [s for s in past if s in hist and i in hist[s].index]
                if i in tab.index:
                    if rated: c["job"], (c["role"], blocks) = POS[me.pos], SK.role(T, W, i)
                    else: blocks = [SK.BLOCKS[("pp" if T.pptoi[i] >= T.pktoi[i] else "pk") if x == "unit" else x] for x in SK.ROLES["even strength" if G == "F" else "neither"].split()]
                    c["blocks"] = [[h, CG.UNIT.get(h, ""), [list(r) for r in rows]] for h, rows in blocks]; num = lambda k: float(T[k][i]) if fin(T[k][i]) else 0.; f = CG.his(games, num("att60"), num("a160"), num("lift60"), num("toi"), usual, len(pool), GROUP[G]); c["ex"] = {k: CG.SKATER[k].format(**f) for k in CG.SKATER if k in st}
                else: c["blocks"], c["ex"] = [], {}
                if track and i in T.index:
                    if fin(T.speed[i]): count["tracked"] += 1; c["track"] = int(behind.get(i, 0))
                if rated:
                    r = W.loc[i]; c["total"] = RC.signed(float(r["all"])); c["parts"] = {}
                    for k in VP.PARTS:
                        v, rk, n, p = parts[k][i]
                        if (k == "pk_" and r.pk < 1) or (k == "pp_" and r.pp < 1): continue
                        c["parts"][k] = dict(goals=RC.signed(v), third=min(2, p * 3 // 100)) if k == "transition" else dict(goals=RC.signed(v), pct=p, rank=rk)
                    if G == "D": c["parts"]["touch"] = dict(goals=RC.signed(float(r.passing + r.finishing))); c["parts"].pop("passing", 0); c["parts"].pop("finishing", 0)     # the Model Reviewer's limits, Dec 31 2026
                    c["tiles"] = [list(x) for x in (RC.FOUR if G == "D" else RC.FIVE) + RC.REST]; keep = [k for k in VP.PARTS if "pct" in c["parts"].get(k, {})]
                    c["years"] = [[yr(s), {k: int(hp[s][k][i]) for k in keep}] for s in seasons] + [[yr(B.CUR), {k: c["parts"][k]["pct"] for k in keep}]]
            if rated: c["war"] = [[yr(s), round(pasts[i, s], 4) if (i, s) in pasts else None] for s in seasons] + [[yr(B.CUR), round(float(war[i]), 4)]]
            money = []
            for s in [*seasons, B.CUR]:
                y = s // 10000; k = DL.paid(K, i, y); v = float(war[i]) if s == B.CUR and rated else pasts.get((i, s)) if rated else None
                money.append([yr(s), round(RS.ceiling(y, RS.PAST | RS.NOW), 1), None if v is None else round(worth(v, y, M), 3), None if k is None else round(float(k.aav), 4), k.source if k is not None and isinstance(k.source, str) else None])
            c["money"] = money; count["rated" if rated else "new"] += 1; cards[i] = c
            index.append([i, name, team, me.pos, G, c.get("all", [None])[0], c.get("all", [None, None])[1], st.get("gp" if G == "G" else "toi", [None])[0], age])
    for i, c in cards.items(): dump(out / f"p/{i}.json", c)
    size = dict(F=int((W.G == "F").sum()), D=int((W.G == "D").sum()), G=len(gpool)); teams = {t: dict(name=n, ink=logo_ink.NHL[t][0]) for t, n in TEAM.items()}; dump(out / "index.json", dict(through=through, built=dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes"), n=size, late=len(late), words=CG.WORDS, teams=teams, cap={str(k): v for k, v in (RS.PAST | RS.NOW).items()}, players=sorted(index, key=lambda x: (x[5] is None, -(x[5] or 0), (x[6] or 0) / size[x[4]], x[1]))))
    print(f"through {through}: {len(cards)} cards, {count['rated']} rated, {count['new']} not rated yet, {count['paid']} with this season's pay, {count['tracked']} with tracking; {len(late)} games waiting for a shift report")
    return cards


def check(C):
    """The nightly run publishes only a full set: through the last finished game on the schedule, a card for each player, and tracking for most rated skaters."""
    g = pd.read_csv(CF.GD / f"games_{B.CUR}.csv"); last = g[g.state.isin(["OFF", "FINAL"])].date.max(); R = [c for c in C.values() if c["rated"]]; S = [c for c in R if c["G"] != "G"]; seen = sum("speed" in c["st"] for c in S); paid = sum(bool(c["pay"]) for c in C.values())
    bad = [w for w, no in ((f"cards run through {R[0]['through']}, games through {last}", any(c["through"] != last for c in R)), (f"only {len(C)} cards", len(C) < 600), (f"pay for only {paid} players", paid < 600), (f"tracking for only {seen} of {len(S)} rated skaters", seen < .8 * len(S))) if no]
    if bad: sys.exit("not publishing: " + "; ".join(bad))
    print(f"checked: through {last}, tracking for {seen} of {len(S)} rated skaters")


from card import TEAM   # noqa: E402
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--track"); ap.add_argument("--check", action="store_true", help="stop unless every finished game is in and the tracking numbers came through (the nightly run)"); A = ap.parse_args(); C = build(A.out, A.track)
    if A.check: check(C)
