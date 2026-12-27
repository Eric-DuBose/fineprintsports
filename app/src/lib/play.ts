// Fine Print Fantasy and Build Your Own Model, without any screen code so the tests can run it. Data: scripts/play.py.
export type P = [id: number, name: string, team: string, opp: string, home: number, pos: "F" | "D", proj: number, got: number, goals: number];
export type Night = { d: string; g: [string, string][]; /** Rank in chances allowed before this night, 1 the most. */ o: Record<string, number>; p: P[] };
export const SLOTS = { F: 4, D: 2 } as const;
export const SIZE = SLOTS.F + SLOTS.D;

/** The Monday that starts a date's week. */
export function weekOf(d: string) {
  const t = new Date(d + "T00:00:00Z"); t.setUTCDate(t.getUTCDate() - ((t.getUTCDay() + 6) % 7));
  return t.toISOString().slice(0, 10);
}
/** Players already spent this week: everyone in a lineup from an earlier night of the same Monday-to-Sunday week. */
export function spent(lineups: Record<string, number[]>, d: string) {
  const w = weekOf(d), out = new Map<number, string>();
  for (const k of Object.keys(lineups).sort()) if (k < d && weekOf(k) === w) lineups[k].forEach((id) => out.set(id, k));
  return out;
}
/** Our picker: the best projections it hasn't used this week. It ignores the opponent, which is the way to beat it. */
export function houseLineups(nights: Night[]): Record<string, number[]> {
  const out: Record<string, number[]> = {};
  for (const n of [...nights].sort((a, b) => (a.d < b.d ? -1 : 1))) {
    const gone = spent(out, n.d), take = (pos: "F" | "D") => n.p.filter((p) => p[5] === pos && !gone.has(p[0])).sort((a, b) => b[6] - a[6]).slice(0, SLOTS[pos]).map((p) => p[0]);
    out[n.d] = [...take("F"), ...take("D")];
  }
  return out;
}
export const members = (n: Night, ids: number[]) => ids.map((id) => n.p.find((p) => p[0] === id)).filter((p): p is P => !!p);
/** "4th easiest" or "9th toughest" opponent, by chances allowed. */
export function matchup(n: Night, opp: string) {
  const r = n.o[opp], all = Object.keys(n.o).length; if (!r) return "";
  const easy = r <= all / 2, k = easy ? r : all + 1 - r, v = k % 100, nth = k + (v > 10 && v < 14 ? "th" : ["th", "st", "nd", "rd"][k % 10] ?? "th");
  return `${k === 1 ? "" : nth + " "}${easy ? "easiest" : "toughest"}`;
}
export const points = (n: Night, ids: number[]) => members(n, ids).reduce((s, p) => s + p[7], 0);
export const full = (n: Night, ids: number[]) => { const m = members(n, ids); return m.filter((p) => p[5] === "F").length === SLOTS.F && m.filter((p) => p[5] === "D").length === SLOTS.D; };

// ---------- the model builder. A season row is [home won, our chance x 1000, one gap x 100 per stat].
export type Weights = Record<string, number>;
export type Fit = { a: number; b: number };
export const chance = (x: number) => 1 / (1 + Math.exp(-x));
export const lean = (z: number[], w: number[]) => { let s = 0; for (let i = 0; i < w.length; i++) s += (w[i] * z[i]) / 100; return s; };
/** Newton steps for a logistic fit: an intercept (home ice) plus one number per column, with a light ridge on the columns. */
function logit(X: number[][], y: number[], ridge: number): number[] {
  const k = X[0].length + 1, b = new Array(k).fill(0);
  for (let it = 0; it < 12; it++) {
    const H = Array.from({ length: k }, (_, i) => { const r = new Array(k + 1).fill(0); if (i) { r[i] = ridge; r[k] = -ridge * b[i]; } return r; });
    for (let n = 0; n < X.length; n++) {
      const x = X[n]; let s = b[0]; for (let i = 1; i < k; i++) s += b[i] * x[i - 1];
      const p = chance(s), v = p * (1 - p), e = y[n] - p;
      for (let i = 0; i < k; i++) { const xi = i ? x[i - 1] : 1; H[i][k] += xi * e; for (let j = 0; j <= i; j++) H[i][j] += v * xi * (j ? x[j - 1] : 1); }
    }
    for (let i = 0; i < k; i++) for (let j = 0; j < i; j++) H[j][i] = H[i][j];
    for (let i = 0; i < k; i++) { const q = H[i][i] || 1e-9; for (let r = i + 1; r < k; r++) { const f = H[r][i] / q; for (let c = i; c <= k; c++) H[r][c] -= f * H[i][c]; } }
    const d = new Array(k).fill(0); for (let i = k - 1; i >= 0; i--) { let s = H[i][k]; for (let c = i + 1; c < k; c++) s -= H[i][c] * d[c]; d[i] = s / (H[i][i] || 1e-9); }
    d.forEach((v, i) => { b[i] += v; }); if (Math.max(...d.map(Math.abs)) < 1e-7) break;
  }
  return b;
}
/** The reader sets how much each stat counts against the others. The practice games set home ice and how bold to be. */
export function calibrate(rows: number[][], w: number[]): Fit {
  if (!w.some((v) => v > 0)) { const m = rows.reduce((s, r) => s + r[0], 0) / rows.length; return { a: Math.log(m / (1 - m)), b: 0 }; }
  const [a, b] = logit(rows.map((r) => [lean(r.slice(2), w)]), rows.map((r) => r[0]), 1); return { a, b };
}
/** Weights the practice games would pick for these stats, on the same 0 to 5 scale. A stat that comes out backwards gets 0. */
export function bestWeights(rows: number[][], on: boolean[]): number[] {
  let use = on.map((v, i) => (v ? i : -1)).filter((i) => i >= 0);
  while (use.length) {
    const b = logit(rows.map((r) => use.map((i) => r[i + 2] / 100)), rows.map((r) => r[0]), 40).slice(1), bad = Math.min(...b);
    if (bad < 0) { use.splice(b.indexOf(bad), 1); continue; }
    const top = Math.max(...b); return on.map((_, i) => { const j = use.indexOf(i); return j < 0 ? 0 : Math.round((50 * b[j]) / top) / 10; });
  }
  return on.map(() => 0);
}
export type Grade = { n: number; right: number; miss: number; houseRight: number; houseMiss: number; gap: number; se: number };
/** `gap` is our average miss minus the reader's, so above zero means the reader was closer. `se` is its standard error. */
export function grade(rows: number[][], w: number[], f: Fit): Grade {
  let right = 0, miss = 0, hr = 0, hm = 0, s1 = 0, s2 = 0; const n = rows.length;
  for (const r of rows) {
    const y = r[0], p = chance(f.a + f.b * lean(r.slice(2), w)), h = r[1] / 1000, a = (p - y) ** 2, b = (h - y) ** 2;
    if (p >= 0.5 === (y === 1)) right++; if (h >= 0.5 === (y === 1)) hr++; miss += a; hm += b; s1 += b - a; s2 += (b - a) ** 2;
  }
  const m = s1 / n; return { n, right: right / n, miss: miss / n, houseRight: hr / n, houseMiss: hm / n, gap: m, se: Math.sqrt(Math.max(0, s2 / n - m * m) / n) };
}
/** Nothing is called a win until the gap is about twice its own noise. */
export const verdict = (g: Grade): "ahead" | "behind" | "close" => (g.gap > 1.96 * g.se ? "ahead" : g.gap < -1.96 * g.se ? "behind" : "close");
