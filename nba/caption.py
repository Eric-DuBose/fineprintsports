"""Post text + alt text for the NBA daily graphics (read by social/post.py --kind nba-standings / nba-tonight).

Usage: python nba/caption.py --date 2026-12-08
Writes graphics/nba/captions/<date>.json with "nba-standings" and "nba-tonight" entries (only for graphics that exist).
Hashtags only, never @handles. The hook is plain facts from our own tables; if ANTHROPIC_API_KEY is set,
social/hook.py rewrites it as one sharper sentence (and falls back to the plain line on any error).
"""
import argparse, csv, datetime as dt, json, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO)); sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(REPO / "social"))
import standings as S  # noqa: E402
from hook import hook  # noqa: E402

BRAND = "#FinePrintSports #NBA"
try:
    TAGS = {k: v for k, v in json.load(open(ROOT / "ref/hashtags.json")).items() if not k.startswith("_")}
except FileNotFoundError:
    TAGS = {}


def tag(abbr, name):
    return "#" + TAGS.get(abbr, "".join(c for c in name.title() if c.isalnum()))


def standings(d):
    last = d - dt.timedelta(days=1)
    rows = S.load_csv(ROOT / f"data/standings_{last}.csv")
    confs = S.compute(rows)
    e, w = confs["East"][0], confs["West"][0]
    big = max(rows, key=lambda t: abs(t["luck"]))
    avg = sum(t["gp"] for t in rows) / 30
    plain = (f"{e['name']} ({e['w']}-{e['l']}) lead the East, {w['name']} ({w['w']}-{w['l']}) the West. "
             f"The fine print: {big['name']} are {big['w']}-{big['l']}, but their margin says {big['xw']:.0f}-{big['gp'] - round(big['xw'])}.")
    facts = {"east_leader": [e["name"], e["w"], e["l"]], "west_leader": [w["name"], w["w"], w["l"]],
             "biggest_record_vs_margin_gap": [big["name"], big["w"], big["l"], round(big["xw"], 1)],
             "games_played_avg": round(avg, 1)}
    text = "\n\n".join([f"NBA standings through {last:%b} {last.day}", hook(plain, facts, "NBA standings", 170),
                        f"{BRAND} {tag(e['team'], e['name'])} {tag(w['team'], w['name'])}"])
    alt = (f"The Fine Print NBA standings through {last:%b} {last.day}: both conferences with record, win percentage, games back, "
           f"points for and against, differential, last 10, streak, wins above or below what the margin predicts, and projected wins. "
           f"Play-in seeds 7 to 10 are shaded gold, teams outside are gray. {e['name']} lead the East at {e['w']}-{e['l']}; "
           f"{w['name']} lead the West at {w['w']}-{w['l']}.")
    return {"text": text, "alt": alt[:1000], "png": f"standings/nba_standings_{d}.png"}


def tonight(d):
    games = list(csv.DictReader(open(ROOT / f"data/slate_{d}.csv")))
    if not games:
        return None
    gf = ROOT / f"data/gotn_{d}.json"
    g0 = json.load(open(gf)) if gf.exists() else {"away": games[0]["away"], "home": games[0]["home"]}
    A, H = g0["away"], g0["home"]
    nm = lambda ab: next((r[0] for k, r in __import__("teams").TEAMS.items() if k == ab), ab)
    n = len(games)
    plain = f"{n} game{'s' if n != 1 else ''} tonight, first tip {games[0]['time_et']} ET. Game of the Night: {nm(A)} at {nm(H)}."
    text = "\n\n".join([f"NBA tonight, {d:%A} {d:%b} {d.day}", hook(plain, {"games": n, "game_of_the_night": [nm(A), nm(H)]}, "NBA tonight", 170),
                        f"{BRAND} {tag(A, nm(A))} {tag(H, nm(H))}"])
    alt = (f"The Fine Print NBA schedule for {d:%A, %b} {d.day}: {n} game{'s' if n != 1 else ''} with tip times (ET), records and seeds. "
           f"Each featured game lists both teams' season numbers, their rank among the 30 teams, and a last-10 trend arrow, "
           f"with a one-line modeled winner and projected score. Game of the Night: {nm(A)} at {nm(H)}.")
    return {"text": text, "alt": alt[:1000], "png": f"tonight/nba_tonight_{d}.png"}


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
