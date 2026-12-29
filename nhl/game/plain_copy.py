"""Preview copy built straight from the facts, with no model call: the backup when Claude can't write it.

nhl/game/write_thread.py uses this when the Claude call fails (or its copy fails the checks) and puck drop is near, so a
game never goes without its preview. Same JSON shape as the model's draft, and it must pass the same checks.
"""
import pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tonight_notes import NICK  # noqa: E402

RANKS = {"pp": "on the power play", "pk": "on the penalty kill", "gf": "in goals per game", "ga": "in goals allowed"}
PAIRS = [  # (away stat, home stat, how a team's record in it reads)
    ("road", "home", None),
    ("win_scoring_first", "win_scoring_first", "when they score first"),
    ("win_allowing_first", "win_allowing_first", "when they allow the first goal"),
    ("one_goal", "one_goal", "in one-goal games"),
    ("led_after_2", "led_after_2", "when they lead after 2 periods"),
]
KEYS = ["win_scoring_first", "win_allowing_first", "comeback_wins", "blown_leads", "one_goal", "after_loss", "p1_diff", "p3_diff",
        "pen_diff", "shg_for", "shg_against", "first_goal_pct", "led_after_2", "past_reg", "home", "road"]


def nth(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def hooks(t, T):
    """[(how strong, sentence without the period)] for one team, strongest first."""
    who, rec, out = f"The {NICK[t]}", T.get("recent", []), []
    won = next((i for i, r in enumerate(rec) if r["result"] != "W"), len(rec))
    dry = next((i for i, r in enumerate(rec) if r["result"] == "W"), len(rec))
    won, dry = T.get("won_in_a_row", won), T.get("winless_in", dry)
    if won >= 3: out.append((won + 1, f"{who} have won their last {won} games"))
    if dry >= 3: out.append((dry + 1, f"{who} are winless in their last {dry} games"))
    if len(rec) >= 3:
        gf, ga = (sum(r[k] for r in rec[:3]) for k in ("gf", "ga"))
        if gf >= 12: out.append((gf / 3, f"{who} have scored {gf} goals in their last 3 games"))
        if ga >= 12: out.append((ga / 3, f"{who} have allowed {ga} goals in their last 3 games"))
        if gf <= 4: out.append((5 - gf / 3, f"{who} have {gf} goals in their last 3 games"))
    out.append((0, f"{who} are {T['last10']} in their last 10 games"))
    return sorted(out, key=lambda x: -x[0])


def draft(F):
    a, h = F["away"], F["home"]
    TA, TH = F["teams"][a], F["teams"][h]
    A, H = hooks(a, TA), hooks(h, TH)
    (_, hook), rest = (A[0], H) if A[0][0] > H[0][0] else (H[0], A)
    line = f"{rest[0][1]}."

    L = {a: TA["little"], h: TH["little"]}
    gap = lambda ka, kh: abs((L[a][ka]["rank"] or 16) - (L[h][kh]["rank"] or 16))   # no rank yet: middle of the league
    ka, kh, how = max((p for p in PAIRS if p[0] in L[a] and p[1] in L[h]), key=lambda p: gap(*p[:2]))
    say = lambda t, k, w: f"The {NICK[t]} are {L[t][k]['disp']} {w}"
    first, second = say(a, ka, how or "on the road"), say(h, kh, how or "at home")
    if len(first) > 60: first, second = second, first
    both = [k for k in KEYS if k in L[a] and k in L[h] and k not in (ka, kh)]
    keys = list(dict.fromkeys([ka, kh])) + sorted(both, key=lambda k: -gap(k, k))

    M = {a: TA["metrics"], h: TH["metrics"]}
    t, k = max(((t, k) for t in (a, h) for k in RANKS), key=lambda x: abs(M[x[0]][x[1]]["rank"] - 16.5))
    o = h if t == a else a
    num = lambda team: f"{M[team][k]['season']:.1f}%" if k in ("pp", "pk") else f"{M[team][k]['season']:.2f} a game"
    ladder = f"They are at {num(t)}. The {NICK[o]} rank {nth(M[o][k]['rank'])} at {num(o)}."

    g = [x for x in (F.get("goalies", {}).get(a), F.get("goalies", {}).get(h)) if x and x.get("gsax") is not None]
    g.sort(key=lambda x: -x["gsax"])
    last = lambda x: x["name"].split(" ", 1)[-1]
    side = lambda x: f"{abs(x['gsax']):.1f} {'above' if x['gsax'] >= 0 else 'below'}"
    goalies = "The goalies tonight"
    if len(g) == 2:
        two = f"{last(g[0])} is {side(g[0])} average, {last(g[1])} {side(g[1])}"
        goalies = two if len(two) <= 52 else f"{last(g[0])} is {side(g[0])} average"

    S = F.get("listing", {})
    when = f"{S['time']} PM ET" if S.get("time") else "tonight"
    where = f" at {S['venue']}" if S.get("venue") else ""
    post = f"{NICK[a]} at {NICK[h]}, {when}{where}. {hook}. {line}"
    if len(post) > 235: post = f"{NICK[a]} at {NICK[h]}, {when}. {hook}. {line}"
    return {"headline_card": hook if len(hook) <= 60 else hook[4:], "pick_line": line, "little_title": first, "little_line": f"{second}.",
            "ladder_title": f"The {NICK[t]} rank {nth(M[t][k]['rank'])} {RANKS[k]}", "ladder_line": ladder,
            "goalies_title": goalies, "little_keys": keys[:8], "post": {"text": post, "text_bsky": post}}
