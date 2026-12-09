# Copy Editor samples

Every caption committed this week, run through the new caption writers and the Copy Editor gate (claude-sonnet-5-5). Generated 2026-12-09 15:18 UTC by scripts/copyedit_sample.py.

| Verdict | Count |
|---|---|
| FIX | 42 |
| PASS | 9 |

## NBA standings: `graphics/nba/captions/2026-12-08.json [nba-standings]`
**Verdict: FIX** ("One win behind the Spurs" does not match the graphic, which shows Houston 0.5 games back (18-5 vs 19-5). A fan reading "one win" would expect a full game back.)

Before (as committed):
```
NBA standings through Dec 7

Six straight wins have the Rockets (18-5) rolling. The Spurs (19-5) lead the West, and the 76ers (18-6) lead the East.

#FinePrintSports #NBA #MadeForThis #SanAntonio #AllFire
```
New caption writer:
```
NBA standings through Dec 7

The Rockets have won six straight and sit at 18-5, one win behind the Spurs. The 76ers lead the East at 18-6.

#FinePrintSports #NBA #MadeForThis #PorVida #AllFire
```
After the Copy Editor (what would post):
```
NBA standings through Dec 7

The Rockets have won six straight and sit at 18-5, half a game behind the Spurs. The 76ers lead the East at 18-6.

#FinePrintSports #NBA #MadeForThis #PorVida #AllFire
```

## NBA tonight: `graphics/nba/captions/2026-12-08.json [nba-tonight]`
**Verdict: PASS**

Before (as committed):
```
NBA tonight: 2 games, Tuesday Dec 8

The Spurs own the best record in the West, and they're 19-5. Tonight they visit Memphis, which is 16-8, and tip off at 9:30 ET.

#FinePrintSports #NBA #SanAntonio #GrindCity
```
New caption writer:
```
NBA tonight: 2 games, Tuesday Dec 8

The Spurs visit the Grizzlies at 9:30 ET tonight. San Antonio has the best record in the West at 19-5.

#FinePrintSports #NBA #PorVida #GrindCity
```
After the Copy Editor (what would post):
```
NBA tonight: 2 games, Tuesday Dec 8

The Spurs visit the Grizzlies at 9:30 ET tonight. San Antonio has the best record in the West at 19-5.

#FinePrintSports #NBA #PorVida #GrindCity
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
**Verdict: FIX** (Story says Scottie Barnes had 7 assists. Assists appear nowhere in the facts, the alt text or the graphic, so it can't be checked and has to be cut.; Story restates the deck almost word for word and leaves out the closing 7-0 run, which is the hook (Toronto scored the last seven points with Charlotte scoreless).)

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

Toronto's win chance fell to 41% late in the third quarter. The Raptors closed on a 7-0 run with Charlotte scoreless, and Scottie Barnes scored 54 points.

The Fine Print ⬇️

#FinePrintSports #NBA #WeTheNorth #HiveMentality
```

## NBA recap: `graphics/nba/2026-12-07/401937105.json`
**Verdict: FIX** (The story repeats the score (118-91) already in the head, which the rules forbid.; 'Brooklyn's win chance was 37%' reads as a pregame number. The graphic puts pregame at 39.3%, and 37% is the low point mid-game, so the story doesn't say that clearly.; The hook is flat. It leaves out the two 13-0 runs that the kicker and graphic say decided the game.)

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

Brooklyn's win chance dipped to 37% early in the first quarter. Then the Nets ripped off a 13-0 run in the second and another in the third.

The Fine Print ⬇️

#FinePrintSports #NBA #NetsWorld #SeeRed
```

## NBA recap: `graphics/nba/2026-12-07/401937106.json`
**Verdict: FIX** ("Then Stephen Curry scored 47 points" implies all 47 came after the 4:25 mark. The facts only say he scored 47 in the game, so the sequence is misleading.; The story leaves out how the game ended (Williamson's last 27-footer missed), which is the hook in the graphic's kicker.; Graphic copy typo, not part of the story: "Their 23th most in 24 games" should read "23rd". Send it back to the graphics writer.)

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

Golden State trailed 114-107 with 4:25 left and had a 13% chance. Curry scored 47, and Zion Williamson's last shot, a 27-footer, missed.

The Fine Print ⬇️

#FinePrintSports #NBA #DubNation #Pelicans
```

## NBA recap: `graphics/nba/2026-12-08/401937079.json`
**Verdict: FIX** (Story says Tatum had 4 turnovers. That number is not in the facts, the alt text or the graphic, so it can't be checked and has to be cut.)

Before (as committed):
```
Celtics 111, Hawks 97

Boston scored 14 straight points from the second quarter into the third. Jayson Tatum had 33 points and 10 rebounds, plus 4 turnovers.

The Fine Print ⬇️

#FinePrintSports #NBA #DifferentHere #TrueToAtlanta
```
After the Copy Editor (what would post):
```
Celtics 111, Hawks 97

Boston scored 14 straight points from the second quarter into the third. Jayson Tatum had 33 points and 10 rebounds, and the Hawks shot just 36%.

The Fine Print ⬇️

#FinePrintSports #NBA #DifferentHere #TrueToAtlanta
```

## NBA recap: `graphics/nba/2026-12-08/401937080.json`
**Verdict: PASS**

Before (as committed):
```
Game of the Night

Spurs 109, Grizzlies 91

Memphis scored 2 points after the 4:16 mark of the fourth quarter. Victor Wembanyama had 35 points and 14 rebounds.

The Fine Print ⬇️

#FinePrintSports #NBA #PorVida #GrindCity
```
After the Copy Editor (what would post):
```
Game of the Night

Spurs 109, Grizzlies 91

Memphis scored 2 points after the 4:16 mark of the fourth quarter. Victor Wembanyama had 35 points and 14 rebounds.

The Fine Print ⬇️

#FinePrintSports #NBA #PorVida #GrindCity
```

## NFL standings: `graphics/nfl/weekly/nfl_standings_2026-12-08.json`
**Verdict: FIX** ("at just 20%" is a loaded framing and reads as a twist; 20% is the highest in the league, so "just" is misleading and editorializes.; Second sentence is a bland restatement of the standings rather than a hook; the real hook in the data is that the 49ers have the league's best record and the top Super Bowl odds, with the Bills next at 16%.; Graphic shows Bills as the AFC 1 seed at 10-2 but Chiefs and Jaguars are close behind; the story is fine on seeds, but the model number needs plain, non-explained phrasing.)

Before (as committed):
```
NFL standings through Week 13

After 10,000 sims through Week 13, the 11-1 49ers lead the field at 20.4% to win it all, with the 10-2 Bills at 16.2% and the Jaguars at 11.5%.

#FinePrintSports #NFL #FTTB #BillsMafia
```
New caption writer:
```
NFL standings through Week 13

The 49ers (11-1) and Bills (10-2) hold the top seeds for now. San Francisco is our model's Super Bowl favorite at just 20%.

#FinePrintSports #NFL #FTTB #BillsMafia
```
After the Copy Editor (what would post):
```
NFL standings through Week 13

The 49ers (11-1) and Bills (10-2) hold the top seeds for now. Our model gives San Francisco a 20% chance at the title, the best in the league. Buffalo is next at 16%.

#FinePrintSports #NFL #FTTB #BillsMafia
```

## NFL recap: `graphics/nfl/2026-12-03/2026_13_KC_LA.json`
**Verdict: FIX** ("The fourth-and-2 stop that sealed it" overstates the play. The graphic shows Chiefs win chance went from 77% to 89% on that stop, so the game was not decided yet. The graphic does label it the biggest swing, so say that instead.; "is in the fine print" is a brand quip rather than a plain statement of what happened.; rewrite rejected: number 77 not in the caption, facts or alt text; rewrite rejected: number 89 not in the caption, facts or alt text; Previous rewrite used 77% and 89%, which are not in the caption, facts or alt text, so the code check rejected them.; Original story says 'threw two picks'. 'Picks' is fine slang, but 'still ended' plus the follow-up line is a mild teaser; the fourth-and-2 stop is in the facts, so it is checkable.; Rewrite keeps the true hook (no touchdown passes, two interceptions, win streak ended) and uses only numbers from the facts: two, five, fourth-and-2.)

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

Patrick Mahomes threw two interceptions and no touchdown passes, and Kansas City still ended the Rams' five-game win streak. The fourth-and-2 stop late in the game sealed it.

Today's Fine Print ⬇️

#FinePrintSports #NFL #ChiefsKingdom #RamsHouse
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_BUF_NE.json`
**Verdict: FIX** (The story uses a "wasn't X, it was Y" construction ("The play that won it wasn't the 52-yard run. It was a 13-yard catch off the goal line."), which the house rules ban, and it ends on a one-line closer.; "Sacked six times as an 8.5-point underdog, New England beat Buffalo anyway" repeats the graphic's deck almost word for word.; The graphic says DeVito's 13-yard throw to Hollins moved win chance from 69% to 93%, so the hook is checkable. It should be stated directly with those numbers.; rewrite rejected: number 69 not in the caption, facts or alt text; rewrite rejected: number 93 not in the caption, facts or alt text; rewrite rejected: number 100 not in the caption, facts or alt text; Story uses a 'wasn't X, it was Y' rebuttal construction, which breaks the house rules.; The earlier rewrite used 69%, 93% and 100%, which are not in the caption, facts or alt text, so the code checks rejected it. Those numbers can't be used.; The 13-yard catch claim is only in the graphic text, not the caption facts or alt text. The story needs to rely on the facts file and alt text.)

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

Sacked six times as an 8.5-point underdog, New England won anyway. Its defense stopped Josh Allen twice at the 1-yard line to sweep the 10-2 Bills.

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
**Verdict: FIX** (Staged opener/closer: "Here's where it turned." is a one-line teaser closer and doesn't say what happened.; "and Cincinnati still scored one touchdown" is awkward; the graphic shows Cincinnati scored just one touchdown, so the phrasing is clumsy and implies 'still' as a contrast that reads oddly.; The story skips the strongest hook in the graphic: Browns were a 7-point underdog and won by 17 (biggest upset of 2026, 25% pregame chance).)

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

Cleveland was a 7-point underdog and won by 17. The Browns sacked Joe Burrow five times, and Ja'Marr Chase caught 12 passes for 172 yards in a Bengals loss.

Today's Fine Print ⬇️

#FinePrintSports #NFL #DawgPound #RuleTheJungle
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_DET_ATL.json`
**Verdict: FIX** (Story uses model jargon: "expected points" for Goff's +8.5 and Dalton's 7.4 (EPA). Caption rules ban expected points and model numbers a fan can't read.; "That gap, two picks and a fourth-down stop decided it" is clumsy, hard to parse in one read, and overclaims what decided the game.; Sentence runs long and packs three ideas together.)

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

Andy Dalton threw two interceptions and Atlanta was stopped on fourth down in the third quarter. Jared Goff threw a 38-yard touchdown to Isaac TeSlaa. The Falcons have lost five straight.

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
**Verdict: FIX** (Story says Houston intercepted Rudolph and then 'never got out', which reads as if Houston was pinned. Houston made the interception and was the team that went three-and-out after it, but the sentence is confusing and the interception is described as at 'its own 1' with unclear ownership. In the graphic, Rudolph threw the pick at Houston's 1 and Houston got the ball pinned at its own 1.; The story repeats the kicker and score context (3 seconds left winner) and ends on a staged teaser line ('Here's how field position decided it'), which is a banned one-line closer/staged opener.; Rudolph is a Steelers QB, so the caption should say the Steelers' Mason Rudolph, to make the interception clear to a casual fan.)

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

Houston picked off Mason Rudolph at its own 1 with 4:51 left, then went three-and-out. Rudolph's 3rd-and-7 throw to Michael Pittman later set up the winning kick with 3 seconds left.

Today's Fine Print ⬇️

#FinePrintSports #NFL #HereWeGo #HTownMade
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_JAX_CHI.json`
**Verdict: FIX** (The story runs three sentences. The gate allows one or two.; The last sentence, "Two plays 12 seconds apart flipped it," works as a one-line closer that restates the point. The 12-second swing is true (Q2 :46 to :34) and a good hook, so it should stay but be folded into the second sentence.)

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

Jacksonville led 9–0 with 46 seconds left in the half. Chicago scored the next 27, helped by four takeaways and two big swings 12 seconds apart.

Today's Fine Print ⬇️

#FinePrintSports #NFL #DaBears #DUUUVAL
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_LAC_TB.json`
**Verdict: FIX** (Story uses an en dash in 1–11. Prose should use a period, comma or colon, so write the record as 1-11 or reword.; The second sentence is clumsy and implies cause: the picks and Mayfield's scores did not 'drop' the Chargers to 1-11. They were 1-10 before. It also runs two ideas into one sentence.; The story repeats the headline's teams and rests on the generic record. A sharper hook is available in the graphic: Tampa Bay snapped a three-game losing streak, and the Chargers scored only on four field goals.)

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

Los Angeles never reached the end zone. Four Cameron Dicker field goals were all it had, and Justin Herbert threw two first-half picks. Tampa Bay snapped a three-game skid.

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
**Verdict: FIX** (The story says Arizona was down to 6% late in the fourth, but the kicker and the rarity meter say 5% (Cardinals fell to 5% in Q3 at 4:57). The 6% figure is the Q4 3:43 pre-play number, so the story mixes the two and the low point is wrong.; The story says two late interceptions came after the 91-yard touchdown. Per the graphic, only the second interception was after the 2:44 mark in a way that mattered. More important, the story leaves out the go-ahead field goal, so it implies the interceptions alone produced the win.; The closer 'The whole comeback, play by play.' is a one-line closer and a sales-style tease. It should go.; Arizona wins by one is the same as the headline score, so it repeats the result.)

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

Arizona was down to a 5% win chance in the third quarter. Slovis hit a 91-yard touchdown, Ryland kicked the go-ahead field goal, and Wilson picked off Milton twice.

Today's Fine Print ⬇️

#FinePrintSports #NFL #BirdCityFootball #FlyEaglesFly
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_SF_NYG.json`
**Verdict: FIX** (The story uses an en dash in "16–13". Written scores like this are fine, but the sentence also hints at something the graphic contradicts: the Giants led 16-13 with two minutes left, yet the line score shows SF 6+14=20 to NYG 10+6=16 at halftime, so 16-13 is not a score at the half break and "late in the first half" is right only if it was 16-13 before SF's last TD. This is checkable in the deck, so it is not the main issue.; The graphic header shows the Giants at 7-4-1 and the 49ers at 11-1, but the line score is SF 6, 14, 3, 10 and NYG 10, 6, 0, 7. That adds up to 33-23, so the score is fine.; The story is two flat facts joined with "and". The Purdy and 11-1 facts are not linked, so a casual fan has no reason why the game turned.; It drops the best hook from the facts: the defense forced three turnovers, and the Giants scored only 7 points after halftime.; The 16-13 lead is not in the graphic's quarter box as a score a fan can see, so it is a weaker lead than the second-half shutdown.)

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

The Giants led 16-13 late in the first half. Then Brock Purdy threw four touchdowns and the 49ers defense forced three turnovers. San Francisco is 11-1.

Today's Fine Print ⬇️

#FinePrintSports #NFL #FTTB #TogetherBlue
```

## NFL recap: `graphics/nfl/2026-12-06/2026_13_WAS_TEN.json`
**Verdict: FIX** ("Every swing is in the chart." is a filler closer that adds nothing and sounds like a staged sign-off.; "A late strip-sack ended a five-game skid" is loose. The strip-sack set up the clinching score, and the win ended the skid. The strip-sack also goes unnamed, and Jermaine Johnson is in the facts.; "Tennessee scored on the first snap" is clunky, and the story leans on the same wording as the facts deck.)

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

Cam Ward hit Carnell Tate for an 83-yard touchdown on the first snap. A late Jermaine Johnson strip-sack set up the clincher. Tennessee had lost five straight.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Titans #RaiseHail
```

## NFL recap: `graphics/nfl/2026-12-07/2026_13_DAL_SEA.json`
**Verdict: FIX** ("All four of Seattle's touchdowns were runs of 1 or 2 yards" can't be checked. The graphic lists only two TD runs (Barner 1-yd, Charbonnet 2-yd), and the 36 points and the 2 TD on Barner's line don't confirm four TDs or their lengths. Seattle's score also doesn't clearly come from four TDs.; "It never trailed again" is wrong. The win chart and the box score show Dallas led 10-0 first, and Seattle's 13-10 lead came at 9 seconds left in Q1. The graphic's 'Seahawks never trailed' stat contradicts the 10-0 Dallas start, so the claim can't be trusted.; The story leans on a card claim that conflicts with the graphic's own score table (DAL 10-0 early), so the hook needs rebuilding from checkable facts.; Story restates the 9-seconds-left lead already in the deck, so it should lead with the running-back hook instead.)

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

Seattle's running backs gained 198 yards to Dallas's 50. Charbonnet had 111 of them on 23 carries, and the Seahawks took the lead for good late in the first quarter.

Today's Fine Print ⬇️

#FinePrintSports #NFL #Seahawks #DallasCowboys
```

## NHL standings: `graphics/captions/2026-12-03.json [standings]`
**Verdict: FIX** (Unverifiable claims: "49 seconds from slipping out of a wild-card spot" and "Vincent Trocheck tied it" appear in no facts, alt text or graphic. Trocheck plays for the Rangers, so the name is likely wrong too. The facts give only Utah 6, Winnipeg 5 (SO).; "Winnipeg stays on the outside" is about the Central, but Winnipeg is 6th and shaded in the graphic. Putting Utah in a wild-card race is not supported by the data.; The Rangers and Islanders line is an unexplained shorthand. A casual fan will not know what "3-2-1" or "in/out" means without context.; The story runs three sentences with a fragment-style second line. It should be one or two short sentences.)

Before (as committed):
```
Utah was 49 seconds from slipping out of a wild-card spot. Vincent Trocheck tied it, Utah won in a shootout, and Winnipeg stays on the outside.

Under 3-2-1: Rangers in, Islanders out.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #TusksUp #GoJetsGo #NYR #Isles
```
After the Copy Editor (what would post):
```
Utah beat Winnipeg 6-5 in a shootout. Under 3-2-1 scoring, the Rangers would hold a playoff spot and the Islanders would lose theirs.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #TusksUp #GoJetsGo #NYR #Isles
```

## NHL standings: `graphics/captions/2026-12-04.json [standings]`
**Verdict: FIX** ("The Rangers had scored 3 goals in their last 4 games" is not in the facts, the alt text or the graphic, so it can't be checked. It is also a very specific claim. Cut it.; "Under 3-2-1, they'd sit 3rd in the Metro, one spot ahead of the Islanders" is wrong. Under 3-2-1 the Islanders rank 4th, the Rangers 3rd, and the Rangers move up from 4th. The Islanders are 3rd in the official standings, so the Rangers would pass them, not lead them by one spot.; The story should state the 10-3 win over San Jose and the playoff flip. The hook is the Rangers' 10 goals, which is checkable, plus the star showing they'd be in a playoff spot under 3-2-1.; Don't repeat the full score awkwardly, and keep the language plain. The two-sentence form works.)

Before (as committed):
```
The Rangers had scored 3 goals in their last 4 games. Then they put 10 on San Jose.

Under 3-2-1, they'd sit 3rd in the Metro, one spot ahead of the Islanders.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NYR #TheFutureIsTeal #Isles
```
After the Copy Editor (what would post):
```
The Rangers put 10 goals on San Jose last night. Under 3-2-1 they'd move up from 4th to 3rd in the Metro and into a playoff spot, passing the Islanders.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NYR #TheFutureIsTeal #Isles
```

## NHL standings: `graphics/captions/2026-12-05.json [standings]`
**Verdict: FIX** (The story runs three sentences; the limit is one or two.; 'Under 3-2-1, Anaheim would have it' is vague: 'it' has no clear referent, and the sentence is cut off from the Seattle line before it.; 'on games played' is a tiebreaker explanation a casual fan won't follow and isn't in the facts. 'Holds 3rd for now' says the same thing more simply.; The facts check out: Seattle, Anaheim and San Jose are all on 28 points, Anaheim beat Seattle 7-4 last night, and Anaheim is in and Seattle out under 3-2-1.)

Before (as committed):
```
Anaheim put 7 on Seattle, and now three Pacific teams sit on 28 points: Seattle, Anaheim and San Jose. Seattle holds 3rd for now on games played.

Under 3-2-1, Anaheim would have it.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #FlyTogether #SeaKraken #TheFutureIsTeal
```
After the Copy Editor (what would post):
```
Anaheim put 7 on Seattle, and three Pacific teams are tied at 28 points. Seattle holds 3rd for now, and Anaheim would take that spot under 3-2-1.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #FlyTogether #SeaKraken #TheFutureIsTeal
```

## NHL standings: `graphics/captions/2026-12-06.json [standings]`
**Verdict: FIX** (Nazem Kadri is not in the facts, the daily log or the graphic, so the overtime-winner claim can't be checked. The facts only give Colorado 4, NY Rangers 3 (OT).; "Keeps them a spot ahead of the Islanders" is wrong. Officially the Rangers are 4th and the Islanders 3rd. Under 3-2-1 the Rangers move up to 3rd and the Islanders drop to 4th, so nothing is "kept".)

Before (as committed):
```
New Jersey and Colorado have both won 7 straight, Colorado on Nazem Kadri's overtime winner against the Rangers.

Under 3-2-1, the Rangers' OT point keeps them a spot ahead of the Islanders.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoAvsGo #NYR #Isles
```
After the Copy Editor (what would post):
```
New Jersey and Colorado have both won 7 straight. Under 3-2-1, the Rangers climb to 3rd in the Metropolitan and the Islanders slip to 4th.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoAvsGo #NYR #Isles
```

## NHL standings: `graphics/captions/2026-12-07.json [standings]`
**Verdict: FIX** (Roman Josi tying the game with 49 seconds left is not in the facts, the alt text or the graphic. It can't be checked, so it has to be cut.; "Under 3-2-1, the Blues would be in too" is vague, and the graphic shows nothing flipping for St. Louis. They are 5th in the Central and unshaded under both systems, so "too" is true but misleading next to the star teams.; "Utah drops out" is true in the graphic (Utah is 6th and shaded), but it is a fragment and does not say Utah is the team St. Louis passed.; "Wild-card position" is not checkable. The graphic only shows St. Louis 5th in the Central, inside the shaded cutoff.; The story line repeats details better left to the graphic, and the two-line shape reads as staged.)

Before (as committed):
```
St. Louis moved into a wild-card position for now, beating Nashville in overtime after Roman Josi tied it with 49 seconds left. Utah drops out.

Under 3-2-1, the Blues would be in too.

Today's Fine Print ⬇️
#FinePrintSports #NHL #STLBlues #Smashville #TusksUp
```
After the Copy Editor (what would post):
```
St. Louis beat Nashville 5-4 in overtime and now holds a playoff spot for now, one point ahead of Utah in the Central. The Blues stay in under 3-2-1 too.

Today's Fine Print ⬇️
#FinePrintSports #NHL #STLBlues #Smashville #TusksUp
```

## NHL standings: `graphics/captions/2026-12-08.json [standings]`
**Verdict: FIX** (HEAD is empty, so the story has to carry the whole post. The score and teams are covered in the story, which is fine, but the sentence structure needs to be cleaner.; "Colorado made it 8 straight too, in a shootout" is true, but the casual fan can't tell it was against the Islanders, and "too" makes a loose pairing with New Jersey.; "Rangers and Anaheim in, Montreal and Seattle out" is clear but missing what "in/out" means (playoff spot) and the early-season framing. Playoff talk in December is positioning, so it needs wording like "would hold" or "would miss".; The caption has no hook tying to the graphic, which is a standings-under-3-2-1 chart. The post has two separate stories and no link to why to open the graphic.; Hashtags #GoAvsGo, #FlyTogether, #GoHabsGo, #SeaKraken and #NJDevils/#NYR are in the foot, and Anaheim's tag is present while Colorado/Montreal tags don't match the story's focus. Code adds the foot, so no change here.)

Before (as committed):
```
New Jersey won its 8th straight, 9-2 over the Rangers. Colorado made it 8 straight too, in a shootout.

Under 3-2-1: Rangers and Anaheim in, Montreal and Seattle out.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR #GoAvsGo #FlyTogether #GoHabsGo #SeaKraken
```
After the Copy Editor (what would post):
```
New Jersey and Colorado are both on 8-game win streaks. Under 3-2-1 scoring, the Rangers and Anaheim would hold a playoff spot, while Montreal and Seattle would miss out.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR #GoAvsGo #FlyTogether #GoHabsGo #SeaKraken
```

## NHL standings: `graphics/captions/2026-12-09.json [standings]`
**Verdict: PASS**

Before (as committed):
```
NHL standings through Dec 8

Edmonton beat Minnesota 5-1 for 5 straight.

Make regulation wins worth 3 and the Rangers and Anaheim would be in, Montreal and Seattle out.

Today's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild #NYR #FlyTogether #GoHabsGo #SeaKraken
```
After the Copy Editor (what would post):
```
NHL standings through Dec 8

Edmonton beat Minnesota 5-1 for 5 straight.

Make regulation wins worth 3 and the Rangers and Anaheim would be in, Montreal and Seattle out.

Today's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild #NYR #FlyTogether #GoHabsGo #SeaKraken
```

## NHL tonight: `graphics/captions/2026-12-03.json [tonight]`
**Verdict: FIX** (Story line "Twelve games tonight, and two playoff positions could flip" is a second sentence plus a third; story runs three sentences and repeats the graphic's own "12 games" and "2 spots" stats rather than a single hook.; "They meet at 7 ET" is vague: "They" follows two different teams and the line reads choppy; also the head is none so the matchup is never named in the caption.; Ottawa "leads the Atlantic" is correct (39 pts, 1st), but the hook is generic. The Game of the Night facts (Ottawa won the first meeting 4-1, New Jersey stays 2nd in the Metro either way) are more specific and checkable.)

Before (as committed):
```
New Jersey has won five straight. Ottawa leads the Atlantic. They meet at 7 ET.

Twelve games tonight, and two playoff positions could flip.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoSensGo
```
After the Copy Editor (what would post):
```
New Jersey has won 5 straight and visits Ottawa, which leads the Atlantic, at 7 ET. Ottawa won the first meeting 4-1. Twelve games tonight, two playoff spots can change hands.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #NJDevils #GoSensGo
```

## NHL tonight: `graphics/captions/2026-12-04.json [tonight]`
**Verdict: FIX** (Says Seattle holds 3rd "either way, but" Anaheim would "swap the two". This contradicts itself on one read: the standings don't change, only the 3-2-1 view does.; "Swap the two" is not accurate. The graphic says an Anaheim regulation win puts Anaheim in a playoff position under 3-2-1 and Seattle out, which is not a swap.; Leans on the "3-2-1" label, which a casual fan won't understand without the graphic.; Skips the specific hooks that are checkable: Seattle's 4-3 win last night and Anaheim's 3-game losing streak.)

Before (as committed):
```
Seattle plays its second game in two nights, at Anaheim at 10 ET. The Kraken hold 3rd in the Pacific either way, but an Anaheim regulation win would swap the two under 3-2-1.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether
```
After the Copy Editor (what would post):
```
Seattle beat Dallas 4-3 last night and plays again at Anaheim. Anaheim has lost 3 straight, and our model still gives it a 64% chance tonight.

🗞️ Tonight's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether
```

## NHL tonight: `graphics/captions/2026-12-05.json [tonight]`
**Verdict: FIX** (Story says Ottawa won 6-2 "eight days after" the Nov 27 game. Nov 27 to Dec 5 is eight days, so the number checks out, but it is an extra computed figure; simpler to say the date given in the facts.; "Montreal and Utah could slip out of wild-card positions today" is vague and Utah is not a standings risk the graphic frames simply; the graphic says positions "could change hands". Also Montreal has lost 6 straight, a stronger checkable hook.; "Twelve games, starting at 1:00" restates the graphic's stat panel and is a weak opener; also 'starting at 1:00' omits ET.; The graphic frames it as "wild-card positions could change hands"; "slip out" overstates it. Early season, positioning language is needed ("for now").)

Before (as committed):
```
Twelve games, starting at 1:00. Ottawa leads the Atlantic and hosts Tampa Bay at 7 ET, eight days after winning 6-2 in Tampa.

Montreal and Utah could slip out of wild-card positions today.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #GoSensGo #GoBolts #GoHabsGo #TusksUp
```
After the Copy Editor (what would post):
```
Ottawa leads the Atlantic and hosts Tampa Bay at 7 ET, after a 6-2 win in Tampa on Nov 27. Montreal has lost 6 straight and could lose its wild-card spot, and Utah's could change hands too.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #GoSensGo #GoBolts #GoHabsGo #TusksUp
```

## NHL tonight: `graphics/captions/2026-12-06.json [tonight]`
**Verdict: FIX** (The story restates the graphic headline (three Pacific teams on 28 points, all playing today), which the caption rules say not to do.; The Seattle angle is the better hook, and it is checkable: Seattle is 3rd, a win keeps 3rd for sure, and Anaheim and San Jose can pass it with a loss.)

Before (as committed):
```
Seattle, Anaheim and San Jose are all on 28 points, and all three play today. Seattle keeps 3rd in the Pacific for now with a win; a loss opens the door for the other two.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether #TheFutureIsTeal
```
After the Copy Editor (what would post):
```
Seattle sits 3rd in the Pacific and hosts Buffalo at 8:00 ET. A win keeps the spot for sure. A loss lets Anaheim or San Jose pass it.

🗞️ Today's NHL Newspaper ⬇️
#NHLNewsPaper #NHL #SeaKraken #FlyTogether #TheFutureIsTeal
```

## NHL tonight: `graphics/captions/2026-12-07.json [tonight]`
**Verdict: FIX** (Logic error: the story says a Colorado loss would give the Rangers a shot at 3rd. The graphic says the Rangers can pass the Islanders if the Islanders lose, and a Colorado loss means an Islanders win, which keeps the Islanders in 3rd.; Clumsy 'who have also won 7 straight' attaches to New Jersey after a long sentence and takes a second read.; Playoff framing: the story should stay on positioning (3rd in the Metro), which it does, but it needs to state the stakes correctly.)

Before (as committed):
```
Colorado has won 7 straight and visits the Islanders at 1 ET. A loss would give the Rangers a shot at 3rd in the Metro tonight against New Jersey, who have also won 7 straight.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles #NYR #NJDevils
```
After the Copy Editor (what would post):
```
Colorado has won 7 straight and plays at the Islanders at 1 ET. If the Islanders lose, the Rangers can pass them for 3rd in the Metro tonight against New Jersey, which has also won 7 straight.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles #NYR #NJDevils
```

## NHL tonight: `graphics/captions/2026-12-08.json [tonight]`
**Verdict: FIX** (Story says Colorado "goes for 9 in a row", which is correct against the facts (won 8 straight), but the line is clipped and reads like a fragment of the graphic's own stat tile; it is fine on facts but the first sentence mostly restates the matchup labels without a hook.; "Pacific leader at Central leader" is clumsy for a casual fan; the graphic already says Edmonton and Minnesota are both 1st, so name the teams.; Story has no clear stake or why-to-open line beyond streaks; the 4 straight vs 3 straight streak is true and checkable and is kept.)

Before (as committed):
```
Game of the Night: Pacific leader at Central leader, 8:00 ET on TNT. Edmonton has won 4 straight, Minnesota 3.

Colorado goes for 9 in a row in St. Louis.

Tonight's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild #GoAvsGo #STLBlues
```
After the Copy Editor (what would post):
```
Edmonton (4 straight wins) visits Minnesota (3) at 8:00 ET on TNT, a meeting of the Pacific and Central leaders. Colorado goes for its 9th straight win in St. Louis.

Tonight's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild #GoAvsGo #STLBlues
```

## NHL tonight: `graphics/captions/2026-12-09.json [tonight]`
**Verdict: FIX** (Story leaves out the sharper hook in the data: New Jersey has won 8 straight and hosts Detroit, which has lost 4 straight.; "One point moves the Sharks past Seattle" is accurate to the graphic but drops the key context: San Jose and Seattle both have 31 points, and Seattle has played 5 fewer games. A casual fan could read it as a tie in games played.; Story repeats the head's matchup details (game, time, TV), which are already in the graphic and the head area, so the sentence adds little.; rewrite rejected: over length: 288 > 280; rewrite rejected: over 280 characters; Earlier rewrite was over the length limit (288 characters).; Original story says one point moves the Sharks 'into a playoff spot', but the graphic shows San Jose is 4th in the Pacific now with 31 points; the point moves them past Seattle into 3rd, still a playoff position for now.; Game of the Night details are repeated from the head and graphic; the New Jersey 8-game win streak is a better hook for the post.)

Before (as committed):
```
NHL tonight: 3 games, Wednesday Dec 9

Game of the Night: San Jose at Los Angeles, 9:30 ET on TNT. One point moves the Sharks past Seattle into a playoff spot for now.

Tonight's Fine Print ⬇️
#FinePrintSports #NHL #TheFutureIsTeal #GoKingsGo #SeaKraken
```
After the Copy Editor (what would post):
```
NHL tonight: 3 games, Wednesday Dec 9

San Jose gets a point past Seattle into 3rd in the Pacific. New Jersey has won 8 straight and hosts Detroit, which has lost 4 straight.

Tonight's Fine Print ⬇️
#FinePrintSports #NHL #TheFutureIsTeal #GoKingsGo #SeaKraken
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020482.json`
**Verdict: FIX** (Story repeats the score already in the head (2-1 shootout).; Story uses banned model jargon: "expected-goals battle" and the 3.40 to 2.93 model numbers a fan can't read.; No real hook. The graphic's surprising detail is that Colorado was outshot 36-28 on goal only in the other direction: Colorado had 36 shots to 28, and Sorokin made 35 saves on 36 shots for New York, so the goalie is the story.; Check on a figure: the caption's 3.40/2.93 can't be used per the rules, so replace with shots and saves, which appear in the graphic.; rewrite rejected: number 36 not in the caption, facts or alt text; rewrite rejected: number 28 not in the caption, facts or alt text; rewrite rejected: number 35 not in the caption, facts or alt text; rewrite rejected: number 36 not in the caption, facts or alt text; rewrite rejected: number 27 not in the caption, facts or alt text; rewrite rejected: number 28 not in the caption, facts or alt text; The story uses model jargon ("expected-goals battle") and quotes expected-goals numbers (3.40 to 2.93) that a fan can't read.; The story restates the score already in the head.; The earlier rewrite used shot and save numbers (36, 28, 35, 27) that appear only in the graphic, not in the caption, facts or alt text, so code rejected them.; The story gives no hook for a casual fan.)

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

Colorado won it in a shootout after a tight game. Our model gives the Avalanche a 57% chance of winning this one, so open the graphic to see how the shots stacked up.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #Isles
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020483.json`
**Verdict: FIX** (Second sentence is generic ('the graphic shows the shot quality behind the gap') and hints at an explanation the numbers don't support: the expected-goals gap is only 3.58 to 3.42, so the shots-for-Columbus quality claim is thin.; Misses the strongest checkable hook in the data: Tampa Bay had a 65% win chance at the start of overtime and still lost.; The first sentence works but 'still lost' duplicates the headline outcome.)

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

Tampa Bay outshot Columbus 37-21 and had a 65% win chance when overtime started. Columbus still won it in a shootout.

Today's Fine Print ⬇️
#FinePrintSports #NHL #CBJ #GoBolts
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020484.json`
**Verdict: FIX** (Story repeats the score (9-2) already in the head, which the rules forbid.; Quotes expected-goals numbers (4.44 to 2.84) and the phrase 'expected-goals battle', which are model jargon a casual fan can't read.; No real hook: it restates the result instead of giving the one surprising thing in the graphic.; Graphic check: the head matches (Devils 9, Rangers 2). Records and shots (40-23) are consistent in the graphic, so HOLD is not needed.; rewrite rejected: number 40 not in the caption, facts or alt text; rewrite rejected: number 23 not in the caption, facts or alt text; "Expected-goals battle" with 4.44 to 2.84 is model jargon and quotes model numbers a fan can't read.; The story repeats the score already in the headline.; The earlier rewrite used 40 and 23, which are not in the caption, facts or alt text, so they are cut here.)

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

New Jersey scored six times in the second period. Luke Evangelista had a goal and five assists.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NJDevils #NYR
```

## NHL recap: `graphics/nhl/recaps/2026-12-07/2026020485.json`
**Verdict: FIX** ("Unblocked shot attempts" is jargon a casual fan won't parse, and it is on the banned list.; "Open the graphic to see..." is filler, and "and fall" is vague.; "Vancouver had more... and still lost" is a mild twist, and saying Vancouver had more shots would mislead, since shots on goal were 22-19 Washington.)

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

Vancouver's win chance peaked at 56% early in the first period. Washington then scored twice in the second and twice in the third, one of them into an empty net.

Today's Fine Print ⬇️
#FinePrintSports #NHL #ALLCAPS #Canucks
```

## NHL recap: `graphics/nhl/recaps/2026-12-08/2026020486.json`
**Verdict: FIX** (Factual error: A. Hill is not Vegas's goalie. The graphic and facts list him in goal for Montréal's opponent side as VGK, but the story says 'stopped 37 of 40' where 40 is the shots Montréal took, which is correct; however 'Vegas goalie A. Hill' is fine, so the real problem is repeating the score-adjacent shot gap and a flat, generic closer.; Final sentence 'The graphic shows where the chances came from' is a filler closer that adds nothing and gives no hook.; '12 more shots on goal and still lost' is true (40-28) but the Hill save line is the specific oddity; the story should link the two plainly in short sentences and drop the empty pointer.)

Before (as committed):
```
Golden Knights 5, Canadiens 3

Montréal had 12 more shots on goal and still lost. Vegas goalie A. Hill stopped 37 of 40. The graphic shows where the chances came from.

Today's Fine Print ⬇️
#FinePrintSports #NHL #VegasBorn
```
After the Copy Editor (what would post):
```
Golden Knights 5, Canadiens 3

Montréal outshot Vegas 40-28 and still lost. Vegas goalie A. Hill stopped 37 of 40, and Vegas scored five on 28 shots.

Today's Fine Print ⬇️
#FinePrintSports #NHL #VegasBorn
```

## NHL recap: `graphics/nhl/recaps/2026-12-08/2026020487.json`
**Verdict: PASS**

Before (as committed):
```
Senators 6, Ducks 1

Anaheim held 55% of the offensive zone time and still lost. Open the graphic to see where Ottawa's chances came from.

Today's Fine Print ⬇️
#FinePrintSports #NHL #FlyTogether #GoSensGo
```
After the Copy Editor (what would post):
```
Senators 6, Ducks 1

Anaheim held 55% of the offensive zone time and still lost. Open the graphic to see where Ottawa's chances came from.

Today's Fine Print ⬇️
#FinePrintSports #NHL #FlyTogether #GoSensGo
```

## NHL recap: `graphics/nhl/recaps/2026-12-08/2026020488.json`
**Verdict: FIX** ("Open the graphic." is a filler one-line closer. The hook should give the reason to open it.; The story is easier to follow if it says Boston led 3-2 before the five straight Florida goals, and then gives the 68% peak.)

Before (as committed):
```
Panthers 7, Bruins 3

Florida scored five straight goals after Boston's power-play goal in the second. Boston's win chance peaked at 68%. Open the graphic.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NHLBruins #TimeToHunt
```
After the Copy Editor (what would post):
```
Panthers 7, Bruins 3

Boston led 3-2 in the second and its win chance peaked at 68%. Florida then scored five straight goals.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NHLBruins #TimeToHunt
```

## NHL recap: `graphics/nhl/recaps/2026-12-08/2026020489.json`
**Verdict: FIX** (Pittsburgh was up 3-0 after the first period and Chicago's peak win chance was 48%, so the story needs the real hook. "Open the image to see where the gap came from" is a generic filler line, and the "gap" is unclear since the score is the only gap the caption names.; "Had more shots on goal, 21-19, and still lost" is true and checkable, but it is the weaker hook. The graphic's standout facts are Knight stopping 3 of 6 and Pittsburgh's three first-period goals, then Chicago rallying to tie it 3-3.; The closer is a staged call to action that adds nothing for a casual fan.)

Before (as committed):
```
Penguins 5, Blackhawks 3

Chicago had more shots on goal, 21-19, and still lost. Open the image to see where the gap came from.

Today's Fine Print ⬇️
#FinePrintSports #NHL #Blackhawks #LetsGoPens
```
After the Copy Editor (what would post):
```
Penguins 5, Blackhawks 3

Pittsburgh led 3-0 after one period and Chicago tied it 3-3 in the third. Lizotte's goal with 2:36 left put the Penguins back ahead for good. Chicago's goalie stopped 3 of 6.

Today's Fine Print ⬇️
#FinePrintSports #NHL #Blackhawks #LetsGoPens
```

## NHL recap: `graphics/nhl/recaps/2026-12-08/2026020490.json`
**Verdict: FIX** (Story repeats the score in effect and is generic: it just restates shots, and the closing sentence 'Open the graphic for the even-strength numbers' is a filler call to action that hints at model numbers.; The caption says New York managed 14 shots 'all night' but the graphic's FP callout hook is Kochetkov's shutout; a specific hook (Kochetkov stopped all 14, Carolina's 41 shots) is more checkable and more interesting.; 'Even-strength numbers' points to xG, which the rules say not to push to fans.)

Before (as committed):
```
Hurricanes 6, Rangers 0

New York managed 14 shots on goal all night. Carolina had 41. Open the graphic for the even-strength numbers.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NYR #CarolinaCulture
```
After the Copy Editor (what would post):
```
Hurricanes 6, Rangers 0

Carolina put 41 shots on goal to New York's 14. Kochetkov stopped all 14 he faced, and the Hurricanes are 23-4-3.

Today's Fine Print ⬇️
#FinePrintSports #NHL #NYR #CarolinaCulture
```

## NHL recap: `graphics/nhl/recaps/2026-12-08/2026020491.json`
**Verdict: FIX** (Closing line "Open the graphic for the full breakdown" is filler and a one-line closer.; The story is generic after the first two sentences and gives no hook beyond the shot count; the 5 goals from 16 shots contrast is a better hook, but 5 goals includes an empty-netter so it must not be stated as five on 16 shots.)

Before (as committed):
```
Blues 5, Avalanche 2

Colorado took 44 shots and still lost. Joel Hofer stopped 42 of them. Open the graphic for the full breakdown.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #STLBlues
```
After the Copy Editor (what would post):
```
Blues 5, Avalanche 2

Colorado outshot St. Louis 44-16 and still lost. Joel Hofer stopped 42 of 44, and the Blues scored five.

Today's Fine Print ⬇️
#FinePrintSports #NHL #GoAvsGo #STLBlues
```

## NHL recap: `graphics/nhl/recaps/2026-12-08/2026020492.json`
**Verdict: FIX** (Second sentence is a staged 'open the graphic' pointer with no fact in it, and it uses the jargon-ish 'saved above expected' without telling a fan what happened.; 'fired 40 shots to Winnipeg's 19' restates the 40-19 shots figure that is already in the graphic's top call-out, and 'lost anyway' is a mild twist; the hook is true but can be said more plainly with the goalie detail.; The caption never says what Daws actually did (37 saves on 40 shots), which is the checkable detail behind the hook.)

Before (as committed):
```
Jets 4, Flyers 3

Philadelphia fired 40 shots to Winnipeg's 19 and lost anyway. Open the graphic to see how much N. Daws saved above expected.

Today's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoFlyers #GoJetsGo
```
After the Copy Editor (what would post):
```
Jets 4, Flyers 3

Philadelphia outshot Winnipeg 40-19 and still lost. N. Daws stopped 37 of 40 shots, 3.0 goals better than expected for a goalie facing those chances.

Today's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoFlyers #GoJetsGo
```

## NHL recap: `graphics/nhl/recaps/2026-12-08/2026020493.json`
**Verdict: FIX** (Story says Nashville had the most shots on goal. Facts show 34 to 33, true but a one-shot edge; the real hook (more unblocked attempts, 46-42, and a 65% peak win chance) is stronger and checkable.; Story is split into two unrelated facts, with the Backlund line just restating the box score without a reason to open the graphic.; Calgary's win is not framed with the odd detail in the graphic: Nashville was favored early (65% in the first) and Calgary won anyway.; rewrite rejected: jargon a casual fan won't get (unblocked): 'Nashville had more unblocked shots, 46-42, and was a 65% fav'; rewrite rejected: jargon: unblocked; Shots on goal were 34 for Nashville and 33 for Calgary, so "the most shots on goal" is barely true and the hook is weak. The 65% early win chance is the better checkable hook.; "Unblocked" is jargon and was rejected by the code checks, so the story must not use it.; Name is misspelled: it is Mikael Backlund, but the story has the right spelling only if kept as in the facts. Keep "Mikael".; The Backlund line repeats the graphic and adds little. Better to use the early lead hook and keep one sentence on Backlund.)

Before (as committed):
```
Flames 6, Predators 5

Nashville had the most shots on goal and still lost. Calgary's Mikael Backlund had a goal and two assists.

Today's Fine Print ⬇️
#FinePrintSports #NHL #Smashville #Flames
```
After the Copy Editor (what would post):
```
Flames 6, Predators 5

Nashville was a 65% favorite early in the first and still lost. Mikael Backlund had a goal and two assists for Calgary.

Today's Fine Print ⬇️
#FinePrintSports #NHL #Smashville #Flames
```

## NHL recap: `graphics/nhl/recaps/2026-12-08/2026020494.json`
**Verdict: FIX** ("Edmonton still outshot them 32-18" repeats the score-level numbers and the "still" sets up a though/but twist that needs a second read.; "Open the graphic to see the win chance after each goal" is a generic call to action, not a hook, and the graphic does show it but the line adds no story.; The one surprising true thing is that Minnesota led in offensive-zone time and peaked at a 56% win chance early, yet lost 5-1 with Wallstedt allowing more goals than expected. The story should say that plainly without model jargon.)

Before (as committed):
```
Game of the Night: Oilers 5, Wild 1

Minnesota had 58% of the offensive-zone time. Edmonton still outshot them 32-18. Open the graphic to see the win chance after each goal.

Today's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild
```
After the Copy Editor (what would post):
```
Game of the Night: Oilers 5, Wild 1

Minnesota had 58% of the offensive-zone time and led in win chance early, peaking at 56%. Edmonton took 32 shots to 18 and scored five.

Today's Fine Print ⬇️
#FinePrintSports #NHL #LetsGoOilers #MNWild
```

## NHL recap: `graphics/nhl/recaps/2026-12-08/2026020495.json`
**Verdict: PASS**

Before (as committed):
```
Sharks 5, Kraken 4 (OT)

Seattle had a 93% win chance with 13:06 left. Then San Jose scored three straight goals. The graphic shows how each goal moved the odds.

Today's Fine Print ⬇️
#FinePrintSports #NHL #SeaKraken #TheFutureIsTeal
```
After the Copy Editor (what would post):
```
Sharks 5, Kraken 4 (OT)

Seattle had a 93% win chance with 13:06 left. Then San Jose scored three straight goals. The graphic shows how each goal moved the odds.

Today's Fine Print ⬇️
#FinePrintSports #NHL #SeaKraken #TheFutureIsTeal
```
