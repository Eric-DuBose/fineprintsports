"""NHL post-game recap, built from real play-by-play and The Fine Print's house models (nhl/game/SPEC.md, item 2).

python3 nhl/game/recap.py GAME_ID   ->  nhl/game/drafts/recap_GAME_ID.png
Data: NHL play-by-play (nhl/game/fetch_pbp.py). xG: FP-xG v1 (nhl/game/xg.py). Layout approved by Eric Dec 22 2026 (rules in DESIGN.md).
Copy lines (fine print, callouts, verdict, star notes) live in COPY below and are checked against the facts printed by gamedata.py.
"""
import json, math, pathlib, subprocess, sys

HERE = pathlib.Path(__file__).parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(HERE))
import build  # noqa: E402
import gamedata, league, team_colors  # noqa: E402

GAME_ID = int(next((x for x in sys.argv[1:] if x.isdigit()), 2026020470))
F = gamedata.build(GAME_ID)
FINAL_TAG = {"OT": "OT", "SO": "SO"}.get(F["outcome"], "")   # shown after the score
OUT = HERE / "drafts" / f"recap_{GAME_ID}.png"
hid, aid = F["hid"], F["aid"]
A, H = F["ab"][aid], F["ab"][hid]
AN, HN = F["A"]["commonName"]["default"], F["H"]["commonName"]["default"]
AP, HP = F["A"]["placeName"]["default"], F["H"]["placeName"]["default"]
if AP == HP: AP, HP = AN, HN   # Rangers vs. Islanders: both "New York"
build.PANEL_BG = "#F4EFE6"   # recap is on paper: keep brand colours, only darken for contrast (was tuned for a dark panel = neon blues)
for _t, _o in ((aid, hid), (hid, aid)):   # a goal the feed leaves out of the shot count still counts as a shot
    _s = F["A" if _t == aid else "H"]
    _s["sog"] = max(_s["sog"], sum(g["sa"] for g in F["goalies"][_o]) + sum(g["team"] == _t and g["tag"] == " (EN)" for g in F["goals"]))
AC, HC = build.team_inks(A, H)   # close primaries (CBJ/TBL) switch one team to an alternate brand colour
INK = {A: AC, H: HC}
END = F["end_m"]
GOALS = [(g["m"], A if g["team"] == aid else H) for g in F["goals"]]
SCORERS = [F["last"](g["scorer"]) + g["tag"] for g in F["goals"]]
PPS = [(s, A if t == aid else H, e) for s, t, e in F["pps"]]
SA = [(t, d, a, x) for t, d, a, x, st, g in F["SA"]]
SH = [(t, d, a, x) for t, d, a, x, st, g in F["SH"]]
GOAL_SHOT = {A: [g[0] for g in GOALS if g[1] == A], H: [g[0] for g in GOALS if g[1] == H]}
# one xG total everywhere on the page and in the caption: shots at an empty net are left out, as in Deserve to win
XGA, XGH = (sum(x[3] for x in F[k] if x[4] != "EN") for k in ("SA", "SH"))
EN_SHOT = {A: {x[0] for x in F["SA"] if x[4] == "EN"}, H: {x[0] for x in F["SH"] if x[4] == "EN"}}
ENG = {t: sum(g["tag"] == " (EN)" for g in F["goals"] if F["ab"][g["team"]] == t) for t in (A, H)}
DTW_A = round((1 - F["dtw_home"]) * 100, 1)
import datetime as _dt, brand  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402
_start = _dt.datetime.fromisoformat(F["start_utc"].replace("Z", "+00:00")).astimezone(ZoneInfo("America/New_York"))   # EST or EDT
DATELINE = _start.strftime("%A, %B %-d, %Y").upper()
OZ_A = F["oz"][aid] / (F["oz"][aid] + F["oz"][hid]) * 100
wp_at = F["wp_at"]


def clock(m):
    """Game minute as period and time, to the second. A shot at the buzzer belongs to the period that just ended."""
    s = round(m * 60)
    per = min(max(s - 1, 0) // 1200, 3)
    t = s - per * 1200
    return f"{['1st', '2nd', '3rd', 'OT'][per]} {t // 60}:{t % 60:02d}"


ZONES = [  # (name, label anchor ft (x, y), test(x_ft, y_ft)) — y = feet out from the goal line, x = feet from center
    ("Inner slot", (0, 13), lambda x, y: y < 20 and abs(x) < 9 + y * 0.1),
    ("High slot", (0, 29), lambda x, y: 20 <= y < 38 and abs(x) < 14),
    ("Left circle", (-27, 17), lambda x, y: y < 38 and x < 0),
    ("Right circle", (27, 17), lambda x, y: y < 38 and x >= 0),
    ("Point", (0, 52), lambda x, y: True),
]


def zone_of(x, y):
    return next(n for n, _, f in ZONES if f(x, y))


def ordinal(n):
    return f"{n:,}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def star(n, c, r=21):
    """Five-point star, sharp corners, with the rank inside."""
    p = " ".join(f"{r + q * math.sin(math.pi * k / 5):.2f},{r + 1 - q * math.cos(math.pi * k / 5):.2f}" for k in range(10) for q in ((r - .5) if k % 2 == 0 else (r - .5) * .5,))
    return (f'<svg width="{2*r}" height="{2*r}" viewBox="0 0 {2*r} {2*r}"><polygon points="{p}" fill="{c}"/>'
            f'<text x="{r}" y="{r+7}" text-anchor="middle" font-size="15.5" font-weight="800" fill="#F4EFE6">{n}</text></svg>')


CSS = """
:root{--paper:#F4EFE6;--ink:#1A1612;--mute:#4A4238;--red:#B4361B}
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1200px;background:var(--paper)}
body{font-family:Inter,sans-serif;color:var(--ink);-webkit-font-smoothing:antialiased;font-variant-numeric:tabular-nums}
.page{width:1200px;min-height:1640px;padding:14px 44px 10px;display:flex;flex-direction:column;position:relative}
h1,.lora,.ls td.t,.cn{font-family:Lora,serif}
.mast{display:grid;grid-template-columns:1fr auto 1fr;align-items:center;padding-bottom:8px;margin-bottom:10px;border-bottom:2px solid var(--ink)}
.mast>div:last-child{justify-self:end}
.dateline{font-size:12.5px;font-weight:800;letter-spacing:.24em;color:var(--ink)}
.top{display:flex;justify-content:space-between;align-items:center;border-bottom:3px double var(--ink);padding-bottom:10px;margin-top:4px}
h1{font-weight:700;font-size:var(--h1,50px);line-height:1.04;margin-top:4px;white-space:nowrap}
.ls{border-collapse:collapse;font-size:18px;font-weight:700}
.ls th{font-size:12.5px;letter-spacing:.14em;color:var(--mute);padding:0 9px 3px;text-align:center}
.ls td{padding:5px 10px;text-align:center;border-top:1px solid #1A161230}.ls td.t{text-align:left;font-size:21px}
.ls td.f{font-size:25px;font-weight:800}.ls th small{display:block;font-size:9px;letter-spacing:.1em;margin-top:1px}
.row{display:flex;gap:26px;margin-top:12px}
.panel{border-top:4px solid var(--ink);padding-top:6px}
.ph{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:4px}
.ph h2{font-size:12.5px;font-weight:800;letter-spacing:.18em}.ph em{font-style:normal;font-size:12.5px;font-weight:700;color:var(--mute)}
footer{display:flex;justify-content:space-between;gap:24px;border-top:1px solid var(--ink);padding-top:7px;margin-top:auto;font-size:11px;color:#3B342C;line-height:1.5}
footer b{color:var(--ink)}
"""


# sample faceoffs by dot: (x ft, y ft, CAR wins, TBL wins, CAR xG within 20s of its wins, TBL xG ...). Carolina attacks right.


def _records():
    """{team: (w, l, otl, points)} after this game. The NHL standings feed can lag the final by an hour, so its row only
    counts when it shows one more game than yesterday's snapshot; otherwise this result is added to that snapshot."""
    import csv, datetime as dt
    f = HERE / "data" / "target" / f"{GAME_ID}_standings.json"   # written by live.py right after the final
    feed = {t["teamAbbrev"]["default"]: t for t in json.loads(f.read_text()).get("standings", [])} if f.exists() else {}
    row = lambda p: {r["team"]: r for r in csv.DictReader(open(p))} if p.exists() else {}
    before = row(ROOT / f"data/standings_{dt.date.fromisoformat(str(F['date'])) - dt.timedelta(days=1)}.csv")
    after = row(ROOT / f"data/standings_{F['date']}.csv")
    out = {}
    regular = str(GAME_ID)[4:6] == "02"
    for me, other in ((F["A"], F["H"]), (F["H"], F["A"])):
        t = A if me is F["A"] else H
        if t in feed and (not regular or t not in before or feed[t]["gamesPlayed"] == int(before[t]["gp"]) + 1):
            w, l, o = (feed[t][k] for k in ("wins", "losses", "otLosses"))
        elif t in before:
            w, l, o = (int(before[t][k]) for k in ("w", "l", "otl"))
            if me["score"] > other["score"]: w += 1
            elif F["outcome"] in ("OT", "SO"): o += 1
            else: l += 1
        elif t in after:
            w, l, o = (int(after[t][k]) for k in ("w", "l", "otl"))
        else: continue
        out[t] = (w, l, o, 2 * w + o)
    return out


def record(abbr):
    r = _records().get(abbr)
    return "{}-{}-{}".format(*r[:3]) if r else ""


def points(abbr):
    r = _records().get(abbr)
    return r[3] if r else ""


def hd(sh):  # inner-slot unblocked shots
    return sum(1 for t, d, a, x in sh if zone_of(d * math.sin(math.radians(a)), d * math.cos(math.radians(a))) == "Inner slot")


# ---------- copy (Reporter) ----------
# Automatic copy below is built only from numbers in F. nhl/game/stories/<game_id>.json (Claude, via write_story.py,
# or a hand edit) overrides any field: fine_print, calls [[big, text] x4], vt, kicker, post, alt.
WIN_HOME = F["H"]["score"] > F["A"]["score"]
WT, LT = (H, A) if WIN_HOME else (A, H)                     # abbreviations
WP_, LP_ = (HP, AP) if WIN_HOME else (AP, HP)               # places
WN_, LN_ = (HN, AN) if WIN_HOME else (AN, HN)               # nicknames
XGW, XGL = (XGH, XGA) if WIN_HOME else (XGA, XGH)
GW, GL = (F["H"]["score"], F["A"]["score"]) if WIN_HOME else (F["A"]["score"], F["H"]["score"])
SOGW, SOGL = (F["H"]["sog"], F["A"]["sog"]) if WIN_HOME else (F["A"]["sog"], F["H"]["sog"])
_lw = (lambda m: 1 - wp_at(m)) if WIN_HOME else wp_at      # loser's win chance
# the loser's best moment in the game: from the first goal on, since before it the chart only carries the pregame
# chance (a favorite that lost was "at its peak" at puck drop, which is no story); no goals, no peak
_first = -int(-GOALS[0][0] * 10 // 1) if GOALS else None   # first tenth of a minute at or after the first goal
peak_m, peak = (max(((m / 10, _lw(m / 10)) for m in range(_first, max(_first + 1, int(min(END, 65) * 10) - 1))), key=lambda q: q[1])
                if GOALS else (0.0, 0.0))
PRE_L = _lw(0)   # the loser's chance at puck drop


def wpct(v):
    """A win chance in whole percent. Nobody is at 100 or 0 until the game is over (Eric, Dec 29 2026: Tampa Bay at "100%" with 6 seconds left, then lost)."""
    return min(99, max(1, round(v * 100))) if 0 < v < 1 else round(v * 100)


NUM = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}
GSTAR = F["stars"][0]
WHEN = {"OT": " in overtime", "SO": " in a shootout"}.get(F["outcome"], "")


def left_txt(m):
    if m >= 60: return f"{int(m - 60)}:{round((m - 60) % 1 * 60):02d} into overtime"
    r = (20 - m % 20); per = ["first", "second", "third"][int(m // 20)]
    return f"{int(r)}:{round(r % 1 * 60):02d} left in the {per}" if per != "third" else f"{int(r)}:{round(r % 1 * 60):02d} left"


def auto_copy():
    xg_lead = WP_ if XGW >= XGL else LP_
    s1 = (f"{WP_} beat {LP_} {GW}-{GL}{WHEN}" + (f" and won the expected-goals battle {XGW:.2f} to {XGL:.2f}." if XGW >= XGL
          else f", even though {LP_} won the expected-goals battle {XGL:.2f} to {XGW:.2f}."))
    fin = []
    gw, gl = GW - ENG[WT], GL - ENG[LT]   # finishing is judged on goals scored with a goalie in net
    for pl, g, x, en in ((WP_, gw, XGW, ENG[WT]), (LP_, gl, XGL, ENG[LT])):
        if g - x >= 1.0: fin.append(f"{pl} turned {x:.2f} expected goals into {NUM.get(g, g)}" + (", before the empty net" if en else ""))
    s2 = (" and ".join(fin) + ". ") if fin else ""
    # a loser who never got past two-in-three has no comeback story; one who stood higher at puck drop has no "best" to claim
    peak_story = peak >= .65 and peak > PRE_L
    gk = max((g for t in F["goalies"] for g in F["goalies"][t]), key=lambda g: abs(g["gsax"]))
    gk_story = abs(gk["gsax"]) >= 1.5
    s3 = (f"{LP_}'s win chance peaked at {wpct(peak)}% with {left_txt(peak_m)}." if peak_story else
          (f"{gk['name']} saved {gk['saves']} of {gk['sa']}, {abs(gk['gsax']):.1f} goals {'better' if gk['gsax'] > 0 else 'worse'} than expected." if gk_story else ""))
    slot_w, slot_l = hd(SA if not WIN_HOME else SH), hd(SH if not WIN_HOME else SA)
    cands = []
    if peak_story: cands.append((f"{wpct(peak)}%", f"{LP_}'s best win chance, with {left_txt(peak_m)}"))
    cands.append((f"{max(SOGW, SOGL)}-{min(SOGW, SOGL)}", f"Shots on goal for {WP_ if SOGW >= SOGL else LP_}"))
    cands.append((f"{max(XGW, XGL):.2f}", f"Expected goals for {xg_lead}, to {min(XGW, XGL):.2f}"))
    if gk_story: cands.append((f"{gk['gsax']:+.1f}", f"Goals saved above expected by {gk['name']} ({gk['saves']} of {gk['sa']})"))
    if max(slot_w, slot_l) >= 1.5 * max(1, min(slot_w, slot_l)):
        cands.append((f"{max(slot_w, slot_l)}-{min(slot_w, slot_l)}", f"Inner-slot chances, {WP_ if slot_w >= slot_l else LP_} on top"))
    cands.append((f"{GSTAR['gs']:.2f}", f"Game Score for {GSTAR['name']}, the first star"))
    cands.append((f"{max(OZ_A, 100 - OZ_A):.0f}%", f"Estimated offensive-zone time for {AP if OZ_A >= 50 else HP}"))
    calls = cands[:4]
    lucky = max(((pl, g, x) for pl, g, x in ((WP_, gw, XGW), (LP_, gl, XGL))), key=lambda t: t[1] - t[2])
    vt = f"Replaying every shot at league-average goaltending, {AP} wins {DTW_A:.1f}% of the time."
    if lucky[1] - lucky[2] >= 0.75:
        vt += f" {lucky[0]}'s finishing made the difference: {NUM.get(lucky[1], lucky[1])} goals on {lucky[2]:.2f} expected."
    return dict(fine_print=(s1 + " " + s2 + s3).strip(), calls=calls, vt=vt)


def verdict_line():
    lead, p = (AP, DTW_A) if DTW_A >= 50 else (HP, 100 - DTW_A)
    if p >= 70: return f"{lead} carried the play."
    if p >= 57: return f"{lead} had the better of it."
    return "A coin flip on the shots."


import json as _json  # noqa: E402
STORY_F = HERE / "stories" / f"{GAME_ID}.json"
STORY = _json.loads(STORY_F.read_text()) if STORY_F.exists() else {}
COPY = {**auto_copy(), "verdict": verdict_line(), **{k: v for k, v in STORY.items() if k in ("fine_print", "calls", "vt", "verdict")}}
GOTN = "--gotn" in sys.argv
KICKER = STORY.get("kicker") or ("GAME OF THE NIGHT" if GOTN else "")


def star_note(s):
    if s["goalie"]:
        return f'{s["saves"]} saves on {s["sa"]} shots, {s["gsax"]:+.1f} GSAE'.replace("-", "\u2212")
    bits = []
    if s["g"]: bits.append(f'{s["g"]} goal{"s" if s["g"] > 1 else ""}')
    if s["a"]: bits.append(f'{s["a"]} assist{"s" if s["a"] > 1 else ""}')
    bits.append(f'{s["ixg"]:.2f} individual xG')
    bits.append(f'{s["sog"]} shot{"s" if s["sog"] != 1 else ""}')
    return ", ".join(bits)


POS = {"C": ", center", "L": ", left wing", "R": ", right wing", "D": ", defense"}


def star_more(s):
    if s["goalie"]:
        ga_ = s["sa"] - s["saves"]
        return f'{ga_} goal{"" if ga_ == 1 else "s"} allowed · {s["saves"] / max(s["sa"], 1):.3f} save percentage'.replace(" 0.", " .")
    n = lambda k, w: [f'{s[k]} {w}{"s" if s[k] != 1 else ""}'] if s.get(k) else []
    return " · ".join([f'{s["toi"]} played', (f'{s["pm"]:+d} on ice' if s["pm"] else "even on ice").replace("-", "\u2212")] + n("hits", "hit") + n("blk", "block") + n("tk", "takeaway"))


def seq_svg(w=1112):
    """Every unblocked shot in game order, by period: G = goal, small triangle = a high-quality chance (15%+ to score), small dot = any other try."""
    lb, rw = 44, 92; x0, x1 = lb, w - rw; pitch, off = (46 if F["ot"] else 52), 11; out = ""; y = 8
    pers = [("1st", 0, 20), ("2nd", 20, 40), ("3rd", 40, 60)] + ([("OT", 60, 65)] if F["ot"] else [])
    for lab, a, b in pers:
        yc = y + pitch / 2
        X = lambda m: x0 + (x1 - x0) * (m - a) / 20
        for s, t, e in PPS:
            lo, hi = max(s, a), min(e, b)
            if hi > lo: out += f'<rect x="{X(lo):.1f}" y="{yc-off-10}" width="{X(hi)-X(lo):.1f}" height="{2*off+20}" fill="{HC if t == H else AC}" fill-opacity=".10"/>'
        if a: out += f'<line x1="0" x2="{w}" y1="{y}" y2="{y}" stroke="#1A1612" stroke-width="1.2"/>'
        out += f'<text x="0" y="{yc+5}" font-size="14.5" font-weight="800" fill="#1A1612">{lab}</text><line x1="{x0}" x2="{X(b)}" y1="{yc}" y2="{yc}" stroke="#1A1612" stroke-opacity=".2"/>'
        for sh, c, tm, dy in ((SA, AC, A, -off), (SH, HC, H, off)):
            rows = [(t, xg) for t, d, ang, xg in sh if a <= t < b or (b == 60 and t == 60) or (lab == "OT" and t >= 60)]
            goals = GOAL_SHOT[tm]; gx = [X(g) for g in goals if a <= g < b]
            for t, xg in rows:
                isg = any(abs(t - g) < .012 for g in goals); px = X(t)
                if isg: continue
                if any(abs(px - q) < 11 for q in gx): continue
                if xg >= .15: out += f'<polygon points="{px:.1f},{yc+dy-4.6} {px-4.6:.1f},{yc+dy+3.6} {px+4.6:.1f},{yc+dy+3.6}" fill="{c}"/>'
                else: out += f'<circle cx="{px:.1f}" cy="{yc+dy}" r="2.4" fill="{c}" fill-opacity=".6"/>'
            for px in gx: out += f'<text x="{px:.1f}" y="{yc+dy+7}" text-anchor="middle" font-size="20" font-weight="900" fill="{c}" stroke="#F4EFE6" stroke-width="4" paint-order="stroke">G</text>'
            out += f'<text x="{w}" y="{yc+dy+5}" text-anchor="end" font-size="14.5" font-weight="800" fill="{c}">{tm} {sum(x for t, x in rows if t not in EN_SHOT[tm]):.2f}</text>'
        y += pitch
    return f'<svg width="{w}" height="{y+4}" viewBox="0 0 {w} {y+4}">{out}</svg>'

def chances():
    """Tonight's numbers mirrored around their names, each with one comparison that suits it (Eric, Dec 21-22 2026): a percentile
    among every team game this season, the gap to an average game in whole numbers, the share of the team's own offense, or
    the team's own season average. A darker chip is a better number."""
    def inner(dp, la):   # same distance-and-angle placement as the rink map, so the counts agree
        an, q = math.atan2(la, max(dp, .1)), math.hypot(dp, la)
        return zone_of(max(-41, min(41, q * math.sin(an))), max(0, min(62, q * math.cos(an)))) == "Inner slot"
    T = league.table(F, inner); N = len(T)
    T = T.round(6); PCT = (T.rank(method="min") - 1) / N   # share of team games with a lower number
    AVG = T.mean()
    v = {t: T.loc[(GAME_ID, t)] for t in (aid, hid)}
    mm = lambda x: f"{int(round(x)) // 60}:{int(round(x)) % 60:02d}"
    sg = lambda x: "0.0%" if abs(x) < .0005 else f"{x*100:+.1f}%".replace("-", "\u2212")
    R = {"xg5": ("xG (5-on-5)", lambda t: f"{v[t].xg5:.2f}"), "xg": ("xG (all)<sup>1</sup>", lambda t: f"{v[t].xg:.2f}"),
         "hq": ("High-quality chances<sup>2</sup>", lambda t: f"{v[t].hq:.0f}"), "slot": ("Inner-slot shots", lambda t: f"{v[t].slot:.0f}"),
         "ppg": ("Power-play goals", lambda t: f'{F["ppg"][t]} for {F["ppo"][t]}'), "ppxg": ("Power-play xG", lambda t: f"{v[t].ppxg:.2f}"),
         "lead": ("Time in the lead", lambda t: mm(v[t].lead)), "oz": ("Off. zone time (est.)", lambda t: f"{v[t].oz*100:.1f}%"),
         "fo": ("Faceoffs won", lambda t: f'{F["fo_wins"][t]} ({v[t].fo*100:.0f}%)'), "foxg": ("xG off faceoffs<sup>3</sup>", lambda t: f"{v[t].foxg:.2f}"),
         "imp": ("Faceoff win impact<sup>3</sup>", lambda t: sg(v[t].imp))}
    G = [("Percentile", ["xg5", "xg", "oz", "lead"]), ("vs. avg", ["hq", "slot"]), ("Share", ["ppg", "ppxg", "foxg"]), ("Usual", ["fo", "imp"])]

    def tint(c, a, txt):
        mix = "#" + "".join(f"{round(int(c[n:n+2], 16) * a + p * (1 - a)):02x}" for n, p in ((1, 0xF4), (3, 0xEF), (5, 0xE6)))
        ink = max(("#F4EFE6", "#1A1612"), key=lambda o: team_colors.contrast(o, mix))
        return f'<i style="background:{mix};color:{ink}">{txt}</i>'

    def chip(h, k, t, c):
        if h == "Usual":   # the team's own season average; shaded when this game beat it
            u = T.xs(t, level="team_id")[k].mean(); return tint(c, .38 if v[t][k] > u else .07, f"{u*100:.0f}%" if k == "fo" else sg(u))
        if h == "Percentile":
            q = PCT.loc[(GAME_ID, t), k]; return tint(c, .07 + .85 * q ** 2.2, ordinal(int(q * 100)))
        if h == "Share":   # how much of the team's own goals (or xG) came this way
            # power-play goals: the league's count, the same one printed beside it (it counts a power-play goal into an empty net)
            got, of = (F["ppg"][t], sum(g["team"] == t for g in F["goals"])) if k == "ppg" else (v[t][k], v[t].xg)
            return tint(c, .07 + .85 * min(got / of, 1), f"{got / of * 100:.0f}%") if of else tint(c, .07, "\u2013")
        if h == "vs. avg":
            d = v[t][k] - AVG[k]; z = max(-1, min(1, d / T[k].std() / 2)); dp = 2 if k in ("ppxg", "foxg") else 0
            if dp == 0: d = v[t][k] - round(AVG[k])   # counts compare whole to whole: 7 against a typical 5 is +2
            return tint(c, .07 + .85 * max(z, 0) ** .8, "0" if abs(d) < .5 * 10 ** -dp else f"{d:+.{dp}f}".replace("-", "\u2212"))

    TITLE = {"vs. avg": "Above or below an average NHL game", "Share": "Share of that team's own goals or xG", "Usual": "That team's season average"}
    out = ""
    for n, (h, ks) in enumerate(G):
        out += f'<div class="gt">{TITLE[h]}</div>' if n else (
            f'<div class="ch hd2" style="height:24px"><span>{h}</span><b style="color:{AC}">{A}</b><span></span><b style="color:{HC}">{H}</b><span>{h}</span></div>')
        out += '<div class="cg">' + "".join(f'<div class="ch r-{k}">{chip(h, k, aid, AC)}<b>{R[k][1](aid)}</b><span>{R[k][0]}</span><b>{R[k][1](hid)}</b>{chip(h, k, hid, HC)}</div>' for k in ks) + "</div>"
    return out


def goal_shots():
    """Goals in order with their shot: (no., minute, team, scorer, shot tuple or None)."""
    shot = {(round(x[0], 3), t): x for t, L in ((A, F["SA"]), (H, F["SH"])) for x in L if x[5]}
    return [(n + 1, m, t, who, shot.get((round(m, 3), t))) for n, ((m, t), who) in enumerate(zip(GOALS, SCORERS))]


def disc(n, c, r=10, fs=13):
    return (f'<svg width="{2*r}" height="{2*r}" style="vertical-align:-2px;margin:-3px 0"><circle cx="{r}" cy="{r}" r="{r}" fill="{c}"/>'
            f'<text x="{r}" y="{r+4.6*fs/13:.1f}" text-anchor="middle" font-size="{fs}" font-weight="800" fill="#F4EFE6">{n}</text></svg>')


def swing4():
    gs_, kind = goal_shots(), {round(g["m"], 3): g["shot"] for g in F["goals"]}
    wh = F["H"]["score"] > F["A"]["score"]; WC, WN = (HC, HN) if wh else (AC, AN)
    f = lambda v: "<1%" if 0 < v < .005 else ">99%" if .995 <= v < 1 else f"{v*100:.0f}%"
    w = lambda m: wp_at(m) if wh else 1 - wp_at(m)
    ga = gh = 0; prev = w(0)
    pad = max(1.4, min(7.5, (274 / (len(gs_) + 1 + (F["outcome"] == "SO")) - 21) / 2))
    out = (f'<table class="swt sw4" style="--p:{pad:.1f}px"><tr><th></th><th></th><th style="text-align:left">Shot</th><th>xG</th><th>{A}-{H}</th><th style="color:{WC}">{WN} win</th><th>Move</th></tr>'
           f'<tr><td>Puck drop</td><td></td><td></td><td></td><td><b>0-0</b></td><td style="color:{WC}"><b>{f(prev)}</b></td><td></td></tr>')
    for n, m, t, who, q in gs_:
        ga += t == A; gh += t == H; p = w(m + .02); d = abs(p - prev); prev = p; c = HC if t == H else AC
        kd = {"wrist": "Wrist/snap", "snap": "Wrist/snap"}.get(kind.get(round(m, 3), ""), kind.get(round(m, 3), "").replace("-", " ").capitalize())
        what = (f"{kd}, " if kd else "") + f"{q[1]:.0f} ft" if q else ""
        out += (f'<tr><td>{clock(m)}</td><td style="color:{c}">{disc(n, c)} <b>{who}</b></td><td style="text-align:left">{what}</td><td>{f"{q[3]:.2f}" if q else ""}</td><td><b>{ga}-{gh}</b></td>'
                f'<td style="color:{WC}"><b>{f(p)}</b></td><td><b style="color:{c}">{f"+{d*100:.0f}" if round(d*100) else "<1"}</b></td></tr>')
    if F["outcome"] == "SO":
        out += f'<tr><td>Shootout</td><td style="color:{WC}"><b>{WN}</b></td><td></td><td></td><td><b>{F["A"]["score"]}-{F["H"]["score"]}</b></td><td style="color:{WC}"><b>100%</b></td><td></td></tr>'
    out += "</table>"
    if len(gs_) <= 5:   # quiet scoreboard: the best chances that stayed out fill the room
        miss = sorted([(x, t) for t, L in ((A, F["SA"]), (H, F["SH"])) for x in L if not x[5] and x[4] != "EN"], key=lambda z: -z[0][3])[:6 - len(gs_)]
        names = {round(m_, 3): F["last"](p_) for m_, p_ in zip(F["gs"].minute, F["gs"].p1)}
        out += f'<div class="mh">Best chances kept out</div><table class="swt sw4" style="--p:5px">' + "".join(
            f'<tr><td>{clock(x[0])}</td><td style="color:{HC if t == H else AC}"><b>{names.get(round(x[0], 3), "")}</b></td><td style="text-align:left">{x[1]:.0f} ft</td><td><b>{x[3]*100:.0f}% to score</b></td></tr>' for x, t in miss) + "</table>"
    return out


def grid4(w=476, ch=25.5, y0=39, fs=(13.5, 15, 16, 12)):   # fs: team names, goal counts, percentages, the dot for under 0.5%
    """Deserve to Win as a score grid: every goalie-faced shot replayed, exact chance of each score after 60 minutes (or OT shots taken)."""
    pa = gamedata._pmf([x[3] for x in F["SA"] if x[4] != "EN"]); ph = gamedata._pmf([x[3] for x in F["SH"] if x[4] != "EN"])
    fa, fh = F["A"]["score"], F["H"]["score"]
    if F["outcome"] == "SO": fa = fh = min(fa, fh)
    R, C = 8, 7
    top = lambda p, k: [p[i] if i < len(p) else 0 for i in range(k - 1)] + [sum(p[k - 1:])]
    a, h = top(pa, R), top(ph, C)
    J = [[a[r] * h[c] for c in range(C)] for r in range(R)]; mx = max(map(max, J))
    cw, x0 = (w - 62) / C, 62
    mix = lambda c, k: "#" + "".join(f"{round(int(c[i:i+2], 16) * k + v * (1 - k)):02x}" for i, v in ((1, 0xF4), (3, 0xEF), (5, 0xE6)))
    o = f'<text x="{x0 + cw*C/2}" y="13" text-anchor="middle" font-size="{fs[0]}" font-weight="800" fill="{HC}">{HN} goals</text>'
    o += f'<text transform="translate(13,{y0 + ch*R/2}) rotate(-90)" text-anchor="middle" font-size="{fs[0]}" font-weight="800" fill="{AC}">{AN} goals</text>'
    win = [(J[r][c], r, c) for r in range(R - 1) for c in range(C - 1) if (r > c if DTW_A >= 50 else c > r)]
    _, r_, c_ = max(win)   # the likeliest score that has the Deserve to win team ahead
    o += f'<rect x="{x0+cw*c_+4:.1f}" y="{y0+ch*r_+2}" width="{cw-8:.1f}" height="{ch-4}" fill="{AC if DTW_A >= 50 else HC}" fill-opacity=".2"/>'
    for c in range(C): o += f'<text x="{x0+cw*(c+.5)}" y="{y0-7}" text-anchor="middle" font-size="{fs[1]}" font-weight="800" fill="{HC}">{c}{"+" if c == C-1 else ""}</text>'
    for r in range(R):
        y = y0 + ch * r
        o += f'<text x="{x0-14}" y="{y+ch/2+5.5}" text-anchor="middle" font-size="{fs[1]}" font-weight="800" fill="{AC}">{r}{"+" if r == R-1 else ""}</text><line x1="{x0-28}" x2="{w}" y1="{y}" y2="{y}" stroke="#1A1612" stroke-opacity=".13"/>'
        for c in range(C):
            v = J[r][c]; col = AC if r > c else HC if c > r else "#1A1612"
            if v >= .005: o += f'<text x="{x0+cw*(c+.5):.1f}" y="{y+ch/2+6}" text-anchor="middle" font-size="{fs[2]}" font-weight="700" fill="{mix(col, .6 + .4 * v / mx)}">{v*100:.0f}%</text>'
            else: o += f'<text x="{x0+cw*(c+.5):.1f}" y="{y+ch/2+5}" text-anchor="middle" font-size="{fs[3]}" fill="#1A1612" fill-opacity=".35">·</text>'
    r, c = min(fa, R - 1), min(fh, C - 1)
    o += f'<rect x="{x0+cw*c+4:.1f}" y="{y0+ch*r+2}" width="{cw-8:.1f}" height="{ch-4}" fill="none" stroke="#1A1612" stroke-width="2.6"/>'
    return f'<svg width="{w}" height="{y0+ch*R+3}" viewBox="0 0 {w} {y0+ch*R+3}">{o}</svg>'


def rink4(w=700, k=3.5, fs=15, slot=True):   # fs: team labels; slot: name the dashed box
    """The sheet, away net left and home net right: heat = where the chances came from, numbered pucks = goals, rings = big chances that stayed out."""
    if F['ot'] and w == 700: k = 3.15; w = 652   # an overtime row needs the room
    hh = 85 * k; cy = hh / 2
    gl = 11 * k; blue = 75 * k; cxm = w / 2      # goal line and blue line, feet from the end boards
    def pt(x, t):   # shot tuple -> pixels; away attacks left, home attacks right
        dp, la = x[1] * math.cos(math.radians(x[2])), x[1] * math.sin(math.radians(x[2]))
        px, py = gl + dp * k, cy + la * k
        py = max(20, min(hh - 20, py))
        return (px, py) if t == A else (w - px, hh - py)
    o = ('<defs><filter id="hb" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="15"/></filter>'
         f'<clipPath id="ice"><rect x="2" y="2" width="{w-4}" height="{hh-4}" rx="{26*k}"/></clipPath></defs>'
         f'<rect x="2" y="2" width="{w-4}" height="{hh-4}" rx="{26*k}" fill="#FBF8F2"/><g clip-path="url(#ice)"><g filter="url(#hb)">')
    for t, L, c in ((A, F["SA"], AC), (H, F["SH"], HC)):
        for x in L:
            if x[4] == "EN": continue
            px, py = pt(x, t); o += f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{9+30*min(1, x[3])**.5:.1f}" fill="{c}" fill-opacity="{min(.95, .05+2.6*x[3]):.2f}"/>'
    o += '</g>'
    ln = lambda x, c, sw, d="": f'<line x1="{x:.1f}" x2="{x:.1f}" y1="0" y2="{hh}" stroke="{c}" stroke-width="{sw}" {d}/>'
    o += ln(cxm, "#B4361B", 4, 'stroke-dasharray="12 7"') + ln(blue, "#5E8FCB", 5) + ln(w - blue, "#5E8FCB", 5) + ln(gl, "#B4361B", 1.6) + ln(w - gl, "#B4361B", 1.6)
    for ex, sg in ((gl, 1), (w - gl, -1)):
        o += f'<path d="M{ex},{cy-6*k} A{6*k},{6*k} 0 0 {1 if sg > 0 else 0} {ex},{cy+6*k}" fill="#9CC3F5" fill-opacity=".55" stroke="#B4361B" stroke-width="1.3"/>'
        o += f'<rect x="{ex - (3.6*k if sg > 0 else 0):.1f}" y="{cy-3*k}" width="{3.6*k:.1f}" height="{6*k}" rx="3" fill="#F4EFE6" stroke="#1A1612" stroke-width="2"/>'
        sl = [(ex + sg * d_ * k, cy + l_ * k) for d_, l_ in ((0, -9), (20, -11), (20, 11), (0, 9))]
        o += f'<polyline points="{" ".join(f"{a_:.1f},{b_:.1f}" for a_, b_ in sl)}" fill="none" stroke="#1A1612" stroke-width="1.5" stroke-dasharray="5 4"/>'
        for q in (-22, 22):
            o += f'<circle cx="{ex+sg*20*k:.1f}" cy="{cy+q*k:.1f}" r="{15*k:.1f}" fill="none" stroke="#B4361B" stroke-opacity=".35" stroke-width="1.2"/>'
    o += '</g>'
    rings = []; pk = []
    for t, L, c in ((A, F["SA"], AC), (H, F["SH"], HC)):
        for x in L:
            if not x[5] and x[4] != "EN" and x[3] >= .15:
                px, py = pt(x, t); rings.append((t, px, py)); o += f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{4+13*x[3]:.1f}" fill="none" stroke="{c}" stroke-width="2.6"/>'
    for n, m, t, who, q in goal_shots():
        if not q: continue
        px, py = pt(q, t); pk.append([n, who, t, px, py, px, py])
    RR_ = 13
    for _ in range(200):   # nudge crowded pucks apart; a short line runs back to the true spot
        for i_, a_ in enumerate(pk):
            for b_ in pk[i_+1:]:
                dx, dy = b_[5] - a_[5], b_[6] - a_[6]; dd = math.hypot(dx, dy) or .01
                if dd < 2 * RR_ + 3:
                    if dd < .5: dx, dy, dd = 0, 1, 1
                    mv = (2 * RR_ + 3 - dd) / 2; a_[5] -= dx/dd*mv; a_[6] -= dy/dd*mv; b_[5] += dx/dd*mv; b_[6] += dy/dd*mv
    for n, who, t, px, py, x, y in pk:   # flight of the puck into the net
        c = AC if t == A else HC; nx = gl if t == A else w - gl
        o += f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{nx}" y2="{cy + max(-2.4*k, min(2.4*k, (py-cy)*.12)):.1f}" stroke="{c}" stroke-width="2.4" stroke-dasharray="1 5" stroke-linecap="round"/>'
        if math.hypot(x-px, y-py) > 3: o += f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{x:.1f}" y2="{y:.1f}" stroke="{c}" stroke-width="2"/>'
    for n, who, t, px, py, x, y in pk:
        c = AC if t == A else HC
        o += f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{RR_}" fill="{c}" stroke="#FBF8F2" stroke-width="2.5"/><text x="{x:.1f}" y="{y+5.6:.1f}" text-anchor="middle" font-size="16" font-weight="800" fill="#FBF8F2">{n}</text>'
    marks = [(q_[2], q_[5], q_[6]) for q_ in pk] + rings
    def slot_y(t):   # above or below the box, whichever is clearer of pucks and rings
        x_ = gl + 10 * k if t == A else w - gl - 10 * k
        room = lambda y_: min([math.hypot((mx - x_) * .5, my - y_) for tt, mx, my in marks if tt == t] or [99])
        return max((cy + 11 * k + 15, cy - 11 * k - 7), key=lambda y_: room(y_ - 4))
    for t in (A, H) if slot else ():
        o += f'<text x="{gl + 10*k if t == A else w - gl - 10*k:.1f}" y="{slot_y(t):.1f}" text-anchor="middle" font-size="11.5" font-weight="700" fill="#1A1612" paint-order="stroke" stroke="#FBF8F2" stroke-width="3.5">Inner slot</text>'
    o += f'<rect x="2" y="2" width="{w-4}" height="{hh-4}" rx="{26*k}" fill="none" stroke="#1A1612" stroke-width="3"/>'
    room_ = blue - 12 - 26*k + math.sqrt(max((26*k) ** 2 - (26*k - 14) ** 2, 0)) - 4   # blue line to the rounded corner
    shots_ = " shots" if .53 * fs * (len(max(AN, HN, key=len)) + 6) <= room_ else ""   # a long name (Golden Knights) stands alone, both teams alike, never cut off
    for t, nm_, c, x, an in ((A, AN, AC, blue - 12, "end"), (H, HN, HC, w - blue + 12, "start")):
        wd = 8.6 * fs / 15 * len(nm_ + shots_); mid = x - wd / 2 if an == "end" else x + wd / 2
        clear = lambda y_: min([math.hypot(max(abs(q_[5] - mid) - wd / 2, 0), q_[6] - y_) for q_ in pk] or [999])   # keep the label off every puck
        low = clear(hh - 19) < 22 and clear(19) > clear(hh - 19)
        o += f'<text x="{x}" y="{24 if low else hh-14}" text-anchor="{an}" font-size="{fs}" font-weight="800" fill="{c}" paint-order="stroke" stroke="#FBF8F2" stroke-width="4">{nm_}{shots_}</text>'
    return f'<svg width="{w}" height="{hh:.0f}" viewBox="0 0 {w} {hh:.0f}">{o}</svg>'


def goalies4():
    """One column per goalie who played: tonight, where it ranks, then the season."""
    z = F["szn"]; z = z[z.goalie_id.notna()].copy()
    z["inner"] = [zone_of(max(-41, min(41, math.hypot(d_, l_) * math.sin(math.atan2(l_, max(d_, .1))))), max(0, min(62, math.hypot(d_, l_) * math.cos(math.atan2(l_, max(d_, .1)))))) == "Inner slot" for d_, l_ in zip(z.depth, z.lat)]
    g = z.groupby(["goalie_id", "game_id"]).agg(x=("xg", "sum"), ga=("goal", "sum"), n=("goal", "size")).reset_index()
    g = g[g.n >= gamedata.MIN_SHOTS_PCT].sort_values("game_id"); g["s"] = g.x - g.ga
    tot = g.groupby("goalie_id").s.agg(["sum", "size"]); tot = tot[tot["size"] >= 10]["sum"]
    sg_ = lambda v: f"{v:+.1f}".replace("-", "\u2212") if abs(v) >= .05 else "0.0"
    rk = lambda s_, i: f"{sg_(s_[i])} <span>({ordinal(int((s_ > s_[i] + 1e-9).sum()) + 1)})</span>" if i in s_.index else short(i)
    allg = g.groupby("goalie_id").s.agg(["sum", "size"])
    short = lambda i: f"{sg_(allg['sum'][i])} <span>({int(allg['size'][i])} start{"s" if allg['size'][i] > 1 else ""})</span>" if i in allg.index else "–"
    def rank_in(d_, q):   # this start among every start of 15+ unblocked shots faced, season to date
        return f"{ordinal(int((d_.s > q['gsax'] + 1e-9).sum()) + 1)} of {len(d_):,}" if q["n"] >= gamedata.MIN_SHOTS_PCT else "–"
    own_, lg_ = (lambda q: rank_in(g[g.goalie_id == q["pid"]], q)), (lambda q: rank_in(g, q))
    cols = []
    for t, c in ((aid, AC), (hid, HC)):
        for q in F["goalies"][t]:   # everyone who played, in the order the box score lists them
            if not (q["sa"] or q["n"]): continue
            me = z[(z.game_id == GAME_ID) & (z.goalie_id == q["pid"])]; big = me[me.xg >= .15]; inn = me[me.inner]
            st = lambda d_: f"{int((d_.goal == 0).sum())} of {len(d_)}" if len(d_) else "–"
            sv = f'{q["saves"]/max(q["sa"],1):.3f}'; sv = sv[1:] if sv[0] == "0" else sv
            cols.append((q, t, c, me, [f'<span class="gn" style="color:{c}">{brand.team_logo("nhl", F["ab"][t], 30)}<b>{q["name"]}</b></span>', f'{sv} ({q["saves"]} of {q["sa"]})', f'{q["xga"]:.2f}',
                         f'<b style="color:{c}">{sg_(q["gsax"])}</b>', own_(q), lg_(q),
                         st(big), st(inn), rk(tot, q["pid"])]))
    cols.sort(key=lambda v: (v[1] != aid, v[3].minute.min() if len(v[3]) else 99))   # starter before reliever
    lab = ["", "Saves", "xGA", "GSAE<sup>4</sup>", "Rank (own starts)", "Rank (leaguewide)", "High-quality saves", "Slot saves", "GSAE (season)"]
    out = f'<table class="kt g4 n{len(cols)}">' + "".join("<tr>" + f"<td>{l}</td>" + "".join(f"<td>{v[4][i]}</td>" for v in cols) + "</tr>" for i, l in enumerate(lab)) + "</table>"
    return out, len(tot), len(cols)


def summary(W, L, ahead, behind):
    """Headline and one sentence: who made the better chances, then what settled it. xG leaves out empty-net shots."""
    wt, lt = (hid, aid) if W[3] == H else (aid, hid)
    nx = {aid: sum(x[3] for x in F["SA"] if x[4] != "EN"), hid: sum(x[3] for x in F["SH"] if x[4] != "EN")}
    xw, xl = nx[wt], nx[lt]; so, ot = F["outcome"] == "SO", F["ot"]
    head = (f"The {W[0]} never trailed and led for {ahead:.0f} minutes" if behind == 0 and ahead >= 15 else
            f"The {W[0]} trailed for {behind:.0f} minutes and came back to win" if behind >= 5 else
            f"The {W[0]} won it {'in a shootout' if so else 'in overtime' if ot else 'late'}")
    g = max(F["goalies"][wt], key=lambda q: q["sa"]); mine = [q for q in F["stars"] if q["team"] == wt and not q["goalie"]]
    top = max(mine, key=lambda q: (q["g"], q["a"], q["gs"])); helper = max(mine, key=lambda q: (q["a"], q["gs"]))
    did = ({2: "scored twice", 3: "had a hat trick"}.get(top["g"], f'scored {NUM.get(top["g"], top["g"])} times'))
    mygoals = [q for q in F["goals"] if q["team"] == wt]
    gw = mygoals[min(L[2], len(mygoals) - 1)] if mygoals else None   # the goal that put them past the loser's total (none: a 1-0 shootout)
    PER, sec = ("first", "second", "third"), round((60 - gw["m"]) * 60) if gw else -1
    if so: tail, plus = "won the shootout", False
    elif ot: tail, plus = f"{F['full'](F['goals'][-1]['scorer'])} won it in overtime", True
    elif 0 <= sec <= 300: tail, plus = f"{F['full'](gw['scorer'])} won it with " + (f"{sec} seconds left" if sec < 60 else f"{sec // 60}:{sec % 60:02d} left"), True
    elif g["gsax"] >= 1.5: tail, plus = f"{F['full'](g['pid'])} stopped " + (f"all {g['sa']} shots" if g["saves"] == g["sa"] else f"{g['saves']} of {g['sa']} shots"), True
    elif xl > xw and W[2] / max(F['H' if wt == hid else 'A']['sog'], 1) >= .16: tail, plus = f"scored {NUM.get(W[2], W[2])} times on just {F['H' if wt == hid else 'A']['sog']} shots", False
    elif top["g"] >= 2: tail, plus = f"{top['name']} {did}", True
    elif helper["a"] >= 3: tail, plus = f"{helper['name']} had {NUM[helper['a']]} assists", True
    else: tail, plus = f"{F['full'](gw['scorer'])} scored the winner in the {PER[int(gw['m'] // 20)]}", True
    said = head.endswith(("shootout", "overtime"))   # don't say it twice
    if said and ot and not so: tail = f"{F['full'](F['goals'][-1]['scorer'])} scored the winner"
    edge = f"{max(xw, xl):.2f} xG to {min(xw, xl):.2f}"
    if said and so: body = f"The chances were nearly even, {edge}." if abs(xw - xl) < .25 else f"The {(W if xw > xl else L)[0]} had the better chances, {edge}."
    elif abs(xw - xl) < .25: body = f"The chances were nearly even, {edge}, and {tail if plus else f'the {W[0]} {tail}'}."
    elif xl > xw: body = f"The {L[0]} had the better chances, {edge}, but {tail if plus else f'the {W[0]} {tail}'}."
    else: body = f"The {W[0]} had the better chances, {edge}, and {tail}."
    return head, body


def headline():
    """Winner, loser, and the printed headline and sentence."""
    wh = F["H"]["score"] > F["A"]["score"]
    W, L = ((HN, HC, F["H"]["score"], H), (AN, AC, F["A"]["score"], A)) if wh else ((AN, AC, F["A"]["score"], A), (HN, HC, F["H"]["score"], H))
    marks = sorted(GOALS) + [(END, None)]; d = 0; behind = 0; ahead = 0
    for (m, t), (m2, _) in zip(marks, marks[1:]):
        d += 1 if t == W[3] else -1; behind += (m2 - m) * (d < 0); ahead += (m2 - m) * (d > 0)
    story, body = summary(W, L, ahead, behind)
    return W, L, story, body


def page():
    ET = chances()
    G4, NGOAL, NCOL = goalies4()
    ls = F["linescore"]; ot = F["ot"]
    W, L, story, body = headline(); wh = W[3] == H
    dw = 100 - DTW_A if wh else DTW_A; fav = W if dw >= 50 else L
    xw, xl = (XGH, XGA) if wh else (XGA, XGH)
    stars = "".join(f'<div class="s3">{star(i+1, INK[F["ab"][s["team"]]])}<div><b style="color:{INK[F["ab"][s["team"]]]}">{s["name"]}</b>{POS.get(s.get("pos", ""), ", goalie" if s["goalie"] else "")}<br>{star_note(s)}<br>{star_more(s).split(" · goal")[0]}</div><b>{s["gs"]:.2f}</b></div>' for i, s in enumerate(F["stars"][:3]))
    tm = lambda T, tail: (f'<div class="tm" style="color:{T[1]}">{brand.team_logo("nhl", T[3], 58)}<h1>{T[0]} {T[2]}<span style="color:#1A1612">{tail}</span></h1>'
                          f'<div class="rec">{record(T[3])}, {points(T[3])} points</div></div>')
    css = CSS + """
.page{height:1553px;min-height:0;padding:14px 44px 10px} .page,.page *{font-family:Inter,sans-serif;font-feature-settings:normal!important;font-variant-numeric:normal!important}
.mast .wmk *{font-family:Lora,serif}
h1{letter-spacing:-.03em}.ph{margin-bottom:4px}.ph h2{font-size:19px;letter-spacing:0}.ph em{font-size:13px;color:#1A1612;font-weight:500}
.story{font-size:26px;font-weight:800;letter-spacing:-.02em;padding:8px 0 2px}.body{font-size:16px;line-height:1.35}
.swt,.kt{width:100%;border-collapse:collapse;font-size:14.5px}.swt td,.kt td{border-bottom:1px solid #1A161222;white-space:nowrap}.swt th,.kt th{font-size:13px;font-weight:800;text-align:right;padding:2px 4px}
.sw4 th{white-space:nowrap;padding:2px 3px}.sw4 td{padding:var(--p) 3px}.sw4 td:first-child{width:80px!important}.swt td:nth-child(n+3),.kt td:nth-child(n+2){text-align:right}.swt td:first-child{width:86px}
.mh{font-weight:800;font-size:14.5px;margin:12px 0 2px}
.dw{display:flex;align-items:center;gap:12px;margin:0 0 2px}.dw b{font-size:48px;line-height:1;letter-spacing:-.04em}.dw span{font-size:14.5px;line-height:1.3;font-weight:500}
.ls td.t{font-family:Inter!important}.s3{display:grid;grid-template-columns:42px 1fr auto;gap:10px;padding:5px 0;border-bottom:1px solid #1A161222;font-size:14.5px;line-height:1.3;align-items:center}.s3 .no{font-size:26px;font-weight:900}
.row{margin-top:auto;padding-top:13px;gap:44px} footer{margin-top:auto;font-size:12px;line-height:1.4;color:#1A1612!important}footer *{color:#1A1612!important}
.ls th,.ls th small{color:#1A1612}.ed td{padding:{ED}px 3px;font-size:14px}.ed th{padding:2px 3px}
.tm small{font-size:.62em}.hd{display:flex;gap:22px;align-items:flex-start}.tm{display:grid;grid-template-columns:auto auto;column-gap:12px;align-items:center;justify-content:start}.tm>:first-child{grid-row:1/3}.tm h1,.hd .tag{margin-top:0}.top{align-items:stretch!important;padding-bottom:0!important;gap:24px}.top .ls{margin-bottom:10px}.hd{align-items:stretch!important}.tm{grid-template-rows:auto 1fr;height:100%}.tm>:first-child{grid-row:1!important}.tm h1{padding-top:8px}.rec{grid-column:2;align-self:center;white-space:nowrap;font-size:21px;font-weight:700;text-align:center;padding-right:.4em;line-height:1}
sup{font-size:.68em;font-weight:700;line-height:0;margin:0 1px}.sum{display:flex;align-items:center;gap:6px;padding-top:4px}.sum img{margin:-6px 0 -8px -14px}.sum .story{padding:0 0 3px}.ch{display:grid;grid-template-columns:70px 1fr {LW}px 1fr 70px;align-items:center;font-size:14.5px;height:{CH}px}.ch b{text-align:center;white-space:nowrap}.ch span{text-align:center;white-space:nowrap}.ch>i{line-height:1.3!important}.ch i{font-style:normal;font-weight:700;text-align:center;border-radius:4px;line-height:1.38}.ch.r-fo{grid-template-columns:70px minmax(0,1fr) 90px minmax(0,1fr) 70px}.ch u{display:block}.r-fo b{letter-spacing:-.02em}.gt{font-size:13px;font-weight:800;text-align:center;height:19px;line-height:21px}.ch .w{padding:0 7px}.ch>i{margin:0 7px 0 3px}.ch>i:last-child{margin:0 3px 0 7px}.hd2,.hd2 *{font-size:13px;font-weight:800}.cg{border-top:1.5px solid #1A1612;padding:{CP}px 0}.fn{font-size:12px;text-align:right;line-height:1.3;margin-top:2px}.n4 td{padding-left:0!important;padding-right:0!important}
.g4 td{padding:{GP}px 3px;font-size:14.5px}.gn{display:inline-flex;align-items:center;gap:5px;font-weight:700!important}.gn img{margin:-9px 0}.n4 td:nth-child(n+2){letter-spacing:-.02em}.g4 td:nth-child(n+2){font-weight:700}.g4 td span{font-weight:500}.gx{font-size:17px}.ex{font-size:13px;margin-top:4px}"""
    css = css.replace("{ED}", "2.3" if ot else "4.3").replace("{GP}", "1.5" if ot else "2.4").replace("{LW}", "140").replace("{CH}", "18.4" if ot else "20.6").replace("{CP}", "2")
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body><div class="page">
  <div class="mast"><div class="wmk">{brand.brand_html(40, "hockey", tagline=True, word=24)}</div><div class="dateline" style="letter-spacing:0;font-size:16px">{DATELINE.title()}</div>{brand.handles_html()}</div>
  <header class="top"><div class="hd" style="--h1:{(36 if ot else 43) if len(W[0]+L[0]) + 5*bool(FINAL_TAG) > 16 else 46}px">{tm(W, ",")}{tm(L, f'<small> ({FINAL_TAG})</small>' if FINAL_TAG else "")}</div>
   <table class="ls"><tr><th></th><th>1</th><th>2</th><th>3</th>{"<th>OT</th>" if ot else ""}<th>F</th><th>Shots</th><th>xG</th></tr>
   <tr><td class="t" style="color:{AC}">{A}</td>{"".join(f"<td>{v}</td>" for v in ls[aid][:4 if ot else 3])}<td class="f">{F["A"]["score"]}</td><td>{F["A"]["sog"]}</td><td>{XGA:.2f}</td></tr>
   <tr><td class="t" style="color:{HC}">{H}</td>{"".join(f"<td>{v}</td>" for v in ls[hid][:4 if ot else 3])}<td class="f">{F["H"]["score"]}</td><td>{F["H"]["sog"]}</td><td>{XGH:.2f}</td></tr></table></header>
  <script>{{const t=document.querySelector(".top"),h=t.firstElementChild;let s=parseFloat(h.style.getPropertyValue("--h1"));while(t.scrollWidth>t.clientWidth&&s>28)h.style.setProperty("--h1",(s-=.5)+"px")}}</script>
  <div class="sum">{brand.team_logo("nhl", W[3], 74)}<div><div class="story">{story}</div><div class="body">{body}</div></div></div>
  <div class="row"><div class="panel" style="flex:0 0 592px"><div class="ph"><h2>How it swung</h2><em>Win chance after every goal</em></div>{swing4()}</div>
   <div class="panel" style="flex:1"><div class="ph"><h2>Deserve to win</h2></div>
    <div class="dw"><b style="color:{fav[1]}">{round(max(dw, 100-dw))}%</b><span><b style="font-size:14.5px;letter-spacing:0;color:{fav[1]}">{fav[0]}</b>, based on xG<br>Shaded = likeliest winning score · box = {"tied before the shootout" if F["outcome"] == "SO" else "real final"}</span></div>{grid4(476)}<div class="fn">Simulated scores</div></div></div>
  <div class="row" style="gap:28px"><div class="panel" style="flex:0 0 {652 if ot else 700}px"><div class="ph"><h2>Where they scored</h2><em>Shading = xG · number = goal · ring = high-quality chance kept out</em></div>{rink4()}</div>
   <div class="panel" style="flex:1;min-width:0"><div class="ph"><h2>The chances</h2><em>90th = better than 90% of games</em></div>{ET}</div></div>
  <div class="row"><div class="panel" style="flex:1"><div class="ph"><h2>Every shot, in order</h2><em><b>G</b> goal · <svg width="11" height="10"><polygon points="5.5,0.5 0.5,9.5 10.5,9.5" fill="#1A1612"/></svg> high-quality chance · dot = any other try · shaded = power play · right: xG</em></div>{seq_svg()}</div></div>
  <div class="row"><div class="panel" style="flex:1"><div class="ph"><h2>Three stars</h2><em>By Game Score</em></div>{stars}</div>
   <div class="panel" style="flex:0 0 {620 if NCOL > 3 else 560}px"><div class="ph"><h2>Goaltenders</h2><em>Season rank: {NGOAL} goalies, 10+ starts</em></div>{G4}</div></div>
  <script>{{const t=document.querySelector(".sw4"),p=t.parentElement;p.style.minWidth=0;let s=14.5;while(t.offsetWidth>p.clientWidth&&s>11){{t.style.fontSize=(s-=.25)+"px";t.querySelectorAll("th").forEach(h=>h.style.fontSize=Math.min(13,s)+"px")}}}}</script>
  <footer><div><b>xG</b>: the goals an average team scores on those shots, empty net left out. <b>Deserve to win</b>: every shot replayed at its xG; ties go to overtime. <b>Inner slot</b>: the dashed box, 20 feet out from the net.<br><sup>1</sup>No empty net. <sup>2</sup>15%+ to score. <sup>3</sup>Shots within {gamedata.FO_DIRECT} seconds by the team that won the draw. Win impact is their effect on Deserve to win. <sup>4</sup>Goals saved above expected. Data: NHL play-by-play.</div></footer>
</div></body></html>"""


# pregame home chance as the swing chart prints it at puck drop (the card's own number; with no card row, within a point of even reads 50%)
_pre_h = 50 if not F["pre_from_card"] and abs(F["pre_home"] - .5) * 100 < 1 else round(100 * F["pre_home"])


def facts():
    """Everything the copy writer may use, in plain units."""
    return {"game_id": GAME_ID, "final": f"{AN} {F['A']['score']}, {HN} {F['H']['score']}" + (f" ({FINAL_TAG})" if FINAL_TAG else ""),
            "winner": WP_, "loser": LP_, "home": HP, "away": AP, "game_of_the_night": GOTN,
            "records_after": {AP: f"{record(A)}, {points(A)} pts", HP: f"{record(H)}, {points(H)} pts"},
            "goals": [{"time": clock(m), "team": F["ab"][g["team"]], "scorer": F["full"](g["scorer"]), "tag": g["tag"].strip()}
                      for (m, _), g in zip(GOALS, F["goals"])],
            "shots_on_goal": {AP: F["A"]["sog"], HP: F["H"]["sog"]}, "unblocked_shots": {AP: len(SA), HP: len(SH)},
            "xg_no_empty_net": {AP: round(XGA, 2), HP: round(XGH, 2)}, "empty_net_goals": {AP: ENG[A], HP: ENG[H]},
            "story_on_graphic": dict(zip(("headline", "sentence"), headline()[2:])),
            "xg_5v5": {AP: round(sum(x[3] for x in F["SA"] if x[4] == "5v5"), 2), HP: round(sum(x[3] for x in F["SH"] if x[4] == "5v5"), 2)},
            "deserve_to_win_pct": {AP: DTW_A, HP: round(100 - DTW_A, 1)},
            "pregame_win_chance_pct": {AP: 100 - _pre_h, HP: _pre_h},   # as printed on the chart's puck-drop row
            "pregame_source": "card" if F["pre_from_card"] else "v2",   # live.py takes it out before the copy writer
            # only a true high for the whole game, puck drop included, is called a peak
            **({"loser_peak_win_chance": {"pct": wpct(peak), "when": left_txt(peak_m)}} if peak > PRE_L else
               {"loser_never_topped_its_pregame_win_chance_pct": round(PRE_L * 100)}),
            "win_chance_after_each_goal_home_pct": [wpct(wp_at(m + .02)) for m, _ in GOALS],
            "offensive_zone_time_pct": {AP: round(OZ_A), HP: round(100 - OZ_A)},
            "faceoffs_won": {AP: F["fo_wins"][aid], HP: F["fo_wins"][hid]},
            "faceoff_impact_win_chance_points_to_away": round(-F["fo_direct_home"] * 100, 1),
            "power_plays_goals": {AP: f"{F['ppo'][aid]} ({F['ppg'][aid]})", HP: f"{F['ppo'][hid]} ({F['ppg'][hid]})"},
            "goalies": {F["ab"][t]: [{"name": g["name"], "saves": g["saves"], "shots": g["sa"], "gsax": round(g["gsax"], 2),
                                       "pctile_vs_nhl_starts": g["pct"]} for g in F["goalies"][t]] for t in F["goalies"]},
            "three_stars_by_game_score": [{"name": s_["name"], "team": F["ab"][s_["team"]], "game_score": round(s_["gs"], 2),
                                           "line": star_note(s_).replace("GSAE", "goals saved above expected")} for s_ in F["stars"][:3]],
            "automatic_copy": {k: COPY[k] for k in ("fine_print", "calls", "vt", "verdict")}}


if __name__ == "__main__":
    if "--facts" in sys.argv:
        print(json.dumps(facts(), ensure_ascii=False, default=str)); sys.exit()
    OUT.parent.mkdir(exist_ok=True)
    from PIL import Image, ImageChops
    h, html = OUT.with_suffix(".html"), page()
    for z in (1, .98, .96, .94, .92, .9, .87, .84):   # 8.5 x 11 always: a very busy game is drawn slightly smaller, never on a longer page
        h.write_text(html.replace("</style>", f".page{{zoom:{z};width:{1200 / z:.1f}px;height:{1553 / z:.1f}px}}</style>", 1) if z < 1 else html)
        subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                        "--force-device-scale-factor=2", "--window-size=1200,2200", f"--screenshot={OUT}", h.as_uri()],
                       check=True, capture_output=True)
        im = Image.open(OUT).convert("RGB")
        box = ImageChops.difference(im, Image.new("RGB", im.size, (0xF4, 0xEF, 0xE6))).getbbox()
        if box and box[3] <= 3100: break
    im.crop((0, 0, 2400, min(im.height, max(3106, box[3] + 12 if box[3] > 3100 else 3106)))).save(OUT)
    print("wrote", OUT, f"(drawn at {z:.0%})" if z < 1 else "")
    if "--cards" in sys.argv:   # the four phone cards, from this same run so every number matches the page
        sys.path.insert(0, str(ROOT))
        from visual.phone import nhl_recap_cards, recap_cards
        recap_cards.attempt(nhl_recap_cards.cards, globals(), OUT.with_name(OUT.stem + "_cards.json"))
