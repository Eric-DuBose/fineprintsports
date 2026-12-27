// Small pieces shared by the list screens: a value slider, a game row, rows that slide to a new rank, a team picker.
import { useNavigation } from "@react-navigation/native";
import React, { useEffect, useRef } from "react";
import { ScrollView, View } from "react-native";
import Animated, { useAnimatedStyle, useReducedMotion, useSharedValue, withTiming } from "react-native-reanimated";
import { C, mix, type Sport } from "../theme";
import { Fit, Logo, Row, Spark, T, Tap } from "./base";
import { Scrub } from "./charts";
import { core, inkOf, record, team, type Game } from "../lib/data";
import { etClock, etTime, pc } from "../lib/fmt";
import { tick } from "../lib/haptics";

export const startOf = (g: Game) => (g.t ? Date.parse(/Z$/.test(g.t) ? g.t : g.t + "Z") : g.et ? Date.parse(`${g.d}T${g.et.padStart(5, "0")}:00-05:00`) : Date.parse(`${g.d}T17:00:00-05:00`));
export const isFinal = (g: Game) => g.hs != null && g.as_ != null;

export function Slider({ v, onV, left, right, label, steps }: { v: number; onV: (v: number) => void; left: string; right: string; label: string; steps?: number }) {
  const last = useRef(-1);
  const go = (f: number) => { const k = Math.round(f * (steps ?? 100)); if (k !== last.current) { last.current = k; tick(); } onV(f); };
  return (
    <Fit>{(w) => (
      <Scrub w={w} h={52} at={v} onAt={go} label={label} value={pc(v)} step={0.01}>
        <View style={{ flex: 1, justifyContent: "center" }}>
          <View style={{ flexDirection: "row", height: 6, borderRadius: 3, overflow: "hidden" }}><View style={{ width: v * w, backgroundColor: left }} /><View style={{ flex: 1, backgroundColor: right }} /></View>
          <View style={{ position: "absolute", left: Math.max(0, Math.min(w - 32, v * w - 16)), width: 32, height: 32, borderRadius: 16, backgroundColor: C.paper, borderWidth: 3, borderColor: C.ink }} />
        </View>
      </Scrub>)}</Fit>
  );
}

export function GameRow({ g }: { g: Game }) {
  const nav = useNavigation(), fin = isFinal(g), ch = inkOf(g, g.h), ca = inkOf(g, g.a), late = !fin && startOf(g) < Date.now();
  const go = g.page ? () => nav.navigate("Game", { sport: g.s, id: g.id }) : g.pv && g.s !== "nba" ? () => nav.navigate("Preview", { sport: g.s as "nhl" | "nfl", id: g.id }) : undefined;
  const side = (t: string, pts: number | undefined, won: boolean, c: string) => (
    <Row gap={9} style={{ minHeight: 32 }}><Logo sport={g.s} team={t} size={28} /><T w="b" size={18} c={c} style={{ flex: 1 }} numberOfLines={1}>{team(g.s, t).n}</T>{fin && <T size={21} w={won ? "b" : "r"}>{pts}</T>}</Row>);
  const fav = (g.pre ?? 0.5) >= 0.5 ? g.h : g.a;
  const body = (
    <Row gap={14} style={{ paddingVertical: 11, borderBottomWidth: 1, borderBottomColor: C.hair }}>
      <View style={{ flex: 1 }}>{side(g.a, g.as_, (g.as_ ?? 0) > (g.hs ?? 0), ca)}{side(g.h, g.hs, (g.hs ?? 0) > (g.as_ ?? 0), ch)}</View>
      <View style={{ width: 112, minHeight: 60, justifyContent: "center" }}>
        {fin && g.wp?.length ? <><Spark vals={g.wp} w={112} h={40} color={g.hs! >= g.as_! ? ch : ca} lo={0} hi={1} /><T size={13} c={C.mut}>Final{g.x ? ` (${g.x})` : ""}</T></>
          : <>{!fin && <T size={13} c={C.mut}>{late ? "Result not in yet" : g.t ? etTime(g.t) : etClock(g.et)}</T>}{fin && <T size={13} c={C.mut}>Final{g.x ? ` (${g.x})` : ""}</T>}
            {g.pre != null && <><T w="b" size={16} c={inkOf(g, fav)} numberOfLines={1}>{team(g.s, fav).n}</T><T size={14}>{pc(Math.max(g.pre, 1 - g.pre))}{fin ? " before" : " to win"}</T></>}</>}
      </View>
    </Row>);
  return go ? <Tap onPress={go} label={`${team(g.s, g.a).n} at ${team(g.s, g.h).n}`}>{body}</Tap> : body;
}

/** One table row that glides to its place whenever `i` changes. */
export function RankRow({ i, h, children }: { i: number; h: number; children: React.ReactNode }) {
  const y = useSharedValue(i * h), still = useReducedMotion();
  useEffect(() => { y.value = still ? i * h : withTiming(i * h, { duration: 260 }); }, [i, h, still, y]);
  const st = useAnimatedStyle(() => ({ transform: [{ translateY: y.value }] }));
  return <Animated.View style={[{ position: "absolute", left: 0, right: 0, top: 0, height: h }, st]}>{children}</Animated.View>;
}

/** Every logo in a league, sideways. */
export function TeamStrip({ sport, value, onPick }: { sport: Sport; value?: string; onPick: (t: string) => void }) {
  const ts = Object.keys(core.teams[sport]).sort(), ref = useRef<React.ComponentRef<typeof ScrollView>>(null), i = value ? ts.indexOf(value) : 0;
  // bring the chosen team into view once, then leave the strip where the reader puts it
  useEffect(() => { const id = setTimeout(() => ref.current?.scrollTo({ x: Math.max(0, i * 70 - 140), animated: false }), 0); return () => clearTimeout(id); }, [sport]);
  return (
    <ScrollView ref={ref} horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 4, paddingRight: 20 }}>
      {ts.map((t) => <Tap key={t} on={t === value} label={team(sport, t).n} onPress={() => onPick(t)} style={{ width: 66, paddingVertical: 7, alignItems: "center", borderBottomWidth: 3, borderBottomColor: t === value ? team(sport, t).ink : "transparent", backgroundColor: t === value ? mix(team(sport, t).ink, 0.1) : undefined }}><Logo sport={sport} team={t} size={36} /><T size={13} w={t === value ? "b" : "r"} numberOfLines={1}>{t}</T></Tap>)}
    </ScrollView>
  );
}
