"""Talk alert: tells Eric the same night when an NHL game is worth a post of its own (Eric, Dec 27 2026).

    python nhl/game/talk.py new                     game ids with a recap that this alert has not looked at yet
    python nhl/game/talk.py check <ids> [--out D]   score them, and for the best one or two write alerts/nhl/<id>.json and .png
    python nhl/game/talk.py issues --out D          the GitHub issue text for the last two nights' alerts

It started with the Lightning's "worst game since at least 2020" post (Dec 26 2026: 5,377 views, against a usual 83). Eric asked for
that alert plus tight games and rivalries, the ones fans will argue about. Nothing here posts: .github/workflows/talk-alert.yml opens
a GitHub issue assigned to Eric with the card and a caption, and he decides. No paid calls.

What sets it off (KINDS) (611 games through Dec 26 2026 would have set off 45 alerts on 35 of 84 nights):
  history    a team's worst loss, or best win, of the regular season in three seasons or more, by Deserve to Win
  steal      the winner's Deserve to Win is in the lowest 1% of games since 2021
  buzzer     a goal that tied the game or broke the tie with 10 seconds or less left in the third
  comeback   the winner trailed by three or more
  rout       a rivalry game in the most lopsided 10%
  rivalry    a rivalry game decided by one goal
At most two games a night, in the order above. Team history leads because it is the one kind with a result behind it; re-order KINDS
once the audience numbers say which kinds people answer.
Every game is scored with one shot model. A game we already recapped uses the numbers we posted, so the card never disagrees.
"""
import argparse, collections, datetime as dt, json, pathlib, sys
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / "social")]
ET = ZoneInfo("America/New_York")
OUT = ROOT / "alerts/nhl"
SEASONS_3 = 246         # three seasons of 82 games
A_NIGHT = 2
OT_HOME = 0.5256892230576441   # home share of games tied after regulation, as in the recap's Deserve to Win
KINDS = ("history", "steal", "buzzer", "comeback", "rout", "rivalry")
# Rivalries Wikipedia's "List of NHL rivalries" describes as current (read Dec 27 2026), plus Boston and Toronto. Eric can add or cut.
RIVALS = {frozenset(p.split("-")) for p in (
    "FLA-TBL OTT-TOR BOS-MTL BUF-TOR DET-TOR MTL-OTT MTL-TOR NYI-NYR PHI-PIT NJD-NYR NJD-PHI NYR-PHI NYR-WSH PIT-WSH NYR-PIT BOS-NYR "
    "CHI-MIN CHI-STL ANA-SJS CGY-EDM CGY-VAN EDM-LAK ANA-LAK LAK-SJS BOS-TOR").split()}
CITY = dict(ANA="Anaheim", BOS="Boston", BUF="Buffalo", CAR="Carolina", CBJ="Columbus", CGY="Calgary", CHI="Chicago", COL="Colorado", DAL="Dallas", DET="Detroit",
            EDM="Edmonton", FLA="Florida", LAK="Los Angeles", MIN="Minnesota", MTL="Montreal", NJD="New Jersey", NSH="Nashville", NYI="Islanders", NYR="Rangers",
            OTT="Ottawa", PHI="Philadelphia", PIT="Pittsburgh", SEA="Seattle", SJS="San Jose", STL="St. Louis", TBL="Tampa Bay", TOR="Toronto", UTA="Utah",
            VAN="Vancouver", VGK="Vegas", WPG="Winnipeg", WSH="Washington")


def nick(t):
    from captions import NICKNAMES
    return NICKNAMES.get(CITY[t], CITY[t]).split("|")[0].split("(")[0]


# ---------- which games ----------
def new(now=None):
    now = now or dt.datetime.now(ET)
    seen = set(json.loads((OUT / "checked.json").read_text())) if (OUT / "checked.json").exists() else set()
    days = [str(now.date() - dt.timedelta(days=d)) for d in (0, 1)]
    return sorted(f.stem for d in days for f in (ROOT / "graphics/nhl/recaps" / d).glob("*.json") if f.stem not in seen)


# ---------- every regular season game since 2021, one row each ----------
def table():
    import numpy as np, pandas as pd
    import gamedata as G, xg
    ev = xg.load(); sh = xg.features(ev)
    season = int(ev.season.max())
    sh["xg"] = xg.predict(xg.fit(sh[xg.window(sh, season)]), sh)
    sh = sh[~sh.empty_net.astype(bool)]
    sched = pd.concat([pd.read_csv(f) for f in sorted((HERE / "data").glob("games_*.csv"))]).drop_duplicates("game_id", keep="last").set_index("game_id")
    shots = dict(tuple(sh[["team_id", "xg", "game_id"]].groupby("game_id")))
    rows = []
    for gid, e in ev[ev.type.isin(["goal", "shot-on-goal"])].groupby("game_id"):
        if gid not in sched.index or str(gid)[4:6] != "02" or gid not in shots: continue
        g, s, home = sched.loc[gid], shots[gid], int(sched.loc[gid].home_id)
        play = e[e.period_type != "SO"]
        goals = play[play.type == "goal"].sort_values(["period", "sec"])
        hs, as_ = final(gid, g)
        if hs is None: continue
        isH = (goals.team_id == home).to_numpy(); lead = np.cumsum(np.where(isH, 1, -1)); prev = np.r_[0, lead[:-1]]
        w = 1 if hs > as_ else -1
        late = [(int(1200 - c), bool(h), int(a)) for p, c, h, a, b in zip(goals.period, goals.sec, isH, lead, prev) if p == 3 and 0 in (a, b)]
        left, by_home, after = late[-1] if late else (None, None, None)
        hx, ax = s.xg[s.team_id == home], s.xg[s.team_id != home]
        r = dict(gid=int(gid), date=str(g.date), home=g.home, away=g.away, hg=hs, ag=as_, end=ending(play, hs, as_, goals, home),
                 hs=int((play.team_id == home).sum()), as_=int((play.team_id != home).sum()), hx=float(hx.sum()), ax=float(ax.sum()),
                 dtw=G.deserve(hx.tolist(), ax.tolist(), OT_HOME), trail=int(max(0, -(lead * w).min())) if len(lead) else 0,
                 left=left, late_by=(g.home if by_home else g.away) if late else None, late_tied=after == 0)
        rows.append({**r, "raw": r["dtw"], **published(r)})
    T = pd.DataFrame(rows).sort_values(["date", "gid"]).reset_index(drop=True)
    return enrich(T)


def final(gid, g):
    """The official score, shootout winner included. The schedule file lags a night, so the game's own feed comes first."""
    f = HERE / f"data/target/{gid}_pbp.json"
    if f.exists():
        d = json.loads(f.read_text()); return int(d["homeTeam"]["score"]), int(d["awayTeam"]["score"])
    return (int(g.home_score), int(g.away_score)) if g.home_score == g.home_score else (None, None)


def ending(play, hs, as_, goals, home):
    if (goals.period_type == "OT").any(): return "OT"
    h = int((goals.team_id == home).sum())
    return "SO" if h == len(goals) - h else "REG"


def published(r):
    """The Deserve to Win, expected goals and shots already on our recap of this game."""
    f = ROOT / f"graphics/nhl/recaps/{r['date']}/{r['gid']}.json"
    if not f.exists(): return {}
    F = json.loads(f.read_text()).get("facts") or {}
    d, x = F.get("deserve_to_win_pct"), F.get("xg_no_empty_net")
    if not (d and x and F.get("home") in d and F.get("away") in x): return {}
    if F["home"] == F["away"]: return {}   # both keyed "New York"
    s = F.get("shots_on_goal") or {F["home"]: r["hs"], F["away"]: r["as_"]}
    return dict(dtw=d[F["home"]] / 100, hx=x[F["home"]], ax=x[F["away"]], hs=s[F["home"]], as_=s[F["away"]])


def enrich(T):
    hw = T.hg > T.ag
    T["win"], T["lose"] = T.home.where(hw, T.away), T.away.where(hw, T.home)
    T["wd"] = T.dtw.where(hw, 1 - T.dtw); T["wd_raw"] = T.raw.where(hw, 1 - T.raw)   # the winner's Deserve to Win
    T["rival"] = [frozenset(p) in RIVALS for p in zip(T.home, T.away)]
    T["one"] = (T.hg - T.ag).abs() == 1
    return T


# ---------- what sets it off ----------
def runs(T):
    """For each game, how many games ago the loser last lost this badly, and the winner last won this well. Losses are compared
    with losses and wins with wins, so the date in the title is always a game the card can show. Both the posted number and the
    one-model number must agree, so a rounding gap between them never makes a record."""
    hist = collections.defaultdict(list); worst, best, worst_at, best_at = [], [], [], []
    for r in T.itertuples():
        out = {}
        for t, d, raw, bad in ((r.lose, 1 - r.wd, 1 - r.wd_raw, True), (r.win, r.wd, r.wd_raw, False)):
            n, at = 0, None
            for date, d0, raw0, lost in reversed(hist[t]):
                if lost == bad and ((d0 <= d or raw0 <= raw) if bad else (d0 >= d or raw0 >= raw)): at = date; break
                n += 1
            out[bad] = (n, at)
        worst.append(out[True][0]); worst_at.append(out[True][1]); best.append(out[False][0]); best_at.append(out[False][1])
        hist[r.lose].append((r.date, 1 - r.wd, 1 - r.wd_raw, True)); hist[r.win].append((r.date, r.wd, r.wd_raw, False))
    return T.assign(worst=worst, worst_at=worst_at, best=best, best_at=best_at)


def flags(T):
    """game id to its kinds."""
    steal, rout = T.wd.quantile(.01), T.wd.quantile(.90)
    tests = dict(history=(T.worst >= SEASONS_3) | (T.best >= SEASONS_3), steal=T.wd <= steal, buzzer=T.left.notna() & (T.left <= 10),
                 comeback=T.trail >= 3, rout=T.rival & (T.wd >= rout), rivalry=T.rival & T.one)
    return {k: set(T.gid[m]) for k, m in tests.items()}


def pick(ids, F):
    """The night's games worth an alert, [(game id, kind)], in KINDS order. A game with several kinds is told as the first."""
    got = [(next(i for i, k in enumerate(KINDS) if g in F[k]), g) for g in ids if any(g in F[k] for k in KINDS)]
    return [(g, KINDS[i]) for i, g in sorted(got)][:A_NIGHT]


# ---------- the card and the caption ----------
def day(d, year=False):
    d = dt.date.fromisoformat(d); return f"{d:%b} {d.day}" + (f", {d.year}" if year else "")


def poss(n):
    return n + ("'" if n.endswith("s") else "'s")


def pct(p):
    return "under 1%" if p < .01 else "over 99%" if p > .99 else f"{round(100 * p)}%"


def since(at):
    return f"since {day(at, True)}" if isinstance(at, str) else "since at least 2021"


def story(r, kind, T):
    """title, deck, table rows, last column (heading, value), the caption's story and its question."""
    now = T[T.gid // 10**6 == r.gid // 10**6]
    W, L, n = nick(r.win), nick(r.lose), len(now)
    ws, ls = (r.hg, r.ag) if r.win == r.home else (r.ag, r.hg)
    wshot, lshot = (r.hs, r.as_) if r.win == r.home else (r.as_, r.hs)
    how = {"OT": " in overtime", "SO": " in a shootout", "REG": ""}[r.end]
    wd, ld = ("Winner's Deserve to Win", lambda x: pct(x.wd)), ("Loser's Deserve to Win", lambda x: pct(1 - x.wd))
    more, fewer = (W, L) if wshot >= lshot else (L, W)
    shots = f"The {more} outshot the {fewer} {max(wshot, lshot)}-{min(wshot, lshot)}" if wshot != lshot else f"Shots were even at {wshot}"
    if kind == "history":
        bad = r.worst >= SEASONS_3
        team, at = (L, r.worst_at) if bad else (W, r.best_at)
        top = now.sort_values("wd", ascending=False)
        rank = int((now.wd > r.wd).sum()) + 1
        if rank > 5:   # not one of the league's five: rank it among the team's own
            t = r.lose if bad else r.win
            own = T[(T.lose if bad else T.win) == t]; top = own.sort_values("wd", ascending=False)
            deck = f"The {poss(team)} five most one-sided {'losses' if bad else 'wins'} since 2021, by Deserve to Win."
        else:
            deck = f"The five most one-sided games of the NHL season, by Deserve to Win. {n} games played."
        what = "worst loss" if bad else "best win"
        return dict(title=f"The {poss(team)} {what}<br>{since(at)}", deck=deck, rows=top.head(5), col=ld,
                    text=f"The {poss(team)} {what.replace(' ', ' regular season ')} {since(at)}, by our model. {shots}, and the final was {ws}-{ls}{how}.",
                    ask="One bad night or a real problem?" if bad else "One great night or a real contender?")
    if kind == "steal":
        return dict(title=f"The {W} won a game<br>they usually lose", deck=f"The season's five wins with the lowest Deserve to Win. {n} games played.",
                    rows=now.sort_values("wd").head(5), col=wd,
                    text=f"The {W} beat the {L} {ws}-{ls}{how}. Our model says a team with those chances wins {pct(r.wd)} of the time. {shots}.",
                    ask=f"Great goaltending or bad finishing by the {L}?")
    if kind == "comeback":
        c = now[now.trail >= 3]
        return dict(title=f"The {W} trailed by {r.trail}<br>and won", deck=f"{len(c)} NHL comebacks from three or more goals down in {n} games this season. The latest:" if len(c) > 5 else f"Every NHL comeback from three or more goals down this season, in {n} games.",
                    rows=c.sort_values(["date", "gid"], ascending=False).head(5), col=("Winner trailed by", lambda x: f"{x.trail} goals"),
                    text=f"The {W} trailed by {r.trail} and beat the {L} {ws}-{ls}{how}. It has happened {len(c)} times in {n} NHL games this season." if len(c) > 1 else f"The {W} trailed by {r.trail} and beat the {L} {ws}-{ls}{how}. It's the first comeback that big in the NHL this season.",
                    ask=f"Great comeback or a collapse by the {L}?")
    if kind == "buzzer":
        who, s = nick(r.late_by), f"{int(r.left)} second{'s' if r.left != 1 else ''}"
        won = r.late_by == r.win
        c = now[now.left.notna() & (now.left <= 10)]
        text = (f"The {who} tied it with {s} left, then {'beat' if won else 'lost to'} the {L if won else W} {ws}-{ls}{how}." if r.late_tied else
                f"The {who} broke a tie with {s} left and beat the {L} {ws}-{ls}.")
        return dict(title=f"The {who} {'tied it' if r.late_tied else 'won it'}<br>with {s} left", deck=f"Goals that tied a game or broke a tie in the last 10 seconds of the third this season. {len(c)} in {n} games.",
                    rows=c.sort_values(["date", "gid"], ascending=False).head(5), col=("Time left", lambda x: f"{int(x.left)} sec"),
                    text=text + (f" It's one of {len(c)} goals like it in {n} NHL games this season." if len(c) > 1 else f" It's the first goal like it in {n} NHL games this season."), ask="Great play or bad defending?")
    pair = T[[{a, h} == {r.home, r.away} for a, h in zip(T.away, T.home)]]
    pair = pair[pair.date <= r.date].sort_values(["date", "gid"], ascending=False).head(5)
    k, wins, before = len(pair), int((pair.win == r.win).sum()), int((pair.win == r.lose).sum())
    record = (f"The {W} have won the last {k} regular season meetings." if wins == k > 1 else
              f"The {W} have won {wins} of the last {k} regular season meetings." if wins > k / 2 else
              f"The {L} had won {before} of the previous {k - 1} regular season meetings." if k > 1 else "It was their first regular season meeting since 2021.")
    better = f"By our model, the {W if r.wd > .5 else L} had the better chances."
    return dict(title=f"{W} {ws}, {L} {ls}" + {"OT": " (OT)", "SO": " (SO)", "REG": ""}[r.end], deck=record, rows=pair, col=wd,
                text=f"The {W} beat the {L} {ws}-{ls}{how}. {record} " + (f"{shots}." if kind == "rout" else better),
                ask="One bad night or a real gap between these two?" if kind == "rout" else "Who wins the next one?")


def caption(S, r):
    """Longest version that fits X: the full story, then without its last sentence."""
    import copycheck
    from captions import TAGS, TEAM_TAGS
    tags = f"{TAGS} {TEAM_TAGS[CITY[r.win]]} {TEAM_TAGS[CITY[r.lose]]}"
    text = S["text"]
    while True:
        cap = f"{text}\n\n{S['ask']}\n\n{tags}"
        bad = copycheck.problems(cap)
        if not any("over length" in b for b in bad) or ". " not in text: return cap, bad
        text = text[:text.rindex(". ") + 1]


CSS = """*{box-sizing:border-box;margin:0;padding:0}body{background:#F4EFE6;color:#1A1612;font-family:Inter;font-feature-settings:"tnum" 1}
.card{width:1200px;height:1500px;padding:26px 40px 22px;display:flex;flex-direction:column}
h1{font:800 60px/1.1 Inter;letter-spacing:-.028em;margin:16px 0 12px}.deck{font:500 28px/1.35 Inter;margin-bottom:20px;text-wrap:balance}
.head{display:flex;align-items:flex-end;border-bottom:4px solid #1A1612;padding-bottom:8px;font:700 22px/1.2 Inter;text-align:center}
.grid{display:grid;grid-template-columns:420px 110px 130px 150px;align-items:center;row-gap:8px}
section{flex:0 1 230px;display:flex;align-items:center;border-bottom:2px solid #1A1612}.now{background:#1A161214}
.mid{width:830px;padding-left:14px}.when{font:600 23px/1 Inter;color:#4A4239;margin-bottom:12px}
.t{display:flex;align-items:center;gap:14px;font:800 36px/1.15 Inter;letter-spacing:-.015em;white-space:nowrap}.n{font:600 34px/1 Inter;text-align:center}.g{font-weight:800;font-size:40px}
.d{flex:1;text-align:center;font:800 50px/1 Inter;letter-spacing:-.03em;white-space:nowrap}
.f{margin-top:auto;padding-top:14px;font:500 21px/1.45 Inter;color:#4A4239}"""


def card(S, r, out):
    from brand import masthead_html, team_logo
    from logo_ink import inks
    from visual import cards as V
    body = ""
    for x in S["rows"].itertuples():
        top, bot = (x.lose, x.win)
        ct, cb = inks("nhl", top, bot)
        side = lambda t: (x.hg, x.hs, x.hx) if t == x.home else (x.ag, x.as_, x.ax)
        line = lambda t, c: (f'<div class="t" style="color:{c}">{team_logo("nhl", t, 50, tight=True)}<span>{nick(t)}</span></div><div class="n g" style="color:{c}">{side(t)[0]}</div>'
                             f'<div class="n">{side(t)[1]}</div><div class="n">{side(t)[2]:.2f}</div>')
        when = f"{day(x.date, x.gid // 10**6 != r.gid // 10**6)} at {CITY[x.home] if x.home not in ('NYI', 'NYR') else 'the ' + nick(x.home)}" + {"OT": ", overtime", "SO": ", shootout", "REG": ""}[x.end]
        body += (f'<section class="{"now" if x.gid == r.gid else ""}"><div class="mid"><div class="when">{when}</div><div class="grid">{line(top, ct)}{line(bot, cb)}</div></div>'
                 f'<div class="d">{S["col"][1](x)}</div></section>')
    page = (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="card">{masthead_html("hockey", right=None)}<h1>{S["title"]}</h1><p class="deck">{S["deck"]}</p>'
            f'<div class="head"><div style="width:434px;text-align:left;padding-left:14px">Game (loser on top)</div><div style="width:110px">Goals</div><div style="width:130px">Shots on goal</div><div style="width:150px">Expected goals</div><div style="flex:1">{S["col"][0]}</div></div>'
            f'{body}<div class="f">Deserve to Win: how often a team would win if every shot were replayed at its chance of scoring.<br>Expected goals leave out empty nets. Regular season games through {day(r.date)}.</div></div>'
            + V.CHECK_JS % dict(min=14, w=1200, h=1500) + "</body></html>")
    png, = V.render([page], pathlib.Path(out) / str(r.gid), size=dict(w=1200, h=1500, scale=2))
    return png.rename(pathlib.Path(out) / f"{r.gid}.png")


WHY = dict(history="a team just had one of its most lopsided games in years", steal="the team with far fewer chances won", buzzer="a goal in the last 10 seconds of the third changed it",
           comeback="the winner came back from three or more down", rout="a rivalry game got out of hand", rivalry="a rivalry game was decided by one goal")


def check(ids, out=OUT, T=None):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    T = runs(table() if T is None else T); ids = [int(i) for i in ids]
    have = {f.stem for f in out.glob("*.json") if f.stem != "checked"}
    F = flags(T); made = []
    row = {r.gid: r for r in T.itertuples()}
    for g in ids:
        if g not in row: print(f"{g}: not scored, looked at again next run")
    room = {}
    for g, kind in pick([g for g in ids if g in row], F):
        r = row[g]
        room.setdefault(r.date, A_NIGHT - sum(row[int(h)].date == r.date for h in have if int(h) in row))
        if room[r.date] <= 0 or str(g) in have: continue
        room[r.date] -= 1
        S = story(r, kind, T); cap, bad = caption(S, r); png = card(S, r, out)
        others = [k for k in KINDS if g in F[k] and k != kind]
        rec = dict(game_id=g, date=r.date, kind=kind, also=others, title=S["title"].replace("<br>", " "), caption=cap, caption_problems=bad, png=png.name)
        (out / f"{g}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
        made.append(rec); print(f"ALERT {g} {kind}: {rec['title']}")
    if out == OUT:
        f = out / "checked.json"; old = json.loads(f.read_text()) if f.exists() else []
        f.write_text(json.dumps((old + [str(g) for g in ids if g in row])[-200:]) + "\n")
    return made


def issue(rec, repo):
    """The GitHub issue: caption to copy, the card, and why it was picked."""
    img = f"https://raw.githubusercontent.com/{repo}/main/alerts/nhl/{rec['png']}"
    flag = f"\n\nFix before posting: {'; '.join(rec['caption_problems'])}" if rec["caption_problems"] else ""
    return (f"Picked because {WHY[rec['kind']]}. Nothing has been posted. If you like it, save the image and post it yourself.\n\n"
            f"```\n{rec['caption']}\n```{flag}\n\n![card]({img})\n\n[Open the image]({img})\n")


def recent(now=None):
    """Alerts from the last two nights, so a run that failed to open its issue is made good by the next one."""
    now = now or dt.datetime.now(ET)
    first = str(now.date() - dt.timedelta(days=1))
    recs = [json.loads(f.read_text()) for f in sorted(OUT.glob("*.json")) if f.stem != "checked"]
    return [r for r in recs if r["date"] >= first]


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["new", "check", "issues"]); ap.add_argument("ids", nargs="*"); ap.add_argument("--out", default=str(OUT)); ap.add_argument("--repo", default="Eric-DuBose/fineprintsports")
    a = ap.parse_args()
    if a.cmd == "new": print(" ".join(new()))
    elif a.cmd == "issues":   # one folder per issue still worth opening: title.txt and body.md
        for rec in recent():
            d = pathlib.Path(a.out) / str(rec["game_id"]); d.mkdir(parents=True, exist_ok=True)
            (d / "title.txt").write_text(f"Post idea: {rec['title']} ({day(rec['date'])})"); (d / "body.md").write_text(issue(rec, a.repo))
    else:
        out = pathlib.Path(a.out).resolve()
        check(a.ids, out)
