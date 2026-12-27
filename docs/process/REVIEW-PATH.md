# Review path: what checks every piece before it goes public

Set Dec 25, 2026 at Eric's request. Model accuracy comes first. Before anything goes public, the numbers are signed off and someone who has not seen the piece takes a last look.

## What exists today (audit, Dec 25)

| Kind of content | Checks before it is public | Gap |
|---|---|---|
| Automatic posts (standings, tonight, previews, recaps, cards) | Mechanical checks (social/copycheck.py, no @-tags, humanizer tells). Copy Editor gate (social/copyedit.py) reads caption, facts and image; HOLD stops the post. Per-sport validators (nfl/validate.py, nhl/game/validate.py, history.py) and the daily model watch. Model Reviewer before any model change ships. Post watch catches missing posts. | No fresh-eyes look at phone layout per post. Covered in part by the Visual Editor's phone audit when a graphic template changes. |
| Talk alerts (nhl/game/talk.py, one-off cards Eric posts by hand) | Same shot model and Deserve to Win as the recaps, and the posted numbers when a recap exists. The caption passes social/copycheck.py; a failed check is written on the alert. | Nobody reads the card before Eric does. He is the final look. |
| One-off posts (promos, holiday posts, deep dives) | Copy Editor gate when they go through social/post.py. | No Statistician sign-off on numbers, no fresh look. |
| Substack articles | Humanizer pass and Eric's own read. The Statistician audited issue 1 on request (it found a turnover bug), but nothing requires it. | **No required model check and no required final look.** Confirmed: no article path in `.claude/agents/` or the workflows names either one. |

## The two required checks

### 1. Statistician sign-off (model numbers and claims)
Applies to every article, one-off post and new graphic that shows a model number or makes a model claim: win chances, deserve-to-win, ratings and ranks, playoff or Cup odds, records of the model or of Eric's picks, trends, "luck" or "deserved" statements.

- The author sends the Statistician the draft plus the source file for each number (facts file, script and run date).
- The Statistician re-pulls or recomputes each number, checks league rank and last-10 (NFL last 4) trend, checks that no claim goes beyond what the model was tested on (for example NHL Cup odds above 25% carry a caveat and are not used in posts), and returns PASS, or a list of fixes.
- Disagreement between the Statistician and the Model Reviewer goes to Eric with both positions and the numbers.
- Pieces with no model numbers skip this check and say so in the hand-off.
- Routine automatic posts already get this through the per-sport validators, so they do not need an extra agent call.

### 2. Fresh final look
A reviewer who did not work on the piece checks, in this order: facts against the source, every image (right team, right score, legible, team logos and colors right), every link, and a phone-size read of each image and the first screen of text. It also confirms the copy rules in docs/voice/HOUSE-STYLE.md and that nothing is @-tagged.

- The reviewer is the Copy Editor or Editor-in-Chief started in a new session with only the finished piece and its source files. It must not be the thread that wrote it.
- It returns PASS, or the specific fixes. It never edits Eric's own text; it lists suggestions.
- It runs after the Statistician sign-off and after the last edit. Any later edit to a number or image repeats both checks for that part.

## Order
Statistician sign-off, author fixes, fresh final look, Eric reads and publishes. The hand-off to Eric says "Statistician: PASS, Final look: PASS" with the date, or says why a check does not apply.

## Timing
Both checks finish at least a few hours before the due time (the day before for a Friday-night or Monday article). A check that is late is reported in the project chat before the deadline. A check never blocks an automatic post: automatic posts keep their current gate, and a one-off that misses its window goes to Eric with the check still open and a plain note.

## Cost
Both checks run inside the existing thread work on the cheapest model that works (Sonnet). Only the Statistician's model reviews stay on Opus, as set Dec 9. Nothing here adds an automatic paid API call.
