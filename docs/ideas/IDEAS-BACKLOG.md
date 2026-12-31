# Ideas backlog

Owner: Ideas Lead (`.claude/agents/ideas-lead.md`). Eric picks; the Strategist ranks money fit; the Editor-in-Chief, Webmaster or Strategist builds what is picked.
Scores are 1 to 5 on fan pull / brand fit / effort (5 = easy) / cost to run (5 = cheap) / compounding value, total out of 25. Scores are judgment, not data.
Status: new, picked, building, shipped, parked, dropped. Newest memo at the bottom.

## The board
| # | Idea | Lane | Score | Status |
|---|---|---|---|---|
| 1 | The Luck Ledger | Graphic + Substack | 22 | shipped once (NFL, Substack issue 1); weekly version still new |
| 2 | The model's report card | Website + Substack | 21 | building (NFL record runs weekly on the Scorecard; calibration graphics on call for all three sports); see 19 |
| 3 | Sunday "Fine Print Weekly" issue | Substack | 21 | new |
| 4 | Team pages | Website | 20 | shipped (private site) |
| 5 | Comeback of the Week | Graphic | 20 | new, sharpened as 18 |
| 6 | "Grading the game" essays from a math teacher | Writing | 19 | new |
| 7 | Never Happened Before (scorigami) log | Graphic + Website | 18 | new |
| 8 | My Team card | App (first step) | 17 | new |
| 9 | 3-2-1 shadow standings, all season | Website | 17 | new |
| 10 | Game Day companion app | App | 14 | parked; the app itself is now in development (W-014 in the asset library) |
| 11 | Run-lane gap diagram (NFL preview) | NFL preview | 18 | new |
| 12 | Pass rush vs the QB (NFL preview) | NFL preview | 15 | new |
| 13 | Weather twin (NFL preview) | NFL preview | 19 | new |
| 14 | Kickoff-to-final weather timeline (NFL preview) | NFL preview | 17 | new |
| 15 | Series history line (NFL preview) | NFL preview | 19 | new |
| 16 | Readers vs the model vs Eric | Substack + graphic | 21 | new, needs a yes or no by Jan 6 |
| 17 | How far back is too far? | Graphic + Website | 23 | new, recommended Dec 22; that slot has passed, next run end of January |
| 18 | The Comeback Board | Website + Substack | 22 | new (sharpens 5) |
| 19 | Where we were wrong | Substack + Website | 21 | new (sharpens 2) |
| 20 | Eric's Notebook | Substack | 22 | new, recommended Dec 29 |
| 21 | The season on one page | Substack + Website | 21 | new |
| 22 | Scores that make no sense | Video + Substack | 22 | new |
| 23 | The news file | Graphic template | 20 | new |
| 24 | The corrections page | Website | 20 | new |
| 25 | Team Breakdown (what works, what doesn't, why the results swing) | Website + Graphic | 23 | picked for the private beta section (Eric, Dec 30); not released, ideas stage |

## Seed memo, Dec 9 2026 (written on the top model when the role was created)

**1. The Luck Ledger** (graphic, weekly; Substack section)
- Pitch: every team's real record next to the record its play "deserved", from our deserve-to-win models (xG in the NHL, EPA in the NFL). Who is riding luck, who is due.
- Why now: the NHL is a third of the way in and the NFL heads to the playoff push; "is my team for real" is the question fans argue about every week.
- First version: a ranked text table for one sport (NHL), columns: team, real points, deserved points, gap with league rank, last-10 trend as a word ("up", "down", "flat"). Team color on the name only. No bars. Built by the NHL desk from existing game files.
- Asset: a weekly series with a name, plus a season-long page on the site once it is public. Later: the full per-game table is a natural premium extra.
- Score: pull 5, fit 5, effort 4, cost 5, compounding 3 = 22. Risk: needs enough games per team to be fair; say so on the graphic.

**2. The model's report card** (site page + a monthly Substack line)
- Pitch: we show how often our pre-game and in-game calls were right, in plain words ("when we said 70%, the team won 68% of the time").
- Why now: trust is the whole brand, and nobody in this lane shows their homework this plainly.
- First version: one Markdown page in `site/src/content/methods/` per sport with a simple calibration table (buckets of 10 percentage points, games, actual win rate). Statistician builds from stored predictions.
- Asset: credibility that sponsors and paying readers will check later. Score: 4, 5, 4, 5, 3 = 21. Risk: needs stored predictions; if a sport does not save them yet, start saving now.

**3. Sunday "Fine Print Weekly"** (Substack, free)
- Pitch: one email a week across all sports: one number per sport, the Luck Ledger, the comeback of the week, one reader question answered.
- Why now: the list is new and Substack rewards a steady rhythm; the plan says email is the only audience we own.
- First version: Editor-in-Chief assembles from the week's posted graphics and story files; Storyteller writes it in Eric's voice; Eric edits and presses publish. About 600 words.
- Asset: the email list itself. Score: 4, 5, 4, 4, 4 = 21. Risk: Eric's time to edit; keep it short.

**4. Team pages** (website, private for now)
- Pitch: a page per team with its key numbers, league rank and last-10 trend for each house stat, plus every graphic it appeared in.
- Why now: the site already builds from desk output; team pages are what people search for.
- First version: NHL only, generated by `site/scripts/sync.mjs` from story files. Web Designer lays out one template.
- Asset: search traffic and the base for the app (idea 8). Score: 4, 5, 3, 5, 3 = 20.

**5. Comeback of the Week** (graphic, weekly, all sports)
- Pitch: the lowest win chance any team overcame this week, across leagues, with the moment it turned.
- Why now: win probability already runs for NHL, NFL and NBA; this is one query over a week of games.
- First version: a single line chart of the winner's win chance (lines are allowed), the low point labeled in plain text, team color on names. Analyst picks, Art Director checks style.
- Asset: a weekly habit and a Reels template ("41% with 33 seconds left"). Score: 5, 5, 3, 5, 2 = 20. Risk: one more graphic a week; it can replace one recap post on a slow day.

**6. Grading the game** (writing, monthly Substack essay)
- Pitch: Eric is a statistician and former math teacher. Once a month he explains one idea the way he would to a class: why a 3-1 win can be a lucky win, what 60% actually means, why overtime points warp standings.
- Why now: Substack flags AI-assisted drafts; essays in Eric's own voice are the fix and the brand's human face.
- First version: Storyteller drafts an outline and examples from real games; Eric writes or rewrites it in his words. Feeds the voice guide.
- Asset: evergreen posts that also become Methods-adjacent search pages. Score: 4, 5, 3, 5, 2 = 19. Risk: Eric's time.

**7. Never Happened Before** (graphic + site log)
- Pitch: when a final score or stat line has never happened in league history, we say so the same night, and keep a running log.
- Why now: the rarity/scorigami method is already written.
- First version: a text-only post plus a site page listing each one with the date. Statistician checks against the full history before anything posts.
- Asset: a growing list that people link to. Score: 4, 4, 3, 5, 2 = 18. Risk: history data must be complete and cleared by Rights.

**8. My Team card** (first step toward an app)
- Pitch: every morning, one card per team (all 32 NHL teams first): yesterday's result, the number that mattered, league rank, last-10 trend, next game.
- Why now: it is the app's core screen without building an app. Fans share their own team's card.
- First version: render the 32 cards nightly to the site (private for now); no posting. Later, readers pick teams and get theirs by email or push.
- Asset: the content engine for an app and for team-level sponsor slots. Score: 4, 4, 2, 4, 3 = 17. Risk: 32 renders a day; check cost per render first.

**9. 3-2-1 shadow standings** (website)
- Pitch: a live page showing the whole NHL table under 3-2-1 points next to the real one, with who flips in and out.
- First version: reuse the standings script; one page. Score: pull 3, fit 5, effort 4, cost 4, compounding 1 = 17.

**10. Game Day companion app** (parked)
- Pitch: open the app during a game and see live win chance, deserve-to-win so far, and the moment that swung it.
- Why parked: needs team pages (4) and team cards (8) first, a live data feed Rights has cleared, and hosting that costs money. Revisit in the spring with the Strategist.
- Score: 5, 4, 1, 2, 2 = 14.

## Memo, Dec 20 2026 (ideas Eric collected from another creator's page)
Source: Ray Carpenter's Week 15 Panthers vs Bengals preview page (raycarp.com, TheSpade.Substack.com), shared by Eric as inspiration. We borrow the questions it answers, not its layout, colors or wording. Eric's design rules still apply (no bar charts, no busy dot plots, one font, number plus league rank plus last-10 trend).

**11. Run-lane gap diagram** (NFL preview box)
- Pitch: which gap (left end through right end) each offense runs best through, against how the opposing defense does on that gap. The football-fan version of "can they run on them".
- First version: seven text cells per team with EPA per carry and carries by gap from nflverse run_location and run_gap, best gap named in plain words, away team first. No arrows or bars.
- Score: pull 4, fit 4, effort 3, cost 5, compounding 2 = 18. Risk: small samples by gap; show carries and hide gaps under a minimum.

**12. Pass rush vs the QB** (NFL preview box)
- Pitch: pressure rate, blitz rate, time to pressure and sack rate for the rush, against how often the QB is pressured and how he does when blitzed.
- Risk: nflverse play by play has no pressure data. The source page uses a licensed provider, so Rights must clear a data source first (docs/data/SOURCES.md) before this is built. Free substitutes: sack rate, QB hits and scrambles from play by play.
- Score: 4, 4, 2, 3, 2 = 15.

**13. Weather twin** (NFL preview line)
- Pitch: the closest past game by temperature, wind and rain, and what happened there (total vs the closing total, run share).
- First version: nflverse games.csv already carries temp, wind and roof for 2000 on. Match on forecast temperature and wind, show one line. Needs a forecast feed that works from Actions (the forecast host was blocked in the sandbox on Dec 20).
- Score: 4, 5, 3, 5, 2 = 19.

**14. Kickoff-to-final weather timeline** (NFL preview, outdoor games)
- Pitch: hourly temperature, wind and rain chance with markers for kickoff, halftime and the final whistle.
- First version: one text row per hour, no radar maps. Same forecast feed as 13.
- Score: 3, 4, 3, 5, 2 = 17.

**15. Series history line** (NFL preview)
- Pitch: "Series since 1999: Bengals lead 4 to 3, one tie". Easy from games.csv. Eric's header rule says no subtext there, so it goes in a box, not the header.
- Score: 3, 5, 5, 5, 1 = 19.

Also noted and not recommended: last-five-games net EPA bars (bar chart, banned), 32-tick rank strips (busy dot plot, banned; our rank radars already cover this), precipitation radar maps (heavy, little fan value).
Recommendation: 15 and 13 first, they use data we already have.

## Memo, Dec 22 2026
What changed since last memo:
- Shipped: Model vs Eric, The Scorecard (first run today, then every Tuesday in the regular season). Team pages are on the private site (idea 4).
- Partly done: the Luck Ledger ran once for the NFL on Substack (idea 1). The report card has its calibration graphics and a weekly NFL record, with no page that collects them (idea 2).
- Off the table: Eric retired Shot Mix and NFL Playoff Scenarios, and shelved the Halftime Review and How They Play (docs/ideas/SHELF.md). Nothing below brings them back.
- Picked from the backlog: none on record since Dec 20.

**17. How far back is too far?** (graphic, then a site page) RECOMMENDED
- Pitch: your team is five points out in December. How often does a team in that spot still make the playoffs?
- Why now: the NHL has no games Dec 23, 24 or 25, so the standings freeze. We counted the last five seasons from our own game files, using the standings after Dec 20 each year. 67 of the 80 teams holding a playoff spot kept it (84%). Last season only 11 of 16 did, the fewest of the five.

| Points out of a spot on Dec 20 (2021-22 to 2025-26) | Teams | Made the playoffs |
|---|---|---|
| 0 to 2 | 13 | 3 |
| 3 to 5 | 31 | 8 |
| 6 or 7 | 11 | 2 |
| 8 or more | 25 | 0 |

- Through Dec 20 this season, seven teams were 8 or more back: Pittsburgh, Los Angeles, Columbus, Detroit, Toronto, Chicago and Vancouver. Boston, the Rangers, Seattle, St. Louis and Anaheim were all 2 back.
- First version: one text card with the four rows above and this year's teams named beside their row in team color, each with points, league rank and last-10 record. The NHL desk builds it, the Statistician reruns the count with games through Dec 22, the Art Director checks style. Proposed slot: the NHL standings post on Dec 24 or 25, when the table would be the same as the day before. It replaces that post, so the load stays flat. The swap needs Eric's OK.
- Asset: a lookup table that works on any date. Rerun it at the end of January and at the trade deadline, then build the same page for the NBA and NFL. "Can my team still make it" is a question people type into search. Earning later: a free search page that leads to the email list.
- Score: pull 4, fit 5, effort 5, cost 5, compounding 4 = 23.
- Risks: five seasons is a small sample, so print the counts beside any percent. "0 of 25" means it has not happened in these five seasons, and the card must say that. "Points out" is measured to the nearest open spot (division top three or wild card) and ignores games in hand. This season is 84 games against 82 before, so teams have a little more time.

**18. The Comeback Board** (website list plus a Substack box; sharpens idea 5)
- Pitch: one running list of the wins that looked impossible, all three sports together, ranked by how low the winner's chance got.
- Why now: December has been full of them. Our recap files hold 12 wins from under a 5% chance this month: six NBA, three NHL, three NFL. Utah beat the Lakers 120-119 from under 1% with 10 seconds left. Columbus beat Philadelphia in overtime last night from 2% with 42 seconds left. New England won in Kansas City last night from 3%.
- First version: a text table of the ten lowest for December (game, date, lowest chance, when, what turned it), run as a box in the last Substack issue before New Year. NBA and NHL recaps already save the low point. NFL recaps save it only in the story text, so the Data Engineer adds one field. The Analyst builds the list and the Statistician checks it.
- Asset: a list that grows every night with no extra writing, and a ready "ten wildest wins of the season" piece for each sport. Earning later: a named series a sponsor could attach to.
- Score: pull 5, fit 5, effort 3, cost 5, compounding 4 = 22.
- Risks: the order depends on how each model handles the last minute, so the Statistician checks late-game chances first and anything under 1% prints as "under 1%". It covers games we recapped, so call it "our board" until every final is in. No new daily post.

**16. Readers vs the model vs Eric** (Substack, then a line on the playoff Scorecard)
- Pitch: email readers pick every NFL playoff game. We score them as one team against the model and Eric.
- Why now: wild card weekend starts Jan 16 with six games, and the playoff Scorecard still has to be designed. The Week 15 Scorecard has the model at 139-83 picking winners and Eric at 124-98. Its caption asks "Whose picks would you take in Week 16?" and readers have no way to put their own picks on the board.
- First version: six polls in the Substack issue that week, one per wild card game. The majority pick is the readers' pick. Eric or the Storyteller copies the totals before the first kickoff. The Art Director leaves a third column in the playoff Scorecard design. The Social Producer adds one line to the caption saying where to vote.
- Asset: a reason to join the email list that comes back every week, and by next season a third record to follow from Week 1. Earning later: a sponsor for the readers' column.
- Score: pull 4, fit 5, effort 3, cost 5, compounding 4 = 21.
- Risks: a small vote can look silly, so print the number of voters and skip the column under 25 votes (a judgment call). No prizes and no entry fee, which keeps it a poll; Rights and Compliance confirms. I could not find Substack's own rules on who can vote or when a poll closes, so test one in a draft first. It adds a few minutes to a week Eric already spends on picks.
- Decision needed by Jan 6, before the playoff Scorecard is drawn.

**19. Where we were wrong** (Substack box, then a site page; sharpens idea 2)
- Pitch: once a month, the model's worst calls, what it missed, and whether anything changed because of it.
- Why now: a year-end list is natural and the misses are on file. In the NFL's Week 15 the model had Tampa Bay at 75% and New Orleans won 32-20. It had Kansas City at 68% and New England won 23-20. In the NHL the favorite has won 41 of the 74 games logged and matched to a final since Dec 11 (55%). The largest miss was Vegas at 74% on Dec 16, a shootout loss to San Jose.
- First version: about 200 words and a five-row text table in one January issue. The Statistician pulls the misses from the pick ledgers, the Storyteller drafts, Eric edits in his own voice.
- Asset: a dated public record of misses beside the model changelog, which readers and sponsors can check. Earning later: trust, which any paid tier will need.
- Score: pull 4, fit 5, effort 4, cost 5, compounding 3 = 21.
- Risks: one upset does not make a 75% call wrong, so each row needs the full record beside it. NBA picks need a proper ledger before they can join.

Lanes with nothing new: the app. The My Team card (8) is still the right first step.

One thing I looked at outside The Fine Print:
- The Sports Geek runs "Beat the Geek", where fans pick against its AI model for prizes ([playoff contest](https://www.prnewswire.com/news-releases/the-sports-geek-launches-second-annual-beat-the-geek-pro-football-playoff-pickem-contest-with-10-000-in-prizes-302657359.html), [this season](https://www.sportsgrid.com/nfl/article/think-you-know-the-nfl-better-than-an-ai)). It ran for a second straight postseason and now covers the regular season too, so the format has held up for them. Theirs is a betting contest with individual leaderboards. Idea 16 has no prizes or betting, and scores readers as one group.
- [HockeyBuzz](https://www.hockeybuzz.com/2025/12/22/nhl-playoff-predictions-christmas-standings) ran a Christmas standings check last December: 53 of 64 teams (83%) over four seasons. Our counts differ from theirs in three of those seasons. We cut off at Dec 20, and their piece lists the same standings for two seasons, so we use our own count. The part we add is how far back each team is.

Recommendation: pick 17 this week. The count is done, the NHL break gives it a slot that adds no post, and the same table can run again in January and at the deadline. If only one more is picked, make it 16, because the playoff Scorecard design needs to know by Jan 6.

## Memo, Dec 29 2026
What changed since last memo:
- Picked from the backlog: none on record since Dec 22.
- Missed window: idea 17 was built around the Dec 24 and 25 NHL standings slots, which have passed. Its next natural run is the end of January.
- Still waiting: idea 16 needs a yes or no by Jan 6, before the playoff Scorecard is drawn.
- New evidence: the first audience scoreboard, for Dec 21 to 27 (`logs/audience/2026-12-29.md`). It is one week, and post types run at different hours, so every reading below is a lead to test.
- None of the ideas below adds a scheduled post.

**20. Eric's Notebook** (Substack, weekly) RECOMMENDED
- Pitch: the best things Eric wrote by hand this week, each with its picture, the strongest reply it got and what happened next.
- Why now: on X, Eric's 12 hand-written posts drew 19.7 likes, replies and reposts per 1,000 views. The best automated type with at least five posts, NHL recaps, drew 4.8. That writing scrolls away the same night, and the promos for our Substack articles drew 4.0.
- First version: one Substack issue with three to five of his posts from the past week. The Social Producer pulls the posts and their numbers, the Storyteller adds a "what happened next" line to each, the Statistician rechecks every number, and Eric edits and publishes. It takes the place of one article that week.
- Asset: a dated archive in Eric's own words, a steady reason to join the email list, and real samples for his voice guide. Earning later: the kind of named weekly note a sponsor could sit beside.
- Score: pull 4, fit 5, effort 4, cost 5, compounding 4 = 22.
- Risks: a few big posts carry the average. A typical hand-written post got 106 views, below the 122 for an NHL recap, and his two on Bluesky averaged 0.5 likes, replies and reposts against 0.8 for NFL recaps. It leans on Eric having written enough that week, so skip any week with fewer than three posts worth keeping. Paraphrase replies without the person's name unless they say yes.
- Test: run it twice, then compare new email sign-ups in those weeks with the two weeks before. Eric supplies the counts, which stay out of this public file.

**21. The season on one page** (Substack first, then the team pages)
- Pitch: the week your team's season ends, one page tells you what happened: the record, the number that explains it, and the game that turned it.
- Why now: NFL seasons start ending for good before wild card weekend on Jan 16. The Scorecard, the Super Bowl odds card and the clinch card run only in the regular season, so the NFL desk has room in its week.
- First version: one page for one eliminated team Eric names. Four lines of text: final record, one offense and one defense stat with league rank and recent trend, the regular-season game with the biggest swing in win chance, and one question for next year. The NFL desk builds it from the recap files and the NFL Team Card, the Statistician checks it, and the Art Director checks style. If Eric likes it, the rest run together in one Substack issue after Week 18.
- Asset: a template every desk can reuse when the NHL and NBA regular seasons end, and a page per team that people can find by search once the site is public. Earning later: a season archive that supports the paid tier.
- Score: pull 5, fit 5, effort 2, cost 4, compounding 5 = 21.
- Risks: a lot of facts to check in a week when the playoffs also start, which is why it begins with one team. A new layout has to pass on this season's past games before it goes out. Any social post would need Eric's OK and a slot to replace.

**22. Scores that make no sense** (video series plus a running list)
- Pitch: the games where the team with far fewer chances won anyway, kept in one list all season.
- Why now: the first video, "This score makes no sense", went up Dec 26. It had 180 views and 7 likes on TikTok a day later, and 4 likes on Instagram. The NHL alert that tells Eric a game is worth a post already checks every game for this kind of result.
- First version: a text table of the ten strangest NHL results this season (date, score, who had the better chances, one plain sentence on why). The NHL desk pulls it from the alert's scoring and the Statistician checks the order. It runs once as a Substack box. The top row becomes the next script for the Video Editor, inside the video count already planned.
- Asset: a list that grows every night with no extra writing, and a stock of video scripts. The NFL can join next because it has the same kind of model. Earning later: a named series a sponsor could attach to.
- How it differs: the Luck Ledger (1) is about teams over a season and the Comeback Board (18) is about how late a game turned. This one is about a final score that hides who played better.
- Score: pull 5, fit 5, effort 3, cost 5, compounding 4 = 22.
- Risks: one video is thin evidence. The house caption rules bar "luck" and "deserved to win" in story lines, so write it as chances for and against. Score every game with one version of the shot model, or the order will be wrong.

**23. The news file** (graphic template, NHL first)
- Pitch: when a coach is fired or a star is traded, the numbers on him are ready while people are still talking about it.
- Why now: NHL breaking news had the most typical views of any post type on X that week, 260, from only two posts. The two coaching change cards and the player card already exist, and each has to be asked for by name.
- First version: one card with fixed slots for the bottom line, three stats with league rank and last-10 trend, and the source of the report. The NHL desk tests it on this season's coaching changes and one past trade, with nothing posted. Eric decides on each real one. On a news day it takes the place of one automated NHL preview on X, a type that drew 2.7 per 1,000 views across 37 posts.
- Asset: a template all three desks can use, ready for the NHL trade deadline. Earning later: ready-made cards are what podcasts and local media might license.
- Score: pull 4, fit 4, effort 3, cost 5, compounding 4 = 20.
- Risks: two posts prove very little. Speed invites mistakes, so nothing goes out until the report is confirmed and the usual checks pass. Leave salary and contract terms off until Rights settles a source.

**24. The corrections page** (website)
- Pitch: when we get something wrong, one page says what we posted, what is right and what we changed.
- Why now: the engagement playbook already says to correct a wrong number publicly in one line. Those lines are scattered across posts, and the site's About page has only an email address for corrections. The page should exist before the site goes public.
- First version: a short policy and a dated text list on the private site. The Copy Editor writes each entry, the Webmaster adds the page and Eric approves every line. It covers facts we got wrong. Model calls that missed stay in idea 19.
- Asset: a public record of how we handle mistakes, for readers and any future sponsor to check. Earning later: trust, which a paid tier will need.
- Score: pull 2, fit 5, effort 5, cost 5, compounding 3 = 20.
- Risks: it puts our mistakes in one place. A [published experiment](https://www.cambridge.org/core/journals/journal-of-experimental-political-science/article/corrections-dilemma-media-retractions-increase-belief-accuracy-but-decrease-trust/A6A9A16D97F22E1CA22B051D215E752B) found that a retraction left readers better informed and lowered their trust in the outlet slightly. The case for this page is honesty, and I don't expect it to grow the audience.

Lanes with nothing new: the app. It is in development with daily games in testing, and finishing those comes first.

What I looked at outside The Fine Print:
- Season wrap-ups: [NBC Sports](https://www.nbcsports.com/fantasy/football/news/2025-26-nfl-season-recap-final-review-and-look-ahead-analysis-for-all-32-teams) writes an essay on every NFL team in one very long page. [Sports Illustrated](https://www.si.com/nfl/2024-final-grades-liminated-afc-teams) gave each AFC team a letter grade, an MVP and a best and worst moment. In the parts I read, neither used win chances or charts. Idea 21 is one page per team built on the game that swung most, and it gives no grades.
- Corrections: [ESPN](https://www.espn.com/espn/corrections) keeps a dated public list with a short policy on top and says small statistical slips are left off. Numbers are what we sell, so ours should include them.

Recommendation: pick 20. Eric has already written most of it, it adds no post, and two issues are enough to see whether it brings in email sign-ups. The evidence is one week and leans on a few big posts, so treat it as a cheap test. If a second one is picked, make it the one-team version of 21, because it loses its moment once the playoffs start.

## Memo, Dec 30 2026 (Team Breakdown, from Eric)
What changed since last memo: Eric asked for a breakdown of the Orlando Magic on Dec 29, then on Dec 30 asked to archive it as an idea and put it in the website's beta section. Not released.

**25. Team Breakdown** (website beta, plus on-call graphics)
- Pitch: name a team and get three answers. What works and what doesn't, why it beats one opponent and loses to another, and how far it is from the best teams.
- First example: the Magic, three phone cards (G-117). Files and script: `nba-content/magic-breakdown-2026-12-29/` in project files. Every number is computed from `nba/data`.
- What the example found: Orlando was +50 over its last two games with the 76ers and -38 over two with the Hornets. Threes alone were +48 and -33.
- Asset: a page for all 30 teams that updates with the nightly data, and a card set whenever a team is in the news.
- Score: pull 5, fit 5, effort 4, cost 5, compounding 4 = 23.
- Risks: the titles and the choice of opponents were written by hand for Orlando. The shot model sees shot type and distance, not how open the shooter was. Records split at the league average move with it: Orlando went from 12-3 and 5-12 to 13-3 and 4-12 when the rest of the Dec 29 games were added, because one game sat on the line.

Where it could go, in the order I would try it:
1. **Any team, same three cards.** Rules pick the rows and the opponents, so nobody chooses by hand. NBA first, all 30 teams.
2. **The swing stat.** For each team, the one number that best separates its wins from its losses. The Statistician has to test that it holds up in games it wasn't picked from, or it is only a description of the past.
3. **Pick two opponents.** On the website, the reader chooses any two and sees card 2 for them.
4. **The gap, week by week.** Card 3 as a line over the season: is the team closing on the top three, and is offense or defense doing it?
5. **With and without a player.** The team's numbers in games he played and missed, with the game count beside them so nobody reads too much into nine games.
6. **NHL and NFL versions.** Shots and goaltending for hockey. The NFL has too few games for last-10 numbers, so it uses the last four.

Before anything is released: run it on every team this season, Statistician sign-off on the model numbers, and the usual final look (docs/process/REVIEW-PATH.md).

Recommendation: build 1 for the beta section and test 2 beside it. If 2 holds up, it is the headline of each page.

## Weekly memo format (copy for each new memo)
```
## Memo, <date>
What changed since last memo: <picked / shipped / dropped, one line each>
New ideas (3 to 5): <name, lane, pitch, why now, first version + builder, asset, score, risks>
One thing I looked at outside The Fine Print: <what, link, what we learn>
Recommendation: <the one idea to pick this week and why>
```
