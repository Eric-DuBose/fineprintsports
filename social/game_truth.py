"""One finished game as plain facts, the same shape for every sport, read from ESPN's public summary feed. No paid calls.

    truth = load("nba", "401910207")           # or normalize("nhl", raw_summary)

truth = {sport, id, start, home, away, final, ot, so,
         teams: {code: {names, score, line (points by period), record, stats}},
         plays: [{t (seconds played), p (period), left (seconds left in the period), h, a (score after), kind, team, who, pts, dist, ...}],
         players: {name: {team, played, starter, stats}}}
social/claim_check.py compares every written claim with this. Used at post time and by the season audit (scripts/claim_audit.py).
"""
import re, sys, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import league_check as LC  # noqa: E402

SUMMARY = "https://site.api.espn.com/apis/site/v2/sports/{p}/summary?event={e}"
REG = {"nba": (4, 720, 300), "nhl": (3, 1200, 300), "nfl": (4, 900, 600)}    # periods, seconds each, overtime seconds
num = lambda s: float(re.sub(r"[^\d.\-]", "", str(s)) or 0)


def secs(clock):
    c = str(clock).strip()
    return float(c.split(":")[0]) * 60 + float(c.split(":")[1]) if ":" in c else float(c or 0)


def elapsed(sport, period, left):
    n, L, ot = REG[sport]
    return (min(period, n + 1) - 1) * L + max(0, period - n - 1) * ot + (L if period <= n else ot) - left


def person(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def normalize(sport, raw):
    comp = raw["header"]["competitions"][0]; ids, teams, side = {}, {}, {}
    for c in comp["competitors"]:
        tm = c["team"]; k = LC.code(sport, tm.get("abbreviation", "")); ids[str(tm["id"])] = k; side[c["homeAway"]] = k
        teams[k] = dict(names=[n for n in (tm.get("displayName"), tm.get("location"), tm.get("name"), tm.get("nickname")) if n], score=int(c.get("score") or 0),
                        line=[int(num(x.get("displayValue"))) for x in c.get("linescores") or []],
                        record=next((r.get("summary") for r in c.get("record") or [] if r.get("type") == "total"), None), stats={})
    box = raw.get("boxscore") or {}
    for t in box.get("teams") or []:
        k = ids.get(str(t["team"]["id"]))
        if k: teams[k]["stats"] = {s["name"]: s.get("displayValue") for s in t.get("statistics") or [] if s.get("name")}
    players, byid = {}, {}
    for t in box.get("players") or []:
        k = ids.get(str(t["team"]["id"]))
        for grp in t.get("statistics") or []:
            for a in grp.get("athletes") or []:
                n = person(a["athlete"].get("displayName")); byid[str(a["athlete"]["id"])] = n
                vals = a.get("stats") or []
                p = players.setdefault(n, dict(team=k, played=False, starter=bool(a.get("starter")), stats={}))
                if vals and not a.get("didNotPlay"): p["played"] = True
                pre = f"{grp['name']}." if sport == "nfl" else ""
                for key_, v in zip(grp.get("keys") or [], vals): p["stats"][pre + key_] = v
                if sport == "nhl" and grp.get("name") == "goalies": p["goalie"] = True
    out = [person(i["athlete"].get("displayName")) for t in raw.get("injuries") or [] for i in t.get("injuries") or [] if str(i.get("status")).lower() in ("out", "injured reserve", "doubtful")]
    plays = []
    src = raw.get("plays") or [p for d in (raw.get("drives") or {}).get("previous") or [] for p in d.get("plays") or []]
    score_ids = {str(p["id"]): p for p in raw.get("scoringPlays") or []}
    for p in src:
        per = int((p.get("period") or {}).get("number") or 0); c = secs((p.get("clock") or {}).get("displayValue") or 0)
        if not per: continue
        n, L, ot = REG[sport]
        left = (L if per <= n else ot) - c if sport == "nhl" else c      # hockey's feed counts up
        txt = p.get("text") or ""; kind = (p.get("type") or {}).get("text") or ""
        team = ids.get(str((p.get("team") or (p.get("start") or {}).get("team") or {}).get("id")))
        who = [byid.get(str(x["athlete"]["id"])) or x["athlete"].get("displayName") for x in p.get("participants") or [] if x.get("athlete")]
        q = dict(t=round(elapsed(sport, per, left), 1), p=per, left=left, h=int(p.get("homeScore") or 0), a=int(p.get("awayScore") or 0), kind=kind, team=team,
                 who=[w for w in who if w], pts=int(p.get("scoreValue") or 0) if p.get("scoringPlay") else 0)
        if sport == "nba":
            m = re.search(r"(\d+)-foot", txt); q.update(dist=int(m.group(1)) if m else None, shot=bool(p.get("shootingPlay")), att=p.get("pointsAttempted"),
                                                       steal="steal" in txt, block="blocks" in txt)
        if sport == "nhl":
            q.update(roles=[x.get("type") for x in p.get("participants") or []], strength=(p.get("strength") or {}).get("text"),
                     empty=(p.get("shotInfo") or {}).get("text") == "Empty Net" or "empty" in ((p.get("shotInfo") or {}).get("abbreviation") or ""))
        if sport == "nfl":
            s = p.get("start") or {}; sp = score_ids.get(str(p.get("id")))
            q.update(yds=p.get("statYardage"), down=s.get("down"), togo=s.get("distance"), yl=s.get("yardsToEndzone"), at=s.get("possessionText"),
                     names=re.findall(r"\b[A-Z][a-z]?\.(?:[A-Z]\.)?\s?[A-Z][A-Za-z'\-]+(?: (?:Jr|Sr|II|III|IV)\b)?", txt),
                     pick="INTERCEPTED" in txt.upper(), fum="FUMBLES" in txt.upper(), sack="sacked" in txt.lower(), nogood="no good" in txt.lower(),
                     long=max([int(x) for x in re.findall(r"(\d+)\s?(?:-)?(?:yards?|yds?)", txt, re.I)] or [0]))
            if sp: q.update(score=(sp.get("scoringType") or {}).get("name") or (sp.get("type") or {}).get("text"), pts=0, scorer_team=ids.get(str((sp.get("team") or {}).get("id"))),
                            sdesc=re.sub(r"\s*\(.*", "", sp.get("text") or ""), h=int(sp.get("homeScore") or 0), a=int(sp.get("awayScore") or 0))
        plays.append(q)
    st = (comp.get("status") or {}).get("type") or {}; n = REG[sport][0]; det = str(st.get("detail") or st.get("shortDetail") or "")
    return dict(sport=sport, id=str(raw["header"].get("id")), start=comp.get("date"), home=side["home"], away=side["away"], final=bool(st.get("completed")),
                ot="OT" in det or "SO" in det or max((p["p"] for p in plays), default=0) > n, so="SO" in det, teams=teams, players=players, out=out, plays=plays)


def load(sport, event):
    return normalize(sport, LC.get(SUMMARY.format(p=LC.PATHS[sport], e=event)))
