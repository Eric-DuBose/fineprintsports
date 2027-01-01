"""Words for the Metropolitan review's pictures. Every dated line was checked against NHL.com or ESPN's transaction log (sources in /mnt/project-files/substack/nhl-2026-review/metropolitan/facts.md)."""
ORDER = ["CAR", "WSH", "NJD", "CBJ", "NYI", "PHI", "PIT", "NYR"]
SHORT = dict(CAR="Carolina", WSH="Washington", NJD="New Jersey", CBJ="Columbus", NYI="NY Islanders", PHI="Philadelphia", PIT="Pittsburgh", NYR="NY Rangers")
COVER = "Regular season, ranked by share of points won"
WRAP = 50
YEAR = dict(
    CAR=[("Apr 14", "Finished 53-22-7, first in the East"), ("May 9", "Swept Philadelphia to start the playoffs 8-0"), ("Jun 14", "Won the Stanley Cup in Las Vegas in Game 6"), ("Oct 17", "Rod Brind'Amour became the team's winningest coach"), ("Nov 21", "Sebastian Aho set the Carolina-era goals record")],
    WSH=[("Mar 5", "Traded John Carlson to Anaheim"), ("Apr 14", "Finished 43-30-9 and missed the playoffs"), ("Jun 23", "Traded for Jordan Kyrou, then Alex Tuch a day later"), ("Oct 5", "Alex Ovechkin said this season is his last"), ("Dec 31", "Fifth straight win, 11-3 in December")],
    NJD=[("Feb 22", "Jack Hughes won Olympic gold for the U.S. in overtime"), ("Apr 16", "Hired Sunny Mehta as general manager"), ("Oct 23", "Traded for Connor Hellebuyck"), ("Dec 12", "Tenth win in a row"), ("Dec 29", "Fifth loss in a row")],
    CBJ=[("Jan 12", "Fired Dean Evason and hired Rick Bowness"), ("Mar 24", "Reached 19-3-4 under Bowness, then finished 2-8-1"), ("Jun 2", "Zach Werenski won the Norris Trophy"), ("Sep 28", "Traded Kirill Marchenko for Matthew Knies"), ("Dec 31", "19-19-2, sixth in the division")],
    NYI=[("Mar 6", "Traded for Brayden Schenn"), ("Apr 5", "Fired Patrick Roy with four games left, hired Peter DeBoer"), ("Apr 14", "Finished 43-34-5 and missed the playoffs"), ("May 13", "Matthew Schaefer won the Calder Trophy"), ("Dec 21", "Lost Bo Horvat for four to six weeks")],
    PHI=[("Mar 1", "Started a 16-6-1 run to the playoffs"), ("Apr 29", "Beat Pittsburgh in Game 6 on Cam York's overtime goal"), ("May 9", "Swept by Carolina in the second round"), ("Jul 9", "Anaheim matched the offer sheet for Leo Carlsson"), ("Oct 15", "Fell to 0-6-3 to start the season")],
    PIT=[("Jan 31", "Finished January 11-2-2"), ("Apr 29", "Lost to Philadelphia in the first round"), ("Jul 15", "33-goal scorer Anthony Mantha signed with New Jersey"), ("Nov 25", "Fifth straight loss"), ("Dec 31", "15-22-3, last in the division")],
    NYR=[("Jan 16", "Chris Drury told fans a retool was coming"), ("Feb 4", "Traded Artemi Panarin to Los Angeles"), ("Jun 26", "Traded for Pavel Dorofeyev"), ("Oct 10", "Lost Igor Shesterkin for the season"), ("Dec 31", "Fourth straight win, third in the division")])


def players(R):
    def s(t, n, pos=None): return next(x for x in R[t]["skaters"] if x["n"] == n and (pos is None or x["pos"] == pos))
    sub = lambda x: f'<br><span style="font:500 16px Inter;color:#6B6257">{x}</span>'
    line = lambda h: f"{h['g']}-{h['a']}-{h['p']}" + sub(f"{h['gp']} games")
    def row(t, n, full, what, tone, pos=None): x = s(t, n, pos); return (full, what, line(x["late"]), line(x["now"]), tone)
    g = next(x for x in R["WSH"]["goalies"] if x["n"] == "L. Thompson"); sv = lambda h: f"{h['gsax']:+.1f}" + sub(f"{h['gp']} games")
    return dict(CAR=row("CAR", "L. Stankoven", "Logan Stankoven", "Goals-assists-points", "up"), WSH=("Logan Thompson", "Goals saved", sv(g["late"]), sv(g["now"]), "down"), NJD=row("NJD", "J. Hughes", "Jack Hughes", "Goals-assists-points", "flat", "C"),
                CBJ=row("CBJ", "K. Johnson", "Kent Johnson", "Goals-assists-points", "up"), NYI=row("NYI", "M. Schaefer", "Matthew Schaefer", "Goals-assists-points", "up"), PHI=row("PHI", "P. Martone", "Porter Martone", "Goals-assists-points", "down"),
                PIT=row("PIT", "E. Chinakhov", "Egor Chinakhov", "Goals-assists-points", "down"), NYR=row("NYR", "A. Lafrenière", "Alexis Lafrenière", "Goals-assists-points", "up"))
