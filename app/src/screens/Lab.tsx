import { useNavigation } from "@react-navigation/native";
import React, { useEffect, useMemo, useRef, useState } from "react";
import { View } from "react-native";
import { C, PAD, SPORTS, SPORT_NAME, type Sport } from "../theme";
import { Arrow, Btn, Fit, Logo, Row, Section, Seg, T, Tap, Term } from "../ui/base";
import { Page } from "../ui/page";
import { Lines } from "../ui/charts";
import { TeamStrip } from "../ui/bits";
import { core, fmtMetric, playersFile, recent, seasonFile, team } from "../lib/data";
import { fmtDay, ord, pc, pc1 } from "../lib/fmt";
import { cheer, thud } from "../lib/haptics";
import { useStore } from "../lib/store";
import type { SP } from "../nav";
import { prepare, run } from "../../../site/public/app/nhl-sim.js";

export function Lab() {
  const nav = useNavigation();
  const door = (title: string, body: string, bg: string, go: () => void) => <Tap label={title} onPress={go} style={{ backgroundColor: bg, padding: PAD, paddingVertical: 24 }}><T w="b" size={27} c={C.paper}>{title}</T><T size={17} lh={25} c={C.paper} style={{ marginTop: 6 }}>{body}</T></Tap>;
  return (
    <Page title="The Lab">
      {door("Player cards", "Every NHL player rated, with what he is worth against what he is paid. Tap any number.", "#3E5B41", () => nav.navigate("Cards"))}
      {door("The season machine", "Decide any NHL game yourself and watch the playoff race change.", C.navy, () => nav.navigate("Machine"))}
      {door("Team against team", "Put any two teams side by side, in any of the three leagues.", C.red, () => nav.navigate("Duel"))}
      {door("Leaders", "Every NHL skater and goalie, sorted any way you like.", C.ink, () => nav.navigate("Leaders"))}
    </Page>
  );
}

// ---------- the season machine: the site's own simulation, run on the phone in small batches
type Out = { playoffs: number; division: number; cup: number; pts: number; p10: number; p90: number };
type Pin = "HR" | "HO" | "AO" | "AR";
const STEP = 100, FULL = 3000;
export function Machine({ route }: SP<"Machine">) {
  const P = seasonFile(), X = useMemo(() => prepare(P), []), st = useStore(), [t, setT] = useState<string>(route.params?.team ?? st.teams.nhl ?? "TBL");
  const [pins, setPins] = useState<Map<number, Pin>>(new Map()), base = useBatches(X, EMPTY), sim = useBatches(X, pins, pins.size > 0), S = pins.size ? sim : base;
  const next = useMemo(() => P.sim.games.map((g: any, i: number) => ({ i, d: g[1], H: g[2], A: g[3], p: g[4] })).filter((g: any) => g.H === t || g.A === t), [t]);
  const [more, setMore] = useState(10), set = (i: number, v: Pin | null) => { const m = new Map(pins); if (v) m.set(i, v); else m.delete(i); thud(); setPins(m); };
  const all = (win: boolean) => { const m = new Map(pins); next.slice(0, more).forEach((g: any) => m.set(g.i, (g.H === t) === win ? "HR" : "AR")); cheer(); setPins(m); };
  const T0 = team("nhl", t), now = S.out?.[t], was = base.out?.[t], pub = P.odds[t];
  const movers = useMemo(() => (pins.size && sim.out && base.out ? Object.keys(sim.out).map((k) => ({ k, d: sim.out![k].playoffs - base.out![k].playoffs })).filter((x) => x.k !== t && Math.abs(x.d) >= 0.015).sort((a, b) => Math.abs(b.d) - Math.abs(a.d)).slice(0, 6) : []), [sim.out, base.out, t]);
  const big = (l: string, k: "playoffs" | "division" | "cup") => <View style={{ flex: 1 }}><T size={14} c={C.paper}>{l}</T><T w="b" size={36} lh={44} c={C.paper}>{now ? pc(now[k]) : "..."}</T>{!!pins.size && was && now && <T size={14} c={C.paper}>was {pc(was[k])}</T>}</View>;
  return (
    <Page title="The season machine" right={<Term k="machine" />}>
      <View style={{ paddingHorizontal: PAD }}><TeamStrip sport="nhl" value={t} onPick={setT} /></View>
      <View style={{ backgroundColor: T0.ink, padding: PAD }}><T w="b" size={24} c={C.paper}>{T0.n}</T><Row style={{ marginTop: 8, alignItems: "flex-start" }}>{big("Playoffs", "playoffs")}{big("Division", "division")}{big("Cup", "cup")}</Row>
        <T size={15} c={C.paper} style={{ marginTop: 8 }}>{now ? `About ${Math.round(now.pts)} points, and between ${Math.round(now.p10)} and ${Math.round(now.p90)} in 8 seasons of 10.` : "Playing seasons."}</T>
        <T size={13} c={C.paper} style={{ marginTop: 4 }}>{S.n.toLocaleString("en-US")} seasons played on this phone{S.n < FULL ? ", still going" : ""}. Our published run has the playoffs at {pc1(pub.playoffs)}.</T>
        {!!now && now.cup > 0.25 && <T size={13} c={C.paper} style={{ marginTop: 4 }}>A Cup chance this high is above anything we've tested. Read it as rough.</T>}</View>
      <View style={{ padding: PAD }}><Row><Btn style={{ flex: 1 }} onPress={() => all(true)}>{`Win next ${more}`}</Btn><Btn ghost style={{ flex: 1 }} onPress={() => all(false)}>{`Lose next ${more}`}</Btn></Row>{!!pins.size && <Btn ghost style={{ marginTop: 8 }} onPress={() => setPins(new Map())}>{`Clear ${pins.size} locked ${pins.size === 1 ? "game" : "games"}`}</Btn>}</View>
      {!!movers.length && <Section title="Who else it moves" sub="Change in playoff chance.">{movers.map((m) => <Row key={m.k} style={{ minHeight: 44, borderBottomWidth: 1, borderBottomColor: C.hair }}><Logo sport="nhl" team={m.k} /><T w="b" size={17} c={team("nhl", m.k).ink} style={{ flex: 1 }}>{team("nhl", m.k).n}</T><T size={15}>{pc(base.out![m.k].playoffs)} to {pc(sim.out![m.k].playoffs)}</T><Arrow t={m.d > 0 ? "up" : "down"} /></Row>)}</Section>}
      <Section title="Decide the games" sub="Tap a team to give it the win. Tap again to hand it back to the model.">
        {next.slice(0, more).map((g: any) => { const v = pins.get(g.i), hw = v === "HR" || v === "HO", ot = v === "HO" || v === "AO"; const side = (tm: string, home: boolean) => { const on = !!v && hw === home, c = team("nhl", tm).ink; return <Tap on={on} label={`${team("nhl", tm).n} win`} onPress={() => set(g.i, on ? null : home ? "HR" : "AR")} style={{ flex: 1, minHeight: 52, flexDirection: "row", alignItems: "center", gap: 6, paddingHorizontal: 8, backgroundColor: on ? c : C.panel }}><Logo sport="nhl" team={tm} on={on ? c : undefined} size={26} /><View style={{ flex: 1 }}><T w="b" size={15} c={on ? C.paper : c} numberOfLines={1}>{team("nhl", tm).n}</T><T size={13} c={on ? C.paper : C.ink}>{on ? (ot ? "won past regulation" : "won") : pc(home ? g.p : 1 - g.p)}</T></View></Tap>; };
          return <View key={g.i} style={{ marginBottom: 10 }}><Row style={{ justifyContent: "space-between", minHeight: 24 }}><T size={13} c={C.mut}>{fmtDay(g.d)}</T>{v && <Tap label="Switch between regulation and overtime" onPress={() => set(g.i, hw ? (ot ? "HR" : "HO") : ot ? "AR" : "AO")} style={{ minHeight: 32, justifyContent: "center" }}><T size={13} w="b" c={C.red}>{ot ? "Make it regulation" : "Make it overtime"}</T></Tap>}</Row><Row gap={4}>{side(g.A, false)}{side(g.H, true)}</Row></View>; })}
        {more < next.length && <Btn ghost onPress={() => setMore(Math.min(next.length, more + 15))}>More games</Btn>}
      </Section>
    </Page>
  );
}
const EMPTY = new Map<number, Pin>();
/** Same seeds every time, so two scenarios differ only by the games that were locked. */
function useBatches(X: any, pins: Map<number, Pin>, on = true) {
  const [s, set] = useState<{ n: number; out: Record<string, Out> | null }>({ n: 0, out: null });
  useEffect(() => {
    if (!on) return; let dead = false, n = 0; const sum: Record<string, Out> = {};
    const go = () => { if (dead) return; const r: Record<string, Out> = run(X, pins, { n: STEP, seed: 1000 + n }); for (const k in r) { const a = (sum[k] ??= { playoffs: 0, division: 0, cup: 0, pts: 0, p10: 0, p90: 0 }); for (const f in a) a[f as keyof Out] += r[k][f as keyof Out]; }
      n += STEP; const c = n / STEP; if (n % 200 === 0 || n === STEP) set({ n, out: Object.fromEntries(Object.entries(sum).map(([k, a]) => [k, { playoffs: a.playoffs / c, division: a.division / c, cup: a.cup / c, pts: a.pts / c, p10: a.p10 / c, p90: a.p90 / c }])) }); if (n < FULL) setTimeout(go, 4); };
    const id = setTimeout(go, 60); return () => { dead = true; clearTimeout(id); };
  }, [X, pins, on]);
  return s;
}

export function Duel({ route }: SP<"Duel">) {
  const st = useStore(), [sp, setSp] = useState<Sport>(route.params?.sport ?? "nhl"), top = (s: Sport) => Object.keys(core.teams[s]);
  const [a, setA] = useState(route.params?.a ?? st.teams.nhl ?? "TBL"), [b, setB] = useState(route.params?.b ?? "COL"), [side, setSide] = useState<"a" | "b">("b");
  const sw = (s: Sport) => { setSp(s); const l = top(s), x = st.teams[s] ?? l[0]; setA(x); setB(l.find((t) => t !== x)!); };
  const A = core.metrics[sp][a] ?? {}, B = core.metrics[sp][b] ?? {}, L = core.labels[sp], ks = Object.keys(L).filter((k) => A[k] && B[k]), wa = ks.filter((k) => A[k].rank < B[k].rank).length, wb = ks.filter((k) => B[k].rank < A[k].rank).length, ca = team(sp, a).ink, cb = team(sp, b).ink;
  const met = core.games.filter((g) => g.s === sp && g.hs != null && [g.h, g.a].includes(a) && [g.h, g.a].includes(b));
  return (
    <Page title="Team against team" right={<Term k="rank" />}>
      <View style={{ paddingHorizontal: PAD }}><Seg opts={SPORTS.map((s) => [s, SPORT_NAME[s]])} value={sp} onChange={sw} /></View>
      <Row gap={0} style={{ marginTop: 10 }}>{([["a", a, ca, wa], ["b", b, cb, wb]] as const).map(([k, t, c, n]) => <Tap key={k} on={side === k} label={`Change ${team(sp, t).n}`} onPress={() => setSide(k)} style={{ flex: 1, backgroundColor: c, padding: PAD, borderBottomWidth: 5, borderBottomColor: side === k ? C.blue : c, alignItems: k === "b" ? "flex-end" : "flex-start" }}><View style={{ width: 62, height: 62, borderRadius: 31, backgroundColor: C.paper, alignItems: "center", justifyContent: "center" }}><Logo sport={sp} team={t} size={48} /></View><T w="b" size={21} c={C.paper} style={{ marginTop: 6 }}>{team(sp, t).n}</T><T w="b" size={48} lh={56} c={C.paper}>{n}</T><T size={14} c={C.paper}>{n === 1 ? "better rank" : "better ranks"}</T></Tap>)}</Row>
      <View style={{ paddingHorizontal: PAD, paddingTop: 8 }}><T size={14} c={C.mut}>Tap a side, then a team to swap it in.</T><TeamStrip sport={sp} value={side === "a" ? a : b} onPick={(t) => { if (t === (side === "a" ? b : a)) return; side === "a" ? setA(t) : setB(t); }} /></View>
      <Section title="Number by number" sub={`Season, league rank, ${recent(sp)}.`}>
        {ks.map((k) => <View key={k} style={{ borderBottomWidth: 1, borderBottomColor: C.hair, paddingVertical: 8 }}><T center size={14}>{L[k].label}</T><Row style={{ justifyContent: "space-between" }}>{([[A[k], ca, B[k]], [B[k], cb, A[k]]] as const).map(([x, c, y], i) => <View key={i} style={{ alignItems: i ? "flex-end" : "flex-start" }}><T w={x.rank <= y.rank ? "b" : "r"} size={20} c={c}>{fmtMetric(sp, k, x.v)}</T><Row gap={5}><T size={14}>{ord(x.rank)}{x.l10 != null ? `. ${recent(sp) === "last 4" ? "Last 4" : "Last 10"} ${fmtMetric(sp, k, x.l10)}` : ""}</T><Arrow t={x.trend} /></Row></View>)}</Row></View>)}
      </Section>
      {!!met.length && <Section title="This season's meetings">{met.map((g) => <T key={g.id} size={16} style={{ paddingVertical: 6 }}>{fmtDay(g.d)}: {team(sp, g.a).n} {g.as_}, {team(sp, g.h).n} {g.hs}{g.x ? ` (${g.x})` : ""}</T>)}</Section>}
    </Page>
  );
}

export function Leaders() {
  const nav = useNavigation(), P = playersFile(), [who, setWho] = useState<"skaters" | "goalies">("skaters"), cols: string[] = who === "skaters" ? P.sk_cols : P.gk_cols, ks = cols.slice(4).filter((k) => k !== "gp"), [k, setK] = useState("p"), [n, setN] = useState(25), [pos, setPos] = useState("all"), [tm, setTm] = useState<string | undefined>();
  const i = cols.indexOf(k), low = k === "gaa", min = who === "skaters" ? P.sk_min : P.gk_min;
  const rows = useMemo(() => (P[who] as any[][]).filter((r) => r[4] >= min && (!tm || r[2] === tm) && (pos === "all" || who === "goalies" || (pos === "D") === (r[3] === "D"))).sort((a, b) => (low ? a[i] - b[i] : b[i] - a[i]) || a[4] - b[4]), [who, k, pos, tm]);
  const f = (v: number) => (k === "svp" ? v.toFixed(3).replace(/^0/, "") : ["ixg", "gsax", "toi"].includes(k) ? v.toFixed(1) : ["gs", "gaa"].includes(k) ? v.toFixed(2) : String(v)).replace("-", "\u2212");
  return (
    <Page title="Leaders" right={<Term k={k === "gsax" ? "gsax" : k === "gs" ? "gs" : "xg"} />}>
      <View style={{ paddingHorizontal: PAD }}>
        <Seg opts={[["skaters", "Skaters"], ["goalies", "Goalies"]]} value={who} onChange={(v) => { setWho(v); setK(v === "skaters" ? "p" : "gsax"); setN(25); }} />
        <Seg opts={ks.map((x) => [x, P.labels[x]?.replace(/ \(min\)/, "") ?? x])} value={k} onChange={(v) => { setK(v); setN(25); }} />
        {who === "skaters" && <Seg opts={[["all", "Everyone"], ["F", "Forwards"], ["D", "Defense"]]} value={pos} onChange={setPos} />}
        <TeamStrip sport="nhl" value={tm} onPick={(t) => setTm(t === tm ? undefined : t)} />
        {rows.slice(0, n).map((r, j) => <Tap key={r[0]} label={`${j + 1}, ${r[1]}, ${f(r[i])}`} onPress={() => nav.navigate("Player", { id: String(r[0]) })}><Row style={{ minHeight: 52, borderBottomWidth: 1, borderBottomColor: C.hair }}><T right size={15} style={{ width: 28 }}>{j + 1}</T><Logo sport="nhl" team={r[2]} size={28} /><View style={{ flex: 1 }}><T w="b" size={17} c={team("nhl", r[2]).ink}>{r[1]}</T><T size={13} c={C.mut}>{r[3]}, {r[4]} games</T></View><T w="b" size={22}>{f(r[i])}</T></Row></Tap>)}
        {rows.length > n && <Btn ghost style={{ marginTop: 14 }} onPress={() => setN(n + 50)}>{`Show more of ${rows.length}`}</Btn>}
        <T size={13} c={C.mut} style={{ marginTop: 10 }}>At least {min} games.</T>
      </View>
    </Page>
  );
}
