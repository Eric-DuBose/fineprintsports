import React, { useMemo, useRef } from "react";
import { View } from "react-native";
import { Gesture, GestureDetector } from "react-native-gesture-handler";
import Svg, { Circle, Defs, Ellipse, G, Line, Path, RadialGradient, Rect, Stop, Text as STxt } from "react-native-svg";
import { C, F, mix } from "../theme";
import { tick } from "../lib/haptics";
import { pc } from "../lib/fmt";

const P = (pts: number[][]) => "M" + pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join("L");

/** Drag sideways anywhere inside to move along x (0 to 1). Vertical drags still scroll the page. */
export function Scrub({ w, h, onAt, children, label, value, step = 0.02, at }: { w: number; h: number; onAt: (f: number) => void; children: React.ReactNode; label: string; value?: string; step?: number; at: number }) {
  const cb = useRef(onAt); cb.current = onAt;
  const g = useMemo(() => {
    const go = (x: number) => cb.current(Math.max(0, Math.min(1, x / w)));
    return Gesture.Race(
      Gesture.Pan().runOnJS(true).activeOffsetX([-3, 3]).failOffsetY([-14, 14]).onStart((e) => { tick(); go(e.x); }).onUpdate((e) => go(e.x)),
      Gesture.Tap().runOnJS(true).maxDuration(600).onEnd((e) => go(e.x)));
  }, [w]);
  return (
    <GestureDetector gesture={g} touchAction="pan-y">
      <View collapsable={false} style={{ width: w, height: h }} accessible accessibilityRole="adjustable" accessibilityLabel={label} accessibilityValue={{ text: value }}
        accessibilityActions={[{ name: "increment" }, { name: "decrement" }]} onAccessibilityAction={(e) => cb.current(Math.max(0, Math.min(1, at + (e.nativeEvent.actionName === "increment" ? step : -step))))}>{children}</View>
    </GestureDetector>
  );
}

/** Win chance through a game: home up, away down, colored by who is ahead of even. */
const WinShape = React.memo(function WinShape({ pts, w, h, end, breaks, ch, ca, marks }: { pts: number[][]; w: number; h: number; end: number; breaks: number[]; ch: string; ca: string; marks: { x: number; p: number; color: string; n?: number }[] }) {
  const X = (m: number) => (m / end) * w, Y = (p: number) => 6 + (h - 12) * (1 - p), mid = Y(0.5);
  const area = (f: (p: number) => number) => P([[0, mid], ...pts.map(([m, p]) => [X(m), Y(f(p))]), [w, mid]]) + "Z";
  return (
    <G>
      {breaks.map((b) => <Line key={b} x1={X(b)} x2={X(b)} y1={0} y2={h} stroke={C.hair} strokeWidth={1} />)}
      <Path d={area((p) => Math.max(p, 0.5))} fill={ch} fillOpacity={0.22} />
      <Path d={area((p) => Math.min(p, 0.5))} fill={ca} fillOpacity={0.22} />
      <Line x1={0} x2={w} y1={mid} y2={mid} stroke={C.ink} strokeWidth={1} strokeDasharray="2 4" />
      <Path d={P(pts.map(([m, p]) => [X(m), Y(p)]))} stroke={C.ink} strokeWidth={2.2} fill="none" strokeLinejoin="round" />
      {marks.map((k, i) => (
        <G key={i}><Circle cx={X(k.x)} cy={Y(k.p)} r={k.n ? 9 : 5} fill={k.color} stroke={C.paper} strokeWidth={1.5} />
          {!!k.n && <STxt x={X(k.x)} y={Y(k.p) + 4} fontFamily={F.b} fontSize={11} fill={C.paper} textAnchor="middle">{k.n}</STxt>}</G>
      ))}
    </G>
  );
});
export function WinChart({ w, h = 170, t, p, onSeek, ...s }: { w: number; h?: number; t: number; p: number; onSeek: (t: number) => void; pts: number[][]; end: number; breaks: number[]; ch: string; ca: string; marks: { x: number; p: number; color: string; n?: number }[] }) {
  const x = (t / s.end) * w, y = 6 + (h - 12) * (1 - p);
  return (
    <Scrub w={w} h={h} at={t / s.end} onAt={(f) => onSeek(f * s.end)} label="Win chance through the game" value={`${pc(p)} for the home team`}>
      <Svg width={w} height={h}>
        <WinShape w={w} h={h} {...s} />
        <Rect x={x} y={0} width={Math.max(0, w - x)} height={h} fill={C.paper} fillOpacity={0.62} />
        <Line x1={x} x2={x} y1={0} y2={h} stroke={C.ink} strokeWidth={1.5} />
        <Circle cx={x} cy={y} r={8} fill={C.ink} stroke={C.paper} strokeWidth={2.5} />
      </Svg>
    </Scrub>
  );
}

/** A few lines on one axis, with a draggable reader. */
export function Lines({ w, h = 150, series, lo, hi, n, at, onAt, ref0, label, flip, steps, value }: { w: number; h?: number; series: { pts: number[][]; color: string; dash?: boolean; w?: number }[]; lo: number; hi: number; n: number; at: number; onAt?: (i: number) => void; ref0?: number; label: string; flip?: boolean; steps?: boolean; value?: string }) {
  const X = (x: number) => 4 + (x / (n || 1)) * (w - 12), Y = (v: number) => { const f = (v - lo) / (hi - lo || 1); return 8 + (h - 16) * (flip ? f : 1 - f); };
  const shapes = useMemo(() => series.map((s) => {
    const q: number[][] = [];
    s.pts.forEach(([x, v], i) => { if (steps && i) q.push([X(x), Y(s.pts[i - 1][1])]); q.push([X(x), Y(v)]); });
    return { d: q.length ? P(q) : "", color: s.color, dash: s.dash, w: s.w };
  }), [series, w, h, lo, hi, n, flip, steps]);  // X and Y depend only on these
  const x = X(at);
  const body = (
    <Svg width={w} height={h}>
      {ref0 != null && <Line x1={0} x2={w} y1={Y(ref0)} y2={Y(ref0)} stroke={C.mut} strokeWidth={1} strokeDasharray="3 4" />}
      {shapes.map((s, i) => !!s.d && <Path key={i} d={s.d} stroke={s.color} strokeWidth={s.w ?? 2.4} fill="none" strokeDasharray={s.dash ? "5 4" : undefined} strokeLinejoin="round" />)}
      {onAt && <Line x1={x} x2={x} y1={0} y2={h} stroke={C.ink} strokeWidth={1.5} />}
      {onAt && series.filter((s) => !s.dash).map((s, i) => { let v: number | null = null; for (const q of s.pts) { if (q[0] <= at + 1e-6) v = q[1]; else break; } return v == null ? null : <Circle key={i} cx={x} cy={Y(v)} r={6} fill={s.color} stroke={C.paper} strokeWidth={2} />; })}
    </Svg>
  );
  if (!onAt) return <View accessible accessibilityRole="image" accessibilityLabel={label}>{body}</View>;
  return <Scrub w={w} h={h} at={at / (n || 1)} label={label} value={value} onAt={(f) => onAt(Math.max(0, Math.min(n, ((f * w - 4) / (w - 12)) * n)))}>{body}</Scrub>;
}

// ---------- the ice
export type Shot = { m: number; team: string; who: string; type: string; d: number; x: number; y: number; xg: number; st: string; g: number; z?: string };
/** Shading is expected goals, a numbered disc is a goal, a ring is a high-quality chance kept out (15% or better). */
export function Rink({ w, shots, home, ch, ca, view, sel, onSel, goalNo }: { w: number; shots: Shot[]; home: string; ch: string; ca: string; view: "both" | "h" | "a"; sel: Shot | null; onSel: (s: Shot | null) => void; goalNo: (s: Shot) => number }) {
  const both = view === "both", k = both ? w / 200 : w / 85, h = both ? 85 * k : 78 * k;
  // both: away shoots left, home shoots right. One team: its attacking zone, net at the top.
  const at = (s: Shot): [number, number] => both ? (s.team === home ? [(189 - s.x) * k, (42.5 + s.y) * k] : [(11 + s.x) * k, (42.5 - s.y) * k]) : [(42.5 + s.y) * k, (11 + s.x) * k];
  const list = both ? shots : shots.filter((s) => (s.team === home) === (view === "h"));
  const tap = Gesture.Tap().runOnJS(true).onEnd((e) => {
    let best: Shot | null = null, bd = 34;
    for (const s of list) { const [x, y] = at(s), d = Math.hypot(x - e.x, y - e.y) - (s.g ? 6 : 0); if (d < bd) { bd = d; best = s; } }
    tick(); onSel(best);
  });
  const net = (cx: number, cy: number, dir: "l" | "r" | "u", key: string) => dir === "u"
    ? <G key={key}><Line x1={0} x2={w} y1={cy} y2={cy} stroke={C.red} strokeWidth={1.3} /><Path d={`M${cx - 6 * k},${cy}A${6 * k},${6 * k} 0 0 0 ${cx + 6 * k},${cy}`} fill="#9CC3F5" fillOpacity={0.5} stroke={C.red} /><Rect x={cx - 3 * k} y={cy - 3.6 * k} width={6 * k} height={3.6 * k} fill={C.paper} stroke={C.ink} strokeWidth={1.5} />
        {[-22, 22].map((q) => <Circle key={q} cx={cx + q * k} cy={cy + 20 * k} r={15 * k} fill="none" stroke={C.red} strokeOpacity={0.3} />)}<Line x1={0} x2={w} y1={75 * k} y2={75 * k} stroke="#5E8FCB" strokeWidth={4} /></G>
    : <G key={key}><Line x1={cx} x2={cx} y1={2} y2={h - 2} stroke={C.red} strokeWidth={1} /><Path d={`M${cx},${cy - 6 * k}A${6 * k},${6 * k} 0 0 ${dir === "l" ? 1 : 0} ${cx},${cy + 6 * k}`} fill="#9CC3F5" fillOpacity={0.5} stroke={C.red} />
        {[-22, 22].map((q) => <Circle key={q} cx={cx + (dir === "l" ? 20 : -20) * k} cy={cy + q * k} r={15 * k} fill="none" stroke={C.red} strokeOpacity={0.25} />)}</G>;
  const goals = list.filter((s) => s.g), kept = list.filter((s) => !s.g && s.xg >= 0.15 && s.st !== "EN");
  return (
    <GestureDetector gesture={tap} touchAction="pan-y">
      <View collapsable={false} accessible accessibilityRole="image" accessibilityLabel={`Shot map. ${list.length} shots, ${goals.length} goals so far.`}>
        <Svg width={w} height={h}>
          <Defs>{([["h", ch], ["a", ca]] as const).map(([id, c]) => <RadialGradient key={id} id={"g" + id} cx="50%" cy="50%" r="50%"><Stop offset="0" stopColor={c} stopOpacity={1} /><Stop offset="1" stopColor={c} stopOpacity={0} /></RadialGradient>)}</Defs>
          <Rect x={1} y={both ? 1 : -40} width={w - 2} height={both ? h - 2 : h + 60} rx={28 * k} fill={C.ice} stroke={C.ink} strokeWidth={2.2} />
          {both ? <G><Line x1={w / 2} x2={w / 2} y1={2} y2={h - 2} stroke={C.red} strokeWidth={2} /><Line x1={75 * k} x2={75 * k} y1={2} y2={h - 2} stroke="#5E8FCB" strokeWidth={2.5} /><Line x1={125 * k} x2={125 * k} y1={2} y2={h - 2} stroke="#5E8FCB" strokeWidth={2.5} />{net(11 * k, h / 2, "l", "l")}{net(189 * k, h / 2, "r", "r")}</G> : net(w / 2, 11 * k, "u", "u")}
          {list.map((s, i) => { const [x, y] = at(s); return <Circle key={i} cx={x} cy={y} r={(5 + 6 * Math.min(1, s.xg * 3)) * k * (both ? 1 : 0.9)} fill={`url(#g${s.team === home ? "h" : "a"})`} opacity={Math.min(0.85, 0.12 + s.xg * 1.6)} />; })}
          {kept.map((s, i) => { const [x, y] = at(s); return <Circle key={i} cx={x} cy={y} r={both ? 6 : 9} fill="none" stroke={s.team === home ? ch : ca} strokeWidth={2.2} />; })}
          {goals.map((s, i) => { const [x, y] = at(s); return <G key={i}><Circle cx={x} cy={y} r={both ? 9 : 13} fill={s.team === home ? ch : ca} stroke={C.paper} strokeWidth={1.5} /><STxt x={x} y={y + (both ? 4 : 5.5)} fontFamily={F.b} fontSize={both ? 12 : 16} fill={C.paper} textAnchor="middle">{goalNo(s)}</STxt></G>; })}
          {sel && list.includes(sel) && (() => { const [x, y] = at(sel); return <Circle cx={x} cy={y} r={both ? 14 : 19} fill="none" stroke={C.blue} strokeWidth={3} />; })()}
        </Svg>
      </View>
    </GestureDetector>
  );
}

// ---------- the football field: one drive, one line per play
export type Play = { t: number; q: number; clock: string; pos: string | null; wp: number | null; wpa: number | null; epa: number | null; hs: number; as_: number; tt: string; ty: string; dn: number | null; tg: number; yl: number | null; yds: number | null; dr: number };
export function Field({ w, plays, cur, away, home, ca, ch, nm, onPick }: { w: number; plays: Play[]; cur: number; away: string; home: string; ca: string; ch: string; nm: (t: string) => string; onPick: (i: number) => void }) {
  const ez = w * 0.075, fw = w - 2 * ez, row = 17, runs = plays.filter((p) => p.yl != null), h = 40 + Math.max(7, runs.length) * row + 10;
  const X = (pos: string | null, yl: number) => ez + (Math.max(-2, Math.min(102, pos === away ? 100 - yl : yl)) / 100) * fw;
  const tap = Gesture.Tap().runOnJS(true).onEnd((e) => { const i = Math.round((e.y - 38) / row); if (i >= 0 && i < runs.length) { tick(); onPick(plays.indexOf(runs[i])); } });
  return (
    <GestureDetector gesture={tap} touchAction="pan-y">
      <View collapsable={false} accessible accessibilityRole="image" accessibilityLabel={`This drive, ${runs.length} plays`}>
        <Svg width={w} height={h}>
          <Rect x={0} y={0} width={ez} height={h} fill={ca} /><Rect x={w - ez} y={0} width={ez} height={h} fill={ch} />
          <Rect x={ez} y={0} width={fw} height={h} fill={C.ice} />
          <STxt x={ez / 2 + 5} y={h / 2} fontFamily={F.b} fontSize={13} fill={C.paper} textAnchor="middle" transform={`rotate(-90 ${ez / 2 + 5} ${h / 2})`}>{nm(away)}</STxt>
          <STxt x={w - ez / 2 - 5} y={h / 2} fontFamily={F.b} fontSize={13} fill={C.paper} textAnchor="middle" transform={`rotate(90 ${w - ez / 2 - 5} ${h / 2})`}>{nm(home)}</STxt>
          {[10, 20, 30, 40, 50, 60, 70, 80, 90].map((y) => <G key={y}><Line x1={ez + (y / 100) * fw} x2={ez + (y / 100) * fw} y1={0} y2={h} stroke={C.hair} strokeWidth={y === 50 ? 2 : 1} /><STxt x={ez + (y / 100) * fw} y={15} fontFamily={F.s} fontSize={12} fill={C.mut} textAnchor="middle">{y > 50 ? 100 - y : y}</STxt></G>)}
          {runs.map((p, i) => {
            const y = 38 + i * row, on = plays[cur] === p, c = p.pos === home ? ch : ca, a = X(p.pos, p.yl!), b = X(p.pos, p.yl! - (p.yds ?? 0)), kick = /kick|punt|field/.test(p.ty);
            return (
              <G key={i} opacity={on ? 1 : 0.55}>
                <Line x1={a} x2={b} y1={y} y2={y} stroke={c} strokeWidth={on ? 7 : 4} strokeDasharray={p.ty === "pass" ? undefined : kick ? "2 4" : "7 2"} />
                {on && !kick && p.dn != null && p.tg > 0 && <Line x1={X(p.pos, p.yl! - p.tg)} x2={X(p.pos, p.yl! - p.tg)} y1={22} y2={h} stroke="#C9971C" strokeWidth={2.5} />}
                <Ellipse cx={b} cy={y} rx={on ? 8 : 4} ry={on ? 5.5 : 3} fill={on ? C.ink : c} stroke={C.paper} strokeWidth={1} />
              </G>
            );
          })}
        </Svg>
      </View>
    </GestureDetector>
  );
}

// ---------- the court: hexagons, bigger for more shots, colored when the shots returned more than usual
export type Bucket = { team: string; t: number; pts: number; made: number; xfg: number; x: number; y: number; dist: number; fam: string };
export function Court({ w, shots, color, sel, onSel }: { w: number; shots: Bucket[]; color: string; sel: string | null; onSel: (k: string | null, s: Bucket[]) => void }) {
  const k = w / 50, h = 40 * k, R = 1.75, bins = useMemo(() => {
    const m = new Map<string, { x: number; y: number; s: Bucket[] }>(), dx = R * Math.sqrt(3), dy = R * 1.5;
    for (const s of shots) { const r = Math.round((s.y + 1) / dy), c = Math.round((s.x - (r & 1 ? dx / 2 : 0)) / dx), key = r + ":" + c; if (!m.has(key)) m.set(key, { x: c * dx + (r & 1 ? dx / 2 : 0), y: r * dy - 1, s: [] }); m.get(key)!.s.push(s); }
    return [...m.entries()];
  }, [shots]);
  const Y = (y: number) => (y + 5.25) * k, hex = (x: number, y: number, r: number) => P([0, 1, 2, 3, 4, 5].map((i) => [x + r * Math.sin((Math.PI / 3) * i), y + r * Math.cos((Math.PI / 3) * i)])) + "Z", yc = Math.sqrt(23.75 ** 2 - 22 ** 2);
  const tap = Gesture.Tap().runOnJS(true).onEnd((e) => { let b: (typeof bins)[0] | null = null, bd = 26; for (const q of bins) { const d = Math.hypot(q[1].x * k - e.x, Y(q[1].y) - e.y); if (d < bd) { bd = d; b = q; } } tick(); onSel(b ? b[0] : null, b ? b[1].s : []); });
  return (
    <GestureDetector gesture={tap} touchAction="pan-y">
      <View collapsable={false} accessible accessibilityRole="image" accessibilityLabel={`Shot chart, ${shots.length} shots so far`}>
        <Svg width={w} height={h}>
          <Rect x={1} y={1} width={w - 2} height={h + 20} fill={C.ice} stroke={C.ink} strokeWidth={1.8} />
          <G fill="none" stroke="#8C8275" strokeWidth={1.3}>
            <Rect x={17 * k} y={0} width={16 * k} height={Y(13.75)} /><Circle cx={25 * k} cy={Y(13.75)} r={6 * k} /><Path d={`M${3 * k},0L${3 * k},${Y(yc)}A${23.75 * k},${23.75 * k} 0 0 0 ${47 * k},${Y(yc)}L${47 * k},0`} />
          </G>
          {bins.map(([key, b]) => {
            const pts = b.s.reduce((q, s) => q + (s.made ? s.pts : 0), 0), xp = b.s.reduce((q, s) => q + s.xfg * s.pts, 0), d = Math.max(-1, Math.min(1, (pts - xp) / (1 + b.s.length * 0.6))), r = R * k * Math.min(0.98, 0.42 + 0.2 * b.s.length);
            return <Path key={key} d={hex(b.x * k, Y(b.y), r)} fill={d >= 0 ? mix(color, 0.35 + 0.65 * d, C.ice) : mix("#8C8275", 0.2 - 0.5 * d, C.ice)} stroke={sel === key ? C.blue : C.paper} strokeWidth={sel === key ? 3 : 1} />;
          })}
          <Circle cx={25 * k} cy={Y(0)} r={0.85 * k} stroke={C.red} strokeWidth={2} fill="none" /><Line x1={22 * k} x2={28 * k} y1={Y(-1.25)} y2={Y(-1.25)} stroke={C.ink} strokeWidth={2} />
        </Svg>
      </View>
    </GestureDetector>
  );
}
