/* A game's shots, drawn: both ends of the ice, every shot in order, running xG and the full list. Used by the finished game page
   (nhl-game.js) and the live one (nhl-live.js). A shot: {m, period?, team, who, type, d, x, y, xg, st, g, reb, rush, z, sog}. */
import { $, esc, f1, f2, INK, HAIR, PAPER, ACC, mix, el, txt, responsive, svgIn, hoverable, table, lines } from "./core.js";

export const HQ = 0.15;      // a high-quality chance: 15%+ to score
export const STR = { "5v5": "5-on-5", PP: "power play", PK: "short-handed", EN: "empty net", EA: "extra attacker", "4v4": "4-on-4" };
export const cap = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1).replace(/-/g, " ") : "");
export const perName = (p) => ["1st", "2nd", "3rd", "OT"][p - 1] || `${p - 3}OT`;
export const perOf = (s) => s.period ?? (s.m < 20 ? 1 : s.m < 40 ? 2 : s.m < 60 ? 3 : 4);
export const shotTip = (clock) => (s) => `<b>${esc(clock(s))}</b> ${esc(s.who || s.team)}<br>${esc(cap(s.type) || "Shot")}, ${Math.round(s.d)} ft · ${esc(STR[s.st] || s.st)}${s.reb ? " · rebound" : ""}${s.rush ? " · rush" : ""}<br>${Math.round(100 * s.xg)}% to score${s.g ? " · <b>Goal</b>" : s.sog ? " · saved" : " · missed"}`;

/* ---------- the full sheet: away net on the left, home net on the right ---------- */
function rinkSheet(svg, w, k, uid) {
  const hh = 85 * k, cy = hh / 2, gl = 11 * k, bl = 75 * k, R = 28 * k;
  el("rect", { x: 1, y: 1, width: w - 2, height: hh - 2, rx: R, fill: "#FBF8F2" }, svg);
  const defs = el("defs", {}, svg);
  const cp = el("clipPath", { id: "ice" + uid }, defs); el("rect", { x: 1, y: 1, width: w - 2, height: hh - 2, rx: R }, cp);
  const f = el("filter", { id: "hb" + uid, x: "-20%", y: "-20%", width: "140%", height: "140%" }, defs); el("feGaussianBlur", { stdDeviation: 4.3 * k }, f);
  return { hh, cy, gl, bl, R };
}
function rinkLines(svg, w, k, g) {
  const { hh, cy, gl, bl } = g;
  const ln = (x, c, sw, d) => el("line", { x1: x, x2: x, y1: 1, y2: hh - 1, stroke: c, "stroke-width": sw, "stroke-dasharray": d || null }, svg);
  ln(w / 2, ACC, Math.max(2, 1.1 * k), `${3.4 * k} ${2 * k}`); ln(bl, "#5E8FCB", Math.max(2.5, 1.4 * k)); ln(w - bl, "#5E8FCB", Math.max(2.5, 1.4 * k));
  ln(gl, ACC, 1.2); ln(w - gl, ACC, 1.2);
  [[gl, 1], [w - gl, -1]].forEach(([ex, s]) => {
    el("path", { d: `M${ex},${cy - 6 * k} A${6 * k},${6 * k} 0 0 ${s > 0 ? 1 : 0} ${ex},${cy + 6 * k}`, fill: "#9CC3F5", "fill-opacity": 0.55, stroke: ACC, "stroke-width": 1.2 }, svg);
    el("rect", { x: ex - (s > 0 ? 3.6 * k : 0), y: cy - 3 * k, width: 3.6 * k, height: 6 * k, rx: 2, fill: PAPER, stroke: INK, "stroke-width": 1.6 }, svg);
    const sl = [[0, -9], [20, -11], [20, 11], [0, 9]].map(([d, l]) => [ex + s * d * k, cy + l * k]);
    el("polyline", { points: sl.map((p) => p.map((v) => v.toFixed(1)).join(",")).join(" "), fill: "none", stroke: INK, "stroke-width": 1.3, "stroke-dasharray": "5 4" }, svg);
    [-22, 22].forEach((q) => el("circle", { cx: ex + s * 20 * k, cy: cy + q * k, r: 15 * k, fill: "none", stroke: ACC, "stroke-opacity": 0.35, "stroke-width": 1.1 }, svg));
  });
  el("rect", { x: 1, y: 1, width: w - 2, height: hh - 2, rx: 28 * k, fill: "none", stroke: INK, "stroke-width": 2.5 }, svg);
}

/** Shot map, away team shooting left. show: "key" (goals and big chances), "all" or "goal". number(s): what a goal's disc says. */
export function shotMap(box, keep, { a, h, gc, nm, show, tip, number }) {
  box._w = 0;
  responsive(box, (w) => {
    const k = w / 200, svg = svgIn(box, w, 85 * k, "Shot map, both ends"); const uid = "r" + Math.round(w);
    const gm = rinkSheet(svg, w, k, uid);
    const pt = (s) => { const px = gm.gl + s.x * k, py = Math.max(5 * k, Math.min(80 * k, gm.cy + s.y * k)); return s.team === a ? [px, py] : [w - px, 85 * k - py]; };
    const hg = el("g", { "clip-path": `url(#ice${uid})` }, svg), blur = el("g", { filter: `url(#hb${uid})` }, hg);
    keep.filter((s) => s.st !== "EN").forEach((s) => { const [x, y] = pt(s); el("circle", { cx: x, cy: y, r: (2.6 + 8.6 * Math.sqrt(Math.min(1, s.xg))) * k, fill: gc(s.team), "fill-opacity": Math.min(0.95, 0.05 + 2.6 * s.xg) }, blur); });
    rinkLines(svg, w, k, gm);
    const marks = keep.filter((s) => s.g || (s.xg >= HQ && s.st !== "EN")).map((s) => [s.team, ...pt(s)]);
    [a, h].forEach((t) => { const lx = t === a ? gm.gl + 10 * k : w - gm.gl - 10 * k;
      const room = (y_) => Math.min(99, ...marks.filter((q) => q[0] === t).map((q) => Math.hypot((q[1] - lx) * 0.5, q[2] - y_)));
      const ly = [gm.cy + 11 * k + Math.max(11, 3.6 * k), gm.cy - 11 * k - 4].sort((p, q) => room(q - 4) - room(p - 4))[0];
      txt(svg, lx, ly, "Inner slot", { "text-anchor": "middle", "font-size": Math.max(9, Math.min(13, 3.2 * k)), "font-weight": 700, fill: INK, "paint-order": "stroke", stroke: "#FBF8F2", "stroke-width": 3 }); });
    if (show === "all") keep.filter((s) => !s.g && s.xg < HQ).forEach((s) => { const [x, y] = pt(s); hoverable(el("circle", { cx: x, cy: y, r: Math.max(2.5, 1.1 * k), fill: gc(s.team), "fill-opacity": 0.6, stroke: "#FBF8F2", "stroke-width": 0.8 }, svg), tip(s)); });
    if (show !== "goal") keep.filter((s) => !s.g && s.st !== "EN" && s.xg >= HQ).forEach((s) => { const [x, y] = pt(s); hoverable(el("circle", { cx: x, cy: y, r: (1.15 + 3.7 * s.xg) * k, fill: "transparent", stroke: gc(s.team), "stroke-width": Math.max(2, 0.75 * k) }, svg), tip(s)); });
    const pk = keep.filter((s) => s.g).map((s) => { const [x, y] = pt(s); return { s, x, y, X: x, Y: y }; }); const RR = Math.max(8, 3.7 * k);
    for (let it = 0; it < 120; it++) for (let i = 0; i < pk.length; i++) for (let j = i + 1; j < pk.length; j++) { const p = pk[i], q = pk[j]; let dx = q.X - p.X, dy = q.Y - p.Y, d = Math.hypot(dx, dy) || 0.01; if (d < 2 * RR + 3) { if (d < 0.5) { dx = 0; dy = 1; d = 1; } const mv = (2 * RR + 3 - d) / 2; p.X -= dx / d * mv; p.Y -= dy / d * mv; q.X += dx / d * mv; q.Y += dy / d * mv; } }
    pk.forEach(({ s, x, y, X, Y }) => { const c = gc(s.team), nx = s.team === a ? gm.gl : w - gm.gl;
      el("line", { x1: x, y1: y, x2: nx, y2: gm.cy + Math.max(-2.4 * k, Math.min(2.4 * k, (y - gm.cy) * 0.12)), stroke: c, "stroke-width": 2.2, "stroke-dasharray": "1 5", "stroke-linecap": "round" }, svg);
      if (Math.hypot(X - x, Y - y) > 3) el("line", { x1: x, y1: y, x2: X, y2: Y, stroke: c, "stroke-width": 1.8 }, svg); });
    pk.forEach(({ s, X, Y }) => { const g_ = el("g", {}, svg); el("circle", { cx: X, cy: Y, r: RR, fill: gc(s.team), stroke: "#FBF8F2", "stroke-width": 2.2 }, g_); txt(g_, X, Y + RR * 0.42, number(s), { "text-anchor": "middle", "font-size": RR * 1.2, "font-weight": 700, fill: "#FBF8F2" }); hoverable(g_, tip(s)); });
    [[a, gm.bl - 3 * k, "end"], [h, w - gm.bl + 3 * k, "start"]].forEach(([t, x, an]) => { const fz = Math.max(11, Math.min(18, 4.2 * k)), wd = 0.55 * fz * (nm(t).length + 6), x0 = an === "end" ? x - wd : x;
      const hit = (y_) => pk.some((q) => q.X > x0 - RR && q.X < x0 + wd + RR && Math.abs(q.Y - (y_ - fz / 3)) < fz / 2 + RR);
      const yb = 85 * k - 4 * k, yt = 4 * k + fz; txt(svg, x, hit(yb) && !hit(yt) ? yt : yb, `${nm(t)} shots`, { "text-anchor": an, "font-size": fz, "font-weight": 700, fill: gc(t), "paint-order": "stroke", stroke: "#FBF8F2", "stroke-width": 4 }); });
  });
}

/** Every shot in order, a lane for each period. pps: [start minute, team, end minute]. */
export function shotLanes(box, shots, { a, h, gc, tip, periods, pps, end }) {
  box._w = 0;
  responsive(box, (w) => {
    const lb = 42, rw = w < 560 ? 70 : 92, x1 = w - rw, lane = 22, pitch = 2 * lane + 18, H = periods.length * pitch + 6;
    const svg = svgIn(box, w, H, "Every unblocked shot in order, by period");
    periods.forEach((p, i) => {
      const t0 = (p - 1) * 20, len = 20, tEnd = p >= 4 ? end : t0 + 20, y0 = 4 + i * pitch, X = (m) => lb + (x1 - lb) * Math.max(0, Math.min(1, (m - t0) / len));
      el("line", { x1: 0, x2: w, y1: y0 + pitch - 4, y2: y0 + pitch - 4, stroke: INK, "stroke-width": 1.2 }, svg);
      txt(svg, 0, y0 + lane + 5, perName(p), { "font-size": 14, "font-weight": 700, fill: INK });
      pps.forEach(([s, t, e]) => { const s0 = Math.max(s, t0), e0 = Math.min(e, t0 + len); if (e0 > s0) el("rect", { x: X(s0), width: Math.max(2, X(e0) - X(s0)), y: y0, height: 2 * lane, fill: mix(gc(t), 0.22) }, svg); });
      [a, h].forEach((t, j) => {
        const yy = y0 + lane * j + lane / 2;
        el("line", { x1: lb, x2: X(Math.max(tEnd, t0 + 5)), y1: y0 + lane, y2: y0 + lane, stroke: HAIR }, svg);
        shots.filter((s) => s.team === t && perOf(s) === p).forEach((s) => {
          let n;
          if (s.g) n = txt(svg, X(s.m), yy + 6, "G", { "text-anchor": "middle", "font-size": 16, "font-weight": 700, fill: gc(t) });
          else if (s.xg >= HQ && s.st !== "EN") n = el("path", { d: `M${X(s.m)},${yy - 6} L${X(s.m) + 6},${yy + 5} L${X(s.m) - 6},${yy + 5} Z`, fill: gc(t) }, svg);
          else n = el("circle", { cx: X(s.m), cy: yy, r: 3, fill: gc(t), "fill-opacity": 0.75 }, svg);
          hoverable(n, tip(s));
        });
        const xp = shots.filter((s) => s.team === t && perOf(s) === p && s.st !== "EN").reduce((q, s) => q + s.xg, 0);
        txt(svg, w, yy + 5, `${t} ${f2(xp)}`, { "text-anchor": "end", "font-size": 14, "font-weight": 700, fill: gc(t) });
      });
    });
  });
}

/** Running xG for both teams, a dot where each goal went in. */
export function runningXg(box, shots, { a, h, gc, nm, clock, end }) {
  const of = (t) => shots.filter((s) => s.team === t && s.st !== "EN");
  const series = [a, h].map((t) => { let c = 0; const pts = [[0, 0]]; of(t).forEach((s) => { c += s.xg; pts.push([s.m, c]); }); pts.push([end, c]); return { name: nm(t), color: gc(t), pts, step: true }; });
  [a, h].forEach((t) => { let c = 0; const gp = []; of(t).forEach((s) => { c += s.xg; if (s.g) gp.push([s.m, c, `<b>${esc(clock(s))}</b> ${esc(s.who)} scores, ${Math.round(100 * s.xg)}% chance`]); }); if (gp.length) series.push({ name: "", color: gc(t), pts: gp, dots: true, r: 5, width: 0.01 }); });
  box._w = 0;
  lines(box, { series, xmax: end, yfmt: f1, label: "Running expected goals, no empty net", xticks: [[20, "2nd"], [40, "3rd"], ...(end > 60 ? [[60, "OT"]] : [])], ymin: 0 });
}

/** Every shot as a sortable table. cum: Map of shot to its team's xG so far. */
export function shotTable(box, rows, { gc, cum, clock, state = null }) {
  table(box, [
    { k: "m", label: "Time", cls: "l", fmt: (s) => esc(clock(s)), sort: (s) => -s.m },
    { k: "who", label: "Shooter", cls: "l", fmt: (s) => `<b class="pn" style="color:${gc(s.team)}">${esc(s.who || s.team)}</b>`, sort: (s) => s.who },
    { k: "type", label: "Shot", cls: "l", fmt: (s) => esc(cap(s.type)) + (s.reb ? " <span class=\"sub\">rebound</span>" : "") + (s.rush ? " <span class=\"sub\">rush</span>" : "") },
    { k: "d", label: "Feet", fmt: (s) => Math.round(s.d) }, { k: "z", label: "Zone", cls: "l", fmt: (s) => esc(s.z || "") },
    { k: "st", label: "Strength", cls: "l", fmt: (s) => esc(STR[s.st] || s.st) },
    { k: "xg", label: "xG", fmt: (s) => `<b>${f2(s.xg)}</b>` },
    { k: "g", label: "Result", cls: "l", fmt: (s) => (s.g ? `<b style="color:${gc(s.team)}">Goal</b>` : s.sog ? "Saved" : "Missed"), sort: (s) => 2 * s.g + s.sog },
    { k: "cum", label: "Team xG so far", fmt: (s) => f2(cum.get(s)), sort: (s) => cum.get(s) },
  ], rows, { caption: "Every unblocked shot", sticky: false, state });
  $(".scroll", box).classList.add("tall");
}
