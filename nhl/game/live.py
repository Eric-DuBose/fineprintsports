"""Automatic NHL game-end recaps (Eric, Dec 7 2026): every final gets The Score vs. the Shots recap, posted to X and
Bluesky. Run by .github/workflows/nhl-live.yml every 15 minutes while NHL games are on.

  python nhl/game/live.py candidates        game ids that went final (today or yesterday, ET) and have no recap yet
  python nhl/game/live.py fetch <ids>       pull their play-by-play, box score and post-game standings (NHL API)
  python nhl/game/live.py publish <ids>     render each recap, have Claude write the copy (automatic copy if not),
                                            re-render, check it, and queue it: graphics/nhl/recaps/<date>/<id>.json
  python nhl/game/live.py next-post         "<id> <date>" for the oldest queued recap not yet posted (one per run)

Data: NHL public API (api-web.nhle.com). Nothing here posts; nhl-live.yml hands the queued recap to social/post.py.
"""
import csv, datetime as dt, gzip, json, os, pathlib, pickle, re, shutil, subprocess, sys, tempfile
from zoneinfo import ZoneInfo

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import card_prior  # noqa: E402
ROOT = HERE.parents[1]
DATA = HERE / "data"
GFX = ROOT / "graphics/nhl/recaps"
ET = ZoneInfo("America/New_York")
AUTO_FROM = dt.date(2026, 12, 7)   # Eric approved automatic posting on Dec 7, 2026; nothing earlier is posted
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(ROOT))
import fetch_pbp  # noqa: E402

# Tagging. X's automation rules ban automated @mentions of accounts that have not opted in, so posts use the teams'
# official hashtags (captions.TEAM_TAGS). Set the repo variable NHL_TAG_STYLE=handles to add @handles on X too.
HANDLES = {"ANA": "@AnaheimDucks", "BOS": "@NHLBruins", "BUF": "@BuffaloSabres", "CGY": "@NHLFlames", "CAR": "@Canes",
           "CHI": "@NHLBlackhawks", "COL": "@Avalanche", "CBJ": "@BlueJacketsNHL", "DAL": "@DallasStars",
           "DET": "@DetroitRedWings", "EDM": "@EdmontonOilers", "FLA": "@FlaPanthers", "LAK": "@LAKings",
           "MIN": "@mnwild", "MTL": "@CanadiensMTL", "NSH": "@PredsNHL", "NJD": "@NJDevils", "NYI": "@NYIslanders",
           "NYR": "@NYRangers", "OTT": "@Senators", "PHI": "@NHLFlyers", "PIT": "@penguins", "SJS": "@SanJoseSharks",
           "SEA": "@SeattleKraken", "STL": "@StLouisBlues", "TBL": "@TBLightning", "TOR": "@MapleLeafs",
           "UTA": "@UtahMammoth", "VAN": "@Canucks", "VGK": "@GoldenKnights", "WSH": "@Capitals", "WPG": "@NHLJets"}
PAGE_LAYOUT = ("fits the 8.5 x 11 page", "nothing past the side margins")   # checks on the full page, which only the website shows
TAG_KEY = {"NYR": "Rangers", "NYI": "Islanders"}   # captions.TEAM_TAGS is keyed by place name except New York


def run(cmd, env=None):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env={**os.environ, **(env or {})})
    print(r.stdout[-1200:], r.stderr[-1200:], sep="\n")
    return r


def has_recap(gid, day):
    """Built already, and not waiting to be drawn again because a card disagreed with the box score (social/held.py)."""
    f = GFX / str(day) / f"{gid}.json"
    if not f.exists(): return False
    sys.path.insert(0, str(ROOT / "social")); import held
    return not held.redraw_pending(f"nhl-game-{gid}", json.loads(f.read_text()))


def candidates():
    today = dt.datetime.now(ET).date()
    ids = []
    for d in (today - dt.timedelta(days=1), today):
        if d < AUTO_FROM: continue
        sc = fetch_pbp.get(f"{fetch_pbp.API}/score/{d}") or {}
        for g in sc.get("games", []):
            if g.get("gameType") in (2, 3) and g.get("gameState") in ("OFF", "FINAL") and not has_recap(g["id"], d):
                ids.append(str(g["id"]))
    print(" ".join(ids))


def fetch(ids):
    (DATA / "target").mkdir(exist_ok=True); (DATA / "live").mkdir(exist_ok=True)
    standings = fetch_pbp.get(f"{fetch_pbp.API}/standings/now")
    known = {r["player_id"] for r in csv.DictReader(open(DATA / "players.csv"))}
    new_players = {}
    for gid in ids:
        pbp = fetch_pbp.get(f"{fetch_pbp.API}/gamecenter/{gid}/play-by-play")
        box = fetch_pbp.get(f"{fetch_pbp.API}/gamecenter/{gid}/boxscore")
        if not (pbp and box):
            print(f"{gid}: NHL API had no data yet"); continue
        rail = fetch_pbp.get(f"{fetch_pbp.API}/gamecenter/{gid}/right-rail")   # the league's own team counts (power plays)
        for kind, d in (("pbp", pbp), ("box", box), ("standings", standings), ("rail", rail)):
            (DATA / "target" / f"{gid}_{kind}.json").write_text(json.dumps(d))
        season = str(pbp.get("season"))
        with gzip.open(DATA / "live" / f"{gid}.csv.gz", "wt", newline="") as f:
            w = csv.writer(f); w.writerow(fetch_pbp.COLS); w.writerows(fetch_pbp.rows(int(gid), season, pbp))
        for r in pbp.get("rosterSpots", []):
            if str(r["playerId"]) not in known:
                new_players[r["playerId"]] = [r["playerId"], f'{r["firstName"]["default"]} {r["lastName"]["default"]}',
                                              r["teamId"], r.get("positionCode", "")]
        print(f"{gid}: fetched ({len(pbp.get('plays', []))} events)")
    if new_players:
        with open(DATA / "players.csv", "a", newline="") as f:
            w = csv.writer(f)
            for pid, row in new_players.items():
                bio = fetch_pbp.get(f"{fetch_pbp.API}/player/{pid}/landing") or {}
                w.writerow(row + [bio.get("shootsCatches", "")])
        print(f"added {len(new_players)} players")


def gotn_today(date):
    """Game of the Night pick from that day's tonight-preview config, e.g. {"COL@NYI"}."""
    for f in (ROOT / f"configs/tonight_{date}.py", ROOT / "tonight.py"):
        if f.exists():
            txt = f.read_text()
            if f.name == "tonight.py" and f'"{date}"' not in txt and f"'{date}'" not in txt:
                continue
            m = re.search(r"^GOTN\s*=\s*\{([^}]*)\}", txt, re.M)
            if m: return set(re.findall(r"[A-Z]{2,3}@[A-Z]{2,3}", m.group(1)))
    return set()


def caption(facts, story, pbp, gotn, style):
    import captions
    A, H = pbp["awayTeam"], pbp["homeTeam"]
    a_ab, h_ab = A["abbrev"], H["abbrev"]
    win, lose = (H, A) if H["score"] > A["score"] else (A, H)
    tag_ot = {"OT": " (OT)", "SO": " (SO)"}.get(pbp.get("gameOutcome", {}).get("lastPeriodType"), "")
    line = f'{win["commonName"]["default"]} {win["score"]}, {lose["commonName"]["default"]} {lose["score"]}{tag_ot}'
    if gotn: line = "Game of the Night: " + line
    hook = story.get("post") or facts["automatic_copy"]["fine_print"].split(". ")[0].rstrip(".") + "."
    tags = " ".join(captions.TEAM_TAGS.get(TAG_KEY.get(t, p["placeName"]["default"]), "") for t, p in ((a_ab, A), (h_ab, H))).strip()
    foot = f"Today's Fine Print ⬇️\n{captions.TAGS} {tags}"
    bsky = f"{line}\n\n{hook}\n\n{foot}"
    x = f"{line}\n\n{hook}\n\n{HANDLES[a_ab]} {HANDLES[h_ab]}\n{foot}" if style == "handles" else bsky
    return x, bsky


def claim_fails(pbp, facts, story, x_text, date):
    """What the recap says, against the goals and the standings (social/claims.py)."""
    import claims, csv
    A, H = pbp["awayTeam"], pbp["homeTeam"]
    win = H if H["score"] > A["score"] else A
    goals = [p["details"]["eventOwnerTeamId"] for p in pbp.get("plays", []) if p.get("typeDescKey") == "goal"
             and p.get("periodDescriptor", {}).get("periodType") != "SO"]
    words = json.dumps([story, facts.get("story_on_graphic"), facts.get("automatic_copy"), x_text], ensure_ascii=False)
    out = claims.never_trailed(words, claims.goal_margins(goals, win["id"]))
    f = ROOT / f"data/standings_{dt.date.fromisoformat(date) - dt.timedelta(days=1)}.csv"
    if str(pbp.get("id", ""))[4:6] == "02" and f.exists():   # regular season
        before = {r["team"]: int(r["gp"]) for r in csv.DictReader(open(f))}
        for t, place in ((A["abbrev"], facts.get("away")), (H["abbrev"], facts.get("home"))):
            out += claims.record_counts_game(place or t, (facts.get("records_after") or {}).get(place), before.get(t))
    return out


def page_alt(f):
    """The full page's description, from this draw's own numbers. The writer's version kept old ones when a recap was redrawn (Dec 29 2026)."""
    h = f["home"]
    out = [f"The Fine Print NHL recap: {f['final']}."]
    w = f.get("win_chance_after_each_goal_home_pct")
    if w: out.append(f"{h} win chance after each goal: {', '.join(f'{min(99, max(1, x))}%' for x in w)}.")
    out.append("Deserve to Win: " + ", ".join(f"{k} {v:.0f}%" for k, v in f["deserve_to_win_pct"].items()) + ", with a grid of likely scores.")
    out.append("A rink map of the goals and chances, team chances against the rest of the season, and every shot in order.")
    if f.get("three_stars_by_game_score"): out.append("Three stars: " + ", ".join(x["name"] for x in f["three_stars_by_game_score"]) + ".")
    g = [f"{x['name']} {x['saves']} of {x['shots']}" for t in f.get("goalies", {}) for x in f["goalies"][t]]
    if g: out.append("Goaltenders: " + ", ".join(g) + ".")
    return " ".join(out)


def publish(ids):
    style = os.environ.get("NHL_TAG_STYLE", "hashtags")
    # one xG model for the whole run, fit on the documented window (three completed seasons plus this season to date)
    # without tonight's games, so tonight's shots are scored out of sample
    import xg
    sh = xg.features(xg.load())
    model_f = pathlib.Path(tempfile.gettempdir()) / "nhl_xg_live.pkl"
    season = max(xg.season_of(i) for i in ids) if ids else None
    pickle.dump(xg.fit(sh[xg.window(sh, season) & ~sh.game_id.isin([int(i) for i in ids])]), open(model_f, "wb"))
    env = {"NHL_XG_MODEL": str(model_f)}
    ready = []
    for gid in ids:
        pbp_f = DATA / "target" / f"{gid}_pbp.json"
        if not pbp_f.exists():
            print(f"{gid}: not fetched"); continue
        pbp = json.loads(pbp_f.read_text())
        date = pbp["gameDate"]
        gotn = f'{pbp["awayTeam"]["abbrev"]}@{pbp["homeTeam"]["abbrev"]}' in gotn_today(date)
        flag = ["--gotn"] if gotn else []
        r = run([sys.executable, "nhl/game/write_story.py", gid] + flag, env)
        if r.returncode: print(f"{gid}: no Claude copy, using the automatic copy")
        else: run([sys.executable, "social/fact_lock.py", "nhl", gid, date, pbp["homeTeam"]["abbrev"]], env)   # cut every sentence the game doesn't confirm
        r = run([sys.executable, "nhl/game/recap.py", gid, "--cards"] + flag, env)
        png = HERE / "drafts" / f"recap_{gid}.png"
        if r.returncode or not png.exists():
            print(f"{gid}: render failed"); continue
        fr = run([sys.executable, "nhl/game/recap.py", gid, "--facts"] + flag, env)
        facts = json.loads(fr.stdout.strip().splitlines()[-1])
        pre_src = facts.pop("pregame_source", "v2")
        if pre_src != "card" and date >= card_prior.FROM:   # shows on the run page: the card and recap may differ
            print(f"::warning::{gid}: no Tonight card number; the recap opens on pregame v2")
        sf = HERE / "stories" / f"{gid}.json"
        story = json.loads(sf.read_text()) if sf.exists() else {}
        x_text, bsky_text = caption(facts, story, pbp, gotn, style)
        alt = page_alt(facts)
        out = GFX / date
        out.mkdir(parents=True, exist_ok=True)
        shutil.copy(png, out / f"{gid}.png")
        from PIL import Image, ImageChops
        im = Image.open(out / f"{gid}.png").convert("RGB")
        w, h = im.size
        ink = ImageChops.difference(im, Image.new("RGB", im.size, im.getpixel((2, 2)))).getbbox() or (0, 0, w, h)
        scores = (str(pbp["homeTeam"]["score"]), str(pbp["awayTeam"]["score"]))
        checks = {
            "graphic exists": (out / f"{gid}.png").stat().st_size > 200_000 and w == 2400,
            "fits the 8.5 x 11 page": h <= 3106,
            "nothing past the side margins": ink[0] >= 80 and ink[2] <= w - 80,
            "caption fits X": len(x_text) + x_text.count("⬇") <= 280,
            "final score in caption": all(s in x_text.split("\n")[0] for s in scores),
        }
        sys.path.append(str(HERE.parent.parent / "social"))
        fails = claim_fails(pbp, facts, story, x_text, date)
        for f_ in fails:
            checks[f_] = False
        from visual.phone import recap_cards
        cards = recap_cards.publish(HERE / "drafts" / f"recap_{gid}_cards.json", out, gid)   # these post; the full page is still saved
        (out / f"{gid}.flaw").unlink(missing_ok=True)
        for k in PAGE_LAYOUT if cards else ():   # a layout flaw on the page alone doesn't hold the cards (Eric, Dec 28 2026); the post watch reports it
            if not checks[k]:
                from visual.fit import flaw
                flaw(out / f"{gid}.png", f"NHL recap {gid}: failed \"{k}\""); checks.pop(k)
        bad = [k for k, ok in checks.items() if not ok]
        sys.path[:0] = [str(HERE.parent.parent / "social"), str(HERE.parent.parent)]
        from copyedit import compact
        cap = {"text": x_text, "text_bsky": bsky_text, "alt": alt[:1000], "game_id": gid, "png": f"{gid}.png",
               "built_at": dt.datetime.now(dt.timezone.utc).isoformat(),
               "facts": compact(facts), "headline": x_text.split("\n")[0],
               "pregame_source": pre_src,
               "gotn": gotn, "status": ("held: " + ", ".join(bad)) if bad else "auto",
               "copy": "claude" if story.get("written_by", "").startswith("claude") else "automatic"}
        cap["cards"] = cards
        (out / f"{gid}.json").write_text(json.dumps(cap, indent=1, ensure_ascii=False) + "\n")
        if bad:
            print(f"{gid}: HELD, failed checks: {', '.join(bad)}"); continue
        ready.append(f"{gid} {date}")
    print("ready:", *ready, sep="\n  ") if ready else print("nothing ready")


def next_post():
    """Oldest queued recap not yet posted. Game of the Night goes first within a day. One per run spaces posts out."""
    sys.path.insert(0, str(ROOT / "social"))
    from fresh import finished, pick
    import held
    due = []
    for c in sorted(GFX.glob("*/*.json")):
        cap = json.loads(c.read_text())
        mk = ROOT / f"graphics/posted/nhl-game-{c.stem}.json"
        done = json.loads(mk.read_text()) if mk.exists() else {}
        if cap.get("status") != "auto" or finished(done, c.parent.name):
            continue   # a recap missing one platform stays due (X only while it's current): post.py fills the missing one
        if dt.date.fromisoformat(c.parent.name) < dt.datetime.now(ET).date() - dt.timedelta(days=2):
            continue
        if held.redraw_pending(f"nhl-game-{c.stem}", cap): continue   # being drawn again
        if held.blocked(f"nhl-game-{c.stem}", held.shown(cap, c.parent)):   # held for its graphic: let the next game go
            continue
        due.append((bool(done), c.parent.name, not cap.get("gotn"), c.stem))  # never-posted first
    if due:
        _, d, _, gid = pick(due); print(f"{gid} {d}")
    else:
        print("")


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    {"candidates": lambda: candidates(), "fetch": lambda: fetch(args), "publish": lambda: publish(args),
     "next-post": lambda: next_post()}[cmd]()
