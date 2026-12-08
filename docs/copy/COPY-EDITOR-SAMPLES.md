# Copy Editor samples

Every caption committed this week, run through the new caption writers and the Copy Editor gate (claude-sonnet-5-5). Generated 2026-12-08 19:22 UTC by scripts/copyedit_sample.py.

| Verdict | Count |
|---|---|
| FIX | 30 |
| PASS | 7 |

## NBA standings: `graphics/nba/captions/2026-12-08.json [nba-standings]`
**Verdict: FIX** (The story restates the standings (leaders and records) already shown in the graphic and head, instead of giving a fresh hook.; "Hottest team right now" is a loose claim. Houston's 6-game win streak and 8-2 last 10 are checkable, but Minnesota and Miami are also 8-2 in their last 10, so "hottest" is not clearly true. Better to state the streak plainly.; Houston is 18-5 and half a game behind San Antonio, so the real story is the tight race at the top of the West, which the caption skips.)

Before (as committed):
```
NBA standings through Dec 7

Philadelphia (18-6) lead the East and San Antonio (19-5) the West, though Philadelphia's record is well ahead of its 13.2 margin figure.

#FinePrintSports #NBA #MadeForThis #SanAntonio
```
New caption writer:
```
NBA standings through Dec 7

The Spurs (19-5) top the West, and the 76ers (18-6) lead the East. The Rockets (18-5) are the hottest team right now, riding a six-game win streak.

#FinePrintSports #NBA #MadeForThis #SanAntonio #AllFire
```
After the Copy Editor (what would post):
```
NBA standings through Dec 7

Houston has won six straight and sits half a game behind San Antonio in the West. The Rockets are 18-5, and the Spurs are 19-5.

#FinePrintSports #NBA #MadeForThis #SanAntonio #AllFire
```

## NBA tonight: `graphics/nba/captions/2026-12-08.json [nba-tonight]`
**Verdict: FIX** (Graphic shows Memphis at 16-8 and 5th in the West, but the story says the Grizzlies are 16-8 as if that were a weak record, and the 'they visit' framing buries the hook. Memphis is a top-5 team by net rating, which is what makes this the game to watch.; 'This one is worth your attention' is filler and gives no reason to open the graphic.; The story never says why it matters, such as the 57% model chance for San Antonio, which is on the graphic and a fine plain-words number.; rewrite rejected: number 57 not in the caption, facts or alt text; Story is generic and filler: 'This one is worth your attention' says nothing and the hook is just the standings.; Grizzlies 16-8 is wrong on the graphic and facts: Memphis is 16-8 per the graphic, but the story gives no hook beyond the record.; Earlier rewrite used 57%, which is not in the caption, facts or alt text, so it can't be used. Stay with numbers the caption and facts support.)

Before (as committed):
```
NBA tonight, Tuesday Dec 8

Two NBA games tonight, with the first tip at 7:00 ET, and the Game of the Night pits San Antonio at Memphis.

#FinePrintSports #NBA #SanAntonio #GrindCity
```
New caption writer:
```
NBA tonight: 2 games, Tuesday Dec 8

The Spurs have the best record in the West, and they visit a Grizzlies team that is 16-8. This one is worth your attention at 9:30 ET.

#FinePrintSports #NBA #SanAntonio #GrindCity
```
After the Copy Editor (what would post):
```
NBA tonight: 2 games, Tuesday Dec 8

The Spurs are 19-5 and lead the West. The Grizzlies are 16-8 and sit fifth. Tip is at 9:30 ET.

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
**Verdict: FIX** ("7 assists" for Scottie Barnes is not in the facts, the alt text or the graphic, so it can't be checked. Cut it.; The story drops the 7-0 closing run, which is the actual comeback hook and is supported by the facts.)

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

Toronto's win chance fell to 41% with 33 seconds left in the third, down 3. Scottie Barnes scored 54, and Toronto closed on a 7-0 run.

The Fine Print ⬇️

#FinePrintSports #NBA #WeTheNorth #HiveMentality
```

## NBA recap: `graphics/nba/2026-12-07/401937105.json`
**Verdict: FIX** (Story repeats the score (118-91) already in the head, which the rules forbid.; The 37% low point is a true hook, but it is a mild one. The two 13-0 runs and Danny Wolf's 22 points and 10 rebounds are the better reason to open the graphic.; 'Brooklyn's win chance was 37%' is unclear about whose chance it was and when. The graphic shows 37% was the Nets' lowest point, not their win chance at tip-off, which was 39.3%.)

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

The Nets were down to a 37% win chance early in the first quarter. Then they ripped off two 13-0 runs, and Danny Wolf finished with 22 points and 10 rebounds.

The Fine Print ⬇️

#FinePrintSports #NBA #NetsWorld #SeeRed
```

## NBA recap: `graphics/nba/2026-12-07/401937106.json`
**Verdict: FIX** (Story implies Curry's 47 points all came after the 13% moment ('Then Stephen Curry scored 47 points'), which is wrong; 47 was his full-game total.; The story doesn't say what happened (the comeback win), so a fan can't get the hook in one read.; Facts say Golden State trailed 114-107, and the story omits the comeback that is the real hook. Zion Williamson's missed 27-footer at the end is also unused.)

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
**Verdict: FIX** ("at just a 20% chance" is clumsy and reads oddly: calling a favorite's chance "just" 20% needs a second read.; "hold the top seeds for now" is vague: the graphic shows the 49ers as the NFC #1 seed and the Bills as the AFC #1 seed, so say that plainly.; Story doesn't give the casual fan the one surprising thing: even the favorite is only about a 1-in-5 shot, and the Bills are next at 16%.)

Before (as committed):
```
NFL standings through Week 13

After 10,000 sims through Week 13, the 11-1 49ers lead the field at 20.4% to win it all, with the 10-2 Bills at 16.2% and the Jaguars at 11.5%.

#FinePrintSports #NFL #FTTB #BillsMafia
```
New caption writer:
```
NFL standings through Week 13

The 49ers (11-1) and Bills (10-2) hold the top seeds for now. Our model makes the 49ers the Super Bowl favorite, at just a 20% chance.

#FinePrintSports #NFL #FTTB #BillsMafia
```
After the Copy Editor (what would post):
```
NFL standings through Week 13

The 49ers (11-1) and Bills (10-2) hold the No. 1 seeds for now. San Francisco is the Super Bowl favorite at 20%, with Buffalo next at 16%.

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
**Verdict: FIX** (The story runs three sentences; the caption rules allow one or two.; "Off the goal line" is unclear on one read. The graphic says it was New England's own goal line.)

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

Sacked six times as an 8.5-point underdog, New England won anyway. The key play was a 13-yard catch off its own goal line, not the 52-yard run.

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
**Verdict: FIX** (Hook is true and checkable (Chase 12 for 172, one Bengals touchdown, five sacks), but 'still scored one touchdown' reads awkwardly and implies Cincinnati scored a lot.; 'Here's where it turned' is filler that points at nothing in the caption; the graphic's real hook is a 7-point underdog winning by 17.; Three sentences with a vague closer; tighten to two plain sentences.)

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

Ja'Marr Chase caught 12 passes for 172 yards, but Cincinnati scored just one touchdown. Cleveland sacked Joe Burrow five times as the 7-point underdog won by 17.

Today's Fine Print ⬇️

#FinePrintSports #NFL #DawgPound #RuleTheJungle
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_DET_ATL.json`
**Verdict: FIX** (Story quotes expected points (8.5 and 7.4), which are model numbers a fan can't read and are banned in captions.; The sentence 'That gap, two picks and a fourth-down stop decided it' is clumsy and overstates cause; it also reads as a model explanation.; 'Decided it' is vague; the two interceptions, the fourth-down stop and the five straight losses are checkable in the deck and graphic and make a cleaner hook.; rewrite rejected: number 3 not in the caption, facts or alt text; rewrite rejected: number 9 not in the caption, facts or alt text; Story uses expected points (8.5 and 7.4), which are model numbers a fan can't read and are banned in captions.; Story is long and the 'That gap, two picks and...' sentence is clumsy and runs on.; Previous rewrite used 3-9, which is not in the caption, facts or alt text, so the record must be left out.; Don't claim the gap decided it; keep to checkable facts from the deck.)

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
**Verdict: FIX** (Story says "Houston intercepted Mason Rudolph" then "never got out". Rudolph is Pittsburgh's QB, so the interception made Houston the team with the ball, and the graphic says Houston started at its own 1 after... actually the deck says Houston intercepted at its own 1 (the pick happened in Houston territory). "Never got out" is ambiguous and reads as if Pittsburgh was pinned, which contradicts the interception. The kicker says "Houston never got out" but the story doesn't make clear Houston went three-and-out.; Story repeats the score-level result (kicked the winner with 3 seconds left) that the headline and graphic already carry, and "Here's how field position decided it" is filler and a generic lead-in instead of a hook.; Hook is unclear in one read and misses the true surprising thing: Pittsburgh won with only a 40% pregame chance, the 41st biggest upset of 2026 per the graphic, and Rudolph's 3rd-and-7 throw to Pittman let them run out the clock.)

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

Houston picked off Mason Rudolph at its own 1, then went three-and-out. Rudolph's 3rd-and-7 throw to Michael Pittman let Pittsburgh run the clock down to a 3-second kick.

Today's Fine Print ⬇️

#FinePrintSports #NFL #HereWeGo #HTownMade
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_JAX_CHI.json`
**Verdict: FIX** ("46 seconds left in the half" is not in the facts or alt text, which say "under a minute". The graphic shows 0:46, but the key plays list the Odunze TD at Q2 :46, which is the play time after the clock had already started, so it's safer to use the checked wording.; "Chicago scored the next 27" is true per the graphic (27-0 run) but it repeats the score and headline in spirit, and "took the ball away four times" is correct (4 takeaways) yet clumsy next to "Two plays 12 seconds apart flipped it".; "Two plays 12 seconds apart flipped it" is vague: a casual fan can't tell which plays. Name them: the Odunze touchdown and the fumbled kickoff.; Wording "scored the next 27" is fine per graphic, but the story should not restate the score; lead with the comeback and the hook.)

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

Jacksonville led 9-0 with under a minute left in the half. Then Odunze scored and the Jaguars fumbled the kickoff, 12 seconds apart. Chicago ran off 27 straight and forced four turnovers.

Today's Fine Print ⬇️

#FinePrintSports #NFL #DaBears #DUUUVAL
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_LAC_TB.json`
**Verdict: FIX** (Story line says Herbert's two picks and Mayfield's two scores "drop the Chargers to 1–11". That wrongly credits the record to those plays, and it reads as clumsy cause and effect.; Story repeats the deck almost word for word instead of giving its own hook. The graphic has a better one: Tampa Bay held the Chargers to field goals, which is the question the headline asks.; "Herbert picks" is slang a casual fan may get, but "interceptions" is clearer. Mayfield's "two scores" is correct (1 passing TD, 1 rushing TD) but vague.)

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

Los Angeles never reached the end zone and kicked four field goals. Justin Herbert threw two first-half interceptions, and the Chargers fall to 1–11. Tampa Bay snapped a three-game skid.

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
**Verdict: FIX** (Story says 6% win chance, but the graphic's kicker and low-point stat say 5% (6% was the figure before the 91-yard touchdown). The low point was 5%, so the numbers conflict.; 'Won by one' repeats the score in the head.; 'The whole comeback, play by play' is filler and the graphic doesn't show a full play-by-play, only five key plays.; The hashtag #BirdCityFootball is not an Arizona Cardinals tag, and the foot should use official team tags for both teams; flag for the foot check.; 'A 91-yard touchdown and two late interceptions' leaves out the go-ahead field goal that actually put Arizona ahead.)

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

Arizona's win chance sank to 5% in the fourth quarter. Then came a 91-yard touchdown, a go-ahead field goal with 1:16 left and two Mack Wilson interceptions.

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
**Verdict: FIX** ("A late strip-sack ended a five-game skid" credits the strip-sack with ending the losing streak. The win ended it, and the strip-sack set up the clinching score. Name Jermaine Johnson, as the facts do.; "Every swing is in the chart" is filler and adds no information. Cut it.; Scope note: the #RaiseHail tag in the foot looks like a Commanders slogan, not a Titans tag. It's outside the story line, so check it against the official team tags.)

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

Tennessee scored on the first snap, an 83-yard Cam Ward touchdown to Carnell Tate. Jermaine Johnson's strip-sack set up the clinching score in a win that ended a five-game skid.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Titans #RaiseHail
```

## NFL recap: `graphics/nfl/2026-12-07/2026_13_DAL_SEA.json`
**Verdict: FIX** ("All four of Seattle's touchdowns were runs of 1 or 2 yards" can't be checked. The graphic shows only two such runs (Barner 1 yd, Charbonnet 2 yd) and doesn't give a touchdown count or the yardage of the others. Darnold is also credited with a TD, so the claim may be false.; The "9 seconds left" lead detail is correct, but the story spends its hook on the unverifiable claim. The checkable hook is the running backs' 198 yards to 50.)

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

Seattle's running backs ran for 198 yards to Dallas's 50. Charbonnet had 111 of them, and Seattle never trailed after taking the lead late in the first quarter.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Seahawks #DallasCowboys
```

## NHL standings: `graphics/captions/2026-12-03.json [standings]`
**Verdict: FIX** ("49 seconds from slipping out of a wild-card spot" and "Vincent Trocheck tied it" appear in no source. Trocheck is not in the facts, and the 49 seconds can't be checked. Trocheck is also a Rangers player, not Utah's.; "Utah won in a shootout" is true (Utah 6, Winnipeg 5 SO), but the playoff-spot framing is unsupported. The graphic shows Utah 4th in the Central and Winnipeg 6th, outside a spot, so a "stays on the outside" claim cannot be backed from the data.; "Rangers in, Islanders out" is correct but terse. It needs to say it is under 3-2-1, and "Under 3-2-1:" is a fragment on its own line.; Early season (Dec) playoff talk should be positioning wording, not definitive.)

Before (as committed):
```
Utah was 49 seconds from slipping out of a wild-card spot. Vincent Trocheck tied it, Utah won in a shootout, and Winnipeg stays on the outside.

Under 3-2-1: Rangers in, Islanders out.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #TusksUp #GoJetsGo #NYR #Isles
```
After the Copy Editor (what would post):
```
Utah beat Winnipeg in a shootout and holds a playoff spot for now. Under 3-2-1 scoring, the Rangers would be in and the Islanders out.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #TusksUp #GoJetsGo #NYR #Isles
```

## NHL standings: `graphics/captions/2026-12-04.json [standings]`
**Verdict: FIX** ("The Rangers had scored 3 goals in their last 4 games" appears nowhere in the facts, alt text or graphic. It can't be checked and is surprisingly specific, so it has to be cut.; "Then they put 10 on San Jose" is true (10-3), but the line leans on the unverifiable setup. The 10-3 result is checkable.; "one spot ahead of the Islanders" is wrong. The graphic shows the Rangers 3rd and the Islanders 4th under 3-2-1, but the 3-2-1 move is the story. Better to say they move up a spot and flip into a playoff spot.; "3rd in the Metro" is fine, but "playoff spot" is the real hook (star on the Rangers row). Early season, so use "for now" positioning wording, not clinched.)

Before (as committed):
```
The Rangers had scored 3 goals in their last 4 games. Then they put 10 on San Jose.

Under 3-2-1, they'd sit 3rd in the Metro, one spot ahead of the Islanders.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NYR #TheFutureIsTeal #Isles
```
After the Copy Editor (what would post):
```
The Rangers beat San Jose 10-3 last night. Under 3-2-1, they'd move up to 3rd in the Metro and hold a playoff spot for now, one place ahead of the Islanders.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NYR #TheFutureIsTeal #Isles
```

## NHL standings: `graphics/captions/2026-12-05.json [standings]`
**Verdict: FIX** (Three sentences; the rule is one or two.; "on games played" is tiebreaker jargon a casual fan won't follow.; "Anaheim would have it" is vague. It's unclear that "it" means 3rd place in the Pacific.)

Before (as committed):
```
Anaheim put 7 on Seattle, and now three Pacific teams sit on 28 points: Seattle, Anaheim and San Jose. Seattle holds 3rd for now on games played.

Under 3-2-1, Anaheim would have it.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #FlyTogether #SeaKraken #TheFutureIsTeal
```
After the Copy Editor (what would post):
```
Anaheim's 7-4 win leaves Seattle, Anaheim and San Jose all on 28 points. Seattle holds 3rd for now. Under 3-2-1, Anaheim would take it.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #FlyTogether #SeaKraken #TheFutureIsTeal
```

## NHL standings: `graphics/captions/2026-12-06.json [standings]`
**Verdict: FIX** (Nazem Kadri and his overtime winner appear in no fact, the log or the graphic, so the name and the goal can't be checked. The only fact is Colorado 4, NY Rangers 3 (OT).; The claim that the Rangers' OT point 'keeps them a spot ahead' can't be checked. The graphic shows only that they rank 3rd under 3-2-1 against the Islanders in 4th, a move up from 4th and a playoff flip.)

Before (as committed):
```
New Jersey and Colorado have both won 7 straight, Colorado on Nazem Kadri's overtime winner against the Rangers.

Under 3-2-1, the Rangers' OT point keeps them a spot ahead of the Islanders.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoAvsGo #NYR #Isles
```
After the Copy Editor (what would post):
```
New Jersey and Colorado have both won 7 straight. Under 3-2-1, the Rangers pass the Islanders for 3rd in the Metro and move into a playoff spot.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoAvsGo #NYR #Isles
```

## NHL standings: `graphics/captions/2026-12-07.json [standings]`
**Verdict: FIX** ("Roman Josi tied it with 49 seconds left" is not in the facts, alt text or graphic. It can't be checked, so it has to be cut.; "Utah drops out" is unclear and unchecked as written. The graphic shows Utah in 6th in the Central, shaded as outside a playoff spot, but nothing shows it dropped out last night.; "Under 3-2-1, the Blues would be in too" is wrong. St. Louis is not starred in the graphic and is not listed among the teams that flip under 3-2-1. Its status is the same under both systems, so the sentence misleads fans.; "Wild-card position" is not directly confirmed by the graphic. The checkable fact is that St. Louis is 5th in the Central and unshaded, so it holds a playoff spot for now.)

Before (as committed):
```
St. Louis moved into a wild-card position for now, beating Nashville in overtime after Roman Josi tied it with 49 seconds left. Utah drops out.

Under 3-2-1, the Blues would be in too.

Today's Fine Print ⬇️
#FinePrintSports #NHL #STLBlues #Smashville #TusksUp
```
After the Copy Editor (what would post):
```
St. Louis beat Nashville 5-4 in overtime and holds a playoff spot for now. The Blues are 5th in the Central, with Utah just behind them in 6th.

Today's Fine Print ⬇️
#FinePrintSports #NHL #STLBlues #Smashville #TusksUp
```

## NHL standings: `graphics/captions/2026-12-08.json [standings]`
**Verdict: FIX** (Story states Colorado's streak as 8 straight but the sentence structure is fine; however the Colorado game was against the NY Islanders, and the story's 'in a shootout' is checkable (2-1 SO). That part is fine.; Story is a recap line that repeats the New Jersey score and streak without tying it to the graphic. The graphic is a standings table, and the hook should point to why to open it (Rangers and Anaheim climb in, Montreal and Seattle fall out). It is a hook, but it is two separate streak facts plus a flip line, which is three ideas for one read.; 'Rangers and Anaheim in, Montreal and Seattle out' is clipped and unclear to a casual fan. It does not say 'in a playoff spot' and is ambiguous. Early season rule: playoff talk should be framed as positioning, not final.; The graphic is a 3-2-1 what-if, but the story never says what 3-2-1 means. A casual fan will not get it.; The Rangers appear in the story as the 9-2 loser and then as moving 'in' under 3-2-1. That is true (they hold a spot under 3-2-1 at 3rd in the Metro) but confusing in one read without clarifying.)

Before (as committed):
```
New Jersey won its 8th straight, 9-2 over the Rangers. Colorado made it 8 straight too, in a shootout.

Under 3-2-1: Rangers and Anaheim in, Montreal and Seattle out.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR #GoAvsGo #FlyTogether #GoHabsGo #SeaKraken
```
After the Copy Editor (what would post):
```
New Jersey has won 8 straight, 9-2 over the Rangers. Under a 3-2-1 points system, the Rangers and Anaheim would hold playoff spots for now, and Montreal and Seattle would not.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR #GoAvsGo #FlyTogether #GoHabsGo #SeaKraken
```

## NHL tonight: `graphics/captions/2026-12-03.json [tonight]`
**Verdict: FIX** (Story reads as three choppy lines and does not tell the one hook of the graphic (two playoff spots can change hands tonight).; "Ottawa leads the Atlantic" is true but the story lumps in a plain restatement of standings; the two-spots hook from the headline is only tacked on at the end.; "Twelve games tonight, and two playoff positions could flip" is fine but 'positions' is vague; the graphic says the Metro's 3rd and the Pacific's 3rd spots can change hands.; Early season (Dec) framing: playoff talk must be positioning, so keep it as 'can change hands' and not definitive.)

Before (as committed):
```
New Jersey has won five straight. Ottawa leads the Atlantic. They meet at 7 ET.

Twelve games tonight, and two playoff positions could flip.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoSensGo
```
After the Copy Editor (what would post):
```
Twelve games tonight, and two playoff spots can change hands. New Jersey has won 5 straight and visits first-place Ottawa in the Atlantic at 7 ET.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoSensGo
```

## NHL tonight: `graphics/captions/2026-12-04.json [tonight]`
**Verdict: FIX** ("Hold 3rd either way, but an Anaheim regulation win would swap the two" reads as a contradiction and needs a second read.; "Under 3-2-1" is never explained, so a casual fan won't get it.; "Swap the two" misstates the graphic, which says an Anaheim regulation win puts Anaheim in a playoff position and Seattle out.; The story skips a stronger, checkable hook: Seattle's win last night and Anaheim's 3-game losing streak.)

Before (as committed):
```
Seattle plays its second game in two nights, at Anaheim at 10 ET. The Kraken hold 3rd in the Pacific either way, but an Anaheim regulation win would swap the two under 3-2-1.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether
```
After the Copy Editor (what would post):
```
Seattle plays a back-to-back at Anaheim after beating Dallas 4-3 last night. The Kraken hold 3rd in the Pacific either way. Anaheim has lost 3 straight.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether
```

## NHL tonight: `graphics/captions/2026-12-05.json [tonight]`
**Verdict: FIX** ("Eight days after winning 6-2 in Tampa" is wrong: the rematch note says Ottawa won 6-2 in Tampa on Nov 27, and Nov 27 to Dec 5 is eight days, so the count is correct, but the phrasing is clumsy and puts the hook on the wrong team.; "Ottawa leads the Atlantic" is true, but the line says nothing about what is at stake for Ottawa.; "Montreal and Utah could slip out of wild-card positions today" is vague; the graphic's real hook is that Montreal has lost 6 straight and Colorado and New Jersey have each won 6 straight.; Story runs three sentences and repeats the 12 games count that is already on the graphic header.; "Twelve games, starting at 1:00" is filler and the graphic says two games start at 1:00 PM.)

Before (as committed):
```
Twelve games, starting at 1:00. Ottawa leads the Atlantic and hosts Tampa Bay at 7 ET, eight days after winning 6-2 in Tampa.

Montreal and Utah could slip out of wild-card positions today.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #GoSensGo #GoBolts #GoHabsGo #TusksUp
```
After the Copy Editor (what would post):
```
Ottawa leads the Atlantic and hosts Tampa Bay at 7 ET, after a 6-2 win in Tampa on Nov 27. Montreal has lost 6 straight and could lose its wild-card spot.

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
**Verdict: FIX** ("A loss" is ambiguous. It reads as a Colorado loss, but the graphic says the Islanders' loss is what matters.; "A shot at 3rd" skips the condition: the Rangers also have to beat New Jersey, per the graphic ("Rangers win → past the Islanders into 3rd in the Metro if the Islanders lose").; The sentence is long and clumsy, and "who have" is awkward after "New Jersey".)

Before (as committed):
```
Colorado has won 7 straight and visits the Islanders at 1 ET. A loss would give the Rangers a shot at 3rd in the Metro tonight against New Jersey, who have also won 7 straight.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles #NYR #NJDevils
```
After the Copy Editor (what would post):
```
Colorado has won 7 straight and visits the Islanders at 1 ET. If the Islanders lose, the Rangers can take 3rd in the Metro by beating New Jersey, which has also won 7 straight.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles #NYR #NJDevils
```

## NHL tonight: `graphics/captions/2026-12-08.json [tonight]`
**Verdict: FIX** ("Colorado goes for 9 in a row" is wrong: Colorado has won 8 straight (facts, graphic: "8 Straight wins for Colorado"). A win tonight would make 9, but the line reads as if the streak is already 9 and is hard to parse.; The story line starts with a label-style "Game of the Night: Pacific leader at Central leader", which is clunky and not a plain hook a casual fan reads at a glance.; The streak figures are right but the line packs facts together without a clear hook; the Colorado 8-game streak is the surprising true thing.; rewrite rejected: does not end like a finished sentence: 'lorado has won 8 in a row and plays at St. Louis.}'; Story says Colorado 'goes for 9 in a row', but the facts and graphic say Colorado has won 8 straight and is going for its 9th tonight. That is accurate but easy to misread, so it should be stated plainly.; 'Pacific leader at Central leader' is stiff and reads like a label, not something a fan would say.; The previous rewrite ended with a stray '}' and failed the sentence-ending check.)

Before (as committed):
```
Game of the Night: Pacific leader at Central leader, 8:00 ET on TNT. Edmonton has won 4 straight, Minnesota 3.

Colorado goes for 9 in a row in St. Louis.

Tonight's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild #GoAvsGo #STLBlues
```
After the Copy Editor (what would post):
```
Division leaders meet as Edmonton (4 straight wins) visits Minnesota (3) at 8:00 ET on TNT. Colorado has won 8 in a row and plays at St. Louis.

Tonight's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild #GoAvsGo #STLBlues
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020482.json`
**Verdict: FIX** (Story repeats the score already in the headline (Avalanche 2, Islanders 1 (SO)).; Story uses banned model jargon: "expected-goals battle" and the numbers 3.40 to 2.93 are model numbers a casual fan can't read.; Story has no hook. The graphic's real story is the goalies: Sorokin stopped 35 of 36 shots and is the first star, and Colorado outshot New York 36-28.; The graphic's own numbers conflict: 2-1 final with one goal each in regulation, yet the swing chart shows OT 2:49 as a high-sticking penalty, with no shootout line. The shootout is only in the headline, so keep the story to checkable facts.; rewrite rejected: number 35 not in the caption, facts or alt text; rewrite rejected: number 36 not in the caption, facts or alt text; rewrite rejected: number 36 not in the caption, facts or alt text; rewrite rejected: number 28 not in the caption, facts or alt text; Story repeats the score from the head (2-1 in a shootout) which the rules forbid.; Story uses the model term 'expected-goals' and quotes model numbers (3.40 to 2.93) that a casual fan can't read.; Story has no real hook; it is a restatement of the result and a stat table line.; Earlier rewrite used 35, 36 and 28, which are not in the caption, facts or alt text, so only numbers from the caption and alt text (2, 1, 57.1%, 42.9%) can be used.)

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

Colorado got the win, but our model gave the Avalanche a 57% chance of winning that game. New York had a 43% chance.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020483.json`
**Verdict: FIX** (Second sentence ('The graphic shows the shot quality behind the gap') is vague filler and gives a casual fan no reason to open the graphic.; The 'still lost' hook is fine, but the 65% win chance at the start of overtime is the more surprising true detail and is in the graphic, so it should be used.; 'Shot quality' leans on the model without saying anything a fan can read.)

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

Tampa Bay outshot Columbus 37-21 and had a 65% win chance at the start of overtime. Open the graphic to see how the game swung.

Today's Fine Print ⬇️
#FinePrintSports #NHL #CBJ #GoBolts
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020484.json`
**Verdict: FIX** (Story repeats the score (9-2) that is already in the head.; Uses banned model jargon and quotes model numbers a fan can't read (expected-goals battle, 4.44 to 2.84).; No hook: it restates the result instead of giving one surprising true thing from the graphic.; Graphic data check: the 'Deserve to win' number is a model output, but the graphic's own hook (Devils scored 6 times in the 2nd period) is checkable and simple.; rewrite rejected: number 40 not in the caption, facts or alt text; rewrite rejected: number 23 not in the caption, facts or alt text; The story repeats the score from the headline.; "Expected-goals battle 4.44 to 2.84" is model jargon and quotes numbers a fan can't read.; The earlier rewrite used shot counts (40, 23) that are not in the caption, facts or alt text.)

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

The Devils scored six times in the second period. Luke Evangelista, the first star, had a goal and five assists.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020485.json`
**Verdict: FIX** ("unblocked shot attempts" is on the banned jargon list. A casual fan also won't know what it means, and "more shots" would be wrong because shots on goal were 22-19 for Washington.; "Open the graphic to see..." is filler, and "and fall" is vague. The graphic shows exactly how the game turned, so the story can say it directly.)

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

Vancouver's win chance peaked at 56% late in the first period. Washington scored first in the second and never trailed.

Today's Fine Print ⬇️
#FinePrintSports #NHL #ALLCAPS #Canucks
```
