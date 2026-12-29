"""Model vs Eric: The Scorecard, every Tuesday at 11:00 AM ET in the regular season (Eric, Dec 22 2026). No playoffs: that
version gets its own design first. Run by .github/workflows/nfl-scorecard.yml.

    python nfl/scorecard_post.py due [--strict]   # "<week> <date>" to post now, or nothing
    python nfl/scorecard_post.py build <week> <date>
    python nfl/scorecard_post.py check             # rebuild Week 15 and compare it with the card and caption Eric approved

A week is due once every game is final and its last game was played in the past six days. A draft already committed for the
week (graphics/nfl/<date>/<season>_<week>_scorecard.json) is posted as it is. --strict (the last run of the day) fails when a
week that should be over has games without a score, so a missed Tuesday is never silent.
"""
import datetime as dt, json, pathlib, subprocess, sys, tempfile, zoneinfo

ROOT = pathlib.Path(__file__).resolve().parents[1]
GAMES = ROOT / "nfl/raw/games.csv"
SEASON, LAST_WEEK = 2026, 18
APPROVED = ROOT / "graphics/nfl/2026-12-22/2026_15_scorecard.json"


def stem(week): return f"{SEASON}_{week:02d}_scorecard"


def due(today, strict=False, games=None, root=ROOT):
    import pandas as pd
    G = pd.read_csv(games or GAMES, low_memory=False)
    if len(G[(G.season > SEASON) & (G.game_type == "REG") & G.home_score.notna()]):
        sys.exit(f"the {SEASON + 1} season has started: set SEASON in nfl/scorecard_post.py and scorecard.py, and Eric's starting record")
    G = G[(G.season == SEASON) & (G.game_type == "REG")]
    for wk, g in G.groupby("week"):
        age = (today - dt.date.fromisoformat(g.gameday.max())).days
        if not 0 < age <= 6: continue
        left = g[g.home_score.isna()].game_id.tolist()
        if left:
            msg = f"Week {wk} is missing scores: {', '.join(left)}"
            if strict: sys.exit(msg)
            print(msg, file=sys.stderr); return None
        mk = root / f"graphics/posted/nfl-{stem(wk)}.json"
        done = json.loads(mk.read_text()) if mk.exists() else {}
        if done.get("x") and done.get("bluesky"): return None
        draft = sorted((root / "graphics/nfl").glob(f"20*/{stem(wk)}.json"))
        return int(wk), draft[-1].parent.name if draft else str(today)
    return None


def pct(r):
    w, l = map(int, r.split("-")[:2]); return w / max(w + l, 1)


def caption(f):
    """Eric's approved wording (Week 15), with the leader in each sentence taken from the results."""
    m, e, wk = f["model"], f["eric"], f["week"]
    a, b = pct(m["winners"]), pct(e["winners"])
    s1 = (f"The model picked more winners, {m['winners']} to my {e['winners']}." if a > b else
          f"I picked more winners, {e['winners']} to the model's {m['winners']}." if b > a else
          f"The model and I both went {m['winners']} picking winners.")
    c, d = pct(m["spread"]), pct(e["spread"])
    if c > d:
        s2 = (f"It also did better against the spread, {m['spread']} to my {e['spread']}." if a > b else
              f"The model did better against the spread, {m['spread']} to my {e['spread']}.")
    elif d > c:
        s2 = f"I {'also ' if b > a else ''}did better against the spread, {e['spread']} to its {m['spread']}."
    elif m["spread"] == e["spread"]:
        s2 = f"We both went {m['spread']} against the spread."
    else:
        s2 = f"Against the spread, the model went {m['spread']} and I went {e['spread']}."
    end = (f"Whose picks would you take in Week {wk + 1}?" if wk < LAST_WEEK else
           f"For the season, the model went {m['season']} and I went {e['season']}. Whose picks would you have taken?")
    return f"Model vs Eric: The Scorecard, Week {wk}\n\n{s1} {s2}\n\n{end}\n\n#FinePrintSports #NFL"


def spread_rule(f):
    """Told to the Copy Editor: it held Week 16 for reading the model's 4-8 as 4-8-4 (Dec 29 2026)."""
    n = f["no_side"]; say = lambda who, k: f"{who} had {n[k]} such pick{'' if n[k] == 1 else 's'} this week"
    return ("Eric's grading rule: a score pick that wins by exactly the closing line takes no side, so that game is left out of that picker's record against the "
            "spread and has a gray dot. A third number in the record counts only ties, where the pick did take a side and the game landed on the line. "
            f"{say('The model', 'model')}, {say('Eric', 'eric')}. So the two records can cover different numbers of games and different gray dots; that is correct.")


def alt(f, games):
    m, e = f["model"], f["eric"]
    return (f"Model vs Eric: The Scorecard, NFL Week {f['week']}. Picking winners: model {m['winners']}, Eric {e['winners']}. "
            f"Against the spread: model {m['spread']}, Eric {e['spread']}. Winners for the full season: model {m['season']} ({m['season_pct']}), "
            f"Eric {e['season']} ({e['season_pct']}). A table lists all {games} finals with the closing line and both score picks, with a green "
            "light for each hit and a red light for each miss, on the winner and on the spread.")


def render(week, png):
    from PIL import Image
    r = subprocess.run([sys.executable, str(ROOT / "nfl/scorecard.py"), "--games", str(GAMES), "--week", str(week), "--out", str(png)],
                       capture_output=True, text=True)
    if r.returncode: sys.exit(f"scorecard failed: {r.stderr[-1500:]}")
    f = json.loads(r.stdout.strip().splitlines()[-1])
    size = Image.open(png).size
    if size != (2160, 2700): sys.exit(f"HELD: image is {size}, expected 2160 x 2700")
    return f


def build(week, date):
    sys.path.insert(0, str(ROOT / "social"))
    import copycheck
    out = ROOT / f"graphics/nfl/{date}/{stem(week)}.json"
    if out.exists(): print(f"using the draft already in {out.relative_to(ROOT)}"); return
    out.parent.mkdir(parents=True, exist_ok=True)
    import pandas as pd, league_block as LB
    G = pd.read_csv(GAMES, low_memory=False)
    f = render(week, out.with_suffix(".png")); text = caption(f)
    out.with_suffix(".html").unlink(missing_ok=True)
    bad = copycheck.problems(text)
    if bad: sys.exit(f"HELD: caption: {'; '.join(bad)}")
    f["voice"] = "Eric posts this himself: 'I' and 'my' are Eric, 'it' and 'its' are the house model. The wording is his approved template."
    f["spread_rule"] = spread_rule(f)
    out.write_text(json.dumps({"png": out.stem + ".png", "kind": "scorecard", "text": text, "text_bsky": text, "alt": alt(f, f["games"]), "facts": f,
                               "league": {"finals": LB.finals(G[(G.season == SEASON) & (G.week == week)])}},   # for social/league_check.py
                              indent=1, ensure_ascii=False) + "\n")
    print(text)


def check():
    from PIL import Image, ImageChops, ImageStat
    want = json.loads(APPROVED.read_text())
    with tempfile.TemporaryDirectory() as t:
        png = pathlib.Path(t) / "w15.png"; f = render(15, png)
        assert caption(f) == want["text"], caption(f)
        assert alt(f, f["games"]) == want["alt"], alt(f, f["games"])
        d = ImageStat.Stat(ImageChops.difference(Image.open(png).convert("L"), Image.open(APPROVED.with_suffix(".png")).convert("L"))).mean[0]
        assert d < 1.5, f"the card no longer matches the approved Week 15 image (mean difference {d:.2f})"
    print(f"Week 15 matches the approved card and caption (mean difference {d:.2f})")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "due":
        r = due(dt.datetime.now(zoneinfo.ZoneInfo("America/New_York")).date(), "--strict" in a)
        print(*r) if r else print("")
    elif a[0] == "build": build(int(a[1]), a[2])
    else: check()
