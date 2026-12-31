"""Post text + alt text for the NBA daily graphics (read by social/post.py --kind nba-standings / nba-tonight).

Usage: python nba/caption.py --date 2026-12-08
Writes graphics/nba/captions/<date>.json with "nba-standings" and "nba-tonight" entries (only for graphics that exist).
Hashtags only, never @handles. The hook is plain facts from our own tables; if ANTHROPIC_API_KEY is set,
social/hook.py may rewrite it under the house caption rules (social/story_rules.py) (and falls back to the plain line on any error).
"""
import argparse, csv, datetime as dt, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(REPO / "social"))
import standings as S  # noqa: E402
import cup  # noqa: E402
from hook import hook  # noqa: E402

BRAND = "#FinePrintSports #NBA"
try:
    TAGS = {k: v for k, v in json.load(open(ROOT / "ref/hashtags.json")).items() if not k.startswith("_")}
except FileNotFoundError:
    TAGS = {}
# hashtags.json is keyed by ESPN codes (SA, GS, NY...); standings use SAS, GSW, NYK... so add both spellings
for _e, _s in {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"}.items():
    if _e in TAGS:
        TAGS.setdefault(_s, TAGS[_e])


def tag(abbr, name):
    return "#" + TAGS.get(abbr, "".join(c for c in name.title() if c.isalnum()))


def nick(abbr):
    """Team nickname ("Spurs", "Trail Blazers") from nba/teams.py; falls back to the code."""
    from teams import TEAMS
    city, _, full = TEAMS.get(abbr, (abbr, "", abbr))
    rest = full[len(city):].strip() if full.startswith(city) else ""
    for pre in ("Los Angeles ", "LA "):
        if not rest and full.startswith(pre):
            rest = full[len(pre):]
    return rest or full.split()[-1]


def form(t):
    """The one plain reason a team is worth a look, or None: a 3+ game win streak, else 8+ wins in the last 10."""
    s = t.get("streak", "")
    if s.startswith("W") and s[1:].isdigit() and int(s[1:]) >= 3:
        return f"have won {int(s[1:])} straight", int(s[1:]) + 10
    w, _, l = t.get("l10", "").partition("-")
    if w.isdigit() and int(w) >= 8:
        return f"are {t['l10']} in their last 10", int(w)
    return None


def standings(d):
    """Story: who's on top in each conference, then who's hot. Plain records and streaks only (Eric, Dec 8)."""
    last = d - dt.timedelta(days=1)
    rows = S.load_csv(ROOT / f"data/standings_{last}.csv")
    confs = S.compute(rows)
    e, w = confs["East"][0], confs["West"][0]
    rec = lambda t: f"{t['w']}-{t['l']}"
    story = f"The {nick(e['team'])} ({rec(e)}) lead the East and the {nick(w['team'])} ({rec(w)}) lead the West."
    hot = sorted((x for x in rows if form(x)), key=lambda x: (-form(x)[1], -x["pct"]))
    facts = {"east_leader": [nick(e["team"]), rec(e)], "west_leader": [nick(w["team"]), rec(w)]}
    tags = [tag(e["team"], e["name"]), tag(w["team"], w["name"])]
    if hot:
        h = hot[0]
        story += f" The {nick(h['team'])} ({rec(h)}) {form(h)[0]}, the best run in the league right now."
        facts["hottest"] = [nick(h["team"]), rec(h), h["streak"], h["l10"]]
        if tag(h["team"], h["name"]) not in tags:
            tags.append(tag(h["team"], h["name"]))
    headline = f"NBA standings through {last:%b} {last.day}"
    text = "\n\n".join([headline, hook(story, facts, "NBA standings", 200), f"{BRAND} " + " ".join(tags)])
    alt = (f"The Fine Print NBA standings through {last:%b} {last.day}: both conferences with record, win percentage, games back, "
           f"points for and against, differential, last 10, streak and projected final record. "
           f"Play-in seeds 7 to 10 are shaded gold, teams outside are gray. {e['name']} lead the East at {rec(e)}; "
           f"{w['name']} lead the West at {rec(w)}. Below the tables: the top player performances, each with its rank among all player games this season.")
    return {"text": text, "alt": alt[:1000], "png": f"standings/nba_standings_{d}.png", "headline": headline, "facts": facts,
            "plain": story}


def tonight(d):
    """Story: the Game of the Night, when it tips, and why it's worth watching."""
    games = list(csv.DictReader(open(ROOT / f"data/slate_{d}.csv")))
    if not games:
        return None
    gf = ROOT / f"data/gotn_{d}.json"
    g0 = json.load(open(gf)) if gf.exists() else {"away": games[0]["away"], "home": games[0]["home"]}
    A, H = g0["away"], g0["home"]
    nm = lambda ab: next((r[0] for k, r in __import__("teams").TEAMS.items() if k == ab), ab)
    n = len(games)
    tip = next((g["time_et"] for g in games if g["away"] == A and g["home"] == H), games[0]["time_et"])
    sf = ROOT / f"data/standings_{d - dt.timedelta(days=1)}.csv"
    rows = {t["team"]: t for t in S.load_csv(sf)} if sf.exists() else {}
    confs = S.compute(list(rows.values())) if rows else {}
    leaders = {c: ts[0]["team"] for c, ts in confs.items()}
    rec = lambda ab: f" ({rows[ab]['w']}-{rows[ab]['l']})" if ab in rows else ""
    story = f"Game of the Night: the {nick(A)}{rec(A)} at the {nick(H)}{rec(H)}, {tip} ET."
    why = []
    for ab in (A, H):
        c = next((c for c, lead in leaders.items() if lead == ab), None)
        if c:
            why.append(f"The {nick(ab)} have the best record in the {c}.")
        elif ab in rows and form(rows[ab]):
            why.append(f"The {nick(ab)} {form(rows[ab])[0]}.")
    story = " ".join([story] + why[:1])
    facts = {"games": n, "game_of_the_night": [nick(A), rec(A).strip(" ()"), nick(H), rec(H).strip(" ()"), f"{tip} ET"],
             "why": why}
    headline = f"NBA tonight: {n} game{'s' if n != 1 else ''}, {d:%A} {d:%b} {d.day}"
    if cup.neutral(d, A, H):
        headline = f"NBA Cup final tonight: {nick(A)} vs {nick(H)}, {d:%A} {d:%b} {d.day}"
    text = "\n\n".join([headline, hook(story, facts, "NBA tonight", 200), f"{BRAND} {tag(A, nm(A))} {tag(H, nm(H))}"])
    alt = (f"The Fine Print NBA schedule for {d:%A, %b} {d.day}: {n} game{'s' if n != 1 else ''} with tip times (ET), records and seeds. "
           f"Each featured game lists both teams' season numbers, their rank among the 30 teams, and a last-10 trend arrow, "
           f"and every game has a modeled winner and win chance. Game of the Night: {nm(A)} at {nm(H)}.")
    return {"text": text, "alt": alt[:1000], "png": f"tonight/nba_tonight_{d}.png", "headline": headline, "facts": facts,
            "plain": story}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--date", required=True); a = ap.parse_args()
    d = dt.date.fromisoformat(a.date)
    out = {}
    if (REPO / f"graphics/nba/standings/nba_standings_{d}.png").exists():
        out["nba-standings"] = standings(d)
    if (REPO / f"graphics/nba/tonight/nba_tonight_{d}.png").exists():
        t = tonight(d)
        if t: out["nba-tonight"] = t
    p = REPO / f"graphics/nba/captions/{d}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for k, v in out.items(): print(f"--- {k}\n{v['text']}")
