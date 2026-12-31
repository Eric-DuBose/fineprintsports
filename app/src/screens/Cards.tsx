// The player rating card on a phone: the condensed card Eric approved Dec 31 2026 (nhl/players/rating_card.py --phone), with every box, number and season open to a tap.
// Same boxes, same nine skills in the same spots for every skater, dollars first. Set in Inter, the card's font; the rest of the app stays in Lora.
import { useNavigation } from "@react-navigation/native";
import React, { useCallback, useEffect, useMemo, useState } from "react";
import { FlatList, Modal, Pressable, ScrollView, Text, TextInput, View, type StyleProp, type TextProps, type TextStyle, type ViewStyle } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import Svg, { Circle, Line, Path, Text as STxt } from "react-native-svg";
import { C, PAD } from "../theme";
import { Fit, Logo, Row, Tap } from "../ui/base";
import { Back } from "../ui/page";
import { Scrub } from "../ui/charts";
import { cardIndex, cardOf, league, matches, ramp, surplus, type Card, type Index, type Listed, type Money } from "../lib/cards";
import { fmtDay, ord } from "../lib/fmt";
import type { SP } from "../nav";

const BLUE = "#0B4EA2", RED = "#C0311E", NA = "#EFEBE3", W = { r: "Inter_500Medium", s: "Inter_600SemiBold", b: "Inter_700Bold", x: "Inter_800ExtraBold" };
function I({ w = "s", size = 14, c = C.ink, center, right, tight, lh, style, ...p }: TextProps & { w?: keyof typeof W; size?: number; c?: string; center?: boolean; right?: boolean; tight?: boolean; lh?: number }) {
  return <Text {...p} style={[{ fontFamily: W[w], fontSize: size, lineHeight: lh ?? Math.round(size * (size > 22 ? 1.1 : 1.28)), color: c, letterSpacing: tight ? -size * 0.04 : 0, fontVariant: ["tabular-nums"], textAlign: center ? "center" : right ? "right" : "left" }, style as StyleProp<TextStyle>]} />;
}
const minus = (v: number, d = 1) => v.toFixed(d).replace("-", "\u2212"), long = (d: string) => fmtDay(d, { month: "long", day: "numeric", year: "numeric" });
const THIRD = ["Bottom", "Middle", "Top"], SHORT: Record<string, string> = { p60: "Pts per 60", ixg: "xG", mid: "High slot", easy: "Other shots", gsae: "Goals saved" };
const surname = (n: string) => n.split(" ").slice(1).join(" ") || n;

/** One load for a screen: the value, or a line to show in its place. */
function useLoad<X>(get: () => Promise<X>, deps: React.DependencyList): [X | null, boolean, () => void] {
  const [v, setV] = useState<X | null>(null), [bad, setBad] = useState(false), [n, again] = useState(0);
  useEffect(() => { let on = true; setBad(false); get().then((x) => on && setV(x), () => on && (setV(null), setBad(true))); return () => { on = false; }; }, [...deps, n]);
  return [v, bad, useCallback(() => again((x) => x + 1), [])];
}
const Wait = ({ bad, again }: { bad: boolean; again: () => void }) => <View style={{ padding: PAD, gap: 12 }}><I size={16}>{bad ? "The cards didn't load." : "Loading the cards…"}</I>{bad && <Pill on label="Try again" onPress={again} />}</View>;
const Pill = ({ label, on, onPress, fill = C.ink }: { label: string; on?: boolean; onPress: () => void; fill?: string }) => <Tap label={label} on={on} onPress={onPress} style={{ minHeight: 44, paddingHorizontal: 14, borderRadius: 8, borderWidth: 1.5, borderColor: on ? fill : C.ink, backgroundColor: on ? fill : "#fff", alignItems: "center", justifyContent: "center", alignSelf: "flex-start" }}><I w="b" size={15} c={on ? "#fff" : C.ink}>{label}</I></Tap>;
const Chip = ({ v, look, plain, w = 40 }: { v: number; look: [string, string]; plain?: boolean; w?: number }) => <View style={{ width: w, borderRadius: 5, backgroundColor: plain ? "#fff" : look[0], borderWidth: plain ? 1.5 : 0, borderColor: "#1A161255" }}><I w="x" size={15} center c={plain ? C.ink : look[1]} lh={plain ? 23 : 26}>{v}</I></View>;

function Shell({ title, right, children }: { title: string; right?: React.ReactNode; children: React.ReactNode }) {
  const ins = useSafeAreaInsets();
  return <View style={{ flex: 1, backgroundColor: C.paper, alignItems: "center", paddingTop: ins.top }}><Row style={{ width: "100%", maxWidth: 560, minHeight: 50, paddingHorizontal: PAD - 6 }}><Back /><I w="x" size={18} accessibilityRole="header" style={{ flex: 1 }}>{title}</I>{right}</Row><View style={{ flex: 1, width: "100%", maxWidth: 560 }}>{children}</View></View>;
}

// ---------- every player
function Finder({ ix, pick, skip }: { ix: Index; pick: (id: number) => void; skip?: number }) {
  const [pos, setPos] = useState<string>("all"), [q, setQ] = useState(""), [team, setTeam] = useState("");
  const rows = useMemo(() => ix.players.filter((p) => p[0] !== skip && (pos === "all" || p[4] === pos) && (!team || p[2] === team) && (!q.trim() || matches(p[1], q))), [ix, pos, q, team, skip]);
  const looks = useMemo(() => Object.fromEntries(Object.entries(ix.teams).map(([k, t]) => [k, ramp(t.ink)])), [ix]);
  const row = ({ item: p }: { item: Listed }) => (
    <Tap label={`${p[1]}, ${ix.teams[p[2]].name}, ${p[5] == null ? "not rated yet" : `overall ${p[5]}`}`} onPress={() => pick(p[0])}><Row gap={10} style={{ minHeight: 54, paddingHorizontal: PAD, borderBottomWidth: 1, borderBottomColor: C.hair }}>
      <Logo sport="nhl" team={p[2]} size={28} /><View style={{ flex: 1 }}><I w="b" size={16} numberOfLines={1}>{p[1]}</I><I w="r" size={13} c={C.mut}>{p[3]}{p[8] ? `, ${p[8]}` : ""}{p[6] ? `, ${ord(p[6])} of ${ix.n[p[4]]}` : ""}</I></View>
      {p[5] == null ? <I w="r" size={13} c={C.mut}>Not rated yet</I> : <Chip v={p[5]} look={looks[p[2]](p[5])} w={46} />}</Row></Tap>);
  return (
    <FlatList data={rows} keyExtractor={(p) => String(p[0])} renderItem={row} initialNumToRender={14} keyboardShouldPersistTaps="handled"
      ListHeaderComponent={<View style={{ paddingHorizontal: PAD, gap: 6, paddingBottom: 6 }}>
        <TextInput value={q} onChangeText={setQ} placeholder="Find a player" placeholderTextColor={C.mut} accessibilityLabel="Find a player" autoCorrect={false} style={{ fontFamily: W.s, fontSize: 16, minHeight: 46, borderWidth: 1.5, borderColor: C.ink, borderRadius: 8, paddingHorizontal: 12, backgroundColor: "#fff", color: C.ink }} />
        <Choice opts={[["all", "All"], ["F", "Forwards"], ["D", "Defense"], ["G", "Goalies"]]} value={pos} onChange={setPos} />
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 4 }}>{Object.entries(ix.teams).map(([k, t]) => <Tap key={k} on={team === k} label={t.name} onPress={() => setTeam(team === k ? "" : k)} style={{ width: 46, height: 46, alignItems: "center", justifyContent: "center", borderRadius: 8, borderWidth: 2, borderColor: team === k ? C.ink : C.paper }}><Logo sport="nhl" team={k} size={34} /></Tap>)}</ScrollView>
        <I w="r" size={13} c={C.mut}>{rows.length} {rows.length === 1 ? "player" : "players"}{team ? ` on the ${ix.teams[team].name}` : ""}. Overall is a percentile within his position. Games through {long(ix.through)}.</I></View>} />
  );
}
const Choice = ({ opts, value, onChange }: { opts: [string, string][]; value: string; onChange: (k: string) => void }) => <Row gap={6} style={{ flexWrap: "wrap" }}>{opts.map(([k, l]) => <Tap key={k} label={l} on={k === value} onPress={() => onChange(k)} style={{ minHeight: 40, justifyContent: "center", paddingHorizontal: 12, borderRadius: 20, borderWidth: 1.5, borderColor: k === value ? C.ink : "#1A161255", backgroundColor: k === value ? C.ink : "#fff" }}><I size={14} c={k === value ? "#fff" : C.ink}>{l}</I></Tap>)}</Row>;

export function Cards() {
  const nav = useNavigation(), [ix, bad, again] = useLoad(cardIndex, []);
  return <Shell title="Player cards">{ix ? <Finder ix={ix} pick={(id) => nav.navigate("Card", { id: String(id) })} /> : <Wait bad={bad} again={again} />}</Shell>;
}

// ---------- one card
type Open = { kind: "all" | "part" | "st"; k: string; name: string };
export function CardScreen({ route }: SP<"Card">) {
  const nav = useNavigation(), { id, vs } = route.params, [d, bad, again] = useLoad(() => Promise.all([cardIndex(), cardOf(id), vs ? cardOf(vs) : null]), [id, vs]), [open, setOpen] = useState<Open | null>(null), [pick, setPick] = useState(false);
  if (!d || String(d[1].id) !== id) return <Shell title="Player card"><Wait bad={bad} again={again} /></Shell>;
  const [ix, c, o] = d, board = ix.players.filter((p) => p[4] === c.G && p[6] != null).sort((a, b) => a[6]! - b[6]!), at = board.findIndex((p) => p[0] === c.id), go = (to: number, other?: number) => { setOpen(null); setPick(false); nav.navigate("Card", { id: String(to), vs: other ? String(other) : undefined }, { pop: false }); };
  return (
    <Shell title="Player card" right={<Tap label={o ? "Stop comparing" : "Compare with another player"} onPress={() => (o ? nav.setParams({ vs: undefined } as never) : setPick(true))} style={{ minHeight: 44, justifyContent: "center" }}><I w="b" size={15} c={BLUE}>{o ? "Stop comparing" : "Compare"}</I></Tap>}>
      <ScrollView contentContainerStyle={{ paddingHorizontal: 12, paddingBottom: 48 }}>
        <Face c={c} o={o} ix={ix} open={setOpen} />
        {at >= 0 && <Row style={{ justifyContent: "space-between", marginTop: 18 }}>{[at - 1, at + 1].map((j, i) => board[j] ? <Tap key={i} label={`${ord(board[j][6])}: ${board[j][1]}`} onPress={() => go(board[j][0], o?.id)} style={{ minHeight: 48, justifyContent: "center", flex: 1 }}><I size={13} c={C.mut} right={!!i}>{ord(board[j][6])}</I><I w="b" size={15} c={BLUE} right={!!i}>{board[j][1]}</I></Tap> : <View key={i} />)}</Row>}
        <I w="r" size={13} c={C.mut} style={{ marginTop: 14 }}>Games through {long(c.through)}. {c.rated ? `${c.G === "G" ? "" : `The first ${c.G === "D" ? "four" : "five"} boxes are 5-on-5. `}Years are when the season ended. ` : ""}Worth is our model's estimate, never more than 20% of the cap. Pay is his cap hit from a published source. Data: NHL.</I>
      </ScrollView>
      <Sheet show={!!open} close={() => setOpen(null)}>{open && <Detail c={c} ix={ix} o={open} go={(to) => go(to, o && o.id !== to ? o.id : undefined)} />}</Sheet>
      <Sheet show={pick} close={() => setPick(false)} tall><I w="x" size={20} style={{ paddingHorizontal: PAD, marginBottom: 8 }}>Compare {surname(c.name)} with…</I><Finder ix={ix} skip={c.id} pick={(to) => { setPick(false); nav.setParams({ vs: String(to) } as never); }} /></Sheet>
    </Shell>
  );
}

function Face({ c, o, ix, open }: { c: Card; o: Card | null; ix: Index; open: (x: Open) => void }) {
  const ink = ix.teams[c.team].ink, shade = useMemo(() => ramp(ink), [ink]), G = c.G === "G", tiles = c.tiles ?? [], cut = G ? 3 : 4, war = c.war, them = o ? surname(o.name) : "", sameKind = !!o?.rated && (o.G === "G") === G;
  const h3: ViewStyle = { borderBottomWidth: 2, borderBottomColor: C.ink, paddingBottom: 4, marginBottom: 5 };
  const tile = ([k, n]: [string, string]) => {
    const p = c.parts?.[k], s = c.st[k]; let look: [string, string] | null = null, big = "n/a", sub = " ";
    if (G) { if (s?.[1] != null) { look = shade(s[1]); big = String(s[1]); sub = ord(s[2]); } }
    else if (p) { if (p.third != null) { look = shade([17, 50, 83][p.third]); big = p.goals; sub = `${THIRD[p.third]} third`; } else if (p.pct != null) { look = shade(p.pct); big = String(p.pct); sub = ord(p.rank); } else { look = ["#fff", C.ink]; big = p.goals; sub = "goals"; } }
    const q = o?.parts?.[k], other = sameKind ? (G ? o!.st[k]?.[1] ?? "n/a" : q ? q.pct ?? q.goals : "n/a") : null, name = SHORT[k] ?? n, col = look?.[1] ?? C.mut;
    return <Tap key={k} disabled={!look} label={`${name}: ${big}, ${sub}${other != null ? `. ${them} ${other}` : ""}`} onPress={() => open({ kind: G ? "st" : "part", k, name: n })} style={{ flex: 1, minHeight: 82, borderRadius: 6, paddingVertical: 6, backgroundColor: look?.[0] ?? NA, borderWidth: look?.[0] === "#fff" ? 1.5 : 0, borderColor: "#1A161255" }}>
      <I w="b" size={13} c={col} center numberOfLines={1}>{name}</I><I w="x" size={30} c={col} center tight>{big}</I><I size={13} c={col} center>{sub}</I>{other != null && <I size={13} c={col} center numberOfLines={1} style={{ marginTop: 3 }}>vs {other}</I>}</Tap>;
  };
  return (
    <View>
      <Tap label={c.all ? `${c.name}, overall ${c.all[0]}` : c.name} disabled={!c.all} onPress={() => open({ kind: "all", k: "", name: "Overall" })} style={{ flexDirection: "row", borderRadius: 8, overflow: "hidden", backgroundColor: ink, borderWidth: 2, borderColor: ink, minHeight: 88 }}>
        <View style={{ width: 66, backgroundColor: "#fff", alignItems: "center", justifyContent: "center" }}><Logo sport="nhl" team={c.team} size={56} /></View>
        <View style={{ flex: 1, paddingLeft: 10, paddingVertical: 9, justifyContent: "center" }}><I w="x" size={c.name.length > 17 ? 18 : 21} c="#fff" tight>{c.name}</I><I size={13} c="#fff" style={{ marginTop: 3 }}>{[c.job, c.age].filter(Boolean).join(", ")}</I><I size={13} c="#fff">{c.pay ?? "Pay not on file"}</I></View>
        <View style={{ width: 88, alignItems: "center", justifyContent: "center" }}><I size={13} c="#fff">Overall</I><I w="x" size={c.all ? 42 : 30} c="#fff" tight>{c.all?.[0] ?? "n/a"}</I>{c.all && <I size={13} c="#fff">{ord(c.all[1])} of {c.n}</I>}</View>
      </Tap>
      {o && <Row gap={8} style={{ marginTop: 8, padding: 10, backgroundColor: "#fff", borderRadius: 6, borderWidth: 1.5, borderColor: "#1A161226" }}><Logo sport="nhl" team={o.team} size={26} /><I size={14} style={{ flex: 1 }}>Against {o.name}, {o.all ? `${o.all[0]} overall, ${ord(o.all[1])} of ${o.n} ${o.group}` : "not rated yet"}. {sameKind ? "His numbers come second." : "His boxes can't be set beside these."}{o.G !== c.G ? ` Percentiles come from different groups: ${c.group} and ${o.group}.` : ""}</I></Row>}
      {!c.rated && <View style={{ marginTop: 8, padding: 12, backgroundColor: "#fff", borderRadius: 6, borderWidth: 1.5, borderColor: "#1A161226" }}><I w="x" size={16}>Not enough to rate yet</I><I w="r" size={14} style={{ marginTop: 3 }}>He has {c.need[0]} of the {c.need[1]} {c.need[2]} we ask for before ranking anyone. His season so far is below.</I></View>}
      {!!tiles.length && c.rated && <View style={{ marginTop: 8, gap: 6 }}><Row gap={6} style={{ alignItems: "stretch" }}>{tiles.slice(0, cut).map(tile)}</Row><Row gap={6} style={{ alignItems: "stretch" }}>{tiles.slice(cut).map(tile)}</Row></View>}
      <View style={{ flexDirection: "row", flexWrap: "wrap", backgroundColor: "#fff", borderRadius: 6, borderWidth: 1.5, borderColor: "#1A161226", paddingVertical: 6, marginTop: 9 }}>
        {c.line.map(([k, n]) => { const v = c.st[k]; return <Tap key={k} disabled={!v} label={`${n}: ${v?.[0] ?? "n/a"}${v?.[2] ? `, ${ord(v[2])}` : ""}`} onPress={() => open({ kind: "st", k, name: n })} style={{ width: "33.33%", paddingVertical: 4 }}><I size={13} c={C.mut} center>{SHORT[k] ?? n}</I><I w="x" size={22} center tight>{v?.[0] ?? "n/a"}</I><I size={13} c={C.mut} center>{v?.[2] ? ord(v[2]) : ""}</I>{o && (o.G === "G") === G && <I w="b" size={13} center>vs {o.st[k]?.[0] ?? "n/a"}</I>}</Tap>; })}
      </View>
      {c.rated && <View style={{ flexDirection: "row", gap: 10, marginTop: 14 }}>{c.nine.map(([h, rows]) => <View key={h} style={{ flex: 1 }}><View style={h3}><I w="x" size={14} style={{ letterSpacing: h.length > 12 ? -0.9 : -0.5 }} numberOfLines={1}>{h}</I></View>{rows.map(([k, n]) => { const v = c.st[k], w = o?.st[k]; return (
        <Tap key={k} disabled={!v} label={`${n}: ${v ? `${v[0]}, percentile ${v[1]}` : "not available"}`} onPress={() => open({ kind: "st", k, name: n })} style={{ minHeight: 54, justifyContent: "center" }}><Row gap={6}>{v?.[1] != null ? <Chip v={v[1]} look={shade(v[1])} plain={c.plain.includes(k)} /> : <I size={14} c={C.mut}>n/a</I>}{sameKind ? <I w="b" size={14} numberOfLines={1}>{w?.[1] ?? "n/a"}</I> : v && <I w="b" size={14}>{v[0]}</I>}</Row><I w="r" size={13} numberOfLines={1} style={{ marginTop: 1 }}>{n}</I></Tap>); })}</View>)}</View>}
      {c.rated && war && <Trend title={<I w="x" size={15}>Wins above replacement</I>} lines={[{ color: C.ink, pts: war }]} other={o?.war ? { name: them, pts: [o.war] } : undefined} f={(v) => minus(v)} top={3.4} unit="wins" />}
      {c.rated && (G && c.saved ? <Trend title={<I w="x" size={15}>Goals saved above expected</I>} lines={[{ color: BLUE, pts: c.saved }]} other={o?.saved ? { name: them, pts: [o.saved] } : undefined} f={(v) => (v > 0 ? "+" : "") + minus(v, 0)} top={30} unit="goals" />
        : c.years && <Trend title={<I w="x" size={15}><I w="x" size={15} c={BLUE}>Offense</I> vs <I w="x" size={15} c={RED}>defense</I></I>} lines={(["offense", "defense"] as const).map((k, i) => ({ color: i ? RED : BLUE, name: k, pts: c.years!.map((y) => [y[0], y[1][k] ?? null] as [number, number | null]) }))} other={o?.years ? { name: them, pts: ["offense", "defense"].map((k) => o.years!.map((y) => [y[0], y[1][k] ?? null] as [number, number | null])) } : undefined} f={(v) => String(v)} top={100} grid={[50, 100]} unit="percentile" />)}
      {c.rated ? <Pay money={c.money} /> : null}
    </View>
  );
}

// ---------- by season: drag or tap for one year
type Pts = [number, number | null][];
function Trend({ title, lines, other, f, top, grid, unit }: { title: React.ReactNode; lines: { color: string; name?: string; pts: Pts }[]; other?: { name: string; pts: Pts[] }; f: (v: number) => string; top: number; grid?: number[]; unit: string }) {
  const ghost = other?.pts ?? [], years = [...new Set([...lines.map((l) => l.pts), ...ghost].flat().map((p) => p[0]))].sort((a, b) => a - b), [sel, setSel] = useState<number | null>(null), n = years.length, yr = sel != null && years.includes(sel) ? sel : years[n - 1];
  const all = [...lines.map((l) => l.pts), ...ghost].flat().map((p) => p[1]).filter((v): v is number => v != null), hi = Math.max(top, ...all.map((v) => (top === 100 ? v : v * 1.1))), lo = Math.min(0, ...all.map((v) => v * 1.8)), H = 138, T = 24, B = 28, y = (v: number) => T + ((H - T - B) * (hi - v)) / (hi - lo || 1), at = (p: Pts, k: number) => p.find((q) => q[0] === k)?.[1] ?? null;
  const said = lines.map((l, i) => { const v = at(l.pts, yr), w = ghost[i] && at(ghost[i], yr); return `${l.name ? l.name + " " : ""}${v == null ? "not rated" : f(v)}${other ? ` (${other.name} ${w == null ? "not rated" : f(w)})` : ""}`; }).join(", ");
  return (
    <View style={{ marginTop: 16 }}><View style={{ borderBottomWidth: 2, borderBottomColor: C.ink, paddingBottom: 4 }}>{title}</View>
      <Fit>{(w) => { const x = (k: number) => (n < 2 ? w / 2 : 20 + ((w - 44) * years.indexOf(k)) / (n - 1)), path = (p: Pts) => { let d = "", pen = false; for (const [k, v] of p) { if (v == null) { pen = false; continue; } d += `${pen ? "L" : "M"}${x(k).toFixed(1)},${y(v).toFixed(1)}`; pen = true; } return d; };
        return <Scrub w={w} h={H} at={n < 2 ? 0 : years.indexOf(yr) / (n - 1)} step={1 / Math.max(1, n - 1)} label="By season" value={`Season ending ${yr}: ${said}`} onAt={(q) => setSel(years[Math.max(0, Math.min(n - 1, Math.round(((q * w - 20) / (w - 44)) * (n - 1))))])}>
          <Svg width={w} height={H}>
            {[0, ...(grid ?? [top === 3.4 ? 3 : top])].map((g) => <Line key={g} x1={0} x2={w} y1={y(g)} y2={y(g)} stroke={C.ink} strokeOpacity={g ? 0.15 : 0.45} />)}
            <Line x1={x(yr)} x2={x(yr)} y1={6} y2={H - B + 6} stroke={C.ink} strokeOpacity={0.4} strokeDasharray="3 3" />
            {ghost.map((p, i) => <Path key={i} d={path(p)} stroke={lines[i].color === C.ink ? C.mut : lines[i].color} strokeWidth={2} strokeDasharray="5 5" fill="none" />)}
            {lines.map((l, i) => <React.Fragment key={i}><Path d={path(l.pts)} stroke={l.color} strokeWidth={3} fill="none" strokeLinejoin="round" />{l.pts.map(([k, v]) => v == null ? null : <Circle key={k} cx={x(k)} cy={y(v)} r={4.5} fill={k === years[n - 1] ? "#fff" : l.color} stroke={l.color} strokeWidth={2.4} />)}</React.Fragment>)}
            {years.map((k) => { const v = lines.map((l) => ({ l, v: at(l.pts, k) })).filter((q) => q.v != null).sort((a, b) => b.v! - a.v!); return v.map((q, i) => { const near = [years.indexOf(k) - 1, years.indexOf(k) + 1].map((j) => at(q.l.pts, years[j])), dip = v.length === 1 && q.v! < 0 && near.every((z) => z == null || z > q.v!), under = dip || (i > 0 && y(q.v!) - y(v[0].v!) < 36), ty = y(q.v!) + (under ? 19 : -9); return [true, false].map((halo) => <STxt key={`${k}${i}${halo}`} x={x(k)} y={ty} textAnchor="middle" fontFamily={W.x} fontSize={13} fill={halo ? C.paper : q.l.color} stroke={halo ? C.paper : "none"} strokeWidth={halo ? 4 : 0}>{f(q.v!)}</STxt>); }); })}
            {years.map((k) => <STxt key={k} x={x(k)} y={H - 5} textAnchor="middle" fontFamily={k === yr ? W.x : W.s} fontSize={14} fill={C.ink}>{k}</STxt>)}
          </Svg></Scrub>; }}</Fit>
      <I size={13} c={C.mut}>Season ending {yr}: {said} {unit}</I></View>
  );
}

// ---------- worth, minus pay, equals surplus
function Pay({ money }: { money: Money[] }) {
  const [i, setI] = useState(money.length - 1), k = Math.min(i, money.length - 1), m = money[k], s = surplus(m), usd = (v: number) => `$${v.toFixed(1)}M`, pay = m[3] == null ? null : Math.abs(m[3] - Math.round(m[3] * 10) / 10) > 0.004 ? `$${m[3].toFixed(2)}M` : usd(m[3]);
  const col = (h: string, v: string, d: string, c: string, end?: boolean) => <View style={{ flexShrink: 1 }}><I size={13} c={c} right={end}>{h}</I><I w="x" size={24} c={c} tight right={end}>{v}</I><I size={13} c={c} right={end}>{d}</I></View>, up = !s || s.gap >= 0;
  return (
    <View style={{ borderTopWidth: 2, borderTopColor: C.ink, marginTop: 14, paddingTop: 8 }}>
      <Row style={{ justifyContent: "space-between" }} gap={4}>{col("Worth", m[2] == null ? "n/a" : usd(m[2]), m[2] == null ? "no rating" : `${((100 * m[2]) / m[1]).toFixed(1)}% of cap`, BLUE)}<I w="b" size={20}>{"\u2212"}</I>{col("Paid", pay ?? "n/a", m[3] == null ? "not on file" : `${((100 * m[3]) / m[1]).toFixed(1)}% of cap`, C.ink)}<I w="b" size={20}>=</I>{col("Surplus value", s ? `${s.gap < 0 ? "\u2212" : ""}${usd(Math.abs(s.gap))}` : "n/a", s ? `${Math.abs(s.gapPc).toFixed(1)}% cap ${up ? "saved" : "lost"}` : " ", up ? C.ink : RED, true)}</Row>
      {money.length > 1 && <Row gap={4} style={{ marginTop: 8 }}>{money.map((q, j) => <Tap key={q[0]} on={j === k} label={`Season ending ${q[0]}`} onPress={() => setI(j)} style={{ flex: 1, minHeight: 44, borderRadius: 6, alignItems: "center", justifyContent: "center", backgroundColor: j === k ? C.ink : "#fff", borderWidth: 1.5, borderColor: j === k ? C.ink : "#1A161226" }}><I w="b" size={15} c={j === k ? "#fff" : C.ink}>{q[0]}</I></Tap>)}</Row>}
    </View>
  );
}

// ---------- one number, opened up
function Sheet({ show, close, children, tall }: { show: boolean; close: () => void; children: React.ReactNode; tall?: boolean }) {
  const ins = useSafeAreaInsets();
  return <Modal visible={show} transparent animationType="slide" onRequestClose={close}><Pressable accessibilityLabel="Close" style={{ flex: 1, minHeight: 60, backgroundColor: "#1A161255" }} onPress={close} />
    <View accessibilityViewIsModal style={{ backgroundColor: C.paper, borderTopWidth: 3, borderTopColor: C.ink, maxHeight: "84%", height: tall ? "84%" : undefined, width: "100%", maxWidth: 560, alignSelf: "center", paddingTop: 6, paddingBottom: ins.bottom + 10 }}><Tap label="Close" onPress={close} style={{ alignSelf: "flex-end", minHeight: 44, justifyContent: "center", paddingHorizontal: PAD }}><I w="b" size={15} c={BLUE}>Close</I></Tap>{children}</View></Modal>;
}
function Detail({ c, ix, o, go }: { c: Card; ix: Index; o: Open; go: (id: number) => void }) {
  const G = c.G === "G", p = o.kind === "part" ? c.parts![o.k] : null, v = o.kind === "all" ? [String(c.all![0]), null, c.all![1]] as const : p ? [p.goals, p.pct ?? null, p.rank ?? null] as const : c.st[o.k], shade = ramp(ix.teams[c.team].ink), flat = c.plain.includes(o.k), [mine, setMine] = useState("league");
  const text = o.kind === "all" ? ix.words.all[G ? 1 : 0] : o.kind === "part" ? ix.words.part[o.k] : c.line.some((l) => l[0] === o.k && l[1] === o.name) ? ix.words.line[o.k] ?? c.ex[o.k] : (c.tiles ?? []).some((t) => t[0] === o.k && t[1] === o.name) && G ? ix.words.tile[o.k] ?? c.ex[o.k] : c.ex[o.k] ?? ix.words.line[o.k], n = o.kind === "st" ? c.of[o.k] : c.n;
  const [L, bad, again] = useLoad<[number, string, number, number][]>(async () => { if (!v[2]) return []; if (o.kind === "all") return ix.players.filter((q) => q[4] === c.G && q[6] != null).map((q) => [q[0], "", q[5]!, q[6]!]); const f = await league(c.G); return Object.entries((o.kind === "part" ? f.parts : f.st)[o.k]).map(([i, x]) => [Number(i), ...x]); }, [c.id, o.k, o.kind]);
  const who = useMemo(() => new Map(ix.players.map((q) => [q[0], q])), [ix]);
  const rows = useMemo(() => { const s = [...(L ?? [])].sort((a, b) => a[3] - b[3] || (a[0] === c.id ? -1 : b[0] === c.id ? 1 : 0)); if (mine === "team") return s.filter((x) => who.get(x[0])?.[2] === c.team).map((x) => ({ x, gap: 0 })); const me = s.findIndex((x) => x[0] === c.id), keep = [...new Set([0, 1, 2, 3, 4, me - 2, me - 1, me, me + 1, me + 2, s.length - 1])].filter((i) => i >= 0 && i < s.length).sort((a, b) => a - b); return keep.map((i, j) => ({ x: s[i], gap: j ? i - keep[j - 1] - 1 : 0 })); }, [L, mine, c, who]);
  return (
    <ScrollView contentContainerStyle={{ paddingHorizontal: PAD, paddingBottom: 16 }}>
      <I w="x" size={21}>{o.name}</I><Row gap={12} style={{ marginVertical: 8 }}><I w="x" size={40} tight>{v[0]}</I>{v[1] != null && <Chip v={v[1]} look={shade(v[1])} plain={flat} w={50} />}<I size={14} style={{ flex: 1 }}>{v[2] ? `${ord(v[2])} of ${n} ${c.group}` : p ? "goals a season against an average player" : ""}</I></Row>
      <I w="r" size={15} lh={22}>{text}</I>{v[1] != null && <I w="r" size={15} lh={22} style={{ marginTop: 8 }}>{v[1]} means he is ahead of {v[1]}% of the {n} {c.group} ranked in it{flat ? ". This one is neither good nor bad" : ""}.</I>}
      {!!v[2] && <View style={{ marginTop: 12 }}>{L ? <><Choice opts={[["league", "League"], ["team", "His team"]]} value={mine} onChange={setMine} />{rows.map(({ x, gap }) => { const q = who.get(x[0])!, me = x[0] === c.id; return <React.Fragment key={x[0]}>{gap > 0 && <I w="r" size={13} c={C.mut} style={{ paddingVertical: 5 }}>{gap} between</I>}<Tap label={`${ord(x[3])}, ${q[1]}, ${x[1] || x[2]}`} disabled={me} onPress={() => go(x[0])}><Row gap={8} style={{ minHeight: 46, borderTopWidth: 1, borderTopColor: C.hair, backgroundColor: me ? "#0B4EA218" : undefined }}><I w="r" size={13} c={C.mut} style={{ width: 44 }}>{ord(x[3])}</I><Logo sport="nhl" team={q[2]} size={24} /><I w={me ? "x" : "s"} size={15} style={{ flex: 1 }} numberOfLines={1}>{q[1]}</I>{!!x[1] && <I w="b" size={15}>{x[1]}</I>}<Chip v={x[2]} look={ramp(ix.teams[q[2]].ink)(x[2])} plain={flat} /></Row></Tap></React.Fragment>; })}</> : <Wait bad={bad} again={again} />}</View>}
    </ScrollView>
  );
}
