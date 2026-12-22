"""Walk-forward record of the house picks (the Fine Print line from sim.py's ratings).

Each week is picked with ratings fit only on games finished before that week (plus last season's carryover),
so no pick ever sees its own result. Availability (injuries, absences, the listed starting quarterback) enters through
sim.expected_margins, the same function sim.run uses, with the reports and rosters a Wednesday run would have. Straight up = sign of our expected margin; against the spread = our line vs
spread_line in the nflverse schedule file (positive = home favored), using our line rounded to the half point we print.
Ties and pushes are counted apart; a game where our printed line equals the market line has no ATS pick.

    python nfl/pick_record.py                 # this season, every finished week
    python nfl/pick_record.py --seasons 2021-2025 --no-carry   # compare without the carryover
    python nfl/pick_record.py --ledger        # the posted record (frozen picks), as the Wednesday preview prints it

The posted record (Model Reviewer finding 6, Dec 12 2026) is graded from a ledger of frozen picks, never recomputed
with today's model: a model change must not rewrite picks already posted. The ledger is data/pick_ledger_<season>.csv
and nothing else (ledger() reads only that file). It is write-once by week (re-review finding 1, Dec 12 2026):
  * Weeks before the preview launched (2026 Weeks 1-13) are a backtest of the model as it stood at launch (ratings
    only, no quarterback adjustment; each week from earlier games only), marked "backtest". They reproduce the record
    printed on Dec 9: 118-74 and 93-83-7 through Week 13.
  * Week 14 (Dec 9) was posted before the preview's JSON carried its lines; its rows were read off the final posted
    graphic (17:26 UTC) and are marked "posted".
  * Every later week is locked the first time a preview of it goes out live. A live post is told apart from a dry run
    or a local render by its marker: social/post.py writes graphics/posted/<date>-nfl-schedule.json only in live mode
    and only once a platform returned a post URL, and the posting workflow commits the marker together with the JSON
    it posted (weekly.py's "posted_picks"). lock_posted() reads that JSON as of the commit that first added the
    marker (git history; the working tree only when the marker is not committed yet or the clone has no history) and
    appends the week's rows. A week already in the file is never touched again: a repost, a re-render of a posted
    date, a repost after Thursday's game or a run with sim.AVAIL on change the JSON, not the ledger.
  * Who locks: the "NFL pick ledger" workflow (.github/workflows/nfl-ledger.yml) after every run of the posting
    workflow, and weekly.py before it prints a record (a backstop, so the Wednesday record never misses a posted
    week). To correct a locked week, edit the CSV by hand with Eric's OK; no script rewrites a locked week.
  Straight up grades the team we named as the modeled winner. Against the spread, Weeks 1-14 grade our printed half-point
  line against the market line printed beside it (no pick when they are equal). From Week 15 on, the posted score pick is
  graded against the closing line, the same as Model vs Eric: The Scorecard (grade(), Eric, Dec 22 2026).

    python nfl/pick_record.py --lock          # lock every live-posted week not yet in the ledger
    python nfl/pick_record.py --lock --dry    # say what would be locked; write nothing
"""
import argparse, json, os, pathlib, subprocess, sys
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
SEED = ROOT / "data/pick_ledger_{season}.csv"
WEEKLY, POSTED = REPO / "graphics/nfl/weekly", REPO / "graphics/posted"
LEDGER_COLS = ["season", "week", "game_id", "away", "home", "pick", "win_pct", "our_line", "market_line", "source", "model", "posted"]
sys.path.insert(0, str(ROOT))
import sim as S  # noqa: E402


def picks(G, season, carry=True, qb=True, avail="auto"):
    """qb=False: no availability at all (ratings and rest only). avail: "auto" (the availability model when sim.AVAIL is
    on and its data loads, as in sim.run; otherwise the flat rule, with a printed warning), an (Avail, params) pair, or
    None for the flat quarterback rule. Each week sees the injury reports and rosters of earlier weeks only
    (info_max = w - 1: what the Wednesday preview knows, since game designations come out on Friday) and the listed
    starting quarterbacks, through sim.expected_margins, the function sim.run uses."""
    g = G[(G.season == season) & (G.game_type == "REG") & G.home_score.notna() & G.away_score.notna()]
    if isinstance(avail, str):
        avail, status = S.load_availability(season) if (S.AVAIL and qb) else (None, "off")
        if avail is None and S.AVAIL and qb: print(f"WARNING pick record: player availability {status}; flat quarterback rule")
    rows = []
    for w in sorted(g.week.unique()):
        done, left = g[g.week < w], g[g.week == w]
        if qb:
            E = S.expected_margins(G, season, done, left, avail, info_max=w - 1, carry=carry)
        else:
            E = S.expected_margins(G, season, done.assign(home_qb_id=None, away_qb_id=None), left.assign(home_qb_id=None, away_qb_id=None), None, carry=carry)
        for k, x in enumerate(left.itertuples()):
            rows.append({"season": season, "week": int(w), "away": x.away_team, "home": x.home_team, "line": round(float(E["m"][k]), 2),
                         "spread": x.spread_line, "result": x.home_score - x.away_score})
    return pd.DataFrame(rows)


def half(x):
    """Our published line: always a whole or half point (Eric, Dec 9 2026)."""
    return np.round(np.asarray(x, float) * 2) / 2


def record(P):
    """Straight up: the side of our line. Against the spread: our printed half-point line vs the market line; when the two
    are the same number we have no side, so that game is left out."""
    su = P[P.result != 0]
    w = int(((su.line > 0) == (su.result > 0)).sum())
    P = P.assign(line_h=half(P.line))
    a = P[P.spread.notna() & (P.line_h != P.spread)]
    c = a.result - a.spread
    aw = int((((c > 0) & (a.line_h > a.spread)) | ((c < 0) & (a.line_h < a.spread))).sum()); push = int((c == 0).sum())
    al = len(a) - aw - push
    return {"games": len(P), "su": f"{w}-{len(su) - w}", "su_pct": round(w / max(len(su), 1), 3),
            "ats": f"{aw}-{al}-{push}", "ats_pct": round(aw / max(aw + al, 1), 3),
            "margin_rmse": round(float(np.sqrt(((P.line - P.result) ** 2).mean())), 2)}


def ledger(season, seed=None):
    """Frozen picks for the season: data/pick_ledger_<season>.csv, as written by lock_week (no JSON is read here, so
    no render can move a pick). our_line and market_line are home-side points as printed (positive = home favored);
    pick is the team named."""
    seed = pathlib.Path(seed or str(SEED).format(season=season))
    rows = pd.read_csv(seed) if seed.exists() else pd.DataFrame(columns=LEDGER_COLS)
    return rows[LEDGER_COLS].sort_values(["week", "game_id"], kind="stable").reset_index(drop=True)


def lock_week(season, picks, date, path=None, dry=False, have=None):
    """Append the posted picks of each week in `picks` (rows of weekly.py's "posted_picks") that the ledger does not hold
    yet, marked source "posted" and posted=<date>. A week already in the file (or in `have`) is left exactly as it is,
    byte for byte: the file is only ever appended to. dry=True writes nothing. Returns the rows added (or that would be)."""
    path = pathlib.Path(path or str(SEED).format(season=season))
    x = pd.DataFrame(picks)
    if x.empty: return x
    x = x[x.season == season]
    have = set(have or ()) | (set(pd.read_csv(path, usecols=["week"]).week.astype(int)) if path.exists() else set())
    new = x[~x.week.astype(int).isin(have)]
    if new.empty: return new
    if new.game_id.duplicated().any(): raise ValueError(f"posted picks for {date} list a game twice")
    new = new.assign(source="posted", posted=date)
    for c in LEDGER_COLS:
        if c not in new: new[c] = np.nan
    new = new[LEDGER_COLS].reset_index(drop=True)
    if dry: return new
    old = path.read_bytes() if path.exists() else b""
    body = new.to_csv(index=False, header=not old, lineterminator="\n").encode()
    if old and not old.endswith(b"\n"): old += b"\n"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(old + body)
    assert tmp.read_bytes().startswith(old)   # earlier rows unchanged
    os.replace(tmp, path)
    return new


def _git(repo, *args):
    """stdout of a read-only git command in `repo`, or None when git or the history is not there."""
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.decode() if r.returncode == 0 else None


def _live(marker):
    """A marker counts as a live post only when a platform returned a post URL (post.py writes it only in live mode)."""
    try:
        d = json.loads(marker) if isinstance(marker, (str, bytes)) else marker
    except ValueError:
        return False
    return isinstance(d, dict) and any(isinstance(d.get(k), str) and d[k].startswith("http") for k in ("x", "bluesky"))


def posted_previews(weekly_dir=WEEKLY, posted_dir=POSTED, repo=REPO, use_git=True):
    """[(date, first-posted time or "", JSON dict as posted, where it was read)] for every live-posted NFL preview, in
    the order they first went out. With full git history, each preview's JSON is read as of the first commit in which
    its marker holds a post URL (the posting workflow commits the two together), so a later re-render or repost of that date in
    the working tree, or a later commit of one, is never read. A marker not yet committed (a post made from this
    clone) reads the working-tree JSON. Without history (no git, or a shallow clone, where the oldest commit would
    look like the first post of everything) only the working tree is read."""
    weekly_dir, posted_dir, repo = pathlib.Path(weekly_dir), pathlib.Path(posted_dir), pathlib.Path(repo)
    out, seen = [], set()
    hist = use_git and _git(repo, "rev-parse", "--is-shallow-repository") == "false\n"
    if hist:
        try:
            rp, rw = posted_dir.resolve().relative_to(repo.resolve()), weekly_dir.resolve().relative_to(repo.resolve())
        except ValueError:
            hist = False
    if hist:
        log = _git(repo, "log", "--reverse", "--diff-filter=AM", "--format=@%H %cI", "--name-only", "--",
                   f"{rp.as_posix()}/*-nfl-schedule.json") or ""
        sha = when = None
        for line in log.splitlines():
            if line.startswith("@"):
                sha, when = line[1:].split(" ", 1); continue
            name = pathlib.PurePosixPath(line.strip()).name
            if not name.endswith("-nfl-schedule.json"): continue
            date = name[:10]
            if date in seen: continue
            mk = _git(repo, "show", f"{sha}:{rp.as_posix()}/{name}")
            if not _live(mk): continue   # an empty or test marker: no post went out yet
            seen.add(date)
            js = _git(repo, "show", f"{sha}:{rw.as_posix()}/nfl_schedule_{date}.json")
            out.append((date, when, json.loads(js) if js else None, f"git {sha[:7]}"))
    for m in sorted(posted_dir.glob("*-nfl-schedule.json")):
        date = m.name[:10]
        if date in seen or not _live(m.read_text()): continue
        f = weekly_dir / f"nfl_schedule_{date}.json"
        out.append((date, "", json.loads(f.read_text()) if f.exists() else None, "working tree"))
    return out


def lock_posted(season, path=None, weekly_dir=WEEKLY, posted_dir=POSTED, repo=REPO, use_git=True, dry=False, quiet=False):
    """Lock every live-posted week of the season that the ledger does not hold yet (lock_week), oldest post first.
    dry=True writes nothing (weekly.py uses it, so a render never changes a tracked file). Returns {date: rows added}.
    Prints a WARNING for a posted preview whose JSON cannot be read."""
    done, have = {}, set()
    for date, when, js, src in posted_previews(weekly_dir, posted_dir, repo, use_git):
        pk = (js or {}).get("posted_picks")
        if not pk:
            if js is None and not quiet: print(f"WARNING pick ledger: preview {date} went out but its JSON is missing ({src})")
            continue   # previews before Dec 12 2026 carry no lines (Week 14 is in the file from the graphic)
        rows = lock_week(season, pk, date, path, dry, have)
        if len(rows):
            done[date] = rows; wk = sorted(int(w) for w in rows.week.unique()); have |= set(wk)
            if not quiet: print(f"pick ledger: {'not yet locked:' if dry else 'locked'} Week {', '.join(map(str, wk))} from the {date} preview ({src})")
    return done


SCORE_GRADED_FROM = {2026: 15}   # first week whose posted score picks are on file


def spread_result(margin, line, result):
    """One rule for every spread grade we print (Eric, Dec 22 2026: the model's record must read the same everywhere).
    margin: home margin of a predicted score. line: closing spread (positive = home favored). result: home margin of the final.
    'W', 'L', 'P' (push), or '' when the predicted score lands on the line and takes no side."""
    if margin == line: return ""
    if result == line: return "P"
    return "W" if (result > line) == (margin > line) else "L"


def grade(L, G):
    """Join the frozen picks to final scores: columns result (home minus away), su (1 right, 0 wrong, NaN tie or not
    played), ats ('W', 'L', 'P', or '' for no pick or not played). Spread: from SCORE_GRADED_FROM on, the posted score pick
    against the closing line (spread_result), the same grade as Model vs Eric: The Scorecard. Earlier weeks have no score
    picks on file, so they keep the printed line against the market line shown beside it."""
    from eric_picks import model_score_pick
    res = G.set_index("game_id")[["home_score", "away_score"]]
    L = L.join(res, on="game_id")
    L["result"] = L.home_score - L.away_score
    won = np.where(L.result > 0, L.home, np.where(L.result < 0, L.away, ""))
    L["su"] = np.where(L.result.isna() | (L.result == 0), np.nan, (L.pick == won).astype(float))
    c = L.result - L.market_line; side = np.sign(L.our_line - L.market_line)
    L["ats"] = np.where(L.result.isna() | L.market_line.isna() | (side == 0), "", np.where(c == 0, "P", np.where(np.sign(c) == side, "W", "L")))
    if "season" in L and "spread_line" in G:
        close = G.set_index("game_id").spread_line
        for i, x in L.iterrows():
            if x.week < SCORE_GRADED_FROM.get(x.season, 0) or pd.isna(x.result): continue
            p = model_score_pick(x.game_id, x.season)
            if p and pd.notna(close.get(x.game_id)):
                L.loc[i, "ats"] = spread_result((p[1] - p[3]) * (1 if p[0] == x.home else -1), close[x.game_id], x.result)
    return L


def ledger_record(L):
    """Record of graded ledger rows, in the format record() returns."""
    L = L[L.result.notna()]
    su = L[L.su.notna()]; w = int(su.su.sum())
    a = L[L.ats != ""]; aw, al, push = int((a.ats == "W").sum()), int((a.ats == "L").sum()), int((a.ats == "P").sum())
    return {"games": len(L), "su": f"{w}-{len(su) - w}", "su_pct": round(w / max(len(su), 1), 3),
            "ats": f"{aw}-{al}-{push}", "ats_pct": round(aw / max(aw + al, 1), 3)}


def posted_record(G, season, before_week, pending=True):
    """The record the Wednesday preview prints: frozen picks of every finished week before `before_week`, the latest of
    those weeks on its own, and the weeks that are a backtest (before launch) rather than posted picks. pending=True
    also counts live-posted weeks not locked into the file yet (lock_posted, dry), without writing the file."""
    L = ledger(season)
    if pending:   # posted weeks the ledger workflow has not locked yet: the same rows it will lock, read without writing
        add = lock_posted(season, dry=True)
        if add: L = pd.concat([L, *add.values()], ignore_index=True)
    L = grade(L, G)
    L = L[(L.week < before_week) & L.result.notna()]
    if L.empty: return None
    last = int(L.week.max()); bt = sorted(int(w) for w in L[L.source == "backtest"].week.unique())
    return {"through": last, "all": ledger_record(L), "last": ledger_record(L[L.week == last]),
            "backtest_weeks": [bt[0], bt[-1]] if bt else None,
            "posted_weeks": sorted(int(w) for w in L[L.source == "posted"].week.unique())}


def seed_backtest(G, season, through_week, model="ratings only, no quarterback adjustment (the model at launch, Dec 9 2026)"):
    """Rows for the weeks before launch: the walk-forward picks of the model as it stood at launch."""
    P = picks(G, season, True, False, None); P = P[P.week <= through_week]
    gid = G[(G.season == season) & (G.game_type == "REG")].set_index(["week", "away_team", "home_team"]).game_id
    return pd.DataFrame({"season": season, "week": P.week, "game_id": [gid[(w, a, h)] for w, a, h in zip(P.week, P.away, P.home)],
                         "away": P.away, "home": P.home, "pick": np.where(P.line > 0, P.home, P.away), "win_pct": np.nan,
                         "our_line": half(P.line), "market_line": P.spread, "source": "backtest", "model": model, "posted": ""})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", default=str(ROOT / "raw/games.csv"))
    ap.add_argument("--seasons", default="2026")
    ap.add_argument("--no-carry", action="store_true")
    ap.add_argument("--no-qb", action="store_true", help="no availability adjustment at all (the line before Dec 9 2026)")
    ap.add_argument("--flat-qb", action="store_true", help="the flat quarterback rule (what posts while the availability model is in shadow)")
    ap.add_argument("--ledger", action="store_true", help="the posted record from the frozen picks (what the preview prints)")
    ap.add_argument("--lock", action="store_true", help="lock every live-posted week not yet in the ledger (write-once)")
    ap.add_argument("--dry", action="store_true", help="with --lock: say what would be locked, write nothing")
    a = ap.parse_args()
    if a.lock:
        r = lock_posted(int(a.seasons.partition("-")[0]), dry=a.dry)
        if not r: print("pick ledger: nothing to lock")
        sys.exit(0)
    lo, _, hi = a.seasons.partition("-")
    G = pd.read_csv(a.games, low_memory=False)
    if a.ledger:
        L = grade(ledger(int(lo)), G)
        for src, x in L[L.result.notna()].groupby("source"): print(src, "weeks", int(x.week.min()), "to", int(x.week.max()), ledger_record(x))
        print("all", ledger_record(L)); sys.exit(0)
    out = []
    for s in range(int(lo), int(hi or lo) + 1):
        av = None if (a.no_qb or a.flat_qb) else "auto"
        if av and s < int(G[G.home_score.notna()].season.max()):   # a finished season: its files never change
            import availability as AV
            AV.fetch([s - 1, s]); av = (AV.Avail([s - 1, s]), AV.load_params())
        out.append(picks(G, s, not a.no_carry, not a.no_qb, av))
    print(record(pd.concat(out)))
