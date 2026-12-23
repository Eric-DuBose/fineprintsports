/* The NHL season simulation, in the browser, for the what-if tool and the rooting guide's "if every game goes your way".
   Same rules as nhl/game/season_sim.py (docs/whitepapers/nhl-season-simulation.md): each run draws a shift per team,
   every remaining game gets the model's win chance moved by the two shifts, the game ends in regulation or past it as
   the paper describes, standings use points, regulation wins, regulation plus overtime wins, wins, head-to-head points,
   goal differential, then a coin flip; then four best-of-seven rounds, each playoff game's log odds times po_scale
   (season_sim.PO_SCALE, exported in playoffs.json). Only the random numbers differ from the site's
   published run, so compare a scenario with the "no changes" run made here, on the same draws. */

const OUT = ["HR", "HO", "AO", "AR"];
export const ENDINGS = OUT;

function rng(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
const sig = (x) => 1 / (1 + Math.exp(-x));
const lgt = (p) => { const q = Math.min(1 - 1e-4, Math.max(1e-4, p)); return Math.log(q / (1 - q)); };

export function prepare(P) {
  const T = P.teams, n = T.length, TI = Object.fromEntries(T.map((t, i) => [t, i]));
  const divOf = new Int8Array(n), confOf = new Int8Array(n), divNames = Object.keys(P.divisions);
  const confNames = Object.keys(P.conferences);
  divNames.forEach((d, di) => P.divisions[d].forEach((t) => { divOf[TI[t]] = di; confOf[TI[t]] = confNames.findIndex((c) => P.conferences[c].includes(d)); }));
  const S = P.sim, g = S.games.length;
  const gh = new Int8Array(g), ga = new Int8Array(g), lp = new Float64Array(g);
  const pairs = new Map();
  const k = Math.sqrt(1 + Math.PI * 2 * P.tau * P.tau / 8);   // season_sim.stretch: keeps each game's average chance at the model's
  S.games.forEach(([gid, d, H, A, p], j) => {
    gh[j] = TI[H]; ga[j] = TI[A]; lp[j] = lgt(p) * k;
    const key = Math.min(gh[j], ga[j]) * 64 + Math.max(gh[j], ga[j]);
    if (!pairs.has(key)) pairs.set(key, []);
    pairs.get(key).push(j);
  });
  const cm = []; let c = 0; const tot = S.ends.margin.reduce((s, x) => s + x, 0);
  S.ends.margin.forEach((x) => { c += x / tot; cm.push(c); });
  const po = P.po_scale == null ? 1 : P.po_scale;   // season_sim.PO_SCALE: playoff game log odds multiplier
  return { k, po, P, T, TI, n, divOf, confOf, divNames, confNames, g, gh, ga, lp, pairs, cm, e: S.ends, tau: P.tau, home: S.home,
    str: Float64Array.from(T.map((t) => S.strength[t] || 0)), base: S.table, h2h: S.h2h, gidIndex: new Map(S.games.map((x, j) => [x[0], j])) };
}

export function endingProbs(p, e) {
  const pot = sig(e.ot_a + e.ot_b * (p - 0.5) ** 2), q = sig(e.q_c + e.q_d * lgt(p));
  let hr = Math.max(1e-6, p - pot * q), ar = Math.max(1e-6, 1 - p - pot * (1 - q)), ho = pot * q, ao = pot * (1 - q);
  const s = hr + ho + ao + ar;
  return [hr / s, ho / s, ao / s, ar / s];
}

function seriesWin(ph, pa) {
  const home = [1, 1, 0, 0, 1, 0, 1];
  let st = new Map([[0, 1]]), win = 0;
  for (let k = 0; k < 7; k++) {
    const q = home[k] ? ph : pa, nx = new Map();
    for (const [key, pr] of st) {
      const a = key >> 3, b = key & 7;
      if (a + 1 === 4) win += pr * q; else nx.set(((a + 1) << 3) | b, (nx.get(((a + 1) << 3) | b) || 0) + pr * q);
      if (b + 1 < 4) nx.set((a << 3) | (b + 1), (nx.get((a << 3) | (b + 1)) || 0) + pr * (1 - q));
    }
    st = nx;
  }
  return win;
}

/** forced: Map(gameIndex -> "HR" | "HO" | "AO" | "AR"). Returns per-team chances and points. */
export function run(X, forced = new Map(), { n = 5000, seed = 20262027 } = {}) {
  const { n: K, g, gh, ga, lp, e, tau, cm, divOf, confOf, str, home } = X;
  const R = rng(seed), R2 = rng(seed + 7);
  const fc = new Int8Array(g).fill(-1); for (const [j, o] of forced) fc[j] = OUT.indexOf(o);
  const acc = { po: new Float64Array(K), div: new Float64Array(K), conf: new Float64Array(K), pres: new Float64Array(K), r2: new Float64Array(K), r3: new Float64Array(K), fin: new Float64Array(K), cup: new Float64Array(K), pts: new Float64Array(K) };
  const hist = Array.from({ length: K }, () => new Float64Array(220));
  const d = new Float64Array(K), pts = new Float64Array(K), w = new Float64Array(K), rw = new Float64Array(K), row = new Float64Array(K), gd = new Float64Array(K), val = new Float64Array(K);
  const res = new Int8Array(g), tie = new Float64Array(K);
  const B = X.base;
  for (let s = 0; s < n; s++) {
    for (let i = 0; i < K; i++) {
      const u1 = R() || 1e-12, u2 = R();
      d[i] = tau * Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2);
      pts[i] = B.pts[i]; w[i] = B.w[i]; rw[i] = B.rw[i]; row[i] = B.row[i]; gd[i] = B.gd[i]; tie[i] = R2();
    }
    for (let j = 0; j < g; j++) {
      const u = R(), us = R(), um = R();
      let o = fc[j];
      if (o < 0) {
        const p = sig(lp[j] + d[gh[j]] - d[ga[j]]);
        const [hr, ho, ao] = endingProbs(p, e);
        o = u < hr ? 0 : u < hr + ho ? 1 : u < hr + ho + ao ? 2 : 3;
      }
      res[j] = o;
      const h = gh[j], a = ga[j], so = us < e.so;
      let m = 1; while (m < cm.length && um > cm[m - 1]) m++;
      if (o <= 1) { pts[h] += 2; w[h] += 1; if (o === 1) pts[a] += 1; if (o === 0) rw[h] += 1; if (o === 0 || !so) row[h] += 1; gd[h] += o === 0 ? m : 1; gd[a] -= o === 0 ? m : 1; }
      else { pts[a] += 2; w[a] += 1; if (o === 2) pts[h] += 1; if (o === 3) rw[a] += 1; if (o === 3 || !so) row[a] += 1; gd[a] += o === 3 ? m : 1; gd[h] -= o === 3 ? m : 1; }
    }
    // standings value with tiebreakers
    for (let i = 0; i < K; i++) val[i] = pts[i] * 1e9 + rw[i] * 1e7 + row[i] * 1e5 + w[i] * 1e3;
    const ord = [...Array(K).keys()].sort((x, y) => val[y] - val[x]);
    for (let a0 = 0; a0 < K;) {
      let b0 = a0 + 1; while (b0 < K && val[ord[b0]] === val[ord[a0]]) b0++;
      if (b0 - a0 > 1) {
        const grp = ord.slice(a0, b0);
        const hp = grp.map((i) => grp.reduce((sum, j) => {
          if (i === j) return sum;
          let v = sum + X.h2h[i][j];
          for (const k of X.pairs.get(Math.min(i, j) * 64 + Math.max(i, j)) || []) { const r = res[k]; v += gh[k] === i ? (r <= 1 ? 2 : r === 2 ? 1 : 0) : (r >= 2 ? 2 : r === 1 ? 1 : 0); }
          return v;
        }, 0));
        const o2 = grp.map((i, x) => [i, hp[x], gd[i], tie[i]]).sort((p, q) => p[1] - q[1] || p[2] - q[2] || p[3] - q[3]);
        o2.forEach(([i], x) => { val[i] += x / o2.length * 0.9; });
      }
      a0 = b0;
    }
    // seeding
    const seed_ = new Int8Array(K), divp = new Int8Array(K), confp = new Int8Array(K);
    for (let dv = 0; dv < X.divNames.length; dv++) {
      const ts = [...Array(K).keys()].filter((i) => divOf[i] === dv).sort((x, y) => val[y] - val[x]);
      ts.forEach((i, r) => { divp[i] = r + 1; if (r < 3) seed_[i] = r + 1; });
    }
    let lgBest = 0; for (let i = 1; i < K; i++) if (val[i] > val[lgBest]) lgBest = i;
    acc.pres[lgBest]++;
    const conf = [];
    for (let c = 0; c < X.confNames.length; c++) {
      const ts = [...Array(K).keys()].filter((i) => confOf[i] === c).sort((x, y) => val[y] - val[x]);
      ts.forEach((i, r) => { confp[i] = r + 1; });
      const wc = ts.filter((i) => seed_[i] === 0).slice(0, 2);
      wc.forEach((i, r) => { seed_[i] = 4 + r; });
      conf.push(ts);
    }
    for (let i = 0; i < K; i++) {
      acc.pts[i] += pts[i]; hist[i][Math.min(219, pts[i])]++;
      if (seed_[i] > 0) acc.po[i]++;
      if (divp[i] === 1) acc.div[i]++;
      if (confp[i] === 1) acc.conf[i]++;
    }
    // playoffs
    const play = (x, y) => {
      const top = val[x] >= val[y] ? x : y, low = top === x ? y : x;
      const dd = X.k * (str[top] - str[low]) + d[top] - d[low];
      return R() < seriesWin(sig(X.po * (X.k * home + dd)), sig(X.po * (-X.k * home + dd))) ? top : low;
    };
    const finals = [];
    for (let c = 0; c < X.confNames.length; c++) {
      const dvs = X.P.conferences[X.confNames[c]].map((nm) => X.divNames.indexOf(nm));
      const pick = (code, dv) => [...Array(K).keys()].find((i) => confOf[i] === c && seed_[i] === code && (dv == null || divOf[i] === dv));
      const w0 = pick(1, dvs[0]), w1 = pick(1, dvs[1]), best0 = val[w0] >= val[w1];
      const wc1 = pick(4), wc2 = pick(5);
      const r1 = [play(w0, best0 ? wc2 : wc1), play(pick(2, dvs[0]), pick(3, dvs[0])), play(w1, best0 ? wc1 : wc2), play(pick(2, dvs[1]), pick(3, dvs[1]))];
      r1.forEach((i) => acc.r2[i]++);
      const r2 = [play(r1[0], r1[1]), play(r1[2], r1[3])];
      r2.forEach((i) => acc.r3[i]++);
      const cf = play(r2[0], r2[1]); acc.fin[cf]++; finals.push(cf);
    }
    acc.cup[play(finals[0], finals[1])]++;
  }
  const pctl = (h, q) => { let c = 0; for (let v = 0; v < h.length; v++) { c += h[v]; if (c >= q * n) return v; } return h.length - 1; };
  return Object.fromEntries(X.T.map((t, i) => [t, { playoffs: acc.po[i] / n, division: acc.div[i] / n, conference: acc.conf[i] / n, presidents: acc.pres[i] / n,
    r2: acc.r2[i] / n, r3: acc.r3[i] / n, final: acc.fin[i] / n, cup: acc.cup[i] / n, pts: acc.pts[i] / n, p10: pctl(hist[i], 0.1), p90: pctl(hist[i], 0.9) }]));
}
