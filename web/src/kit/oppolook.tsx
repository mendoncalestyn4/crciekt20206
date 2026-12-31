// How a side's batters get out and where its runs come from (the owner's picks of 30 December, design/chart-ideas/README.md): how to get them out (65A), batter by batter (65B) and a ring for each
// part of the order (66K) on the opponent preview; stop these three (66H) and in sixes, fours or running (66I) in its match plan; the ring man by man (66L) in Insights, A side up close. Every number
// and word comes from the server (server/oppolook.py).
import type { AimsT, MadeHowT, PartRingsT, RunRingT, StopThreeT, WaysOutUsT } from "../api";
import { f0, plural, sgn, thou } from "../format";
import { Logo, PName } from "./base";
import { useWidth } from "./charts";
import { WayPic, wayOf } from "./howout";
import { nameRoom, nameWide, numWide, wide } from "./measure";
import { ts } from "./look";
import { T } from "../shell/names";

const ORDER = ["caught", "bowled", "lbw", "run out", "stumped"], rank = (w: string) => (ORDER.includes(w) ? ORDER.indexOf(w) : 9);
const PART: Record<string, string> = { top: "#ffcf5a", middle: "#ff9a55", tail: "#e6ecfb" };
/** An arc from `a` to `z` (shares of the whole turn, from the top) at radius r round 0,0. */
const arc = (r: number, a: number, z: number) => {
  const at = (t: number) => `${(r * Math.sin(2 * Math.PI * t)).toFixed(3)} ${(-r * Math.cos(2 * Math.PI * t)).toFixed(3)}`, b = Math.min(z, a + 0.9999);
  return `M ${at(a)} A ${r} ${r} 0 ${b - a > 0.5 ? 1 : 0} 1 ${at(b)}`;
};

// ------------------------------------------------------------------ 65A · how to get them out
export function OutWays({ d }: { d: WaysOutUsT }) {
  const top = Math.max(1, ...d.rows.map((r) => Math.max(r.share, r.usual)));
  return (
    <div data-chart className="ou">{d.rows.map((r) => <div key={r.way} className="ou-r" style={{ ["--c" as string]: wayOf(r.way).c }} title={`${plural(r.n, "wicket")} of ${d.n}: ${r.share}%, usually ${r.usual}%`}>
      <WayPic way={r.way} px={46} /><b className="pn">{wayOf(r.way).name}</b>
      <div className="ou-b"><i style={{ width: `${(94 * r.share) / top}%` }} /><u style={{ left: `${(94 * r.usual) / top}%` }} /></div>
      <b className="nm">{`${r.share}%`}</b><b className={`ou-d ${r.state === "same" || !r.diff ? "" : r.diff > 0 ? "up_" : "dn_"}`}>{r.diff ? sgn(r.diff, 0) : "as usual"}</b></div>)}</div>
  );
}

// ------------------------------------------------------------------ 65B · batter by batter
const AIM: Record<string, [string, string]> = { straight: ["straight", "bowled and lbw more often than the usual batter"], air: ["in the air", "caught more often than the usual batter"], either: ["either", "no way of getting out much more often than others"], "": ["too few to say", "out fewer than 4 times here"] };
export function OutMen({ d }: { d: AimsT }) {
  const [box, W0] = useWidth(), W = W0 || 640, high = Math.max(1, ...d.rows.flatMap((r) => Object.values(r.ways))), figure = Math.ceil(numWide(String(high), ts(16))) + 6;
  // (one picture and one figure for each way, in lines: under the name too where a career's hundreds of them don't fit beside it. "216" ran into the next picture, 31 December)
  const ways = ORDER.filter((w) => d.rows.some((r) => r.ways[w])).length, wide1 = Math.max(0, ...d.rows.map((r) => nameWide(r.player, ts(16)))), low = W < 520 || (high > 9 && (W - 192 - Math.min(wide1, W * 0.36)) / Math.max(1, ways) < 26 + figure), small = low;
  const name = nameRoom(d.rows.map((r) => r.player), ts(16), W * 0.36), room = W - 24 - 26 - (low ? 20 : name + 30) - 112;      // (narrow: the pictures under the name)
  // (a picture for every time out while they fit side by side; more than that, one for each way with how often: the same for all of them, so they stay in lines)
  const most = Math.max(1, ...d.rows.map((r) => r.outs)), step = Math.min(30, Math.floor(room / most)), each = step >= 22, there = ORDER.filter((w) => d.rows.some((r) => r.ways[w])), pic = Math.max(20, Math.min(34, Math.floor(room / Math.max(1, there.length)) - figure - 2));
  return (
    <div ref={box} data-chart className={`om${small ? " two_" : ""}`} style={{ ["--cols" as string]: small ? "26px minmax(0, 1fr) 112px" : `26px ${name}px minmax(0, 1fr) 112px` }}>{d.rows.map((r) => <div key={r.player} className="om-r"><b className="nm">{r.place}</b><PName p={r.player} px={16} />
      {each ? <div className="om-p" title={said(r.ways)}>{Object.keys(r.ways).sort((a, b) => rank(a) - rank(b)).flatMap((w) => Array.from({ length: r.ways[w]! }, (_, i) => <span key={w + i} style={{ width: step }}><WayPic way={w} px={Math.min(38, step)} /></span>))}</div>
        : <div className="om-p om-c" title={said(r.ways)} style={{ gridTemplateColumns: `repeat(${there.length}, minmax(0, 1fr))` }}>{there.map((w) => <span key={w} className={r.ways[w] ? "" : "no_"}><WayPic way={w} px={pic} /><b className="nm" style={{ minWidth: figure }}>{r.ways[w] ?? 0}</b></span>)}</div>}
      <span className={`om-a ${r.aim || "few"}_`} title={AIM[r.aim]![1]}>{AIM[r.aim]![0]}</span></div>)}</div>
  );
}
const said = (w: Record<string, number>) => Object.keys(w).sort((a, b) => rank(a) - rank(b)).map((k) => `${k} ${w[k] === 1 ? "once" : w[k] === 2 ? "twice" : `${w[k]} times`}`).join(", ") || "not out yet here";

// ------------------------------------------------------------------ 66K · a ring for each part of the order
export function PartRings({ d }: { d: PartRingsT }) {
  return (
    <div data-chart className="ptr">{d.rows.map((r) => <div key={r.part} className="ptr-c"><div className="ptr-t"><b className="pn">{r.name}</b><small>{r.places}</small></div>
      <svg viewBox="-64 -64 128 128" role="img" aria-label={`${r.share}%, usually ${r.usual}%`}><circle r="46" fill="none" stroke="#33457a" strokeWidth="15" />{r.share > 0 && <path d={arc(46, 0, r.share / 100)} fill="none" stroke={PART[r.part]} strokeWidth="15" />}
        {r.usual > 0 && <path d={arc(60, 0, r.usual / 100)} fill="none" stroke="#fff" strokeWidth="3.4" strokeLinecap="round" />}<text y="9" textAnchor="middle" className="nm">{`${r.share}%`}</text></svg>
      <div className="ptr-n"><b>{plural(r.runs, "run")}</b><small className={r.state === "same" ? "" : r.state === "more" ? "dn_" : "up_"}>{r.diff ? `${Math.abs(r.diff)} ${r.diff > 0 ? "more" : "fewer"} in 100 than usual` : "as many as usual"}</small></div>
      <div className="ptr-w">{r.who.map((x) => <div key={x.player}><PName p={x.player} px={13} /><b className="nm">{f0(x.runs)}</b></div>)}</div></div>)}</div>
  );
}

// ------------------------------------------------------------------ 66L · the ring, man by man
const EACH = 5;
export function RunRing({ d }: { d: RunRingT }) {
  const parts = d.groups.map((g) => ({ ...g, rows: d.rows.filter((r) => r.part === g.part) }));
  const [box, W0] = useWidth(), W = W0 || 640, many = Math.max(1, Math.min(parts.length, Math.floor((W + 16) / 184))), room = (W - 16 * (many - 1)) / many - 28 - 10 - 46, names = d.rows.map((r) => r.player);
  const px = [15, 14, 13, 12].find((p) => nameRoom(names, ts(p), 999) <= room) ?? 12;      // (one size for all of them: the longest name fits)
  let at = 0;
  const cut = parts.flatMap((g) => g.rows.map((r, i) => { const a = at; at += r.runs / d.runs; return { ...r, a, z: at, c: PART[g.part]!, op: Math.max(0.42, 1 - i * 0.13) }; }));
  return (
    <div data-chart className="rgm"><svg viewBox="-104 -104 208 208" role="img" aria-label={`${f0(d.runs)} runs`}>{cut.map((s) => <path key={s.player} d={arc(76, s.a + Math.min(0.0016, (s.z - s.a) / 4), s.z - Math.min(0.0016, (s.z - s.a) / 4))} fill="none" stroke={s.c} strokeOpacity={s.op} strokeWidth="50">
      <title>{`${s.player}: ${plural(s.runs, "run")}, ${s.share}%`}</title></path>)}
      {cut.filter((s) => s.z - s.a >= 0.06).map((s) => { const m = Math.PI * (s.a + s.z); return <text key={s.player} x={76 * Math.sin(m)} y={-76 * Math.cos(m) + 4} textAnchor="middle" className="rgm-p" fill={s.op > 0.62 ? "#0c1430" : "#fff"}>{`${s.share}%`}</text>; })}
      <text y="4" textAnchor="middle" className="nm">{f0(d.runs)}</text><text y="19" textAnchor="middle" className="rgm-s">{d.runs === 1 ? "run" : "runs"}</text></svg>
      <div ref={box} className="rgm-l">{parts.map((g) => { const more = g.rows.slice(EACH - (g.rows.length > EACH ? 1 : 0)), shown = g.rows.slice(0, g.rows.length - more.length); return <div key={g.part}><div className="rgm-h" style={{ background: PART[g.part] }}><b className="pn">{g.name}</b><b className="nm">{`${g.share}%`}</b></div>
        {shown.map((r) => <div key={r.player} className="rgm-r"><PName p={r.player} px={px} /><b className="nm">{f0(r.runs)}</b></div>)}
        {more.length > 0 && <div className="rgm-r more_" title={more.map((r) => `${r.player} ${r.runs}`).join(", ")}><span>{`${more.length} more`}</span><b className="nm">{f0(more.reduce((a, r) => a + r.runs, 0))}</b></div>}</div>; })}</div></div>
  );
}

// ------------------------------------------------------------------ 66H · stop these three
export function StopThree({ d, me }: { d: StopThreeT; me: string }) {
  return (
    <div data-chart className="st3">{d.rows.map((r) => <div key={r.player} className="st3-r"><div className="st3-k"><span aria-hidden>🎯</span><small>{`no. ${r.place}`}</small></div>
      <div className="st3-m"><PName p={r.player} px={20} /><span>{`${plural(r.each, "run")} an innings${r.rate == null ? "" : `, ${r.rate} off 100 balls`}`}</span>
        <b>{r.how}</b>{r.by.map((x) => <span key={x.player} className="st3-b">{me && <Logo team={me} size={28} />}<PName p={x.player} px={14} /><small>{`has got them ${x.n === 1 ? "once" : x.n === 2 ? "twice" : `${x.n} times`}`}</small></span>)}</div>
      <div className="st3-n"><b className="nm">{`${r.share}%`}</b><small>of the side's runs</small></div></div>)}
      <div className="st3-r rest_"><div className="st3-m"><b className="pn">{`the other ${d.others.length}`}</b><small><T>{d.others.join(", ")}</T></small></div><div className="st3-n"><b className="nm">{d.each == null ? "–" : d.each}</b><small>an innings each</small></div></div></div>
  );
}

// ------------------------------------------------------------------ 66I · in sixes, fours or running?
const MADE: Record<string, string> = { sixes: "#ff8d6b", fours: "#ffcf5a", run: "#86adff", extras: "#a9b7da" };
export function MadeHow({ d, opp }: { d: MadeHowT; opp: string }) {
  const [box, W0] = useWidth(), W = W0 || 640, name = nameRoom(d.who.map((r) => r.player), ts(15), W * 0.34), most = Math.max(1, ...d.who.map((r) => 6 * r.sixes + 4 * r.fours)), bar = Math.max(60, W - 24 - name - 52 - 24);
  const bars: [string, "share" | "usual", number][] = [[opp, "share", 25], ["the usual side", "usual", 18]];
  const fits = (r: MadeHowT["rows"][number]) => (r.share / 100) * W - 14 > Math.max(wide(`${r.share}%`, 25, 700, "Space Grotesk"), wide(r.how, 14.5, 700)), out = d.rows.filter((r) => !fits(r) && (r.share > 0 || r.usual > 0));
  return (
    <div ref={box} data-chart className="mh">{bars.map(([t, k, px]) => { const all = d.rows.reduce((a, r) => a + r[k], 0) || 1; return <div key={k} className={k === "usual" ? "us_" : ""}><div className="mh-t"><b>{t}</b>{k === "share" && out.length > 0 && <small>{out.map((r) => <span key={r.how}><i style={{ background: MADE[r.how] }} />{`${r.how} ${r.share}%, usually ${r.usual}%`}</span>)}</small>}</div>
      <div className="mh-b">{d.rows.map((r) => { const w = (r[k] / all) * W, n = `${r[k]}%`; return r[k] > 0 ? <div key={r.how} style={{ flexGrow: r[k], background: MADE[r.how] }} title={`${r.how}: ${n}`}>{w - 14 > wide(n, px, 700, "Space Grotesk") && <b className="nm" style={{ fontSize: px }}>{n}</b>}{k === "share" && fits(r) && <small>{r.how}</small>}</div> : null; })}</div></div>; })}
      {d.who.length > 0 && <><div className="mh-t"><b>who hits them</b><small className="mh-e">of their runs in boundaries</small></div>
        <div className="mh-w" style={{ ["--cols" as string]: `${name}px minmax(0, 1fr) 52px` }}>{d.who.map((r) => <div key={r.player}><PName p={r.player} px={15} /><div className="mh-l" title={`${plural(r.sixes, "six", "sixes")}, ${plural(r.fours, "four")}`}>
          {([[r.sixes, 6, "sixes"], [r.fours, 4, "fours"]] as const).map(([n, x, c]) => { const w = (n * x * bar) / most; return n ? <i key={c} style={{ width: w, background: MADE[c] }}>{w > numWide(thou(n), ts(15)) + 8 ? thou(n) : ""}</i> : null; })}</div><b className="nm">{`${r.share}%`}</b></div>)}</div></>}</div>
  );
}
