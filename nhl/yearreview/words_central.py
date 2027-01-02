"""Words for the Central review's pictures. Dated lines checked against NHL.com, ESPN, TSN or local papers and the league's game results."""
ORDER = ["MIN", "COL", "DAL", "UTA", "NSH", "STL", "WPG", "CHI"]
SHORT = dict(MIN="Minnesota", COL="Colorado", DAL="Dallas", UTA="Utah", NSH="Nashville", STL="St. Louis", WPG="Winnipeg", CHI="Chicago")
COVER = "Regular season, ranked by share of points won"
WRAP = 50
YEAR = dict(
    MIN=[("Apr 30", "Beat Dallas in six, first series win in 11 years"), ("May 13", "Lost Game 5 to Colorado in OT after leading 3-0"), ("Jul 2", "Traded for Blake Coleman and Olli Määttä"), ("Nov 14", "Brock Faber returned from a fractured skull"), ("Dec 31", "25-9-7, first in the division")],
    COL=[("May 26", "Swept by Vegas in the West final"), ("Jun 2", "GM Chris MacFarland left for Nashville"), ("Aug 28", "Cale Makar signed for eight years, $163.2 million"), ("Dec 7", "Won an eighth straight game"), ("Dec 20", "Nathan MacKinnon came back with two goals")],
    DAL=[("Mar 3", "Won a 10th straight game"), ("Apr 30", "Lost to Minnesota in the first round"), ("Jul 1", "Traded Mavrik Bourque to Nashville for picks"), ("Jul 21", "Jason Robertson signed for one year, $12 million"), ("Dec 22", "Lost Robertson, days after Mikko Rantanen")],
    UTA=[("Mar 4", "Traded for MacKenzie Weegar"), ("May 1", "Lost to Vegas in six in Utah's first playoffs"), ("Jul 1", "Traded for Vincent Trocheck, signed Anders Lee"), ("Nov 16", "Lost a sixth straight game"), ("Dec 31", "Beat Colorado 2-1 in the Winter Classic")],
    NSH=[("Jun 2", "Hired Chris MacFarland to run the team"), ("Jun 16", "Traded for Ross Colton, then Jack Drury on Jun 24"), ("Jul 1", "Traded for Mavrik Bourque"), ("Nov 13", "Won a seventh straight game"), ("Dec 31", "21-10-9 with the NHL's best penalty kill")],
    STL=[("Mar 6", "Traded Brayden Schenn and Justin Faulk"), ("Jun 23", "Traded Jordan Kyrou for Connor McMichael"), ("Jun 26", "Traded for Mason McTavish"), ("Sep 3", "Named Robert Thomas captain"), ("Nov 24", "Joel Hofer had taken over as the No. 1 goalie")],
    WPG=[("Jul 15", "Cole Perfetti signed for five years, $30 million"), ("Oct 23", "Traded Connor Hellebuyck to New Jersey"), ("Nov 1", "Lost a ninth straight game"), ("Nov 14", "Mark Scheifele took the team points record"), ("Dec 31", "20-17-5, seventh in the division")],
    CHI=[("Jul 18", "Connor Bedard signed for five years, $75 million"), ("Jul 23", "Patrick Kane came back on a two-year deal"), ("Nov 17", "Lost Bedard to a right shoulder injury"), ("Nov 30", "Won a sixth straight game"), ("Dec 31", "Finished December 2-8")])


def players(R):
    sub = lambda x: f'<br><span style="font:500 16px Inter;color:#6B6257">{x}</span>'
    line = lambda h: f"{h['g']}-{h['a']}-{h['p']}" + sub(f"{h['gp']} games")
    sv = lambda h: f"{h['gsax']:+.1f}" + sub(f"{h['gp']} games")
    def row(t, n, full, tone): x = next(x for x in R[t]["skaters"] if x["n"] == n); return (full, "Goals-assists-points", line(x["late"]), line(x["now"]), tone)
    def goalie(t, n, full, tone): x = next(x for x in R[t]["goalies"] if x["n"] == n); return (full, "Goals saved", sv(x["late"]), sv(x["now"]), tone)
    return dict(MIN=goalie("MIN", "J. Wallstedt", "Jesper Wallstedt", "flat"), COL=row("COL", "A. Lehkonen", "Artturi Lehkonen", "up"), DAL=row("DAL", "W. Johnston", "Wyatt Johnston", "up"), UTA=row("UTA", "L. Cooley", "Logan Cooley", "up"),
                NSH=row("NSH", "S. Stamkos", "Steven Stamkos", "flat"), STL=goalie("STL", "J. Hofer", "Joel Hofer", "flat"), WPG=row("WPG", "C. Perfetti", "Cole Perfetti", "up"), CHI=row("CHI", "F. Nazar", "Frank Nazar", "up"))
