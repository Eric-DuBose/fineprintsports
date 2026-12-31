"""The "whole story" card (Eric approved it, Dec 26 2026): every way the season can end on exactly one IN or OUT line,
grouped by how many of its own games the team wins.

For each win count the lines are conditions that only ever hold when the answer is the same ("Steelers or Patriots win 1
or none"), found on the coin-flip finishes; whatever they don't catch is "Anything else" with the opposite answer. Each
block says whether which game the team wins or loses matters. P is the playoff_paths module.
"""
import numpy as np

CSS = """.bk{background:#fff;border:2px solid #d9d3c4;border-radius:14px;padding:calc(8px*var(--s)) 20px}
.bh{display:flex;align-items:baseline;justify-content:space-between;gap:16px;font-weight:700;font-size:calc(38px*var(--s));border-bottom:2px solid #1a1a1a;padding:2px 0 calc(6px*var(--s))}.bh span{font-weight:400;font-size:calc(24px*var(--s));color:#555;text-align:right}
.ln{display:flex;align-items:center;gap:14px;min-height:calc(72px*var(--s));border-top:1px solid #e6e1d3;font-size:calc(29px*var(--s));line-height:1.22;padding:3px 0}.bh+.ln{border-top:0}.tx{flex:1}.lo{display:flex;gap:6px}.lo .lg{width:calc(46px*var(--s))!important;height:calc(46px*var(--s))!important}
.vd{width:104px;text-align:center;border-radius:10px;font-weight:700;font-size:calc(32px*var(--s));padding:calc(6px*var(--s)) 0;flex:none}.hp{width:92px;text-align:right;font-weight:700;font-size:calc(32px*var(--s));flex:none}
.colh{display:flex;justify-content:flex-end;gap:14px;font-size:22px;color:#555;padding:0 22px;margin-bottom:-6px}"""


def _cover(season, team, lits, val, sel, m, want, need, support):
    """Conjunctions that only ever hold when the answer is `want`, until every such finish is covered."""
    g = season.games
    own = {i for i, x in enumerate(g) if team in (x.home_team, x.away_team)}

    def pack(b):
        b = np.packbits(b)
        return np.pad(b, (0, (-len(b)) % 8)).view(np.uint64)

    def count(a):
        return int(np.bitwise_count(a).sum()) if a.ndim == 1 else np.bitwise_count(a).sum(1)

    def cost(c):   # readable first: fewer conditions, season win counts before single games
        return 1 + 0.6 * (len(c) - 1) + 0.35 * sum(lits[j][0] == "game" and lits[j][1] not in own for j in c)

    L = np.stack([pack(val(l)[sel]) for l in lits])
    pos, neg = pack(m[sel] == want), pack(m[sel] != want)
    everything = np.full_like(pos, ~np.uint64(0))

    def holds(c):
        return np.bitwise_and.reduce(L[list(c)], axis=0) if c else everything

    todo, rules = pos.copy(), []
    while count(todo) >= need and len(rules) < 14:
        beam, best, seen = [()], None, set()
        for _ in range(4):   # up to four conditions to a line
            nxt = []
            for c in beam:
                A = L & holds(c)
                tp, allp, fp = count(A & todo), count(A & pos), count(A & neg)
                for j in np.flatnonzero(tp >= need):
                    j = int(j)
                    k = tuple(sorted(c + (j,)))
                    if j in c or k in seen:
                        continue
                    seen.add(k)
                    if fp[j] == 0:
                        score = tp[j] / cost(k)
                        if allp[j] >= support and (best is None or score > best[0]):
                            best = (score, k)
                    else:
                        nxt.append((tp[j] * (allp[j] / (allp[j] + fp[j])) ** 6 / cost(k), k))
            beam = [k for _, k in sorted(nxt, reverse=True)[:120]]
        if best is None:
            break
        c = list(best[1])
        for j in sorted(c, key=lambda j: -cost((j,))):   # drop any condition the line doesn't need
            rest = [x for x in c if x != j]
            if count(holds(rest) & neg) == 0:
                c = rest
        todo &= ~holds(c)
        rules.append([lits[j] for j in c])
    return rules, count(todo) / max(int(sel.sum()), 1)


def build(P, season, team, X, m, M, mm, fresh=None):
    """The blocks to draw, or None when this team's story can't be told exactly in short lines.
    fresh: (Y, y), finishes the rules were not found on, to check every line against."""
    g, t = season.games, P.S.IX[team]
    N = sum(team in (x.home_team, x.away_team) for x in g)
    if not N:
        return None
    rivals = [o for o, i in P.S.IX.items() if o != team and P.S.CONF_ID[i] == P.S.CONF_ID[t]]
    left = {o: sum(o in (x.home_team, x.away_team) for x in g) for o in rivals}
    lits = []   # ('le', team, k) / ('ge', team, k): games left the team wins; ('game', index, home wins)
    for o in rivals:
        lits += [("le", o, k) for k in range(left[o])] + [("ge", o, k) for k in range(1, left[o] + 1)]
    lits += [("game", i, h) for i in range(len(g)) for h in (True, False)]

    def table(A):
        wins = {o: P._team_wins(season, A, o) for o in rivals + [team]}

        def val(l):
            if l[0] == "game":
                return A[:, l[1]] == l[2]
            return wins[l[1]] <= l[2] if l[0] == "le" else wins[l[1]] >= l[2]
        return wins[team], val

    (xw, xval), (mw, mval) = table(X), table(M)
    yw, yval = table(fresh[0]) if fresh else (None, None)
    need, support = max(P.MIN_SEEN * 2 // 25, 1), P.MIN_SEEN * 3 // 5   # 40 and 300 finishes
    blocks = []
    for n in range(N, -1, -1):
        sel = xw == n
        share = float(m[sel].mean())
        if share in (0, 1):
            blocks.append(dict(n=n, want=bool(share), rules=[], all=True, rare=False, mass=[],
                               rest=float((mw == n).mean())))
            continue
        tries = []
        for want in (True, False):   # list the INs or the OUTs, whichever reads shorter
            rules, miss = _cover(season, team, lits, xval, sel, m, want, need, support)
            tries.append((miss > 0.001, len(rules), miss, want, rules))
        _, _, missed, want, rules = min(tries, key=lambda x: x[:3])
        rest_wrong = 0.0
        if fresh:
            Y, y = fresh
            hit = np.zeros(len(Y), bool)
            for rule in rules:
                a = yw == n
                for l in rule:
                    a &= yval(l)
                hit |= a
            rest = (yw == n) & ~hit
            if hit.any() and (y[hit] != want).mean() > 0.001:
                return None
            rest_wrong = float((y[rest] == want).mean()) if rest.any() else 0.0
        if missed > 0.01 or rest_wrong > 0.01:
            return None
        used, mass = np.zeros(len(M), bool), []
        for rule in rules:   # each finish counts once, on the first line it fits
            a = (mw == n) & ~used
            for l in rule:
                a &= mval(l)
            used |= a
            mass.append(float(a.mean()))
        blocks.append(dict(n=n, want=want, rules=rules, all=False, rare=max(rest_wrong, missed) > 0, mass=mass,
                           rest=float(((mw == n) & ~used).mean())))
    return dict(kind="story", blocks=blocks, left=N)


def rule_text(P, season, team, rule):
    """One rule (conditions that must all hold) in words, plus the teams to show."""
    g, T = season.games, P._t

    def left(o):
        return sum(o in (x.home_team, x.away_team) for x in g)

    def opp(o):
        return [x.away_team if x.home_team == o else x.home_team for x in g if o in (x.home_team, x.away_team)]

    own=[i for i,x in enumerate(g) if team in (x.home_team,x.away_team)]
    teams={}; games=[]
    for l in rule:
        if l[0]=='game': games.append((l[1],l[2]))
        else: teams.setdefault(l[1],{})[l[0]]=l[2]
    parts=[]; logos=[]; used=set()
    for o,c in teams.items():
        n=left(o); le,ge=c.get('le'),c.get('ge')
        mine=[(i,h) for i,h in games if i not in own and o in (g[i].home_team,g[i].away_team)]
        beat=[g[i].away_team if g[i].home_team==o else g[i].home_team for i,h in mine if h==(g[i].home_team==o)]
        lost=[g[i].away_team if g[i].home_team==o else g[i].home_team for i,h in mine if h!=(g[i].home_team==o)]
        used|={i for i,_ in mine}; logos.append(o)
        if le==1 and len(beat)==1 and not lost:
            parts.append(f"{T(o)}’ only win is over {T(beat[0])}"); logos+=beat; continue
        if le is not None and ge==le: s="lose out" if le==0 and n>1 else "lose" if le==0 else f"win exactly {le}"
        elif le==0: s="lose out" if n>1 else f"lose to {T(opp(o)[0])}"
        elif le is not None: s=("lose at least once" if le==n-1 else "win 1 or none" if le==1 else f"win no more than {le}")+(f" and at least {ge}" if ge else "")
        elif ge==n: s="win out" if n>1 else f"beat {T(opp(o)[0])}"
        elif ge==1: s="win at least once"
        else: s=f"win at least {ge}"
        if beat: s+=" and beat "+" and ".join(T(b) for b in beat); logos+=beat
        if lost: s+=" and lose to "+" and ".join(T(b) for b in lost); logos+=lost
        parts.append(f"{T(o)} {s}")
    for i,h in games:
        if i in used: continue
        w,l=(g[i].home_team,g[i].away_team) if h else (g[i].away_team,g[i].home_team)
        if i in own:
            parts.append(f"{T(team)} "+(f"beat {T(l)}" if w==team else f"lose to {T(w)}")); logos.append(l if w==team else w)
        else:
            parts.append(f"{T(w)} beat {T(l)}"); logos+=[w,l]
    return ", and ".join(parts), list(dict.fromkeys(logos))[:3]

def _lines(P, season, team, b):
    """Rows of one block: (text, logos, verdict, share of all finishes)."""
    T=P._t
    v='IN' if b['want'] else 'OUT'; other='OUT' if b['want'] else 'IN'
    if b['all']:
        return [('Nothing else needed' if b['want'] else 'Nothing can save them',[team],v,b['rest'])]
    rows=[]; same={}
    for rule,mass in zip(b['rules'],b['mass']):
        single=len(rule)==1 and rule[0][0]!='game'
        key=rule_text(P, season, team, rule)[0][len(T(rule[0][1]))+1:] if single else None   # teams that need the same thing share a line
        if key and not key.startswith(('beat','lose to')) and key in same:
            r=rows[same[key]]; r['teams'].append(rule[0][1]); r['mass']+=mass; continue
        if key: same[key]=len(rows)
        rows.append(dict(rule=rule,teams=[rule[0][1]] if single else None,mass=mass))
    if not rows:
        return [('Nothing else needed' if other=='IN' else 'Nothing can save them',[team],other,b['rest'])]
    done=[]
    for r in rows:
        text,logos=rule_text(P, season, team, r['rule'])
        if r['teams'] and len(r['teams'])>1:
            first=r['teams'][0]; phrase=text[len(T(first))+1:]
            names=[T(o) for o in r['teams']]
            text=(", ".join(names[:-1])+" <b>or</b> "+names[-1])+" "+phrase; logos=r['teams'][:4]
        done.append((text,logos,v,r['mass']))
    done.append(('Anything else',[],other,b['rest']))
    return done

def _note(season, team, b, N):
    g = season.games
    n=b['n']
    if n in (0,N): return ''
    own={i for i,x in enumerate(g) if team in (x.home_team,x.away_team)}
    at=[k+1 for k,r in enumerate(b['rules']) if any(l[0]=='game' and l[1] in own for l in r)]
    what='Who they lose to' if n==N-1 else 'Which one they win' if n==1 else 'Which games they win'
    if not at:
        return f"{what} does not matter"
    where=f"line {at[0]}" if len(at)==1 else "lines "+", ".join(map(str,at[:-1]))+f" and {at[-1]}"
    return f"{what} matters on {where}"

def _head(n,N):
    if n==N: return 'Win' if N==1 else 'Win both' if N==2 else f'Win all {N}'
    if n==0: return 'Lose' if N==1 else 'Lose both' if N==2 else f'Lose all {N}'
    return f'Win {n} of {N}'

def html(P, d, season):
    """Title, body and footer note for playoff_paths.page()."""
    team, N = d["team"], d["left"]
    body = '<div class=colh><span>Result</span><span style="width:114px;text-align:right">How likely</span></div>'
    for b in d["blocks"]:
        rare = ("A rare tiebreaker can flip the last line" if b["rules"] else "Except a rare tiebreaker") if b["rare"] else ""
        note = "<br>".join(x for x in (_note(season, team, b, N), rare) if x)
        body += f'<div class=bk><div class=bh>{_head(b["n"], N)}<span>{note}</span></div>'
        for text, logos, v, mass in _lines(P, season, team, b):
            body += (f'<div class=ln><span class=tx>{text}</span><span class=lo>{"".join(P._logo(o, 46) for o in logos)}</span>'
                     f'<span class="vd {v}">{v}</span><span class=hp>{P.pct(mass)}</span></div>')
        body += "</div>"
    return "the whole story", body, "Every finish lands on one line."
