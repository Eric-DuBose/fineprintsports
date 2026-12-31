// One clock for the whole game page. The dock stays under the thumb; every panel above reads the same moment.
import React, { useCallback, useEffect, useRef, useState } from "react";
import { AccessibilityInfo, View } from "react-native";
import Svg, { Circle, G, Line, Path, Rect } from "react-native-svg";
import { C, PAD, mix } from "../theme";
import { cheer } from "../lib/haptics";
import { Fit, Row, T, Tap } from "./base";
import { Scrub } from "./charts";

export type Moment = { p: number; hs: number; as: number; clock: string; say: string };
export type Timeline = { end: number; at: (t: number) => Moment; breaks: number[]; marks: { x: number; p: number; color: string; n?: number }[]; pts: number[][]; stops: number[]; secs: number };

/** Clock state. Playing runs the game in about `secs` seconds and rests for a beat on each score. */
export function useClock(tl: Timeline) {
  const [t, setT] = useState(tl.end), [playing, setPlaying] = useState(false), ref = useRef(t); ref.current = t;
  const seek = useCallback((x: number) => {
    const a = ref.current, b = Math.max(0, Math.min(tl.end, x));
    if (tl.stops.some((s) => (s > a && s <= b) || (s > b && s <= a))) cheer();
    ref.current = b; setT(b);
  }, [tl]);
  useEffect(() => {
    if (!playing) return;
    let raf = 0, last = 0, hold = 0;
    const loop = (now: number) => {
      const dt = last ? Math.min(0.1, (now - last) / 1000) : 0; last = now;
      if (hold > 0) hold -= dt;
      else {
        const a = ref.current, b = Math.min(tl.end, a + (dt * tl.end) / tl.secs), s = tl.stops.find((q) => q > a + 1e-6 && q <= b);
        seek(s ?? b); if (s != null) hold = 1.1;
        if ((s ?? b) >= tl.end) { setPlaying(false); return; }
      }
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(raf);
  }, [playing, tl, seek]);
  const play = useCallback(async () => {
    if (playing) { setPlaying(false); return; }
    if (await AccessibilityInfo.isReduceMotionEnabled().catch(() => false)) { const n = tl.stops.find((s) => s > ref.current + 1e-6) ?? (ref.current >= tl.end ? 0 : tl.end); seek(n); return; }
    if (ref.current >= tl.end - 1e-6) seek(0);
    setPlaying(true);
  }, [playing, tl, seek]);
  return { t, seek: useCallback((x: number) => { setPlaying(false); seek(x); }, [seek]), playing, play };
}

export function Dock({ tl, ck, m, a, h, ca, ch }: { tl: Timeline; ck: ReturnType<typeof useClock>; m: Moment; a: string; h: string; ca: string; ch: string }) {
  // on the ink ground a dark team color vanishes, so names here are paper with a swatch of the team's color
  const chip = (c: string) => <View style={{ width: 13, height: 13, borderRadius: 7, backgroundColor: c, borderWidth: 1.5, borderColor: C.paper }} />;
  return (
    <View style={{ paddingHorizontal: PAD, paddingTop: 8, paddingBottom: 6 }}>
      <Row style={{ justifyContent: "space-between" }}>
        <Row gap={6}>{chip(ca)}<T w="b" size={18} c={C.paper}>{a} {m.as}</T><T c={C.paper}> </T>{chip(ch)}<T w="b" size={18} c={C.paper}>{h} {m.hs}</T></Row>
        <T w="s" size={15} c={C.paper}>{m.clock}</T>
      </Row>
      <Row gap={12}>
        <Tap label={ck.playing ? "Pause" : "Play the game back"} onPress={ck.play} style={{ width: 48, height: 52, justifyContent: "center" }}>
          <Svg width={44} height={44} viewBox="0 0 44 44"><Circle cx={22} cy={22} r={21} fill={C.paper} />{ck.playing ? <G><Rect x={14} y={13} width={6} height={18} fill={C.ink} /><Rect x={24} y={13} width={6} height={18} fill={C.ink} /></G> : <Path d="M17 12.5L32 22 17 31.5Z" fill={C.ink} />}</Svg>
        </Tap>
        <Fit style={{ flex: 1 }}>{(w) => {
          const X = (v: number) => 11 + (v / tl.end) * (w - 22);
          return (
            <Scrub w={w} h={52} at={ck.t / tl.end} onAt={(f) => ck.seek(Math.max(0, Math.min(1, (f * w - 11) / (w - 22))) * tl.end)} label="Game clock" value={`${m.clock}, ${a} ${m.as}, ${h} ${m.hs}`}>
              <Svg width={w} height={52}>
                <Line x1={11} x2={w - 11} y1={26} y2={26} stroke="#6B6156" strokeWidth={3} strokeLinecap="round" /><Line x1={11} x2={X(ck.t)} y1={26} y2={26} stroke={C.paper} strokeWidth={3} strokeLinecap="round" />
                {tl.breaks.map((b) => <Line key={b} x1={X(b)} x2={X(b)} y1={18} y2={34} stroke="#8F8578" strokeWidth={1.5} />)}
                {tl.marks.map((k, i) => <Circle key={i} cx={X(k.x)} cy={26} r={5.5} fill={k.color} stroke={C.paper} strokeWidth={1.5} />)}
                <Circle cx={X(ck.t)} cy={26} r={11} fill={C.paper} stroke={mix(C.ink, 1)} strokeWidth={2} />
              </Svg>
            </Scrub>);
        }}</Fit>
      </Row>
    </View>
  );
}
