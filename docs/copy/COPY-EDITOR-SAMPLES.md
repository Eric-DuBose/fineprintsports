# Copy Editor samples

Every caption committed this week, run through the new caption writers and the Copy Editor gate (claude-sonnet-5-5). Generated 2026-12-08 19:17 UTC by scripts/copyedit_sample.py.

| Verdict | Count |
|---|---|
| FAIL | 1 |
| FIX | 27 |
| PASS | 9 |

## NBA standings: `graphics/nba/captions/2026-12-08.json [nba-standings]`
**Verdict: FIX** (The story only restates the standings leaders, which the graphic already shows. It gives no real hook.; "Hottest team" is questionable. Houston is on a six-game win streak, but Minnesota and Miami are also 8-2 in their last 10, and the graphic's HOT list shows all three together. The claim should be limited to what the data says.; The graphic's hashtag #SanAntonio is the only team tag, which fits the West leader but not the East or Houston. This is minor and left for the foot, which code controls.)

Before (as committed):
```
NBA standings through Dec 7

Philadelphia (18-6) lead the East and San Antonio (19-5) the West, though Philadelphia's record is well ahead of its 13.2 margin figure.

#FinePrintSports #NBA #MadeForThis #SanAntonio
```
New caption writer:
```
NBA standings through Dec 7

The Spurs (19-5) lead the West and the 76ers (18-6) lead the East. The Rockets (18-5) are the hottest team, riding a six-game win streak.

#FinePrintSports #NBA #MadeForThis #SanAntonio #AllFire
```
After the Copy Editor (what would post):
```
NBA standings through Dec 7

Houston is 18-5 and has won six straight, half a game behind San Antonio in the West. The Rockets are 8-2 over their last 10.

#FinePrintSports #NBA #MadeForThis #SanAntonio #AllFire
```

## NBA tonight: `graphics/nba/captions/2026-12-08.json [nba-tonight]`
**Verdict: PASS**

Before (as committed):
```
NBA tonight, Tuesday Dec 8

Two NBA games tonight, with the first tip at 7:00 ET, and the Game of the Night pits San Antonio at Memphis.

#FinePrintSports #NBA #SanAntonio #GrindCity
```
New caption writer:
```
NBA tonight: 2 games, Tuesday Dec 8

The Spurs (19-5) visit the Grizzlies (16-8) at 9:30 ET. San Antonio has the best record in the West, so this is the game to watch tonight.

#FinePrintSports #NBA #SanAntonio #GrindCity
```
After the Copy Editor (what would post):
```
NBA tonight: 2 games, Tuesday Dec 8

The Spurs (19-5) visit the Grizzlies (16-8) at 9:30 ET. San Antonio has the best record in the West, so this is the game to watch tonight.

#FinePrintSports #NBA #SanAntonio #GrindCity
```

## NBA recap: `graphics/nba/2026-12-07/401937103.json`
**Verdict: PASS** (no story line to check)

Before (as committed):
```
Game of the Night

Pacers 138, Heat 110

The Fine Print ⬇️

#FinePrintSports #NBA #YesCers #HeatNation
```
After the Copy Editor (what would post):
```
Game of the Night

Pacers 138, Heat 110

The Fine Print ⬇️

#FinePrintSports #NBA #YesCers #HeatNation
```

## NBA recap: `graphics/nba/2026-12-07/401937104.json`
**Verdict: FIX** (Story says Barnes had 7 assists. That number is not in the facts, the alt text or the graphic, so it can't be checked and must be cut.; Story is a flat two-fact list and leaves out the hook, which is the late comeback. Toronto closed on a 7-0 run with Charlotte scoreless.; Sentence one is a bit clumsy for a casual fan ('was 41% with 33 seconds left in the third quarter') and doesn't say Toronto came back and won.)

Before (as committed):
```
Raptors 117, Hornets 111

Toronto's win chance was 41% with 33 seconds left in the third quarter. Scottie Barnes finished with 54 points and 7 assists.

The Fine Print ⬇️

#FinePrintSports #NBA #WeTheNorth #HiveMentality
```
After the Copy Editor (what would post):
```
Raptors 117, Hornets 111

Toronto's win chance dropped to 41% late in the third. Then Scottie Barnes finished with 54 points, and the Raptors closed on a 7-0 run with Charlotte scoreless.

The Fine Print ⬇️

#FinePrintSports #NBA #WeTheNorth #HiveMentality
```

## NBA recap: `graphics/nba/2026-12-07/401937105.json`
**Verdict: FIX** (The story repeats the score (118-91) already in the head, which breaks the no-repeat rule.; The hook is the 37% low point, but the story gives no context for why it matters, and 'win chance was 37%' reads as if it was the starting number. The graphic shows pregame odds of 39.3%, so 37% was only a small dip. It should not be framed as a big comeback.; The story leaves out the real driver of the game, the two 13-0 runs, which is the headline in the graphic.)

Before (as committed):
```
Nets 118, Bulls 91

Brooklyn's win chance was 37% with 10:14 left in the first quarter. The Nets went on to win 118-91 over the Bulls.

The Fine Print ⬇️

#FinePrintSports #NBA #NetsWorld #SeeRed
```
After the Copy Editor (what would post):
```
Nets 118, Bulls 91

Brooklyn never fell below a 37% win chance, then ripped off 13-0 runs in the second and third quarters to pull away. Danny Wolf had 22 points and 10 rebounds.

The Fine Print ⬇️

#FinePrintSports #NBA #NetsWorld #SeeRed
```

## NBA recap: `graphics/nba/2026-12-07/401937106.json`
**Verdict: FIX** (Story implies Curry's 47 points all came after the 13% moment ('Then Stephen Curry scored 47 points'), which is false and misleading. He scored 47 over the whole game.; Hook leaves out the real payoff: the comeback from 114-107 and the missed 27-footer at the end, which are in the facts and graphic.; Sentence structure is clumsy for a one-read recap. A better version states the comeback and the final shot plainly.)

Before (as committed):
```
Warriors 120, Pelicans 119

Golden State had a 13% chance with 4:25 left. Then Stephen Curry scored 47 points.

The Fine Print ⬇️

#FinePrintSports #NBA #DubNation #Pelicans
```
After the Copy Editor (what would post):
```
Warriors 120, Pelicans 119

Golden State trailed 114-107 with 4:25 left and had a 13% chance. Curry finished with 47, and Zion Williamson's last shot, a 27-footer, missed.

The Fine Print ⬇️

#FinePrintSports #NBA #DubNation #Pelicans
```

## NFL standings: `graphics/nfl/weekly/nfl_standings_2026-12-08.json`
**Verdict: FIX** ("at just 20%" is a hype-style editorial qualifier and reads oddly. It treats 20% as small when the point is that it's the best odds in the league.; The story misses the real hook in the numbers: the 49ers are the clear favorite (20% vs. Bills 16%), and the Bills are the only AFC team near them. Better to give a plain, checkable comparison.; "hold the top seeds for now" is fine for December, but the sentence stacks two ideas awkwardly; simplify into short sentences.)

Before (as committed):
```
NFL standings through Week 13

After 10,000 sims through Week 13, the 11-1 49ers lead the field at 20.4% to win it all, with the 10-2 Bills at 16.2% and the Jaguars at 11.5%.

#FinePrintSports #NFL #FTTB #BillsMafia
```
New caption writer:
```
NFL standings through Week 13

The Bills (10-2) and 49ers (11-1) hold the top seeds for now. Our model makes the 49ers the Super Bowl favorite at just 20%.

#FinePrintSports #NFL #FTTB #BillsMafia
```
After the Copy Editor (what would post):
```
NFL standings through Week 13

The 49ers (11-1) and Bills (10-2) hold the top seeds for now. Our model gives the 49ers a 20% shot at the Super Bowl, the best in the league. The Bills are next at 16%.

#FinePrintSports #NFL #FTTB #BillsMafia
```

## NFL recap: `graphics/nfl/2026-12-03/2026_13_KC_LA.json`
**Verdict: FIX** (Graphic shows Mahomes 28/44, 315 yds, 2 INT and no TD pass, so the hook is true, but the caption's 'Kansas City still ended' is clear and fine; the issue is 'picks' is slang that is acceptable, yet 'is in the fine print' is a brand-pun style closer that adds nothing for a casual fan.; Second sentence does not say why to open the graphic in concrete terms; the graphic's real hook is the 4th-and-2 stop moving Chiefs win chance from 77% to 89%, which is checkable in the graphic.; Graphic header has a possible inconsistency: Q2 shows 9 KC points on a scoreboard with a Tucker FG-only box, and the verdict says Chiefs won the pregame line as 'Rams -1.5' while win chance 49% for KC; these are not caption issues but the 81% deserve-to-win figure should not be paraphrased as deserving, and the caption avoids it correctly.; rewrite rejected: number 77 not in the caption, facts or alt text; rewrite rejected: number 89 not in the caption, facts or alt text; Previous rewrite used 77% and 89%, which appear only in the graphic and not in the caption, facts or alt text, so code rejected it.; Original story says Mahomes 'threw two picks'; the graphic says 2 INT, so this is fine, but 'is in the fine print' is a brand-style tease that adds nothing a fan can use.; Graphic shows Tucker kicked three field goals but his line is 3 of 4 FG; no conflict, but the story should stay with checkable facts from the deck.)

Before (as committed):
```
Chiefs 17, Rams 10

Patrick Mahomes threw two picks and no touchdowns, and Kansas City still ended the Rams' five-game win streak. The fourth-and-2 stop that sealed it is in the fine print.

Today's Fine Print ⬇️

#FinePrintSports #NFL #ChiefsKingdom #RamsHouse
```
After the Copy Editor (what would post):
```
Chiefs 17, Rams 10

Patrick Mahomes threw two interceptions and no touchdowns, and Kansas City still ended the Rams' five-game win streak. Kenneth Walker's run and a fourth-and-2 stop decided it.

Today's Fine Print ⬇️

#FinePrintSports #NFL #ChiefsKingdom #RamsHouse
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_BUF_NE.json`
**Verdict: FIX** (Story repeats the deck almost word for word (sacked six times as an 8.5-point underdog), so it adds nothing for someone who opens the graphic.; "The play that won it wasn't the 52-yard run. It was a 13-yard catch off the goal line." is a rhetorical "wasn't X, it was Y" twist that takes a second read and is an opinion about causation. The graphic shows the 52-yard run took win chance from 93% to 100% and the 13-yard catch from 69% to 93%, but the 4th-and-goal stop (29% to 69%) was the biggest swing at 41%, so calling the catch the play that won it is shaky.; The game was not won in a way that can be stated as "the play that won it" without hedging; the graphic itself calls the 4th-and-goal stop the 41% swing on one snap.; Neutral recap voice: wording like "anyway" and "nobody will remember" style framing leans editorial.; rewrite rejected: number 4 not in the caption, facts or alt text; rewrite rejected: number 29 not in the caption, facts or alt text; rewrite rejected: number 69 not in the caption, facts or alt text; Original story claims the 13-yard catch off the goal line was the play that won it, but the graphic credits the 4th-and-goal stop as the biggest swing (41%) and the 13-yard catch as the play nobody will remember. The claim is not supported.; Previous rewrite used numbers (4, 29, 69) that are not in the caption, facts or alt text, so the code rejected it.; "Sacked six times as an 8.5-point underdog" repeats the deck almost word for word, so the new story should lead with the stand instead.)

Before (as committed):
```
Patriots 26, Bills 24

Sacked six times as an 8.5-point underdog, New England beat Buffalo anyway. The play that won it wasn't the 52-yard run. It was a 13-yard catch off the goal line.

Today's Fine Print ⬇️

#FinePrintSports #NFL #ForeverNE #BillsMafia
```
After the Copy Editor (what would post):
```
Patriots 26, Bills 24

New England stopped Josh Allen twice at the 1-yard line late in the game. Those two stands sealed the win over a Bills team that was 10-2.

Today's Fine Print ⬇️

#FinePrintSports #NFL #ForeverNE #BillsMafia
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_CAR_MIN.json`
**Verdict: PASS**

Before (as committed):
```
Vikings 30, Panthers 17

Justin Jefferson: 13 catches, 219 yards. Minnesota led 20–0 at the half, and the win-probability chart shows how early Carolina's streak was over.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Skol #KeepPounding
```
After the Copy Editor (what would post):
```
Vikings 30, Panthers 17

Justin Jefferson: 13 catches, 219 yards. Minnesota led 20–0 at the half, and the win-probability chart shows how early Carolina's streak was over.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Skol #KeepPounding
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_CIN_CLE.json`
**Verdict: FIX** ("Cincinnati still scored one touchdown" is clumsy and reads as if the touchdown was a surprise. The hook is that Chase had a huge game and Cincinnati scored only one touchdown.; "Here's where it turned." is filler and does not give a fan a reason to open the graphic.; Story misses the real hook in the graphic: a 7-point underdog won by 17, with a 25% pregame win chance. That is the surprise a casual fan would want to see.)

Before (as committed):
```
Browns 27, Bengals 10

Ja'Marr Chase caught 12 passes for 172 yards, and Cincinnati still scored one touchdown. Cleveland sacked Joe Burrow five times. Here's where it turned.

Today's Fine Print ⬇️

#FinePrintSports #NFL #DawgPound #RuleTheJungle
```
After the Copy Editor (what would post):
```
Browns 27, Bengals 10

Cleveland was a 7-point underdog and won by 17. Ja'Marr Chase caught 12 passes for 172 yards, but Cincinnati scored one touchdown and Joe Burrow was sacked five times.

Today's Fine Print ⬇️

#FinePrintSports #NFL #DawgPound #RuleTheJungle
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_DET_ATL.json`
**Verdict: FIX** (Uses the jargon term "expected points" (twice, as 8.5 and 7.4), which the caption rules ban. A casual fan won't get "added 8.5 expected points".; "That gap, two picks and a fourth-down stop decided it" is a clumsy run-on, and saying the numbers "decided it" reads like a claim of what deserved to win.; The story should lead with a plain hook from the facts: two Dalton interceptions, the fourth-down stop and the five straight losses are all checkable in the deck and graphic.; rewrite rejected: number 3 not in the caption, facts or alt text; rewrite rejected: number 9 not in the caption, facts or alt text; Story uses 'expected points', which is banned model jargon.; Story is clumsy and a casual fan won't parse 'that gap'. It also lists too many items in one sentence, over the 25-word limit.; Earlier rewrite used 3 and 9 (the 3-9 record), which are not in the caption, facts or alt text. Only 'five straight' is checkable there.)

Before (as committed):
```
Lions 20, Falcons 12

Jared Goff added 8.5 expected points. Andy Dalton cost Atlanta 7.4. That gap, two picks and a fourth-down stop decided it, and the Falcons have lost five straight.

Today's Fine Print ⬇️

#FinePrintSports #NFL #OnePride #DirtyBirds
```
After the Copy Editor (what would post):
```
Lions 20, Falcons 12

Detroit picked off Andy Dalton twice and stopped Atlanta on fourth down. The Falcons have now lost five straight.

Today's Fine Print ⬇️

#FinePrintSports #NFL #OnePride #DirtyBirds
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_GB_NO.json`
**Verdict: PASS**

Before (as committed):
```
Packers 33, Saints 20

Tied midway through the third quarter, then Jordan Love threw two touchdowns before the quarter was out. See the exact moment Green Bay's win chance broke open.

Today's Fine Print ⬇️

#FinePrintSports #NFL #GoPackGo #Saints
```
After the Copy Editor (what would post):
```
Packers 33, Saints 20

Tied midway through the third quarter, then Jordan Love threw two touchdowns before the quarter was out. See the exact moment Green Bay's win chance broke open.

Today's Fine Print ⬇️

#FinePrintSports #NFL #GoPackGo #Saints
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_HOU_PIT.json`
**Verdict: FIX** (Story says Houston intercepted Rudolph 'at its own 1'. Per the graphic, Houston intercepted him at Houston's own 1, but the sentence reads as if Houston is the subject who got pinned, then 'never got out' is ambiguous about who. A fan can't tell who was pinned.; 'then never got out' is vague and contradicts the graphic: Houston did get out of the 1 (went three-and-out, punted, Pittsburgh took over at HOU 35).; Missing the real hook: Rudolph's 3rd-and-7 throw to Pittman let Pittsburgh run the clock to 3 seconds. 'Here's how field position decided it' is filler and a teaser line.; Win chance: Steelers had a 40% pregame chance and this was the 41st-biggest upset of 2026 is a stronger, checkable hook but the story should stay short and plain.; rewrite rejected: over length: 281 > 280; rewrite rejected: over 280 characters; The original story says Houston intercepted Rudolph at its own 1, then 'never got out'. Pittsburgh was the team that threw the pick, so the sentence reads as if Pittsburgh was pinned. The graphic shows Houston was the team pinned at its own 1.; 'Here's how field position decided it' is filler and leaves out the actual hook.; The earlier rewrite was over the 280-character limit and the story must be at most 200 characters. It also said 'at its own 1' without making clear that Houston was the team that got the ball there.)

Before (as committed):
```
Steelers 13, Texans 10

Houston intercepted Mason Rudolph at its own 1, then never got out. Pittsburgh kicked the winner with 3 seconds left. Here's how field position decided it.

Today's Fine Print ⬇️

#FinePrintSports #NFL #HereWeGo #HTownMade
```
After the Copy Editor (what would post):
```
Steelers 13, Texans 10

Houston picked off Rudolph at its own 1, then went three-and-out. Rudolph's 3rd-and-7 throw to Pittman let Pittsburgh kneel and kick the winner with 3 seconds left.

Today's Fine Print ⬇️

#FinePrintSports #NFL #HereWeGo #HTownMade
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_JAX_CHI.json`
**Verdict: FIX** (Story says Jacksonville led 9–0 with 46 seconds left, but the graphic shows 0:46 left in the half for the 27-0 run (Q2 :46 is the Odunze TD). The facts say 'under a minute', so '46 seconds' is checkable only loosely; safer to match the deck wording.; The story repeats the score angle ('scored the next 27'): Chicago did score 27 unanswered, but this is the headline/kicker restated; also 'took the ball away four times' is fine (graphic: 4 takeaways).; 'Two plays 12 seconds apart flipped it' is vague and a second-read hook; the graphic says 'Two swings in 12 seconds' (touchdown and fumbled kickoff), so name them plainly.)

Before (as committed):
```
Bears 27, Jaguars 9

Jacksonville led 9–0 with 46 seconds left in the half. Chicago scored the next 27 and took the ball away four times. Two plays 12 seconds apart flipped it.

Today's Fine Print ⬇️

#FinePrintSports #NFL #DaBears #DUUUVAL
```
After the Copy Editor (what would post):
```
Bears 27, Jaguars 9

Jacksonville led 9–0 with under a minute left in the half. Then Odunze caught a 49-yard touchdown and the Jaguars fumbled the kickoff, 12 seconds apart. Chicago took the ball away four times.

Today's Fine Print ⬇️

#FinePrintSports #NFL #DaBears #DUUUVAL
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_LAC_TB.json`
**Verdict: PASS**

Before (as committed):
```
Buccaneers 20, Chargers 12

Four Cameron Dicker field goals were all Los Angeles had. Two first-half Justin Herbert picks and Baker Mayfield's two scores drop the Chargers to 1–11.

Today's Fine Print ⬇️

#FinePrintSports #NFL #GoBucs #BoltUp
```
After the Copy Editor (what would post):
```
Buccaneers 20, Chargers 12

Four Cameron Dicker field goals were all Los Angeles had. Two first-half Justin Herbert picks and Baker Mayfield's two scores drop the Chargers to 1–11.

Today's Fine Print ⬇️

#FinePrintSports #NFL #GoBucs #BoltUp
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_MIA_DEN.json`
**Verdict: PASS**

Before (as committed):
```
Broncos 41, Dolphins 10

It was 3–3. Then Denver scored 38 straight. Bo Nix went 23 of 27 with three touchdowns, and Miami falls to 1–11 with six losses in a row.

Today's Fine Print ⬇️

#FinePrintSports #NFL #BroncosCountry #FinsUp
```
After the Copy Editor (what would post):
```
Broncos 41, Dolphins 10

It was 3–3. Then Denver scored 38 straight. Bo Nix went 23 of 27 with three touchdowns, and Miami falls to 1–11 with six losses in a row.

Today's Fine Print ⬇️

#FinePrintSports #NFL #BroncosCountry #FinsUp
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_PHI_ARI.json`
**Verdict: FIX** (Story says 6% win chance, but the graphic's headline, kicker and stat tile give the low point as 5% (the 6% is the pre-touchdown figure on play 1). The kicker in the facts says 5%, so the story should match it.; The story says 'two late interceptions' but Wilson's first interception came in the same sequence as the comeback, and the go-ahead field goal is left out; the win came on the field goal and the final pick, so the summary is incomplete.; 'The whole comeback, play by play.' is a filler sign-off and not a hook; the post needs its own surprising true thing, like the 5% low point or the 38% swing on one snap.)

Before (as committed):
```
Cardinals 39, Eagles 38

Arizona was down to a 6% win chance late in the fourth. A 91-yard touchdown and two late interceptions later, it won by one. The whole comeback, play by play.

Today's Fine Print ⬇️

#FinePrintSports #NFL #BirdCityFootball #FlyEaglesFly
```
After the Copy Editor (what would post):
```
Cardinals 39, Eagles 38

Arizona's win chance sank to 5% in the fourth quarter. A 91-yard touchdown, a late field goal and two Mack Wilson interceptions flipped it. One pick moved the odds 38%.

Today's Fine Print ⬇️

#FinePrintSports #NFL #BirdCityFootball #FlyEaglesFly
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_SF_NYG.json`
**Verdict: PASS**

Before (as committed):
```
49ers 33, Giants 23

The Giants led 16–13 late in the first half. Brock Purdy threw four touchdowns, three from 4 yards or closer, and San Francisco is 11–1.

Today's Fine Print ⬇️

#FinePrintSports #NFL #FTTB #TogetherBlue
```
After the Copy Editor (what would post):
```
49ers 33, Giants 23

The Giants led 16–13 late in the first half. Brock Purdy threw four touchdowns, three from 4 yards or closer, and San Francisco is 11–1.

Today's Fine Print ⬇️

#FinePrintSports #NFL #FTTB #TogetherBlue
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_WAS_TEN.json`
**Verdict: FIX** (Story says the first-snap touchdown was 83 yards, which matches the deck and alt text. But the graphic's linescore shows Washington scoring 0 in the first quarter and Tennessee 10, so the first-snap TD is plausible. The real problem is the streak: the story says the strip-sack 'ended a five-game skid', but the strip-sack set up the clinching score. The win ended the skid, not the sack itself.; 'Every swing is in the chart' is filler and does not give a reason to open the graphic. It should point to a specific hook such as the 35% pregame chance, which is in the graphic.; The graphic's kicker says the win ended Washington's streak, but the facts do not give the length of that streak, so it should not be mentioned.; rewrite rejected: over length: 294 > 280; rewrite rejected: number 35 not in the caption, facts or alt text; rewrite rejected: over 280 characters; Story says 83-yard touchdown, but the facts and alt text say the same, so that is fine. However, the graphic's header says 'Titans 27, Commanders 20' and the long play checks out; the real issue is the clause 'A late strip-sack ended a five-game skid', which is vague about who made it and doesn't tie to the clinching score.; 'Every swing is in the chart' is filler and tells the reader nothing.; Earlier rewrite used a 35% figure that is not in the caption, facts or alt text, and ran over length; this version drops it and stays under 200 characters.)

Before (as committed):
```
Titans 27, Commanders 20

Tennessee scored on the first snap, an 83-yard Cam Ward to Carnell Tate touchdown. A late strip-sack ended a five-game skid. Every swing is in the chart.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Titans #RaiseHail
```
After the Copy Editor (what would post):
```
Titans 27, Commanders 20

Tennessee scored on the game's first snap, an 83-yard Cam Ward touchdown to Carnell Tate. Jermaine Johnson's late strip-sack set up the clinching score and ended a five-game losing streak.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Titans #RaiseHail
```

## NFL recap: `graphics/nfl/2026-12-07/2026_13_DAL_SEA.json`
**Verdict: FIX** ("All four of Seattle's touchdowns were runs of 1 or 2 yards" can't be checked. The graphic gives only two TD lengths (Barner's 1-yard run and Charbonnet's 2-yard run), and the TD count and yardages don't clearly reconcile with the box score.; The strongest checkable hook, Seattle's running backs outgaining Dallas 198 yards to 50, is the graphic's headline kicker and goes unused.)

Before (as committed):
```
Seahawks 36, Cowboys 10

All four of Seattle's touchdowns were runs of 1 or 2 yards. Its 1-yard score with 9 seconds left in the first quarter gave it the lead, and it never trailed again.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Seahawks #DallasCowboys
```
After the Copy Editor (what would post):
```
Seahawks 36, Cowboys 10

Seattle's running backs ran for 198 yards to Dallas's 50. The Seahawks took the lead with 9 seconds left in the first quarter and never trailed again.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Seahawks #DallasCowboys
```

## NHL standings: `graphics/captions/2026-12-03.json [standings]`
**Verdict: FIX** (Unverifiable claims: '49 seconds from slipping out of a wild-card spot' and 'Vincent Trocheck tied it' (Trocheck is a Rangers player, not Utah) appear in no facts, alt text or graphic. Invented name and detail.; 'Winnipeg stays on the outside' is not supported: Winnipeg is 6th in the Central on the graphic, and the facts give no wild-card detail.; Second sentence is a fragment-style list ('Rangers in, Islanders out') that doesn't say what it means for a casual fan; it needs plain wording.; Story repeats the specific Utah-Winnipeg game but the hook cannot be checked, so the story should use the checkable 3-2-1 flips as the hook.)

Before (as committed):
```
Utah was 49 seconds from slipping out of a wild-card spot. Vincent Trocheck tied it, Utah won in a shootout, and Winnipeg stays on the outside.

Under 3-2-1: Rangers in, Islanders out.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #TusksUp #GoJetsGo #NYR #Isles
```
After the Copy Editor (what would post):
```
Utah beat Winnipeg 6-5 in a shootout last night. Under 3-2-1 scoring, the Rangers and Anaheim would be in a playoff spot, and the Islanders and Seattle would be out.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #TusksUp #GoJetsGo #NYR #Isles
```

## NHL standings: `graphics/captions/2026-12-04.json [standings]`
**Verdict: FIX** (Before: "The Rangers had scored 3 goals in their last 4 games." After: cut. This stat is not in the facts, the alt text or the graphic, so it can't be checked.; The rest of the story is correct: the graphic shows the Rangers 4th in the Metro and 3rd under 3-2-1, one spot ahead of the Islanders, who fall to 4th. Added that the Rangers move into a playoff spot under 3-2-1, which the star and alt text confirm.)

Before (as committed):
```
The Rangers had scored 3 goals in their last 4 games. Then they put 10 on San Jose.

Under 3-2-1, they'd sit 3rd in the Metro, one spot ahead of the Islanders.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NYR #TheFutureIsTeal #Isles
```
After the Copy Editor (what would post):
```
The Rangers put 10 on San Jose last night. Under 3-2-1, they'd climb to 3rd in the Metro, one spot ahead of the Islanders, and into a playoff spot.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NYR #TheFutureIsTeal #Isles
```

## NHL standings: `graphics/captions/2026-12-05.json [standings]`
**Verdict: FIX** (Head is empty; it is not wrong, so it does not warrant a HOLD.; "Anaheim put 7 on Seattle" is true (7-4), but Anaheim and Seattle's tie at 28 points is the hook, and the story runs over three lines and is clumsy.; "Seattle holds 3rd for now on games played" is unchecked: the graphic shows Seattle 13-12-2 (27 GP) and Anaheim 13-15-2 (30 GP), but the tiebreaker logic is not stated in the facts. Also "holds 3rd" is shaky framing and "Under 3-2-1, Anaheim would have it" is vague.; San Jose at 28 points is correct, but San Jose is shaded outside a playoff spot and not part of the story; the three-way tie adds clutter.)

Before (as committed):
```
Anaheim put 7 on Seattle, and now three Pacific teams sit on 28 points: Seattle, Anaheim and San Jose. Seattle holds 3rd for now on games played.

Under 3-2-1, Anaheim would have it.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #FlyTogether #SeaKraken #TheFutureIsTeal
```
After the Copy Editor (what would post):
```
Anaheim beat Seattle 7-4 and both sit on 28 points. Seattle holds the last Pacific spot for now. Under 3-2-1, Anaheim would take it.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #FlyTogether #SeaKraken #TheFutureIsTeal
```

## NHL standings: `graphics/captions/2026-12-06.json [standings]`
**Verdict: FIX** (Story is two sentences but the first runs long and puts two streaks in one line; the second is jargon-adjacent and unclear to a casual fan.; "Keeps them a spot ahead of the Islanders" is wrong in framing: the Rangers are behind the Islanders in the official standings (4th vs 3rd in the Metro) and move ahead only under 3-2-1. The Rangers' OT loss point is not what 'keeps' them ahead.; "3-2-1" is used without any plain explanation; a casual fan needs to know it is a what-if scoring system.; Kadri's name does not appear in the facts, alt text or graphic, so it can't be checked and must be cut.)

Before (as committed):
```
New Jersey and Colorado have both won 7 straight, Colorado on Nazem Kadri's overtime winner against the Rangers.

Under 3-2-1, the Rangers' OT point keeps them a spot ahead of the Islanders.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoAvsGo #NYR #Isles
```
After the Copy Editor (what would post):
```
New Jersey and Colorado have each won 7 straight. If regulation wins were worth 3 points, the Rangers would jump the Islanders and take a playoff spot.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoAvsGo #NYR #Isles
```

## NHL standings: `graphics/captions/2026-12-07.json [standings]`
**Verdict: FIX** (Roman Josi tying the game with 49 seconds left is not in the facts, alt text or graphic, so it can't be checked. Cut it.; "Utah drops out" is wrong or at least unclear. The graphic shows Utah and St. Louis tied at 35 points, with Utah shaded outside a spot, so the line needs to match what the table shows.; "Wild-card position" is not shown in the graphic. The graphic only shades teams outside a playoff spot.; "Under 3-2-1, the Blues would be in too" is a weak, confusing hook. St. Louis is not starred and is 5th in the Central both ways, so nothing changes under 3-2-1.; The story names Nashville but the real hook should be the OT win, which is checkable from last night's results (St. Louis 5, Nashville 4 OT).; rewrite rejected: does not end like a finished sentence: 'he Blues are 5th in the Central under 3-2-1 too.”}'; rewrite rejected: number 35 not in the caption, facts or alt text; Roman Josi and the 49-second tying goal are not in the facts, alt text or graphic, so they cannot be checked.; "Moved into" and "Utah drops out" claim a change from before that no source shows. Early-season framing should say "holds a playoff spot for now".; The earlier rewrite ended with stray characters and used 35, which is not in the caption, facts or alt text.)

Before (as committed):
```
St. Louis moved into a wild-card position for now, beating Nashville in overtime after Roman Josi tied it with 49 seconds left. Utah drops out.

Under 3-2-1, the Blues would be in too.

Today's Fine Print ⬇️
#FinePrintSports #NHL #STLBlues #Smashville #TusksUp
```
After the Copy Editor (what would post):
```
St. Louis beat Nashville 5-4 in overtime and holds a playoff spot for now. Utah sits just outside. The Blues stay in under 3-2-1 too.

Today's Fine Print ⬇️
#FinePrintSports #NHL #STLBlues #Smashville #TusksUp
```

## NHL standings: `graphics/captions/2026-12-08.json [standings]`
**Verdict: FIX** (Head is empty (none), so the story has no headline to sit under; the graphic headline is "NHL Standings vs 3-2-1", which the story doesn't introduce.; "Colorado made it 8 straight too, in a shootout" is true, but the lead is two streaks from last night's games; the graphic is a standings comparison and the story never says what 3-2-1 is, so a casual fan can't follow "Under 3-2-1".; "Rangers and Anaheim in, Montreal and Seattle out" is jargon-heavy shorthand without saying it means playoff spots, and early-season framing should be positioning ("for now"), not a hard in/out.; "won its 8th straight, 9-2 over the Rangers" repeats a score from the results and does not tie to the graphic, which shows New Jersey 2nd in the Metro under both systems; the Rangers' 9-2 loss is the thing that doesn't match their move up under 3-2-1 and is a better hook.; Story is three sentences with two split across lines; the rules allow one or two short sentences.; rewrite rejected: does not end like a finished sentence: 'pot for now. Montreal and Seattle would miss out.}'; Earlier rewrite ended with a stray brace, so it did not read as a finished sentence.; Original story had no head or score context, and the Colorado streak line is fine, but 'Rangers and Anaheim in, Montreal and Seattle out' is clipped and needs the playoff-spot-for-now framing for early season.; Streak facts check out: New Jersey 9-2 over the Rangers and 8 straight; Colorado 2-1 SO over the Islanders and 8 straight.)

Before (as committed):
```
New Jersey won its 8th straight, 9-2 over the Rangers. Colorado made it 8 straight too, in a shootout.

Under 3-2-1: Rangers and Anaheim in, Montreal and Seattle out.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR #GoAvsGo #FlyTogether #GoHabsGo #SeaKraken
```
After the Copy Editor (what would post):
```
New Jersey won its 8th straight, 9-2 over the Rangers. Under 3-2-1, the Rangers and Anaheim would hold a playoff spot for now. Montreal and Seattle would miss out.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR #GoAvsGo #FlyTogether #GoHabsGo #SeaKraken
```

## NHL tonight: `graphics/captions/2026-12-03.json [tonight]`
**Verdict: FIX** (Story repeats the graphic's content generically and ends with "Twelve games tonight, and two playoff positions could flip." That is the stat strip restated; the second line also makes the story three sentences, over the one-or-two limit.; "Ottawa leads the Atlantic" is true but undersells the hook; the graphic says either result leaves Ottawa 1st and New Jersey 2nd in the Metro, so the stakes are for positioning, not the game itself.; "They meet at 7 ET" is clumsy and choppy; the preview should say why it matters and when it starts.; The headline hook is New Jersey's five straight wins, which is checkable (streaks list), so keep it and tighten.)

Before (as committed):
```
New Jersey has won five straight. Ottawa leads the Atlantic. They meet at 7 ET.

Twelve games tonight, and two playoff positions could flip.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoSensGo
```
After the Copy Editor (what would post):
```
New Jersey has won 5 straight and visits first-place Ottawa at 7 ET. The Game of the Night is one of 12 tonight, and two playoff spots could change hands.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoSensGo
```

## NHL tonight: `graphics/captions/2026-12-04.json [tonight]`
**Verdict: FIX** (The caption says an Anaheim regulation win would "swap the two under 3-2-1", but the graphic and facts say it puts Anaheim in a playoff position and Seattle out. That is not the same as swapping places in the Pacific, and it contradicts "hold 3rd either way".; "Hold 3rd in the Pacific either way" mixes the real-standings result (Seattle holds 3rd no matter what) with the 3-2-1 what-if. A casual fan will not follow that in one read.; The caption never says why the game matters to Anaheim: it has lost 3 straight, and a loss can drop it behind San Jose. The streak and stakes are in the facts and are the stronger hook.; "10 ET" is fine, but "second game in two nights" is clunky. "Back-to-back" is plainer.)

Before (as committed):
```
Seattle plays its second game in two nights, at Anaheim at 10 ET. The Kraken hold 3rd in the Pacific either way, but an Anaheim regulation win would swap the two under 3-2-1.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether
```
After the Copy Editor (what would post):
```
Seattle is on a back-to-back at Anaheim at 10 ET, and holds 3rd in the Pacific either way. Anaheim has lost 3 straight and a loss could drop it behind San Jose.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether
```

## NHL tonight: `graphics/captions/2026-12-05.json [tonight]`
**Verdict: FIX** (Dec 27 vs Nov 27: the 6-2 rematch was Nov 27, so "eight days after" is wrong. Dec 5 is 8 days after Nov 27 only if November has 30 days: Nov 27 to Dec 5 is 8 days, so the count is right, but "eight days after" is a calculation not shown in the facts and awkward for a casual fan.; "Montreal and Utah could slip out of wild-card positions" is accurate to the graphic but Montreal has lost 6 straight, which is the stronger, checkable hook and is left out.; Story is three sentences with a bland opener; "Twelve games, starting at 1:00" restates the graphic's top line.; "7 ET" is clumsy; the graphic says 7:00 ET.; Ottawa "leads the Atlantic" is fine, but the rematch detail is better stated with the date shown in the facts (Nov 27).)

Before (as committed):
```
Twelve games, starting at 1:00. Ottawa leads the Atlantic and hosts Tampa Bay at 7 ET, eight days after winning 6-2 in Tampa.

Montreal and Utah could slip out of wild-card positions today.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #GoSensGo #GoBolts #GoHabsGo #TusksUp
```
After the Copy Editor (what would post):
```
Ottawa hosts Tampa Bay at 7:00 ET, a week after beating the Lightning 6-2 on Nov 27. Montreal has lost 6 straight and could slip out of a wild-card spot today.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #GoSensGo #GoBolts #GoHabsGo #TusksUp
```

## NHL tonight: `graphics/captions/2026-12-06.json [tonight]`
**Verdict: PASS**

Before (as committed):
```
Seattle, Anaheim and San Jose are all on 28 points, and all three play today. Seattle keeps 3rd in the Pacific for now with a win; a loss opens the door for the other two.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether #TheFutureIsTeal
```
After the Copy Editor (what would post):
```
Seattle, Anaheim and San Jose are all on 28 points, and all three play today. Seattle keeps 3rd in the Pacific for now with a win; a loss opens the door for the other two.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether #TheFutureIsTeal
```

## NHL tonight: `graphics/captions/2026-12-07.json [tonight]`
**Verdict: FIX** (Story says "A loss would give the Rangers a shot at 3rd" but it is unclear: the Islanders' loss (not Colorado's) is what opens the door, so "A loss" reads as Colorado's loss. Rewrite to be unambiguous.; Colorado staying 2nd in the Central and the Rangers' chance both depend on the Islanders losing, so a Colorado win is what matters; the sentence is a two-clause run-on that takes a second read.; Graphic and facts show a Colorado vs Islanders 59-41 win chance, a clearer, checkable hook than the stakes chain; New Jersey's 7 straight wins and the 7:00 start are confirmed by facts and can be kept.; Sentence is near 30 words, over the 25-word limit.)

Before (as committed):
```
Colorado has won 7 straight and visits the Islanders at 1 ET. A loss would give the Rangers a shot at 3rd in the Metro tonight against New Jersey, who have also won 7 straight.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles #NYR #NJDevils
```
After the Copy Editor (what would post):
```
Colorado has won 7 straight and visits the Islanders at 1 ET. If the Islanders lose, the Rangers can take 3rd in the Metro against New Jersey, also on a 7-game win streak.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles #NYR #NJDevils
```

## NHL tonight: `graphics/captions/2026-12-08.json [tonight]`
**Verdict: FIX** (Story says Colorado "goes for 9 in a row" but the facts and graphic say Colorado has won 8 straight, so a win tonight would be the 9th. It is accurate in meaning but reads as ambiguous, so it needs plain wording.; Story line is a flat description ("Pacific leader at Central leader") that restates the matchup and gives no hook or stakes. The graphic shows either result leaves both teams in first, so the stakes are about the streaks.; HEAD is empty, so the story has to carry the game time and TV without repeating a headline; the start time and network are checkable (8:00 ET, TNT).)

Before (as committed):
```
Game of the Night: Pacific leader at Central leader, 8:00 ET on TNT. Edmonton has won 4 straight, Minnesota 3.

Colorado goes for 9 in a row in St. Louis.

Tonight's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild #GoAvsGo #STLBlues
```
After the Copy Editor (what would post):
```
Edmonton has won 4 straight and Minnesota 3, with both leading their divisions. Colorado has won 8 straight and plays at St. Louis. Game of the Night is 8:00 ET on TNT.

Tonight's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild #GoAvsGo #STLBlues
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020482.json`
**Verdict: FIX** (Story repeats the score already in the headline (2-1 shootout).; Uses banned jargon: "expected-goals battle" and the 3.40 to 2.93 xG figures, which a casual fan won't follow.; No real hook. The graphic has a clear one: Sorokin stopped 35 of 36 shots, and Colorado outshot New York 36-28.; Graphic inconsistency to flag: the header table shows Colorado scoring in the 2nd period only (0-1-0-0) and New York also in the 2nd, but the 'How it swung' panel lists Kadri's goal at 2nd 1:40 and Chaffee's at 2nd 6:23 in a different order than the colors suggest (Kadri's goal is Colorado, Chaffee's New York, so it is consistent). The 'Deserve to Win' and 'Colorado had the better of it' text implies deserving, which the rules forbid in captions, so the story avoids it.; rewrite rejected: number 35 not in the caption, facts or alt text; rewrite rejected: number 36 not in the caption, facts or alt text; rewrite rejected: number 36 not in the caption, facts or alt text; rewrite rejected: number 28 not in the caption, facts or alt text; Story repeats the score already in the head.; "Expected-goals battle" is banned model jargon and a casual fan won't get it in one read.; Previous rewrite used 35, 36 and 28, which are not in the caption, facts or alt text, so they can't be checked.; No hook: it should say what is worth opening the graphic for.)

Before (as committed):
```
Game of the Night: Avalanche 2, Islanders 1 (SO)

Colorado beat New York 2-1 in a shootout and won the expected-goals battle 3.40 to 2.93.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles
```
After the Copy Editor (what would post):
```
Game of the Night: Avalanche 2, Islanders 1 (SO)

A shootout settled it. Our model gives Colorado a 57% to 43% edge over New York based on how the game played out.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020483.json`
**Verdict: FIX** (Second sentence, 'The graphic shows the shot quality behind the gap,' is vague. It never says what the quality story is, and a casual fan gets no reason to open the graphic.; The graphic's real hook is missing. Tampa Bay had a 65% win chance at the start of overtime, and our model had the chances nearly even, with Columbus slightly ahead.; 'And still lost' leans on the shot count alone and gives the model's view no weight.)

Before (as committed):
```
Blue Jackets 3, Lightning 2 (SO)

Tampa Bay had 37 shots on goal to Columbus's 21 and still lost. The graphic shows the shot quality behind the gap.

Today's Fine Print ⬇️
#FinePrintSports #NHL #CBJ #GoBolts
```
After the Copy Editor (what would post):
```
Blue Jackets 3, Lightning 2 (SO)

Tampa Bay outshot Columbus 37-21 and had a 65% win chance going into overtime. Our model still had Columbus's chances slightly ahead, 3.58 to 3.42.

Today's Fine Print ⬇️
#FinePrintSports #NHL #CBJ #GoBolts
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020484.json`
**Verdict: FAIL** (Story repeats the score (9-2) already in the head, which the rules forbid.; Uses banned model jargon: 'expected-goals battle' (xG in plain form), and 4.44 to 2.84 is unexplained to a casual fan.; No hook: it just restates the result instead of giving the one surprising thing worth opening the graphic for.; Graphic check: Devils scored 9 on 4.44 expected goals, and Korpisalo saved 23 of 30, which is the real story and is checkable from the graphic.; rewrite rejected: number 40 not in the caption, facts or alt text; rewrite rejected: number 23 not in the caption, facts or alt text; rewrite rejected: number 30 not in the caption, facts or alt text; rewrite rejected: number 1 not in the caption, facts or alt text; rewrite rejected: number 5 not in the caption, facts or alt text; Story repeats the score from the head (9-2) and uses the jargon term 'expected-goals battle', which casual fans won't follow.; The 4.44 and 2.84 figures are model numbers that only restate the score; no real hook for a casual fan.; Earlier rewrite was rejected: it used numbers not in the caption, facts or alt text (40, 23, 30, 1, 5) and wrongly mentioned Markstrom, who is not in the game.; Hook available from the checkable numbers: our model gives New Jersey a 74% chance to win, and New Jersey had a 7-1 lead in the second period.; rewrite rejected: number 7 not in the caption, facts or alt text; rewrite rejected: number 1 not in the caption, facts or alt text)

Before (as committed):
```
Devils 9, Rangers 2

New Jersey beat New York 9-2 and won the expected-goals battle 4.44 to 2.84.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR
```
After the Copy Editor (what would post):
```
Devils 9, Rangers 2

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020485.json`
**Verdict: PASS**

Before (as committed):
```
Capitals 4, Canucks 2

Vancouver had more unblocked shot attempts, 37-34, and still lost. Open the graphic to see its win chance peak at 56% and fall.

Today's Fine Print ⬇️
#FinePrintSports #NHL #ALLCAPS #Canucks
```
After the Copy Editor (what would post):
```
Capitals 4, Canucks 2

Vancouver had more unblocked shot attempts, 37-34, and still lost. Open the graphic to see its win chance peak at 56% and fall.

Today's Fine Print ⬇️
#FinePrintSports #NHL #ALLCAPS #Canucks
```
