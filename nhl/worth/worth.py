"""What an NHL player's play is worth: dollars for one season, from the goals he adds, the wins those goals buy, and what teams pay for a win.
What he will sign for is another question: nhl/contracts/resign.py.

python3 nhl/worth/worth.py "Kucherov"            worth now, one season in this season's cap dollars
python3 nhl/worth/worth.py "Kucherov" 2027       the same for 2027-28: a year older, on that season's cap
python3 nhl/worth/worth.py --top 25              the league's most valuable players
python3 nhl/worth/worth.py --build               refresh with this season's games (committed files only, about a minute)
python3 nhl/worth/worth.py --replacements        the choice of replacement player, side by side
python3 nhl/worth/worth.py --backtest            rerun the tests from the committed test files

1. Goals a season above an average player at his position: offense, defense, finishing and passing, special teams, penalties, goaltending (ratings.py).
2. Wins above replacement: those goals, plus the gap from an average player to a freely available one, times wins per goal.
3. Dollars: the league minimum plus his share of the cap if pay followed wins (all 32 caps, less a minimum for every roster spot, spread over every win in the league).
   Nobody is worth more than the most a contract can pay, 20% of the cap (Eric, Dec 26 2026).
Goalies: rated by goalie_skill.py. Their dollars are for private cards, this season and next, in whole millions with the range beside them (Model Reviewer, Dec 27 2026).
Whitepaper: docs/whitepapers/nhl-player-worth.md.
"""
import argparse, functools, json, os, pathlib, sys, unicodedata
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(pathlib.Path(__file__).parent), str(ROOT / "nhl/contracts")]
import resign as R   # noqa: E402  the cap path, the league minimum and the 20% limit come from the pay model

DATA = pathlib.Path(__file__).parent / "data"
SEASON = R.CF.CUR // 10000
PARTS = ["offense", "defense", "finishing", "special", "penalties", "goaltending"]
LABEL = dict(offense="5v5 offense", defense="5v5 defense", finishing="finishing and passing", special="power play and penalty kill", penalties="penalties", goaltending="goaltending")
Z80 = 1.2816                                # the range is built as an 80% interval; the paper says how often it has held
ROSTER = 23                                 # a team's roster spots, each paid at least the minimum


@functools.lru_cache(1)
def tables(): return pd.read_csv(DATA / "players.csv").set_index("player_id"), json.loads((DATA / "model.json").read_text())


def aged(war, age, years, a):
    """His wins `years` later. The yearly change is a share of his wins that depends on age, learned from players since 2022, with those who left the league counted as zero."""
    for i in range(years): m = age + i + .5; war = war * max(1 + a["base"] + a["past27"] * max(m - 27, 0) / 5 + a["under25"] * max(25 - m, 0) / 5, 0) if war > 0 else war
    return war


def goalie_later(p, years, M):
    """A goalie's wins later on, from both zero lines: his skill follows the goalie age curve (goalie_skill.py) and his starts the one learned for contracts (later.py)."""
    import goalie_skill as GS, later
    gone = float(GS.change(p.age, p.form, years) - GS.change(p.age, p.form, 0)); share = p.games / 82; games = 82 * float(np.clip(share + later.change(share, 0., p.age, years, part="starts"), 0, .75)); k = M["win"]["per_goal"]; per = max(p.games, 1e-9)
    return tuple(games * (w / per + 2.9 * k * gone) for w in (p.war, p.war_other))


def cap_price(war):
    """The price of a win as a share of one team's cap: every team's money above the minimum salaries, over every win above replacement in the league."""
    return 32 * (1 - ROSTER * R.FLOOR / R.ceiling(SEASON, R.NOW)) / float(war.clip(lower=0).sum())


def money(war, cap, price): return R.FLOOR + price * cap * np.maximum(war, 0)


def dollars(v, top, whole=False):
    """How a figure is printed: to the nearest $0.1M (Eric, Dec 26 2026), the league minimum as itself, and never above the maximum contract, not even by rounding. whole: goalies, to the nearest $1M."""
    if whole and R.FLOOR + .005 <= v < top - .05: return f"${max(v, 1):.0f}M"
    return f"${top:.1f}M" if v >= top - .05 else f"${R.FLOOR}M" if v < R.FLOOR + .005 else f"${v:.1f}M"


def worth(player_id, season_start=None):
    """One season of his expected play. dollars, low and high in $M; low to high is the likely range: his skill, the price of a win and the zero line, not luck or injuries.
    None for a goalie more than a year ahead."""
    P, M = tables(); start = int(season_start or SEASON); p = P.loc[int(player_id)]; years = start - SEASON; cap = round(R.ceiling(start, R.NOW), 1)
    if years < 0: raise SystemExit("worth is for this season or a later one")
    A, pr = M["aging"], M["price"]; war, other = (p.war, p.war_other) if p.G == "G" else (aged(p.war, p.age, years, A), aged(p.war_other, p.age, years, A)); war, other = goalie_later(p, years, M) if p.G == "G" and years else (war, other); sd = float(p.war_sd) if p.G == "G" else float(np.sqrt(p.war_sd ** 2 + years * (A["spread"][0] + A["spread"][1] * max(war, 0) ** 2))); same = P[P.G == p.G]; top = np.floor(R.MAX_SHARE * cap * 10 + 1e-6) / 10; notes = []
    v = float(money(war, cap, pr["share"])); line = (v - float(money(other, cap, pr["share_other"]))) / 2       # half the gap to the other zero line, taken as one standard error
    e = Z80 * float(np.sqrt((cap * pr["share"] * sd) ** 2 + (cap * max(war, 0) * pr["se"]) ** 2 + line ** 2)); goalie = p.G == "G"; none = goalie and years > 1; show = lambda x: None if none else dollars(x, top, goalie)
    at_max = v >= top - .05; v, low, high = (min(x, top) for x in (v, max(v - e, R.FLOOR), v + e))   # Eric, Dec 26 2026: nobody is ever stated as worth more than 20% of the cap
    if at_max: notes.append(f"At the most a contract can pay: ${top:.1f}M, 20% of the cap.")
    if p.seen < 40: notes.append(f"Short record: {p.seen:.0f} recent-weighted games, so the number leans on players like him.")
    if p.games < .6 * 82 and p.G != "G": notes.append(f"Counts on {p.games:.0f} games: he has missed a lot of time.")
    if none: notes.append("No dollar figure: a goalie's worth is only shown for this season and next.")
    if goalie and p.moved: notes.append("He changed teams since last season, where the rating is less proven.")
    if years: notes.append(f"{years} year{'s' * (years > 1)} older, on a ${cap:.1f}M cap; his rank and goals by part are this season's" + ("." if start in R.NOW else ", which nobody has set yet."))
    return dict(id=int(player_id), name=p["name"], pos=p.pos, season=start, dollars=None if none else round(v, 2), low=None if none else round(low, 2), high=None if none else round(high, 2), give=round(float(e), 2), moved=bool(goalie and p.moved), war=round(float(war), 1), war_sd=round(sd, 1),
                goals={k: round(float(p[k]), 1) for k in PARTS}, goals_total=round(float(p.goals), 1), over_replacement=round(float(p.goals + p.base), 1), games=round(float(p.games)), share=None if none else round(v / cap, 3), cap=cap, max=round(top, 1),
                rank=int((same.war > p.war).sum() + 1), ranked=len(same), rank_all=int((P.war > p.war).sum() + 1), group={"F": "forwards", "D": "defensemen", "G": "goalies"}[p.G], at_max=bool(at_max), at_min=bool(v < R.FLOOR + .005), printed=show(v), printed_low=show(low), printed_high=show(high), through=M["through"], notes=notes)


plain = lambda s: "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c)).lower().replace(".", "").strip()


def find(who):
    """Player id from an id or any part of a name. Asks for more if several fit."""
    P, _ = tables(); q = plain(who); names = P["name"].map(plain)
    if q.isdigit() and int(q) in P.index: return int(q)
    for hit in (names == q, names.str.split(" ", n=1).str[-1] == q, names.str.contains(q, regex=False)):
        if hit.sum() == 1: return int(P.index[hit][0])
        if hit.sum() > 1: raise SystemExit(f"{who}: which one? " + ", ".join(f"{n} ({i})" for i, n in P["name"][hit].items()))
    raise SystemExit(f"{who}: no player this season by that name")


def write_players(B, Q, win, other):
    """data/players.csv: everyone who has played this season, rated on everything up to the last game on file. war_other: his wins measured from the other zero line."""
    d = B.C.D; on = str((d.day.max() + pd.Timedelta(days=1)).date()); W = B.season_value(on, Q, win[0], cov=True); now = d[d.season == B.CUR].drop_duplicates("player_id", keep="last").set_index("player_id")
    P = pd.read_csv(B.CF.GD / "players.csv").drop_duplicates("player_id").set_index("player_id").name; W = W[W.index.isin(now.index)]
    W["war_sd"] = np.sqrt(W["var"] * win[0] ** 2 + (W.goals + W.base) ** 2 * win[1] ** 2); W.insert(0, "name", P.reindex(W.index).fillna(now["name"])); W.insert(1, "pos", now.pos); W["team"] = now.team_id
    W["war_other"] = B.season_value(on, Q, win[0], other).war.reindex(W.index); k = d[(d.G == "G") & (d.season < B.CUR)].drop_duplicates("player_id", keep="last").set_index("player_id").team_id.replace({53: 68}).reindex(W.index); W["moved"] = ((W.G == "G") & k.notna() & (k != W.team)) * 1; W["age"] = ((pd.Timestamp(on) - B.C.born.reindex(W.index)).dt.days / 365.25).round(2); W = W.drop(columns=["var"]).sort_values("war", ascending=False).round(3); W.to_csv(DATA / "players.csv", index_label="player_id"); return W, on


def build():
    """Refresh players.csv with this season's games. The learned weights stay as they are; relearn them in the summer (backtest.py --learn)."""
    import ratings as B
    M = json.loads((DATA / "model.json").read_text()); B.load(); W, on = write_players(B, M["weights"], (M["win"]["per_goal"], M["win"]["se"]), M["other_lines"]["used"]["line"])
    pr = M["price"]; pr["ways"]["cap_share"] = cap_price(W.war); pr |= dict(share=cap_price(W.war), share_other=cap_price(W.war_other), se=float(np.std(list(pr["ways"].values()), ddof=1)))
    M["through"] = str((pd.Timestamp(on) - pd.Timedelta(days=1)).date()); (DATA / "model.json").write_text(json.dumps(M, indent=1) + "\n"); tables.cache_clear()
    d = B.C.sk[B.C.sk.season == B.CUR]; print(f"{len(W)} players through {M['through']}; {d.game_id[~d.seen].nunique()} games this season have no shift report yet and were left out"); return W


def replacements():
    """The three ways to say who counts as a replacement player, side by side: the price of a win, how many games a team of them would win, and what the card players come to."""
    import ratings as B
    P, M = tables(); B.load(); on = str((B.C.D.day.max() + pd.Timedelta(days=1)).date()); cap, k = R.ceiling(SEASON, R.NOW), M["win"]["per_goal"]
    for name, z in (("chosen before the season, 23 or older (used)", M["weights"]["zero"]), ("chosen before the season, any age", M["other_lines"]["any age"]["line"]), ("chosen after the season by ice time", M["other_lines"]["used"]["line"])):
        V = B.season_value(on, M["weights"], k, z).reindex(P.index); p = cap_price(V.war); d = np.minimum(money(V.war, cap, p), R.MAX_SHARE * cap)
        print(f"{name}: ${p * cap:.2f}M a win, {V.war.clip(lower=0).sum():.0f} wins in the league, a full team of them wins {41 - V.base.sum() / 32 * k:.0f} of 82; " + ", ".join(f"{P.name[i]} ${d[i]:.1f}M" for i in (8476453, 8480069, 8480803, 8477404, 8480208, 8477402)))


def show(w):
    print(f"{w['name']} ({w['pos']}), {w['season']}-{(w['season'] + 1) % 100:02d}: " + (f"worth {w['printed']} a season (likely range {w['printed_low']} to {w['printed_high']}), {w['share']:.0%} of a ${w['cap']}M cap" if w["dollars"] else "no dollar figure"))
    print(f"  {w['war']} wins above replacement, No. {w['rank']} of {w['ranked']} {w['group']}. Goals against an average player: " + ", ".join(f"{LABEL[k]} {v:+.1f}" for k, v in w["goals"].items() if v) + f". Games through {w['through']}.")
    for n in w["notes"]: print("  " + n)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("who", nargs="*"); ap.add_argument("--json", action="store_true"); ap.add_argument("--top", type=int); ap.add_argument("--build", action="store_true"); ap.add_argument("--replacements", action="store_true"); ap.add_argument("--backtest", action="store_true"); a = ap.parse_args()
    if a.build: build()
    elif a.replacements: replacements()
    elif a.backtest: import backtest; backtest.report()
    elif a.top:
        for i in tables()[0].index[:a.top]: show(worth(i))
    else:
        y = int(a.who[-1]) if len(a.who) > 1 and a.who[-1].isdigit() and len(a.who[-1]) == 4 else None; w = worth(find(" ".join(a.who[:-1] if y else a.who)), y)
        print(json.dumps(w, indent=1, ensure_ascii=False)) if a.json else show(w)
