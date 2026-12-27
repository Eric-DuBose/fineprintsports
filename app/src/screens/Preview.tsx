import React, { useMemo, useRef, useState } from "react";
import { View } from "react-native";
import { C, PAD } from "../theme";
import { Arrow, Btn, Logo, Row, Section, T, Tap } from "../ui/base";
import { KV, Page, Versus } from "../ui/page";
import { core, fmtMetric, gameById, previewFile, record, team, type Game } from "../lib/data";
import { etClock, etTime, fmtDay, lineTxt, ord, pair, pc, pc1, plural, sg } from "../lib/fmt";
import { drawFrom, rng } from "../lib/replay";
import { cheer, thud } from "../lib/haptics";
import { PickBox } from "./Picks";
import type { SP } from "../nav";

export function PreviewScreen({ route }: SP<"Preview">) {
  const { sport, id } = route.params, g = gameById(id), V = previewFile(sport, id);
  if (!g || !V) return <Page title="Preview"><T style={{ padding: PAD }}>This preview isn't in the app yet.</T></Page>;
  return <Body g={g} V={V} />;
}
function Body({ g, V }: { g: Game; V: any }) {
  const nhl = g.s === "nhl", { h, a } = g, p: number = g.pre ?? (nhl ? V.sim.home_win : V.model.p_home), ink: Record<string, string> = V.ink, nm = (t: string) => team(g.s, t).n, fav = p >= 0.5 ? h : a;
  return (
    <Page title={`${fmtDay(g.d)}, ${g.t ? etTime(g.t) : etClock(g.et)}`} top={<Versus sport={g.s} g={{ ...g, ink }} left={pair(p)[0]} right={pair(p)[1]} leftSub="to win" rightSub="to win" note={nhl ? V.venue : `Our line: ${nm(fav)} by ${lineTxt(V.model.line)}`} />}>
      <Section title="Your call" term="brier"><PickBox g={g} /></Section>
      {nhl ? <Nhl g={g} V={V} ink={ink} nm={nm} /> : <Nfl g={g} V={V} ink={ink} nm={nm} />}
      <Section title="Last meetings">
        {[...V.h2h].reverse().slice(0, 6).map((x: any, i: number) => { const H = x.home, A = x.away, hs = x.hs ?? x.hg, as = x.as_ ?? x.ag, y = String(x.season); return <Row key={i} style={{ minHeight: 42, borderBottomWidth: 1, borderBottomColor: C.hair, justifyContent: "space-between" }}><T size={15} c={C.mut}>{nhl ? `${y.slice(0, 4)}-${y.slice(6)}` : `${y}, Week ${x.week}`}</T><T size={16}><T w={as > hs ? "b" : "r"} size={16} c={ink[A]}>{nm(A)} {as}</T>, <T w={hs > as ? "b" : "r"} size={16} c={ink[H]}>{nm(H)} {hs}</T>{nhl && x.decision !== "REG" ? ` (${x.decision})` : ""}</T></Row>; })}
        {!V.h2h.length && <T>No recent meetings on file.</T>}
      </Section>
      {!nhl && <T size={13} c={C.mut} style={{ padding: PAD }}>Our lines are the model's own, for fun and for context. Gamble responsibly. 21+.</T>}
    </Page>
  );
}

/** Deals finals from the published simulation. `list`: [[home, away], share]. */
function Deal({ list, g, ink, nm }: { list: [[number, number], number][]; g: Game; ink: Record<string, string>; nm: (t: string) => string }) {
  const r = useRef(rng(Date.now() & 0xffffffff)), [s, set] = useState({ n: 0, hw: 0, last: null as [number, number] | null });
  const go = (k: number) => { let { n, hw, last } = s; for (let i = 0; i < k; i++) { last = drawFrom(list, r.current); n++; if (last[0] > last[1]) hw++; } k === 1 ? thud() : cheer(); set({ n, hw, last }); };
  return (
    <View>
      <Row><Btn style={{ flex: 1.2 }} onPress={() => go(1)}>Play the game</Btn><Btn ghost style={{ flex: 1 }} onPress={() => go(1000)}>1,000 times</Btn></Row>
      {s.last && <View style={{ marginTop: 14 }} accessibilityLiveRegion="polite"><Row style={{ justifyContent: "space-between" }}><T w="b" size={30} c={ink[g.a]}>{nm(g.a)} {s.last[1]}</T><T w="b" size={30} c={ink[g.h]}>{s.last[0]} {nm(g.h)}</T></Row><T size={16} style={{ marginTop: 4 }}>{plural(s.n, "game")} played: {nm(g.a)} won {(s.n - s.hw).toLocaleString("en-US")}, {nm(g.h)} won {s.hw.toLocaleString("en-US")}.</T></View>}
    </View>
  );
}

function Nhl({ g, V, ink, nm }: { g: Game; V: any; ink: Record<string, string>; nm: (t: string) => string }) {
  const { h, a } = g, N = 7, [q, setQ] = useState<[number, number] | null>(null);
  const m = useMemo(() => { const c = Array.from({ length: N }, () => Array(N).fill(0)); const tot = V.grid.reduce((s: number, x: number[]) => s + x[2], 0);   // the published grid leaves out scores that almost never happen
    V.grid.forEach(([H, A, p]: number[]) => { c[Math.min(N - 1, A)][Math.min(N - 1, H)] += p / tot; }); return c; }, [V]);
  const list = useMemo(() => V.grid.map(([H, A, p]: number[]) => [[H, A], p] as [[number, number], number]), [V]), mx = Math.max(...m.flat()), lab = (i: number) => (i === N - 1 ? `${i}+` : String(i));
  const f = (x: any, v: number) => (v == null ? "" : x.show ? x.show(v) : x.fmt === "{:.1f}" ? v.toFixed(1) : x.fmt === "{:+.1f}" ? sg(v) : v.toFixed(2));
  // the team pages' own numbers wherever both have them, so one stat never shows two values
  const same = (t: string, k: string) => { const c = core.metrics.nhl[t]?.[k], v = V.teams[t].metrics[k]; return c ? { ...v, season: c.v, rank: c.rank, last10: c.l10, trend: c.trend, show: (n: number) => fmtMetric("nhl", k, n) } : v; };
  return (
    <>
      <Section title="Play it before they do" sub="Each tap deals one final from the 10,000 games the model already played."><Deal list={list} g={g} ink={ink} nm={nm} />
        <T size={16} lh={23} style={{ minHeight: 48, marginTop: 16 }}>{q ? `${nm(a)} ${lab(q[0])}, ${nm(h)} ${lab(q[1])}: ${pc1(m[q[0]][q[1]])} of games.` : `Overtime comes up in ${pc(V.sim.ot_share)} of them and ${pc(V.sim.one_goal)} end one goal apart. Tap a box for its odds.`}</T>
        <T center size={13} w="s" c={ink[h]}>{nm(h)} goals</T>
        <Row gap={0}><View style={{ width: 26 }} />{m[0].map((_, i) => <T key={i} center w="b" size={14} c={ink[h]} style={{ flex: 1 }}>{lab(i)}</T>)}</Row>
        {m.map((row, r) => <Row key={r} gap={0}><T w="b" size={14} c={ink[a]} style={{ width: 26 }}>{lab(r)}</T>{row.map((v: number, c: number) => { const on = q?.[0] === r && q?.[1] === c; return <Tap key={c} on={on} label={`${nm(a)} ${lab(r)}, ${nm(h)} ${lab(c)}, ${pc1(v)}`} onPress={() => setQ([r, c])} style={{ flex: 1, height: 44, alignItems: "center", justifyContent: "center", borderWidth: on ? 2 : 0.5, borderColor: on ? C.blue : C.hair, backgroundColor: v >= mx * 0.85 ? C.panel : undefined }}><T size={14} w={v > mx * 0.5 ? "b" : "r"} c={v < 0.005 ? C.mut : r > c ? ink[a] : c > r ? ink[h] : C.ink}>{v < 0.005 ? "·" : pc(v)}</T></Tap>; })}</Row>)}
        <T size={13} c={C.mut} style={{ marginTop: 6 }}>{nm(a)} goals run down the side.</T>
      </Section>
      <Section title="In goal" term="gsax">{[a, h].map((t) => { const x = V.goalies[t]; return !x ? null : <View key={t} style={{ paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: C.hair }}><Row style={{ justifyContent: "space-between" }}><Row><Logo sport="nhl" team={t} /><T w="b" size={19} c={ink[t]}>{x.name}</T></Row><T w="b" size={22}>{sg(x.gsax)}</T></Row><T size={15} lh={22}>{x.rank ? `${ord(x.rank)} of ${x.of}. ` : ""}Last 10 {sg(x.last10_gsax)}. {x.confirmed ? "Confirmed starter." : "Likely starter, not confirmed."}</T></View>; })}</Section>
      <Section title="How they match up" term="rank" sub="Season number, league rank, last 10.">
        {Object.keys(V.teams[h].metrics).map((k) => { const x = same(a, k), y = same(h, k); return <View key={k} style={{ borderBottomWidth: 1, borderBottomColor: C.hair, paddingVertical: 8 }}><T center size={14}>{x.label}</T><Row style={{ justifyContent: "space-between" }}>{[[x, a], [y, h]].map(([z, t]: any) => <View key={t} style={{ alignItems: t === h ? "flex-end" : "flex-start" }}><T w="b" size={19} c={ink[t]}>{f(z, z.season)}</T><Row gap={5}><T size={14}>{ord(z.rank)}. Last 10 {f(z, z.last10)}</T><Arrow t={z.trend} /></Row></View>)}</Row></View>; })}
      </Section>
      <Section title="The little things" sub="Small habits that decide close games.">{Object.keys(V.teams[h].little).map((k) => { const x = V.teams[a].little[k], y = V.teams[h].little[k]; return !x || !y ? null : <KV key={k} l={x.label} a={x.disp} b={y.disp} ca={ink[a]} cb={ink[h]} sa={ord(x.rank)} sb={ord(y.rank)} />; })}</Section>
    </>
  );
}

function Nfl({ g, V, ink, nm }: { g: Game; V: any; ink: Record<string, string>; nm: (t: string) => string }) {
  const { h, a } = g, [ball, setBall] = useState(a), D = ball === a ? h : a, rows = ball === a ? V.radar.away_ball : V.radar.home_ball;
  const sw = [a, h].flatMap((t) => (["playoffs", "division", "seed1"] as const).map((k) => ({ t, k, v: V.swing?.[t]?.[k] }))).filter((x) => x.v && Math.abs(x.v[0] - x.v[1]) >= 0.02);
  const top: [string, number][] = V.sim.top;
  return (
    <>
      <Section title="The scores to beat">
        <KV l="Fine Print pick" a={String(V.model.fav === a ? Math.max(...V.model.pick) : Math.min(...V.model.pick))} b={String(V.model.fav === h ? Math.max(...V.model.pick) : Math.min(...V.model.pick))} ca={ink[a]} cb={ink[h]} />
        {V.eric?.home != null && <KV l="Eric's pick" a={String(V.eric.away)} b={String(V.eric.home)} ca={ink[a]} cb={ink[h]} />}
        <T size={16} lh={24} style={{ marginTop: 10 }}>The most common final in our 10,000 games is {nm(a)} {top[0][0].split("-")[1]}, {nm(h)} {top[0][0].split("-")[0]}, and even that shows up {pc1(top[0][1] / 10000)} of the time. {pc(V.sim.p_one_score)} finish within one score.</T>
      </Section>
      <Section title="When they have the ball" sub="League rank for the offense against the defense across from it. 1st is best.">
        <Row style={{ marginBottom: 6 }}>{[a, h].map((t) => <Tap key={t} on={ball === t} label={`${nm(t)} ball`} onPress={() => setBall(t)} style={{ flex: 1, minHeight: 52, justifyContent: "center", alignItems: "center", backgroundColor: ball === t ? ink[t] : C.panel }}><T w="b" c={ball === t ? C.paper : ink[t]}>{nm(t)} ball</T></Tap>)}</Row>
        {rows.map((r: any) => <KV key={r.label} l={r.label} a={ord(r.off)} b={ord(r.deff)} ca={ink[ball]} cb={ink[D]} sa={`${nm(ball)} offense`} sb={`${nm(D)} defense`} />)}
        {V.gaps[0] && <T size={16} lh={24} style={{ marginTop: 10 }}>Biggest mismatch: {V.gaps[0].label.toLowerCase()}, where the <T w="b" size={16} c={ink[V.gaps[0].off]}>{nm(V.gaps[0].off)}</T> rank {ord(V.gaps[0].off_rank)} and the <T w="b" size={16} c={ink[V.gaps[0].deff]}>{nm(V.gaps[0].deff)}</T> rank {ord(V.gaps[0].def_rank)} at stopping it.</T>}
      </Section>
      {!!sw.length && <Section title="What's riding on it" term="odds">{sw.map((x) => <Row key={x.t + x.k} style={{ minHeight: 50, borderBottomWidth: 1, borderBottomColor: C.hair, justifyContent: "space-between" }}><Row><Logo sport="nfl" team={x.t} size={24} /><T size={16}>{{ playoffs: "Make the playoffs", division: "Win the division", seed1: "Get the top seed" }[x.k]}</T></Row><T w="b" size={16} c={ink[x.t]}>Win {pc(Math.max(...x.v))}, lose {pc(Math.min(...x.v))}</T></Row>)}</Section>}
      <Section title="Who's hurt" sub="Share of snaps he plays when healthy.">{[a, h].map((t) => <View key={t} style={{ marginBottom: 12 }}><T w="b" size={18} c={ink[t]}>{nm(t)}</T>{(V.injuries?.[t] ?? []).slice(0, 8).map((x: any) => <Row key={x.name} style={{ minHeight: 40, borderBottomWidth: 1, borderBottomColor: C.hair }}><T size={15} style={{ flex: 1 }}>{x.name}, {x.pos}</T><T size={14} w="b" c={x.status === "Out" ? C.red : C.ink}>{x.status}</T><T size={14} right style={{ width: 44 }}>{x.snaps != null ? pc(x.snaps) : ""}</T></Row>)}{!(V.injuries?.[t] ?? []).length && <T>Nobody listed.</T>}</View>)}</Section>
    </>
  );
}
