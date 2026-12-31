import { useNavigation } from "@react-navigation/native";
import React, { useMemo, useState } from "react";
import { View } from "react-native";
import { C, PAD } from "../theme";
import { Arrow, Btn, Fit, Logo, Row, Section, Seg, T, Tap } from "../ui/base";
import { Page } from "../ui/page";
import { Lines } from "../ui/charts";
import { gameById, playersFile, team } from "../lib/data";
import { fmtDay, ord, plural, sg } from "../lib/fmt";
import type { SP } from "../nav";

const f = (k: string, v: number) => (k === "svp" ? v.toFixed(3).replace(/^0/, "") : ["gp", "g", "a", "p", "sog", "pm", "blk", "hits", "pim", "sa"].includes(k) ? v.toFixed(0) : k === "gs" || k === "gaa" || k === "pts60" ? v.toFixed(2) : v.toFixed(1)).replace("-", "\u2212");
export function PlayerScreen({ route }: SP<"Player">) {
  const P = playersFile(), p = P.logs[route.params.id], nav = useNavigation();
  if (!p) return <Page title="Player"><T style={{ padding: PAD }}>No games on file for this player.</T></Page>;
  const goalie = p.pos === "G", cols: string[] = goalie ? P.gk_log : P.sk_log, ink = team("nhl", p.t).ink;
  return (
    <Page title="NHL" bar={ink} fg={C.paper} top={<Tap label={team("nhl", p.t).n} onPress={() => nav.navigate("Team", { sport: "nhl", team: p.t })} style={{ backgroundColor: ink, paddingHorizontal: PAD, paddingBottom: 20 }}><Row gap={14}><View style={{ width: 72, height: 72, borderRadius: 36, backgroundColor: C.paper, alignItems: "center", justifyContent: "center" }}><Logo sport="nhl" team={p.t} size={56} /></View><View style={{ flex: 1 }}><T w="b" size={30} c={C.paper}>{p.n}</T><T size={16} c={C.paper}>{team("nhl", p.t).n}, {{ C: "center", L: "left wing", R: "right wing", D: "defense", G: "goalie" }[p.pos as string] ?? p.pos}</T></View></Row></Tap>}>
      <Season key={route.params.id} p={p} cols={cols} goalie={goalie} ink={ink} />
      <Btn style={{ marginHorizontal: PAD, marginTop: 24 }} fill={ink} onPress={() => nav.navigate("Card", { id: route.params.id })}>Open his rating card</Btn>
      <Section title="By the numbers" term="rank" sub="Season, rank in the league, last 10 games.">
        {Object.keys(p.s).map((k) => { const x = p.s[k]; return x?.v == null ? null : <Row key={k} style={{ minHeight: 52, borderBottomWidth: 1, borderBottomColor: C.hair }}><T size={15} style={{ flex: 1 }}>{P.labels[k] ?? k}</T><View style={{ alignItems: "flex-end" }}><Row gap={8}><T w="b" size={18}>{f(k, x.v)}</T><T w="b" c={ink} right style={{ width: 52 }}>{x.rank ? ord(x.rank) : ""}</T></Row>{x.l10 != null && k !== "gp" && <Row gap={5}><T size={13} c={C.mut}>last 10 {f(k, x.l10)}</T><Arrow t={x.trend} /></Row>}</View></Row>; })}
      </Section>
    </Page>
  );
}

function Season({ p, cols, goalie, ink }: { p: any; cols: string[]; goalie: boolean; ink: string }) {
  const nav = useNavigation(), log: any[][] = p.log, n = log.length, c = (r: any[], k: string) => r[cols.indexOf(k)] as number;
  const [mode, setMode] = useState<string>(goalie ? "gsax" : "p"), [i, setI] = useState(n - 1), k = Math.min(i, n - 1), r = log[k];
  const get = (x: any[]) => (mode === "p" ? c(x, "g") + c(x, "a1") + c(x, "a2") : c(x, mode));
  const run = useMemo(() => { let s = 0, e = 0; const a: number[][] = [], b: number[][] = []; log.forEach((x, j) => { a.push([j, (s += get(x))]); if (mode === "g") b.push([j, (e += c(x, "ixg"))]); }); return { a, b }; }, [p, mode]);
  const ys = [...run.a, ...run.b].map((x) => x[1]), g = gameById(String(r[0])), pts = goalie ? 0 : c(r, "g") + c(r, "a1") + c(r, "a2");
  return (
    <Section title="The season, night by night" sub={mode === "g" ? "Solid: goals. Dashed: expected goals. Drag to any night." : "Added up game by game. Drag to any night."}>
      <Seg opts={goalie ? [["gsax", "Goals saved"], ["gs", "Game Score"]] : [["p", "Points"], ["g", "Goals"], ["sog", "Shots"], ["gs", "Game Score"]]} value={mode} onChange={setMode} />
      <Fit>{(w) => <Lines w={w} series={[{ pts: run.a, color: ink }, ...(run.b.length ? [{ pts: run.b, color: C.ink, dash: true, w: 1.6 }] : [])]} lo={Math.min(0, ...ys)} hi={Math.max(1, ...ys)} n={Math.max(1, n - 1)} at={k} onAt={(x) => setI(Math.round(x))} label="Season running total" value={`Game ${k + 1}`} />}</Fit>
      <Row style={{ justifyContent: "space-between" }}><T size={15} c={C.mut}>{fmtDay(String(c(r, "date")))}, game {k + 1}</T><T w="b" size={18} c={ink}>{(mode === "gs" || mode === "gsax" ? sg(run.a[k][1]) : run.a[k][1].toFixed(0))} so far</T></Row>
      <Row gap={12} style={{ marginTop: 8 }}><Logo sport="nhl" team={String(c(r, "opp"))} size={42} /><View style={{ flex: 1 }}><T w="b" size={18}>{c(r, "home") ? "Home to" : "At"} the {team("nhl", String(c(r, "opp"))).n}</T><T size={15} lh={22}>{goalie ? `${c(r, "sv")} saves on ${c(r, "sa")} shots, ${sg(c(r, "gsax"))} against expected.` : `${pts ? `${plural(c(r, "g"), "goal")}, ${plural(pts - c(r, "g"), "assist")}` : "No points"}, ${plural(c(r, "sog"), "shot")} on goal, ${c(r, "ixg").toFixed(2)} expected goals.`} Game Score {f("gs", c(r, "gs"))}.</T></View></Row>
      {g?.page && <Btn ghost style={{ marginTop: 10 }} onPress={() => nav.navigate("Game", { sport: "nhl", id: g.id })}>Open this game</Btn>}
    </Section>
  );
}
