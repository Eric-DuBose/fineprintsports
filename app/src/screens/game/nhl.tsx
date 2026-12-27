import { useNavigation } from "@react-navigation/native";
import React, { useMemo, useRef, useState } from "react";
import { View } from "react-native";
import { C } from "../../theme";
import { Arrow, Btn, Fit, Logo, Row, Section, Seg, Spark, T, Tap } from "../../ui/base";
import { KV } from "../../ui/page";
import { Lines, Rink, type Shot } from "../../ui/charts";
import type { Timeline } from "../../ui/dock";
import type { PanelProps } from "../Game";
import { clock, ord, pc, pc1, plural, sg } from "../../lib/fmt";
import { deserve, replayShots, rng, totals } from "../../lib/replay";
import { cheer, thud } from "../../lib/haptics";
import { core, playersFile } from "../../lib/data";

const KIND: Record<string, string> = { "tip-in": "tip-in", nan: "" };
const kind = (s: Shot) => KIND[s.type] ?? s.type ?? "";

export function nhlTimeline(G: any, ink: Record<string, string>, name: (t: string) => string): Timeline {
  const end: number = G.end_m, h = G.home, so = G.outcome === "SO", won = G.score[h] > G.score[G.away] ? h : G.away;
  const ev = [...G.goals.map((g: any) => ({ m: g.m, s: `${g.scorer} scores${g.tag ? ` (${g.tag})` : ""}, ${g.as_}-${g.hs}` })),
    ...G.pens.filter((p: any) => p.who).map((p: any) => ({ m: p.m, s: p.who === p.team ? `${name(p.team)} penalty: ${p.desc}` : `${p.who} to the box: ${p.desc}` })),
    ...G.shots.filter((s: Shot) => !s.g && s.xg >= 0.15 && s.st !== "EN").map((s: Shot) => ({ m: s.m, s: `${s.who} denied from ${Math.round(s.d)} feet (${pc(s.xg)} chance)` }))].sort((x, y) => x.m - y.m);
  return {
    end, secs: 24, breaks: end > 60 ? [20, 40, 60] : [20, 40], pts: G.wp, stops: G.goals.map((g: any) => g.m),
    marks: G.goals.map((g: any, i: number) => ({ x: g.m, p: g.wp, color: ink[g.team], n: i + 1 })),
    at(t) {
      const gs = G.goals.filter((g: any) => g.m <= t + 1e-6), last = gs[gs.length - 1], done = t >= end - 1e-6;
      let p = G.wp[0][1]; for (const q of G.wp) { if (q[0] <= t + 1e-6) p = q[1]; else break; }
      const e = ev.filter((x) => x.m <= t + 1e-6).pop();
      if (done) return { p: won === h ? 1 : 0, hs: G.score[h], as: G.score[G.away], clock: "Final", say: `The ${name(won)} win${so ? " in a shootout" : end > 60 ? " in overtime" : ""}` };
      return { p, hs: last?.hs ?? 0, as: last?.as_ ?? 0, clock: clock("nhl", t, end), say: e && t - e.m < 6 ? e.s : t < 0.05 ? "Puck drop" : gs.length ? `${gs.length === 1 ? "One goal" : `${gs.length} goals`} so far` : "No score" };
    },
  };
}

export function NhlPanels({ G, g, t, tl, seek, ink, name }: PanelProps) {
  const { h, a } = g, ch = ink[h], ca = ink[a], nav = useNavigation();
  const shots: Shot[] = G.shots, n = shots.filter((s) => s.m <= t + 1e-6).length;
  const now = useMemo(() => shots.slice(0, n), [shots, n]);   // shots come in game order
  const [view, setView] = useState<"both" | "a" | "h">("both"), [sel, setSel] = useState<Shot | null>(null);
  const goalNo = (s: Shot) => { let b = 0, d = 9; G.goals.forEach((q: any, i: number) => { const x = Math.abs(q.m - s.m); if (q.team === s.team && x < d) { d = x; b = i + 1; } }); return b; };
  const xgs = (tm: string, list = now) => list.filter((s) => s.team === tm && s.st !== "EN").reduce((q, s) => q + s.xg, 0);
  const race = useMemo(() => [a, h].map((tm) => { let c = 0; const pts = [[0, 0]]; shots.forEach((s) => { if (s.team === tm && s.st !== "EN") { c += s.xg; pts.push([s.m, c]); } }); pts.push([tl.end, c]); return { pts, color: ink[tm] }; }), [G]);
  const top = Math.max(1, ...race.map((r) => r.pts[r.pts.length - 1][1]));
  const s = sel && sel.m <= t + 1e-6 ? sel : null;
  return (
    <>
      <Section title="On the ice" term="xg" sub={`Shading is expected goals, a number is a goal, a ring is a big chance kept out. Showing ${plural(n, "shot")}${n < shots.length ? " so far" : ""}.`}>
        <Seg opts={[["both", "Both ends"], ["a", name(a)], ["h", name(h)]]} value={view} onChange={(v) => { setView(v); setSel(null); }} />
        <Fit style={{ marginTop: 8 }}>{(w) => <Rink w={w} shots={now} home={h} ch={ch} ca={ca} view={view} sel={s} onSel={setSel} goalNo={goalNo} />}</Fit>
        {view === "both" && <Row style={{ justifyContent: "space-between", marginTop: 6 }}><T size={14} w="s" c={ca}>{name(a)} shoot left</T><T size={14} w="s" c={ch}>{name(h)} shoot right</T></Row>}
        <View style={{ minHeight: 64, justifyContent: "center", marginTop: 4 }}>
          {s ? <Tap label="Jump to this shot" onPress={() => seek(s.m)}><T size={17} lh={25}><T w="b" size={17} c={ink[s.team]}>{s.who}</T>, {clock("nhl", s.m, 99)}. {kind(s) ? `A ${kind(s)} shot from` : "From"} {Math.round(s.d)} feet that goes in {pc1(s.xg)} of the time. {s.g ? "It went in." : "It stayed out."}</T></Tap>
            : <T size={15} c={C.mut}>Tap any shot to see who took it and how often it goes in.</T>}
        </View>
      </Section>
      <Section title="Expected goals as they piled up" term="xg">
        <Row style={{ justifyContent: "space-between" }}><T w="b" size={24} c={ca}>{name(a)} {xgs(a).toFixed(2)}</T><T w="b" size={24} c={ch}>{name(h)} {xgs(h).toFixed(2)}</T></Row>
        <Fit>{(w) => <Lines w={w} series={race} lo={0} hi={top} n={tl.end} at={t} onAt={seek} steps label="Expected goals through the game" value={`${name(a)} ${xgs(a).toFixed(2)}, ${name(h)} ${xgs(h).toFixed(2)}`} />}</Fit>
        {G.xg && [a, h].some((k) => Math.abs(G.xg[k] - xgs(k, shots)) >= 0.02) && <T size={13} c={C.mut}>We posted {G.xg[a].toFixed(2)} to {G.xg[h].toFixed(2)} that day, from an earlier version of the shot model.</T>}
      </Section>
      <Replay G={G} a={a} h={h} ca={ca} ch={ch} name={name} posted={G.dtw_home} />
      <Chances G={G} a={a} h={h} ca={ca} ch={ch} />
      <Section title="Three stars" term="gs">
        {G.stars.slice(0, 3).map((x: any, i: number) => {
          const id = [...playersFile().skaters ?? [], ...playersFile().goalies ?? []].find((q: any) => q[1] === x.name)?.[0];
          return <Tap key={i} label={`${x.name}, star ${i + 1}`} onPress={() => id && nav.navigate("Player", { id: String(id) })}><Row style={{ minHeight: 62, borderBottomWidth: 1, borderBottomColor: C.hair, paddingVertical: 8 }} gap={12}><T w="b" size={30} c={ink[x.team]} style={{ width: 26 }}>{i + 1}</T><View style={{ flex: 1 }}><T w="b" size={18} c={ink[x.team]}>{x.name}</T><T size={14}>{x.note.replace("GSAE", "goals saved").replace("individual xG", "expected goals")}</T></View><T w="b" size={20}>{Number(x.gs).toFixed(2)}</T></Row></Tap>;
        })}
      </Section>
      <Section title="In goal" term="gsax">
        {[a, h].flatMap((tm) => (G.goalies[tm] ?? []).map((q: any) => (
          <View key={tm + q.pid} style={{ paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: C.hair }}>
            <Row style={{ justifyContent: "space-between" }}><Row><Logo sport="nhl" team={tm} /><T w="b" size={19} c={ink[tm]}>{q.name}</T></Row><T w="b" size={22}>{sg(q.gsax)}</T></Row>
            <T size={15} lh={22} style={{ marginTop: 4 }}>{q.saves} saves on {q.sa} shots worth {q.xga.toFixed(2)} expected goals.{q.own ? ` His ${ord(q.own[0])} best of ${q.own[1]} starts this season.` : ""}</T>
            {q.season?.rank != null && <Row gap={6}><T size={14}>As a starter {sg(q.season.gsax)}, {ord(q.season.rank)} of {G.n_ranked}. Last 10 starts {sg(q.season.l10)}</T><Arrow t={q.season.l10 / 10 > q.season.gsax / q.season.starts + 0.03 ? "up" : q.season.l10 / 10 < q.season.gsax / q.season.starts - 0.03 ? "down" : "flat"} /></Row>}
          </View>)))}
      </Section>
    </>
  );
}

/** The exact Deserve to win replay, on the phone: every shot in the game goes in, or doesn't, at its own chance. */
function Replay({ G, a, h, ca, ch, name, posted }: { G: any; a: string; h: string; ca: string; ch: string; name: (t: string) => string; posted: number }) {
  const list = useMemo(() => (G.shots as Shot[]).filter((s) => s.st !== "EN").map((s) => ({ ...s, home: s.team === h })), [G]);
  const exact = useMemo(() => deserve(list.filter((s) => s.home).map((s) => s.xg), list.filter((s) => !s.home).map((s) => s.xg), G.grid.ot_home), [list]);
  const r = useRef(rng(Date.now() & 0xffffffff));
  const [st, setSt] = useState<{ n: number; hw: number; run: number[][]; last: ReturnType<typeof replayShots> | null; note: string }>({ n: 0, hw: 0, run: [], last: null, note: "" });
  const go = (k: number, until?: string) => {
    let { n, hw } = st, last = st.last, tries = 0; const run = [...st.run];
    for (let i = 0; i < k; i++) { last = replayShots(list, G.grid.ot_home, r.current); n++; tries++; if (last.homeWon) hw++; run.push([n, hw / n]); if (until && (last.homeWon ? h : a) === until) break; }
    k === 1 ? thud() : cheer();
    setSt({ n, hw, run: run.length > 600 ? run.filter((_, i) => i % 2 === 0 || i > run.length - 60) : run, last, note: until ? `It took ${plural(tries, "replay")} for the ${name(until)} to win.` : "" });
  };
  const fav = posted >= 0.5 ? h : a, lost = G.score[h] > G.score[a] ? a : h, fp = Math.max(posted, 1 - posted), target = fav === h ? exact : 1 - exact;
  const scored = st.last ? list.filter((_, i) => st.last!.went[i]) : [];
  return (
    <Section title="Play it again" term="dtw" sub="Same shots, new bounces. Each one goes in at its own expected-goal chance.">
      <T size={18} lh={26}>The <T w="b" size={18} c={fav === h ? ch : ca}>{name(fav)}</T> win this game {pc(fp)} of the time.</T>
      <Row style={{ marginTop: 12 }}><Btn onPress={() => go(1)} style={{ flex: 1.2 }}>Replay it once</Btn><Btn ghost onPress={() => go(1000)} style={{ flex: 1 }}>1,000 times</Btn></Row>
      <Btn ghost onPress={() => go(5000, lost)} style={{ marginTop: 8 }}>{`Keep going until the ${name(lost)} win`}</Btn>
      {st.last && (
        <View style={{ marginTop: 16 }} accessibilityLiveRegion="polite">
          <Row style={{ justifyContent: "space-between" }}>
            <T w="b" size={34} c={ca}>{name(a)} {st.last.a + (st.last.past && !st.last.homeWon ? 1 : 0)}</T><T w="b" size={34} c={ch}>{st.last.h + (st.last.past && st.last.homeWon ? 1 : 0)} {name(h)}</T>
          </Row>
          <T size={15} lh={22} style={{ marginTop: 4 }}>{st.last.past ? "Level after the shots, settled past regulation. " : ""}{scored.length ? "Goals this time: " + scored.slice(0, 8).map((s) => `${s.who.split(" ").slice(1).join(" ") || s.who} (${pc(s.xg)})`).join(", ") + "." : "Nothing went in."}</T>
          <T w="b" size={17} style={{ marginTop: 10 }}>{st.note} {name(fav)} {(fav === h ? st.hw : st.n - st.hw).toLocaleString("en-US")} of {st.n.toLocaleString("en-US")}, {pc1((fav === h ? st.hw : st.n - st.hw) / st.n)}</T>
          {st.n > 1 && <Fit>{(w) => <Lines w={w} h={96} series={[{ pts: st.run.map(([x, p]) => [Math.log(x), fav === h ? p : 1 - p]), color: fav === h ? ch : ca }]} lo={0} hi={1} ref0={target} n={Math.log(st.n)} at={0} label="Running share of replays won" />}</Fit>}
          <T size={13} c={C.mut}>Dashed line: where a long run settles, {pc1(target)}.{Math.abs(target - fp) >= 0.01 ? ` The ${pc(fp)} above is the number we posted, from that day's version of the shot model.` : ""}</T>
        </View>
      )}
      <Grid G={G} a={a} h={h} ca={ca} ch={ch} name={name} />
    </Section>
  );
}

function Grid({ G, a, h, ca, ch, name }: { G: any; a: string; h: string; ca: string; ch: string; name: (t: string) => string }) {
  const N = 7, sh: Shot[] = G.shots;
  const f = useMemo(() => { const t = (tm: string) => { const x = totals(sh.filter((s) => s.team === tm && s.st !== "EN").map((s) => s.xg)); return [...x.slice(0, N - 1), x.slice(N - 1).reduce((q, v) => q + v, 0)]; }; return { a: t(a), h: t(h) }; }, [G]);
  let fa = G.score[a], fh = G.score[h]; if (G.outcome === "SO") fa = fh = Math.min(fa, fh);
  const real: [number, number] = [Math.min(N - 1, fa), Math.min(N - 1, fh)];
  const [q, setQ] = useState<[number, number]>(real), mx = Math.max(...f.a.flatMap((x) => f.h.map((y) => x * y)));
  const lab = (i: number) => (i === N - 1 ? `${i}+` : String(i));
  return (
    <View style={{ marginTop: 22 }}>
      <T w="b" size={18}>Every score it could have been</T>
      <T size={15} lh={22} style={{ minHeight: 44 }}><T w="b" c={ca}>{name(a)} {lab(q[0])}</T>, <T w="b" c={ch}>{name(h)} {lab(q[1])}</T> after the shots: {pc1(f.a[q[0]] * f.h[q[1]])} of replays.{q[0] === real[0] && q[1] === real[1] ? " That is the real one." : ""}</T>
      <T size={13} w="s" c={ch} center>{name(h)} goals</T>
      <Row gap={0}><View style={{ width: 26 }} />{f.h.map((_, c) => <T key={c} style={{ flex: 1 }} center size={14} w="b" c={ch}>{lab(c)}</T>)}</Row>
      {f.a.map((x, r) => (
        <Row key={r} gap={0}><T style={{ width: 26 }} size={14} w="b" c={ca}>{lab(r)}</T>
          {f.h.map((y, c) => { const v = x * y, on = q[0] === r && q[1] === c, rl = real[0] === r && real[1] === c, col = r > c ? ca : c > r ? ch : C.ink;
            return <Tap key={c} on={on} label={`${name(a)} ${lab(r)}, ${name(h)} ${lab(c)}, ${pc1(v)}`} onPress={() => setQ([r, c])} style={{ flex: 1, height: 44, alignItems: "center", justifyContent: "center", borderWidth: rl || on ? 2 : 0.5, borderColor: on ? C.blue : rl ? C.ink : C.hair, backgroundColor: v >= mx * 0.85 ? C.panel : undefined }}><T size={14} w={v > mx * 0.5 ? "b" : "r"} c={v >= 0.005 ? col : C.mut}>{v >= 0.005 ? pc(v) : "·"}</T></Tap>; })}
        </Row>))}
      <T size={13} c={C.mut} style={{ marginTop: 6 }}>{name(a)} goals run down the side. The dark box is the real score{G.outcome === "SO" ? " before the shootout" : ""}.</T>
    </View>
  );
}

const ROWS: [string, string, (v: number) => string][] = [["xg", "Expected goals", (v) => v.toFixed(2)], ["xg5", "Expected goals, 5-on-5", (v) => v.toFixed(2)], ["hq", "High-quality chances", (v) => v.toFixed(0)], ["slot", "Shots from the inner slot", (v) => v.toFixed(0)], ["oz", "Time in the attacking zone", (v) => pc(v)], ["lead", "Time in the lead", (v) => `${Math.round(v / 60)} min`], ["ppxg", "Power play expected goals", (v) => v.toFixed(2)], ["fo", "Faceoffs won", (v) => pc(v)]];
function Chances({ G, a, h, ca, ch }: { G: any; a: string; h: string; ca: string; ch: string }) {
  const [open, setOpen] = useState<string | null>(null), T0 = G.chances.teams;
  const share = (x: any) => (x.pct == null ? "" : x.pct < 0.01 ? "" : `better than ${Math.floor(x.pct * 100 + 1e-9)}% of games`);
  return (
    <Section title="The chances" term="rank" sub="Tap a row to see that number across each team's season.">
      {ROWS.filter(([k]) => T0[a]?.[k] && T0[h]?.[k]).map(([k, l, f]) => (
        <View key={k}>
          <KV l={l} a={f(T0[a][k].v)} b={f(T0[h][k].v)} ca={ca} cb={ch} sa={share(T0[a][k])} sb={share(T0[h][k])} open={open === k} onPress={() => setOpen(open === k ? null : k)} />
          {open === k && <View style={{ backgroundColor: C.panel, padding: 12, marginBottom: 8 }}>{[a, h].map((tm) => { const x = T0[tm][k]; return (
            <Row key={tm} style={{ minHeight: 48, justifyContent: "space-between" }}><Logo sport="nhl" team={tm} /><View style={{ flex: 1 }}><T size={15}>Season {f(x.mean)}, {ord(x.rank)}</T><Row gap={5}><T size={14}>Last 10 {f(x.l10)}</T><Arrow t={x.trend} /></Row></View><Spark vals={x.series} w={130} h={40} color={tm === a ? ca : ch} /></Row>); })}</View>}
        </View>))}
    </Section>
  );
}
