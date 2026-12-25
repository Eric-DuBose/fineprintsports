# Engagement playbook: X, Bluesky, Instagram, TikTok

Storyteller draft, Dec 8 2026. **Voice guide pending** (docs/voice/ERIC-VOICE.md has no samples yet), so every sample is plain and confident, stats first, conversational. Nothing here has been posted. Samples use only numbers from our own story files; the Statistician re-checks any number before a real post.

## House rules for every platform
- Hashtags only, **never @-mentions**. Each post: `#FinePrintSports`, the league tag, and each team's official slogan hashtag where one exists. The slogan tags below are my best recall, so the Copy Editor must verify each before use.
- Team logos beside team names are fine (Eric, Dec 12 2026); no league logos. One font and no bar, pie or busy dot charts (Eric's graphics rules).
- The graphic carries the numbers. The caption carries one idea: the "why it matters" in a sentence or two. Never repeat the table.
- Explain a stat the first time in plain words ("EPA, expected points added per play").
- Alt text on every image (already written by captions.py).
- Eric answers personal replies himself. We draft, never reply, follow or DM.

## 1. Caption style per platform

| Platform | Length | Style | Hashtags | Status |
|---|---|---|---|---|
| X | 1 to 3 short lines, under ~250 chars | Lead with the surprising number. One idea. Close with "Today's Fine Print ⬇️" on daily graphics (current house line). | 3 to 5 | Auto-posting |
| Bluesky | Same copy as X; room (300 chars) for one extra clause | Slightly more conversational. Bluesky readers like a stat explained, so add the one-line definition here. | 2 to 4 (tags are less central there) | Auto-posting |
| Instagram | First line is the hook (it is all that shows before "more"). Then 2 to 4 short lines. | Reads as a story, not a tweet. End with a question to prompt comments. | 5 to 8, in the first comment or the end of the caption | Account `fine.print.sports` exists, manual for now |
| TikTok | One line, under ~100 chars | The caption is a teaser; the on-screen text and voice do the work. | 3 to 5 | Pending account |

### Sample captions (real recent games, Dec 2026)

**NFL recap, SEA 36, DAL 10** (source: nfl/stories/2026_13_DAL_SEA.json)
- X/Bluesky: "Seattle's running backs gained 198 yards to Dallas's 50. All four Seahawks touchdowns were runs of 1 or 2 yards, and Seattle never trailed after the first quarter. #FinePrintSports #NFL #GoHawks"
- Instagram: "198 to 50. That's the rushing gap that decided Seattle 36, Dallas 10. Every Seahawks touchdown came from 1 or 2 yards out, and the 1-yard score with 9 seconds left in the first quarter gave them a lead they never gave up. Swipe for the numbers. Who wins the run game in your team's next game? #FinePrintSports #NFL #GoHawks"
- TikTok: "198 rushing yards vs 50. That was the whole game. #FinePrintSports #NFL #GoHawks"

**NBA recap, TOR over CHA** (nba/stories/401937104.json)
- X/Bluesky: "Toronto's win chance was 41% with 33 seconds left in the third. Scottie Barnes finished with 54 points and 7 assists, and Toronto closed on a 7-0 run while Charlotte went scoreless. #FinePrintSports #NBA #WeTheNorth #AllFly"
- Bluesky add-on line: "Win chance is our model's estimate of each team's odds at that moment of the game."
- Instagram: "41% to win, down 3, 33 seconds left in the third quarter. Then Toronto went 7-0 and Scottie Barnes ended with 54. Biggest comeback stat you've seen this year? #FinePrintSports #NBA #WeTheNorth"

**NHL standings, Dec 7** (graphics/captions/2026-12-07.json)
- X/Bluesky: "St. Louis moved into a wild-card spot, beating Nashville in overtime after Roman Josi tied it with 49 seconds left. Under 3-2-1 scoring (3 points for a regulation win, 2 for an overtime win, 1 for an overtime loss), the Blues would be in too. #FinePrintSports #NHL #stlblues #Smashville"
- Instagram: "What if overtime wasn't a free point? Under our 3-2-1 standings, the Rangers and Ducks get in and the Islanders and Kraken drop out. Do you like it better? #FinePrintSports #NHL"

**NHL tonight preview, Dec 7**
- X/Bluesky: "Colorado has won 7 straight and visits the Islanders at 1 ET. New Jersey has also won 7 straight, and a Colorado loss would give the Rangers a shot at 3rd in the Metro tonight. #FinePrintSports #NHL #GoAvsGo #NYR #NJDevils"

## 2. Ways to share the stat details
The graphic is the headline. Put the detail one tap deeper, never in the main caption.
1. **Reply-thread under the graphic (X, Bluesky), 2 to 4 posts:** (1) the one-line story, (2) what the stat means, (3) the turning point (we already compute "the biggest swing"), (4) link to the game page on fineprintsports.com when the site is live.
2. **Carousel (Instagram, Bluesky multi-image):** slide 1 the recap graphic, slide 2 the turning point, slide 3 "how to read this" (one stat defined), slide 4 a question. Reuse text from each recap's `turning_caption`, `phase` and `verdict` fields; no new analysis needed.
3. **Weekly explainers, one stat each:** EPA, win probability, scorigami, 3-2-1 standings, expected goals. 5 sentences, one example from this week. Post as an X thread, then a carousel.
4. **"The model's call" line:** modeled winner in plain text in the team color (Eric's rule), only where the model has a verdict.
5. **xG and win-probability detail** (Eric's next modeling step) goes in the Bluesky/Instagram follow-up, not the main post, until it proves itself.

## 3. Reels and short-video ideas (60 seconds or less, hook in the first 2 seconds)
All are built from graphics we already render; no new footage, no logos. Voiceover is Eric or on-screen text only, his choice.
1. **"One number decided this game"** (15 to 20 s): hook "198 to 50." Slow zoom on the recap, three text beats (the number, the turning point, the verdict). Template reused for every recap.
2. **"The 3-2-1 standings flip"** (20 s): hook "Two teams are in the playoffs and shouldn't be." Show the starred rows, name who flips, ask "better system?"
3. **"Win chance rollercoaster"** (20 s): hook with the lowest win-chance moment ("41% with 33 seconds left"), then the finish. Plain line graphic only, no bars or dots.
4. **"Explain it in 30 seconds":** one house stat per video (EPA, scorigami, 3-2-1). Series name: "Fine Print in 30."
5. **Sunday night "Week in one number" (NFL):** a single stat per week, same format, so it becomes a habit.
Shot list for each: hook text (0 to 2 s), the graphic (2 to 15 s), one stat explained (15 to 25 s), the question card (last 3 s). Always captioned, since most people watch muted.

## 4. Reply and community habits
- **Daily triage pass** (day a desk posts): sort replies into Eric personally / short drafted reply / leave alone. Eric personally: real questions, smart disagreement, known or relevant accounts. Leave alone: trolls, bait, spam.
- **Reply to every real question within a few hours**, with the number if it settles it. A short answer, no defensiveness; when someone is right, say so. If we got a number wrong, correct it publicly in one line.
- **Recurring formats** (one a week to start, not all at once):
  - "You pick the stat": Monday question, answer in Tuesday's post.
  - Weekly prediction: fans vs the model on one game, scored the next day.
  - Reader question of the week: a hand-picked reply gets a full answer.
- **Engaged followers list:** keep names of repeat commenters worth knowing; Eric decides whom to engage.
- **Hashtag-only tagging:** team slogan tags are how fans find us; never @-tag a team, player or reporter, however tempting.
- **Posting rhythm:** no more than the existing lineup on X and Bluesky. Instagram and TikTok start at 3 posts a week each (recap carousel, 3-2-1 or explainer, one Reel) before adding anything.

## 5. Open items for Eric
1. Instagram is manual until we decide to automate (Meta's API needs a business account; Webmaster/Data Engineer to scope).
2. Slogan hashtags need a verification pass per team before use.
3. Voice: send any writing, or edit these drafts, and the guide starts training.
4. Which videos should be Eric's voice vs text-only?
