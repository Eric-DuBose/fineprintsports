/* The Fine Print, sport pages: shared helpers and charts. Plain ES modules, hand-written SVG, no outside libraries.
   House rules built in: no bar, pie, ring or donut charts; one font (inherited); win chances as whole percents;
   lines as whole or half points; every stat shows its number, league rank and recent trend. */

export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
export const ord = (n) => (n == null ? "-" : n + ((n % 100 >= 11 && n % 100 <= 13) ? "th" : ({ 1: "st", 2: "nd", 3: "rd" })[n % 10] || "th"));
/** Win chances: whole percents, never 0 or 100 for a game not yet decided. */
export const pc = (x) => {
  if (x == null || isNaN(x)) return "-";
  const v = Math.round(x * 100);
  if (x > 0 && v === 0) return "<1%";
  if (x < 1 && v === 100) return ">99%";
  return v + "%";
};
export const pct1 = (x) => (x == null || isNaN(x) ? "-" : (x * 100).toFixed(1) + "%");
export const f0 = (x) => (x == null || isNaN(x) ? "-" : Math.round(x).toString());
export const f1 = (x) => (x == null || isNaN(x) ? "-" : (+x).toFixed(1));
export const f2 = (x) => (x == null || isNaN(x) ? "-" : (+x).toFixed(2));
export const f3 = (x) => (x == null || isNaN(x) ? "-" : (+x).toFixed(3).replace(/^(-?)0\./, "$1."));
export const sgn = (x, d = 1) => {
  if (x == null || isNaN(x)) return "-";
  const a = Math.abs(x).toFixed(d);
  return (+a === 0 ? "" : x > 0 ? "+" : "−") + a;
};
/** A Fine Print line: whole or half points only. */
export const half = (x) => Math.round(Math.abs(x) * 2) / 2;
export const lineTxt = (x) => { const h = half(x); return h === 0 ? "Pick'em" : String(h).replace(".5", "½").replace(/^0½/, "½"); };
export const plural = (n, w, p) => `${n} ${n === 1 ? w : p || w + "s"}`;
export function fmtDate(s, o) {
  const [y, m, d] = String(s).slice(0, 10).split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-US", o || { month: "short", day: "numeric" });
}
export const longDate = (s) => fmtDate(s, { weekday: "long", month: "long", day: "numeric" });
export const etTime = (u) => new Date(/Z$|[+-]\d\d:?\d\d$/.test(u) ? u : u + "Z").toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZone: "America/New_York" }) + " ET";
export const t12 = (s) => { const [h, m] = String(s).split(":").map(Number); return `${(h + 11) % 12 + 1}:${String(m).padStart(2, "0")} ${h >= 12 ? "PM" : "AM"} ET`; };
export const addDays = (s, n) => { const [y, m, d] = s.split("-").map(Number); const x = new Date(Date.UTC(y, m - 1, d + n)); return x.toISOString().slice(0, 10); };
export const qs = (k) => new URLSearchParams(location.search).get(k);
export const mean = (a) => { const v = a.filter((x) => x != null && !isNaN(x)); return v.length ? v.reduce((s, x) => s + x, 0) / v.length : null; };

/* ---------- data ---------- */
const cache = {};
export async function get(sport, path) {
  const key = sport + "/" + path;
  if (!cache[key]) cache[key] = fetch(`/data/${sport}/${path}`).then((r) => { if (!r.ok) throw new Error(`${path}: ${r.status}`); return r.json(); });
  return cache[key];
}
export async function tryGet(sport, path) { try { return await get(sport, path); } catch (e) { return null; } }
export const logo = (sport, t, cls = "lg") => `<img class="${cls}" src="/logos/${sport}/${esc(t)}.${sport === "nfl" ? "png" : "svg"}" alt="" loading="lazy" onerror="this.style.visibility='hidden'">`;

/* ---------- colors ---------- */
export const INK = "#1A1612", MUT = "#5E554B", HAIR = "#CFC5B5", PAPER = "#F4EFE6", ACC = "#B4361B", UP = "#1E7B45";
export function mix(hex, a, bg = PAPER) {
  const p = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const [r, g, b] = p(hex), [R, G, B] = p(bg);
  return `rgb(${Math.round(r * a + R * (1 - a))},${Math.round(g * a + G * (1 - a))},${Math.round(b * a + B * (1 - a))})`;
}

/* ---------- SVG ---------- */
const NS = "http://www.w3.org/2000/svg";
export function el(tag, attrs, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) if (attrs[k] != null) e.setAttribute(k, attrs[k]);
  if (parent) parent.appendChild(e);
  return e;
}
export function txt(parent, x, y, s, a = {}) { const e = el("text", { x, y, "font-size": 12, fill: MUT, ...a }, parent); e.textContent = s; return e; }
/** Draw now and again whenever the box changes width. Calling it again on the same box replaces the drawing (set box._w = 0 first to force one). */
export function responsive(box, draw) {
  if (!box) return;
  box._draw = draw;
  const run = () => { const w = box.clientWidth; if (w > 60 && w !== box._w) { box._w = w; box._draw(w); } };
  if (!box._ro) { box._ro = new ResizeObserver(run); box._ro.observe(box); }
  run();
}
export function svgIn(box, w, h, label) {
  box.innerHTML = "";
  return el("svg", { viewBox: `0 0 ${w} ${h}`, width: "100%", role: "img", "aria-label": label }, box);
}
export const path = (pts) => "M" + pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" L");

/* ---------- tooltip ---------- */
let tipEl = null;
export function tip(ev, html) {
  if (!tipEl) { tipEl = document.createElement("div"); tipEl.className = "fp-tip"; tipEl.setAttribute("role", "status"); document.body.appendChild(tipEl); }
  tipEl.innerHTML = html; tipEl.style.display = "block";
  const w = tipEl.offsetWidth, h = tipEl.offsetHeight;
  const cx = ev.clientX ?? (ev.target.getBoundingClientRect().left + 10), cy = ev.clientY ?? ev.target.getBoundingClientRect().top;
  let x = cx + 14, y = cy + 14;
  if (x + w > innerWidth - 8) x = cx - w - 14;
  if (y + h > innerHeight - 8) y = cy - h - 14;
  tipEl.style.left = x + scrollX + "px"; tipEl.style.top = y + scrollY + "px";
}
export const untip = () => { if (tipEl) tipEl.style.display = "none"; };
/** Hover, tap and keyboard focus all show the same tooltip. */
export function hoverable(node, html) {
  node.setAttribute("tabindex", "0");
  node.addEventListener("pointerenter", (e) => tip(e, html));
  node.addEventListener("pointerdown", (e) => tip(e, html));
  node.addEventListener("pointerleave", untip);
  node.addEventListener("focus", (e) => { const r = node.getBoundingClientRect(); tip({ clientX: r.left + r.width / 2, clientY: r.top }, html); });
  node.addEventListener("blur", untip);
}

/* ---------- small pieces of page ---------- */
export const arrow = (t) => t ? `<span class="ar ${t}" title="${t === "up" ? "Better lately" : t === "down" ? "Worse lately" : "About the same lately"}">${t === "up" ? "▲" : t === "down" ? "▼" : "▬"}<span class="sr-only">${t === "up" ? " better lately" : t === "down" ? " worse lately" : " about the same lately"}</span></span>` : "";
/** Inline sparkline as an SVG string: last value dotted and labeled by the caller, dashed reference line. */
export function spark(vals, color = INK, { w = 90, h = 26, ref = null, lo = null, hi = null } = {}) {
  const v = vals.map((x) => (x == null || isNaN(x) ? null : +x));
  const ok = v.filter((x) => x != null);
  if (ok.length < 2) return "";
  const mn = lo ?? Math.min(...ok, ref ?? Infinity), mx = hi ?? Math.max(...ok, ref ?? -Infinity);
  const X = (i) => 3 + (w - 6) * i / (v.length - 1), Y = (x) => 3 + (h - 6) * (1 - (x - mn) / (mx - mn || 1));
  let d = "", pen = false;
  v.forEach((x, i) => { if (x == null) { pen = false; return; } d += (pen ? " L" : " M") + X(i).toFixed(1) + "," + Y(x).toFixed(1); pen = true; });
  const li = v.length - 1 - [...v].reverse().findIndex((x) => x != null);
  return `<svg class="spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true">${ref != null ? `<line x1="0" x2="${w}" y1="${Y(ref).toFixed(1)}" y2="${Y(ref).toFixed(1)}" stroke="${HAIR}" stroke-dasharray="2 2"/>` : ""}<path d="${d}" fill="none" stroke="${color}" stroke-width="1.6"/><circle cx="${X(li).toFixed(1)}" cy="${Y(v[li]).toFixed(1)}" r="2.6" fill="${color}"/></svg>`;
}
/** Number, league rank, recent value with trend: the house stat cell. */
export function statCell(m, fmt, { recent = "last 10" } = {}) {
  if (!m || m.v == null) return `<span class="sc">-</span>`;
  const l = m.l10 ?? m.l4;
  return `<span class="sc"><b>${esc(fmt(m.v))}</b> <span class="rk">${ord(m.rank)}</span> <span class="l10" title="${recent}">${l == null ? "" : esc(fmt(l))} ${arrow(m.trend)}</span></span>`;
}
export function toc(items) {
  return `<nav class="toc" aria-label="On this page">${items.map(([id, l]) => `<a href="#${id}">${esc(l)}</a>`).join("")}</nav>`;
}
export function seg(name, opts, cur, label) {
  return `<div class="seg sm" role="group" aria-label="${esc(label || name)}">${opts.map(([v, l]) => `<button type="button" data-${name}="${esc(v)}" aria-pressed="${String(v) === String(cur)}">${esc(l)}</button>`).join("")}</div>`;
}
export const section = (id, title, sub, body) => `<section class="blk" id="${id}"><div class="bh"><h2>${title}</h2>${sub ? `<p>${sub}</p>` : ""}</div>${body}</section>`;
export const note = (s) => `<p class="note">${s}</p>`;
export const loading = (msg = "Loading the numbers…") => `<p class="load">${esc(msg)}</p>`;
export function empty(msg) { return `<p class="empty">${msg}</p>`; }

/** Sortable table. cols: [{k, label, fmt(row), sort(row) -> number|string, cls, title}] */
export function table(box, cols, rows, { sort = null, desc = true, caption = "", rowAttr = null, sticky = true, limit = null, state = null } = {}) {
  // state: an object the caller keeps, so a table drawn again with new numbers stays sorted the way the reader left it
  let st = state && state.st ? state.st : { k: sort, d: desc }, all = !limit || rows.length <= limit;
  const draw = () => {
    const c = cols.find((x) => x.k === st.k);
    const r0 = c ? [...rows].sort((a, b) => { const x = c.sort ? c.sort(a) : a[c.k], y = c.sort ? c.sort(b) : b[c.k]; if (x == null) return 1; if (y == null) return -1; return (x < y ? -1 : x > y ? 1 : 0) * (st.d ? -1 : 1); }) : rows;
    const r = all ? r0 : r0.slice(0, limit);
    box.innerHTML = `<div class="scroll"><table>${caption ? `<caption class="sr-only">${esc(caption)}</caption>` : ""}<thead><tr>${cols.map((x) => `<th class="${x.cls || ""}" ${x.k === st.k ? `aria-sort="${st.d ? "descending" : "ascending"}"` : ""} ${x.title ? `title="${esc(x.title)}"` : ""}>${x.nosort ? esc(x.label) : `<button type="button" data-k="${esc(x.k)}">${esc(x.label)}</button>`}</th>`).join("")}</tr></thead><tbody>${r.map((row) => `<tr ${rowAttr ? rowAttr(row) : ""}>${cols.map((x, i) => `<td class="${x.cls || ""}${i === 0 && sticky ? " tm" : ""}">${x.fmt ? x.fmt(row) : esc(row[x.k])}</td>`).join("")}</tr>`).join("")}</tbody></table></div>${all ? "" : `<p><button type="button" class="showall">Show all ${rows.length}</button></p>`}`;
    const mb = $("button.showall", box); if (mb) mb.addEventListener("click", () => { all = true; draw(); });
    $$("th button", box).forEach((b) => b.addEventListener("click", () => { const k = b.dataset.k; st = { k, d: st.k === k ? !st.d : true }; if (state) state.st = st; draw(); }));
  };
  draw();
}

/* ---------- charts ---------- */

/** Win chance through a game, with a scrub line: drag, tap, or arrow keys. series: [[t, p_home]], marks: [{t, p, n, color, label}]. */
export function wpChart(box, { series, end, ticks, home, away, ch, ca, marks = [], shades = [], read, label = "Win chance through the game", bands = [] }) {
  let mover = null;
  const at = (t) => { let b = series[0]; for (const s of series) { if (s[0] <= t) b = s; else break; } return b; };
  responsive(box, (w) => {
    const H = Math.max(230, Math.min(360, w * 0.42)), m = { l: 44, r: 12, t: 16, b: 28 + bands.length * 16 };
    const svg = svgIn(box, w, H, label);
    const X = (v) => m.l + (w - m.l - m.r) * v / end, Y = (p) => m.t + (H - m.t - m.b) * (1 - p);
    shades.forEach(([s, e, c]) => el("rect", { x: X(s), width: Math.max(1, X(Math.min(e, end)) - X(s)), y: m.t, height: H - m.t - m.b, fill: c, opacity: 0.13 }, svg));
    [0, 0.25, 0.5, 0.75, 1].forEach((p) => el("line", { x1: m.l, x2: w - m.r, y1: Y(p), y2: Y(p), stroke: p === 0.5 ? INK : HAIR, "stroke-width": p === 0.5 ? 1.2 : 1 }, svg));
    [["100%", 1], ["50%", 0.5], ["100%", 0]].forEach(([t, p]) => txt(svg, m.l - 6, Y(p) + 4, t, { "text-anchor": "end", "font-size": 11 }));
    ticks.forEach(([v, lab, next]) => { if (v < end) { if (v > 0) el("line", { x1: X(v), x2: X(v), y1: m.t, y2: H - m.b, stroke: HAIR }, svg); txt(svg, X((v + Math.min(next ?? end, end)) / 2), H - m.b + 16, lab, { "text-anchor": "middle" }); } });
    txt(svg, m.l + 6, m.t + 13, `${home} ▲`, { fill: ch, "font-weight": 700 });
    txt(svg, m.l + 6, H - m.b - 7, `${away} ▼`, { fill: ca, "font-weight": 700 });
    const pts = series.map(([t, p]) => [X(t), Y(p)]);
    // fill above and below 50% in each team's color
    const clipUp = el("clipPath", { id: "cu" + box.id }, el("defs", {}, svg)); el("rect", { x: 0, y: 0, width: w, height: Y(0.5) }, clipUp);
    const clipDn = el("clipPath", { id: "cd" + box.id }, svg.querySelector("defs")); el("rect", { x: 0, y: Y(0.5), width: w, height: H }, clipDn);
    const area = path(pts) + ` L${pts[pts.length - 1][0]},${Y(0.5)} L${pts[0][0]},${Y(0.5)} Z`;
    el("path", { d: area, fill: ch, opacity: 0.16, "clip-path": `url(#cu${box.id})` }, svg);
    el("path", { d: area, fill: ca, opacity: 0.16, "clip-path": `url(#cd${box.id})` }, svg);
    el("path", { d: path(pts), fill: "none", stroke: INK, "stroke-width": 2, "stroke-linejoin": "round" }, svg);
    bands.forEach((b, i) => b.draw(svg, X, H - m.b + 22 + i * 16));
    marks.forEach((k) => {
      const c = el("circle", { cx: X(k.t), cy: Y(k.p), r: 9, fill: k.color || INK, stroke: PAPER, "stroke-width": 2 }, svg);
      if (k.n != null) txt(svg, X(k.t), Y(k.p) + 4, k.n, { "text-anchor": "middle", "font-size": 11, "font-weight": 700, fill: "#fff", "pointer-events": "none" });
      if (k.label) hoverable(c, k.label);
      c.addEventListener("click", () => mover && mover(k.t));
    });
    const cur = el("line", { y1: m.t, y2: H - m.b, stroke: ACC, "stroke-width": 1.5, opacity: 0 }, svg);
    const dot = el("circle", { r: 5, fill: ACC, opacity: 0 }, svg);
    const hit = el("rect", { x: m.l, y: 0, width: w - m.l - m.r, height: H - m.b, fill: "transparent", style: "touch-action:pan-y;cursor:crosshair" }, svg);
    let curT = 0;
    mover = (t) => { t = Math.max(0, Math.min(end, t)); curT = t; const s = at(t); cur.setAttribute("x1", X(t)); cur.setAttribute("x2", X(t)); cur.setAttribute("opacity", 1); dot.setAttribute("cx", X(s[0])); dot.setAttribute("cy", Y(s[1])); dot.setAttribute("opacity", 1); read && read(s, t); };
    const mv = (ev) => { const r = svg.getBoundingClientRect(); mover(((ev.clientX - r.left) * w / r.width - m.l) / (w - m.l - m.r) * end); };
    hit.addEventListener("pointermove", mv); hit.addEventListener("pointerdown", mv);
    svg.setAttribute("tabindex", "0");
    svg.setAttribute("aria-description", "Use the left and right arrow keys to step through the game, Home and End to jump.");
    svg.addEventListener("keydown", (e) => {
      const i = series.findIndex((s) => s[0] > curT);
      if (e.key === "ArrowRight") { const n = series[i < 0 ? series.length - 1 : i]; mover(n[0]); e.preventDefault(); }
      else if (e.key === "ArrowLeft") { const j = Math.max(0, (i < 0 ? series.length : i) - 2); mover(series[j][0]); e.preventDefault(); }
      else if (e.key === "Home") { mover(0); e.preventDefault(); } else if (e.key === "End") { mover(end); e.preventDefault(); }
    });
  });
  return { go: (t) => mover && mover(t) };
}

/** A win-chance series sampled every 15 seconds, with a step at each goal, so a chart never shows the old leader's chance once a goal is in. */
export function stepAtGoals(series, goals) {
  const out = [...series];
  for (const g of goals.filter((q) => q.wp != null)) {
    const i = out.findIndex((s) => s[0] > g.m), k = i < 0 ? out.length : i;
    if (k > 0) out.splice(k, 0, [g.m, out[k - 1][1]], [g.m, g.wp]);
  }
  return out;
}

/** Lines over a shared x axis (running totals, season trends). series: [{name, color, pts:[[x,y]], dash, step, width, label}] */
export function lines(box, { series, xmin = 0, xmax, ymin, ymax, xticks = [], yticks = null, yfmt = (v) => v, ref = null, label, h = null, dots = false, endLabels = true, refLabel = null, band = null, xfmt = null, hover = null }) {
  responsive(box, (w) => {
    const m = { l: 42, r: endLabels ? (w < 500 ? 96 : 120) : 14, t: 12, b: 26 };
    const H = Math.max(h || Math.max(200, Math.min(320, w * 0.4)), endLabels ? 14 * series.filter((x) => x.name).length + m.t + m.b : 0);   // room for every end label
    const all = series.flatMap((s) => s.pts.map((p) => p[1])).filter((v) => v != null);
    const lo = ymin ?? Math.min(...all, ref ?? Infinity), hi = ymax ?? Math.max(...all, ref ?? -Infinity);
    const xm = xmax ?? Math.max(...series.flatMap((s) => s.pts.map((p) => p[0])));
    const svg = svgIn(box, w, H, label);
    const X = (v) => m.l + (w - m.l - m.r) * (v - xmin) / (xm - xmin || 1), Y = (v) => m.t + (H - m.t - m.b) * (1 - (v - lo) / (hi - lo || 1));
    if (band) el("rect", { x: m.l, width: w - m.l - m.r, y: Y(band[1]), height: Math.abs(Y(band[0]) - Y(band[1])), fill: "#E6DECF" }, svg);
    (yticks || niceTicks(lo, hi, H < 240 ? 3 : 4)).forEach((v) => { el("line", { x1: m.l, x2: w - m.r, y1: Y(v), y2: Y(v), stroke: HAIR }, svg); txt(svg, m.l - 6, Y(v) + 4, yfmt(v), { "text-anchor": "end", "font-size": 11 }); });
    if (ref != null) { el("line", { x1: m.l, x2: w - m.r, y1: Y(ref), y2: Y(ref), stroke: INK, "stroke-dasharray": "4 3" }, svg); if (refLabel) txt(svg, w - m.r + 4, Y(ref) + 4, refLabel, { "font-size": 11 }); }
    let lastX = -1e9;
    xticks.forEach(([v, lab]) => { if (v < xmin || v > xm || X(v) - lastX < 36) return; lastX = X(v); el("line", { x1: X(v), x2: X(v), y1: m.t, y2: H - m.b, stroke: HAIR, "stroke-dasharray": "2 3" }, svg); txt(svg, X(v), H - 8, lab, { "text-anchor": "middle", "font-size": 11 }); });
    const ends = [];
    series.forEach((s) => {
      const p = s.pts.filter((q) => q[1] != null);
      if (!p.length) return;
      let d;
      if (s.step) { d = `M${X(p[0][0])},${Y(p[0][1])}`; for (let i = 1; i < p.length; i++) d += ` L${X(p[i][0])},${Y(p[i - 1][1])} L${X(p[i][0])},${Y(p[i][1])}`; }
      else d = path(p.map(([x, y]) => [X(x), Y(y)]));
      el("path", { d, fill: "none", stroke: s.color, "stroke-width": s.width || 2.4, "stroke-dasharray": s.dash || null, opacity: s.opacity ?? 1, "stroke-linejoin": "round" }, svg);
      if (dots || s.dots) p.forEach((q) => { const c = el("circle", { cx: X(q[0]), cy: Y(q[1]), r: s.r || 3, fill: q[3] || s.color, stroke: PAPER, "stroke-width": 1 }, svg); if (q[2]) hoverable(c, q[2]); });
      if (endLabels && s.name) ends.push({ y: Y(p[p.length - 1][1]), s, v: p[p.length - 1][1] });
    });
    ends.sort((a, b) => a.y - b.y);
    for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 14) ends[i].y = ends[i - 1].y + 14;
    for (let i = ends.length - 1, cap = H - 8; i >= 0; i--, cap -= 14) { if (ends[i].y <= cap) break; ends[i].y = cap; }   // stay inside the chart
    ends.forEach((e) => txt(svg, w - m.r + 6, e.y + 4, e.s.label ?? `${e.s.name} ${yfmt(e.v)}`, { fill: e.s.labelColor || e.s.color, "font-weight": 700, "font-size": 12 }));
    if (hover) {
      const cur = el("line", { y1: m.t, y2: H - m.b, stroke: ACC, opacity: 0 }, svg);
      const hit = el("rect", { x: m.l, y: 0, width: w - m.l - m.r, height: H - m.b, fill: "transparent", style: "touch-action:pan-y" }, svg);
      const mv = (ev) => { const r = svg.getBoundingClientRect(); const x = xmin + ((ev.clientX - r.left) * w / r.width - m.l) / (w - m.l - m.r) * (xm - xmin); const hx = hover(x); if (hx == null) return; cur.setAttribute("x1", X(hx)); cur.setAttribute("x2", X(hx)); cur.setAttribute("opacity", 1); };
      hit.addEventListener("pointermove", mv); hit.addEventListener("pointerdown", mv);
    }
  });
}

/** Round tick values covering [lo, hi]: steps of 1, 2, 2.5 or 5 times a power of ten. */
export function niceTicks(lo, hi, n = 4) {
  if (!(hi > lo)) return [lo];
  const raw = (hi - lo) / n, p = Math.pow(10, Math.floor(Math.log10(raw)));
  const st = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= raw);
  const out = [];
  for (let v = Math.ceil(lo / st - 1e-9) * st; v <= hi + 1e-9; v += st) out.push(+v.toFixed(6));
  return out;
}

/** Bump chart: rank over time, one line per team, hover or pick to highlight. series: {team: [[x, rank]]}. */
export function bump(box, { series, colors, names, n, xlabels = (x) => x, focus = [], top = 0, label = "Rank over time", logos = null }) {
  const keys = Object.keys(series);
  const lastRank = (k) => series[k][series[k].length - 1][1];
  let sel = new Set(focus.length || !top ? focus : keys.filter((k) => series[k].length && lastRank(k) <= top));
  const draw = (w) => {
    const H = Math.max(320, Math.min(560, n * 17 + 40)), m = { l: 30, r: 120, t: 10, b: 24 };
    const xs = [...new Set(keys.flatMap((k) => series[k].map((p) => p[0])))].sort();
    const svg = svgIn(box, w, H, label);
    const X = (x) => m.l + (w - m.l - m.r) * xs.indexOf(x) / Math.max(1, xs.length - 1), Y = (r) => m.t + (H - m.t - m.b) * (r - 1) / Math.max(1, n - 1);
    [1, Math.round(n / 4), Math.round(n / 2), Math.round(3 * n / 4), n].forEach((r) => txt(svg, m.l - 6, Y(r) + 4, ord(r), { "text-anchor": "end", "font-size": 10 }));
    const step = Math.max(1, Math.ceil(xs.length / Math.max(2, Math.floor((w - m.l - m.r) / 70))));
    xs.forEach((x, i) => { if (i % step === 0 || i === xs.length - 1) txt(svg, X(x), H - 6, xlabels(x), { "text-anchor": "middle", "font-size": 10 }); });
    const groups = {};
    const order = [...keys].sort((a, b) => (sel.has(a) ? 1 : 0) - (sel.has(b) ? 1 : 0));
    order.forEach((k) => {
      const on = sel.size === 0 || sel.has(k);
      const g = el("g", { "data-k": k, style: "cursor:pointer", tabindex: 0, role: "button", "aria-pressed": String(sel.has(k)), "aria-label": `${names[k] || k}, ${ord(series[k][series[k].length - 1][1])} now` }, svg); groups[k] = g;
      const p = series[k].map(([x, r]) => [X(x), Y(r)]);
      el("path", { d: path(p), fill: "none", stroke: on && sel.size ? colors[k] : sel.size ? HAIR : mix(colors[k], 0.55), "stroke-width": on && sel.size ? 3.2 : 1.6 }, g);
      el("path", { d: path(p), fill: "none", stroke: "transparent", "stroke-width": 10 }, g);
      const last = series[k][series[k].length - 1];
      if (on || sel.size === 0) txt(g, w - m.r + 6, Y(last[1]) + 4, `${ord(last[1])} ${names[k] || k}`, { fill: sel.size && !on ? MUT : colors[k], "font-size": sel.size && on ? 12 : 10, "font-weight": on && sel.size ? 700 : 400 });
      const tog = () => { sel.has(k) ? sel.delete(k) : sel.add(k); draw(box._w); box.dispatchEvent(new CustomEvent("pick", { detail: [...sel] })); const n2 = box.querySelector(`g[data-k="${k}"]`); if (n2) n2.focus(); };
      g.addEventListener("click", tog); g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); tog(); } });
      hoverable(g, `<b>${esc(names[k] || k)}</b><br>${series[k].slice(-6).map(([x, r]) => `${esc(xlabels(x))}: ${ord(r)}`).join("<br>")}`);
    });
  };
  responsive(box, draw);
  return { set: (arr) => { sel = new Set(arr); draw(box._w); } };
}

/** Scatter with a few labeled points and hover on all. pts: [{x, y, label, color, hl, tip, logo}] */
export function scatter(box, { pts, xlab, ylab, invertY = false, refX = null, refY = null, label, xfmt = (v) => v, yfmt = (v) => v, quad = null, sport = null, diag = false }) {
  responsive(box, (w) => {
    const H = Math.max(260, Math.min(420, w * 0.7)), m = { l: 46, r: 16, t: 18, b: 40 };
    const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
    const pad = (a, b) => [a - (b - a) * 0.08, b + (b - a) * 0.08];
    const [x0, x1] = pad(Math.min(...xs), Math.max(...xs)), [y0, y1] = pad(Math.min(...ys), Math.max(...ys));
    const svg = svgIn(box, w, H, label);
    const X = (v) => m.l + (w - m.l - m.r) * (v - x0) / (x1 - x0), Y = (v) => invertY ? m.t + (H - m.t - m.b) * (v - y0) / (y1 - y0) : m.t + (H - m.t - m.b) * (1 - (v - y0) / (y1 - y0));
    if (refX != null) el("line", { x1: X(refX), x2: X(refX), y1: m.t, y2: H - m.b, stroke: MUT, "stroke-dasharray": "3 3" }, svg);
    if (refY != null) el("line", { x1: m.l, x2: w - m.r, y1: Y(refY), y2: Y(refY), stroke: MUT, "stroke-dasharray": "3 3" }, svg);
    if (diag) { const a = Math.max(x0, y0), b = Math.min(x1, y1); el("line", { x1: X(a), y1: Y(a), x2: X(b), y2: Y(b), stroke: MUT, "stroke-dasharray": "4 3" }, svg); }
    if (quad) quad.forEach(([lab, ax, ay]) => txt(svg, ax < 0.5 ? m.l + 6 : w - m.r - 6, ay < 0.5 ? m.t + 12 : H - m.b - 8, lab, { "text-anchor": ax < 0.5 ? "start" : "end", "font-size": 11, "font-weight": 700, fill: MUT }));
    const nt = (lo, hi) => { const s = (hi - lo) / 4; const p = Math.pow(10, Math.floor(Math.log10(s))); const st = [1, 2, 2.5, 5, 10].map((k) => k * p).find((k) => k >= s); const out = []; for (let v = Math.ceil(lo / st) * st; v <= hi; v += st) out.push(+v.toFixed(6)); return out; };
    nt(x0, x1).forEach((v) => { el("line", { x1: X(v), x2: X(v), y1: H - m.b, y2: H - m.b + 4, stroke: MUT }, svg); txt(svg, X(v), H - m.b + 16, xfmt(v), { "text-anchor": "middle", "font-size": 11 }); });
    nt(y0, y1).forEach((v) => { el("line", { x1: m.l - 4, x2: m.l, y1: Y(v), y2: Y(v), stroke: MUT }, svg); txt(svg, m.l - 6, Y(v) + 4, yfmt(v), { "text-anchor": "end", "font-size": 11 }); });
    el("line", { x1: m.l, x2: w - m.r, y1: H - m.b, y2: H - m.b, stroke: MUT }, svg); el("line", { x1: m.l, x2: m.l, y1: m.t, y2: H - m.b, stroke: MUT }, svg);
    txt(svg, (m.l + w - m.r) / 2, H - 6, xlab, { "text-anchor": "middle", "font-size": 12, fill: INK });
    txt(svg, 4, m.t - 6, ylab, { "font-size": 12, fill: INK });
    const placed = [];
    const spot = (x, y, wd) => { let yy = y; for (let k = 0; k < 6; k++) { if (!placed.some((q) => Math.abs(q[1] - yy) < 14 && x < q[0] + q[2] && q[0] < x + wd)) break; yy += 15; } placed.push([x, yy, wd]); return yy; };
    [...pts].sort((a, b) => (a.hl ? 1 : 0) - (b.hl ? 1 : 0)).forEach((p) => {
      let node;
      if (p.hl && sport) { node = el("image", { href: `/logos/${sport}/${p.team}.${sport === "nfl" ? "png" : "svg"}`, x: X(p.x) - 14, y: Y(p.y) - 14, width: 28, height: 28 }, svg); }
      else node = el("circle", { cx: X(p.x), cy: Y(p.y), r: p.hl ? 6 : 4.5, fill: p.color, opacity: p.hl ? 1 : 0.75, stroke: PAPER }, svg);
      if (p.tip) hoverable(node, p.tip);
      if (p.label && p.hl) { const lx = X(p.x) + 16, wd = 7.2 * p.label.length; const right = lx + wd > w - 4; const x0 = right ? X(p.x) - 16 - wd : lx; txt(svg, right ? X(p.x) - 16 : lx, spot(x0, Y(p.y) + 4, wd), p.label, { fill: p.color, "font-weight": 700, "font-size": 13, "text-anchor": right ? "end" : "start" }); }
    });
  });
}

/** Radar by league rank: bigger shape is better (rank 1 at the rim). axes: [label], series: [{name, color, ranks:[...]}] */
export function radar(box, { axes, series, n = 32, label }) {
  responsive(box, (w) => {
    const W = Math.min(w, 420), R = Math.max(60, Math.min(W * 0.3, w / 2 - 92)), H = 2 * R + 104, cx = w / 2, cy = R + 54;
    const svg = svgIn(box, w, H, label);
    const ang = (i) => -Math.PI / 2 + 2 * Math.PI * i / axes.length;
    const pt = (i, f) => [cx + Math.cos(ang(i)) * R * f, cy + Math.sin(ang(i)) * R * f];
    [0.25, 0.5, 0.75, 1].forEach((f) => el("path", { d: path(axes.map((_, i) => pt(i, f))) + "Z", fill: "none", stroke: HAIR }, svg));
    axes.forEach((a, i) => {
      el("line", { x1: cx, y1: cy, x2: pt(i, 1)[0], y2: pt(i, 1)[1], stroke: HAIR }, svg);
      const sn = Math.sin(ang(i)); let [x, y] = pt(i, 1 + 12 / R); if (sn < -0.9) y -= 20; else if (sn > 0.3) y += 12;
      const t = txt(svg, x, y, a, { "text-anchor": Math.abs(x - cx) < 8 ? "middle" : x > cx ? "start" : "end", "font-size": 12, "font-weight": 700, fill: INK });
      const t2 = el("text", { x, y: y + 15, "text-anchor": t.getAttribute("text-anchor"), "font-size": 12 }, svg);
      series.forEach((s, k) => { const sp = el("tspan", { fill: s.color, "font-weight": 700 }, t2); sp.textContent = (k ? " vs " : "") + ord(s.ranks[i]); });
    });
    series.forEach((s) => {
      const p = s.ranks.map((r, i) => pt(i, 1 - (r - 1) / n * 0.9));
      el("path", { d: path(p) + "Z", fill: s.color, "fill-opacity": 0.12, stroke: s.color, "stroke-width": 2.5 }, svg);
      p.forEach((q, i) => { const c = el("circle", { cx: q[0], cy: q[1], r: 4, fill: s.color }, svg); hoverable(c, `<b>${esc(s.name)}</b>: ${esc(axes[i])}, ${ord(s.ranks[i])} of ${n}`); });
    });
  });
}

/** Distribution strip: smooth curve of all values, ticks for a subset, a bold line for this one. */
export function kde(vals, lo, hi, n = 80, bw = null) {
  const v = vals.filter((x) => x != null && !isNaN(x));
  const sd = Math.sqrt(mean(v.map((x) => (x - mean(v)) ** 2)) || 1);
  bw = bw || 1.06 * sd * Math.pow(v.length || 1, -0.2);
  const out = [];
  for (let i = 0; i <= n; i++) { const x = lo + (hi - lo) * i / n; let s = 0; for (const q of v) { const z = (x - q) / bw; s += Math.exp(-0.5 * z * z); } out.push([x, s]); }
  const mx = Math.max(...out.map((o) => o[1])) || 1;
  return out.map(([x, y]) => [x, y / mx]);
}
export function strip(box, { all, mine = [], value, color, lo, hi, fmt = (v) => v, label, loLab, hiLab }) {
  const K = kde(all, lo, hi);
  responsive(box, (w) => {
    const H = 66, m = 12;
    const svg = svgIn(box, w, H, label);
    const X = (v) => m + (w - 2 * m) * (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo);
    el("path", { d: path(K.map(([x, y]) => [X(x), 38 - y * 28])) + ` L${X(hi)},38 L${X(lo)},38 Z`, fill: "#E2DACB", stroke: "#A99E8E" }, svg);
    mine.forEach((v) => el("line", { x1: X(v), x2: X(v), y1: 40, y2: 48, stroke: MUT, "stroke-width": 1.4 }, svg));
    if (value != null) el("line", { x1: X(value), x2: X(value), y1: 4, y2: 50, stroke: color, "stroke-width": 4 }, svg);
    const vx = value != null ? Math.max(40, Math.min(w - 40, X(value))) : null;
    if (vx == null || vx - X(lo) > 70) txt(svg, X(lo), H - 4, loLab ?? fmt(lo), { "font-size": 11 });
    if (vx == null || X(hi) - vx > 70) txt(svg, X(hi), H - 4, hiLab ?? fmt(hi), { "font-size": 11, "text-anchor": "end" });
    if (value != null) txt(svg, Math.max(40, Math.min(w - 40, X(value))), H - 4, fmt(value), { "font-size": 12, "font-weight": 700, fill: color, "text-anchor": "middle" });
  });
}

/** Slope chart: rank (or value) at two points, one line per item. items: [{name, color, a, b}] lower is better when ranks. */
export function slope(box, { items, aLab, bLab, label, n }) {
  responsive(box, (w) => {
    const H = Math.max(220, n * 18 + 40), m = { l: 130, r: 130, t: 26, b: 10 };
    const svg = svgIn(box, w, H, label);
    const Y = (r) => m.t + (H - m.t - m.b) * (r - 1) / Math.max(1, n - 1);
    txt(svg, m.l, 14, aLab, { "text-anchor": "middle", "font-weight": 700, fill: INK });
    txt(svg, w - m.r, 14, bLab, { "text-anchor": "middle", "font-weight": 700, fill: INK });
    items.forEach((it) => {
      const moved = it.a !== it.b;
      el("line", { x1: m.l, x2: w - m.r, y1: Y(it.a), y2: Y(it.b), stroke: moved ? it.color : HAIR, "stroke-width": moved ? 2.6 : 1.2 }, svg);
      txt(svg, m.l - 8, Y(it.a) + 4, `${it.name} ${it.a}`, { "text-anchor": "end", fill: moved ? it.color : MUT, "font-weight": moved ? 700 : 400, "font-size": 12 });
      txt(svg, w - m.r + 8, Y(it.b) + 4, `${it.b} ${it.name}`, { fill: moved ? it.color : MUT, "font-weight": moved ? 700 : 400, "font-size": 12 });
    });
  });
}

/** Heat grid of numbers (score grids): cells hold text in team color graded by value; no fills (Eric's approved grid). */
export function numGrid({ rows, cols, cell, rowColor, title, selected = null, dashed = null }) {
  return `<div class="scroll"><table class="numgrid"><caption class="sr-only">${esc(title)}</caption><thead><tr><th></th>${cols.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead><tbody>${rows.map((r, i) => `<tr><th class="l" style="color:${rowColor(i)}">${esc(r)}</th>${cols.map((_, j) => { const c = cell(i, j); return `<td style="color:${c.color}" class="${selected && selected[0] === i && selected[1] === j ? "box" : ""}${dashed && dashed[0] === i && dashed[1] === j ? " dbox" : ""}">${esc(c.text)}</td>`; }).join("")}</tr>`).join("")}</tbody></table></div>`;
}

/* ---------- page plumbing ---------- */
export function mount(html) { const app = $("#app"); app.innerHTML = html; app.setAttribute("aria-busy", "false"); }
export function fail(e) {
  console.error(e);
  mount(`<div class="empty"><p><b>The numbers for this page aren't built yet.</b></p><p>The site's data is rebuilt every morning at 11 AM ET. If this page stays empty after that, the build log says why.</p><p class="note">${esc(e.message || e)}</p></div>`);
}
export function bindSeg(name, fn) { const bs = $$(`[data-${name}]`); bs.forEach((b) => b.addEventListener("click", () => { bs.forEach((x) => x.setAttribute("aria-pressed", x === b)); fn(b.dataset[name]); })); }
export function dayStrip(days, cur, href, counts) {
  return `<nav class="daystrip" aria-label="Pick a day">${days.map((d) => `<a href="${href(d)}" ${d === cur ? 'aria-current="true"' : ""}><small>${esc(fmtDate(d, { weekday: "short" }))}</small><b>${esc(fmtDate(d, { month: "short", day: "numeric" }))}</b>${counts ? `<small>${esc(counts(d))}</small>` : ""}</a>`).join("")}</nav>`;
}
export function scrollStripToEnd() { const s = $(".daystrip [aria-current=true]"); if (s) s.scrollIntoView({ block: "nearest", inline: "center" }); }
