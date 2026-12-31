import { useNavigation } from "@react-navigation/native";
import React, { useMemo, useState } from "react";
import { View } from "react-native";
import Svg, { Circle, G as SG, Line, Rect } from "react-native-svg";
import { C, PAD, SPORTS, SPORT_NAME, mix } from "../theme";
import { Arrow, Btn, Fit, Logo, Row, Section, Seg, T, Tap } from "../ui/base";
import { Page } from "../ui/page";
import { Lines } from "../ui/charts";
import { GameRow, TeamStrip, isFinal, startOf } from "../ui/bits";
import { core, fmtMetric, gameById, playersFile, recent, record, seasonFile, team, teamFile } from "../lib/data";
import { fmtDay, ord, pc, plural, sg } from "../lib/fmt";
import { getStore, setStore, useStore } from "../lib/store";
import type { SP } from "../nav";

export function TeamScreen({ route }: SP<"Team">) {
  const { sport: s, team: t } = route.params, T0 = team(s, t), ink = T0.ink, nav = useNavigation(), st = useStore(), mine = st.teams[s] === t, F = teamFile(s, t);
  const M = core.metrics[s][t] ?? {}, L = core.labels[s], next = core.games.filter((g) => g.s === s && !isFinal(g) && (g.h === t || g.a === t) && startOf(g) > Date.now()).sort((a, b) => startOf(a) - startOf(b)).slice(0, 5);
  const odds = s === "nhl" ? seasonFile().odds[t] : s === "nfl" ? core.nfl_rows[t]?.odds : null, pr = s === "nba" ? core.nba_table[t] : null;
  const cell = (l: string, v: string) => <View style={{ flex: 1 }} key={l}><T size={14} c={C.paper}>{l}</T><T w="b" size={28} c={C.paper}>{v}</T></View>;
  return (
    <Page title={SPORT_NAME[s]} bar={ink} fg={C.paper} right={<Tap label={mine ? "Unfollow" : "Follow"} on={mine} onPress={() => setStore({ teams: { ...getStore().teams, [s]: mine ? undefined : t } })} style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: 8 }}><T w="b" c={C.paper}>{mine ? "Following" : "Follow"}</T></Tap>}
      top={<View style={{ backgroundColor: ink, paddingHorizontal: PAD, paddingBottom: 20 }}><Row gap={16}><View style={{ width: 92, height: 92, borderRadius: 46, backgroundColor: C.paper, alignItems: "center", justifyContent: "center" }}><Logo sport={s} team={t} size={74} /></View><View style={{ flex: 1 }}><T size={16} c={C.paper}>{T0.p}</T><T w="b" size={34} c={C.paper} numberOfLines={1} adjustsFontSizeToFit>{T0.n}</T><T w="b" size={22} c={C.paper}>{record(s, t)}</T></View></Row>
        <Row style={{ marginTop: 16 }}>{odds ? [cell("Playoffs", pc(odds.playoffs)), cell("Division", pc(odds.division)), s === "nhl" ? cell("Cup", pc((odds as any).cup)) : cell("Super Bowl", pc((odds as any).sb))] : pr ? [cell("Likely wins", `${pr.proj[2]}-${pr.proj[3]}`), cell("Rating", sg(pr.rating)), cell("Last 10", pr.l10)] : null}</Row>
        {s === "nhl" && odds && (odds as any).cup > 0.25 && <T size={13} c={C.paper} style={{ marginTop: 6 }}>A Cup chance this high is above anything we've tested. Read it as rough.</T>}</View>}>
      {s === "nhl" && <View style={{ padding: PAD, paddingBottom: 0 }}><Btn onPress={() => nav.navigate("Machine", { team: t })}>{`Play out the ${T0.n} season`}</Btn></View>}
      {F?.games?.length ? <Games s={s} t={t} games={F.games} ink={ink} /> : null}
      {s === "nhl" && F?.heat && <Heat H={F.heat} ink={ink} name={T0.n} />}
      <Section title="By the numbers" term="rank" sub={`Season, league rank, ${recent(s)}.`}>
        {Object.keys(L).filter((k) => M[k]).map((k) => <Row key={k} style={{ minHeight: 52, borderBottomWidth: 1, borderBottomColor: C.hair }}><T size={15} style={{ flex: 1 }}>{L[k].label}</T><View style={{ alignItems: "flex-end" }}><Row gap={8}><T w="b" size={18}>{fmtMetric(s, k, M[k].v)}</T><T w="b" size={16} c={ink} right style={{ width: 42 }}>{ord(M[k].rank)}</T></Row>{M[k].l10 != null && <Row gap={5}><T size={13} c={C.mut}>{recent(s)} {fmtMetric(s, k, M[k].l10)}</T><Arrow t={M[k].trend} /></Row>}</View></Row>)}
        <Btn ghost style={{ marginTop: 14 }} onPress={() => { const o = next[0]; const b = o ? (o.h === t ? o.a : o.h) : Object.keys(core.teams[s]).find((x) => x !== t)!; nav.navigate("Duel", { sport: s, a: t, b }); }}>Compare with another team</Btn>
      </Section>
      {s === "nhl" && <Roster t={t} ink={ink} />}
      {!!next.length && <Section title="Up next">{next.map((g) => <View key={g.id}><T size={14} c={C.mut} style={{ marginTop: 10 }}>{fmtDay(g.d)}</T><GameRow g={g} /></View>)}</Section>}
    </Page>
  );
}

/** One season on one line; drag along it and the card under it is that night. */
function Games({ s, t, games, ink }: { s: SP<"Team">["route"]["params"]["sport"]; t: string; games: any[]; ink: string }) {
  const nav = useNavigation(), n = games.length, [i, setI] = useState(n - 1), k = Math.min(i, n - 1), g = games[k], f = g.gf ?? g.pf, a = g.ga ?? g.pa;
  const cum = useMemo(() => { let c = 0; return games.map((x, j) => [j, (c += (x.gf ?? x.pf) - (x.ga ?? x.pa))]); }, [games]), v = cum.map((x) => x[1]), G = gameById(String(g.gid)), rec = games.slice(0, k + 1).reduce((r, x) => { const p = x.gf ?? x.pf, q = x.ga ?? x.pa; return [r[0] + +(p > q), r[1] + +(p < q && (s !== "nhl" || x.dec === "REG")), r[2] + +(p === q || (s === "nhl" && p < q && x.dec !== "REG"))]; }, [0, 0, 0]);
  return (
    <Section title="The season so far" sub={`${s === "nhl" ? "Goals" : "Points"} for minus against, added up game by game. Drag to any night.`}>
      <Fit>{(w) => <Lines w={w} series={[{ pts: cum, color: ink }]} lo={Math.min(0, ...v)} hi={Math.max(0, ...v)} ref0={0} n={n - 1} at={k} onAt={(x) => setI(Math.round(x))} label="Season margin" value={`Game ${k + 1}`} />}</Fit>
      <Row style={{ justifyContent: "space-between" }}><T size={14} c={C.mut}>{fmtDay(g.date)}, game {k + 1}</T><T size={14} c={C.mut}>{rec[0]}-{rec[1]}{s === "nhl" || rec[2] ? `-${rec[2]}` : ""}, {sg(v[k], 0)}</T></Row>
      <Row style={{ marginTop: 8 }} gap={12}><Logo sport={s} team={g.opp} size={44} /><View style={{ flex: 1 }}><T w="b" size={20}>{f > a ? "Beat" : f === a ? "Tied" : "Lost to"} the {team(s, g.opp).n}, {Math.max(f, a)}-{Math.min(f, a)}{s === "nhl" && g.dec !== "REG" ? ` (${g.dec})` : ""}</T>
        <T size={15} lh={22}>{g.home ? "At home" : "Away"}. {g.pre != null ? `Given ${pc(g.pre)} before. ` : ""}{g.dtw != null ? `Deserved it ${pc(g.dtw)} of the time. ` : ""}{g.xf != null ? `Expected goals ${g.xf.toFixed(2)} to ${g.xa.toFixed(2)}.` : g.ortg != null ? `Scored ${g.ortg.toFixed(1)} and allowed ${g.drtg.toFixed(1)} per 100 trips.` : g.qb ? `${g.qb} at quarterback.` : ""}</T></View></Row>
      {G?.page && <Btn ghost style={{ marginTop: 10 }} onPress={() => nav.navigate("Game", { sport: s, id: G.id })}>Open this game</Btn>}
    </Section>
  );
}

/** Where a team's expected goals come from, against the league average for each patch of ice. */
function Heat({ H, ink, name }: { H: any; ink: string; name: string }) {
  const [k, setK] = useState<"xf" | "xa">("xf"), [sel, setSel] = useState<[number, number] | null>(null), Z: number[][] = H[k], B: number[][] = H.league, R = Z.length, K = Z[0].length;
  const mx = Math.max(...Z.map((r, i) => Math.max(...r.map((v, j) => Math.abs(v - B[i][j])))));
  const v = sel && Z[sel[0]][sel[1]], b = sel && B[sel[0]][sel[1]];
  return (
    <Section title="Where it happens" term="xg" sub="Expected goals per game from each patch of ice, next to an average team. Net at the top.">
      <Seg opts={[["xf", "Creating"], ["xa", "Allowing"]]} value={k} onChange={(x) => { setK(x); setSel(null); }} />
      <Fit style={{ marginTop: 8 }}>{(w) => { const c = w / K; return <View><Svg width={w} height={c * R}><Rect width={w} height={c * R} rx={w * 0.16} fill={C.ice} stroke={C.ink} strokeWidth={1.5} />{Z.map((r, i) => r.map((x, j) => { const d = (x - B[i][j]) / mx; return Math.abs(d) < 0.06 ? null : <Rect key={i + "." + j} x={j * c + 1} y={i * c + 1} width={c - 2} height={c - 2} rx={3} fill={d > 0 ? ink : C.mut} fillOpacity={0.12 + 0.78 * Math.abs(d)} />; }))}<SG stroke={C.red} strokeWidth={2}><Line x1={0} x2={w} y1={(-H.d0 / H.cell) * c} y2={(-H.d0 / H.cell) * c} /></SG><Circle cx={w / 2} cy={(-H.d0 / H.cell) * c} r={4} fill={C.red} />{sel && <Rect x={sel[1] * c} y={sel[0] * c} width={c} height={c} fill="none" stroke={C.blue} strokeWidth={3} />}</Svg>
        <View style={{ position: "absolute", left: 0, top: 0, width: w, height: c * R }} onStartShouldSetResponder={() => true} onResponderRelease={(e) => { const x = Math.floor(e.nativeEvent.locationX / c), y = Math.floor(e.nativeEvent.locationY / c); if (x >= 0 && x < K && y >= 0 && y < R) setSel([y, x]); }} /></View>; }}</Fit>
      <T size={16} lh={23} style={{ minHeight: 48, marginTop: 8 }}>{sel && v != null && b != null ? `${v.toFixed(3)} expected goals a game from here. An average team: ${b.toFixed(3)}.` : `Color: more than average. Gray: less. ${k === "xa" ? `Here color means trouble for the ${name}.` : ""} Tap a patch.`}</T>
    </Section>
  );
}
function Roster({ t, ink }: { t: string; ink: string }) {
  const nav = useNavigation(), P = playersFile(), rows = (P.skaters as any[][]).filter((r) => r[2] === t).sort((a, b) => b[7] - a[7]), g = (P.goalies as any[][]).filter((r) => r[2] === t).sort((a, b) => b[4] - a[4]), [all, setAll] = useState(false);
  return (
    <Section title="The players" term="gs">
      {(all ? rows : rows.slice(0, 8)).map((r) => <Tap key={r[0]} label={r[1]} onPress={() => nav.navigate("Player", { id: String(r[0]) })}><Row style={{ minHeight: 46, borderBottomWidth: 1, borderBottomColor: C.hair }}><T w="b" size={16} c={ink} style={{ flex: 1 }}>{r[1]}</T><T size={14} c={C.mut}>{r[3]}</T><T size={15} right style={{ width: 104 }}>{plural(r[5], "goal")}</T><T w="b" size={16} right style={{ width: 66 }}>{r[7]} pts</T></Row></Tap>)}
      {g.map((r) => <Tap key={r[0]} label={r[1]} onPress={() => nav.navigate("Player", { id: String(r[0]) })}><Row style={{ minHeight: 46, borderBottomWidth: 1, borderBottomColor: C.hair }}><T w="b" size={16} c={ink} style={{ flex: 1 }}>{r[1]}</T><T size={14} c={C.mut}>G</T><T size={15}>{sg(r[(P.gk_cols as string[]).indexOf("gsax")])} goals saved</T></Row></Tap>)}
      <Tap label="Show all players" onPress={() => setAll(!all)} style={{ minHeight: 48, justifyContent: "center" }}><T w="b" c={C.red}>{all ? "Show fewer" : `All ${rows.length} skaters`}</T></Tap>
    </Section>
  );
}

export function Follow() {
  const st = useStore();
  return <Page title="Pick your teams">{SPORTS.map((s) => { const v = st.teams[s]; return <Section key={s} title={SPORT_NAME[s]} sub={v ? `Following the ${team(s, v).n}` : "Nobody yet"}><TeamStrip sport={s} value={v} onPick={(t) => setStore({ teams: { ...getStore().teams, [s]: v === t ? undefined : t } })} /></Section>; })}</Page>;
}
export function Teams() {
  const nav = useNavigation(), [s, setS] = useState<(typeof SPORTS)[number]>("nhl"), ts = Object.keys(core.teams[s]).sort((a, b) => team(s, a).n.localeCompare(team(s, b).n));
  return (
    <Page title="Teams" right={<Tap label="Pick my teams" onPress={() => nav.navigate("Follow")} style={{ minHeight: 44, justifyContent: "center", paddingHorizontal: 8 }}><T w="b" c={C.red}>My teams</T></Tap>}>
      <View style={{ paddingHorizontal: PAD }}><Seg opts={SPORTS.map((x) => [x, SPORT_NAME[x]])} value={s} onChange={setS} /></View>
      <View style={{ flexDirection: "row", flexWrap: "wrap" }}>{ts.map((t) => <Tap key={s + t} label={team(s, t).n} onPress={() => nav.navigate("Team", { sport: s, team: t })} style={{ width: "33.33%", paddingVertical: 14, alignItems: "center", borderBottomWidth: 1, borderRightWidth: 1, borderColor: C.hair, backgroundColor: mix(team(s, t).ink, 0.05) }}><Logo sport={s} team={t} size={58} /><T w="b" size={15} c={team(s, t).ink} style={{ marginTop: 6 }} numberOfLines={1}>{team(s, t).n}</T><T size={13}>{record(s, t)}</T></Tap>)}</View>
    </Page>
  );
}
