"""Pregame news for the NHL win chance: who is out, who is back, and who starts in goal.
Review: docs/whitepapers/review/nhl-injuries.md. Terms: docs/data/SOURCES.md (NHL section).

Sources (all free, no key; fetched when the card or a preview builds, in GitHub Actions; the cloud sandbox can't reach
them):
  ESPN injury report   site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries. The same public feed and format the
                       NBA card has read since Dec 9 (nba/predict.py). Players marked out, on injured reserve or
                       suspended count as out; day-to-day players are left as the lineup has them. Credit "Data: ESPN".
  NHL rosters          api-web.nhle.com/v1/roster/{team}/current, so a player is only counted "back" if he is on the
                       team's roster again (not in the minors). Credit "Data: NHL".
  Starting goalies     ESPN scoreboard "probables", ON since Dec 28 2026 (Eric: "Starting goalie should be pulled from
                       expected starter sources ... Our model should not predict the starter"). Each carries a status,
                       "Confirmed" or not. The NHL game sheet stays off (GOALIES_NHL): it has no starter flag until play
                       starts. Format notes from Dec 12 follow (the
                       model-review workflow's "nhl-news-sample" job saves one). NHL game center boxscore: a goalie row
                       with starter=true once the game sheet is in; ESPN scoreboard: a "probables" entry for the goalie.
                       Daily Faceoff is not used: no terms page could be found, so it fails the terms check.

What it returns (news_for): {team abbr: dict(out=[player ids], back=[ids], goalies_out=[ids], starter=id or None,
starter_source=str, names={id: name})}, plus a status line the card prints. Everything fails soft: when a source
can't be reached, the result says so and the model falls back to the last lineup and the projected goalie.

Where it runs: the GitHub Actions job "news" in .github/workflows/nhl-daily-data.yml runs `python3 nhl/game/news.py`
at 11:30 AM and 5:30 PM ET and commits nhl/game/data/news/news_<date>.json: for each team, the NHL ids, names and
statuses of players the report lists out, and the NHL roster ids (for "back"). That file is all the cloud workspace
(which can't reach ESPN) and the tonight card see. ESPN's own text (injury comments) is never stored; raw responses
stay in data/external/nhl_news/ (gitignored). Preview runs in Actions fetch live first and use the file if ESPN fails.
"""
import datetime, json, pathlib, re, sys, time, unicodedata, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "external" / "nhl_news"
INJ_URL = "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries"
SCORE_URL = "https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates={ymd}"
NHL = "https://api-web.nhle.com/v1"
MAX_AGE_MIN = 60          # reuse a cached response for an hour
GOALIES_NHL = False       # turn on once the nhl-news-sample job shows boxscore starter flags before puck drop
GOALIES_ESPN = True       # format checked on real pregame samples Dec 12 and Dec 28 2026 (nhl/review/news_sample.py)

TEAM_NAMES = {
    "anaheim ducks": "ANA", "boston bruins": "BOS", "buffalo sabres": "BUF", "calgary flames": "CGY",
    "carolina hurricanes": "CAR", "chicago blackhawks": "CHI", "colorado avalanche": "COL", "columbus blue jackets": "CBJ",
    "dallas stars": "DAL", "detroit red wings": "DET", "edmonton oilers": "EDM", "florida panthers": "FLA",
    "los angeles kings": "LAK", "minnesota wild": "MIN", "montreal canadiens": "MTL", "nashville predators": "NSH",
    "new jersey devils": "NJD", "new york islanders": "NYI", "new york rangers": "NYR", "ottawa senators": "OTT",
    "philadelphia flyers": "PHI", "pittsburgh penguins": "PIT", "san jose sharks": "SJS", "seattle kraken": "SEA",
    "st louis blues": "STL", "tampa bay lightning": "TBL", "toronto maple leafs": "TOR", "utah mammoth": "UTA",
    "utah hockey club": "UTA", "vancouver canucks": "VAN", "vegas golden knights": "VGK", "washington capitals": "WSH",
    "winnipeg jets": "WPG",
}
ESPN_ABBR = {"NJ": "NJD", "SJ": "SJS", "TB": "TBL", "LA": "LAK", "UTAH": "UTA", "WSH": "WSH", "MON": "MTL"}
OUT_WORDS = ("out", "injured reserve", "ir", "ltir", "long term injured reserve", "suspension", "suspended")


def key(name):
    """Name as a matching key: accents, punctuation and case dropped, suffixes removed."""
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s.replace("-", " ").replace(".", " "))
    return " ".join(w for w in s.split() if w not in ("jr", "sr", "ii", "iii", "iv"))


def is_out(status):
    """True for a report status that means the player will not play: out, injured reserve, suspended. Day-to-day and
    questionable are not out (the lineup keeps whatever it had)."""
    s = key(status)
    return bool(s) and any(s == w or s.startswith(w + " ") or f" {w} " in f" {s} " for w in OUT_WORDS)


def _get(url, tag, fetch=True):
    """JSON from url, cached under data/external/nhl_news/<tag>.json for MAX_AGE_MIN minutes. None when unreachable."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{tag}.json"
    if f.exists() and (time.time() - f.stat().st_mtime < MAX_AGE_MIN * 60 or not fetch):
        try:
            return json.loads(f.read_text())
        except ValueError:
            pass
    if not fetch:
        return None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (fineprint-stats)"})
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.load(r)
    except Exception as e:  # noqa: BLE001
        print(f"news: {tag} unavailable ({type(e).__name__}: {e})", file=sys.stderr)
        return None
    f.write_text(json.dumps(d))
    return d


# ---------- parsers (pure functions; tests/test_nhl_news.py feeds them documented shapes) ----------
def parse_injuries(raw):
    """[{team, name, status, detail, espn_id}] from ESPN's injuries feed: {"injuries": [{"displayName": team name,
    "injuries": [{"status": ..., "athlete": {"displayName": ..., "team": {"abbreviation": ...}}, ...}]}]}.
    Unknown teams are skipped; a block without a team name falls back to the athlete's team abbreviation."""
    out = []
    for blk in (raw or {}).get("injuries", []) or []:
        team = TEAM_NAMES.get(key(blk.get("displayName", "")))
        for i in blk.get("injuries", []) or []:
            a = i.get("athlete") or {}
            t = team
            if not t:
                ab = str(((a.get("team") or {}).get("abbreviation")) or "").upper()
                t = ESPN_ABBR.get(ab, ab if ab in TEAM_NAMES.values() else None)
            if not t or not a.get("displayName"):
                continue
            status = i.get("status") or ((i.get("type") or {}).get("description")) or ""
            fant = (((i.get("details") or {}).get("fantasyStatus")) or {}).get("description", "")
            out.append(dict(team=t, name=a["displayName"], status=str(status), fantasy=str(fant),
                            detail=str(i.get("shortComment") or "")[:140], espn_id=str(a.get("id") or "")))
    return out


def parse_roster(raw):
    """{player id: (full name, position code)} from api-web /v1/roster/{team}/current
    ({"forwards": [{"id", "firstName": {"default"}, "lastName": {"default"}, "positionCode"}], "defensemen": [...], "goalies": [...]})."""
    out = {}
    for grp in ("forwards", "defensemen", "goalies"):
        for p in (raw or {}).get(grp, []) or []:
            try:
                pid = int(p.get("id"))
            except (TypeError, ValueError):
                continue
            nm = f'{(p.get("firstName") or {}).get("default", "")} {(p.get("lastName") or {}).get("default", "")}'.strip()
            out[pid] = (nm, p.get("positionCode", ""))
    return out


def parse_nhl_starters(box):
    """{team id: goalie id} from a game-center boxscore, only for teams with exactly one goalie flagged starter."""
    out = {}
    for side in ("homeTeam", "awayTeam"):
        tid = (box.get(side) or {}).get("id")
        gs = [g for g in (((box.get("playerByGameStats") or {}).get(side) or {}).get("goalies") or []) if g.get("starter")]
        if tid and len(gs) == 1 and gs[0].get("playerId"):
            out[int(tid)] = int(gs[0]["playerId"])
    return out


def parse_espn_probables(raw):
    """{team abbr: {"name", "confirmed"}} from ESPN's scoreboard: events[].competitions[].competitors[].probables[], the
    entry named probableStartingGoalie. "confirmed" is True only when its status type says so."""
    out = {}
    for ev in (raw or {}).get("events", []) or []:
        for comp in ev.get("competitions", []) or []:
            for c in comp.get("competitors", []) or []:
                ab = str(((c.get("team") or {}).get("abbreviation")) or "").upper()
                ab = ESPN_ABBR.get(ab, ab)
                for pr in c.get("probables", []) or []:
                    if "goal" in key(pr.get("name", "") + " " + pr.get("displayName", "")):
                        nm = (pr.get("athlete") or {}).get("displayName")
                        if nm and ab: out[ab] = dict(name=nm, confirmed=key((pr.get("status") or {}).get("type") or "") == "confirmed")
    return out


# ---------- matching ----------
# Two players with one name on one team, as ESPN tells them apart. Without this neither matched, so the center's injured
# reserve listing was dropped without a word (found Jan 1 2027). Vancouver: the center (8480012) and the defenseman (8483678).
SAME_NAME = {(23, "elias pettersson"): 8480012, (23, "elias n pettersson"): 8483678}


def match(team_id, name, people):
    """NHL player id for a report name on one team. people: {id: (full name, team ids he played for this season)}.
    Exact key on the team first, then last name + first initial on the team; None when ambiguous or unknown."""
    k = key(name)
    if (team_id, k) in SAME_NAME: return SAME_NAME[(team_id, k)]
    mine = {pid: key(nm) for pid, (nm, teams) in people.items() if team_id in teams}
    hit = [pid for pid, nk in mine.items() if nk == k]
    if len(hit) == 1: return hit[0]
    parts = k.split()
    if len(parts) >= 2:
        hit = [pid for pid, nk in mine.items() if nk.split()[-1:] == parts[-1:] and nk[:1] == parts[0][:1]]
        if len(hit) == 1: return hit[0]
    return None


MIN_ROSTER = 20   # a shorter list is a broken answer, not a roster
SAVED = ROOT / "nhl" / "game" / "data" / "news"
TEAMS = sorted(set(TEAM_NAMES.values()))


def fetch_report(date, fetch=True):
    """The day's report from the live sources: {fetched_utc, source, injuries: [{team, name, status, fantasy}],
    rosters: {abbr: [ids]}}; None when ESPN's report can't be had."""
    inj = parse_injuries(_get(INJ_URL, f"injuries_{date}", fetch))
    rosters, keepers = {}, {}
    for t in TEAMS:
        r = parse_roster(_get(f"{NHL}/roster/{t}/current", f"roster_{t}_{date}", fetch))
        if r and len(r) >= MIN_ROSTER: rosters[t], keepers[t] = sorted(r), {str(p): nm for p, (nm, pos) in r.items() if pos == "G"}
    board = _get(SCORE_URL.format(ymd=date.replace("-", "")), f"scoreboard_{date}", fetch) if GOALIES_ESPN else None
    goalies, read = parse_espn_probables(board) if board else {}, bool(board)
    if not read and (SAVED / f"news_{date}.json").exists():   # the scoreboard did not answer: the morning pull's starters stand in, and say so
        goalies = json.loads((SAVED / f"news_{date}.json").read_text()).get("goalies") or {}
    if not inj and not goalies: return None
    if (SAVED / f"news_{date}.json").exists():   # a team whose roster did not answer keeps the day's earlier pull
        rosters = {**(json.loads((SAVED / f"news_{date}.json").read_text()).get("rosters") or {}), **rosters}
    injuries, src = [{k: r[k] for k in ("team", "name", "status", "fantasy")} for r in inj], "ESPN injury report"
    if not inj:   # the report did not answer: the day's earlier pull stands in, and says so
        f = SAVED / f"news_{date}.json"; old = json.loads(f.read_text()) if f.exists() else {}
        injuries = old.get("injuries") or []
        src = "ESPN injury report (earlier pull)" if injuries else "injury report unavailable"
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    at = now if inj else (old.get("injuries_utc") or old.get("fetched_utc")) if injuries else None   # when the injury list itself was read
    return dict(date=date, fetched_utc=now, injuries_utc=at, injuries_read=bool(inj), source=src + "; ESPN probable starters; NHL rosters",
                injuries=injuries, rosters=rosters,
                goalies=goalies, goalies_read=read, roster_goalies=keepers)


def readable(rep):
    """True when both the injury report and the published starters were read just now, not taken from an earlier pull."""
    return bool(rep and rep.get("injuries_read") and rep.get("goalies_read"))


def load_report(date, fetch=True):
    """Live report when reachable (fetch=True), else the committed nhl/game/data/news/news_<date>.json, else None."""
    rep = fetch_report(date, fetch) if fetch else None
    if rep is None and (SAVED / f"news_{date}.json").exists():
        rep = json.loads((SAVED / f"news_{date}.json").read_text())
        rep["source"] += " (saved by the news pull)"; rep["injuries_read"] = False
    return rep


def news_for(date, games, LU, G, fetch=True):
    """News for (away, home) abbreviation pairs on date (YYYY-MM-DD). LU, G: pregame_v3's lineups and games.
    Returns (by team abbr, status text). Empty dicts with a status saying why when the report can't be had."""
    import pandas as pd
    from pregame_v3 import REV, DATA
    ids = {**REV, "UTA": 68}
    teams = sorted({t for g in games for t in g})
    P = pd.read_csv(DATA / "players.csv")
    season = int(G[G.day == pd.Timestamp(date)].season.max()) if (G.day == pd.Timestamp(date)).any() else int(G.season.max())
    cur = LU[LU.game_id.isin(G[G.season == season].gid)]
    played = cur.groupby("player_id").team_id.agg(lambda s: set(s)).to_dict()
    names = dict(zip(P.player_id, P.name))
    people = {pid: (names.get(pid, ""), tm) for pid, tm in played.items()}
    rep = load_report(date, fetch)
    if rep is None:
        return {}, "injury report unavailable: tonight's lineups are last game's, no starting goalies"
    inj = rep["injuries"]
    by = {t: dict(out=[], back=[], goalies_out=[], off=[], doubtful=[], starter=None, starter_name=None, starter_confirmed=False, names={}, unmatched=[]) for t in teams}
    for r in inj:
        if r["team"] not in by: continue
        if not (is_out(r["status"]) or is_out(r["fantasy"])):      # day-to-day: keeps his place if he dressed last game, never fills in for someone else
            pid = match(ids[r["team"]], r["name"], people)
            if pid is not None: by[r["team"]]["doubtful"].append(pid)
            continue
        pid = match(ids[r["team"]], r["name"], people)
        if pid is None:
            by[r["team"]]["unmatched"].append(r["name"]); continue
        isg = (cur[cur.player_id == pid].pos == "G").any()
        by[r["team"]]["goalies_out" if isg else "out"].append(pid)
        by[r["team"]]["names"][pid] = names.get(pid, r["name"])
    # back: dressed for the team this season, missed its last game without being listed a scratch (injured reserve or
    # minors), not on today's report, and on the NHL roster today
    sc = pd.concat([pd.read_csv(f) for f in sorted(DATA.glob("scratches_*.csv.gz"))[-1:]], ignore_index=True)
    reported = {match(ids[r["team"]], r["name"], people) for r in inj if r["team"] in by}
    for t in teams:
        tid = ids[t]
        past = G[((G.h == tid) | (G.a == tid)) & G.hw.notna() & (G.day < pd.Timestamp(date)) & (G.season == season)]
        if past.empty: continue
        lg = int(past.gid.iloc[-1])
        last = set(cur[(cur.game_id == lg) & (cur.team_id == tid)].player_id)
        scr = set(sc[(sc.game_id == lg) & (sc.team_id == tid)].player_id)
        roster = set(rep.get("rosters", {}).get(t, []))
        if not roster: continue                  # no roster, nobody counted back (the last lineup stands)
        mine = set(cur[(cur.team_id == tid) & (cur.pos != "G")].player_id)
        by[t]["goalies_off"] = sorted(set(cur[(cur.team_id == tid) & (cur.pos == "G")].player_id) - roster)
        by[t]["off"] = sorted(mine - roster)     # sent down, traded or on injured reserve: not on the NHL roster today
        by[t]["names"].update({p: names.get(p, str(p)) for p in by[t]["off"]})
        for pid in sorted(mine - last - scr - reported) if inj else []:   # no injury report: nobody is counted back, or every injured player would be
            if pid in roster:
                by[t]["back"].append(pid); by[t]["names"][pid] = names.get(pid, str(pid))
    # starting goalies (flagged)
    if GOALIES_NHL:
        day = G[G.day == pd.Timestamp(date)]
        for a, h in games:
            m = day[(day.h == ids[h]) & (day.a == ids[a])]
            if m.empty: continue
            st = parse_nhl_starters(_get(f"{NHL}/gamecenter/{int(m.gid.iloc[0])}/boxscore", f"box_{int(m.gid.iloc[0])}", fetch) or {})
            for t in (a, h):
                if ids[t] in st: by[t].update(starter=st[ids[t]], starter_confirmed=True)
    for t, g in (rep.get("goalies") or {}).items():   # ESPN's probable starters; nobody is guessed when a team is missing
        if t not in by or by[t]["starter"] is not None: continue
        pid = match(ids[t], g["name"], people)
        if pid is None:                               # new to the team, no games for it yet: find him on its NHL roster
            pid = match(ids[t], g["name"], {int(p): (nm, {ids[t]}) for p, nm in (rep.get("roster_goalies") or {}).get(t, {}).items()})
        if pid is None or (pid in by[t]["goalies_out"] and not g["confirmed"]):   # unknown, or the same source lists him out
            by[t]["starter_problem"] = f"{g['name']}: " + ("not matched to a player" if pid is None else "also listed out"); continue
        by[t].update(starter=pid, starter_name=g["name"], starter_confirmed=bool(g["confirmed"]))
    n_out = sum(len(v["out"]) + len(v["goalies_out"]) for v in by.values())
    n_back = sum(len(v["back"]) for v in by.values())
    for t in by: by[t].update(goalies_read=bool(rep.get("goalies_read", True)), live=readable(rep))
    lost = [f"{t} {u}" for t, v in by.items() for u in v["unmatched"]
            if sum(key(nm).split()[-1:] == key(u).split()[-1:] and ids[t] in tm for nm, tm in people.values())]   # a listed player we may have failed to recognize
    norost = [t for t in teams if not rep.get("rosters", {}).get(t)]
    return by, (f"injury report: {rep['source']}, fetched {rep['fetched_utc']}; {n_out} out and {n_back} back across "
                f"{len(teams)} teams; starting goalies published for {sum(v['starter'] is not None for v in by.values())} of {len(teams)}"
                + "".join(f"; {t} {v['starter_problem']}" for t, v in by.items() if v.get("starter_problem"))
                + (f"; listed out but not matched, check by hand: {', '.join(lost)}" if lost else "") + (f"; no roster for {', '.join(norost)}" if norost else ""))


def main(date=None):
    """The news pull (nhl-daily-data.yml, job news): save today's report for the card. Exit 0 even when ESPN is down
    (the card then says the report was unavailable)."""
    import zoneinfo
    date = date or datetime.datetime.now(zoneinfo.ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
    rep = fetch_report(date)
    if rep is None:
        print(f"news: no injury report for {date}; nothing saved"); return
    SAVED.mkdir(parents=True, exist_ok=True)
    (SAVED / f"news_{date}.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False) + "\n")
    outs = sum(1 for r in rep["injuries"] if is_out(r["status"]) or is_out(r["fantasy"]))
    print(f"news: saved {len(rep['injuries'])} report lines ({outs} out) and {len(rep['rosters'])} rosters for {date}; "
          f"{len(rep['goalies'])} starting goalies, {sum(g['confirmed'] for g in rep['goalies'].values())} confirmed")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
