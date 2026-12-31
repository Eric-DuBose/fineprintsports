/* NFL game page: the approved recap's panels as live sections, in its order and words, each opening into a deeper layer.
   Data: /data/nfl/games/<id>.json, field page (site/scripts/export/nfl_recap.py). Called from nfl.js gamePage. */
import {
  $, $$, esc, ord, f1, sgn, plural, longDate, INK, MUT, PAPER, ACC, mix, pc,
  el, txt, responsive, svgIn, path, toc, seg, section, note, table, wpChart, lines, scatter, mount, bindSeg, arrow, spark,
} from "./core.js";

const pct = (x) => (x == null ? "-" : Math.round(100 * x) + "%");
const strip = (d) => String(d || "").replace(/^\(\d*:\d\d\) /, "");
const RVAL = { winner_pre: pct, winner_low_ingame: pct, off_line: (v) => `missed by ${v}`, flips: (v) => `${v} changes`, margin: (v) => `by ${v}`, total: (v) => `${v} points` };
const POSW = { QB: "quarterbacks", RB: "running backs", WR: "receivers", TE: "tight ends", DEF: "defenders" };

export function renderGame(N, P, X) {
  const V = N.page, h = N.home, a = N.away, win = N.win, lose = N.lose, two = [win, lose];
  const { lg, href, scase, teamFile, led, favTxt, spTxt, atsTxt, mktTxt, weekLabel, id } = X;
  const nc = (t) => N.colors[t] || INK, nn = (t) => N.names[t] || t, opp = (t) => (t === h ? a : h);
  const tn = (t, s) => `<b class="tn" style="color:${nc(t)}">${esc(s ?? nn(t))}</b>`;
  const PL = V.plays, PY = V.players, CR = V.credit;
  const isDash = (x) => x === "\u2014";   // the recap prints a dash for a player with no box-score line or a side with nobody at the spot
  [...PY, V.who.potg, ...Object.values(V.who.teams).flat()].forEach((x) => { if (isDash(x.line)) x.line = (PY[x.p] || x).st ? "special teams" : ""; });
  V.match.forEach((m) => two.forEach((t) => { if (isDash(m[t].name)) m[t].name = "None"; if (isDash(m[t].line)) m[t].line = m[t].name === "None" ? "no plays" : ""; }));
  { let last = -1; PL.forEach((p) => { p.T = Math.max(p.t, last + 0.4); last = p.T; }); }   // plays logged at the same second still step one at a time
  const end = Math.max(3600, Math.ceil(PL[PL.length - 1].T) + 2);
  const wv = (p) => (win === h ? p : 1 - p);                                             // from the winner's side
  const aft = (p) => Math.max(0, Math.min(1, p.wp + (p.wpa || 0)));
  const qn = (p) => (p.q < 5 ? "Q" + p.q : "OT"), when = (p) => `${qn(p)} ${p.clock.replace(/^0(?=\d:)/, "")}`;
  const spot = (t, yl) => (yl == null ? "" : yl === 50 ? "midfield" : `the ${yl > 50 ? `${t} ${100 - yl}` : `${opp(t)} ${yl}`}`);
  const sit = (p) => (p.dn ? `${ord(p.dn)} and ${p.tg === p.yl && p.yl <= 10 ? "goal" : p.tg} at ${spot(p.pos, p.yl)}` : p.ty === "kickoff" ? "Kickoff" : "");
  const swingTeam = (p) => ((p.wpa || 0) >= 0 ? h : a);
  const wc = (v) => { const x = 100 * v; return Math.abs(x) < 0.05 ? "0%" : Math.abs(x) < 0.5 ? "&lt;1%" : sgn(Math.round(x), 0) + "%"; };   // win chance added, whole percents
  const swing = (p) => { const v = Math.abs(p.wpa || 0) * 100; return p.wpa == null || v < 0.05 ? "" : `<b style="color:${nc(swingTeam(p))}">${v < 0.5 ? "&lt;1" : "+" + Math.round(v)}%</b>`; };
  const chance = (p) => (p.wp == null ? "" : `${pc(wv(p.wp))} → <b>${pc(wv(aft(p)))}</b>`);
  const sc = (p) => `${esc(a)} ${p.as_}, ${esc(h)} ${p.hs}`;
  const what = (p, bold = true) => `${bold ? "<b>" : ""}${esc(p.tt)}${bold ? "</b>" : ""}<span class="nr-d">${[esc(sit(p)), esc(strip(p.desc))].filter(Boolean).join(". ")}</span>`;
  const more = (key, label, body, open = false) => `<details class="more" data-deep="${key}"${open ? " open" : ""}><summary>${label}</summary>${body}</details>`;
  const phone = innerWidth < 760;

  /* ---------- header, callouts, scores ---------- */
  const team = (t) => `<span class="nr-t" style="color:${nc(t)}">${lg(t, "lg big")}${esc(nn(t))} ${N.score[t]}</span>`;
  const ls = `<table class="rc-ls"><thead><tr><th></th>${N.qsc[a].map((_, i) => `<th>${i < 4 ? i + 1 : "OT"}</th>`).join("")}<th>T</th></tr></thead><tbody>${[a, h].map((t) => `<tr><td class="l"><b style="color:${nc(t)}">${esc(t)}</b></td>${N.qsc[t].map((v) => `<td>${v}</td>`).join("")}<td><b class="rc-f">${N.score[t]}</b></td></tr>`).join("")}</tbody></table>`;
  const vl = N.vline.replace(/^(Pregame line:)/, "<b>$1</b>");
  const calls = V.callouts.map(([v, l, s, t]) => `<div><b style="color:${nc(t)}">${esc(v)}</b><span><strong>${esc(l)}</strong>${s ? `<br>${esc(s)}` : ""}</span></div>`).join("");
  const byswing = PL.filter((p) => p.wpa != null && p.ty !== "qb_kneel" && p.ty !== "qb_spike").sort((x, y) => Math.abs(y.wpa) - Math.abs(x.wpa));
  const playRows = (ps, { rank = false } = {}) => `<div class="scroll"><table class="rc-t nr-pt"><thead><tr>${rank ? "<th></th>" : ""}<th class="l">When</th><th class="l">Play</th><th>${esc(a)}-${esc(h)}</th><th class="dsk" style="color:${nc(win)}">${esc(nn(win))} win chance</th><th>Swing</th></tr></thead><tbody>
    ${ps.map((p, i) => `<tr class="row" tabindex="0" data-play="${PL.indexOf(p)}">${rank ? `<td><b>${i + 1}</b></td>` : ""}<td class="l nw">${esc(when(p))}${p.pos ? `<br>${tn(p.pos, p.pos)}` : ""}</td><td class="l wrap">${what(p)}</td><td>${p.as_}-${p.hs}</td><td class="dsk nw">${chance(p)}</td><td>${swing(p)}</td></tr>`).join("") || '<tr><td class="l" colspan="6">None.</td></tr>'}</tbody></table></div>`;
  const scoreRows = `<div class="scroll"><table class="rc-t nr-pt"><thead><tr><th class="l">When</th><th class="l">Score</th><th>${esc(a)}-${esc(h)}</th><th class="dsk" style="color:${nc(win)}">${esc(nn(win))} win chance</th><th>Swing</th></tr></thead><tbody>
    ${V.scores.map((s) => { const p = PL[s.i]; return `<tr class="row" tabindex="0" data-play="${s.i}"><td class="l nw">${esc(when(p))}<br>${tn(s.team, s.team)}</td><td class="l wrap"><b>${esc(p.tt)}</b>${s.try ? ` (${esc(s.try)})` : ""}<span class="nr-d">${esc(sit(p))}. ${esc(strip(p.desc))}</span></td><td><b>${s.as_}-${s.hs}</b></td><td class="dsk nw">${chance(p)}</td><td>${swing(p)}</td></tr>`; }).join("")}</tbody></table></div>`;

  /* ---------- deserve to win ---------- */
  const D = V.dtw, poss = V.era === "poss", mx = Math.max(...D.grid.flatMap((r) => r.cells.map((c) => +c.p)));
  const gridHTML = `<div class="scroll"><table class="nr-grid"><caption class="sr-only">Share of replayed finals by winning margin and total points, in percent</caption>
    <thead><tr><th class="l">Total points</th>${D.cols.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${D.grid.map((r, i) => `<tr><th class="l" style="color:${nc(r.team)}">${esc(r.lab)}</th>${r.cells.map((c, j) => {
      const sh = D.shade[0] === i && D.shade[1] === j, bx = D.box[0] === i && D.box[1] === j;
      return `<td><button type="button" class="nr-c${bx ? " fin" : ""}" data-ij="${i}-${j}" style="${sh ? `background:${nc(r.team)};color:${PAPER}` : `color:${mix(nc(r.team), 0.62 + 0.38 * +c.p / mx)}`}" aria-label="${esc(r.lab)}, ${esc(D.cols[j])} total points: ${c.p}% of replays">${c.p}</button></td>`; }).join("")}</tr>`).join("")}</tbody></table></div>`;
  const mfT = D.mf.home > D.mf.away ? h : a, mfHi = Math.max(D.mf.home, D.mf.away), mfLo = Math.min(D.mf.home, D.mf.away);
  const fin = (x, y) => (x > y ? tn(h, `${nn(h)} ${x}, ${nn(a)} ${y}`) : tn(a, `${nn(a)} ${y}, ${nn(h)} ${x}`));
  const by = (v, d = 1) => (Math.abs(v) < 0.5 * 10 ** -d ? "0" : `${Math.abs(v).toFixed(d).replace(/\.0$/, "")} toward the ${tn(v > 0 ? h : a)}`);
  const mar = (v, d = 1) => (Math.abs(v) < 0.05 ? "Even" : tn(v > 0 ? h : a, `${nn(v > 0 ? h : a)} by ${Math.abs(v).toFixed(d).replace(/\.0$/, "")}`));
  const DH = V.old || D;   // Week 13 went out on earlier models: its posted number leads, and the page says the squares are a rerun
  let stepsHTML = "", mathHTML = "";
  if (!poss) {
    const S = D.steps, luck = PL.filter((p) => p.lk && Math.abs(p.lk) >= 0.3).sort((x, y) => Math.abs(y.lk) - Math.abs(x.lk));
    stepsHTML = `<h3>From the real margin to the grade</h3><table class="rc-t nr-steps"><tbody><tr><td class="l">The real margin</td><td>${mar(S.real)}</td></tr>
      <tr><td class="l">Extra points, two-point tries, kneel-downs and overtime set aside</td><td>${by(S.tries)}</td></tr><tr><td class="l">Fumbles priced at the league average, whoever fell on them</td><td>${by(S.fumbles)}</td></tr>
      <tr><td class="l">Field goals priced for an average kicker</td><td>${by(S.kicks)}</td></tr><tr class="tot"><td class="l"><b>The grade</b></td><td>${mar(S.grade)}</td></tr></tbody></table>
      ${luck.length ? `<h3>The plays that changed most</h3><div class="scroll"><table class="rc-t nr-pt"><thead><tr><th class="l">Play</th><th>Was worth</th><th>Counts for</th></tr></thead><tbody>${luck.map((p) => `<tr><td class="l wrap"><b>${esc(when(p))}</b> ${p.pos ? tn(p.pos, p.pos) : ""} ${what(p)}</td><td>${sgn(p.v - p.lk, 1)}</td><td><b>${sgn(p.v, 1)}</b></td></tr>`).join("")}</tbody></table></div><p class="sub">Points for the team named, against an average play.</p>` : ""}`;
    mathHTML = `<p>Every play is worth its expected points added. The ${esc(nn(a))} had ${D.n[a]} plays that count and the ${esc(nn(h))} ${D.n[h]}. Add up each side and the ${S.grade >= 0 ? esc(nn(h)) : esc(nn(a))} come out ${Math.abs(S.grade).toFixed(1)} points ahead.</p>
      <p>A replay deals each team as many plays as it ran, drawn at random from its own plays with repeats allowed, and adds them up again. Over ${D.draws.toLocaleString("en-US")} replays the margin averages ${Math.abs(S.grade).toFixed(1)} and typically lands within ${D.sd} points of that. The ${esc(nn(D.team))} finish ahead in ${D.pct} of them, and that share is Deserve to win.</p>
      <p>Each replay is then rounded to a final football produces (20 or more games since 1999) for the squares. The modeled final is the average replay, ${esc(nn(a))} ${D.avg.away} and ${esc(nn(h))} ${D.avg.home}, rounded the same way.</p>`;
  } else {
    const ds = V.drives.filter((d) => d.xp);
    stepsHTML = `<h3>What every possession was worth</h3><div class="scroll tall"><table class="rc-t"><thead><tr><th class="l">Possession</th><th>Touchdown</th><th>Field goal</th><th>Worth</th><th>Got</th></tr></thead><tbody>${ds.map((d) => `<tr><td class="l">${tn(d.team, d.team)} ${esc(d.q < 5 ? "Q" + d.q : "OT")} ${esc(d.clock.replace(/^0(?=\d:)/, ""))}<br><span class="sub">${esc(d.res)}</span></td><td>${pct(d.xp.td)}</td><td>${pct(d.xp.fg)}</td><td><b>${f1(d.xp.xp)}</b></td><td>${d.xp.got > 0 ? d.xp.got : d.xp.got < 0 ? `${Math.abs(d.xp.got)} to ${esc(opp(d.team))}` : 0}</td></tr>`).join("")}</tbody></table></div>
      <p class="sub">Chances from the down, distance and field position of the possession's last snap. A touchdown counts 7.</p>`;
    mathHTML = `<p>${V.old ? "Week 13's graphics used our first method, which dealt each offense its own snaps again. The squares run on the method that replaced it on December 8, the possession replay." : V.posted ? "Games posted through Week 15 keep the number they were posted with, which came from our earlier method, the possession replay." : "Games through Week 15 run on the possession replay, the method our graphics used at the time."} It keeps every possession where it got to and draws only how it ends, ${D.draws.toLocaleString("en-US")} times.</p>
      <p>This game had ${D.n_poss} possessions, worth ${f1(D.xpts[a])} points to the ${esc(nn(a))} and ${f1(D.xpts[h])} to the ${esc(nn(h))}. ${D.other.away || D.other.home ? `Points that did not come from how a possession ended (kick returns, two-point tries, missed kicks) stay as played: ${sgn(D.other.away, 0) || 0} for the ${esc(nn(a))}, ${sgn(D.other.home, 0) || 0} for the ${esc(nn(h))}. ` : ""}The ${esc(nn(D.team))} finish ahead in ${D.pct} of the replays, with level scores settled by a coin flip${D.other.ties ? ` (${(100 * D.other.ties).toFixed(1)}% of them)` : ""} and shown as a field goal in overtime.</p>
      <p>From Week 16 on, Deserve to win replays every play instead of every possession.</p>`;
  }
  const dnote = poss ? `% of 20,000 replays of all ${D.n_poss} possessions from where each one got to.` : "% of 20,000 replays, field goal and fumble luck evened out.";

  /* ---------- drives, swing plays, how rare ---------- */
  const DR = V.drives, bad = (d) => ["TO", "D", "MF", "S"].includes(d.code), good = (d) => d.code === "TD" || d.code === "FG";
  const chipStyle = (d) => (good(d) ? `background:${d.code === "TD" ? nc(d.team) : mix(nc(d.team), 0.8)};color:${PAPER};border-color:transparent` : bad(d) ? `border-color:${ACC};color:${ACC}` : "");
  const dplays = (d) => PL.filter((p) => p.dr === d.d);
  const yards = (v) => `${v < 0 ? sgn(v, 0) : v} ${Math.abs(v) === 1 ? "yard" : "yards"}`;
  const driveList = `<div class="nr-drs">${DR.map((d, i) => { const ps = dplays(d); return `<details class="nr-dr" id="dr-${i}" data-dr="${i}"><summary><span class="nr-dq">${esc(d.q < 5 ? "Q" + d.q : "OT")} ${esc(d.clock.replace(/^0(?=\d:)/, ""))}</span><span class="nr-dt">${lg(d.team, "lg tx")}${phone && two.some((t) => nn(t).length > 7) ? tn(d.team, d.team) : tn(d.team)}</span><span class="nr-chip" style="${chipStyle(d)}">${esc(d.lab)}</span>
      <span class="nr-dd"><span class="dsk">${plural(d.n, "play")}, </span>${yards(d.yds)}<span class="dsk"> from ${esc(spot(d.team, d.start))}</span></span><span class="nr-ds">${d.score ? `<b style="color:${nc(a)}">${d.score[0]}</b>-<b style="color:${nc(h)}">${d.score[1]}</b>` : ""}</span></summary><div class="nr-db" data-n="${ps.length}"></div></details>`; }).join("")}</div>`;
  const T = V.turning;
  const turnHTML = T.rows.map((r, i) => { const p = r.i == null ? null : PL[r.i]; return `<details class="nr-k"><summary><span class="nr-n">${i + 1}</span><span class="nr-kt"><b>${esc(r.q)}</b> ${esc(r.text)}</span><span class="nr-kc">${esc(r.a)} → <b style="color:${nc(r.team)}">${esc(r.b)}</b></span></summary>${p ? `<p>${esc(sit(p))}${sit(p) ? ". " : ""}${esc(strip(p.desc))} <b>${sc(p)}</b>. <button type="button" class="nr-link" data-play="${r.i}">Show it on the chart</button></p>` : ""}</details>`; }).join("");
  const rareHTML = V.rare.map((r) => `<div class="nr-r"><div><b>${esc(r.label)}</b><b class="nr-rb" style="${r.hot ? `color:${nc(win)}` : ""}">${esc(r.big)}</b></div><p>${esc(r.text)}</p></div>`).join("");
  const rareDeep = V.rare.map((r, i) => `<div><h3>${esc(scase(r.label))}</h3><div class="svgbox nr-rare" data-i="${i}"></div><p>${r.rank === 1 ? "The most extreme" : ord(r.rank) + " most extreme"} of ${r.n.toLocaleString("en-US")} games since 2022, and ${r.rank_now === 1 ? "the most extreme" : ord(r.rank_now)} of ${r.n_now} this season.</p>
      <table class="rc-t"><thead><tr><th class="l">This season's top five</th><th></th></tr></thead><tbody>${r.top.map((g) => `<tr><td class="l wrap">${g.id === id ? `<b>${esc(g.a)} ${g.as_}, ${esc(g.h)} ${g.hs}</b>` : `<a href="${href.game(g.id)}">${esc(g.a)} ${g.as_}, ${esc(g.h)} ${g.hs}</a>`} <span class="sub">Week ${g.wk}</span></td><td>${esc((RVAL[r.col] || String)(g.v))}</td></tr>`).join("")}</tbody></table></div>`).join("");

  /* ---------- the matchups ---------- */
  const stars = V.match;
  const matchHTML = `<div class="nr-m"><div class="nr-mr nr-mh"><span></span><span class="r" style="color:${nc(win)}">${esc(nn(win))}</span><span class="r">EPA</span><span class="c">Edge</span><span>EPA</span><span style="color:${nc(lose)}">${esc(nn(lose))}</span></div>
    ${stars.map((m, i) => { const L = m[win], R = m[lose], on = (t) => (m.team === t ? `color:${nc(t)};font-weight:700` : "");
      return `<details class="nr-md" data-m="${i}"><summary class="nr-mr${m.star ? " hl" : ""}"><span class="nr-p">${m.star ? '<i>★</i>' : ""}${esc(m.pos)}</span><span class="r"><b style="color:${nc(win)}">${esc(L.name)}</b><em>${esc(L.line)}</em></span><span class="r nr-e" style="${on(win)}">${esc(L.epa)}</span>
        <span class="c"><i class="nr-pill" style="background:${nc(m.team)}">${m.team === win ? "◀ " : ""}${esc(m.edge)}${m.team === lose ? " ▶" : ""}</i></span><span class="nr-e" style="${on(lose)}">${esc(R.epa)}</span><span><b style="color:${nc(lose)}">${esc(R.name)}</b><em>${esc(R.line)}</em></span></summary><div class="nr-mb"></div></details>`; }).join("")}</div>`;
  const credOf = (ids) => CR.filter((c) => ids.includes(c[1]));
  /** The plays behind one side of a row: [play, points for that team]. They add up to the EPA in the row. */
  const unitPlays = (m, t) => {
    if (m[t].pids) { const by = new Map(); credOf(m[t].pids).filter((c) => c[4] !== "S").forEach((c) => by.set(c[0], (by.get(c[0]) || 0) + c[2])); return [...by].map(([i, v]) => [PL[i], v]); }
    if (m.pos === "DEF") return PL.filter((p) => p.pos === opp(t) && (poss ? ["pass", "run"].includes(p.ty) && p.epa != null && p.dn : p.u === "ball")).map((p) => [p, -(poss ? p.epa : p.v)]);
    if (!poss) return PL.filter((p) => p.pos === t && p.u === "st").map((p) => [p, p.v]);
    const by = new Map(); CR.filter((c) => c[4] === "S" && PY[c[1]].team === t).forEach((c) => by.set(c[0], (by.get(c[0]) || 0) + c[2])); return [...by].map(([i, v]) => [PL[i], v]);
  };
  const L4 = (v, tr) => `<td class="nw">${v} ${arrow(tr)}</td>`;
  const seaRows = (m, t, ps) => {
    const s = m[t].sea, n = ps.length, sum = ps.reduce((x, [, v]) => x + v, 0), ok = ps.filter(([, v]) => v > 0).length; if (!s) return "";
    if (m.pos === "ST") return `<tr><td class="l">Points a game</td><td>${sgn(sum, 1)}</td><td>${sgn(s.v, 1)}</td><td>${ord(s.rank)}</td>${L4(sgn(s.l4, 1), s.tr)}</tr>`;
    if (m.pos === "DEF") { const g = m[t].game; return `<tr><td class="l">EPA a play allowed</td><td>${sgn(g.epa, 2)}</td><td>${sgn(s.v, 2)}</td><td>${ord(s.rank)}</td>${L4(sgn(s.l4, 2), s.tr)}</tr><tr><td class="l">Success rate allowed</td><td>${pct(g.sr)}</td><td>${pct(s.sr)}</td><td>${ord(s.sr_rk)}</td>${L4(pct(s.sr_l4), s.sr_tr)}</tr>`; }
    const rk = (x) => (x == null ? "-" : ord(x));
    return `<tr><td class="l">EPA a play</td><td>${n ? sgn(sum / n, 2) : "-"}</td><td>${sgn(s.epa, 2)}</td><td>${rk(s.epa_rk)}</td>${L4(sgn(s.epa_l4, 2), s.epa_tr)}</tr><tr><td class="l">Success rate</td><td>${n ? pct(ok / n) : "-"}</td><td>${pct(s.sr)}</td><td>${rk(s.sr_rk)}</td>${L4(pct(s.sr_l4), s.sr_tr)}</tr>`;
  };
  const seaNote = (m, t) => { const s = m[t].sea, g = m.pos.slice(0, 2); if (!s) return ""; if (m.pos === "ST") return "Points a game against an average team. Rank of 32."; if (m.pos === "DEF") return "Rank of 32, fewest first.";
    return s.what === "team" ? `Season: every ${nn(t)} ${g === "RB" ? "running back" : "tight end"}. Rank of 32 teams.` : s.epa_rk == null ? `${plural(s.n, "play")} this season, too few to rank.` : `Rank among ${s.of} regular ${POSW[g]}.`; };
  const evTable = (ps, lab = "EPA") => `<div class="scroll tall"><table class="rc-t nr-pt"><thead><tr><th class="l">When</th><th class="l">Play</th><th>${lab}</th></tr></thead><tbody>${ps.map(([p, v]) => `<tr class="row" tabindex="0" data-play="${PL.indexOf(p)}"><td class="l nw">${esc(when(p))}</td><td class="l wrap">${what(p)}</td><td style="${v > 0 ? "font-weight:700" : ""}">${sgn(v, 1)}</td></tr>`).join("")}</tbody></table></div>`;
  const matchBody = (m) => `<div class="two">${two.map((t) => { const ps = unitPlays(m, t).sort((x, y) => Math.abs(y[1]) - Math.abs(x[1])), who = (m[t].pids || []).map((i) => PY[i]);
    if (!ps.length) return `<div><h3>${tn(t, m[t].name)}</h3><p class="sub">No plays.</p></div>`;
    return `<div><h3>${tn(t, who.length ? who.map((x) => x.name).join(", ") : `${nn(t)} ${m.pos === "DEF" ? "defense" : "special teams"}`)}</h3>
      <div class="scroll"><table class="rc-t"><thead><tr><th class="l"></th><th>This game</th><th>Season</th><th>Rank</th><th>Last 4</th></tr></thead><tbody>${seaRows(m, t, ps)}</tbody></table></div><p class="sub">${esc(seaNote(m, t))}</p>
      ${m[t].sea && m[t].sea.last ? `<p class="nr-sp">${spark(m[t].sea.last, nc(t), { w: 150, h: 34, ref: 0 })}<span class="sub">Last ${m[t].sea.last.length} games${m.pos === "DEF" ? ", lower is better" : ""}. Dashed: average.</span></p>` : ""}
      <h4>${plural(ps.length, "play")}, biggest first</h4>${evTable(ps)}</div>`; }).join("")}</div>${m.pos === "DEF" ? `<p class="sub">A plus is good for the defense.${poss ? "" : " Fumbles count at the league-average price, as in Deserve to win."}</p>` : ""}`;

  /* ---------- who won it ---------- */
  const W = V.who, half_ = W.share === 0.5, PG = W.potg;
  const playerCard = (i) => { const x = PY[i], s = x.sea, cs = CR.filter((c) => c[1] === i).sort((p, q) => Math.abs(q[3]) - Math.abs(p[3]));
    return `<div class="nr-pc"><div class="scroll"><table class="rc-t"><tbody><tr><td class="l">Expected points added</td><td><b>${sgn(x.epa, 1)}</b></td><td class="l sub">${plural(x.n, "play")}${x.pct != null ? `, better than ${x.pct}% of ${esc(POSW[x.grp] || "player").replace(/s$/, "")} games this season` : ""}</td></tr>
      <tr><td class="l">Win chance added, whole plays</td><td><b>${wc(x.wpa)}</b></td><td class="l sub">${x.wpct != null ? `better than ${x.wpct}% of ${esc(POSW[x.grp] || "player").replace(/s$/, "")} games` : ""}</td></tr>
      ${x.st ? `<tr><td class="l">From special teams</td><td>${sgn(x.st[0], 1)}</td><td class="l sub">${wc(x.st[1])} win chance, included above</td></tr>` : ""}
      <tr><td class="l">While the game was in doubt</td><td>${sgn(x.epa_c, 1)}</td><td class="l sub">points added, a quarter weight past 95%</td></tr>
      ${s ? `<tr><td class="l">Season, points added</td><td><b>${sgn(s.epa, 1)}</b></td><td class="l sub">${s.rank ? `${ord(s.rank)} of ${s.of} ${esc(POSW[s.grp] || "")}` : ""} in ${plural(s.g, "game")}</td></tr><tr><td class="l">A game, last 4</td><td>${sgn(s.l4, 1)} ${arrow(s.tr)}</td><td class="l sub">season ${sgn(s.per, 1)} a game</td></tr>` : ""}</tbody></table></div>
      ${s && s.last.length > 1 ? `<p class="nr-sp">${spark(s.last, nc(x.team), { w: 150, h: 34, ref: 0 })}<span class="sub">Points added, last ${s.last.length} games</span></p>` : ""}
      <h4>His plays, biggest win-chance swing first</h4><div class="scroll tall"><table class="rc-t nr-pt"><thead><tr><th class="l">When</th><th class="l">Play</th><th>EPA</th><th>Win chance</th></tr></thead><tbody>${cs.map((c) => { const p = PL[c[0]]; return `<tr class="row" tabindex="0" data-play="${c[0]}"><td class="l nw">${esc(when(p))}</td><td class="l wrap">${what(p)}</td><td>${sgn(c[2], 1)}</td><td>${wc(c[3])}</td></tr>`; }).join("")}</tbody></table></div></div>`; };
  const cy = (x, t) => `<details class="nr-cy" data-pl="${x.p}"><summary><b class="nr-cw" style="color:${nc(t)}">${esc(x.pct)}</b><span><b>${esc(x.name)}</b> <i>${esc(x.pos)}</i><em>${esc(x.line)}</em></span></summary><div></div></details>`;
  const whoHTML = `<details class="nr-pg" data-pl="${PG.p}" style="border-color:${nc(PG.team)}"><summary><span class="nr-lab">★ Player of the Game</span><span class="nr-pgr"><b style="color:${nc(PG.team)}">${esc(PG.pct)}</b><span><strong style="color:${nc(PG.team)}">${esc(PG.name)}</strong> <i>${esc(PG.pos)}</i><em>${esc(PG.line)}</em></span></span></summary><div></div></details>
    <p class="nr-lab">Most impact on win chance</p><div class="nr-cy2">${two.map((t) => `<div><h3 class="nr-cyh">${lg(t, "lg tx")}${tn(t)}</h3>${W.teams[t].map((x) => cy(x, t)).join("")}</div>`).join("")}</div>`;

  /* ---------- the verdict ---------- */
  const U = V.verdict, cx = (ph, t) => U.ctx[`${ph}|${t}`];
  const verdictHTML = `<p class="nr-vl">${esc(U.line)}</p><div class="nr-u3">${U.units.map((u) => `<div><h3>${esc(u.title)}</h3><p class="nr-uv"><b style="color:${nc(u.team)}">${esc(u.v)}</b> <span style="color:${nc(u.team)}">${esc(u.unit)}</span></p>${u.rows.map((r) => { const c = cx(r.ph, r.team); return `<p class="nr-ur">${tn(r.team, r.lab)}<span><b>${ord(c.rank)}</b> ${arrow(c.tr)}</span></p>`; }).join("")}</div>`).join("")}</div>`;
  const PHN = { OFFENSE: ["Offense", "EPA a play", 2], DEFENSE: ["Defense", "EPA a play allowed", 2], "SPECIAL TEAMS": ["Special teams", "points a game", 1] };
  const unitTab = `<div class="scroll"><table class="rc-t"><thead><tr><th class="l">Unit</th><th>Season</th><th>Rank</th><th>Last 4</th><th>Last 10 games</th></tr></thead><tbody>${Object.entries(PHN).flatMap(([ph, [l, m, d]]) => two.map((t) => { const c = cx(ph, t); return `<tr><td class="l">${tn(t, `${nn(t)} ${l.toLowerCase()}`)}<br><span class="sub">${m}</span></td><td><b>${sgn(c.v, d)}</b></td><td>${ord(c.rank)}</td>${L4(sgn(c.l4, d), c.tr)}<td>${spark(c.last, nc(t), { ref: 0 })}</td></tr>`; })).join("")}</tbody></table></div>`;
  const fm = (m, v) => (/rate|Success/i.test(m.label) ? pct(v) : /start/i.test(m.label) ? "own " + Math.round(v) : /yards/i.test(m.label) ? Math.round(v) : /takeaway/i.test(m.label) ? f1(v) : sgn(v, /EPA/.test(m.label) ? 2 : 1));
  const units = `<div class="scroll"><table class="rc-t"><thead><tr><th class="l">This game</th>${two.map((t) => `<th style="color:${nc(t)}">${esc(nn(t))}</th><th class="nr-pcl">Percentile</th>`).join("")}</tr></thead><tbody>${N.units.flatMap((u) => u.mets).map((m) => `<tr><td class="l">${esc(m.label)}</td>${two.map((t) => `<td><b>${esc(String(fm(m, m[t][0])))}</b></td><td>${ord(Math.max(1, Math.min(99, Math.round(m[t][1] * 100))))}</td>`).join("")}</tr>`).join("")}</tbody></table></div><p class="sub">Percentile among every team game this season.</p>`;

  const grps = [...new Set(PY.map((x) => x.grp).filter(Boolean))];
  mount(`<p class="crumb"><a href="/nfl/games/">Games</a> · <a href="${href.week(N.week)}">${esc(weekLabel(N.week))}</a>${P ? ` · <a href="${href.preview(id)}">Preview</a>` : ""} · <a href="${href.team(a)}">${esc(nn(a))}</a> · <a href="${href.team(h)}">${esc(nn(h))}</a></p>
    <div class="nr-head"><div><p class="kick">${esc(V.kicker)}</p><h1 class="nr-h">${team(win)}<span class="nr-cm">, </span>${team(lose)}</h1><p class="nr-l">${vl}</p><p class="nr-l">${esc(longDate(N.day))} · ${esc(N.cond)}</p></div>
      <div class="nr-box"><p class="nr-sg${V.sgm_yes ? " yes" : ""}">${esc(N.scorigami.replace(/–/g, "-"))}</p>${ls}<p><b>${esc(h)} ${esc(N.records[h])} · ${esc(a)} ${esc(N.records[a])}</b></p></div></div>
    ${V.deck ? `<p class="nr-deck">${esc(V.deck)}</p>` : ""}<div class="nr-calls">${calls}</div>
    ${V.old ? '<p class="sub">Our Week 13 graphics ran on earlier models. The callouts, Deserve to win, the Player of the Game and the headline in The Verdict are as posted. Everything else was run again later, so some numbers differ.</p>' : ""}
    ${more("scores", `Every scoring play (${V.scores.length})`, scoreRows)}${more("top", "The 10 biggest plays by win chance", playRows(byswing.slice(0, 10), { rank: true }))}
    ${toc([["n-swing", "How it swung"], ["n-dtw", "Deserve to win"], ["n-dr", "Drives"], ["n-turn", scase(T.title)], ["n-rare", "How rare"], ["n-match", "Matchups"], ["n-who", "Who won it"], ["n-verdict", "The Verdict"], ["n-ctx", "Season context"], ["n-said", "What we said"]])}
    <div class="nr-pair">${section("n-swing", "How it swung", `${esc(nn(h))} win chance after every play. Numbers match the plays below.`, `<div class="readout" id="nread" aria-live="polite"></div><div class="svgbox" id="nwp"></div>
      <div class="nr-step"><button type="button" class="chip" id="pv">◀ Play before</button><button type="button" class="chip" id="nx">Next play ▶</button><span class="sub">Or drag across the chart.</span></div>
      <p class="sub">The ${esc(nn(win))} started at ${esc(V.pre)} and were never lower than ${esc(V.low)}.</p>
      ${more("plays", `Every play (${PL.filter((p) => p.wp != null).length})`, `<div class="ctl">${seg("pq", [["all", "Game"], ...[1, 2, 3, 4].map((q) => [q, "Q" + q]), ...(V.ot ? [[5, "OT"]] : [])], "all", "Quarter")} ${seg("pb", [["all", "Both"], [a, nn(a)], [h, nn(h)]], "all", "Ball")} ${seg("ps", [["all", "All"], ["big", "5%+ swing"]], "all", "Swing")}</div><div id="plays"></div>`)}`)}
    ${section("n-dtw", "Deserve to win", `<b class="nr-dp" style="color:${nc(DH.team)}">${esc(nn(DH.team))} ${esc(DH.pct)}</b>`, `${V.old ? `<p class="sub">As posted. Run again with our next method, the squares give the ${tn(D.team)} ${esc(D.pct)}.</p>` : ""}${gridHTML}<div class="nr-mf"><span>Modeled final</span><b style="background:${nc(mfT)}">${esc(nn(mfT))} ${mfHi}, ${esc(nn(opp(mfT)))} ${mfLo}</b></div><p class="sub">${dnote} Shaded: modeled final. Outlined: real final. Tap a square.</p>
      <div class="readout" id="gread" aria-live="polite"></div>
      ${more("dtw", "What the replay changes, and the math", `<div id="dtwdeep"><h3>Final margin in the replays</h3><div class="svgbox" id="dmarg"></div><p class="sub">${Math.round(D.closer)}% of replays ended within one score (8 points).</p>
        <h3>Most common finals</h3><table class="rc-t"><tbody>${D.top.slice(0, 8).map(([x, y, s]) => `<tr><td class="l">${fin(x, y)}</td><td>${s.toFixed(1)}%</td></tr>`).join("")}</tbody></table>${stepsHTML}
        <h3>The math</h3><div class="math">${mathHTML}<p><a href="/nfl/models/deserve-to-win/">Deserve to win, the full method</a></p></div></div>`)}`)}</div>
    ${section("n-dr", "Drive by drive", "Yards under each result. Red outline: turnover, stopped on 4th down or missed kick.", `<div class="svgbox nr-dsv" id="dstrip"></div>${more("drives", phone ? `All ${DR.length} drives. Tap one for its plays` : `Every drive on its own line (${DR.length}), with its plays`, driveList, phone)}`)}
    <div class="nr-pair ev">${section("n-turn", esc(scase(T.title)), `${esc(nn(win))} win chance, before and after the play`, `${turnHTML}${T.cap ? more("cap", "Why the biggest one mattered", `<p>${esc(T.cap)}</p>`) : ""}`)}
    ${section("n-rare", "How rare", `Against all ${V.n_gt.toLocaleString("en-US")} decided games since 2022`, `${rareHTML}${more("rare", "Where it sits among those games", `<div class="nr-r3">${rareDeep}</div>`)}`)}</div>
    <div class="nr-pair ev">${section("n-match", "The matchups", "EPA: expected points added · ★ biggest edge. Tap a row for its plays.", matchHTML)}
    ${section("n-who", "Who won it", half_ ? "Half of each play goes to the player, half to teammates" : V.posted ? "Win chance added on his plays, as posted" : "Win chance added on his plays", `${whoHTML}
      ${more("who", `All ${PY.length} players`, `<div class="ctl">${seg("wt", [["all", "Both"], [a, nn(a)], [h, nn(h)]], "all", "Team")} ${seg("wg", [["all", "All"], ...grps.map((g) => [g, g])], "all", "Position")}</div><div id="who"></div><div id="whocard" aria-live="polite"></div>${note(`Win chance here is the whole play. A pass counts for the passer and the target, a defensive stop is split among the men who made it. <a href="/nfl/models/player-credit/">How credit is split</a>.`)}`)}`)}</div>
    ${section("n-verdict", "The Verdict", poss ? "EPA per play. Season rank, arrow: last 4 games." : "Same math as Deserve to win. Points vs. an average team. Season rank, arrow: last 4 games.", `${verdictHTML}${more("units", "Every unit: this game, the season and the last four", `<div class="two"><div>${unitTab}</div><div>${units}</div></div>`)}`)}
    ${section("n-ctx", "This game in each team's season", "Offense and defense EPA per play for every game this season. The big dot is this game.", `<div class="two"><div><h3>${tn(a)}</h3><div class="svgbox" id="cx-a"></div></div><div><h3>${tn(h)}</h3><div class="svgbox" id="cx-h"></div></div></div>`)}
    ${section("n-said", "What we said before the game", P ? `<a href="${href.preview(id)}">Open the preview</a>` : "", `${led ? `<p class="said">Our pick was <b style="color:${nc(led.pick)}">${esc(nn(led.pick))}</b>, with a Fine Print line of ${favTxt(led.pick, led.line)}${led.score_pick ? ` and a score pick of ${spTxt(led.score_pick)}${led.closing != null ? ` (closing line ${mktTxt(N, led.closing)})` : ""}` : led.market != null ? ` (market ${mktTxt(N, led.market)})` : ""}. ${led.pick === win ? "The pick landed." : `The ${esc(nn(win))} won, so the pick missed.`}${led.ats ? ` Against the spread: ${atsTxt(led.ats)}.` : ""} ${P && P.eric ? `Eric had ${esc(nn(a))} ${P.eric.away}, ${esc(nn(h))} ${P.eric.home}.` : ""}</p>` : `<p class="sub">No pick on record for this game.</p>`}
      ${N.posted && N.posted.text ? more("posted", "What we posted", `<div class="posted">${esc(N.posted.text)}</div>`) : ""}`)}
    ${note(`<b>EPA</b>: points added vs. an average play. Win chance and Deserve to win are our own models. <a href="/nfl/models/">NFL models</a>. Data: nflverse, FiveThirtyEight, ESPN.`)}`);

  /* ---------- draw ---------- */
  const lazy = (key, fn) => { const d = $(`details[data-deep="${key}"]`); if (!d) return; let done = false; const go = () => { if (d.open && !done) { done = true; fn(); } }; d.addEventListener("toggle", go); go(); };
  let cur = 0;
  const WPL = PL.filter((p) => p.wp != null);
  const read = (p) => { cur = WPL.indexOf(p); const x = aft(p), f = x >= 0.5 ? h : a;
    $("#nread").innerHTML = `<b>${esc(when(p))}</b> · ${sc(p)}${p.pos ? ` · ${tn(p.pos)} ball` : ""}${sit(p) ? ` · ${esc(sit(p))}` : ""}<br><b>${esc(p.tt)}</b>. <span style="color:${nc(f)}"><b>${esc(nn(f))} ${pc(Math.max(x, 1 - x))}</b> to win</span>${swing(p) ? ` (${swing(p)} ${esc(nn(swingTeam(p)))})` : ""}<br><span class="sub">${esc(strip(p.desc))}</span>`; };
  const nums = T.rows.map((r) => (r.i == null ? null : PL[r.i])), kt = nums.filter(Boolean).map((p) => p.T);
  const WC = wpChart($("#nwp"), { series: [...WPL.map((p) => [p.T, p.wp, p]), [end, N.score[h] > N.score[a] ? 1 : 0, WPL[WPL.length - 1]]], end, ticks: [[0, "Q1", 900], [900, "Q2", 1800], [1800, "Q3", 2700], [2700, "Q4", 3600], [3600, "OT", end]], home: nn(h), away: nn(a), ch: nc(h), ca: nc(a),
    shades: kt.length ? [[Math.max(0, Math.min(...kt) - 30), Math.min(end, Math.max(...kt) + 50), mix(INK, 0.6)]] : [], marks: nums.map((p, i) => p && ({ t: p.T, p: aft(p), n: i + 1, color: INK, label: `<b>${esc(when(p))}</b><br>${esc(p.tt)}` })).filter(Boolean), read: (s) => read(s[2]), label: "Win chance after every play" });
  read(byswing[0] || WPL[0]);
  const show = (p) => { if (p.wp == null) return; WC.go(p.T); read(p); };
  const goPlay = (i) => { const p = PL[i]; if (!p || p.wp == null) return; show(p); $("#n-swing").scrollIntoView({ block: "start", behavior: "smooth" }); };
  const app = $("#app");
  app.addEventListener("click", (e) => { const b = e.target.closest("[data-play]"); if (b) goPlay(+b.dataset.play); });
  app.addEventListener("keydown", (e) => { if (e.key !== "Enter") return; const b = e.target.closest("tr[data-play]"); if (b) goPlay(+b.dataset.play); });
  $("#pv").addEventListener("click", () => show(WPL[Math.max(0, cur - 1)])); $("#nx").addEventListener("click", () => show(WPL[Math.min(WPL.length - 1, cur + 1)]));
  const fs = { q: "all", b: "all", s: "all" };
  const drawPlays = () => { $("#plays").innerHTML = playRows(WPL.filter((p) => (fs.q === "all" || p.q === +fs.q) && (fs.b === "all" || p.pos === fs.b) && (fs.s === "all" || Math.abs(p.wpa || 0) >= 0.05))); $("#plays .scroll").classList.add("tall"); };
  lazy("plays", drawPlays);
  const press = (n, k, obj, fn) => bindSeg(n, (v) => { obj[k] = v; $$(`[data-${n}]`).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset[n] === String(v)))); fn(); });
  press("pq", "q", fs, drawPlays); press("pb", "b", fs, drawPlays); press("ps", "s", fs, drawPlays);

  const gread = (i, j) => { const r = D.grid[i], c = r.cells[j], tot = D.cols[j].replace("≤20", "20 or fewer").replace("51+", "51 or more").replace("-", " to ");
    $("#gread").innerHTML = `<b style="color:${nc(r.team)}">${esc(r.lab.replace("8+", "8 or more").replace(/(\d)-(\d)/, "$1 to $2"))}</b>, ${tot} total points${D.box[0] === i && D.box[1] === j ? " · the real final's square" : ""}${D.shade[0] === i && D.shade[1] === j ? " · the modeled final's square" : ""}<br><b>${c.p}%</b> of replays. ${c.top.length ? `Most often ${c.top.slice(0, 3).map(([x, y, s]) => `${Math.max(x, y)}-${Math.min(x, y)} (${s < 0.05 ? "under 0.1" : s.toFixed(1)}%)`).join(", ")}.` : "None of them landed here."}`; };
  $$(".nr-c").forEach((b) => b.addEventListener("click", () => { $$(".nr-c.sel").forEach((x) => x.classList.remove("sel")); b.classList.add("sel"); gread(...b.dataset.ij.split("-").map(Number)); }));
  gread(...D.box);
  lazy("dtw", () => { const lim = 28, m = new Map(); D.marg.forEach(([k, v]) => { const q = Math.max(-lim, Math.min(lim, k)); m.set(q, (m.get(q) || 0) + v); });
    const ks = [...Array(2 * lim + 1)].map((_, i) => i - lim).filter((k) => k !== 0);
    const side = (t, f) => ({ name: "", color: nc(t), width: 2.2, pts: ks.filter(f).map((k) => [k, m.get(k) || 0]) });
    lines($("#dmarg"), { series: [side(a, (k) => k <= 0), side(h, (k) => k >= 0)], xmin: -lim, xmax: lim, ymin: 0, h: 220, endLabels: false, yfmt: (v) => Math.round(v) + "%",
      xticks: (phone ? [-21, -7, 7, 21] : [-21, -14, -7, 0, 7, 14, 21]).map((k) => [k, k === 0 ? "0" : `${k > 0 ? h : a} +${Math.abs(k)}`]), label: "Final margin across the replays" }); });

  // drive strip: the graphic's two rows, one block a drive, tap to open it below
  const openDrive = (i) => { const o = $('details[data-deep="drives"]'); o.open = true; const d = $("#dr-" + i); d.open = true; d.scrollIntoView({ block: "center", behavior: "smooth" }); };
  if (!phone) responsive($("#dstrip"), (w) => {
    const LW = 96, top = 30, bh = 44, H = top + 2 * bh + 30, room = w - LW, svg = svgIn($("#dstrip"), w, H, "Every drive in order, by team, with how it ended");
    const s = DR.map((d) => Math.max(0, d.t1 - d.t0)), fl = Math.min(50, 0.96 * room / DR.length), k = Math.max(room - fl * DR.length, 0) / Math.max(s.reduce((x, y) => x + y, 0), 1);
    let wd = s.map((v) => fl + v * k); const sum = wd.reduce((x, y) => x + y, 0); wd = wd.map((v) => v * room / sum);
    [a, h].forEach((t, i) => { const y = top + i * (bh + 4); txt(svg, 0, y + bh / 2 + 5, nn(t), { "font-size": 15, "font-weight": 700, fill: nc(t) }); el("line", { x1: LW, x2: w, y1: y + bh / 2, y2: y + bh / 2, stroke: INK, "stroke-opacity": 0.12 }, svg); });
    txt(svg, 0, H - 8, "Score", { "font-size": 13 }); txt(svg, LW + 4, 12, "Q1", { "font-size": 13 });
    let x = LW, q = 1, lastS = -99; const fz = fl < 40 ? 11 : 13;
    DR.forEach((d, i) => { const y = top + (d.team === h ? bh + 4 : 0), W_ = wd[i], cxm = x + W_ / 2;
      if (d.q > q) { q = d.q; el("line", { x1: x, x2: x, y1: 14, y2: top + 2 * bh + 4, stroke: INK, "stroke-width": 1.5, "stroke-dasharray": "3 3" }, svg); txt(svg, x + 4, 12, q < 5 ? "Q" + q : "OT", { "font-size": 13 }); }
      const g = el("g", { tabindex: 0, role: "button", style: "cursor:pointer", "aria-label": `${nn(d.team)}: ${d.res}, ${yards(d.yds)}. Open its plays.` }, svg);
      el("rect", { x: x + 1, y, width: W_ - 2, height: bh, rx: 3, fill: good(d) ? nc(d.team) : INK, "fill-opacity": d.code === "TD" ? 1 : good(d) ? 0.72 : 0.07, stroke: bad(d) ? ACC : null, "stroke-width": 1.6 }, g);
      const c = good(d) ? PAPER : bad(d) ? ACC : INK; txt(g, cxm, y + 19, d.lab, { "text-anchor": "middle", "font-size": d.lab.length > 4 ? fz - 1 : fz, "font-weight": 700, fill: c }); txt(g, cxm, y + 36, sgn(d.yds, 0).replace("+", "") || "0", { "text-anchor": "middle", "font-size": 13, fill: good(d) ? PAPER : INK });
      d.nums.forEach((n, j) => { const nx = x + W_ - 7 - 17 * (d.nums.length - 1 - j); el("circle", { cx: nx, cy: y - 1, r: 8, fill: INK, stroke: PAPER, "stroke-width": 1.5 }, g); txt(g, nx, y + 3, n, { "text-anchor": "middle", "font-size": 11, "font-weight": 700, fill: PAPER }); });
      if (d.score) { const low = cxm - lastS < 40; lastS = low ? -99 : cxm; const t = el("text", { x: cxm, y: H - (low ? -4 : 8), "text-anchor": "middle", "font-size": 13, "font-weight": 700, fill: INK }, svg); [[d.score[0], nc(a)], ["-", INK], [d.score[1], nc(h)]].forEach(([v, f]) => { el("tspan", { fill: f }, t).textContent = v; }); }
      g.addEventListener("click", () => openDrive(i)); g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); openDrive(i); } });
      x += W_; });
    svg.setAttribute("viewBox", `0 0 ${w} ${H + 8}`);
  });
  $$(".nr-dr").forEach((d) => d.addEventListener("toggle", () => { const b = $(".nr-db", d); const q = DR[+d.dataset.dr]; if (d.open && !b.innerHTML) b.innerHTML = `<p class="sub">${esc(q.res)}. ${plural(q.n, "play")}, ${yards(q.yds)}, started at ${esc(spot(q.team, q.start))}.</p>${playRows(dplays(q))}`; }));
  $$(".nr-md").forEach((d) => d.addEventListener("toggle", () => { const b = $(".nr-mb", d); if (d.open && !b.innerHTML) b.innerHTML = matchBody(V.match[+d.dataset.m]); }));
  $$("[data-pl]").forEach((d) => d.addEventListener("toggle", () => { const b = d.lastElementChild; if (d.open && !b.innerHTML) b.innerHTML = playerCard(+d.dataset.pl); }));

  lazy("rare", () => $$(".nr-rare").forEach((box) => { const r = N.rarity[+box.dataset.i]; if (!r) return;
    responsive(box, (w) => { const H = 90, m = { l: 6, r: 6, t: 8, b: 20 }, svg = svgIn(box, w, H, `${r.label}: this game among all others`), n = r.hist.length, mxh = Math.max(...r.hist), Xs = (v) => m.l + (w - m.l - m.r) * (v - r.lo) / (r.hi - r.lo || 1), Y = (c) => m.t + (H - m.t - m.b) * (1 - c / mxh), bw = (r.hi - r.lo) / n;
      el("path", { d: path([[Xs(r.lo), Y(0)], ...r.hist.map((c, i) => [Xs(r.lo + (i + 0.5) * bw), Y(c)]), [Xs(r.hi), Y(0)]]) + " Z", fill: "#E2DACB", stroke: "#A99E8E" }, svg);
      const v = Math.max(r.lo, Math.min(r.hi, r.value)), f = (z) => (r.hi <= 1 ? pct(z) : String(Math.round(z * 2) / 2)); el("line", { x1: Xs(v), x2: Xs(v), y1: 2, y2: H - m.b, stroke: nc(win), "stroke-width": 3 }, svg);
      if (Xs(v) > 60) txt(svg, Xs(r.lo), H - 4, f(r.lo), { "font-size": 11 }); if (Xs(v) < w - 60) txt(svg, Xs(r.hi), H - 4, f(r.hi), { "font-size": 11, "text-anchor": "end" });
      txt(svg, Math.max(20, Math.min(w - 20, Xs(v))), H - 4, f(r.value), { "font-size": 12, "font-weight": 700, fill: nc(win), "text-anchor": "middle" }); }); }));

  const ws = { t: "all", g: "all" };
  const drawWho = () => { const rows = PY.map((x, i) => ({ ...x, i })).filter((x) => (ws.t === "all" || x.team === ws.t) && (ws.g === "all" || x.grp === ws.g));
    table($("#who"), [{ k: "name", label: "Player", cls: "l", fmt: (x) => `<button type="button" class="nr-link" data-who="${x.i}">${tn(x.team, x.name)}</button> <span class="sub">${esc(x.pos)}</span>`, sort: (x) => x.name },
      { k: "wpa", label: "Win chance", fmt: (x) => wc(x.wpa) }, { k: "epa", label: "EPA", fmt: (x) => sgn(x.epa, 1) }, { k: "n", label: "Plays" },
      { k: "sea", label: "Season EPA", fmt: (x) => (x.sea ? `${sgn(x.sea.epa, 1)} <span class="rk">${x.sea.rank ? ord(x.sea.rank) : ""}</span>` : "-"), sort: (x) => (x.sea ? x.sea.epa : null) }, { k: "l4", label: "Last 4 a game", fmt: (x) => (x.sea ? `${sgn(x.sea.l4, 1)} ${arrow(x.sea.tr)}` : "-"), sort: (x) => (x.sea ? x.sea.l4 : null) }], rows, { sort: "wpa", caption: "Every player", limit: 12, sticky: false }); };
  lazy("who", drawWho); press("wt", "t", ws, drawWho); press("wg", "g", ws, drawWho);
  $("#who").addEventListener("click", (e) => { const b = e.target.closest("[data-who]"); if (!b) return; const x = PY[+b.dataset.who]; $("#whocard").innerHTML = `<h3>${tn(x.team, x.name)} <span class="sub">${esc(x.pos)}${x.line ? ", " + esc(x.line) : ""}</span></h3>${playerCard(+b.dataset.who)}`; $("#whocard").scrollIntoView({ block: "nearest", behavior: "smooth" }); });

  Promise.all([teamFile(a), teamFile(h)]).then(([TA, TH]) => [[TA, "#cx-a", a], [TH, "#cx-h", h]].forEach(([Tm, sel, t]) => { if (!Tm) { $(sel).innerHTML = '<p class="sub">Season file not built.</p>'; return; }
    scatter($(sel), { pts: Tm.games.filter((g) => g.off != null).map((g) => ({ x: g.off, y: g.deff, team: t, color: g.gid === id ? nc(t) : mix(nc(t), 0.35), hl: g.gid === id, label: g.gid === id ? "This game" : "", tip: `<b>Week ${g.week} ${g.home ? "vs" : "at"} ${esc(g.opp)}</b><br>${g.pf}-${g.pa}<br>Offense ${sgn(g.off, 2)}, defense ${sgn(g.deff, 2)}` })), xlab: "Offense EPA per play →", ylab: "↑ Better defense (EPA allowed)", invertY: true, refX: 0, refY: 0, label: `${nn(t)} games this season` }); }));
}
