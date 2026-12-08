# Copy Editor samples

Every caption committed this week, run through the new caption writers and the Copy Editor gate (claude-sonnet-5-5). Generated 2026-12-08 19:11 UTC by scripts/copyedit_sample.py.

| Verdict | Count |
|---|---|
| FIX | 32 |
| PASS | 5 |

## NBA standings: `graphics/nba/captions/2026-12-08.json [nba-standings]`
**Verdict: FIX** (Story says Rockets' six straight wins are the hottest run in the league; the facts show Houston is 8-2 in its last 10, tied with Minnesota and Miami, so "hottest" overstates it, though W6 is the longest streak shown.; Story just restates the leaders, which are already in the graphic and alt text, and gives no hook.; "Meanwhile" is filler and the story is wordy for one read.; Graphic uses city names (Philadelphia, San Antonio); story uses nicknames, which is fine, but the hook should come from the data: Houston is half a game behind San Antonio.)

Before (as committed):
```
NBA standings through Dec 7

Philadelphia (18-6) lead the East and San Antonio (19-5) the West, though Philadelphia's record is well ahead of its 13.2 margin figure.

#FinePrintSports #NBA #MadeForThis #SanAntonio
```
New caption writer:
```
NBA standings through Dec 7

The Spurs (19-5) top the West and the 76ers (18-6) top the East. Meanwhile, the Rockets (18-5) have won six straight, the hottest run in the league.

#FinePrintSports #NBA #MadeForThis #SanAntonio #AllFire
```
After the Copy Editor (what would post):
```
NBA standings through Dec 7

San Antonio leads the West at 19-5, but Houston is only half a game back at 18-5 with six straight wins. Philadelphia tops the East at 18-6.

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

The Spurs (19-5) have the best record in the West, and they play on the road at the Grizzlies (16-8) at 9:30 ET tonight.

#FinePrintSports #NBA #SanAntonio #GrindCity
```
After the Copy Editor (what would post):
```
NBA tonight: 2 games, Tuesday Dec 8

The Spurs (19-5) have the best record in the West, and they play on the road at the Grizzlies (16-8) at 9:30 ET tonight.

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
**Verdict: FIX** (Story claims Scottie Barnes had 7 assists. Neither the facts, the alt text nor the graphic gives an assist total, so the number is unverifiable.; Story gives Toronto's 41% win chance but leaves out the comeback, so it doesn't say why to open the graphic.; Story restates the deck almost word for word instead of giving a fresh hook, such as the closing run.)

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

Toronto's win chance dropped to 41% late in the third, down 3. Then the Raptors closed on a 7-0 run with Charlotte scoreless. Scottie Barnes scored 54.

The Fine Print ⬇️

#FinePrintSports #NBA #WeTheNorth #HiveMentality
```

## NBA recap: `graphics/nba/2026-12-07/401937105.json`
**Verdict: FIX** (Story repeats the score (118-91) already in the head, which breaks the no-repeat rule.; The story says 'Brooklyn's win chance was 37%' but the graphic shows this was the Nets' low point; as written it reads like a stray stat with no hook and no explanation of why it matters.; The hook is buried: the surprising fact is that only 1 in 337 winners... actually 207 of 337 winners got this low, and the Nets still won by 27 after two 13-0 runs.)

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

Brooklyn trailed with a 37% win chance early in the first quarter. Then two 13-0 runs, one in the second and one in the third, turned it into a blowout.

The Fine Print ⬇️

#FinePrintSports #NBA #NetsWorld #SeeRed
```

## NBA recap: `graphics/nba/2026-12-07/401937106.json`
**Verdict: FIX** ("Then Stephen Curry scored 47 points" implies all 47 came after the 4:25 mark. Curry's 47 was for the whole game, so the sentence is misleading.; The "Then" setup reads as a twist and needs a second read.; The story leaves out the comeback detail that makes the graphic worth opening: Bassey's layup and Williamson's missed 27-footer.; rewrite rejected: number 7 not in the caption, facts or alt text; "Then Stephen Curry scored 47 points" implies all 47 came after the 13% moment. The 47 was his full-game total.; The story leaves out the game-deciding play, Bassey's layup with 30 seconds left, which is the real reason to open the graphic.; The earlier rewrite used "down 7", which is not in the caption, facts or alt text. This version uses the 114-107 score from the facts instead.)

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

Golden State trailed 114-107 with 4:25 left and had a 13% chance. Stephen Curry scored 47, and Charles Bassey's layup with 30 seconds left put them ahead.

The Fine Print ⬇️

#FinePrintSports #NBA #DubNation #Pelicans
```

## NFL standings: `graphics/nfl/weekly/nfl_standings_2026-12-08.json`
**Verdict: FIX** ("at just a 20% chance" is a clumsy, confusing 'favorite but low' twist that needs a second read and sounds like a quip.; "Hold the top seeds for now" is vague; it is clearer to say who is the No. 1 seed in each conference.; The story doesn't give a hook a casual fan would open the graphic for, such as the Bills' chance compared with the 49ers'.)

Before (as committed):
```
NFL standings through Week 13

After 10,000 sims through Week 13, the 11-1 49ers lead the field at 20.4% to win it all, with the 10-2 Bills at 16.2% and the Jaguars at 11.5%.

#FinePrintSports #NFL #FTTB #BillsMafia
```
New caption writer:
```
NFL standings through Week 13

The 49ers (11-1) and Bills (10-2) hold the top seeds for now. Our model makes San Francisco the Super Bowl favorite, at just a 20% chance.

#FinePrintSports #NFL #FTTB #BillsMafia
```
After the Copy Editor (what would post):
```
NFL standings through Week 13

The 49ers (11-1) and Bills (10-2) own the No. 1 seeds for now. Our model gives San Francisco a 20% shot at the title, with Buffalo next at 16%.

#FinePrintSports #NFL #FTTB #BillsMafia
```

## NFL recap: `graphics/nfl/2026-12-03/2026_13_KC_LA.json`
**Verdict: PASS**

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

Patrick Mahomes threw two picks and no touchdowns, and Kansas City still ended the Rams' five-game win streak. The fourth-and-2 stop that sealed it is in the fine print.

Today's Fine Print ⬇️

#FinePrintSports #NFL #ChiefsKingdom #RamsHouse
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_BUF_NE.json`
**Verdict: FIX** (First sentence repeats the graphic's deck almost word for word and restates the result, which the head already gives.; 'wasn't the 52-yard run. It was...' is a twist that takes a second read.; 'The play that won it' is a shaky claim. The graphic shows the 4th-and-goal stop as the biggest swing (41%), and the 13-yard catch was a smaller one (+24).; 'off the goal line' is ambiguous. The graphic says the catch came off New England's own goal line, but a fan could read it as a play at Buffalo's goal line.)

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

Buffalo was stopped twice at the 1-yard line late. Then a 13-yard DeVito pass to Hollins got New England out of its own end.

Today's Fine Print ⬇️

#FinePrintSports #NFL #ForeverNE #BillsMafia
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_CAR_MIN.json`
**Verdict: FIX** (Opening is a stat fragment with a colon, not a sentence a fan would say.; "The win-probability chart shows how early..." talks about the graphic instead of telling the story, and the sentence runs long and clumsy.; Story mostly restates the deck. Rewritten as two short plain sentences using only numbers from the facts and graphic.)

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

Justin Jefferson caught 13 passes for 219 yards. Minnesota led 20–0 at the half and ended Carolina's three-game winning streak.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Skol #KeepPounding
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_CIN_CLE.json`
**Verdict: FIX** ("Cincinnati still scored one touchdown" is clumsy and illogical. "Still" implies a contrast with Chase's big day that isn't there, and the one touchdown is a weak point on its own.; "Here's where it turned." is a filler teaser and doesn't say what the graphic shows.; The story misses the real hook in the graphic: Cleveland was a 7-point underdog with a 25% pregame win chance and still won by 17.; The Chase line repeats the deck word for word instead of giving a fresh angle.; rewrite rejected: number 25 not in the caption, facts or alt text; Story mostly repeats the deck/alt text and ends with a vague teaser ('Here's where it turned') that gives a casual fan no hook.; Earlier rewrite used 25, which is not in the caption, facts or alt text, so it was rejected.; Strongest hook is the underdog angle: the kicker says a 7-point underdog won by 17. Only numbers from the caption, facts or alt text may be used.)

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

Cleveland was a 7-point underdog and won by 17. It sacked Joe Burrow five times and held Cincinnati to one touchdown.

Today's Fine Print ⬇️

#FinePrintSports #NFL #DawgPound #RuleTheJungle
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_DET_ATL.json`
**Verdict: FIX** (Story uses the banned jargon "expected points" (twice) to describe Goff's and Dalton's EPA numbers.; "That gap, two picks and a fourth-down stop decided it" is clumsy and reads as a claim about why the game was won; it is not a plain one-read sentence.; The sentence runs long and mixes several points, and "decided it" is an unsupported causal claim.; The 5 straight losses is correct, but it repeats the deck, so the hook should be the one surprising thing: Detroit held Atlanta to 12 with two picks and a fourth-down stop.; rewrite rejected: number 3 not in the caption, facts or alt text; rewrite rejected: number 9 not in the caption, facts or alt text; Original story uses "expected points", which is banned model jargon.; Original story runs long and strings several points together, so it isn't a one-read story.; Previous rewrite used 3 and 9 as the Falcons' record, but those numbers are not in the caption, facts or alt text, so the code rejected it. The new story avoids them.; Score and headline are correct against the graphic (Lions 20, Falcons 12), so no HEAD problem.)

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
**Verdict: FIX** (Story says Houston intercepted Mason Rudolph, but Rudolph plays for Pittsburgh, so the story as written is confusing. The deck says Houston intercepted him at its own 1, meaning the pick came in the end zone area, not that Houston was pinned. 'Then never got out' is vague.; Story repeats the headline and kicker idea ('never got out') and 'Pittsburgh kicked the winner with 3 seconds left' restates the result instead of giving a new hook.; 'Here's how field position decided it' is filler and promotes a vague claim; the graphic's verdict lists Houston ahead on offense and defense, with a 44% to 56% deserve-to-win meter favoring Houston, so 'field position decided it' needs careful wording.; The best hook is the upset: Pittsburgh had a 40% pregame chance and this is the 41st biggest upset of 2026, plus the 3-second finish.; rewrite rejected: number 40 not in the caption, facts or alt text; Original story says Houston intercepted Rudolph 'at its own 1', which reads as if Houston was pinned. Houston made the interception, and the graphic's kicker says Houston was pinned at the 1, so the sentence is confusing and likely backwards.; Original story's 'never got out' and 'how field position decided it' repeat the headline and kicker and say little the casual fan can use.; Earlier rewrite used 40%, which is not in the caption, facts or alt text, so it is not allowed.; Earlier rewrite said Houston picked off Rudolph, which is the same confusing mix-up of who was pinned.)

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

Houston pinned Pittsburgh at its own 1 late, then went three-and-out. Rudolph's 3rd-and-7 throw to Pittman let the Steelers kneel and kick the winner with 3 seconds left.

Today's Fine Print ⬇️

#FinePrintSports #NFL #HereWeGo #HTownMade
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_JAX_CHI.json`
**Verdict: FIX** (Story repeats the score and headline framing ("Chicago scored the next 27" restates the 27 in the head and the kicker).; "46 seconds left" is fine against the graphic (0:46), but "Two plays 12 seconds apart flipped it" is vague and the graphic's own text says two swings in 12 seconds, so it needs to say what the plays were.; "took the ball away four times" is correct (3 INTs and a kickoff fumble), but it's unclear to a casual fan which plays flipped the game; a clearer hook is the Odunze touchdown plus the fumble 12 seconds apart.; Story does not mention the one thing worth opening the graphic for (the win chance falling to 34% before the comeback).; rewrite rejected: number 34 not in the caption, facts or alt text; Story repeats the 9-0 halftime lead and the 27 points from the graphic's own framing, and 'Two plays 12 seconds apart flipped it' is vague and doesn't say what the two plays were.; Graphic says 'under a minute' / 0:46 left in the half; the caption's 46 seconds is fine, but the two-sentence setup is padded and the hook is weak.; Previous rewrite used 34%, which is not in the caption, facts or alt text, so it cannot be used.; Facts say Chicago's defense took the ball away three more times after the kickoff fumble (four total); 'took the ball away four times' is correct but should make clear it includes the fumbled kickoff.)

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

Jacksonville led 9-0 with under a minute left in the half. Odunze caught a 49-yard touchdown, the Jaguars fumbled the kickoff, and Chicago never looked back. The Bears have won seven straight.

Today's Fine Print ⬇️

#FinePrintSports #NFL #DaBears #DUUUVAL
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_LAC_TB.json`
**Verdict: FIX** (Story repeats the deck almost word for word (Dicker's four field goals, Herbert's two first-half picks, Mayfield's two scores) instead of giving a fresh hook.; "Herbert picks" is slang and the second sentence is clumsy: it reads as if the picks and Mayfield's scores caused the Chargers' record.; Doesn't use the one thing in the graphic worth opening it for, such as the Buccaneers' 76% deserve-to-win number or the Anzalone interception that swung win chance, and doesn't mention the snapped losing streak.; Story states the Chargers' record as a consequence rather than a plain fact; the graphic shows TB 4-8 and LAC 1-11, so the record is fine but should be framed plainly.; Does not use the plain-language hook the rules call for. The 76% win chance is a 'deserve-to-win' number and can't be framed as deserving, so use the swing play instead.; rewrite rejected: number 67 not in the caption, facts or alt text; rewrite rejected: number 75 not in the caption, facts or alt text; Story repeats the score line and the facts deck almost word for word (four Dicker field goals, two Herbert picks, Mayfield's two scores).; Story is two clumsy sentences that don't give one clear hook; the 'drop the Chargers to 1-11' phrasing is awkward.; Previous rewrite used 67% and 75%, which are not in the caption, facts or alt text, so those numbers cannot be used.; Graphic shows Tampa Bay at 4-8 and the Chargers at 1-11 (record for LAC matches the facts).)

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

Tampa Bay snapped a three-game losing streak. The Chargers never reached the end zone and fall to 1-11.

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
**Verdict: FIX** (Story says 6% win chance, but the kicker and the graphic's 'Cardinals' low point' say 5%. The 6% is the pre-touchdown figure on the play list, so the story contradicts the headline of the graphic.; The comeback runs on three plays (the touchdown, the field goal and the interceptions), but the story mentions only the touchdown and the interceptions. It also says 'won by one', which repeats the score.; 'The whole comeback, play by play.' is a filler sign-off and the graphic does not present it as play by play; it shows the five key plays.; Two late interceptions is accurate (Wilson intercepted Milton twice, the second with 47 seconds left), but the first came with 2:44 left, so 'late' is fine; no change needed there.; The foot hashtags BirdCityFootball and FlyEaglesFly are not checkable against the facts; flagging for the official tag list check, not changed because only the story can be edited.; rewrite rejected: over length: 293 > 280; rewrite rejected: over 280 characters; Original story says 6% win chance, but the graphic's headline and rarity meter say Arizona's low point was 5% (6% was only the pre-touchdown figure in the comeback panel). Use 5%.; Original story repeats the final margin ('won by one'), which duplicates the score in the head.; 'The whole comeback, play by play' is a filler hook and overstates; the graphic shows five key plays.; Previous rewrite was over the 280-character limit (293). The story must be at most 200 characters.)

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

Arizona had a 5% win chance in the fourth quarter. A 91-yard touchdown and two Mack Wilson interceptions turned it around. The graphic shows the five plays that did it.

Today's Fine Print ⬇️

#FinePrintSports #NFL #BirdCityFootball #FlyEaglesFly
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_SF_NYG.json`
**Verdict: FIX** (The second sentence combines two points (Purdy's touchdowns and the 49ers' record) with a comma and 'and', which breaks the one-point-per-sentence rule and reads clumsily.; 'Late in the first half' is vague, but it is acceptable because the 16-13 lead is the hook and the facts support it.)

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

The Giants led 16–13 late in the first half. Brock Purdy threw four touchdowns, three from 4 yards or closer. The 49ers are now 11–1.

Today's Fine Print ⬇️

#FinePrintSports #NFL #FTTB #TogetherBlue
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_WAS_TEN.json`
**Verdict: FIX** (The story says the strip-sack ended the five-game skid. The win ended it. The strip-sack set up the clinching score.; 'Every swing is in the chart' is filler and gives no hook. The graphic's surprising fact is the 35% pregame chance, a 2-10 team beating the spread by 10.5.; The 83-yard figure is correct, but the sentence just restates the deck. It needs the upset framing.; rewrite rejected: number 10 not in the caption, facts or alt text; rewrite rejected: number 35 not in the caption, facts or alt text; Story says the first-snap touchdown was 83 yards, but this is repeated from the facts; the graphic's Q4 timeline shows the strip-sack happening around midfield in the fourth quarter, so "late strip-sack" is fine, but the story says the strip-sack "ended a five-game skid" when the skid ended with the win, not the sack.; "Every swing is in the chart" is filler and does not give a hook.; Earlier rewrite used numbers (10, 35) not found in the caption, facts or alt text; this version uses only numbers from the facts and alt text.; Sentence structure is clipped and repeats the score-level information; better to lead with the surprising fact: the five-game losing streak snapped by a team that scored on the first snap.)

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

Tennessee had lost five straight. Then Cam Ward hit Carnell Tate for an 83-yard touchdown on the first snap, and a late strip-sack set up the clincher.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Titans #RaiseHail
```

## NFL recap: `graphics/nfl/2026-12-07/2026_13_DAL_SEA.json`
**Verdict: FIX** (Unverifiable claim: the data gives only two TD lengths (Barner 1 yard, Charbonnet 2 yards). The lengths of the other two touchdowns are not given, so 'all four were runs of 1 or 2 yards' cannot be confirmed.; The story repeats the deck, which already says Seattle took the lead with 9 seconds left in the first quarter.; It does not use the real hook of the graphic, which is the running backs' 198 yards to 50 and Charbonnet's 111 yards.)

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

Seattle's running backs gained 198 yards to Dallas's 50. Charbonnet ran for 111 yards and two touchdowns.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Seahawks #DallasCowboys
```

## NHL standings: `graphics/captions/2026-12-03.json [standings]`
**Verdict: FIX** (Story cites a game detail (Utah 49 seconds from slipping out, Vincent Trocheck tying it, Utah winning in a shootout, Winnipeg staying outside) that appears nowhere in the facts, alt text or graphic. It cannot be checked, so it cannot go out.; Trocheck plays for the Rangers, not Utah, so the named player does not fit the claim. This looks invented.; Story leaves out Anaheim and Seattle. Four teams flip under 3-2-1, and the story names only two.; Telegraphic 'Rangers in, Islanders out' is unclear to a casual fan, and 'wild-card spot' is not supported by the graphic.; The graphic is about what-if 3-2-1 scoring, so the hook should be the four teams that flip a playoff spot, using only numbers in the graphic.)

Before (as committed):
```
Utah was 49 seconds from slipping out of a wild-card spot. Vincent Trocheck tied it, Utah won in a shootout, and Winnipeg stays on the outside.

Under 3-2-1: Rangers in, Islanders out.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #TusksUp #GoJetsGo #NYR #Isles
```
After the Copy Editor (what would post):
```
Four teams would change playoff status if regulation wins were worth 3 points. The Rangers and Anaheim move in. The Islanders and Seattle drop out.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #TusksUp #GoJetsGo #NYR #Isles
```

## NHL standings: `graphics/captions/2026-12-04.json [standings]`
**Verdict: FIX** (Story claims the Rangers scored 3 goals in 4 games and then put 10 on San Jose. Neither figure is in the facts (empty), the alt text or the graphic, so it cannot be checked. It must not go out.; Facts file is empty, so no game-level data exists to back any recap claim. The graphic is a standings table, not a recap.; 'One spot ahead of the Islanders' is correct on the graphic (Rangers 3rd, Islanders 4th under 3-2-1), but 'sit 3rd in the Metro' is clunky and repeats the graphic. The real hook is that they flip into a playoff spot.; Foot has an emoji and a hashtag line; the Rangers and Islanders tags (#TheFutureIsTeal, #Isles) are off. #TheFutureIsTeal is a San Jose tag, not an NYR one. The foot is added by code, so flag it for the poster to check against official team tags.; Story line is over the one-simple-story rule: two unrelated claims, one unverifiable.)

Before (as committed):
```
The Rangers had scored 3 goals in their last 4 games. Then they put 10 on San Jose.

Under 3-2-1, they'd sit 3rd in the Metro, one spot ahead of the Islanders.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NYR #TheFutureIsTeal #Isles
```
After the Copy Editor (what would post):
```
The NY Rangers are outside a playoff spot today. Under 3-2-1 they move up to 3rd in the Metro and into a spot, with the Islanders dropping to 4th.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NYR #TheFutureIsTeal #Isles
```

## NHL standings: `graphics/captions/2026-12-05.json [standings]`
**Verdict: FIX** ("Anaheim put 7 on Seattle" is not in the facts, the alt text or the graphic. It is an unverifiable score, so it cannot stay.; "on games played" is an unexplained tiebreak claim that nothing in the graphic supports, and it needs a second read.; The story runs to three sentences. The rules allow one or two.)

Before (as committed):
```
Anaheim put 7 on Seattle, and now three Pacific teams sit on 28 points: Seattle, Anaheim and San Jose. Seattle holds 3rd for now on games played.

Under 3-2-1, Anaheim would have it.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #FlyTogether #SeaKraken #TheFutureIsTeal
```
After the Copy Editor (what would post):
```
Seattle, Anaheim and San Jose all sit on 28 points. Seattle holds 3rd in the Pacific for now. Under 3-2-1, Anaheim would take that spot.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #FlyTogether #SeaKraken #TheFutureIsTeal
```

## NHL standings: `graphics/captions/2026-12-06.json [standings]`
**Verdict: FIX** (Facts file is empty, so the 7-straight win streaks for New Jersey and Colorado cannot be verified; the graphic shows no streaks.; Nazem Kadri, his overtime winner and the Rangers opponent appear nowhere in the data or graphic; unverifiable claim.; Rangers' 'OT point' is unsupported; the graphic shows the Rangers at 15-12-2 with 0-2 in OT, so the claim is not checkable.; Story is two sentences and uses '3-2-1' without explanation, which a casual fan may not get in one read.; Story must be built only from numbers in the caption, facts or alt text; streaks and the OT winner are invented from outside the sources.)

Before (as committed):
```
New Jersey and Colorado have both won 7 straight, Colorado on Nazem Kadri's overtime winner against the Rangers.

Under 3-2-1, the Rangers' OT point keeps them a spot ahead of the Islanders.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoAvsGo #NYR #Isles
```
After the Copy Editor (what would post):
```
Minnesota and Carolina lead the league at 48 and 47 points. Under 3-2-1, the Rangers move into a playoff spot and the Islanders drop out.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoAvsGo #NYR #Isles
```

## NHL standings: `graphics/captions/2026-12-07.json [standings]`
**Verdict: FIX** (Story cites a game detail (St. Louis beat Nashville in overtime, Roman Josi tied it with 49 seconds left) that is not in the facts, the alt text or the graphic. It can't be verified, and the invented names/details break the 'every number must come from the facts' rule.; Claims St. Louis moved into a wild-card spot and Utah dropped out. The graphic shows no movement, only the current table, so this can't be checked. St. Louis is in a playoff spot (not shaded) and Utah is shaded, but no change is shown.; Final line says the Blues would be in under 3-2-1. That is true (5th in Central both ways) but it is not a flip, and the star list doesn't include St. Louis, so the line is a non-story.; Story is three sentences of mixed content and doesn't tell the real hook of the graphic: the four teams whose playoff status flips under 3-2-1.; Foot hashtags are team-specific (STL, Nashville) and don't fit a league-wide standings graphic; this is outside the story scope, so flagging it only.; rewrite rejected: number 67 not in the caption, facts or alt text; Story claims St. Louis beat Nashville in overtime and that Roman Josi tied it with 49 seconds left. None of this is in the facts, the graphic or the alt text, so it can't be checked.; Says St. Louis moved into a wild-card position and Utah drops out. The graphic shows St. Louis 5th and Utah 6th in the Central, both with 35 points, but nothing shows the move or who moved. Utah shaded as outside a spot is the only support.; Claim that the Blues would be in under 3-2-1 is wrong. St. Louis is not starred and holds the same rank (5) under 3-2-1, so their status does not change.; Hashtags and a Nashville tag in the foot do not match a story about one game that cannot be verified. The story also has a line break and mixes a game recap into a standings graphic.; The earlier rewrite used 67, which is not in the caption, facts or alt text, so it was rejected. The new story uses only numbers from the alt text: four teams, the NY Rangers, Anaheim, NY Islanders and Seattle.)

Before (as committed):
```
St. Louis moved into a wild-card position for now, beating Nashville in overtime after Roman Josi tied it with 49 seconds left. Utah drops out.

Under 3-2-1, the Blues would be in too.

Today's Fine Print ⬇️
#FinePrintSports #NHL #STLBlues #Smashville #TusksUp
```
After the Copy Editor (what would post):
```
Four teams change playoff status under 3-2-1. The NY Rangers and Anaheim get in. The NY Islanders and Seattle fall out. Open the graphic to see the full tables.

Today's Fine Print ⬇️
#FinePrintSports #NHL #STLBlues #Smashville #TusksUp
```

## NHL standings: `graphics/captions/2026-12-08.json [standings]`
**Verdict: FIX** (Story claims New Jersey won its 8th straight, 9-2 over the Rangers, and Colorado made it 8 straight in a shootout. None of this is in the facts, alt text or graphic (the graphic has no streaks or game scores), so it can't be verified and may be invented.; The graphic is a 3-2-1 what-if standings table, but the story leads with game results that aren't in it. The story should point to what the graphic shows.; Under 3-2-1 the caption's 'in/out' framing is early-season positioning. It should say 'for now' language and make clear it is a what-if.; Story does not explain what 3-2-1 means, so a casual fan won't get it in one read.; Story has no head to check against. HEAD is (none), which is a gap, but the story rewrite is what's fixable here.)

Before (as committed):
```
New Jersey won its 8th straight, 9-2 over the Rangers. Colorado made it 8 straight too, in a shootout.

Under 3-2-1: Rangers and Anaheim in, Montreal and Seattle out.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR #GoAvsGo #FlyTogether #GoHabsGo #SeaKraken
```
After the Copy Editor (what would post):
```
Four teams would swap playoff spots if regulation wins were worth 3 points. The Rangers and Anaheim move in. Montreal and Seattle move out.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR #GoAvsGo #FlyTogether #GoHabsGo #SeaKraken
```

## NHL tonight: `graphics/captions/2026-12-03.json [tonight]`
**Verdict: FIX** (Story line is two sentences plus a third; it should be one or two short sentences, at most 200 characters.; "Ottawa leads the Atlantic" is correct (1st, 39 pts), but it omits that New Jersey is 2nd in the Metro, so the matchup stakes are unclear.; "Twelve games tonight, and two playoff positions could flip" is stale framing for early season; the graphic says two playoff spots can change hands, which is positioning, not a verdict, and it reads as a second pitch that dilutes the hook.; Opening hook is bland; the graphic's real hook is that either result leaves both teams where they are, so the game decides nothing in the standings but pairs two top teams.)

Before (as committed):
```
New Jersey has won five straight. Ottawa leads the Atlantic. They meet at 7 ET.

Twelve games tonight, and two playoff positions could flip.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoSensGo
```
After the Copy Editor (what would post):
```
New Jersey has won five straight and meets Ottawa, first in the Atlantic. Either result keeps both teams in their spots. Puck drops at 7 ET.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoSensGo
```

## NHL tonight: `graphics/captions/2026-12-04.json [tonight]`
**Verdict: FIX** (Story says an Anaheim regulation win would 'swap the two', but the graphic says Seattle holds 3rd in the Pacific no matter what. The star note says only that Anaheim would be in a playoff position under 3-2-1 and Seattle out. That is a hypothetical tiebreak, not a swap in the standings.; 'Under 3-2-1' is unexplained jargon for a casual fan and reads like a model term.; Story gives no hook or win chance. Anaheim is the 64% favorite at home, which the graphic shows.; 'Kraken' and 'second game in two nights' are fine, but the sentence stacks two ideas. Seattle beat Dallas 4-3 last night, which is a stronger, checkable hook.; rewrite rejected: number 64 not in the caption, facts or alt text; "An Anaheim regulation win would swap the two" is wrong. The graphic shows Seattle holds 3rd in the Pacific no matter what, and Anaheim stays behind it.; "3-2-1" is an unexplained tiebreak term a casual fan won't understand.; The earlier rewrite used 64, which is not in the caption, facts or alt text, so the code checks rejected it. The new story uses only numbers from the caption.)

Before (as committed):
```
Seattle plays its second game in two nights, at Anaheim at 10 ET. The Kraken hold 3rd in the Pacific either way, but an Anaheim regulation win would swap the two under 3-2-1.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether
```
After the Copy Editor (what would post):
```
Seattle plays the second night of a back-to-back and holds 3rd in the Pacific no matter what. Anaheim is the one with something to lose at home, at 10 ET.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether
```

## NHL tonight: `graphics/captions/2026-12-05.json [tonight]`
**Verdict: FIX** (Story runs three sentences; the rule is one or two.; "Eight days after" is a computed figure that isn't in the facts. The graphic gives the date, Nov 27, so use that.; "Twelve games, starting at 1:00" restates the graphic's header and is not the hook.; "Slip out of wild-card positions" reads like losing a spot. Early-season standings are positioning, so say the spots could change hands.; rewrite rejected: number 27 not in the caption, facts or alt text; Original story says 'eight days after winning 6-2'. The graphic gives Nov 27 for the rematch, and Nov 27 to Dec 5 is eight days, but the day count is not on the graphic and 'eight days' reads as a stat the facts don't state.; Previous rewrite used 'Nov 27', and the code rejected it because the number 27 is not in the caption, facts or alt text. The story can only use numbers from those sources.; Original story leans on the opening count and start time rather than one clear hook. The Ottawa rematch is the strongest hook, but it must avoid dates not in the caption or alt text.; 'Could slip out of wild-card positions' is vague. The graphic says wild-card positions could change hands, which is early-season positioning, so the wording should stay soft.; Story should not repeat the 12 games from the graphic header more than needed.)

Before (as committed):
```
Twelve games, starting at 1:00. Ottawa leads the Atlantic and hosts Tampa Bay at 7 ET, eight days after winning 6-2 in Tampa.

Montreal and Utah could slip out of wild-card positions today.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #GoSensGo #GoBolts #GoHabsGo #TusksUp
```
After the Copy Editor (what would post):
```
Ottawa leads the Atlantic and hosts Tampa Bay at 7 ET, after a 6-2 win in Tampa last time. Montreal and Utah hold wild-card spots that could change hands today.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #GoSensGo #GoBolts #GoHabsGo #TusksUp
```

## NHL tonight: `graphics/captions/2026-12-06.json [tonight]`
**Verdict: FIX** (The first sentence repeats the graphic's headline (three teams, 28 points each) instead of adding a new hook.; The second sentence uses a semicolon and the idiom 'opens the door', and its 'for now' is vague. A win guarantees Seattle 3rd, per the graphic.; The story never names the game that decides it (Buffalo at Seattle, 8:00 ET), so a casual fan can't tell what to watch.)

Before (as committed):
```
Seattle, Anaheim and San Jose are all on 28 points, and all three play today. Seattle keeps 3rd in the Pacific for now with a win; a loss opens the door for the other two.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether #TheFutureIsTeal
```
After the Copy Editor (what would post):
```
Seattle keeps 3rd in the Pacific with a win over Buffalo. If it loses, Anaheim or San Jose can pass it, and both of them play today too.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether #TheFutureIsTeal
```

## NHL tonight: `graphics/captions/2026-12-07.json [tonight]`
**Verdict: FIX** ("A loss" is ambiguous and reads as a Colorado loss. The graphic says the Rangers pass the Islanders only if the Islanders lose and the Rangers win, so the Rangers need both results.; "Shot at 3rd" is vague. The graphic says the Rangers move past the Islanders into 3rd in the Metro.; The story is one long sentence with a tangled reference ("against New Jersey, who have also won 7 straight"). It is hard to read in one pass.)

Before (as committed):
```
Colorado has won 7 straight and visits the Islanders at 1 ET. A loss would give the Rangers a shot at 3rd in the Metro tonight against New Jersey, who have also won 7 straight.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles #NYR #NJDevils
```
After the Copy Editor (what would post):
```
Colorado and New Jersey both bring 7-game win streaks to New York today. If the Islanders lose at 1:00, a Rangers win moves them to 3rd in the Metro.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles #NYR #NJDevils
```

## NHL tonight: `graphics/captions/2026-12-08.json [tonight]`
**Verdict: FIX** (Story says Colorado goes for 9 in a row, but the graphic says 8 straight wins for Colorado. Going for a 9th is arithmetically fine, but 'goes for 9 in a row' is clumsy and a casual fan may read it as 9 already won; say it plainly using the graphic's number.; Story opens with a label ('Game of the Night: Pacific leader at Central leader') that reads like a data line, not a hook, and repeats what the graphic already shows.; 'Minnesota 3' is a clipped fragment that needs a second read.; Alt text says Game of the Night is Edmonton at Minnesota, and the graphic confirms 8:00 ET on TNT, so the head matches; no HEAD was supplied but code adds it back.)

Before (as committed):
```
Game of the Night: Pacific leader at Central leader, 8:00 ET on TNT. Edmonton has won 4 straight, Minnesota 3.

Colorado goes for 9 in a row in St. Louis.

Tonight's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild #GoAvsGo #STLBlues
```
After the Copy Editor (what would post):
```
Colorado has won 8 straight and visits St. Louis tonight. The Game of the Night puts first-place Edmonton at first-place Minnesota, 8:00 ET on TNT.

Tonight's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild #GoAvsGo #STLBlues
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020482.json`
**Verdict: FIX** (Story repeats the score and headline (2-1, shootout) instead of adding a new hook.; Uses the banned jargon "expected-goals" and cites xG figures (3.40 to 2.93) as the main point, which a casual fan won't follow in one read.; No clear reason to open the graphic; the Deserve to Win result (Colorado 57.1%) is the real hook.)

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

Colorado needed a shootout to get past the Islanders. Replaying every shot, our model has the Avalanche winning 57% of the time.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020483.json`
**Verdict: FIX** (Second sentence, 'The graphic shows the shot quality behind the gap,' is filler. It gives a casual fan no reason to open the graphic.; 'Still lost' leans toward implying Tampa Bay deserved better, which breaks the neutral recap voice.; The 37-21 shot count is the graphic's own headline stat, so the story line should add the 65% overtime win chance, which makes the hook more surprising.)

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

Tampa Bay outshot Columbus 37-21 and had a 65% win chance when overtime began. Columbus won it in the shootout.

Today's Fine Print ⬇️
#FinePrintSports #NHL #CBJ #GoBolts
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020484.json`
**Verdict: FIX** (Story repeats the score (9-2) already in the head, which the rules forbid.; Story uses banned jargon: "expected-goals battle" and the 4.44 to 2.84 figures are model terms a casual fan won't get in one read.; No hook: it doesn't say what is worth opening the graphic for. The graphic shows New Jersey scored nine on 40 shots to 23, with Korpisalo giving up 3.3 more goals than expected.; The facts file is empty, so every number must come from the caption or graphic. The 40-23 shots and 23 saves on 30 shots appear in the graphic and are safe.; rewrite rejected: number 40 not in the caption, facts or alt text; rewrite rejected: number 23 not in the caption, facts or alt text; Story repeats the 9-2 score already in the head.; Uses model jargon ("expected-goals battle") that a casual fan won't get in one read.; No hook: it doesn't say what is worth opening the graphic for.; The earlier rewrite used 40 and 23, which are not in the caption, facts or alt text, so they can't be used.)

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

Our model gives New Jersey a 74% win chance based on the shots alone. Nine goals was far more than those chances called for.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020485.json`
**Verdict: FIX** (Uses the banned phrase "unblocked shot attempts" in the story line.; "Open the graphic to see..." is filler, and "peak at 56% and fall" is vague. Vancouver's 56% peak came 19:18 left in the first, which the story should say.; The story needs a hook explaining why Vancouver lost despite the 37-34 edge: Washington's shots were better.)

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

Vancouver led 37-34 in shots that weren't blocked, but Washington's were better. Vancouver's win chance peaked at 56% early in the first period.

Today's Fine Print ⬇️
#FinePrintSports #NHL #ALLCAPS #Canucks
```
