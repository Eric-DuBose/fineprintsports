# House style: write like a person

Adopted Dec 9 2026 (Eric). Applies to every piece of written copy: captions, hooks, headlines, alt text, Substack issues,
website text, graphic text, reply drafts, scripts. Source: the humanizer skill (patterns from Wikipedia's "Signs of AI
writing"). Unattended posting can't call the skill, so the short version lives in code (`HUMAN_RULES` and `tells()` in
`social/story_rules.py`), reaches every caption writer and the Copy Editor gate, and `social/copycheck.py` blocks the
clearest tells mechanically. This page is the long version for humans and for threads writing longer copy.

Keep the house rules too: no @-tags, each team's official slogan hashtag, one simple story a casual fan gets in one read,
no jargon, no puns, every number from the facts. Eric's own voice (docs/voice/ERIC-VOICE.md) wins over everything here.
When Eric writes or edits a piece, don't "fix" it.

## Rules (strongest first)
1. **No "not X but Y."** Also "not just X, it's Y", "this isn't about X", and the split version ("This doesn't mean X. It
   means Y."). State the point. Keep a contrast only when the first half corrects something the reader really believes.
2. **No staged closers or openers.** Cut "That's the real story." "Let that sink in." "Here's the thing." "Let's dive in."
   "Honestly?" and a final sentence that repeats the paragraph. End on the last fact.
3. **No sayings that sound deep.** "The real question is", "at its core", "the language of". Say the specific thing.
4. **No fragment rows.** "No heart. No answer. No chance." becomes one sentence with a claim.
5. **No forced lists of three.** Use the number of items there are. Same for three parallel examples.
6. **No em or en dashes in prose.** Use a period, comma or colon. Scores (20-0, 20–0) are fine.
7. **Plain verbs.** "is", "has", "beat", not "serves as", "boasts", "marks", "stands as".
8. **Banned words:** pivotal, crucial, testament, showcase, delve, landscape, vibrant, robust, underscore, tapestry,
   meticulous, enduring, additionally, "it's worth noting", and sales words (stunning, thrilling, electric, must-watch).
9. **No made-up significance.** "A sign of things to come", "the future looks bright", "a statement win" need a fact behind them.
   If the stat doesn't show it, cut it.
10. **No unnamed authority.** "Analysts say", "many fans". Name the source or cut it.
11. **No bold labels or emoji bullets** in copy, no Title Case Headings; sentence case.
12. **Vary the rhythm.** Don't open three sentences in a row with the same word. Mix long and short.
13. **No chatbot leftovers.** "Great question", "Here is a", "I hope this helps", "let me know".
14. **Don't write about the document.** No "this post breaks down" or "the graphic below shows". Say the thing.

## Keep
Specific detail (a name, a number, the one odd moment), real opinions and doubt in Eric's essays, and plain asks
("tell me what's confusing"). Fixing the tells must never change a fact, name, number or date.

## How it is enforced
- Writers: `social/hook.py`, `nba|nfl|nhl/.../write_story.py` all send `STORY_RULES`, which now ends with `HUMAN_RULES`.
- Gate: `social/copyedit.py` uses the same rules plus `.claude/agents/copy-editor.md`; FIX rewrites the story line.
- Code: `copycheck.problems()` flags em dashes, "not just X but Y", "it's not X, it's Y", stock words and stock phrases. A
  hook that trips one falls back to the plain line; `hook.scrub()` swaps stray dashes for commas first.
- Hand-written copy (Substack, site, graphic text): read this page, then run the humanizer skill if you have it.
