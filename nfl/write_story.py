"""Write the story copy for one recap with Claude (used by the automatic game-end pipeline).

Usage: python nfl/write_story.py GAME_ID      (needs ANTHROPIC_API_KEY)

Reads nfl/raw/facts/GAME_ID.json plus the game's scoring plays and turnovers from the play-by-play, and
writes nfl/stories/GAME_ID.json with kicker, deck, post and (if useful) turning_caption.
The Verdict line on the page is computed (facts "verdict"), never written here, so it cannot disagree with Deserve to win.
Every field is length-checked; a field that fails twice is dropped so the recap falls back to its automatic copy.
Exit code 0 = story written (maybe partial), 1 = no story (the recap still renders with automatic copy).
"""
import json, os, pathlib, re, sys
import pandas as pd
import anthropic

ROOT = pathlib.Path(__file__).resolve().parent
MODEL = "claude-opus-5-6"   # NFL gets the top model (Eric, Dec 8); NBA/NHL recaps stay on haiku
LIMITS = {"kicker": 45, "deck": 230, "post": 170, "turning_caption": 330}
EXAMPLES = ["2026_13_BUF_NE", "2026_13_HOU_PIT", "2026_13_JAX_CHI"]

SYSTEM = """You write the copy for The Fine Print's NFL game recap graphics (X and Bluesky: @FinePrintSports).
House style:
- Neutral. Never take either team's side, never "we", no fan voice, no puns, nothing corny.
- Plain words, real numbers over adjectives. Spell out what a stat means the first time.
- Use team city/region names or nicknames consistently.
- Every fact must come from the data you are given. Never guess a stat, a name, a time or a record.
  If you are not sure of something, leave it out.
- Must not sound like an AI wrote it: no "a tale of", "in a game that", "showcased", "when it mattered most", em-dash flourishes, or rhetorical questions unless the game really poses one.
Fields:
- kicker: at most 45 characters, shown in ALL CAPS above the headline. A statement by default.
- deck: exactly 2 sentences, at most 230 characters, real numbers. The first sentence also opens the social post.
- post: the social post hook, at most 170 characters. Lead with the most surprising true fact, then give people a reason to open the image (the swing, the play nobody will remember, the hidden edge). Not clickbait.
- turning_caption: 1 to 3 sentences, at most 330 characters, starting with "<b>The biggest swing:</b> " or "<b>The play nobody will remember:</b> ", explaining the key play with the win-chance numbers given. Empty string if the automatic caption is fine.
Who played better is already decided by our model: "verdict" and "DW" (the winner's Deserve to win, 0-1) in the facts. Never
write anything that says or implies a different team was better, and never say a team did or did not deserve the win."""

sys.path.insert(0, str(ROOT.parent / "social"))
from story_rules import STORY_RULES  # noqa: E402
SYSTEM += ("\n\nThe post field is the social caption's story line. It must follow these rules "
           "(the Copy Editor checks every post against them):\n" + STORY_RULES)

SCHEMA = {
    "type": "object",
    "properties": {
        "kicker": {"type": "string"}, "deck": {"type": "string"}, "post": {"type": "string"},
        "turning_caption": {"type": "string"},
    },
    "required": ["kicker", "deck", "post", "turning_caption"],
    "additionalProperties": False,
}


def key_plays(gid):
    p = pd.read_csv(ROOT / "raw/pbp_2026.csv.gz", low_memory=False,
                    usecols=["game_id", "qtr", "time", "posteam", "desc", "touchdown", "field_goal_result",
                             "interception", "fumble_lost", "safety", "total_home_score", "total_away_score"])
    g = p[p.game_id == gid]
    k = g[(g.touchdown == 1) | g.field_goal_result.notna() | (g.interception == 1) | (g.fumble_lost == 1) | (g.safety == 1)]
    return [f"Q{int(r.qtr)} {r.time} {r.posteam}: {str(r.desc)[:160]} (score after: home {int(r.total_home_score)}, away {int(r.total_away_score)})"
            for r in k.itertuples()]


def problems(d, hidden=False):
    out = []
    if hidden:   # the chart shows a bigger move than any listed play (wp_model.stalled_before_try)
        for f in ("kicker", "deck", "post", "turning_caption"):
            if re.search(r"\b(biggest|largest|most)\b[^.]*\b(swing|swung|move|moved|play|snap|chance|drop|jump)\b|\b(swing|swung|moved?|chance)\b[^.]*\b(biggest|largest|most)\b", d.get(f, ""), re.I):
                out.append(f"{f} calls a play the biggest; say 'a key swing' instead")
    for f in ("kicker", "deck", "post", "turning_caption"):
        if len(d.get(f, "")) > LIMITS[f]:
            out.append(f"{f} is {len(d[f])} characters; the limit is {LIMITS[f]}")
    if d.get("deck", "").count(". ") > 2:
        out.append("deck must be exactly 2 sentences")
    return out


def main(gid):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set: skipping Claude copy"); return 1
    facts = json.loads((ROOT / f"raw/facts/{gid}.json").read_text())
    for k in ("ctx",):  # percentile internals: not useful for copy, saves tokens
        facts.pop(k, None)
    ex = []
    for e in EXAMPLES:
        f = ROOT / f"stories/{e}.json"
        if f.exists():
            s = json.loads(f.read_text())
            ex.append(json.dumps({k: s[k] for k in ("kicker", "deck", "post", "turning_caption") if k in s},
                                 ensure_ascii=False))
    user = ("Earlier recaps, for tone and length (different games):\n" + "\n".join(ex) +
            f"\n\nNow write the copy for {gid}.\nFacts (computed by our models; 'win'/'lose' are team codes, "
            "probabilities are 0-1):\n" + json.dumps(facts, ensure_ascii=False) +
            "\n\nScoring plays and turnovers from the play-by-play:\n" + "\n".join(key_plays(gid)))
    if facts.get("tie"):
        user += ("\n\nTHIS GAME ENDED IN A TIE. Nobody won or lost. In the facts 'win' is only the visiting team and 'lose' the home team; "
                 "pre_w, min_w and DW are the visiting team's numbers. Say it finished tied, and never write that either team won, "
                 "lost, beat the other, came back to win or held on. Win chances leave ties out, so do not call them the odds of the final result.")
    hidden = bool(facts.get("bigger_swing_not_listed"))
    if hidden:
        user += ("\n\nThe win-chance chart shows a bigger move than any play listed in the facts, on a snap our model overrates. Never call any "
                 "play the biggest, largest or most in win chance. Start turning_caption with \"<b>A key swing:</b> \".")
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": user}]
    best = None
    for attempt in range(2):
        try:
            r = client.beta.messages.create(
                model=MODEL, max_tokens=16000, system=SYSTEM, messages=messages,
                output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            )
        except anthropic.APIConnectionError as e:
            print(f"Claude unreachable: {e}"); break
        except anthropic.RateLimitError as e:
            print(f"Claude rate-limited: {e}"); break
        except anthropic.APIStatusError as e:
            print(f"Claude error {e.status_code}: {e.message}"); break
        if r.stop_reason in ("refusal", "max_tokens", "schema_enforcement_failed"):
            print(f"Claude stopped: {r.stop_reason}"); break
        text = next(b.text for b in r.content if b.type == "text")
        d = json.loads(text)
        best = d
        bad = problems(d, hidden)
        if not bad:
            break
        print("retrying:", "; ".join(bad))
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": "Fix these and return the full JSON again: " + "; ".join(bad)}]
    if not best:
        return 1
    bad = problems(best, hidden)
    story = {k: v for k, v in best.items() if v and not any(b.startswith(k) for b in bad)}
    story["written_by"] = MODEL
    out = ROOT / f"stories/{gid}.json"
    old = json.loads(out.read_text()) if out.exists() else {}
    story["swing_ids"] = facts.get("swing_ids")   # recap.py keeps turning_caption only while the swing list is unchanged
    if old.get("swing_ids") != story["swing_ids"]: old.pop("turning_caption", None); old.pop("swing_ids", None)
    out.write_text(json.dumps({**story, **old}, indent=1, ensure_ascii=False) + "\n")  # hand edits win
    print(f"wrote {out.relative_to(ROOT.parent)}" + (f" (dropped: {'; '.join(bad)})" if bad else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
