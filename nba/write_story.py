"""Write the story copy for one NBA recap with Claude (used by the automatic postgame pipeline, nba/live.py).

Usage: python nba/write_story.py GAME_ID      (needs ANTHROPIC_API_KEY)

Reads nba/raw/facts/GAME_ID.json (written by recap.py) plus the game's last-five-minute scoring plays, and writes
nba/stories/GAME_ID.json with kicker, deck and post. Every field is length-checked; a field that fails twice is
dropped so the recap falls back to its automatic copy. A hand-written story file is never overwritten.
Exit code 0 = story written (maybe partial), 1 = no story (the recap still renders with automatic copy).
"""
import json, os, pathlib, re, sys
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent
MODEL = "claude-haiku-5-5"
LIMITS = {"kicker": 48, "deck": 210, "post": 160}
EXAMPLES = ["401937099", "401937100"]   # hand-written, approved by Eric (Dec 7 2026)

SYSTEM = """You write the copy for The Fine Print's NBA postgame recap graphics (X and Bluesky: @FinePrintSports).
House style:
- Neutral. Never take either team's side, never "we", no fan voice, no puns, nothing corny, no newspaper jokes.
- Plain words, real numbers over adjectives. Name players by full name the first time.
- Every fact must come from the data you are given. Never guess a stat, a name, a time, a streak or a record.
  If you are not sure of something, leave it out.
- "Led for X of 48 minutes" is the whole game's total. Never put it after "then", "after that" or a moment in the game.
- Win chances come from our own model: say "chance", never "odds". Percentages are whole numbers.
- Must not sound like an AI wrote it: no "a tale of", "in a game that", "showcased", "when it mattered most",
  em-dash flourishes, or rhetorical questions.
Fields:
- kicker: at most 48 characters, shown in ALL CAPS above the score. A statement about the one thing that decided it.
- deck: 1 or 2 sentences, at most 210 characters, real numbers: what happened and why it matters.
- post: the social post hook, at most 160 characters. Lead with the most surprising true fact, then give people a
  reason to open the image. Not clickbait, no hashtags, no @handles."""

sys.path.insert(0, str(ROOT.parent / "social"))
from story_rules import STORY_RULES  # noqa: E402
SYSTEM += ("\n\nThe post field is the social caption's story line. It must follow these rules "
           "(the Copy Editor checks every post against them):\n" + STORY_RULES)

SCHEMA = {
    "type": "object",
    "properties": {"kicker": {"type": "string"}, "deck": {"type": "string"}, "post": {"type": "string"}},
    "required": ["kicker", "deck", "post"],
    "additionalProperties": False,
}


def late_plays(gid):
    p = pd.read_csv(ROOT / "data/plays.csv.gz", dtype={"game_id": str}, low_memory=False)
    g = p[(p.game_id == gid) & (p.period >= 4)]
    out = []
    for r in g.itertuples():
        c = str(r.clock)
        secs = float(c.split(":")[0]) * 60 + float(c.split(":")[1]) if ":" in c else float(c)
        if (r.period > 4 or secs <= 300) and (str(r.scoring) == "True" or "Turnover" in str(r.type) or "block" in str(r.text)):
            out.append(f"{'Q4' if r.period == 4 else 'OT' + str(int(r.period) - 4)} {c} {r.team}: {r.text} "
                       f"(score after: home {r.home_score}, away {r.away_score})")
    return out[-40:]


# "Trailed by 5 in the second, then led for 42 of 48 minutes": the 42 is the whole game's total (Suns recap, Dec 28 2026).
AFTER_LED = re.compile(r"\b(?:then|after|afterward|since|from there|from then on|rest of the way)\b[^.;]*?\b(?:led|leading|ahead)\b[^.;]*?\d+ of (?:the |its |their )?\d+ min"
                       # or the total first: "The Raptors led for 37 of 48 minutes after that" (posted Dec 28 2026)
                       r"|\bled\b[^.;]*?\d+ of (?:the |its |their )?\d+ min\w*[^.;]*?\b(?:after|since|from there|from then on|rest of the way)\b", re.I)


def problems(d):
    out = [f"{f} is {len(d.get(f, ''))} characters; the limit is {n}" for f, n in LIMITS.items() if len(d.get(f, "")) > n]
    if "#" in d.get("post", "") or "@" in d.get("post", ""):
        out.append("post must not contain hashtags or @handles")
    out += [f"{f} says the winner led for that many minutes after some point, but the minutes led are the whole game's total; "
            "give the total in its own sentence, with no 'then' or 'after that'" for f in LIMITS if AFTER_LED.search(d.get(f, ""))]
    return out


def main(gid):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set: skipping Claude copy"); return 1
    out = ROOT / f"stories/{gid}.json"
    if out.exists():
        print(f"{out.name} exists (hand-written): leaving it"); return 0
    import anthropic
    facts = json.loads((ROOT / f"raw/facts/{gid}.json").read_text())
    ex = []
    for e in EXAMPLES:
        f = ROOT / f"stories/{e}.json"
        if f.exists():
            s = json.loads(f.read_text())
            ex.append(json.dumps({k: s[k] for k in ("kicker", "deck", "post") if k in s}, ensure_ascii=False))
    user = ("Earlier recaps, for tone and length (different games):\n" + "\n".join(ex) +
            f"\n\nNow write the copy for game {gid}.\nFacts (computed by our models; team codes; probabilities are 0-1; "
            "'low' is the winner's lowest win chance with the clock and margin; 'swings' are the plays that moved the "
            "home team's win chance most):\n" + json.dumps(facts, ensure_ascii=False, default=str) +
            "\n\nLast five minutes and overtime: scoring plays, turnovers and blocks:\n" + "\n".join(late_plays(gid)))
    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": user}]
    best = None
    for _ in range(2):
        try:
            r = client.beta.messages.create(
                model=MODEL, max_tokens=16000, system=SYSTEM, messages=messages,
                output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            )
        except anthropic.RateLimitError as e:
            print(f"Claude rate-limited: {e}"); break
        except anthropic.APIStatusError as e:
            print(f"Claude error {e.status_code}: {e.message}"); break
        except anthropic.APIConnectionError as e:
            print(f"Claude unreachable: {e}"); break
        if r.stop_reason in ("refusal", "max_tokens"):
            print(f"Claude stopped: {r.stop_reason}"); break
        text = next(b.text for b in r.content if b.type == "text")
        best = json.loads(text)
        bad = problems(best)
        if not bad:
            break
        print("retrying:", "; ".join(bad))
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": "Fix these and return the full JSON again: " + "; ".join(bad)}]
    if not best:
        return 1
    bad = problems(best)
    story = {k: v for k, v in best.items() if v and not any(b.startswith(k) for b in bad)}
    if not story:
        return 1
    story["written_by"] = MODEL
    out.write_text(json.dumps(story, indent=1, ensure_ascii=False) + "\n")
    print(f"wrote {out.relative_to(ROOT.parent)}" + (f" (dropped: {'; '.join(bad)})" if bad else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
