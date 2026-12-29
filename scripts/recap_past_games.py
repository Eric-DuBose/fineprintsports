"""Past-game test for the recap layouts and models: draws the recaps of finished games again with the code as it is now, and checks every one.

    python scripts/recap_past_games.py nba|nhl|nfl [--all | GAME ...]

Eric's rule (Dec 29 2026): a new or changed layout, model or caption writer runs on this season's past games before it goes live. This one is for
layouts and models; scripts/claim_past_games.py is for caption wording. .github/workflows/recap-past-games.yml runs it on every pull request that
changes how a recap is drawn or what its models say. Posts nothing, no paid calls: the saved words are used, with unconfirmed sentences cut as they are live.

Without --all it takes the games most likely to break a page: overtime and shootouts, the closest, the biggest win, the highest and lowest scoring,
the biggest comeback, and the latest two. A game passes when the page is drawn, all four phone cards are drawn, nothing is cut off or overlapping,
no figure on a card disagrees with the box score saved in data/claims, and the deserved-to-win chance is within 10 points of the one posted.
"""
import json, os, pathlib, pickle, re, subprocess, sys, tempfile, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "social")]
import card_check, claim_check as C, claim_past_games as P, fact_lock  # noqa: E402

STORY = {"nba": "nba/stories/{}.json", "nhl": "nhl/game/stories/{}.json", "nfl": "nfl/stories/{}.json"}
CMD = {"nba": ["nba/recap.py", "{}", "--cards"], "nhl": ["nhl/game/recap.py", "{}", "--cards"], "nfl": ["nfl/recap.py", "{}"]}
CARDS = {"nba": "nba/raw/cards/{}.json", "nhl": "nhl/game/drafts/recap_{}_cards.json", "nfl": "nfl/raw/facts/{}_cards.json"}
ALWAYS = {"2026_15_NE_KC"}   # past misses this test must keep covering: receiving yards after a lateral
CUP = {"401909456"}      # the NBA Cup final is left out of the season tables (nba/cup.py), so its recap can't be drawn again from them


def drawable(sport):
    """NBA: a game is in the season tables from the morning after; until then its recap can't be drawn from them."""
    if sport != "nba": return lambda g: True
    import csv; t = {r["game_id"] for r in csv.DictReader(open(ROOT / "nba/data/games.csv"))}; return lambda g: g in t


def games(sport):
    ok = drawable(sport)
    return {g: (t, f, a) for s, g, _, a, t, f in P.games() if s == sport and g not in CUP and ok(g)}


def hard(all_):
    """The games most likely to break a page."""
    G = {g: C.Game(t, f) for g, (t, f, _) in all_.items()}; gap = lambda g: abs(g.score[g.home] - g.score[g.away]); tot = lambda g: sum(g.score.values())
    down = lambda g: max(-g.lead(g.win, s) for s in g.steps); ids = sorted(G); pick = []
    for take in ([i for i in ids if G[i].t["so"]][-1:], [i for i in ids if G[i].t["ot"]][-1:], [min(ids, key=lambda i: gap(G[i]))], [max(ids, key=lambda i: gap(G[i]))],
                 [max(ids, key=lambda i: tot(G[i]))], [min(ids, key=lambda i: tot(G[i]))], [max(ids, key=lambda i: down(G[i]))], ids[-2:], [i for i in ids if i in ALWAYS]): pick += [i for i in take if i not in pick]
    return pick


def ready(sport, ids):
    """What the live runs prepare once for all games. NHL: one shot model, fit without these games."""
    env = dict(os.environ)
    if sport == "nhl":
        sys.path.insert(0, str(ROOT / "nhl/game")); import xg
        sh = xg.features(xg.load()); f = pathlib.Path(tempfile.mkdtemp()) / "xg.pkl"; season = max(xg.season_of(i) for i in ids)
        with open(f, "wb") as out: pickle.dump(xg.fit(sh[xg.window(sh, season) & ~sh.game_id.isin([int(i) for i in ids])]), out)
        env["NHL_XG_MODEL"] = str(f)
    if sport == "nfl":      # play-by-play and tables, once
        subprocess.run([sys.executable, "nfl/refresh.py"], cwd=ROOT, check=True)
    return env


def deserve(alts, g):
    """The home team's deserved-to-win chance as the cards print it, or None."""
    for m in re.finditer(r"Deserved? to win: (?:([A-Z7][\w ]*?),? (\d+)%|(\d+)% ([A-Z7][\w ]*?)[,.])", " ".join(alts)):
        k = card_check.team(g, m[1] or m[4]); v = int(m[2] or m[3])
        if k: return v if k == g.home else 100 - v


def one(sport, gid, truth, facts, posted, env):
    """What is wrong with this game's recap: [] when nothing is."""
    story, manifest = ROOT / STORY[sport].format(gid), ROOT / CARDS[sport].format(gid); before = story.read_bytes() if story.exists() else None; rail = None; bad = []
    if before:
        new, _ = fact_lock.story(sport, json.loads(before), truth, facts); story.write_text(json.dumps(new, ensure_ascii=False))
    if sport == "nhl":      # the league's power-play counts, kept with each game only since Dec 29: taken from the saved box score
        f = ROOT / f"nhl/game/data/target/{gid}_rail.json"; pp = lambda k: "/".join(str(truth["teams"][k]["stats"].get(x)) for x in ("powerPlayGoals", "powerPlayOpportunities"))
        if not f.exists(): rail = f; f.write_text(json.dumps({"teamGameStats": [{"category": "powerPlay", "awayValue": pp(truth["away"]), "homeValue": pp(truth["home"])}]}))
    manifest.unlink(missing_ok=True); t0 = time.time()
    try: r = subprocess.run([sys.executable, *(x.format(gid) for x in CMD[sport])], cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    finally:
        if before: story.write_bytes(before)
        if rail: rail.unlink()
    if r.returncode: return ["not drawn: " + ((r.stderr or r.stdout).strip().splitlines() or ["no message"])[-1][:300]]
    if not manifest.exists(): return ["no phone cards: " + next((x for x in r.stdout.splitlines() if "Phone cards not built" in x), "no message")[:400]]
    cards = json.loads(manifest.read_text())
    if sport == "nfl":
        q = json.loads((ROOT / f"nfl/raw/facts/{gid}.json").read_text()).get("qc", {})
        if not q.get("pass"): bad.append(f"model check failed: {q.get('fails')}")
    if len(cards) != 4: bad.append(f"{len(cards)} phone cards, not 4")
    for c in cards: bad += [f"{c['png']}: {w} (box score {y})" for st, w, y in card_check.check(c["alt"], truth, facts)[0] if st == "wrong"]
    g = C.Game(truth, facts); was, now = deserve(posted, g), deserve([c["alt"] for c in cards], g)
    if None not in (was, now) and was != now:      # a finished game's number stays put (Eric, Dec 22); a new model may nudge it, never flip the story
        print(f"       moved: {g.home} deserved to win, posted {was}%, now {now}%")
        if abs(was - now) >= 10: bad.append(f"deserved to win moved from {was}% to {now}% for {g.home}")
    for f in [*(ROOT / "graphics").glob("*/**/*.flaw"), *(ROOT / "nhl/game/drafts").glob("*.flaw")]:
        if f.stat().st_mtime >= t0 - 1: bad.append("layout: " + "; ".join(json.loads(f.read_text())["flaws"])[:300])
    return bad


def main(sport, *want):
    G = games(sport); ids = sorted(G) if "--all" in want else list(want) or hard(G); env = ready(sport, ids); fails = 0
    for g in ids:
        bad = one(sport, g, *G[g], env); fails += bool(bad); print(f"{'FAIL' if bad else 'ok  '} {sport} {g}" + "".join(f"\n       {b}" for b in bad), flush=True)
        for b in bad: print(f"::error title=Past game {sport} {g}::{b}")
    print(f"{sport}: {len(ids) - fails} of {len(ids)} past recaps drawn with nothing wrong"); return 1 if fails else 0


if __name__ == "__main__": sys.exit(main(*sys.argv[1:]))
