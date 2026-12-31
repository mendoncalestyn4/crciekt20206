// The Story tab's picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): the career in three acts (30E), impact and
// rank in one (30F) and the five greatest matches (30G). Every number comes from the server (server/playerlook.py story()).
import type { CSSProperties } from "react";
import type { StoryLookT } from "../api";
import { dayY, f0, f1, fmtOf, ord, plural } from "../format";
import { useTheme } from "../theme";
import { MatchLink } from "./base";
import { useInks } from "./boards";
import { useWidth } from "./charts";
import { inkOn, under, useFonts } from "./measure";
import { Sym } from "./sym";
import { Disc } from "./teamlook";

const Crown = ({ px }: { px: number }) => <Sym s="crown" px={px} className="crown" />;
const short = (s: string, n: number) => (n > 7 && /^\d{4}$/.test(s) ? `’${s.slice(2)}` : n > 5 ? s.replace(/^20(\d\d)–(\d\d)$/, "$1–$2") : s);
/** 392, or 118% of a usual match when several formats are put together. */
const said = (l: StoryLookT, v: number) => (l.several ? `${f0(v)}%` : f0(v));

// ------------------------------------------------------------------ 30E · the career in three acts
export function ThreeActs({ l }: { l: StoryLookT }) {
  const t = useTheme(), a = l.acts;
  if (!a) return null;
  const most = Math.max(1, ...l.rows.map((r) => r.value)), c: Record<string, string> = { arrival: under(t.blue), top: under(t.led), since: t.dark ? "#8a72c4" : "#6d5a96" };
  return (
    <div data-chart className="acts">{a.acts.map((x, i) => { const n = x.seasons.length; return (
      <div className="act" key={x.act} style={{ ["--c" as string]: c[x.act], ["--c-ink" as string]: inkOn(c[x.act]!), flex: `${n} ${n} ${Math.max(236, 150 + 34 * n)}px` } as CSSProperties}>
        <div className="act-h"><span><small>{["Act one", "Act two", "Act three"][i]}</small><b className="pn">{x.name}</b></span><em>{l.rows[x.seasons[0]!]!.season}{n > 1 ? ` to ${l.rows[x.seasons[n - 1]!]!.season}` : ""}</em></div>
        <div className="act-b">{x.seasons.map((k) => { const r = l.rows[k]!, h = Math.max(14, (r.value / most) * 150); return (
          <div className="act-c" key={r.season} title={`${r.season}: ${said(l, r.value)} ${l.unit} in ${plural(r.matches, "match", "matches")}${r.place ? `, ${ord(r.place)} of ${r.of} ${l.who}` : ""}`}>
            {r.place === 1 && <Crown px={25} />}<span className={`act-p${r.place && r.place <= a.top ? " on" : ""}`}>{r.place ? ord(r.place) : "–"}</span>
            {/* (a column too short to hold its figure has it on top: "16" was cut in half, 30 December) */}
            {h < 30 && <b className="nm act-v">{said(l, r.value)}</b>}<i style={{ height: `${h}px` }}>{h < 30 ? "" : said(l, r.value)}</i><span className="pn act-s">{short(r.season, n)}</span></div>); })}</div>
        <div className="act-f"><span><b className="nm">{said(l, x.value)}</b><small>{l.unit}</small></span>
          {x.act === "top" && n > 2 && <span className="end"><b className="nm">{x.at_top} of {n}</b><small>seasons in {a.top_said} {l.here}</small></span>}</div>
        <div className="act-w">{plural(x.matches, "match", "matches")} · best <MatchLink id={x.best.id} className="lk">{said(l, x.best.value)} v {x.best.opp}</MatchLink></div></div>); })}</div>
  );
}

// ------------------------------------------------------------------ 30F · impact and rank, in one
export function ImpactRank({ l }: { l: StoryLookT }) {
  const [box, W0] = useWidth(), ink = useInks(), n = l.rows.length;
  useFonts();
  const cw = (W0 || 1200) / n, high = 250, most = Math.max(...l.rows.map((r) => Math.max(r.value, r.usual))) * 1.02, y = (v: number) => (v / most) * high, wide = cw >= 84;
  const has = (t: string) => l.rows.some((r) => tone(r.place) === t), second = [...new Set(l.rows.map((r) => r.place).filter((p) => p === 2 || p === 3))].sort();
  const tone = (p: number | null) => (p == null ? "none" : p === 1 ? "p1" : p <= 3 ? "p3" : p <= 10 ? "p10" : "px");
  return (
    <div data-chart style={ink}>
      <div ref={box} className="ir" style={{ gridTemplateColumns: `repeat(${n}, minmax(0, 1fr))` }}>
        {l.rows.map((r) => (<div className="ir-c" key={r.season} title={`${r.season}: ${said(l, r.value)} ${l.unit} (usually ${said(l, r.usual)}), ${r.place ? `${ord(r.place)} of ${r.of} ${l.who}, ` : ""}won ${r.won} of ${r.matches}`}>
          <div className="ir-t" style={{ height: high + 74 }}>
            <u style={{ bottom: y(r.usual) }} />
            {r.place === 1 && <Crown px={30} />}<span className={`ir-d ${tone(r.place)}`}>{r.place ? ord(r.place) : "–"}</span>
            {y(r.value) <= 34 && cw > 38 && <b className="nm ir-v">{said(l, r.value)}</b>}
            <i className={r.value >= r.usual ? "hi" : ""} style={{ height: Math.max(8, y(r.value)), width: Math.min(66, cw - (wide ? 24 : 8)) }}>{y(r.value) > 34 && cw > 38 ? said(l, r.value) : ""}</i></div>
          <span className="pn ir-s">{short(r.season, cw < 60 ? 9 : cw < 92 ? 6 : 1)}</span><small>{wide ? `${r.won} of ${r.matches} won` : `${r.won}/${r.matches}`}</small></div>))}</div>
      {/* (only the colours that are drawn, and the pale one said too: "2nd or 3rd" stood under discs that were 46th and 133rd, 31 December) */}
      <div className="legend" style={{ marginBottom: 12 }}><span><u className="ir-u" />{l.usual_said}{l.several ? " (100%)" : `, ${f0(l.usual)}`}</span>{has("p1") && <span><i className="ir-d p1" />first</span>}{has("p3") && <span><i className="ir-d p3" />{second.map((p) => ord(p!)).join(" or ")}</span>}
        {has("p10") && <span><i className="ir-d p10" />in the top ten of all {l.who}</span>}{has("px") && <span><i className="ir-d px" />below the top ten</span>}</div>
    </div>
  );
}

// ------------------------------------------------------------------ 30G · the five greatest matches
export function FiveGreatest({ l }: { l: StoryLookT }) {
  const ink = useInks();
  return (
    <div data-chart style={{ ...ink, ["--more" as string]: Math.max(2, l.five!.cards.length - 1) }} className="fg">{[l.five!.cards.slice(0, 1), l.five!.cards.slice(1)].map((g, k) => g.length > 0 && <div key={k} className={k ? "fg-r" : "fg-1"}>{g.map((c, j) => { const i = k + j; return (
      <MatchLink key={c.id} id={c.id} className={`fg-c${i ? "" : " first"}`} title={`${c.result} (open the match)`}>
        <span className="fg-h"><b className="pn">{i + 1}</b><Disc team={c.opp} px={i ? 52 : 60} /></span>
        {l.several && c.times != null ? <><b className="nm fg-v">{f1(c.times)}×</b><small>a usual match</small><span className="fg-x">{f0(c.value)} impact</span></>
          : <><b className="nm fg-v">{f0(c.value)}</b><small>impact</small>{c.times != null && <span className="fg-x">{f1(c.times)} usual matches</span>}</>}
        <span className="fg-w"><b className="pn">v {c.opp}</b><b className="nm">{c.did || "–"}</b><small>{l.several ? `${fmtOf(c.section)}, ` : ""}{dayY(c.date)}</small><em className={c.outcome}>{c.outcome === "W" ? "won" : c.outcome === "L" ? "lost" : "nobody won"}</em></span>
      </MatchLink>); })}</div>)}</div>
  );
}
