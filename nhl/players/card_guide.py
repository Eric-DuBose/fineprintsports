"""The page that goes with a rating card: every line on it, what it counts, in the same six blocks and order. Eric asked for it on Dec 30 2026 ("I need a description of everything here. Context.").

rating_card.py --guide draws it next to the card. {braces} are the player's own totals, filled in from the same tables as the card.
"""
SKATER = dict(
    att60="Shots on goal plus misses. Blocked shots don't count. He has {shots}, {shots_gp:.1f} a game.",
    qual="The odds his typical shot goes in, from where and how he takes it. Shooting % is what did go in: {g} goals on {sog} shots on goal, {shpct:.1f}%.",
    ixg60="What an average shooter would score on those same shots. {ixg:.1f} this season.",
    gx60="His goals with a goalie in the net, {gne} this season. {empty}",
    fin="Goals minus expected goals, the two lines above. {gne} scored, {ixg:.1f} expected.",
    a160="The last pass before the goal. {a1} this season.",
    a260="The pass before that one. {a2} this season.",
    linexg60="Goals his teammates should score on their own 5-on-5 shots while he's out there, all four skaters together. A typical {one} is at {usual:.2f}.",
    lift60="How many more expected goals those teammates get next to him than away from him. Over his season so far that is {lift:+.1f} goals.",
    ptshare="When his team scores with him on the ice, how often he has a goal or an assist on it.",
    g5="His goals at 5-on-5.", a5="His last passes before a goal at 5-on-5.",
    mine5="Of his goals and first assists, the share that came at 5-on-5. A low number usually means the power play does the rest.",
    xgs="Add up both teams' expected goals while he's on the ice. This is his team's slice. 50% is even.",
    evtoi="5-on-5 minutes he plays a game.",
    xgf60="Expected goals his team creates with him on the ice.", xga60="Expected goals the other team creates with him on the ice.",
    ppg60="His power-play goals.", ppa160="His last passes before a power-play goal.", ppix60="What an average shooter would score on his power-play shots.",
    pptoi="Power-play minutes he plays a game.", ppshare="How much of his team's power-play time he's on the ice for.",
    pktoi="Penalty-kill minutes he plays a game.", pkshare="How much of his team's penalty-kill time he's on the ice for.",
    pkxa60="Expected goals the other power play creates against him.", pkga60="Goals the other power play scores with him out there.", pkxf60="Expected goals his team creates while short-handed with him out there.",
    speed="His fastest sprint this season.", bursts="How many times he has topped 20 mph this season.", shot="How hard his average shot travels.",
    miles60="Miles he skates per 60 minutes at even strength.", oz="How much of his ice time the puck spends in the attacking end.",
    otk60="Pucks he takes from an opponent in the attacking end.", dtk60="Pucks he takes from an opponent in his own end.",
    ogive60="Times he hands it over in the attacking end. Players who carry it a lot do this more.", dgive60="Times he hands it over in his own end, where it hurts most.",
    fhit60="Hits he throws in the attacking end, trying to win the puck back.",
    pd60="Minor penalties other players take on him.", pt60="Minor penalties he takes.", blk60="Shots he blocks.", hit60="Hits he throws.", hitt60="Hits he takes.",
    hqa60="The other team's best chances with him on the ice at 5-on-5.", sa60="Shots on goal against with him on the ice at 5-on-5.", ga60="Goals against with him on the ice at 5-on-5.")
GOALIE = dict(
    gsae60="Goals he stops beyond what an average goalie would, per 60 minutes.", hqsv="Save percentage on the most dangerous shots.", svp="Shots on goal he stops, all of them.",
    ev="Goals saved beyond average at 5-on-5, per 100 shots.", pksv="Save percentage while his team is short-handed.",
    good="Starts where he allowed fewer goals than expected.", bad="Starts where he allowed at least 1.5 more goals than expected.", steal="Starts where he allowed at least 1.5 fewer goals than expected.",
    starts="Games he started.", gaa="Goals he allows per 60 minutes.", sa60="Shots on goal he faces.", xga60="Goals an average goalie would allow on his shots, per 60 minutes.",
    xgps="The odds an average shot on goal against him goes in.", reb60="Rebound shots he faces per 60 minutes.", gp="Games he has played in.")
UNIT = {"Shooting": "per 60 minutes", "Setting up teammates": "per 60 minutes", "Five-on-five": "per 60 at 5-on-5", "Power play": "per 60 power-play minutes", "Penalty kill": "per 60 penalty-kill minutes", "Puck pressure": "per 60 minutes", "Skating and shot speed": "NHL tracking",
        "Body and discipline": "per 60 minutes", "Blue-line offense": "per 60 minutes", "Own end": "per 60 minutes"}      # printed beside the block's name; percents and ice time read on their own
TOP = [[("The colored box", "His percentile. 93 means he beats 93% of the {n} {group} with 200 or more minutes at 5-on-5. Darker is better. Outlined is neither."),
        ("Per 60 minutes", "What he does in 60 minutes of his own ice time, so players with different ice time compare fairly. He plays {toi} a game, so his per-game number is about {share}% of it.")],
       [("How he rates", "Goals he adds over a full season against an average player, one box for each part. Several seasons count, recent games most."),
        ("Overall", "Ranked by wins: the parts added up, plus credit for the ice time he takes from a spare player."),
        ("Expected goals", "Every shot gets odds of going in from its spot, its type and the play before it. Add the odds and you get expected goals.")],
       [("Offense and defense", "Chances his team creates and gives up with him out there, given who else is on the ice."),
        ("Passing and finishing", "Goals beyond those chances. Passing comes from how often he gets assists, finishing from how often he beats the odds on his own shots, over several seasons and all situations. Passes that create better chances count in Offense."),
        ("Transition", "Shots for and against that come 15 seconds or less after the puck was last recorded outside the attacking end. It leans on his box score and is our roughest number, so it shows a third of the league, not a rank."),
        ("Special teams and penalties", "What he adds on the power play and penalty kill, and penalties drawn minus taken.")]]
GOALIE_TOP = [[("The colored box", "His percentile. 93 means he beats 93% of the {n} goalies with 10 or more games. Darker is better. Outlined is neither.")],
              [("Where he stops them", "Save percentage from each spot. Rebounds and Everything but top chances are goals saved per 100 shots."), ("Goal support", "Goals his team scores in his games, on average.")],
              [("Expected goals", "Every shot gets odds of going in from its spot, its type and the play before it. Goals saved compares him with those odds.")]]
END = [("Wins above replacement", "Wins he adds in a season over a spare player any team could call up."),
       ("Offense vs defense", "His 5-on-5 percentile on each side of the puck after each season, transition left out."),
       ("Worth vs actual pay", "Worth is what he would earn if cap money followed wins, never more than 20% of the cap. Worth minus paid is free cap space. The last two rows are the same gap, as a share of the cap and in dollars.")]
SAVED = ("Goals saved above expected", "Goals he stopped each season beyond what an average goalie would on the same shots.")

# What a tap on a box, or on a number in the season line, says on the live cards (site and app). "all" is Overall, for skaters and then goalies.
WORDS = dict(
    all=["Ranked by wins: the parts added up, plus credit for the ice time he takes from a spare player. Several seasons count, recent games most.", "Ranked by the wins he adds in a season over a spare goalie any team could call up."],
    part={
        "offense": "Chances his team creates with him out there, given who else is on the ice.",
        "defense": "Chances his team gives up with him out there, given who else is on the ice. A high number means few.",
        "passing": "Goals beyond those chances that come from how often he gets assists, over several seasons and all situations. Passes that create better chances count in Offense.",
        "finishing": "Goals beyond those chances that come from how often he beats the odds on his own shots, over several seasons.",
        "transition": "Shots for and against that come 15 seconds or less after the puck was last recorded outside the attacking end. It is our roughest number, so it shows a third of the league and no rank.",
        "touch": "Passing and finishing together. For defensemen neither one tells us much about next season on its own, so there is no percentile or rank.",
        "penalties": "Penalties he draws minus penalties he takes.",
        "pp_": "What he adds on the power play.",
        "pk_": "What he adds on the penalty kill.",
    },
    tile={
        "mid": "Save percentage on shots from the high slot and the circles.",
        "inner": "Save percentage on shots from right in front of the net.",
        "long": "Save percentage on shots from the point.",
        "rebgsa": "Goals he saves on rebounds beyond an average goalie, per 100 shots.",
        "easy": "Goals he saves beyond an average goalie, per 100 shots, with the best chances left out.",
    },
    line={
        "g": "Goals this season.",
        "a": "Assists this season.",
        "p": "Goals plus assists.",
        "p60": "Points per 60 minutes of his own ice time.",
        "ixg": "What an average shooter would score on his shots. Empty-net shots are left out.",
        "toi": "Minutes he plays a game.",
        "w": "Wins this season.",
        "so": "Games he finished without allowing a goal.",
        "sv": "Shots he has stopped.",
        "gsae": "Goals he has stopped beyond what an average goalie would on the same shots.",
        "min": "Minutes he has played.",
        "sup": "Goals his team scores in his games, on average.",
    },
)


clock = lambda v: "%d:%02d" % divmod(round(v * 60), 60)


def his(r, att60, a160, lift60, toi, usual, n, group):
    """The totals the texts above fill in. r: his games this season; the rest are the card's own numbers, and usual is the median of linexg60 in his group."""
    s = r[["goals", "assists", "sog", "ixg", "gne"]].sum(); h = r.toi_sec.sum() / 3600; shots, a1, e = round(att60 * h), round(a160 * h), int(s.goals - s.gne)
    return dict(lift=lift60 * r.ev.sum() / 3600, usual=usual, n=n, group=group, one=group[:-1] if group != "defensemen" else "defenseman", toi=clock(toi), share=round(100 * toi / 60), shots=shots, shots_gp=shots / len(r), g=int(s.goals), sog=int(s.sog), shpct=100 * s.goals / max(s.sog, 1), ixg=s.ixg, gne=int(s.gne), a1=a1, a2=int(s.assists) - a1,
                empty="Empty-netters are left out, and he has " + ("none." if not e else f"{e}."))


def page(head, name, blocks, val, facts, G, css, ink, mute, blue):
    """The html. head: the masthead; blocks: the card's own six (or three); val(stat) is the number as the card prints it."""
    T, end = (GOALIE, [END[0], SAVED, END[2]]) if G else (SKATER, END); item = lambda h, t, v="": f'<p><b>{h}{f"<i>{v}</i>" if v else ""}</b>{t.format(**facts)}</p>'
    grid = "".join(f"<div><h3>{h}<span>{'' if G else UNIT.get(h, '')}</span></h3>" + "".join(item(n, T[k], val(k)) for k, n in rows) + "</div>" for h, rows in blocks)
    return f"""<!doctype html><meta charset=utf-8><style>{css}body{{background:#FBF9F5}}h1{{font:800 38px/1.1 Inter;letter-spacing:-.03em;margin:12px 0 14px}}.g{{display:grid;grid-template-columns:repeat(3,350px);justify-content:space-between;row-gap:12px}}
.g p{{font:500 {21 if G else 15.5}px/1.25 Inter;color:{mute};margin:0 0 {20 if G else 6}px}}.g b{{display:flex;justify-content:space-between;font-weight:700;font-size:{22 if G else 16.5}px;color:{ink}}}.g i{{font-style:normal;color:{blue}}}
h3{{font:800 19px/1 Inter;padding-bottom:6px;margin-bottom:7px;border-bottom:3px solid {ink}}}h3 span{{font:500 15px/1 Inter;color:{mute};margin-left:8px}}.t{{margin-bottom:12px}}</style><body>{head}
<h1>{name}'s card, line by line</h1><div class="g t">{"".join("<div>" + "".join(item(*x) for x in c) + "</div>" for c in (GOALIE_TOP if G else TOP))}</div><div class="g">{grid}</div>
<div class="g" style="margin-top:12px;border-top:3px solid {ink};padding-top:10px">{"".join("<div>" + item(*x) + "</div>" for x in end)}</div></body>"""
