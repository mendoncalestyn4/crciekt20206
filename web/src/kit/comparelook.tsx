// Compare players, the picked charts (the owner's picks of 23 December, design/chart-ideas/README.md): the fight card (31A), the start, the
// peak and now (32F) and whose is it? (32H). Every number comes from the server (server/comparelook.py); this only draws it.
import type { CSSProperties } from "react";
import type { ComparePage } from "../api";
import { plural } from "../format";
import { useTheme } from "../theme";
import { PName } from "./base";
import { pickColours } from "./insights";
import { inkOn, under } from "./measure";
import { Disc } from "./teamlook";

type Fight = NonNullable<ComparePage["fight"]>;
/** Each player's colour, deep enough for the words on it, and as words on the page. */
function useSides(n: number, yours?: boolean[]) {
  const t = useTheme();
  return pickColours(t, yours).slice(0, n).map((c) => ({ ["--c"]: under(c), ["--c-ink"]: inkOn(under(c)), ["--c-t"]: t.dark ? c : under(c) }) as CSSProperties);
}

// ------------------------------------------------------------------ 31A · the fight card
export function FightCard({ f, order, yours }: { f: Fight; order: string[]; yours?: boolean[] }) {
  const c = useSides(order.length, yours), two = order.length === 2;
  const Val = ({ r, i, end }: { r: Fight["rows"][number]; i: number; end?: boolean }) => (<span className={`fc-v${end ? " end" : ""}`} style={c[i]}><b className={`nm${r.won[i] ? " on" : ""}`}>{r.values[i]}</b>{r.small[i] && <small>{r.small[i]}</small>}</span>);
  return (
    <div data-chart className={two ? "fc fc2" : "fc"} style={{ ["--n" as string]: order.length }}>
      {two ? <div className="fc-h" style={{ ...c[0], ["--d" as string]: c[1]!["--c" as keyof CSSProperties], ["--d-ink" as string]: c[1]!["--c-ink" as keyof CSSProperties] } as CSSProperties}>
        <span className="fc-p"><PName p={order[0]!} px={44} /><small>{f.teams[0]} · {plural(f.innings[0]!, "innings", "innings")}</small></span><b className="nm">{f.score[0]}</b><b className="nm fc-b">{f.score[1]}</b><span className="fc-p end"><PName p={order[1]!} px={44} /><small>{f.teams[1]} · {plural(f.innings[1]!, "innings", "innings")}</small></span></div>
        : <div className="fc-m"><span />{order.map((p, i) => <span key={p} className="fc-c" style={c[i]}><Disc team={f.teams[i]!} px={38} /><span><PName p={p} px={25} /><small>{plural(f.innings[i]!, "innings", "innings")}</small></span><b className="nm">{f.score[i]}</b></span>)}</div>}
      {f.rows.map((r) => (<div className="fc-r" key={r.id} title={r.what}>
        {two && <Val r={r} i={0} end />}<span className="fc-n"><span className="pn">{r.label}</span>{(r.usual || r.low) && <small>{[r.usual, r.low ? "fewer is better" : ""].filter(Boolean).join(" · ")}</small>}</span>
        {two ? <Val r={r} i={1} /> : order.map((p, i) => <Val key={p} r={r} i={i} />)}</div>))}
    </div>
  );
}

// ------------------------------------------------------------------ 32F · the start, the peak and now
export function ThreeRounds({ r, yours }: { r: NonNullable<ComparePage["rounds"]>; yours?: boolean[] }) {
  const c = useSides(r.players.length, yours), n = r.players.length;
  if (n !== 2) return (<div data-chart className="fc" style={{ ["--n" as string]: n }}>
    <div className="fc-m"><span />{r.players.map((p, i) => <span key={p} className="fc-c" style={c[i]}><PName p={p} px={25} /><b className="nm">{r.score[i]}</b></span>)}</div>
    {r.rows.map((x) => <div className="fc-r" key={x.name}><span className="fc-n"><span className="pn">{x.name}</span><small>{x.sub}</small></span>{r.players.map((p, i) => <span key={p} className="fc-v" style={c[i]}><b className={`nm${x.won[i] ? " on" : ""}`}>{x.shown[i]}</b><small>{x.when[i]}</small></span>)}</div>)}</div>);
  const cut = (a: number | null, b: number | null) => { if (a == null || b == null || a + b <= 0) return 50; const share = (r.up ? a : b) / (a + b); return Math.max(33, Math.min(67, 50 + (share - 0.5) * 260)); };
  return (
    <div data-chart className="tr3"><div className="tr3-h"><span style={c[0]}><PName p={r.players[0]!} px={34} /> <b className="pn">{r.score[0]}</b></span><span style={c[1]}><b className="pn">{r.score[1]}</b> <PName p={r.players[1]!} px={34} /></span></div>
      {r.rows.map((x) => (<div key={x.name} className="tr3-r" style={{ ["--a" as string]: c[0]!["--c" as keyof CSSProperties], ["--a-ink" as string]: c[0]!["--c-ink" as keyof CSSProperties], ["--b" as string]: c[1]!["--c" as keyof CSSProperties], ["--b-ink" as string]: c[1]!["--c-ink" as keyof CSSProperties], ["--at" as string]: `${cut(x.values[0] ?? null, x.values[1] ?? null)}%` } as CSSProperties}>
        <i className={`tr3-a${x.won[0] ? "" : " lost"}`} /><i className={`tr3-b${x.won[1] ? "" : " lost"}`} />
        <span className="tr3-v"><b className={`nm${x.won[0] ? "" : " lost"}`}>{x.shown[0]}</b><span><b>{x.when[0]}</b>{x.won[0] && <small>wins it</small>}</span></span>
        <span className="tr3-n"><span className="pn">{x.name}</span><small>{x.sub}</small></span>
        <span className="tr3-v end"><b className={`nm${x.won[1] ? "" : " lost"}`}>{x.shown[1]}</b><span><b>{x.when[1]}</b>{x.won[1] && <small>wins it</small>}</span></span></div>))}</div>
  );
}

// ------------------------------------------------------------------ 32H · whose is it?
export function WhoseIsIt({ w, yours }: { w: NonNullable<ComparePage["things"]>; yours?: boolean[] }) {
  const c = useSides(w.players.length, yours), t = useTheme(), grey = { ["--c"]: under(t.grey), ["--c-ink"]: inkOn(under(t.grey)), ["--c-t"]: "var(--soft)" } as CSSProperties;
  const only = (i: number) => w.cards.filter((x) => x.own[i] && x.own.filter(Boolean).length === 1), level = w.cards.filter((x) => x.own.filter(Boolean).length !== 1);
  const Shelf = ({ name, cards, look, at }: { name: string; cards: typeof w.cards; look: CSSProperties; at?: number }) => (!cards.length ? null
    : <div className="wi" style={look}><div className="wi-n"><span className="pn">{name}</span><small>{plural(cards.length, "thing")}</small></div>
      <div className="wi-c">{cards.map((x) => { const i = at ?? 0, rest = x.values.map((v, k) => [v, k] as const).filter(([, k]) => k !== i); return (
        <div className="wi-k" key={x.name}><small>{x.name}</small><b className="nm">{x.values[i]}</b><span>{at == null ? (w.players.length === 2 ? "both" : x.values.slice(1).join(", ")) : `to ${rest.map(([v]) => v).join(", ")}`}</span></div>); })}</div></div>);
  return <div data-chart className="wis">{w.players.map((p, i) => <Shelf key={p} name={`Only ${p}`} cards={only(i)} look={c[i]!} at={i} />)}<Shelf name="Level" cards={level} look={grey} /></div>;
}
