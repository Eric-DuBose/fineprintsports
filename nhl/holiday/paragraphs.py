"""The long version of the NHL Christmas wishes: a paragraph per team (Eric, Dec 22 2026: "a moderately nice paragraph on every team").

    python3 nhl/holiday/paragraphs.py 2026-12-22     # out/holiday/nhl_wishes_article_<date>.md

Numbers in [brackets] are filled from facts.py: [p Name] points, [g Name] goals, [a Name] assists, [gp Name] games, [sv Name] save %, [w Name] wins,
[home] [road] [l10] [one] records, [past] past regulation, [pp]/[ppr] value/rank (also pk, gf, ga), [up] points vs last season at this stage.
Reread every line after a refresh: a number updates itself, a claim around it does not. wishes.py tests the main claims.
Outside the feed: sources listed in wishes.py, plus Shesterkin out for the season (Forever Blueshirts), and USA TODAY's Dec 21 rankings
(MacKinnon's timeline, Horvat, Bowness, McCann, Huberdeau, Hedman at forward, the Larkin and McMichael trades).
"""
import pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import facts, wishes as WI   # noqa: E402

FULL = dict(OTT="Ottawa Senators", FLA="Florida Panthers", TBL="Tampa Bay Lightning", MTL="Montreal Canadiens", BUF="Buffalo Sabres", BOS="Boston Bruins", DET="Detroit Red Wings", TOR="Toronto Maple Leafs",
            CAR="Carolina Hurricanes", NJD="New Jersey Devils", NYI="New York Islanders", NYR="New York Rangers", WSH="Washington Capitals", PHI="Philadelphia Flyers", CBJ="Columbus Blue Jackets", PIT="Pittsburgh Penguins",
            MIN="Minnesota Wild", COL="Colorado Avalanche", NSH="Nashville Predators", UTA="Utah Mammoth", DAL="Dallas Stars", STL="St. Louis Blues", WPG="Winnipeg Jets", CHI="Chicago Blackhawks",
            EDM="Edmonton Oilers", VGK="Vegas Golden Knights", SJS="San Jose Sharks", SEA="Seattle Kraken", ANA="Anaheim Ducks", CGY="Calgary Flames", LAK="Los Angeles Kings", VAN="Vancouver Canucks")

T = {
"OTT": "First place in the Atlantic is a pretty good present, and Linus Ullmark wrapped most of it. He's stopping [sv Ullmark]% of shots, the best rate in the NHL, and he already has [w Ullmark] wins. Tim Stützle leads the way up front with [g Stützle] goals, and the Senators are [one] in one-goal games. What they need is a power play. It scores [pp]% of the time, dead last in the league, and a first-place team can't carry that into April.",
"FLA": "The Tkachuk brothers finally play for the same team, and it's as fun as it sounds. Matthew has [p M. Tkachuk] points in [gp M. Tkachuk] games and Brady has [g B. Tkachuk] goals in his first season in Florida. Aleksander Barkov is back too, after missing all of last season. My wish for the Panthers is a few more overtime wins. They're [past] past regulation, and those lost points are part of the gap between them and Ottawa.",
"TBL": "Nikita Kucherov has [p Kucherov] points in [gp Kucherov] games, and Jake Guentzel has matched him with a team-high [g Guentzel] goals. That's kept Tampa Bay in third through a run of injuries up front so bad that Victor Hedman has been playing forward. Brandon Hagel, Conor Geekie and Pontus Holmberg are all on injured reserve. Santa can start by getting Hagel back, then get Brayden Point going. Point has [g Point] goals in [gp Point] games, and this team is a lot scarier when he's finishing.",
"MTL": "Montreal has been a great road team at [road], and Dylan Larkin has found his game since the big trade from Detroit. Lane Hutson keeps driving the offense from the back end with [a L. Hutson] assists, and young Jacob Fowler is stopping [sv Fowler]% of shots. Now they need to win at home, where they're [home]. A better power play would help. With Hutson, Nick Suzuki and Cole Caufield around, [pp]% makes no sense to me.",
"BUF": "The Sabres won six straight to climb into a playoff spot, and the kids are a big part of it. Zach Benson has [p Benson] points in [gp Benson] games after finishing last season with 43. Tage Thompson has [g Thompson] goals and Jack Quinn has [g Quinn]. The wish is a power play that keeps up with them. It's [ppr] in the league at [pp]%, which is strange for a team with this much shooting talent.",
"BOS": "David Pastrnak is still one of the best shows in hockey, with [p Pastrnak] points in [gp Pastrnak] games, and Michael DiPietro has been terrific in a backup role, stopping [sv DiPietro]% of shots. December has been rough. The Bruins are [l10] in their last 10, Jeremy Swayman is at [sv Swayman]%, and Hampus Lindholm, Elias Lindholm and Nikita Zadorov are all on injured reserve. A healthier blue line and a better month from Swayman would do a lot for this team in January.",
"DET": "It's been a long fall in Detroit, but Lucas Raymond has been worth the ticket with [p Raymond] points in [gp Raymond] games. The feel-good story is Michal Postava, the rookie goalie who came up in December and has stopped [sv Postava]% of the shots he's seen. The Red Wings need goals. They score [gf] a game, [gfr] in the league, and Alex DeBrincat has [g DeBrincat] after getting 41 last season. One hot month from him would change the mood.",
"TOR": "Leafs fans could use some cheer, so here it is: Auston Matthews leads the team with [p Matthews] points, rookie Gavin McKenna already has [p McKenna], and Anthony Stolarz is stopping [sv Stolarz]% of shots. Sergei Bobrovsky, at [sv Bobrovsky]%, hasn't been the answer behind him. I'd love for that building to be fun again. Toronto is [home] at home, and nobody should have to pay those prices for that.",
"CAR": "Carolina might be the best team in hockey. The Hurricanes allow [ga] goals a game, fewest in the league, and they score the most too, at [gf]. Sebastian Aho has [p Aho] points and Pyotr Kochetkov has [w Kochetkov] wins in [gp Kochetkov] games. There isn't much to ask for. They're a pretty ordinary [past] past regulation, so a few overtime wins would be nice. The real wish in Raleigh is for all of this to hold up in the spring.",
"NJD": "The Devils got their present in October, when they traded for Connor Hellebuyck. He has [w Hellebuyck] wins in [gp Hellebuyck] games. Add Jack Hughes with [p J. Hughes] points and the No. 2 offense in the league, and New Jersey is [up] points better than it was at this stage last season. They even had a 10-game winning streak. The penalty kill is the soft spot. At [pk]% it ranks [pkr], and that's the kind of thing that costs you a playoff series.",
"NYI": "Matthew Schaefer is 19 years old, he plays defense, and he leads the Islanders in scoring with [p Schaefer] points. That's a gift that lasts a decade. The wish list starts with health. Ilya Sorokin, who is stopping [sv Sorokin]% of shots, is hurt, and Bo Horvat is expected to miss four to six weeks. The Islanders live on close games, [one] when it's decided by a goal, and that's hard to keep up without your goalie and your top center.",
"NYR": "The Rangers lost Igor Shesterkin for the season after six games, and they're still hanging around. Dylan Garand has held up in his place, the penalty kill ranks [pkr], and Alexis Lafrenière leads the team with [g Lafrenière] goals. Adam Fox has [a Fox] assists. They're a good team at Madison Square Garden and a shaky one everywhere else, [road] on the road, so I'd wish them a good long trip in January.",
"WSH": "Cole Hutson is a rookie defenseman, and he leads Washington with [p C. Hutson] points. He gets my early vote for the best story in the league. The new faces are helping too. Alex Tuch has [g Tuch] goals and Boone Jenner has [g Jenner]. Then there's Alex Ovechkin, who is 41 and has [g Ovechkin] goals in [gp Ovechkin] games. I'd love to see one more hot streak, with the whole building on its feet every time he winds up.",
"PHI": "The Flyers lost their first nine games, so being anywhere near the race at Christmas is something to be proud of. A five-game winning streak in December helped. Matvei Michkov leads them with [g Michkov] goals, and nobody else is close. That's also the problem. Philadelphia is [one] in one-goal games, and a second scorer would flip a few of those. Trevor Zegras or Travis Konecny getting hot would do it.",
"CBJ": "Nobody handles extra time like Columbus. The Blue Jackets are [past] past regulation, and they're one of the hottest teams in the East this month. Zach Werenski, as usual, leads them with [p Werenski] points from the blue line. The first wish is for coach Rick Bowness, who has been away from the bench with a health issue, to feel better soon. The hockey wish is to win more of these in 60 minutes.",
"PIT": "Sidney Crosby is 39, Evgeni Malkin is 40, and they have [p Crosby+Malkin] points between them. Erik Karlsson, 36, leads the team with [p Karlsson]. Enjoy every night of it, Pittsburgh. The Penguins have also played their best hockey in December. What they need is some help in their own end, because they allow [ga] goals a game, [gar] in the league. A healthy Malkin and Rickard Rakell would be good stocking stuffers.",
"MIN": "Minnesota has the best 1-2-3 punch in the Central. Kirill Kaprizov has [p Kaprizov] points in [gp Kaprizov] games, Matt Boldy has [p Boldy], and Quinn Hughes has [p Q. Hughes] from the blue line. Jesper Wallstedt has taken over in goal and has [w Wallstedt] wins. The Wild lead the division even though they're [past] past regulation. A few more wins in overtime would go a long way, because those extra points could decide who gets home ice.",
"COL": "Nathan MacKinnon was supposed to miss 12 weeks. He came back in a little more than five and scored twice in his return. He has [p MacKinnon] points in only [gp MacKinnon] games. Artturi Lehkonen has carried the goal scoring with [g Lehkonen], which already matches his total from all of last season. The Avalanche are hard to beat in Denver at [home]. All they need from Santa is a healthy second half from MacKinnon, Cale Makar and Martin Necas.",
"NSH": "Nashville has killed [pk]% of its penalties, the best mark in the league, and the Predators are [up] points ahead of last season's pace. Filip Forsberg, Steven Stamkos, Roman Josi and Ryan O'Reilly are the top four scorers, and all of them are 32 or older. It's great to watch and a little scary to plan around. The wish is for one of the younger guys to join them. Mavrik Bourque, with [p Bourque] points, is the best bet.",
"UTA": "Utah hosts the Winter Classic on New Year's Eve, outdoors in Salt Lake City against Colorado, and I can't think of a better holiday gift for a young fan base. Logan Cooley has [p Cooley] points in [gp Cooley] games, Clayton Keller has [a Keller] assists, and the Mammoth are [one] in one-goal games. They could use a few more saves. Karel Vejmelka is at [sv Vejmelka]%, and Utah is [road] on the road.",
"DAL": "The Stars do almost everything well. The power play ranks [ppr], the penalty kill ranks [pkr], and Jake Oettinger has [w Oettinger] wins. Jason Robertson leads them with [p Robertson] points. Then Mikko Rantanen, who has [p Rantanen] himself, took a teammate's shot off the hand and went on injured reserve. The coach called it pretty serious. So the wish in Dallas is a fast recovery, and for Wyatt Johnston and Roope Hintz to cover for him until then.",
"STL": "Jimmy Snuggerud has [g Snuggerud] goals, as many as he scored all last season, and Robert Thomas has [p Thomas] points in [gp Thomas] games. Joel Hofer has been one of the best goalies in the league at [sv Hofer]%. Four straight wins put the Blues in a playoff spot at the break. The wish is for Jordan Binnington, who is at [sv Binnington]% in [gp Binnington] games. If he gives them ordinary goaltending on Hofer's nights off, they should stay there.",
"WPG": "Kyle Connor has [g Connor] goals, Mark Scheifele has [p Scheifele] points, and the Jets are [up] points better than they were at this time last year. They did that after trading Connor Hellebuyck to New Jersey in October. Stuart Skinner and Nico Daws have split the net and kept them in games. The penalty kill is where they need help. It ranks [pkr] at [pk]%, and Winnipeg plays too many tight games to give those goals away.",
"CHI": "Patrick Kane is back in a Blackhawks sweater, and he had [p P. Kane] points in [gp P. Kane] games before he got hurt in November. Rookie Roman Kantserov leads the team with [g Kantserov] goals and Frank Nazar has [g Nazar]. Every Chicago fan has the same wish. Connor Bedard had [p Bedard] points in [gp Bedard] games before shoulder surgery in November, with a recovery of about four months. Get him healthy, take all the time he needs, and next Christmas looks a lot better.",
"EDM": "The top three scorers in the NHL all play for Edmonton. Connor McDavid has [p McDavid] points in [gp McDavid] games, Leon Draisaitl has [p Draisaitl] with a league-leading [g Draisaitl] goals, and Evan Bouchard has [p Bouchard] as a defenseman. Devon Levi has settled the net with [w Levi] wins, and the Oilers are [l10] in their last 10. This wish is just for fun. McDavid is on pace for [pace McDavid] points, and only Wayne Gretzky has ever reached 200. Go get it.",
"VGK": "Jack Eichel and Mitch Marner have [p Eichel+Marner] points between them, and captain Mark Stone is healthy again with [p Stone] points in [gp Stone] games. Rookie Trevor Connelly has added [p Connelly]. Put that group on a power play and it scores [pp]% of the time, [ppr] in the league. Overtime is the strange part. Vegas is [past] past regulation, even with all that skill on the ice at 3-on-3. Those are points they'll want back in April.",
"SJS": "Macklin Celebrini is 20 and has [p Celebrini] points in [gp Celebrini] games. Rookie Ivar Stenberg has [p Stenberg] and Will Smith has [p Smith]. San Jose is going to be a problem for a long time. The Sharks are also [one] in one-goal games, which is how a team that allows this many goals stays in the race. The penalty kill has to get better. It ranks [pkr] at [pk]%, and with Yaroslav Askarov hurt, the goalies need the help.",
"SEA": "The Kraken can score. They're [gfr] in the league at [gf] goals a game, with Jordan Eberle and Matty Beniers leading the way ([p Eberle] and [p Beniers] points), and Jared McCann is back after nearly two months out. Keeping the puck out is another story. They allow [ga] a game, [gar] in the league, and they're [past] past regulation. Clean up either one and Seattle has a real shot at third place in the Pacific.",
"ANA": "Anaheim has the best power play in hockey at [pp]%, and Cutter Gauthier has [g Gauthier] goals, second in the NHL. Beckett Sennecke has [p Sennecke] points in [gp Sennecke] games. The kids are a blast. The Ducks just can't get a save right now. Lukas Dostal is at [sv Dostal]%, and he's a much better goalie than that. If he finds his game over the break, Anaheim goes from fun to dangerous in a hurry.",
"CGY": "This is the last Christmas for the Saddledome, home of the Flames since 1983. Take the kids, look up at that roof, and enjoy it. On the ice, Joel Farabee leads the team with [p Farabee] points, the penalty kill ranks [pkr], and Jonathan Huberdeau is back from hip surgery. Calgary needs goals. The Flames score [gf] a game, fewest in the league. A few loud nights before the old barn closes would be a good way to say goodbye.",
"LAK": "Artemi Panarin has been everything the Kings hoped for, with [p Panarin] points in [gp Panarin] games. Alex Laferriere has jumped to the top line, leads the team with [g Laferriere] goals, and had a hat trick on December 19. The Kings could use some home wins. Los Angeles is [home] at home, which is a tough thing to ask fans to sit through. Quinton Byfield breaking out in the second half would fix a lot of it.",
"VAN": "It's been a hard year in Vancouver, so the 5-1 win over Utah right before the break was a nice little gift. Jonathan Lekkerimäki leads the team with [g Lekkerimäki] goals after scoring two all of last season, and Brock Boeser has [p Boeser] points. The penalty kill is at [pk]%, last in the league, and it has cost them all year. The bigger wish comes in the spring: the first pick in the draft. This fan base has earned some good news.",
}


def fill(text, t):
    r = t["raw"]
    def one(kind, name):
        pool = r["gk"] if kind in ("sv", "w") else {**r["gk"], **r["sk"]} if kind == "gp" else r["sk"]
        hit = [v for k, v in pool.items() if k == name or k.split(". ", 1)[-1] == name]
        if len(hit) != 1: raise SystemExit(f"{t['name']}: {len(hit)} matches for {name}")
        return hit[0]
    def sub(m):
        k, _, n = m.group(1).partition(" ")
        if k == "p" and "+" in n: return str(sum(one("p", x)["p"] for x in n.split("+")))
        if k in ("p", "g", "a", "gp", "w"): return str(one(k, n)[k])
        if k == "pace": return f"{84 * one('p', n)['p'] / one('p', n)['gp']:.0f}"
        if k == "sv": return f"{100 * one('sv', n)['pct']:.1f}"
        if k == "past": return WI.P60(r["past60"])
        if k in ("home", "road", "l10", "one"): return WI.R(r[k])
        if k in ("ppr", "pkr", "gfr", "gar"): return WI.o(r[k])
        if k in ("pp", "pk"): return f"{r[k]:.1f}"
        if k in ("gf", "ga"): return f"{r[k]:.2f}"
        if k == "up": return str(t["pts"] - t["pts_last_year_same_gp"])
        raise SystemExit(f"unknown token {m.group(0)}")
    return re.sub(r"\[([^\]]+)\]", sub, text)


def article(F):
    out, d = [], None
    for k, t in F.items():
        if t["division"] != d: d = t["division"]; out.append(f"## {d} Division")
        out += [f"### {FULL[k]} ({t['record']})", fill(T[k], t)]
    return "\n\n".join(out) + "\n"


if __name__ == "__main__":
    day = sys.argv[1]; F = facts.facts(day); WI.wishes(F, strict=False); a = article(F)
    p = facts.ROOT / f"out/holiday/nhl_wishes_article_{day}.md"; p.write_text(a); print(a)
