"""News watch: reads the injury reports and published starters all day, reruns a game when a name changes, and writes down the
update it would post. It posts nothing (silent run, Eric's roster standard of Jan 1 2027).

    python social/news_watch.py nba                      one job per sport watches the day, a look every ten minutes
    python social/news_watch.py nba --once               one look
    python social/news_watch.py nhl --replay 2026-12-30  past reports from the git history, in order

Eric, Jan 1 2027: models "ALWAYS use the most accurate rosters including inactives ... dynamically re-run projections at every
step along the way"; "take new news, adjust our outlooks"; "Our picks are what they are when they are". So the published number
stays as posted, and an update is a new post that says what changed.

What is worth an update (decide): the pick changes; the win chance moves MOVE points from the last number we published; the
starting goalie or quarterback changes; or a player who is out or back is one of his team's top three scorers or is named in our
post. Everything else is saved as small. The marks are starting points, to be checked on the silent run.

Numbers come from the models that made the post: nba/predict.py and nhl/game/pregame_v3.py. The NFL has only the flat
quarterback rule here (nfl/sim.py QB_PTS), until its models count other positions.
Saved in social/news_watch/<date>-<sport>.jsonl: player names and statuses only, never a source's own text. No sign-in, no paid call.
"""
import argparse, datetime as dt, json, pathlib, statistics, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
FOLDER = {"nba": "nba", "nhl": "nhl/game", "nfl": "nfl"}   # only one sport's folder is on the path: they share file names
sys.path.insert(0, str(ROOT / "social"))
import league_check as LC  # noqa: E402

LOG = ROOT / "social/news_watch"
MOVE = {"nhl": 3.0, "nba": 5.0, "nfl": 5.0}      # points of win chance
TICK, QUIET_MIN, STOP_H = 600, 5, 5.3            # seconds between looks; no update this close to the start; GitHub ends a job at 6 hours
OWN_A_DAY = 3                                    # posts of their own a sport may have in a day (a changed pick that also moved MOVE points); the rest are replies
GIVE_UP = 6                                      # an hour of failed looks fails the run, so it shows up
WAIT_H = 7                                       # the watch starts this long before the day's first game
SD_NFL, QB_PTS = 13.5, 3.3


# ---------------------------------------------------------------- the rules (no network; tests/test_news_watch.py)
def whole(p):
    """Win chance as printed: whole points, never 0 or 100 before a final."""
    return min(99, max(1, round(100 * p)))


def groups(rep):
    """{(team, name): "out" | "questionable"} from report rows [{team, name, status}]."""
    out = {}
    for r in rep:
        s = str(r["status"]).lower()
        g = "out" if any(w in s for w in ("out", "reserve", "suspen", "unable to perform")) or s == "ir" else "questionable" if any(w in s for w in ("day", "question", "doubt")) else None
        if g: out[(r["team"], r["name"])] = g
    return out


def news(old, new, teams):
    """[(team, name, was, now)] for these teams; "available" means not on the report."""
    a, b = groups(old), groups(new)
    return [(t, n, a.get((t, n), "available"), b.get((t, n), "available")) for t, n in sorted(a.keys() | b.keys())
            if t in teams and a.get((t, n)) != b.get((t, n))]


def decide(sport, game, was, now, changed, starters=(), stars=(), named=()):
    """Reasons to post an update, [] for none. was, now: home win chance (0 to 1). changed: news(). starters: [(team, old, new)]."""
    why = []
    if (was > .5) != (now > .5): why.append("pick changes")
    if abs(now - was) * 100 >= MOVE[sport]: why.append(f"win chance moves {abs(now - was) * 100:.1f} points")
    for t, a, b in starters: why.append(f"{t} starter changes: {a} to {b}")
    for t, n, a, b in changed:
        if "out" not in (a, b): continue          # questionable is not news by itself: the number decides
        if (t, LC.key(n)) in stars: why.append(f"{n} is a top scorer")
        elif LC.key(n) in named: why.append(f"{n} is named in our post")
    return why


def text(game, was, now, changed, starters, names, day="tonight", stars=()):
    """The update in plain words. names: {team: city}. Players questionable or back from questionable are left out unless they are stars."""
    away, home = game; say = []
    who = lambda t, f: " and ".join([", ".join(x[:-1]), x[-1]] if len(x) > 1 else x) if (x := [n for tm, n, a, b in changed if tm == t and f(n, a, b)]) else ""
    be = lambda w: "are" if " and " in w else "is"
    for t, a, b in starters: say.append(f"{b} starts for {names[t]} {day}, not {a}.")
    for t in game:
        if w := who(t, lambda n, a, b: b == "out"): say.append(f"{w} {be(w)} out for {names[t]} {day}.")
    for t in game:
        if w := who(t, lambda n, a, b: a == "out"): say.append(f"{w} {be(w)} off {names[t]}'s out list.")
        if w := who(t, lambda n, a, b: "out" not in (a, b) and (b == "questionable") and (t, LC.key(n)) in stars): say.append(f"{w} {be(w)} questionable for {names[t]}.")
        if w := who(t, lambda n, a, b: "out" not in (a, b) and (b == "available") and (t, LC.key(n)) in stars): say.append(f"{w} {be(w)} off {names[t]}'s injury report.")
    side = lambda p: home if p > .5 else away
    pct = lambda p, t: whole(p) if t == home else 100 - whole(p)
    a, b = side(was), side(now)
    if a != b: say.append(f"Our number now leans to {names[b]}, {pct(now, b)}%. It was {names[a]}, {pct(was, a)}%.")
    elif pct(was, a) == pct(now, a): say.append(f"Our number on {names[a]} stays at {pct(now, a)}%.")
    else: say.append(f"Our number on {names[a]} goes from {pct(was, a)}% to {pct(now, a)}%.")
    return "Update: " + " ".join(say)


# ---------------------------------------------------------------- the sports
class NBA:
    sport = "nba"

    def __init__(self, day):
        import models, predict, teams
        self.day, self.M, self.P = day, models, predict
        self.espn = {v: k for k, v in teams.ESPN_ABBR.items() if k in set(models.GAMES.home)}
        pb = models.PB[models.PB.game_id.map(models.GAMES.set_index("game_id").date_et) < day].copy()
        import pandas as pd
        pb["PTS"] = pd.to_numeric(pb.PTS, errors="coerce").fillna(0); last = pb.drop_duplicates("player_id", keep="last").set_index("player_id").team
        s = pb.groupby(["player_id", "name"]).PTS.sum().reset_index(); s["team"] = s.player_id.map(last)
        self.stars = {(t, LC.key(n)) for t, x in s.groupby("team") for n in x.nlargest(3, "PTS")["name"]}

    def page(self): return ROOT / f"nba/data/tonight/nba_{self.day}.json", ROOT / f"graphics/posted/{self.day}-nba-tonight.json"
    def team(self, ab): return self.espn.get(ab, ab)
    def saved(self): f = ROOT / f"nba/data/injuries_{self.day}.json"; return dict(injuries=json.loads(f.read_text()), goalies={}) if f.exists() else None

    def report(self):
        sys.path.insert(0, str(ROOT / "scripts"))
        import rebuild_nba_tonight as R
        rep = R.report()
        return rep and dict(injuries=rep, goalies={})

    def numbers(self, games, rep):
        M = self.M
        return {(a, h): self.P.predict(h, a, self.day, b2b=[t for t in (h, a) if M.back_to_back(t, self.day)], inj=rep["injuries"])["p_home"] for a, h in games}


class NHL:
    sport = "nhl"

    def __init__(self, day, replay=False):
        import news, pregame_v3, pandas as pd
        self.day, self.N, self.V = day, news, pregame_v3
        news.MAX_AGE_MIN = 5
        B = pregame_v3.build(); G, LU = B["G"], B["LU"]
        if replay:                          # a past day, as it stood that morning
            G = G.copy(); G.loc[G.day >= pd.Timestamp(day), "hw"] = float("nan")
            B["G"], B["LU"] = G, LU[LU.game_id.isin(G[G.day < pd.Timestamp(day)].gid)]
        pregame_v3._B["B"] = B
        P = pd.read_csv(pregame_v3.DATA / "players.csv").set_index("player_id").name; back = {v: k for k, v in {**pregame_v3.REV, "UTA": 68}.items()}
        now = G[(G.day < pd.Timestamp(day)) & G.hw.notna()]; x = B["LU"]; x = x[x.game_id.isin(now[now.season == now.season.max()].gid) & (x.pos != "G")]
        s = x.assign(pts=x.goals + x.assists).groupby("player_id").agg(pts=("pts", "sum"), team=("team_id", "last")).reset_index()
        self.stars = {(back.get(t), LC.key(P.get(i, ""))) for t, y in s.groupby("team") for i in y.nlargest(3, "pts").player_id}

    def page(self): return ROOT / f"data/tonight/nhl_{self.day}.json", ROOT / f"graphics/posted/{self.day}-tonight.json"
    def team(self, ab): return ab
    def saved(self): f = self.N.SAVED / f"news_{self.day}.json"; return json.loads(f.read_text()) if f.exists() else None
    def report(self): return self.N.fetch_report(self.day)

    def newer(self):
        """{(away, home): (home win chance, the lineup it was drawn from or None)} on game previews already posted: newer than the Tonight page's."""
        out = {}
        for f in (ROOT / f"graphics/nhl/previews/{self.day}").glob("*.json"):
            d, m = json.loads(f.read_text()), ROOT / f"graphics/posted/nhl-preview-{f.stem}.json"
            if "@" not in str(d.get("game")) or not m.exists() or not any(json.loads(m.read_text()).get(k) for k in ("x", "bluesky")) or not d["facts"]["pick"]: continue
            a, h = d["game"].split("@"); t, p = d["facts"]["pick"].split(); x = int(p.strip("%")) / 100; out[(a, h)] = (x if t == h else 1 - x, d["facts"].get("lineup"))
        return out

    def numbers(self, games, rep):
        self.N.load_report = lambda date, fetch=True: rep     # the model reads exactly the report we compared
        p, _ = self.V.slate(self.day, list(games))
        return {(a, h): p[f"{a}@{h}"] for a, h in games}


class NFL:
    sport, stars = "nfl", set()

    def __init__(self, day):
        self.day, self.base = day, {}
        f = sorted((ROOT / "graphics/nfl/weekly").glob("nfl_schedule_*.json"))
        self.f = f[-1] if f else None
        for g in json.loads(self.f.read_text())["cards"]["games"] if f else []:
            if g["date"] == day: self.base[(g["away"], g["home"])] = g["p"] if g["pick"] == g["home"] else 1 - g["p"]
        import csv
        self.qb = {}
        for r in csv.DictReader(open(ROOT / "nfl/raw/games.csv")) if (ROOT / "nfl/raw/games.csv").exists() else []:
            if r["gameday"] == day: self.qb.update({r["away_team"]: r["away_qb_name"], r["home_team"]: r["home_qb_name"]})

    def report(self):
        import qb_starters as Q
        hurt = Q.feed()
        return dict(injuries=[dict(team=t, name=n, status=hurt[Q.key(n)]) for t, n in self.qb.items() if Q.key(n) in hurt], goalies={})

    def numbers(self, games, rep):
        """The posted number, less the flat rule for a listed starter now out."""
        out, Z = {}, statistics.NormalDist(); gone = {t for (t, _), s in groups(rep["injuries"]).items() if s == "out"}
        for a, h in games:
            m = SD_NFL * Z.inv_cdf(self.base[(a, h)]) + QB_PTS * ((a in gone) - (h in gone))
            out[(a, h)] = Z.cdf(m / SD_NFL)
        return out


def posted(s):
    """({(away, home): home win chance}, {names printed in the post}, {team: city}) from the sport's Tonight page; None until it has posted."""
    page, mark = s.page()
    if not (page.exists() and mark.exists() and any(json.loads(mark.read_text()).get(k) for k in ("x", "bluesky"))): return None
    raw = page.read_text(); P, C = {}, {}
    for g in json.loads(raw)["games"]:
        a, h = s.team(g["away"]["abbr"]), s.team(g["home"]["abbr"])
        if g.get("pct") is not None: P[(a, h)] = (g["pct"] if g["fav"] == "home" else 100 - g["pct"]) / 100
        C[a], C[h] = g["away"]["city"], g["home"]["city"]
    return P, LC.key(raw.replace("\\u2019", "'").encode().decode("unicode_escape", "ignore") if "\\u" in raw else raw), C


class Watch:
    """One sport's day: the last published number and the report behind it, for each game."""

    def __init__(self, s): self.s, self.pub, self.rep, self.seen, self.own, self.said, self.previewed = s, None, None, {}, 0, set(), set()

    def begin(self, rep):
        """The first look after the page posted. The page's own number is the published one."""
        if self.s.sport == "nfl": self.pub, self.words, self.city = dict(self.s.base), "", {t: t for g in self.s.base for t in g}
        else:
            got = posted(self.s)
            if not got: return False
            self.pub, self.words, self.city = got
        self.rep = {g: rep for g in self.pub}; return True

    def look(self, rep, now, starts):
        """Events since the last published number. starts: {(away, home): start time}."""
        out = []
        if self.pub is None and not self.begin(self.first(rep)): return out
        todo = {}
        for g, (p, used) in getattr(self.s, "newer", dict)().items():     # a preview went out since the page: compare with what it was drawn from, not with this look, or news in between is lost
            if g in self.pub and g not in self.previewed: self.previewed.add(g); self.pub[g] = p; self.rep[g] = used or self.rep[g]
        for g in self.pub:
            left = (starts[g] - now).total_seconds() / 60 if g in starts else None
            if left is None or left < QUIET_MIN: continue
            old = self.rep[g]; ch = news(old["injuries"], rep["injuries"], g)
            gk = [(t, old["goalies"][t]["name"], rep["goalies"][t]["name"]) for t in g if t in old["goalies"] and t in rep["goalies"]
                  and LC.key(old["goalies"][t]["name"]) != LC.key(rep["goalies"][t]["name"]) and rep["goalies"][t].get("confirmed")]   # a probable name can flip back: wait for confirmed
            new = [t for t in g if t in rep["goalies"] and t not in old["goalies"]]
            sig = json.dumps([ch, gk, new])
            if (ch or gk or new) and self.seen.get(g) != sig: todo[g] = (ch, gk, left); self.seen[g] = sig
        if not todo: return out
        P = self.s.numbers(list(todo), rep)
        for g, (ch, gk, left) in todo.items():
            was, p = self.pub[g], float(P[g])
            named = {LC.key(n) for _, n, *_ in ch if LC.key(n) in self.words}
            why = decide(self.s.sport, g, was, p, ch, gk, self.s.stars, named)
            why = [x for x in why if f"{'@'.join(g)}: {x}" not in self.said]; self.said.update(f"{'@'.join(g)}: {x}" for x in why)
            own = "pick changes" in why and abs(p - was) * 100 >= MOVE[self.s.sport] and self.own < OWN_A_DAY; self.own += own
            day = "tonight" if starts[g].hour >= 17 else "today"
            out.append(dict(at=now.isoformat(timespec="minutes"), sport=self.s.sport, game="@".join(g), minutes_to_start=round(left), was=round(was, 4), now=round(p, 4),
                            changed=ch, starters=gk, why=why, would=("own post" if own else "reply") if why else "nothing, next post uses it", text=text(g, was, p, ch, gk, self.city, day, self.s.stars) if why else ""))
            if why: self.pub[g], self.rep[g] = p, rep; self.seen.pop(g, None)
        return out

    def first(self, rep):
        """The report the page was drawn from, where we saved one; else what stands now."""
        return (getattr(self.s, "saved", lambda: None)() or rep)


# ---------------------------------------------------------------- running it
def save(day, sport, rows):
    LOG.mkdir(parents=True, exist_ok=True)
    with open(LOG / f"{day}-{sport}.jsonl", "a") as f:
        for r in rows: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    for r in rows: print(f"{r['at'][11:16]} {r['game']} {whole(r['was'])}% to {whole(r['now'])}% home: {r['would']}" + (f" ({'; '.join(r['why'])})\n      {r['text']}" if r["why"] else ""), flush=True)


def sh(*cmd): return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=300)


def pull(): return sh("git", "pull", "-q", "--rebase", "--autostash", "origin", "main").returncode == 0


def commit(day, sport):
    """Saved on main so Eric's list and the nightly count can read it. A record that did not push goes with the next look."""
    f = f"social/news_watch/{day}-{sport}.jsonl"
    if not (ROOT / f).exists(): return
    sh("git", "add", f)
    if sh("git", "diff", "--cached", "--quiet").returncode: sh("git", "commit", "-qm", f"News watch {sport} {day} (silent, posts nothing) [skip ci]")
    for n in range(3):
        if not sh("git", "log", "--oneline", "origin/main..HEAD").stdout.strip(): return
        if pull() and sh("git", "push", "-q", "origin", "HEAD:main").returncode == 0: return
        time.sleep(5)
    print("::warning::news watch: the record was not pushed; the next look tries again", flush=True)


def resume(w, day):
    """After a restart: the last update we would have posted is the published number again."""
    f = LOG / f"{day}-{w.s.sport}.jsonl"
    for r in (json.loads(x) for x in f.read_text().splitlines()) if f.exists() else []:
        g = tuple(r["game"].split("@"))
        if r["why"] and g in w.pub: w.pub[g] = r["now"]; w.own += r["would"] == "own post"; w.said.update(f"{r['game']}: {x}" for x in r["why"])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("sport", choices=list(SPORTS)); ap.add_argument("--once", action="store_true"); ap.add_argument("--replay"); a = ap.parse_args()
    sys.path.insert(0, str(ROOT / FOLDER[a.sport]))
    if a.replay: return replay(a.sport, a.replay)
    day, began, w, bad = str(dt.datetime.now(LC.ET).date()), time.time(), None, 0
    while True:
        now = dt.datetime.now(LC.ET); LC._SEEN.clear()
        if not a.once: pull()                    # today's page and its posted record
        try:
            games = [g for g in LC.board(a.sport, day) if not (g["done"] or g["live"] or g["tbd"])]
            if not games: print("no game left to start today: done"); return
            if (min(g["start"] for g in games) - now).total_seconds() <= WAIT_H * 3600:
                w = w or Watch(SPORTS[a.sport](day)); rep = w.s.report()
                if not rep or not (rep["injuries"] or a.sport == "nfl"): raise RuntimeError("the injury report did not answer")
                if w.pub is None and w.begin(w.first(rep)): resume(w, day)
                if w.pub is not None: save(day, a.sport, w.look(rep, now, {(g["away"], g["home"]): g["start"] for g in games}))
                else: print(f"{now:%H:%M} the page has not posted yet", flush=True)
            bad = 0
        except Exception as e:  # noqa: BLE001  a source that is down is tried again at the next look
            bad += 1; print(f"::warning::{now:%H:%M} {type(e).__name__}: {str(e)[:200]} ({bad} looks in a row)", flush=True)
        if a.once: return bad
        commit(day, a.sport)
        if bad >= GIVE_UP: return bad            # Jan 1 2027: the NHL watch failed at every look for an hour and the run still looked healthy
        if time.time() - began > STOP_H * 3600: print("time is up: the next start takes over"); return
        time.sleep(TICK)


def replay(sport, day):
    """Past reports from git, oldest first, against the page that was posted that day."""
    path = {"nba": f"nba/data/injuries_{day}.json", "nhl": f"nhl/game/data/news/news_{day}.json"}[sport]
    s = NHL(day, replay=True) if sport == "nhl" else NBA(day); w, snaps = Watch(s), []
    for ln in sh("git", "log", "--reverse", "--format=%h %cI", "--", path).stdout.splitlines():
        h, t = ln.split(); d = json.loads(sh("git", "show", f"{h}:{path}").stdout)
        snaps.append((dt.datetime.fromisoformat(t).astimezone(LC.ET), dict(injuries=d, goalies={}) if sport == "nba" else d))
    if not snaps or not posted(s): print(sport, day, "nothing saved"); return
    s.newer = dict                              # every preview of a past day is already out
    s.saved = lambda: snaps[0][1]               # the first report of the day, and its numbers, stand for the page's
    w.begin(snaps[0][1]); w.pub = {g: float(p) for g, p in s.numbers(list(w.pub), snaps[0][1]).items()}
    starts = {g: dt.datetime.fromisoformat(f"{day}T23:59").replace(tzinfo=LC.ET) for g in w.pub}
    print(f"{sport} {day}: {len(snaps)} reports, {len(starts)} games")
    for t, rep in snaps[1:]:
        for r in w.look(rep, t, starts): print(" ", r["at"][11:16], r["game"], f"{r['was']:.3f} to {r['now']:.3f}", r["would"], r["why"], r["text"])


SPORTS = {"nba": NBA, "nhl": NHL, "nfl": NFL}
if __name__ == "__main__":
    sys.exit(1 if main() else 0)
