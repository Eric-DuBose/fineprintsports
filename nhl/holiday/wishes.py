"""One thing to celebrate and one wish for each NHL team (Eric, Dec 22 2026: mostly positive, by division in standings order, no ranking).

Each line is written from the numbers in facts.py and carries its own test. If a result changes a number, the number updates; if it
breaks the claim ("best in the NHL"), wishes() stops and names the team, so a stale line can't reach a graphic.
Facts from outside the feed: Winter Classic Dec 31 in Salt Lake City, Utah hosts (NHL.com); last Saddledome season (Flames, NHL.com);
Rantanen out with a hand injury (ESPN, Dec 20); Bedard shoulder surgery Nov 23, about four months (Blackhawks' doctor, via Second City
Hockey); Sorokin out (ESPN injury report, Dec 22); Cole Hutson a rookie (Inside the Rink, Dec 13).
"""
o = lambda n: f"{n}{'th' if 10 < n % 100 < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"
R = lambda t: "-".join(str(x) for x in (t if t[2] else t[:2]))          # 11-4-3, or 6-10 when nothing was lost past regulation
P60 = lambda t: f"{t[0]}-{t[2]}"                                         # record past regulation: every loss there is an overtime loss
SV = lambda x: f"{x:.3f}".lstrip("0")
top = lambda t: next(iter(t["sk"]))
N = lambda n: {5: "Five", 6: "Six", 7: "Seven"}[n]


def tied(F, part):
    """'tied for 3rd' or '4th' among every skater in the league, for goals (g) or points (p)."""
    return lambda x: ("tied for " if sum(y[part] == x[part] for v in F.values() for y in v["raw"]["sk"].values()) > 1 else "") + o(x[part + "r"])

W = {
 "OTT": (lambda t, s, g: (f"Linus Ullmark's NHL-best {SV(g['L. Ullmark']['pct'])} save percentage", g["L. Ullmark"]["r"] == 1),
         lambda t, s, g: (f"A power play that scores. It's last at {t['pp']:.1f}%.", t["ppr"] == 32)),
 "FLA": (lambda t, s, g: (f"Brady and Matthew Tkachuk: {s['B. Tkachuk']['p'] + s['M. Tkachuk']['p']} points together", True),
         lambda t, s, g: (f"Overtime wins. They're {P60(t['past60'])} past regulation.", t["past60"][0] < t["past60"][2])),
 "TBL": (lambda t, s, g: (f"Nikita Kucherov's {s['N. Kucherov']['p']} points in {s['N. Kucherov']['gp']} games", s["N. Kucherov"]["p"] > s["N. Kucherov"]["gp"]),
         lambda t, s, g: (f"More goals from Brayden Point, who has {s['B. Point']['g']}", s["B. Point"]["g"] <= 9)),
 "MTL": (lambda t, s, g: (f"A road record of {R(t['road'])}", t["road"][0] >= 11),
         lambda t, s, g: (f"More wins at home, where they're {R(t['home'])}", t["home"][0] < t["home"][1])),
 "BUF": (lambda t, s, g: (f"{N(t['run'])} straight wins going into the break", t["won"] and t["run"] in (5, 6, 7)),
         lambda t, s, g: (f"A better power play. It's {o(t['ppr'])} at {t['pp']:.1f}%.", t["ppr"] >= 28)),
 "BOS": (lambda t, s, g: (f"David Pastrnak's {s['D. Pastrnak']['p']} points in {s['D. Pastrnak']['gp']} games", s["D. Pastrnak"]["p"] > s["D. Pastrnak"]["gp"]),
         lambda t, s, g: (f"A better January. They're {R(t['l10'])} in their last 10.", t["l10"][0] <= 4)),
 "DET": (lambda t, s, g: (f"Lucas Raymond's {s['L. Raymond']['p']} points in {s['L. Raymond']['gp']} games", top(t) == "L. Raymond"),
         lambda t, s, g: (f"More goals. They're {o(t['gfr'])} at {t['gf']:.2f} a game.", t["gfr"] >= 28)),
 "TOR": (lambda t, s, g: (f"Auston Matthews leads the team with {s['A. Matthews']['p']} points", top(t) == "A. Matthews"),
         lambda t, s, g: (f"Better nights at home, where they're {R(t['home'])}", t["home"][1] >= 14)),
 "CAR": (lambda t, s, g: (f"The fewest goals allowed in the NHL, {t['ga']:.2f} a game", t["gar"] == 1),
         lambda t, s, g: (f"More overtime wins. They're only {P60(t['past60'])} past regulation.", t["past60"][0] <= t["past60"][2] + 1)),
 "NJD": (lambda t, s, g: (f"Jack Hughes has {s['J. Hughes']['p']} points in {s['J. Hughes']['gp']} games", top(t) == "J. Hughes"),
         lambda t, s, g: (f"A better penalty kill. It's {o(t['pkr'])} at {t['pk']:.1f}%.", t["pkr"] >= 22)),
 "NYI": (lambda t, s, g: (f"Matthew Schaefer, 19, leads them with {s['M. Schaefer']['p']} points", top(t) == "M. Schaefer"),
         lambda t, s, g: (f"Ilya Sorokin back soon. He stops {100 * g['I. Sorokin']['pct']:.1f}% of shots.", g["I. Sorokin"]["r"] <= 5)),
 "NYR": (lambda t, s, g: (f"Alexis Lafrenière's team-high {s['A. Lafrenière']['g']} goals", s["A. Lafrenière"]["g"] == max(x["g"] for x in s.values())),
         lambda t, s, g: (f"More road wins. They're {R(t['road'])} away from home.", t["road"][0] < t["road"][1])),
 "WSH": (lambda t, s, g: (f"Rookie Cole Hutson leads them with {s['C. Hutson']['p']} points", top(t) == "C. Hutson"),
         lambda t, s, g: (f"More goals from Alex Ovechkin, who has {s['A. Ovechkin']['g']}", s["A. Ovechkin"]["g"] <= 5)),
 "PHI": (lambda t, s, g: (f"Matvei Michkov's {s['M. Michkov']['g']} goals, most on the team", s["M. Michkov"]["g"] == max(x["g"] for x in s.values())),
         lambda t, s, g: (f"More close wins. They're {R(t['one'])} in one-goal games.", t["one"][0] < t["one"][1])),
 "CBJ": (lambda t, s, g: (f"A {P60(t['past60'])} record past regulation", t["past60"][0] >= 9),
         lambda t, s, g: (f"More wins in 60 minutes. They have only {t['rw']}.", t["rw"] <= 10)),
 "PIT": (lambda t, s, g: (f"Crosby and Malkin, still going: {s['S. Crosby']['p'] + s['E. Malkin']['p']} points together", True),
         lambda t, s, g: (f"Fewer goals against. They allow {t['ga']:.2f} a game, {o(t['gar'])}.", t["gar"] >= 22)),
 "MIN": (lambda t, s, g: (f"Kirill Kaprizov's {s['K. Kaprizov']['p']} points, {t['tp'](s['K. Kaprizov'])} in the NHL", s["K. Kaprizov"]["pr"] <= 6),
         lambda t, s, g: (f"Better overtimes. They're {P60(t['past60'])} past regulation.", t["past60"][0] < t["past60"][2])),
 "COL": (lambda t, s, g: (f"Artturi Lehkonen's {s['A. Lehkonen']['g']} goals, {t['tg'](s['A. Lehkonen'])} in the NHL", s["A. Lehkonen"]["gr"] <= 10),
         lambda t, s, g: (f"A healthy Nathan MacKinnon, who missed {t['w'] + t['l'] + t['otl'] - s['N. MacKinnon']['gp']} games", True)),
 "NSH": (lambda t, s, g: (f"The NHL's best penalty kill at {t['pk']:.1f}%", t["pkr"] == 1),
         lambda t, s, g: ("Younger scorers. Their top four are all 32 or older.", set(list(s)[:4]) == {"F. Forsberg", "S. Stamkos", "R. Josi", "R. O'Reilly"})),
 "UTA": (lambda t, s, g: ("Hosting the Winter Classic on New Year's Eve", True),
         lambda t, s, g: (f"More road wins. They're {R(t['road'])} away from Utah.", t["road"][0] < t["road"][1])),
 "DAL": (lambda t, s, g: (f"Jason Robertson's {s['J. Robertson']['p']} points in {s['J. Robertson']['gp']} games", top(t) == "J. Robertson"),
         lambda t, s, g: ("A quick recovery for Mikko Rantanen's injured hand", True)),
 "STL": (lambda t, s, g: (f"Jimmy Snuggerud's team-high {s['J. Snuggerud']['g']} goals", s["J. Snuggerud"]["g"] == max(x["g"] for x in s.values())),
         lambda t, s, g: (f"A rebound for Jordan Binnington, stopping {100 * g['J. Binnington']['pct']:.1f}%", g["J. Binnington"]["pct"] < .870)),
 "WPG": (lambda t, s, g: (f"Kyle Connor's {s['K. Connor']['g']} goals, {t['tg'](s['K. Connor'])} in the NHL", s["K. Connor"]["gr"] <= 5),
         lambda t, s, g: (f"A better penalty kill. It's {o(t['pkr'])} at {t['pk']:.1f}%.", t["pkr"] >= 20)),
 "CHI": (lambda t, s, g: (f"Roman Kantserov's team-high {s['R. Kantserov']['g']} goals", s["R. Kantserov"]["g"] == max(x["g"] for x in s.values())),
         lambda t, s, g: (f"Connor Bedard healthy. He had {s['C. Bedard']['p']} points in {s['C. Bedard']['gp']} games.", s["C. Bedard"]["gp"] == 15)),
 "EDM": (lambda t, s, g: (f"Connor McDavid's {s['C. McDavid']['p']} points in {s['C. McDavid']['gp']} games", s["C. McDavid"]["pr"] == 1),
         lambda t, s, g: (f"200 points for McDavid, who is on pace for {84 * s['C. McDavid']['p'] / s['C. McDavid']['gp']:.0f}", s["C. McDavid"]["gp"] == t["w"] + t["l"] + t["otl"])),
 "VGK": (lambda t, s, g: (f"Jack Eichel and Mitch Marner: {s['J. Eichel']['p'] + s['M. Marner']['p']} points together", True),
         lambda t, s, g: (f"Overtime wins. They're {P60(t['past60'])} past regulation.", t["past60"][0] < t["past60"][2])),
 "SJS": (lambda t, s, g: (f"Macklin Celebrini, 20, has {s['M. Celebrini']['p']} points in {s['M. Celebrini']['gp']} games", top(t) == "M. Celebrini"),
         lambda t, s, g: (f"A better penalty kill. It's {o(t['pkr'])} at {t['pk']:.1f}%.", t["pkr"] >= 28)),
 "SEA": (lambda t, s, g: (f"The No. {t['gfr']} offense in the NHL at {t['gf']:.2f} goals a game", t["gfr"] <= 10),
         lambda t, s, g: (f"Fewer goals against. They allow {t['ga']:.2f} a game, {o(t['gar'])}.", t["gar"] >= 24)),
 "ANA": (lambda t, s, g: (f"The NHL's best power play at {t['pp']:.1f}%", t["ppr"] == 1),
         lambda t, s, g: (f"More saves. Lukas Dostal is stopping {100 * g['L. Dostal']['pct']:.1f}% of shots.", g["L. Dostal"]["pct"] < .875)),
 "CGY": (lambda t, s, g: ("One last season at the Saddledome, home since 1983", True),
         lambda t, s, g: (f"More goals. Their {t['gf']:.2f} a game is last in the NHL.", t["gfr"] == 32)),
 "LAK": (lambda t, s, g: (f"Artemi Panarin's {s['A. Panarin']['p']} points in {s['A. Panarin']['gp']} games", top(t) == "A. Panarin"),
         lambda t, s, g: (f"More home wins. They're {R(t['home'])} in Los Angeles.", t["home"][0] < t["home"][1])),
 "VAN": (lambda t, s, g: ("A 5-1 win over Utah going into the break", t["last"] == ("UTA", "2026-12-21", 5, 1)),
         lambda t, s, g: (f"A better penalty kill. It's last at {t['pk']:.1f}%.", t["pkr"] == 32)),
}


def wishes(F, strict=True):
    """[(team, name, division, record, celebrate, wish)] in division standings order."""
    out, bad = [], []
    for k in F: F[k]["raw"].update(tg=tied(F, "g"), tp=tied(F, "p"))
    for k, v in F.items():
        lines = []
        for part, f in zip(("celebrate", "wish"), W[k]):
            text, ok = f(v["raw"], v["raw"]["sk"], v["raw"]["gk"])
            if not ok: bad.append(f"{k} {part}: no longer true -> {text}")
            lines.append(text)
        out.append((k, v["name"], v["division"], v["record"], *lines))
    if bad and strict: raise SystemExit("Rewrite these before rendering:\n  " + "\n  ".join(bad))
    for b in bad: print("STALE", b)
    return out


if __name__ == "__main__":
    import sys, facts
    for x in wishes(facts.facts(sys.argv[1]), strict=False): print(*x, sep=" | ")
