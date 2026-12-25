"""Words for the full season version (Eric, Dec 24 2026): why each team got its grade, and the deeper look at 12 teams, three per division.

{ov} {rec} {gf} {xg5} {xga} {gsax} {pp} {pk} = that team's letter from season.py. Line and pair numbers are five-on-five, from season_<date>.json; player numbers from
players_<date>.json and dig.py. Written for numbers through Dec 22, 2026: reread every line after a refresh.
"""
WHY = {
"OTT": "Grade: {ov}. Nobody gives up less in expected goals at five-on-five, which is an {xga} on defense. The power play is an {pp}, and it's the biggest thing keeping Ottawa out of the A's.",
"FLA": "Grade: {ov}. Florida is good at almost everything and great in net, where it gets an {gsax}. The soft spot is a {xg5} for control of play.",
"TBL": "Grade: {ov}. The Lightning earn an {xg5} for control of play and a {gsax} in net. A {gf} for scoring and a {pp} for the power play are what I didn't expect to type about this team.",
"MTL": "Grade: {ov}. Montreal sits close to the middle in most subjects. Then there's the power play, 30th in the league and a {pp}.",
"BUF": "Grade: {ov}. This one will annoy Buffalo fans in the middle of a six-game winning streak. The record gets a {rec}, and an {pp} on the power play drags down the rest.",
"BOS": "Grade: {ov}. The full season has been fine, and {gsax} goaltending has helped. The last 10 games would grade out a lot lower.",
"DET": "Grade: {ov}. Detroit's {xg5} for control of play is a lot better than its {gf} for scoring, and that gap is the story of the season.",
"TOR": "Grade: {ov}. The special teams are both a {pp}, so the coaching staff can point to something. The record is a {rec}, and scoring isn't far behind at a {gf}.",
"CAR": "Grade: {ov}. It's the only one I gave out. Carolina gets an A or better in six of the seven subjects, and its worst mark is a {pp} for the power play.",
"NJD": "Grade: {ov}. The Devils score like a contender ({gf}) and control play like one ({xg5}). Goaltending is a {gsax} and the penalty kill is a {pk}, so there's room to grow.",
"NYI": "Grade: {ov}. It starts in net, where the Islanders get an {gsax}. The offense is a {gf} and the defense in front of it is a {xga}.",
"NYR": "Grade: {ov}. The penalty kill gets an {pk} and most everything else lands near the middle. Scoring is the weak subject at a {gf}.",
"WSH": "Grade: {ov}. Washington would be up with the contenders if the grade skipped the standings. It gets an {xg5} for control of play and an {gf} for scoring. The record is only a {rec}.",
"PHI": "Grade: {ov}. Nothing here is failing, but the best mark on the card is a {pk} for the penalty kill, and scoring is a {gf}.",
"CBJ": "Grade: {ov}. Columbus gets a {gf} for scoring, a {xga} for defense and a {pp} for the power play. The goaltending is a {gsax}, and a 10-1 record past regulation has kept the season alive.",
"PIT": "Grade: {ov}. A {xg5} for control of play tells you the skaters are doing their part. The power play, somehow, is a {pp} with Crosby, Malkin and Karlsson on it.",
"MIN": "Grade: {ov}. The defense is an {xga} and the control of play is an {xg5}. Goaltending ({gsax}) and the penalty kill ({pk}) are the reasons it isn't higher.",
"COL": "Grade: {ov}. An {gf} for scoring carries it, and the penalty kill has quietly been an {pk}. Goaltending is the lowest mark at a {gsax}.",
"DAL": "Grade: {ov}. Dallas defends ({xga}) and kills penalties ({pk}) as well as anybody. Scoring is a {gf}, and that was with Mikko Rantanen in the lineup.",
"NSH": "Grade: {ov}. The penalty kill is the best in the league and an easy {pk}. Five-on-five defense is a {xga}, so Nashville spends a lot of its night hanging on.",
"STL": "Grade: {ov}. Average is a fair word for the Blues, with six of seven subjects between a C+ and a B. The other one is a {xga} for defense.",
"UTA": "Grade: {ov}. Control of play and defense are both an {xg5}, and the power play is an {pp}. Goaltending is a {gsax}, and it's costing Utah a playoff spot.",
"WPG": "Grade: {ov}. The goalies get an {gsax}. The defense in front of them gets a {xga}, and that's a lot to ask of anybody for 84 games.",
"CHI": "Grade: {ov}. Scoring and control of play are both an {gf}. The penalty kill has been a pleasant surprise at a {pk}.",
"EDM": "Grade: {ov}. The record, the goaltending and the power play are all in the A's. Control of play is a {xg5}, and the stars have covered for it.",
"VGK": "Grade: {ov}. The Golden Knights don't have a subject below a {pk}, and the power play is an {pp}. Overtime is why the record is only a {rec}.",
"SJS": "Grade: {ov}. The Sharks are climbing. Over the last 10 games they'd be well above this, and the {pk} for the penalty kill is the mark they need to fix.",
"ANA": "Grade: {ov}. That's an average of extremes. The power play is an {pp}, the scoring is an {gf} and the goaltending is an {gsax}.",
"SEA": "Grade: {ov}. A {gf} for scoring hides a lot. Seattle is 30th in both control of play and defense, and the penalty kill is an {pk}.",
"LAK": "Grade: {ov}. The defense is a {xga} and the power play is a {pp}. The record is a {rec}, and a {gsax} in net is part of why.",
"CGY": "Grade: {ov}. Scoring and defense are both an {gf}, last in the league. The penalty kill is the exception at an {pk}.",
"VAN": "Grade: {ov}. Five of the seven subjects are failing grades. The power play, at a {pp}, is the best mark on the card.",
}

# (heading, text) blocks after a deep-dive team's paragraphs and closer looks; the player breakdown image goes right after the first one
DIVE = {
"TBL": [("Tampa Bay's lines", """Jake Guentzel, Point and Kucherov have played only 124 minutes together at five-on-five. In that time the Lightning have outscored teams 11-4, and they've had 60% of the expected goals. If I ran this team, I'd leave those three alone when Hagel gets back.

He helps everywhere, by the way. With Hagel on the ice Tampa Bay gets 64% of the expected goals, the best mark on the roster among regulars. The three main defense pairs are all on the right side, too, with Ryan McDonagh and Erik Cernak up 18-10 in goals. The trend is the thing to watch. Over the last 10 games the Lightning have had only 45.7% of the chances, and Hagel missed all of them.""")],
"MTL": [("Montreal's lines", """The top line has been closer to break-even than you'd think. Slafkovský, Nick Suzuki and Caufield have played 285 minutes together, with a 12-10 edge in goals and 53% of the expected goals. That's fine for a second line, and Montreal needs more from its first.

A quieter group has done better. Alexandre Texier, Phillip Danault and Zack Bolduc have had 61% of the expected goals in 222 minutes and only 6 goals to show for it. On defense, Noah Dobson and Lane Hutson have been excellent together, yet Dobson has 2 goals after 12 last season. Dylan Larkin has 8 in 24 games between Detroit and Montreal, and his chances have been worth less per game than last season's. There's more offense in this roster than the standings show.""")],
"TOR": [("Toronto's lines", """Matthews has done his part at five-on-five. His line with Jack Roslovic and Easton Cowan has outscored teams 13-4 in 181 minutes, though the chances were nearly even, so expect that to tighten up.

The trouble starts when he sits down. Without him Toronto has been outscored 65-42 at five-on-five. With William Nylander on the ice Toronto has been outscored 35-25 and gets 43% of the expected goals. With John Tavares it's 21-13 the wrong way and 40%. Tavares is 36, his chances are worth more than a quarter less per game than last season's, and he has 8 goals in 29 games. McKenna is learning on the job at 25-12 against. Matthews and one decent line behind him would be a different team.""")],
"NYR": [("The Rangers' lines", """Vladislav Gavrikov and Adam Fox have played 514 minutes together and had 56% of the expected goals, but the score in those minutes is 22-22. The same thing has happened to Dorofeyev's line. With J.T. Miller and Tye Kartye he's had 58% of the chances in 135 minutes and been outscored 7-5.

The second pair is the real problem. Marcus Pettersson and Sean Durzi have been outscored 16-10 in 366 minutes, and the chances say they earned it. If the front office makes one move this winter, I'd look for a defenseman who can take some of those shifts.""")],
"WSH": [("Washington's lines", """This is the deepest team in the league that isn't in a playoff spot. Every Capital with at least 250 minutes at five-on-five has been on the right side of the chances, and the lowest of them is at 52%. Carolina is the only other team that can say that.

Ivan Protas, Tuch and Ryan Leonard have outscored teams 6-1 in 74 minutes, so I'd like to see more of them. Hutson is a plus everywhere, 37-24 in goals with him out there, though 14 goals on chances worth about 9 says he'll cool. Two others should pick up the slack. Tom Wilson has 5 goals after 30 last season, and Aliaksei Protas has 4 after 25. Both have earned more than they've scored, though Wilson's chances are down about a quarter from last season.""")],
"PHI": [("What the Flyers need from Trevor Zegras", """Zegras had 26 goals and 67 points last season. He has 7 goals and 20 points now, and some of that is bad luck, because his chances have been worth between 9 and 10 goals. I wish that were the whole story.

He's shooting less, and that's gotten more noticeable lately. Over his last 15 games he's at 1.5 shots a night. He went 12 straight games without a goal before scoring on December 14, and he has 2 in his last 5. The five-on-five side is the bigger worry. The Flyers have been outscored 25-14 with him on the ice and get 41% of the expected goals. Philadelphia needs him to shoot, and it needs him to spend fewer shifts in his own end."""),
        ("The Flyers' lines", """There's a really good line here. Noah Cates, Michkov and rookie Porter Martone have had two-thirds of the expected goals in 145 minutes and outscored teams 10-6. That's what I'd build around when Michkov is back.

Konecny scored twice in his first 14 games and 6 times in the 15 since, though he's cooled off again, with 1 in his last 7. The third pair needs help. In 101 minutes together, Nick Seeler and Oliver Bonk have been outscored 7-1.""")],
"COL": [("Colorado's lines", """Devon Toews and Cale Makar are still the standard. They've had 62% of the expected goals in 271 minutes together, one of the best marks for any pair with at least 200 minutes. The strange part is that Toews has 12 goals and Makar has 8. Toews has done it on chances worth about 5, so enjoy that one while it lasts.

The top line is outscoring its chances, too. Lehkonen, MacKinnon and Necas are up 20-11 on chances that were much closer to even. Gabriel Landeskog, Nazem Kadri and Nicolas Roy have been the better line by that measure, with 59% of the expected goals in 114 minutes. If the finishing on the first line slows down, that's the group that has to be ready.""")],
"STL": [("The Blues' lines", """Robert Thomas and Snuggerud have outscored teams 19-2 in 174 minutes with Jake Neighbours. They've had 56% of the chances, so that score won't last, but I'd keep them together. The fourth line is the weak spot. Ross Johnston, Pius Suter and Alexey Toropchenko have had a third of the expected goals in 128 minutes and been outscored 8-3. That's an easy place to get better.

Cam Fowler and Brandon Carlo have had it rough. They've played more than any other pair, the chances are even, and they've been outscored 22-13. Broberg and Logan Mailloux have earned some of those minutes, up 11-5. Up front I'd be careful with Snuggerud, who's scoring on 24% of his shots after 12% last season. Mason McTavish is the one I'd bet on. He has 12 goals, his looks are better than they were in Anaheim, and he's earned every one of them.""")],
"UTA": [("What happened to Dylan Guenther's goals", """Guenther scored 40 last season. He has 11 in 33 games, and the power play isn't to blame. He's getting more attempts there than he did a year ago, and 5 of the 11 have come with the extra man.

It's the rest of the game that's gone quiet. Away from the power play he had 31 goals last season and has 6 now, and his chances there have been worth about a third less per game. The power play has covered for some of it. He's taking about half a shot less a night. There is a good sign, with 4 goals in his last 7 games. Utah controls the puck enough to feed him, and it needs him to be a five-on-five threat again."""),
        ("Utah's lines", """Mikhail Sergachev and MacKenzie Weegar tell you everything about this team. They've had 58% of the expected goals in 279 minutes and been outscored 16-10. Nate Schmidt and John Marino have been even better by chances, at 59%, and they're only up 9-8.

Guenther's line with Cooley and Anders Lee has been the most productive one, ahead 11-9 in goals. When Lee has played with Kailer Yamamoto and Barrett Hayton, Utah has had 72% of the expected goals, and the score is 5-5 in 141 minutes. Some of that is the goalies, and some of it is finishing. The Mammoth have had trouble with both.""")],
"ANA": [("Anaheim's lines", """Take away the power play and the Ducks look ordinary. Both lines with 100 minutes together are right around even in chances, and so are the three main pairs. Joel Quenneville hasn't found a trio he trusts for long, either. Alex Killorn, Mikael Granlund and Sennecke lead the forwards at 167 minutes.

LaCombe is the surprise. He has 39 points, and at five-on-five Anaheim gets 43% of the expected goals with him on the ice and has been outscored 36-31. The other name is Leo Carlsson. He has 27 assists, but his shots are down from 2.8 a game to 1.9, and his chances have been worth about a third less. Gauthier can't be the only one shooting. He and Carlsson are up 3-0 in 62 minutes with Anton Wahlberg, who has played only 7 games. It's early, but I'd keep going back to it.""")],
"SEA": [("How long can Montour and Dunn keep this up?", """Montour has 9 goals and Vince Dunn has 8. Take out an empty-netter each and that's 15 goals from two defensemen on about 8 goals' worth of shots. Montour is shooting twice as well as he did last season on fewer shots a night, and 6 of his 9 have come in the last 15 games.

I love watching it, and I wouldn't plan around it. If those two had scored at the rate their shots suggest, Seattle would have about seven fewer goals and a harder time staying at .500."""),
        ("Seattle's lines", """The pairs show it best. Montour and Ryker Evans, and Dunn and Adam Larsson, have combined to outscore teams 46-42 at five-on-five. Their share of the expected goals is 43%. That usually turns around.

Chandler Stephenson has had the hardest time of any forward. The Kraken have been outscored 30-16 with him on the ice, and he has 4 goals after 16 last season. The bright spot was Berkly Catton, who's been out since late November. He had 8 goals in 24 games, Seattle was up 19-12 with him out there, and he has the best on-ice share of any regular. Getting him back would help.""")],
"LAK": [("What the Kings need from Quinton Byfield", """Byfield has 10 goals in 31 games, a slightly better pace than last season, and his chances have been worth more. Most of that jump is the power play, where he's getting nearly twice as many attempts.

The assists have vanished. He had 25 last season and has 5 now while playing the same 20 minutes a night. Some of that is finishing, his own included, since the Kings have been outscored 17-13 with him out there even though they've had 57% of the chances. He's too talented for 15 points at Christmas. Los Angeles needs him driving a second line that scores."""),
        ("The Kings' lines", """The first line doesn't need anything. Panarin, Kempe and Laferriere have outscored teams 24-13 with 61% of the expected goals. Of the 43 trios with at least 150 minutes together, it ranks third by net chances per hour.

Brandt Clarke and Erik Gustafsson have been terrific on the back end at 59%. The drop comes after that, with Drew Doughty and Mikey Anderson outscored 11-6. Kevin Fiala has played only 18 games and missed Tuesday's. His line with Byfield and Mats Zuccarello is up 7-5, so getting him back matters.""")],
}
