import { useNavigation } from "@react-navigation/native";
import React, { useMemo, useState } from "react";
import { View } from "react-native";
import { C, PAD, SPORTS, SPORT_NAME, type Sport } from "../theme";
import { Btn, Fit, Logo, Row, Section, Seg, T, Tap, Term } from "../ui/base";
import { Page } from "../ui/page";
import { Slider, isFinal, startOf } from "../ui/bits";
import { WinChart } from "../ui/charts";
import { core, gameById, gameFile, inkOf, record, team, type Game } from "../lib/data";
import { etClock, etTime, fmtDay, pair, pc, plural } from "../lib/fmt";
import { brier, rng } from "../lib/replay";
import { cheer, thud } from "../lib/haptics";
import { getStore, playedToday, setStore, useStore, type Pick } from "../lib/store";

const save = (g: Game, p: number) => { setStore({ picks: { ...getStore().picks, [g.id]: { sport: g.s, id: g.id, date: g.d, home: g.h, away: g.a, p, model: g.pre!, at: new Date().toISOString() } } }); playedToday(); };

/** Slide to a win chance. The model's number stays hidden until the reader locks one in (except on the preview page, where it is already on top). */
export function PickBox({ g }: { g: Game }) {
  const st = useStore(), had = st.picks[g.id], [p, setP] = useState(had?.p ?? 0.5), open = startOf(g) > Date.now(), fav = p >= 0.5 ? g.h : g.a, moved = !had || Math.abs(had.p - p) > 0.004;
  if (g.pre == null) return <T>No model number for this one yet.</T>;
  if (!open && !had) return <T>This one has started, so picks are closed.</T>;
  return (
    <View>
      <T size={18} lh={25}><T w="b" size={18} c={inkOf(g, fav)}>{team(g.s, fav).n}</T> {Math.abs(p - 0.5) < 0.005 ? "or either side, 50%" : `win ${pc(Math.max(p, 1 - p))} of the time`}</T>
      {open ? <Slider v={1 - p} onV={(v) => setP(Math.min(0.99, Math.max(0.01, 1 - v)))} left={inkOf(g, g.a)} right={inkOf(g, g.h)} label={`Your chance for the ${team(g.s, g.a).n}`} /> : null}
      <Row style={{ justifyContent: "space-between" }}><T size={14} w="s" c={inkOf(g, g.a)}>{team(g.s, g.a).n} {pair(p)[0]}</T><T size={14} w="s" c={inkOf(g, g.h)}>{pc(p)} {team(g.s, g.h).n}</T></Row>
      {open && <Btn style={{ marginTop: 10 }} disabled={!moved} onPress={() => { save(g, p); cheer(); }}>{had ? (moved ? "Change my pick" : "Locked in") : "Lock it in"}</Btn>}
      {had && <T size={15} lh={22} style={{ marginTop: 8 }}>You have the {team(g.s, had.p >= 0.5 ? g.h : g.a).n} at {pc(Math.max(had.p, 1 - had.p))}. The model has the {team(g.s, g.pre >= 0.5 ? g.h : g.a).n} at {pc(Math.max(g.pre, 1 - g.pre))}.</T>}
    </View>
  );
}

export function Picks() {
  const nav = useNavigation(), st = useStore(), [sp, setSp] = useState<Sport>("nfl"), [open, setOpen] = useState<string | null>(null);
  const up = useMemo(() => core.games.filter((g) => g.pre != null && !isFinal(g) && startOf(g) > Date.now()).sort((a, b) => startOf(a) - startOf(b)), []);
  const list = up.filter((g) => g.s === sp).slice(0, 14), done = Object.values(st.picks).map((p) => [p, gameById(p.id)] as [Pick, Game | undefined]).filter((x): x is [Pick, Game] => !!x[1] && isFinal(x[1]) && x[1].hs !== x[1].as_);
  const calls = Object.values(st.calls), me = [...done.map(([p, g]) => brier(p.p, g.hs! > g.as_!)), ...calls.map((c) => brier(c[0], c[2]))], md = [...done.map(([p, g]) => brier(p.model, g.hs! > g.as_!)), ...calls.map((c) => brier(c[1], c[2]))], avg = (x: number[]) => x.reduce((s, v) => s + v, 0) / x.length;
  return (
    <Page title="Picks">
      <View style={{ backgroundColor: C.ink, padding: PAD }}>
        <T w="b" size={26} c={C.paper}>You against the model</T>
        {me.length ? <><Row gap={26} style={{ marginTop: 10 }}>{[["You", avg(me)], ["Model", avg(md)]].map(([l, v]) => <View key={l as string}><T c={C.paper} size={15}>{l}</T><T w="b" size={44} lh={52} c={C.paper}>{(v as number).toFixed(3)}</T></View>)}</Row><T c={C.paper} size={15} lh={22}>Average miss over {plural(me.length, "game")}. Lower wins. {me.length < 50 ? "Fifty games in, this starts to mean something." : ""}</T></> : <T c={C.paper} size={16} lh={24} style={{ marginTop: 8 }}>Slide to how sure you are. Being sure and right pays, being sure and wrong costs.</T>}
        <Btn fill={C.paper} ghost style={{ marginTop: 14 }} onPress={() => nav.navigate("Blind")}>Call old games blind</Btn>
      </View>
      <View style={{ paddingHorizontal: PAD, paddingTop: 8 }}>
        <Row style={{ justifyContent: "space-between" }}><Seg opts={SPORTS.map((s) => [s, SPORT_NAME[s]])} value={sp} onChange={setSp} /><Term k="brier">Scoring</Term></Row>
        {list.map((g) => { const p = st.picks[g.id], on = open === g.id; return (
          <View key={g.id} style={{ borderBottomWidth: 1, borderBottomColor: C.hair, paddingVertical: 10 }}>
            <Tap label={`Pick ${team(g.s, g.a).n} at ${team(g.s, g.h).n}`} on={on} onPress={() => setOpen(on ? null : g.id)}><Row><Logo sport={g.s} team={g.a} size={30} /><Logo sport={g.s} team={g.h} size={30} /><View style={{ flex: 1 }}><T w="b" size={17}><T w="b" size={17} c={inkOf(g, g.a)}>{team(g.s, g.a).n}</T> at <T w="b" size={17} c={inkOf(g, g.h)}>{team(g.s, g.h).n}</T></T><T size={13} c={C.mut}>{fmtDay(g.d)}{g.t || g.et ? `, ${g.t ? etTime(g.t) : etClock(g.et)}` : ""}</T></View><T w="b" size={15} c={p ? inkOf(g, p.p >= 0.5 ? g.h : g.a) : C.red}>{p ? pc(Math.max(p.p, 1 - p.p)) : on ? "" : "Pick"}</T></Row></Tap>
            {on && <View style={{ paddingTop: 10 }}><PickBox g={g} /></View>}
          </View>); })}
        {!list.length && <T size={16} lh={24} style={{ paddingVertical: 18 }}>{sp === "nba" ? "This version has no model numbers for upcoming NBA games. The older ones are in the blind game above." : "No games to pick right now."}</T>}
      </View>
      {!!done.length && <Section title="How they went">{done.map(([p, g]) => { const hw = g.hs! > g.as_!, a = brier(p.p, hw), b = brier(p.model, hw); return <Row key={p.id} style={{ minHeight: 48, borderBottomWidth: 1, borderBottomColor: C.hair, justifyContent: "space-between" }}><T size={15}>{team(g.s, g.a).n} {g.as_}, {team(g.s, g.h).n} {g.hs}</T><T w="b" c={a <= b ? C.up : C.down}>{a <= b ? "You were closer" : "Model was closer"}</T></Row>; })}</Section>}
      <T size={13} c={C.mut} style={{ padding: PAD }}>Your picks stay on this phone.</T>
    </Page>
  );
}

/** A finished game with the result hidden: call it, then see it. */
export function Blind() {
  const st = useStore(), [sp, setSp] = useState<Sport>("nhl"), r = useMemo(() => rng(Date.now() & 0xffffffff), []);
  const pool = useMemo(() => core.games.filter((g) => g.s === sp && isFinal(g) && g.pre != null && g.hs !== g.as_ && !getStore().calls[g.id]), [sp]);
  const deal = (from: Game[]) => from[Math.floor(r() * from.length)], [g, setG] = useState<Game | undefined>(() => deal(pool)), [p, setP] = useState(0.5), [shown, setShown] = useState(false), nav = useNavigation();
  const sw = (s: Sport) => { setSp(s); setG(deal(core.games.filter((x) => x.s === s && isFinal(x) && x.pre != null && x.hs !== x.as_ && !st.calls[x.id]))); setP(0.5); setShown(false); };
  const next = () => { setG(deal(pool.filter((x) => !st.calls[x.id]))); setP(0.5); setShown(false); };
  if (!g) return <Page title="Blind calls"><T style={{ padding: PAD }}>You've called every game on file.</T></Page>;
  const hw = g.hs! > g.as_!, mine = brier(p, hw), them = brier(g.pre!, hw), G = g.page ? gameFile(g.s, g.id) : null, calls = Object.values(st.calls), won = calls.filter((c) => brier(c[0], c[2]) < brier(c[1], c[2])).length;
  return (
    <Page title="Blind calls">
      <View style={{ paddingHorizontal: PAD }}>
        <Seg opts={SPORTS.map((s) => [s, SPORT_NAME[s]])} value={sp} onChange={sw} />
        <T size={16} style={{ marginTop: 14 }}>{fmtDay(g.d, { weekday: "long", month: "long", day: "numeric" })}{g.wk ? `, Week ${g.wk}` : ""}</T>
      </View>
      <View style={{ flexDirection: "row", marginTop: 10 }}>{[g.a, g.h].map((t, i) => <View key={t} style={{ flex: 1, backgroundColor: inkOf(g, t), padding: PAD, alignItems: i ? "flex-end" : "flex-start" }}><View style={{ width: 62, height: 62, borderRadius: 31, backgroundColor: C.paper, alignItems: "center", justifyContent: "center" }}><Logo sport={g.s} team={t} size={48} /></View><T w="b" size={22} c={C.paper} style={{ marginTop: 8 }}>{team(g.s, t).n}</T><T c={C.paper} size={14}>{record(g.s, t)} today</T><T w="b" size={56} lh={66} c={C.paper}>{shown ? (i ? g.hs : g.as_) : "?"}</T></View>)}</View>
      <View style={{ padding: PAD }}>
        <T w="b" size={20}>{Math.abs(p - 0.5) < 0.005 ? "Too close to call" : `${team(g.s, p > 0.5 ? g.h : g.a).n}, ${pc(Math.max(p, 1 - p))}`}</T>
        {!shown ? <><Slider v={1 - p} onV={(v) => setP(Math.min(0.99, Math.max(0.01, 1 - v)))} left={inkOf(g, g.a)} right={inkOf(g, g.h)} label={`Your chance for the ${team(g.s, g.a).n}`} /><Btn style={{ marginTop: 8 }} onPress={() => { setStore({ calls: { ...getStore().calls, [g.id]: [p, g.pre!, hw] } }); playedToday(); setShown(true); mine < them ? cheer() : thud(); }}>Show me</Btn></> : (
          <View accessibilityLiveRegion="polite">
            <T size={17} lh={26} style={{ marginTop: 6 }}>The model said {team(g.s, g.pre! >= 0.5 ? g.h : g.a).n}, {pc(Math.max(g.pre!, 1 - g.pre!))}. You missed by {mine.toFixed(2)}, the model by {them.toFixed(2)}.</T>
            <T w="b" size={20} c={mine < them ? C.up : C.down} style={{ marginTop: 4 }}>{mine < them ? "You beat it." : mine === them ? "Dead even." : "The model takes this one."}</T>
            {!!g.wp?.length && <Fit style={{ marginTop: 12 }}>{(w) => <WinChart w={w} h={110} t={g.wp!.length - 1} p={g.wp![g.wp!.length - 1]} onSeek={() => {}} pts={g.wp!.map((v, i) => [i, v])} end={g.wp!.length - 1} breaks={[]} ch={inkOf(g, g.h)} ca={inkOf(g, g.a)} marks={[]} />}</Fit>}
            <Row style={{ marginTop: 14 }}><Btn style={{ flex: 1 }} onPress={next}>Another game</Btn>{G && <Btn ghost style={{ flex: 1 }} onPress={() => nav.navigate("Game", { sport: g.s, id: g.id })}>Open this game</Btn>}</Row>
          </View>)}
        {!!calls.length && <T size={15} c={C.mut} style={{ marginTop: 18 }}>You've been closer on {won} of {calls.length}.</T>}
      </View>
    </Page>
  );
}
