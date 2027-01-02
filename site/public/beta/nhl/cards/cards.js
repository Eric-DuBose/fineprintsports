/* NHL player rating cards, live: the card Eric approved on Dec 31 2026 (nhl/players/rating_card.py), with every box, number and season open to a tap.
   Data: ./data/, written every night by nhl/players/cards.py. This page prints what is in it and works nothing out except pay differences. */
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const nth = (n) => n + (n % 100 > 10 && n % 100 < 14 ? "th" : ({ 1: "st", 2: "nd", 3: "rd" })[n % 10] || "th");
const INK = "#1A1612", BLUE = "#0B4EA2", RED = "#C0311E", M = "\u2212", ROOT = new URL("./data/", import.meta.url), THIRD = ["Bottom", "Middle", "Top"];
const long = (d) => new Date(d + "T12:00").toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" });
const plain = (s) => s.normalize("NFKD").replace(/[\u0300-\u036f.]/g, "").toLowerCase();
const load = {}, get = (p) => (load[p] ??= fetch(new URL(p, ROOT)).then((r) => { if (!r.ok) throw Error(`${p}: ${r.status}`); return r.json(); }).catch((e) => { delete load[p]; throw e; }));
const logo = (t) => `<img class="lg" src="/logos/nhl/${esc(t)}.svg" alt="${esc(t)}" onerror="this.style.visibility='hidden'">`;

/** The box colors of the card: the team's own color at 99, fading evenly to a pale tint of it at 1. White text wherever that is easy to read. */
export function ramp(hex) {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)), lin = (v) => (v / 255 <= .04045 ? v / 255 / 12.92 : ((v / 255 + .055) / 1.055) ** 2.4);
  return (p) => { const a = .07 + .93 * p / 99, m = c.map((v) => Math.round(v * a + 255 * (1 - a))), y = .2126 * lin(m[0]) + .7152 * lin(m[1]) + .0722 * lin(m[2]); return `background:rgb(${m});color:${1.05 / (y + .05) > 3.8 ? "#fff" : INK}`; };
}
/* what each box and line means is in index.json ("words", from nhl/players/card_guide.py), so the site and the app say the same thing */
let IX, ME, VS, shade, shade2, view = { yrs: ["offense", "defense"], cap: false, pay: null };
const q = () => new URLSearchParams(location.search), byId = (i) => IX.players.find((p) => p[0] === +i);
const go = (id, vs, push = true) => { const u = new URL(location.href); u.search = ""; if (id) u.searchParams.set("id", id); if (vs) u.searchParams.set("vs", vs); if (push) history.pushState(null, "", u); route(); };

/* ---------- find a player ---------- */
function finder(box, label, pick, filter = () => true) {
  box.innerHTML = `<input type="search" placeholder="${esc(label)}" aria-label="${esc(label)}" autocomplete="off"><div class="hits" hidden></div>`;
  const i = $("input", box), h = $(".hits", box); let at = 0, hits = [];
  const draw = () => {
    const s = plain(i.value.trim()); hits = s ? IX.players.filter((p) => filter(p) && plain(p[1]).split(/[\s-]/).concat(plain(p[1])).some((w) => w.startsWith(s))).slice(0, 8) : []; at = 0;
    h.hidden = !s; h.innerHTML = hits.map((p, k) => `<button type="button" data-k="${k}" aria-selected="${k === at}">${logo(p[2])}${esc(p[1])}<span>${p[5] == null ? "Not rated yet" : p[5]}</span></button>`).join("") || (s ? `<p style="padding:4px 12px">No player this season by that name.</p>` : "");
  };
  i.addEventListener("input", draw);
  i.addEventListener("keydown", (e) => { if (e.key === "Escape") h.hidden = true; if (e.key === "Enter" && hits[at]) pick(hits[at][0]); if (e.key.startsWith("Arrow") && hits.length && /Up|Down/.test(e.key)) { e.preventDefault(); at = (at + (e.key === "ArrowDown" ? 1 : hits.length - 1)) % hits.length; $$("button", h).forEach((b, k) => b.setAttribute("aria-selected", k === at)); } });
  h.addEventListener("click", (e) => { const b = e.target.closest("[data-k]"); if (b) pick(hits[b.dataset.k][0]); });
}

/* ---------- every player ---------- */
function listPage() {
  const s = { pos: q().get("pos") || "", team: q().get("team") || "", n: 50 };
  $("#app").innerHTML = `<div class="bar"><div class="find" id="find"></div><select id="pos" aria-label="Position"><option value="">All positions</option><option value="F">Forwards</option><option value="D">Defensemen</option><option value="G">Goalies</option></select>
    <select id="team" aria-label="Team"><option value="">All teams</option>${Object.entries(IX.teams).map(([k, t]) => `<option value="${k}">${esc(t.name)}</option>`).join("")}</select></div>
    <h2>Every player <span id="cnt"></span></h2><div class="list" id="list"></div>
    <p class="foot">Overall is a percentile among players at the same position, so a forward's 80 and a defenseman's 80 come from different groups. Skaters are rated from 200 five-on-five minutes, goalies from 10 games.</p>`;
  finder($("#find"), "Find a player", (id) => go(id));
  const draw = () => {
    const L = IX.players.filter((p) => (!s.pos || p[4] === s.pos) && (!s.team || p[2] === s.team)); $("#cnt").textContent = `${L.length} players, ${L.filter((p) => p[5] != null).length} rated`;
    $("#list").innerHTML = L.slice(0, s.n).map((p) => `<button type="button" class="lad" data-id="${p[0]}">${logo(p[2])}<span class="n"><b>${esc(p[1])}</b> <small>${p[3]}${p[8] ? `, ${p[8]}` : ""}</small></span>${p[5] == null ? "<small>Not rated yet</small>" : `<small>${nth(p[6])} of ${IX.n[p[4]]}</small><i class="chip" style="${ramp(IX.teams[p[2]].ink)(p[5])}">${p[5]}</i>`}</button>`).join("") + (L.length > s.n ? `<p><button type="button" class="btn" id="more">Show 100 more</button></p>` : "");
    if ($("#more")) $("#more").onclick = () => { s.n += 100; draw(); };
  };
  for (const k of ["pos", "team"]) { $("#" + k).value = s[k]; $("#" + k).onchange = (e) => { s[k] = e.target.value; s.n = 50; const u = new URL(location.href); s[k] ? u.searchParams.set(k, s[k]) : u.searchParams.delete(k); history.replaceState(null, "", u); draw(); }; }
  $("#list").addEventListener("click", (e) => { const b = e.target.closest("[data-id]"); if (b) go(b.dataset.id); }); draw();
}

/* ---------- charts by season: drag or tap for one year ---------- */
const NS = "http://www.w3.org/2000/svg";
function chart(box, { series, lo, hi, fmt, grid = [], label, say, shadeGap, H = 210 }) {
  const years = [...new Set(series.flatMap((s) => s.pts.map((p) => p[0])))].sort((a, b) => a - b), W = 340, L = 20, R = 20, T = 26, B = 32, x = (y) => (years.length < 2 ? W / 2 : L + (W - L - R) * years.indexOf(y) / (years.length - 1)), Y = (v) => T + (H - T - B) * (hi - v) / (hi - lo);
  const seg = (p) => { let d = "", pen = false; for (const [y, v] of p) { if (v == null) { pen = false; continue; } d += `${pen ? "L" : "M"}${x(y).toFixed(1)},${Y(v).toFixed(1)}`; pen = true; } return d; };
  const solo = series.length === 1; let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">` + [0, ...grid].map((g) => `<line x1="0" x2="${W}" y1="${Y(g)}" y2="${Y(g)}" stroke="${INK}" stroke-opacity="${g ? .15 : .45}"/>`).join("");
  if (shadeGap) { const [a, b] = series.map((s) => new Map(s.pts)); for (let i = 1; i < years.length; i++) { const [u, v] = [years[i - 1], years[i]], p = [a.get(u), a.get(v), b.get(u), b.get(v)]; if (p.some((z) => z == null)) continue;
    const d = p[0] - p[2], e = p[1] - p[3], cut = d * e >= 0 ? [0, 1] : [0, d / (d - e), 1], at = (k, t) => [x(u) + t * (x(v) - x(u)), Y(p[k]) + t * (Y(p[k + 1]) - Y(p[k]))];
    for (let j = 1; j < cut.length; j++) { const m = (cut[j - 1] + cut[j]) / 2; s += `<polygon points="${[at(0, cut[j - 1]), at(0, cut[j]), at(2, cut[j]), at(2, cut[j - 1])].map((z) => z.join()).join(" ")}" fill="${d + (e - d) * m >= 0 ? BLUE : RED}" fill-opacity=".18"/>`; } } }
  for (const r of series) { s += `<path d="${seg(r.pts)}" fill="none" stroke="${r.color}" stroke-width="${r.dash ? 2.6 : 3.6}" ${r.dash ? 'stroke-dasharray="6 5"' : ""} stroke-linejoin="round"/>`; r.pts.forEach(([y, v]) => { if (v != null) s += `<circle cx="${x(y)}" cy="${Y(v)}" r="${r.dash ? 3.4 : 5}" fill="${y === years.at(-1) ? "#fff" : r.color}" stroke="${r.color}" stroke-width="2.6"/>`; }); }
  const tags = years.map((y) => { const at = series.map((r) => [r, r.pts.find((p) => p[0] === y)?.[1]]).filter((p) => p[1] != null && !p[0].quiet).sort((a, b) => b[1] - a[1]).map(([r, v]) => ({ r, v, y: Y(v) - 11 })); if (at.length > 2 && !solo) return "";
    if (at.length === 2) { if (at[1].y - at[0].y < 40) at[1].y += 33; } return at.map((a) => `<text x="${x(y)}" y="${a.y}" text-anchor="middle" font-size="14.5" font-weight="800" fill="${a.r.color}" stroke="#FBF9F5" stroke-width="4" paint-order="stroke">${fmt(a.v)}</text>`).join(""); }).join("");
  s += tags + years.map((y) => `<text x="${x(y)}" y="${H - 7}" text-anchor="middle" font-size="15" font-weight="700" fill="${INK}">${y}</text>`).join("") + `<line class="cur" y1="${T - 12}" y2="${H - B}" stroke="${INK}" stroke-opacity=".5" stroke-dasharray="3 3" visibility="hidden"/></svg>`;
  box.innerHTML = s; const svg = $("svg", box), cur = $(".cur", svg), near = (e) => { const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width, y = years.reduce((a, b) => (Math.abs(x(b) - px) < Math.abs(x(a) - px) ? b : a)); cur.setAttribute("x1", x(y)); cur.setAttribute("x2", x(y)); cur.setAttribute("visibility", "visible"); say(y); };
  svg.addEventListener("pointermove", near); svg.addEventListener("pointerdown", near); say(years.at(-1));
}

/* ---------- the card ---------- */
const last = (n) => n.split(" ").slice(1).join(" ") || n;
function tile(k, n) {
  const G = ME.G === "G"; let look, big, sub, no = false;
  if (G) { const v = ME.st[k]; if (!v) { look = null; no = true; sub = "No shots yet"; } else { look = shade(v[1]); big = v[1]; sub = `${v[0]}, ${nth(v[2])}`; } }
  else { const v = ME.parts[k]; if (!v) no = true; else if (v.third != null) { look = shade([17, 50, 83][v.third]); big = v.goals; sub = `goals<br>${THIRD[v.third]} third`; } else if (v.pct == null) { big = v.goals; sub = "goals<br>Too close to rank"; } else { look = shade(v.pct); big = v.pct; sub = `${v.goals} goals<br>${nth(v.rank)}`; } }
  let other = ""; if (VS?.rated && (VS.G === "G") === G) { const v = G ? VS.st[k] : VS.parts[k]; other = `<em>${esc(last(VS.name))} ${v ? (G ? v[1] : v.pct ?? v.goals) : "n/a"}</em>`; }
  return no ? `<div class="tile na"><u>${esc(n)}</u><b>n/a</b>${sub || "Does not<br>play it"}${other}</div>` : `<button type="button" class="tile${look ? "" : " plain"}" style="${look || ""}" data-open="${G ? "st" : "part"}:${k}"><u>${esc(n)}</u><b>${big}</b>${sub}${other}</button>`;
}
const chip = (v, k, sh) => (v && v[1] != null ? `<i class="${ME.plain.includes(k) ? "plain" : ""}" style="${ME.plain.includes(k) ? "" : sh(v[1])}">${v[1]}</i>` : "");
function row(k, n) { const v = ME.st[k], w = VS?.st[k]; return v ? `<button type="button" class="row" data-open="st:${k}"><span>${esc(n)}</span><b>${v[0]}</b>${chip(v, k, shade)}${VS ? (w ? chip(w, k, shade2) || `<small>${w[0]}</small>` : "<small>n/a</small>") : ""}</button>` : `<div class="row"><span>${esc(n)}</span><small>${["speed", "bursts", "shot", "miles60", "oz"].includes(k) ? "Not available" : "Too little to show"}</small></div>`; }

function cardPage() {
  const c = ME, T = IX.teams[c.team], G = c.G === "G"; document.documentElement.style.setProperty("--team", T.ink); document.title = `${c.name} · The Fine Print`; shade = ramp(T.ink); shade2 = VS ? ramp(IX.teams[VS.team].ink) : null;
  const rank = IX.players.filter((p) => p[4] === c.G && p[5] != null).sort((a, b) => a[6] - b[6]), i = rank.findIndex((p) => p[0] === c.id), cut = G ? 9 : c.G === "D" ? 4 : 5, tiles = c.tiles || [];
  $("#app").innerHTML = `<div class="bar"><button type="button" class="btn" id="all">All players</button><div class="find" id="find"></div>${VS ? `<button type="button" class="btn" id="drop">Stop comparing</button>` : `<button type="button" class="btn" id="cmp">Compare</button>`}
      ${i > 0 ? `<button type="button" class="btn" data-id="${rank[i - 1][0]}" aria-label="Next better: ${esc(rank[i - 1][1])}">↑ ${nth(rank[i - 1][6])}</button>` : ""}${i >= 0 && i < rank.length - 1 ? `<button type="button" class="btn" data-id="${rank[i + 1][0]}" aria-label="Next worse: ${esc(rank[i + 1][1])}">↓ ${nth(rank[i + 1][6])}</button>` : ""}</div>
    <div class="hero"><div class="art"><img src="/logos/nhl/${c.team}.svg" alt="${esc(T.name)}"></div><div class="who"><h1>${esc(c.name)}</h1><p>${[c.job, c.age].filter(Boolean).join(", ")}. ${c.pay ? esc(c.pay) : "Pay not on file"}</p></div>
      ${c.rated ? `<button type="button" class="all" data-open="all">Overall<b>${c.all[0]}</b>${nth(c.all[1])} of ${c.n} ${c.group}${c.total ? `<br>${c.total} goals in all` : ""}</button>` : `<div class="all">Overall<b>n/a</b>Not rated yet</div>`}</div>
    ${VS ? `<div class="need"><span class="vs">${logo(VS.team)}<span>Against <b>${esc(VS.name)}</b>${VS.rated ? `, ${VS.all[0]} overall, ${nth(VS.all[1])} of ${VS.n} ${VS.group}` : ", not rated yet"}. His numbers are second in every box.${VS.G !== c.G ? ` Percentiles come from different groups here: ${c.group} and ${VS.group}.` : ""}</span></span></div>` : ""}
    ${c.rated ? "" : `<div class="need"><b>Not enough to rate yet.</b> He has ${c.need[0]} of the ${c.need[1]} ${c.need[2]} we ask for before ranking anyone. His numbers so far are below, without percentiles.</div>`}
    ${c.rated ? `<h2>${G ? "Where he stops them" : "How he rates"} <span>${G ? "percentile, save percentage or goals saved per 100 shots, and rank" : "percentile, goals added a season against an average player, and rank"}</span></h2>
    <div class="parts ${c.G.toLowerCase()}">${G ? `<div class="tiles">${tiles.map((t) => tile(...t)).join("")}</div>` : `<div><h3>At 5-on-5</h3><div class="tiles">${tiles.slice(0, cut).map((t) => tile(...t)).join("")}</div></div><div><h3>Special teams and penalties</h3><div class="tiles">${tiles.slice(cut).map((t) => tile(...t)).join("")}</div></div>`}</div>` : ""}
    <h2>This season <span>${c.rated ? "with rank" : ""}</span></h2><div class="line">${c.line.map(([k, n]) => { const v = c.st[k], w = VS?.st[k]; return `<button type="button" ${v ? `data-open="st:${k}"` : "disabled"}><u>${esc(n)}</u><b>${v ? v[0] : "n/a"}</b>${v?.[2] ? nth(v[2]) : ""}${VS ? `<em>${w ? w[0] : "n/a"}</em>` : ""}</button>`; }).join("")}</div>
    <h2>Skill by skill <span>${c.rated ? "this season only, with percentile. Darker is better, outlined is neither good nor bad." : "this season only"}</span></h2><div class="grid">${c.blocks.map(([h, u, rows]) => `<div><h3>${esc(h)}${u ? `<span>${esc(u)}</span>` : ""}</h3>${rows.map(([k, n]) => row(k, n)).join("")}</div>`).join("")}</div>
    ${c.rated ? `<div class="three"><div><h2>Wins above replacement</h2><p>our rating, by year the season ended</p><div id="cW"></div><div class="read" id="rW"></div></div>
      <div>${G ? `<h2>Goals saved above expected</h2><p>by year the season ended</p>` : `<h2>His rating by season</h2><p>percentile. Pick what to follow.</p><div class="chips" id="pk">${Object.keys(c.years[0][1]).map((k) => `<button type="button" data-y="${k}">${esc(({ pp_: "Power play", pk_: "Penalty kill" })[k] || k[0].toUpperCase() + k.slice(1))}</button>`).join("")}</div>`}<div id="cP"></div><div class="read" id="rP"></div></div>
      <div id="mny"></div></div>` : ""}
    <p class="foot">Games through ${long(c.through)}.${c.track ? ` The NHL's tracking numbers run ${Math.abs(c.track)} ${Math.abs(c.track) === 1 ? "game" : "games"} behind.` : ""} Worth is our model's estimate of what he would earn if cap money followed wins, never more than 20% of the cap. Pay is his cap hit from a published source. Data: NHL.</p>`;
  $("#all").onclick = () => go(); finder($("#find"), "Find another player", (id) => go(id));
  if ($("#drop")) $("#drop").onclick = () => go(c.id);
  if ($("#cmp")) $("#cmp").onclick = () => { finder($("#find"), `Compare ${last(c.name)} with…`, (id) => go(c.id, id), (p) => p[0] !== c.id); $("#find input").focus(); };
  $$("[data-id]").forEach((b) => (b.onclick = () => go(b.dataset.id))); $$("[data-open]").forEach((b) => (b.onclick = () => open(b.dataset.open, b)));
  if (!c.rated) return;
  const both = (f, color = INK) => [{ pts: f(c), color }, ...(VS?.rated && f(VS) ? [{ pts: f(VS), color: "#7A6F63", dash: true, quiet: true }] : [])], num = (v, d = 1) => (v == null ? "no rating" : v.toFixed(d).replace("-", M)), vy = (f, y) => f?.find((p) => p[0] === y)?.[1];
  const W = both((x) => x.war), top = Math.max(3, ...W.flatMap((s) => s.pts.map((p) => p[1] ?? 0))) * 1.12, low = Math.min(0, ...W.flatMap((s) => s.pts.map((p) => p[1] ?? 0)));
  chart($("#cW"), { series: W, lo: low * 1.15, hi: top, grid: top > 6 ? [3, 6] : [3], fmt: num, label: "Wins above replacement by season", say: (y) => ($("#rW").innerHTML = `Season ending ${y}: ${num(vy(c.war, y))} wins${VS?.rated ? `. ${esc(last(VS.name))}: ${num(vy(VS.war, y))}` : ""}`) });
  if (G) { const S = both((x) => x.saved, BLUE), v = S.flatMap((s) => s.pts.map((p) => p[1])), sg = (n) => (n == null ? "not rated" : (n > 0 ? "+" : "") + num(n)); chart($("#cP"), { series: S, lo: Math.min(-12, ...v) * 1.25, hi: Math.max(30, ...v), grid: [30], fmt: sg, label: "Goals saved above expected by season", say: (y) => ($("#rP").innerHTML = `Season ending ${y}: ${sg(vy(c.saved, y))} goals${VS?.saved ? `. ${esc(last(VS.name))}: ${sg(vy(VS.saved, y))}` : ""}`) }); }
  else drawYears(); drawMoney();
}
const YC = { offense: BLUE, defense: RED, passing: "#0F6B5C", finishing: "#8A4B00", penalties: "#5B3A8C", pp_: "#1A1612", pk_: "#6B6B6B" };
function drawYears() {
  const keys = Object.keys(ME.years[0][1]), on = view.yrs.filter((k) => keys.includes(k)); if (!on.length) on.push(keys[0]);
  $$("#pk [data-y]").forEach((b) => { const k = b.dataset.y, a = on.includes(k); b.setAttribute("aria-pressed", a); b.style.cssText = a ? `background:${YC[k]};border-color:${YC[k]}` : ""; b.onclick = () => { view.yrs = a ? on.filter((x) => x !== k) : [...on, k].slice(-3); if (!view.yrs.length) view.yrs = [k]; drawYears(); }; });
  const mine = on.map((k) => ({ k, pts: ME.years.map((y) => [y[0], y[1][k] ?? null]), color: YC[k] })), his = VS?.years ? on.map((k) => ({ pts: VS.years.map((y) => [y[0], y[1][k] ?? null]), color: YC[k], dash: true, quiet: true })) : [], nm = (k) => ({ pp_: "power play", pk_: "penalty kill" })[k] || k, at = (x, y, k) => x.years.find((z) => z[0] === y)?.[1][k] ?? "not rated";
  chart($("#cP"), { series: [...mine, ...his], lo: 0, hi: 100, grid: [50, 100], fmt: (v) => v, label: "Percentile by season", say: (y) => ($("#rP").innerHTML = `Season ending ${y}: ` + on.map((k) => `<span style="color:${YC[k]}">${nm(k)} ${at(ME, y, k)}${VS?.years ? ` (${esc(last(VS.name))} ${at(VS, y, k)})` : ""}</span>`).join(", ")) });
}

/* ---------- worth and pay: dollars first (Eric, Dec 31 2026), share of cap a tap away ---------- */
function drawMoney() {
  const R = ME.money, now = R.at(-1), pc = view.cap, u = (v, cap) => (v == null ? null : pc ? 100 * v / cap : v), r1 = (v) => Math.round(v * 10 + 1e-7) / 10, show = (v) => (v == null ? "–" : Math.abs(v).toFixed(1)), gap = (r, asCap) => { if (r[2] == null || r[3] == null) return null; const f = (v) => r1(asCap ? 100 * v / r[1] : v); return Math.round((f(r[2]) - f(r[3])) * 10) / 10; };
  const cell = (r, f, red) => `<td data-s="${r[0]}" ${red && f(r) < 0 ? `style="color:${RED}"` : ""}>${f(r) != null && f(r) < 0 ? M : ""}${show(f(r))}</td>`, tr = (h, f, cls = "", col = "", red) => `<tr class="${cls}" ${col ? `style="color:${col}"` : ""}><th scope="row">${h}</th>${R.map((r) => cell(r, f, red)).join("")}</tr>`;
  $("#mny").innerHTML = `<h2><span style="color:${BLUE};font:inherit;margin:0">Worth</span> <span style="font-size:inherit;margin:0;color:${INK}">vs</span> actual pay</h2><p>${pc ? "% of that year's cap. The gap is free space." : "$M a season. The gap is surplus value."}</p>
    <div class="chips"><button type="button" data-c="0" aria-pressed="${!pc}">Dollars</button><button type="button" data-c="1" aria-pressed="${pc}">Share of cap</button></div><div id="cM"></div><div class="read" id="rM"></div>
    <table class="money"><tr><th><span class="sr"></span></th>${R.map((r) => `<td data-s="${r[0]}">${r[0]}</td>`).join("")}</tr>${tr(pc ? "Worth %" : "Worth $M", (r) => u(r[2], r[1]), "", BLUE)}${tr(`${M} Paid`, (r) => u(r[3], r[1]))}${tr(pc ? "= Free %" : "= Surplus", (r) => gap(r, pc), "sum", "", true)}${tr(pc ? "or in $M" : "or % of cap", (r) => gap(r, !pc), "", "", true)}</table>
    <div class="what"><label for="pay"><b>What if he were paid more, or less?</b></label><input type="range" id="pay" min="0.85" max="${r1(now[1] * .2)}" step="0.05" value="${view.pay ?? now[3] ?? r1(now[2])}"><div id="payR"></div></div>`;
  $$("#mny [data-c]").forEach((b) => (b.onclick = () => { view.cap = b.dataset.c === "1"; drawMoney(); }));
  const S = [{ pts: R.map((r) => [r[0], u(r[2], r[1])]), color: BLUE }, { pts: R.map((r) => [r[0], u(r[3], r[1])]), color: INK }].map((s) => ({ ...s, quiet: true })), src = (r) => (r[4] ? ` <a href="${esc(r[4])}" target="_blank" rel="noopener">Source</a>` : "");
  chart($("#cM"), { series: S, lo: 0, hi: Math.max(...S.flatMap((s) => s.pts.map((p) => p[1] ?? 0))) * 1.06, fmt: show, label: "Worth and pay by season", shadeGap: true, H: 150, say: (y) => { const r = R.find((z) => z[0] === y), g = gap(r, false), gp = gap(r, true); $$("#mny [data-s]").forEach((d) => d.classList.toggle("on", +d.dataset.s === y));
    $("#rM").innerHTML = g == null ? `Season ending ${y}: ${r[3] == null ? "his pay isn't on file" : `paid $${show(r[3])}M, no rating that year`}.${src(r)}` : `Season ending ${y}: ${g >= 0 ? `$${show(g)}M surplus, ${show(gp)}% of the cap saved` : `$${show(g)}M over his worth, ${show(gp)}% of the cap lost`}.${src(r)}`; } });
  const say = () => { const p = +$("#pay").value, g = r1(now[2]) - p; $("#payR").innerHTML = `At <b>$${p.toFixed(2).replace(/0$/, "")}M</b> this season: ${g >= 0 ? `<b>$${g.toFixed(1)}M surplus</b>` : `<b style="color:${RED}">$${(-g).toFixed(1)}M more than he's worth</b>`}, ${(100 * p / now[1]).toFixed(1)}% of the cap.`; };
  $("#pay").oninput = () => { view.pay = +$("#pay").value; say(); }; say();
}

/* ---------- one number, opened up ---------- */
let from = null;
const shut = () => { $(".sheet")?.remove(); from?.focus?.(); from = null; };
async function open(what, btn) {
  shut(); from = btn; const [kind, k] = what.split(":"), c = ME, G = c.G === "G", w = IX.words, sh = document.createElement("aside"); sh.className = "sheet"; sh.setAttribute("role", "dialog");
  const name = kind === "all" ? "Overall" : (c.tiles || []).concat(c.line, c.blocks.flatMap((b) => b[2])).find((x) => x[0] === k)?.[1] || k, inBlock = c.blocks.some((b) => b[2].some((r) => r[0] === k));
  const text = kind === "all" ? w.all[G ? 1 : 0] : (kind === "part" ? w.part[k] : (inBlock ? c.ex[k] : null) || w.tile[k] || w.line[k] || c.ex[k]) || "";
  const v = kind === "all" ? [c.all?.[0], c.all?.[0], c.all?.[1]] : kind === "part" ? [c.parts[k].goals, c.parts[k].pct, c.parts[k].rank] : c.st[k], n = kind === "st" ? c.of[k] : c.n;
  sh.innerHTML = `<button type="button" class="x" aria-label="Close">×</button><h2>${esc(name)}</h2><div class="big"><b>${v[0]}</b>${v[1] != null && kind !== "all" ? `<i class="chip${c.plain.includes(k) ? " plain" : ""}" style="${c.plain.includes(k) ? "" : shade(v[1])}">${v[1]}</i>` : ""}<span>${v[2] ? `${nth(v[2])} of ${n} ${c.group}` : kind === "part" ? "goals a season against an average player" : ""}</span></div>
    <p>${esc(text)}</p>${v[1] != null && kind !== "all" ? `<p>${v[1]} means he is ahead of ${v[1]}% of the ${n} ${c.group} ranked in it${c.plain.includes(k) ? ". This one is neither good nor bad" : ""}.</p>` : ""}<div id="lad">${v[2] ? "<p>Loading the league…</p>" : ""}</div>`;
  document.body.append(sh); sh.setAttribute("aria-label", name); $(".x", sh).onclick = shut; $(".x", sh).focus();
  if (!v[2]) return;
  let L; try { L = kind === "all" ? IX.players.filter((p) => p[4] === c.G && p[5] != null).map((p) => [p[0], "", p[5], p[6]]) : Object.entries(kind === "part" ? (await get(`${c.G}.json`)).parts[k] : (await get(`${c.G}.json`)).st[k]).map(([i, x]) => [+i, ...x]); } catch { $("#lad", sh).innerHTML = "<p>The league list didn't load. Close this and try again.</p>"; return; }
  L.sort((a, b) => a[3] - b[3] || (a[0] === c.id ? -1 : b[0] === c.id ? 1 : 0)); let team = "";
  const draw = () => {
    const P = team ? L.filter((x) => byId(x[0])[2] === team) : L, me = P.findIndex((x) => x[0] === c.id), pick = team ? P.map((_, i) => i) : [...new Set([0, 1, 2, 3, 4, me - 2, me - 1, me, me + 1, me + 2, P.length - 1])].filter((i) => i >= 0 && i < P.length).sort((a, b) => a - b); let prev = -1;
    $("#lad", sh).innerHTML = `<div class="chips"><button type="button" data-t="" aria-pressed="${!team}">League</button><button type="button" data-t="${c.team}" aria-pressed="${!!team}">His team</button></div>` + pick.map((i) => { const x = P[i], p = byId(x[0]), g = i - prev > 1 ? `<div class="gap">${i - prev - 1} between</div>` : ""; prev = i; return `${g}<button type="button" class="lad ${x[0] === c.id ? "me" : ""}" data-id="${x[0]}"><span class="r">${nth(x[3])}</span>${logo(p[2])}<span class="n">${esc(p[1])}</span>${x[1] ? `<b>${x[1]}</b>` : ""}<i class="chip" style="font-style:normal;${ramp(IX.teams[p[2]].ink)(x[2])}">${x[2]}</i></button>`; }).join("");
    $$("[data-t]", sh).forEach((b) => (b.onclick = () => { team = b.dataset.t; draw(); })); $$("[data-id]", sh).forEach((b) => (b.onclick = () => { from = null; shut(); go(b.dataset.id, VS && VS.id !== +b.dataset.id ? VS.id : null); }));
  }; draw();
}
addEventListener("keydown", (e) => { if (e.key === "Escape") shut(); }); addEventListener("popstate", () => route());

async function route() {
  shut(); const id = q().get("id"), vs = q().get("vs");
  try {
    IX ??= await get("index.json"); $("#through").textContent = `Games through ${long(IX.through)}`;
    if (!id || !byId(id)) { ME = VS = null; document.title = "NHL player cards · The Fine Print"; return listPage(); }
    if (ME?.id !== +id) view.pay = null; [ME, VS] = await Promise.all([get(`p/${+id}.json`), vs && byId(vs) && vs !== id ? get(`p/${+vs}.json`) : null]); cardPage(); scrollTo(0, 0);
  } catch (e) { console.error(e); $("#app").innerHTML = `<p class="load">The cards didn't load. Refresh the page to try again.</p>`; }
}
if (typeof document !== "undefined" && document.querySelector("#app")) route();
