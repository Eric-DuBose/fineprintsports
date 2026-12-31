import React, { useMemo, useRef, useState } from "react";
import { View } from "react-native";
import { C, PAD } from "../../theme";
import { Arrow, Btn, Fit, Logo, Row, Section, Seg, Spark, T, Tap } from "../../ui/base";
import { Table } from "../../ui/page";
import { Field, Lines, type Play } from "../../ui/charts";
import type { Timeline } from "../../ui/dock";
import type { PanelProps } from "../Game";
import { ord, pc, pc1, plural, sg } from "../../lib/fmt";
import { drawFrom, rng } from "../../lib/replay";
import { cheer, thud } from "../../lib/haptics";

const idx = (plays: Play[], t: number) => { let i = 0; for (let k = 0; k < plays.length; k++) { if (plays[k].t <= t + 1e-6) i = k; else break; } return i; };
const Q = (q: number) => (q > 4 ? "OT" : `Q${q}`);

export function nflTimeline(G: any, ink: Record<string, string>, name: (t: string) => string): Timeline {
  const raw: Play[] = G.plays, h = G.home, won = G.score[h] > G.score[G.away] ? h : G.away;
  // several plays can share a second (a touchdown and its kick); spread them so each one can be reached
  for (let i = 1; i < raw.length; i++) if (raw[i].t <= raw[i - 1].t) raw[i].t = raw[i - 1].t + 1;
  const end = raw[raw.length - 1].t + 20;
  // `wp` is the chance before the snap and `wpa` what the play did to it; kicks after a touchdown carry neither
  const after: number[] = []; raw.forEach((p, i) => after.push(p.wp == null ? after[i - 1] ?? 0.5 : Math.max(0, Math.min(1, p.wp + (p.wpa ?? 0)))));
  const stops = G.scores.map((s: any) => raw[s.i]?.t).filter((x: number) => x != null);
  return {
    end, secs: 40, pts: [[0, raw[0].wp ?? 0.5], ...raw.map((p, i) => [p.t, after[i]]), [end, won === h ? 1 : 0]], breaks: [900, 1800, 2700, ...(end > 3650 ? [3600] : [])], stops,
    marks: G.scores.map((s: any) => ({ x: raw[s.i].t, p: after[s.i], color: ink[s.team] })),
    at(t) {
      if (t >= end - 1e-6) return { p: won === h ? 1 : 0, hs: G.score[h], as: G.score[G.away], clock: "Final", say: `The ${name(won)} win by ${Math.abs(G.score[h] - G.score[G.away])}` };
      const i = idx(raw, t), p = raw[i];
      return { p: after[i], hs: p.hs, as: p.as_, clock: `${Q(p.q)} ${p.clock}`, say: p.tt };
    },
  };
}

export function NflPanels({ G, g, t, tl, seek, ink, name }: PanelProps) {
  const { h, a } = g, plays: Play[] = G.plays, i = idx(plays, t), p = plays[i], dr = p.dr;
  const drive = useMemo(() => plays.filter((x) => x.dr === dr), [dr, plays]), D = G.drives.find((d: any) => d.d === dr);
  const jump = (k: number) => seek(plays[Math.max(0, Math.min(plays.length - 1, k))].t);
  const big = plays.findIndex((x, k) => k > i && Math.abs(x.wpa ?? 0) >= 0.08);
  const spot = p.yl == null ? "" : p.yl === 50 ? "midfield" : p.yl > 50 ? `their own ${100 - p.yl}` : `the ${p.pos === h ? name(a) : name(h)} ${p.yl}`;
  const dw = p.wpa ?? 0, helped = dw >= 0 ? h : a;
  return (
    <>
      <Section title="On the field" term="epa" sub={D ? `${name(D.team)} drive: ${D.res.toLowerCase()} after ${plural(D.n, "play")}, ${D.yds} yards` : undefined} bleed>
        <Fit>{(w) => <Field w={w} plays={drive} cur={drive.indexOf(p)} away={a} home={h} ca={ink[a]} ch={ink[h]} nm={name} onPick={(k) => seek(drive[k].t)} />}</Fit>
        <View style={{ paddingHorizontal: PAD }}>
          <View style={{ minHeight: 98, paddingTop: 12 }} accessibilityLiveRegion="polite">
            <T w="b" size={21} c={p.pos ? ink[p.pos] : C.ink}>{p.tt}</T>
            <T size={15} lh={22}>{p.dn ? `${ord(p.dn)} and ${p.tg || "goal"} at ${spot}. ` : ""}{p.epa != null ? `Worth ${sg(p.epa)} points to the ${name(p.pos ?? h)}. ` : ""}{Math.abs(dw) >= 0.005 ? `The ${name(helped)} gained ${plural(Math.max(1, Math.round(Math.abs(dw) * 100)), "point")} of win chance.` : "It barely moved the win chance."}</T>
          </View>
          <Row><Btn ghost style={{ flex: 1 }} onPress={() => jump(i - 1)}>Back a play</Btn><Btn style={{ flex: 1 }} onPress={() => jump(i + 1)}>Next play</Btn></Row>
          <Btn ghost style={{ marginTop: 8 }} disabled={big < 0} onPress={() => jump(big)}>Skip to the next big swing</Btn>
        </View>
      </Section>
      <Drives G={G} cur={dr} ink={ink} name={name} seek={(d) => { const x = plays.find((q) => q.dr === d); if (x) seek(x.t); }} />
      <Redeal G={G} a={a} h={h} ink={ink} name={name} />
      <Match G={G} a={a} h={h} ink={ink} />
      <Players G={G} a={a} h={h} ink={ink} name={name} />
      <Section title="How rare was it">
        {G.rare.map((r: any) => <View key={r.label} style={{ paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: C.hair }}><Row style={{ justifyContent: "space-between" }}><T w="b" size={18}>{r.label.charAt(0) + r.label.slice(1).toLowerCase()}</T><T w="b" size={18} c={r.hot ? C.red : C.ink}>{r.big}</T></Row><T size={15} lh={22}>{r.text}</T></View>)}
        {/spread|line/i.test(JSON.stringify(G.rare)) && <T size={13} c={C.mut} style={{ marginTop: 8 }}>Gamble responsibly. 21+.</T>}
      </Section>
    </>
  );
}

function Drives({ G, cur, ink, name, seek }: { G: any; cur: number; ink: Record<string, string>; name: (t: string) => string; seek: (d: number) => void }) {
  const [all, setAll] = useState(false), list = all ? G.drives : G.drives.filter((d: any) => d.score || d.d === cur);
  return (
    <Section title="Drive by drive" sub={all ? "Every drive. Tap one to put it on the field." : `Scoring drives, ${name(G.away)} first in each score. Tap one to put it on the field.`}>
      {list.map((d: any) => <Tap key={d.d} on={d.d === cur} label={`Drive ${d.d}, ${name(d.team)}, ${d.res}`} onPress={() => seek(d.d)}><Row style={{ minHeight: 48, borderBottomWidth: 1, borderBottomColor: C.hair, backgroundColor: d.d === cur ? C.panel : undefined, paddingHorizontal: 6 }}><T size={14} style={{ width: 66 }}>{Q(d.q)} {d.clock}</T><Logo sport="nfl" team={d.team} size={24} /><View style={{ flex: 1 }}><T w="b" size={16} c={ink[d.team]}>{d.res}</T><T size={13} c={C.mut}>{plural(d.n, "play")}, {d.yds} yards</T></View>{d.score && <T w="b" size={18}>{d.score[0]}-{d.score[1]}</T>}</Row></Tap>)}
      <Tap label={all ? "Scoring drives only" : "Every drive"} onPress={() => setAll(!all)} style={{ minHeight: 48, justifyContent: "center" }}><T w="b" c={C.red}>{all ? "Scoring drives only" : `All ${G.drives.length} drives`}</T></Tap>
    </Section>
  );
}

/** Deals from the house replay's own 20,000 results, so a long run lands on the published number. */
function Redeal({ G, a, h, ink, name }: { G: any; a: string; h: string; ink: Record<string, string>; name: (t: string) => string }) {
  const D = G.dtw, r = useRef(rng(Date.now() & 0xffffffff)), homePct = G.win === h ? G.DW : 1 - G.DW, fav = homePct >= 0.5 ? h : a, fp = Math.max(homePct, 1 - homePct);
  // D.marg: [home margin, share of replays]
  const [st, setSt] = useState({ n: 0, fw: 0, last: null as number | null, run: [] as number[][] });
  const usable = D.marg?.length > 0, sum = useMemo(() => (usable ? D.marg.reduce((s: number, x: any) => s + (x[0] > 0 ? x[1] : x[0] === 0 ? x[1] / 2 : 0), 0) / D.marg.reduce((s: number, x: any) => s + x[1], 0) : null), [G]);
  const signed = sum != null && Math.abs(sum - homePct) < 0.02;   // only offer the replay when the margins agree with the headline
  const go = (k: number) => { let { n, fw, last } = st; const run = [...st.run]; for (let i = 0; i < k; i++) { let m = drawFrom<number>(D.marg, r.current); if (m === 0) m = r.current() < 0.5 ? 1 : -1; last = m; n++; if ((m > 0 ? h : a) === fav) fw++; run.push([n, fw / n]); } k === 1 ? thud() : cheer(); setSt({ n, fw, last, run: run.length > 600 ? run.filter((_, i) => i % 2 === 0) : run }); };
  const [cell, setCell] = useState<[number, number] | null>(null), c = cell && D.grid[cell[0]].cells[cell[1]];
  return (
    <Section title="Play it again" term="dtw" sub="Every play dealt again, with fumble bounces and field goals evened out.">
      <T size={18} lh={26}>The <T w="b" size={18} c={ink[fav]}>{name(fav)}</T> win this game {pc(fp)} of the time.</T>
      {signed && <Row style={{ marginTop: 12 }}><Btn style={{ flex: 1.2 }} onPress={() => go(1)}>Deal it once</Btn><Btn ghost style={{ flex: 1 }} onPress={() => go(1000)}>1,000 times</Btn></Row>}
      {st.last != null && <View style={{ marginTop: 14 }} accessibilityLiveRegion="polite"><T w="b" size={30} c={ink[st.last > 0 ? h : a]}>{name(st.last > 0 ? h : a)} by {Math.abs(st.last)}</T><T w="b" size={17} style={{ marginTop: 6 }}>{name(fav)} {st.fw.toLocaleString("en-US")} of {st.n.toLocaleString("en-US")}, {pc1(st.fw / st.n)}</T>{st.n > 1 && <Fit>{(w) => <Lines w={w} h={96} series={[{ pts: st.run.map(([x, p]) => [Math.log(x), p]), color: ink[fav] }]} lo={0} hi={1} ref0={fp} n={Math.log(st.n)} at={0} label="Running share of replays won" />}</Fit>}</View>}
      <T w="b" size={18} style={{ marginTop: 20 }}>Where the replays landed</T>
      <T size={15} lh={22} style={{ minHeight: 44 }}>{c ? c.top.length ? `${c.p}% of replays. Most often ${c.top.slice(0, 3).map((x: number[]) => `${name(a)} ${x[1]}, ${name(h)} ${x[0]}`).join("; ")}.` : "Almost never." : "Total points across, margin down. Tap a box for its likeliest scores."}</T>
      <Row gap={0}><View style={{ width: 92 }} />{D.cols.map((x: string) => <T key={x} style={{ flex: 1 }} size={13} w="s" center>{x}</T>)}</Row>
      {D.grid.map((row: any, i: number) => <Row key={i} gap={0}><T size={13} w="b" c={ink[row.team] ?? C.ink} style={{ width: 92 }}>{row.lab.replace(" by ", "\nby ")}</T>{row.cells.map((x: any, j: number) => { const v = Number(x.p), on = cell?.[0] === i && cell?.[1] === j, real = D.box?.[0] === i && D.box?.[1] === j; return <Tap key={j} on={on} label={`${row.lab}, ${D.cols[j]} points, ${x.p} percent`} onPress={() => setCell([i, j])} style={{ flex: 1, height: 44, alignItems: "center", justifyContent: "center", borderWidth: on || real ? 2 : 0.5, borderColor: on ? C.blue : real ? C.ink : C.hair, backgroundColor: D.shade?.[0] === i && D.shade?.[1] === j ? C.panel : undefined }}><T size={14} w={v >= 10 ? "b" : "r"} c={v >= 0.5 ? ink[row.team] ?? C.ink : C.mut}>{v >= 0.5 ? Math.round(v) + "%" : "·"}</T></Tap>; })}</Row>)}
      <T size={13} c={C.mut} style={{ marginTop: 6 }}>Dark box: the real final. Shaded: the likeliest result.</T>
    </Section>
  );
}

function Match({ G, a, h, ink }: { G: any; a: string; h: string; ink: Record<string, string> }) {
  const [open, setOpen] = useState<string | null>(null), nm: Record<string, string> = { QB: "Quarterback", RB: "Running back", WR1: "Top receiver", WR2: "Second receiver", TE: "Tight end", DEF: "Defense", ST: "Special teams" };
  return (
    <Section title="The matchups" term="epa" sub="Points each side's player or unit was worth. Tap for the season.">
      {G.match.map((m: any) => (
        <View key={m.pos} style={{ borderBottomWidth: 1, borderBottomColor: C.hair }}>
          <Tap label={`${nm[m.pos] ?? m.pos}`} onPress={() => setOpen(open === m.pos ? null : m.pos)}>
            <Row gap={6} style={{ minHeight: 58, paddingVertical: 8 }}>
              <View style={{ flex: 1 }}><T w="b" size={18} c={ink[a]}>{m[a].epa}</T><T size={14} numberOfLines={1}>{m[a].name}</T></View><T size={14} center style={{ flex: 0.8 }}>{nm[m.pos] ?? m.pos}</T><View style={{ flex: 1 }}><T w="b" size={18} c={ink[h]} right>{m[h].epa}</T><T size={14} right numberOfLines={1}>{m[h].name}</T></View>
            </Row></Tap>
          {open === m.pos && <View style={{ backgroundColor: C.panel, padding: 12, marginBottom: 8 }}>{[a, h].map((t) => { const x = m[t], s = x.sea; return <View key={t} style={{ paddingVertical: 6 }}><Row style={{ justifyContent: "space-between" }}><Row><Logo sport="nfl" team={t} size={24} /><T w="b" c={ink[t]}>{x.name}</T></Row>{s?.last && <Spark vals={s.last} w={110} h={32} color={ink[t]} />}</Row>{!!x.line && <T size={14}>{x.line}</T>}{s?.epa != null && <Row gap={5}><T size={14}>Season {sg(s.epa, 2)} a play, {ord(s.epa_rk)} of {s.of}. Last 4 {sg(s.epa_l4 ?? 0, 2)}</T><Arrow t={s.epa_tr} /></Row>}</View>; })}</View>}
        </View>))}
    </Section>
  );
}

function Players({ G, a, h, ink, name }: { G: any; a: string; h: string; ink: Record<string, string>; name: (t: string) => string }) {
  const [tm, setTm] = useState<string>("all"), rows = useMemo(() => G.players.filter((p: any) => tm === "all" || p.team === tm), [tm, G]);
  return (
    <Section title="Who swung it" term="wpa">
      <Seg opts={[["all", "Everyone"], [a, name(a)], [h, name(h)]]} value={tm} onChange={setTm} />
      <Table<any> rows={rows} id={(r) => r.team + r.name + r.pos} sort="wpa" limit={8} cols={[
        { k: "name", label: "Player", left: true, get: (r) => r.name, show: (r) => <View><T w="b" size={16} c={ink[r.team]}>{r.name}</T><T size={13} c={C.mut}>{r.pos}{r.line ? `, ${r.line}` : ""}</T></View> },
        { k: "epa", label: "Points", w: 62, get: (r) => r.epa, show: (r) => <T right size={16}>{sg(r.epa)}</T> },
        { k: "wpa", label: "Win chance", w: 78, get: (r) => r.wpa, show: (r) => <T right w="b" size={16}>{sg(r.wpa * 100, 0)}%</T> }]} />
    </Section>
  );
}
