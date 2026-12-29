// The page's building blocks: tiles, the hero panel, numbers and names in their fonts, won / lost lamps, logos.
import { Children, createContext, isValidElement, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { bricks } from "../bricks";
import { keepIn } from "../zoom";
import { Link } from "react-router";
import type { Outcome } from "../api";
import { useShell } from "../shell/Shell";
import { useNotesOn } from "../shell/Program";
import { savePicture, slugOf } from "./savepic";
import { useTheme } from "../theme";
import { sc, ts } from "./look";
import { inkOn, under } from "./measure";
import { T } from "../shell/names";
import { ab, OVERALL, plural } from "../format";
import { gridNote } from "../notes/common";
import type { GridT, LuckMark } from "../api";
import { opens } from "../opens";

/** A number in Space Grotesk, gold: px is the mock-up's size (the approved scale is applied). */
export function Num({ v, px, style, how }: { v: ReactNode; px: number; style?: CSSProperties; how?: string }) {
  return <span className={`nm${how ? " how-tip" : ""}`} title={how} style={{ fontSize: sc(px), ...style }}>{v}</span>;
}

/** Fewer innings than this and a figure rests on very few games (your pick of 14 November: the same "few games: treat
 *  with care" note on every one). */
export const FEW = 5;

/** "How it's worked out" (your pick of 14 November): point at a number for the sum behind it, "845 runs ÷ 21 times out
 *  = 40.24", with the few-games note when it rests on fewer than FEW innings. */
export function howOf(sum: string, innings?: number | null): string {
  return sum + (innings != null && innings < FEW ? ` · only ${innings} innings: few games, treat with care` : "");
}

/** A player or team name in Bebas Neue. */
/** A name's words, a hyphened one kept whole: "Tour matches · First-class" turns its line before First-class, never
 *  inside it (where a line may turn at a hyphen). */
export const whole = (p: string): ReactNode => (/\S-\S/.test(p) ? p.split(/(\s+)/).map((w, i) => (w.includes("-") ? <span key={i} style={{ whiteSpace: "nowrap" }}>{w}</span> : w)) : p);

export function Name({ p, px, style, mark }: { p: string; px: number; style?: CSSProperties; /** ⭐, 👻, ★ or ▼: after the name, so the names still start together */ mark?: string }) {
  return <span className="pn" style={{ fontSize: ts(px), ...style }}>{whole(p)}{mark ? `\u00a0${mark}` : ""}</span>;
}

/** A player's name: tapping it opens the player menu (their page, batting, bowling, story; shell/PlayerMenu.tsx).
 *  `label`: what to show when it isn't just the name ("★ S Gill"). */
// (two players of one name are told apart by their team; a long team's name, "H Conway (Trinidad and Tobago Red Force Cricket Club)", took three lines over the row below: its short
// name, the whole of it under the mouse: 25 December)
const APART = /^(.+) \((.{17,})\)$/;
const nameOf = (p: string) => { const m = APART.exec(p); return m ? `${m[1]} (${ab(m[2]!)})` : p; };
export function PName({ p, px, style, label }: { p: string; px: number; style?: CSSProperties; label?: string }) {
  return <span className="pn pmenu" {...opens(p)} title={`${p}: player page, batting, bowling, story`}
    style={{ fontSize: ts(px), ...style }}>{label ?? nameOf(p)}</span>;
}

/** A won / lost / drawn lamp. */
export function Lamp({ o }: { o: Outcome }) {
  return <span className={`wl ${o}`}>{o}</span>;
}

export function Lamps({ seq }: { seq: Outcome[] }) {
  return <div className="sq">{seq.map((o, i) => <Lamp key={i} o={o} />)}</div>;
}

/** A tile in the 12-column grid: span columns wide, an optional title (and a hint on the right). */
/** The tables a tile holds (any `t` with columns and rows among its children, a few levels down). */
type Said = { is_?: ReactNode; best?: ReactNode; best_label?: string; best_id?: string; shows?: ReactNode; for_?: ReactNode };
function tablesIn(children: ReactNode, depth = 0, out: (GridT | Said)[] = []): (GridT | Said)[] {
  if (depth > 5) return out;
  Children.forEach(children, (c) => {
    if (!isValidElement(c)) return;
    const pr = c.props as { t?: GridT & { note?: string }; children?: ReactNode } & Said;
    if (pr.t && Array.isArray(pr.t.cols) && Array.isArray(pr.t.rows)) out.push(pr.t);
    else if (c.type === Explain) out.push(pr);
    else if (pr.children) tablesIn(pr.children, depth + 1, out);
  });
  return out;
}

/** A tile with no note of its own that holds tables: each table's note from its own columns, first row and remark
 *  (stage 6: nothing on the site without its explanation; read straight from the table, so never wrong). */
function autoNote(children: ReactNode): ReactNode {
  const ts_ = tablesIn(children).filter((t) => !("rows" in t) || t.rows.length);
  if (!ts_.length) return null;
  return <>{ts_.map((t, i) => "rows" in t
    ? <div key={i}>{gridNote(null, t, (t as { note?: string }).note ? <p>{(t as { note?: string }).note}</p> : null)}</div>
    : <div key={i}>{t.is_ ? <p><T>{t.is_}</T></p> : null}{t.best ?? t.shows ? <p>{t.best_label ?? (t.best != null ? "Who's best" : "What it shows")}: {t.best != null && t.best_id ? <MatchLink id={t.best_id}><T>{t.best}</T></MatchLink> : <T>{t.best ?? t.shows}</T>}</p> : null}
        {t.for_ ? <p>{t.for_}</p> : null}</div>)}</>;
}

/** How many of the page's twelve columns the tile takes: a list in a part of the page starts short, so the tile beside it isn't left half empty. */
export const SpanCtx = createContext(12);
/** A row of number boxes that share one explanation (`Sub note`): which box's ⓘ opened it. It opens once, under the whole row, as wide as the row is: in the box
    itself it was 20 lines of ten letters in a narrow window (30 December). */
const RowNote = createContext<{ on: ReactNode; toggle: (box: ReactNode) => void } | null>(null);

export function Tile({ span, rows, title, right, className, style, children, note, id }: {
  span: number; rows?: number; title?: ReactNode; right?: ReactNode; className?: string; style?: CSSProperties; children?: ReactNode;
  /** where a link can open the page at (e.g. #plan) */
  id?: string;
  /** the full explanation behind the ⓘ beside the title (stage 6: every column and number, with this page's own numbers) */
  note?: ReactNode;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [saving, setSaving] = useState(false);
  const [open, setOpen] = useState(false);
  const said = note != null && note !== false ? note : title != null ? autoNote(children) : null;
  const row = useContext(RowNote);
  const notes = useNotesOn() && (said != null || (row != null && title != null)), shown = row ? row.on === title : open;
  // "save picture": on every tile that holds a chart (the styles show it only there, when you point at the tile)
  // the page's tiles fit together like bricks (bricks.ts)
  useLayoutEffect(() => {
    let up = box.current?.parentElement;
    while (up?.style.display === "contents") up = up.parentElement;
    if (up?.classList.contains("grid")) bricks(up);
  }, []);
  const save = () => {
    const el = box.current;
    if (!el || saving) return;
    setSaving(true);
    savePicture(el, slugOf(el.querySelector(".tl")?.textContent ?? "chart")).catch(() => null).finally(() => setSaving(false));
  };
  return (
    <div ref={box} id={id} className={`t ${className ?? ""}`} style={{ gridColumn: `span ${span}`, ...(rows ? { gridRow: `span ${rows}` } : {}), ...style }}>
      <button className="savepic" onClick={save} title="Save this tile as a picture" aria-label="Save picture">{saving ? "Saving…" : "⤓ Save picture"}</button>
      {/* the ⓘ beside the title, not inside it: the title's own text stays only the title (read by "save picture" and the tests) */}
      {title != null && <div className="tt"><span className="tlw"><span className="tl">{title}</span>{notes && <button className={`nb${shown ? " on" : ""}`}
        aria-expanded={shown} aria-label="What this shows" title="What this shows" onClick={() => (row ? row.toggle(title) : setOpen((x) => !x))}>ⓘ</button>}</span>
        {right != null && <span className="tr">{right}</span>}</div>}
      {notes && open && !row && <div className="tnote" role="note">{said}</div>}
      <RowNote.Provider value={null}><SpanCtx.Provider value={span}>{children}</SpanCtx.Provider></RowNote.Provider>
    </div>
  );
}

export type Short = { wide?: [number, number]; part?: [number, number]; last?: number };

/** A long list starts short: its first rows (fewer in a tile that shares its line with others) and a button for the rest. Gives the rows to show and
 *  the button's line (null when they all show). `wide` and `part`: longer than so many is cut to so many, across the page and in a part of it;
 *  `last`: a list from best to worst keeps so many of its worst too. */
export function useCut<T>(rows: T[], { wide = [45, 30], part = [13, 10], last = 0 }: Short = {}): [T[], ReactNode] {
  const [whole, setWhole] = useState(false), [most, n] = useContext(SpanCtx) >= 12 ? wide : part;
  const shown = useMemo(() => (whole || rows.length <= most ? rows : last ? [...rows.slice(0, n - last), ...rows.slice(-last)] : rows.slice(0, n)), [rows, whole, most, n, last]);
  if (rows.length <= most) return [rows, null];
  return [shown, <div className="field cutline" key="cut"><button className="btn quiet sm" onClick={() => setWhole(!whole)}>{whole ? "Show fewer" : `Show all ${rows.length.toLocaleString("en-GB")}`}</button>
    {!whole && <span className="note">{last ? `the first ${n - last} and the last ${last} are shown` : `the first ${n} are shown`}</span>}</div>];
}

/** Anything made from a long list that starts short (`useCut`): `children` draws the rows it's given. */
export function Cut<R>({ rows, children, ...short }: Short & { rows: R[]; children: (shown: R[]) => ReactNode }) {
  const [shown, rest] = useCut(rows, short);
  return <>{children(shown)}{rest}</>;
}

/** Tiles side by side inside the grid (equal columns). */
export function Sub({ cols, children, note }: { cols: number; children: ReactNode; /** one explanation for the whole row, opened by any box's ⓘ */ note?: ReactNode }) {
  const [on, setOn] = useState<ReactNode>(null);
  const row = note == null ? null : { on, toggle: (box: ReactNode) => setOn((was) => (was === box ? null : box)) };
  return <div className="sub" style={{ gridTemplateColumns: `repeat(${cols}, minmax(0, 1fr))` }}><RowNote.Provider value={row}>{children}</RowNote.Provider>
    {row && on != null && <div className="tnote" role="note" style={{ gridColumn: "1 / -1" }}>{note}</div>}</div>;
}

/** The scoreboard panel at the top of a page. */
export function Hero({ logo, px = 180, kicker, title, size, side, sideName, h }: {
  logo?: string; px?: number; kicker: ReactNode; title: ReactNode; size?: number; side?: [ReactNode, ReactNode, ReactNode?];
  sideName?: boolean; h?: number;
}) {
  // a long name in smaller letters on one line, before it breaks after its initial ("A / Radhakrishnan", 30 December); one that still doesn't fit wraps
  const name = useRef<HTMLHeadingElement>(null);
  useLayoutEffect(() => {
    const el = name.current;
    if (!el) return;
    const fit = () => {
      el.style.fontSize = size ? `${size}px` : ""; el.style.whiteSpace = "nowrap";
      const full = parseFloat(getComputedStyle(el).fontSize), k = el.clientWidth / Math.max(1, el.scrollWidth);
      if (k >= 1) return;
      el.style.fontSize = `${Math.floor(full * Math.max(k, 0.6))}px`;
      if (k < 0.6) el.style.whiteSpace = "";
    };
    fit();
    let on = true;
    void document.fonts?.ready.then(() => { if (on) fit(); });
    const ro = new ResizeObserver(fit); ro.observe(el.closest(".hero")!);
    return () => { on = false; ro.disconnect(); };
  }, [title, size]);
  return (
    <section className="hero" style={h ? { minHeight: h } : undefined}>
      {logo && <Logo team={logo} size={px} />}
      <div className="hero-main" style={{ position: "relative", zIndex: 2 }}>
        <div className="k">{kicker}</div>
        <h2 ref={name}>{title}</h2>
      </div>
      {side && <div className="side">{side[0]}<b className={sideName ? "isname" : ""}>{side[1]}</b>{side[2]}</div>}
    </section>
  );
}


/** A team's emblem or a competition's logo, from your Cricket Captain files, in the look for this page. Nothing at
 *  all when there's no picture (never another team's). Its size: kit/sizes.ts. */
export function Logo({ team, comp, size, fallback, room, on }: { team?: string; comp?: string; size: number; fallback?: boolean;
  /** what it's drawn on, when that isn't the page's own look: a white disc, or an always-dark panel (a scoreboard) */
  on?: "light" | "dark";
  /** every team named in this table: when any of them has a picture, one without keeps the picture's room, so the names
   *  line up down the column (your request of 1 December: everything aligned) */
  room?: string[] }) {
  const t = useTheme();
  const { logos } = useShell();
  const [gone, setGone] = useState(false);
  const name = team ?? comp ?? "";
  if (!name || gone || !(team ? logos.teams : logos.comps).has(name)) {   // only the ones with a picture
    // where a logo always belongs (a match summary: found by you, 14 November, empty gaps where they go), a team the
    // game has no picture for gets a round badge with its short name instead
    // (never under 12px on screen: in a small one the letters set its width)
    if (fallback && team) return <span className="lgx" style={{ minWidth: size, height: size, fontSize: `max(var(--fmin), ${Math.round(size * 0.3)}px)` }} title={team}>{ab(team)}</span>;
    // (an empty picture, not a span: in a row whose names are spans that take the room left, a span here took half of it, found on 23 December)
    return room && room.some((x) => logos.teams.has(x)) ? <svg className="lgslot" width={size} height={size} aria-hidden="true" /> : null;
  }
  const src = `/api/logo/${team ? "team" : "comp"}/${encodeURIComponent(name)}.png?size=${size}&page=${on ?? (t.dark ? "dark" : "light")}`;
  return <img className="lg" src={src} width={size} height={size} alt="" title={name} onError={() => setGone(true)} />;
}

/** A match named anywhere opens its match page when clicked (your request of 14 November: every match clickable),
 *  keeping the look you picked. */
export function MatchLink({ id, className, title, style, children }: { id: string | null | undefined; className?: string; title?: string;
  style?: CSSProperties; children: ReactNode }) {
  const { nation } = useShell();
  if (!id) return <>{children}</>;
  return <Link className={className ?? "mlk"} style={style} title={title ?? "Open the match"} to={`/matches/${encodeURIComponent(id)}${nation ? `?nation=${encodeURIComponent(nation)}` : ""}`}>{children}</Link>;
}

/** What a piece says when the career doesn't have enough for it yet. */
/** A tile whose numbers are still being worked out (stage 6: the page is shown at once and fills in; never a number
 *  before it's final). */
export function Working() {
  return <div className="empty working" role="status">Working it out…</div>;
}

export function Missing({ why }: { why?: string }) {
  return <div className="empty">{why ?? "Not enough matches for this yet."}</div>;
}

/** Real or luck (round 9, your pick "mark both"): bright when it's more than luck, small and grey when it could be luck, is
 *  real but tiny, or is too early to say; point at it for what it means there. */
export function Luck({ m }: { m?: LuckMark | null }) {
  const t = useTheme();
  if (!m) return null;
  const on = under(t.win);
  return <span className={`luck ${m.state}`} title={m.tip} style={m.state === "real" ? { background: on, color: inkOn(on) } : undefined}>{{ real: "✔ Real", luck: "could be luck", small: "real but tiny", early: "too early" }[m.state]}</span>;
}

/** Under every chart, three short lines (your choice of 14 November), small and dim like notes: What it is (what the
 *  chart draws), Who's best (the leader with their number; on a chart with no player or team at the top, the top
 *  thing, labelled for it: "Best month", "Most often"...) and What it's for. All three are written by the server. */
/** A part's three lines (design/CHART_LINES.md) when the server keeps them beside its other fields: pass to Explain. */
export const three = (x: { is_?: string; best?: string; best_label?: string; best_id?: string; shows?: ReactNode; for_?: ReactNode; luck?: LuckMark | null }) =>
  ({ is_: x.is_, best: x.best, best_label: x.best_label, best_id: x.best_id, shows: x.shows, for_: x.for_ ?? "", luck: x.luck });

/** A part's three lines; a "Who's best" that names one match (`best_id`) opens it when clicked. */
export function Explain({ is_, best, best_label, best_id, shows, for_, luck }: { is_?: ReactNode; best?: ReactNode; best_label?: string;
  best_id?: string; shows?: ReactNode; for_: ReactNode; luck?: LuckMark | null }) {
  const top = best ?? shows;
  return (
    <div className="explain">
      {is_ ? <div><b>What it is:</b> <T>{is_}</T></div> : null}
      {top ? <div><b>{best_label ?? (best != null ? "Who's best" : "What it shows")}:</b> {best != null && best_id
        ? <MatchLink id={best_id} className="lk"><T>{top}</T></MatchLink> : <T>{top}</T>}<Luck m={luck} /></div> : null}
      <div><b>What it's for:</b> {for_}</div></div>
  );
}

/** The formats a page or tile counts (your decision of 14 November: any can be counted together; it opens on one),
 *  as a dropdown (your choice of 24 November: no rows of tick boxes): click a name for just that one, or tick more to
 *  count them together. The competitions in the agreed order; one always stays picked. `local`: the ticks stay on the page
 *  (they aren't in its address). */
export function FormatTicks({ all, on, set, label = "Competition", local = false }: { all: string[]; on: string[]; set: (v: string[]) => void; label?: string; local?: boolean }) {
  if (all.length < 2) return null;
  return <div className="drops one"><Drop label={label} all={all} on={on} set={set} keepOne local={local} /></div>;
}

/** The competition picker of a page (your rule of 23 December: every chart and table for every format together, for one, or
 *  for any ticked together): "Overall" first, then each competition with its matches. `d`: the page's answer. */
export function Formats({ d, set, note = true }: { d: { choices: { section: string; matches: number }[]; ticked?: string[] }; set: (section: string) => void; note?: boolean }) {
  const count = new Map(d.choices.map((c) => [c.section, c.matches]));
  return <Drop label="Competition" all={d.choices.map((c) => c.section)} on={d.ticked ?? []} set={(v) => set(v.join("|"))} keepOne
    note={note ? (x) => plural(count.get(x) ?? 0, "match") : undefined} />;
}

/** A dropdown at the top of a page (your choice of 24 November: no rows of tick boxes). Click a name for just that
 *  one; where several can be counted together (`multi`), the tick box by a name adds it to the others. `none`: what
 *  nothing picked means ("All seasons"); `keepOne`: one always stays picked (a competition), and "Overall" at the top counts
 *  them all together (23 December): the page's address then says just that (OVERALL), so it stays Overall on every page; with
 *  `local`, where the ticks aren't in the address, every one of them is ticked instead. */
export function Drop({ label, all, on, set, none, multi = true, keepOne = false, say, note, local = false }: {
  label: string; all: string[]; on: string[]; set: (v: string[]) => void; none?: string; multi?: boolean; keepOne?: boolean;
  say?: (x: string) => string; note?: (x: string) => string; local?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [open]);
  if (!all.length) return null;
  const name = (x: string) => (say ? say(x) : x);
  const canAll = multi && keepOne && all.length > 1, every = canAll && on.length === all.length;
  const pick = (v: string[]) => set(canAll && v.length === all.length && !local ? [OVERALL] : v);
  const shown = !on.length ? (none ?? "") : every ? OVERALL : on.length <= 2 ? on.map(name).join(" + ") : `${name(on[0]!)} + ${on.length - 1} more`;
  return (
    <div className="drop" ref={box}>
      <span className="droplab">{label}</span>
      <button className="dropbtn" aria-haspopup="listbox" aria-expanded={open} onClick={() => setOpen(!open)}><span>{shown}</span><i>▾</i></button>
      {open && <div className="dropmenu" ref={keepIn} role="listbox" aria-label={label}>
        {none && !keepOne && <div className={`droprow ${on.length ? "" : "on"}`}><span className="dropbox" />
          <button onClick={() => { set([]); setOpen(false); }}>{none}</button></div>}
        {canAll && <div className={`droprow ${every ? "on" : ""}`}>
          <input type="checkbox" checked={every} aria-label="Count them all together" title="Tick to count them all together" onChange={() => { if (!every) pick(all); }} />
          <button onClick={() => { pick(all); setOpen(false); }}>{OVERALL}<small>all {all.length} together</small></button></div>}
        {all.map((x) => {
          const ticked = on.includes(x);
          return (
            <div key={x} className={`droprow ${ticked ? "on" : ""}`}>
              {multi ? <input type="checkbox" checked={ticked} aria-label={`Count ${name(x)} too`} title="Tick to count it together with the others"
                onChange={() => { const next = ticked ? on.filter((y) => y !== x) : all.filter((y) => y === x || on.includes(y));
                  if (keepOne && !next.length) return; pick(next); }} /> : <span className="dropbox" />}
              <button onClick={() => { set([x]); setOpen(false); }}>{name(x)}{note && <small>{note(x)}</small>}</button>
            </div>);
        })}
        {multi && <div className="drophint">Click a name for just that one; tick boxes to count several together.</div>}
      </div>}
    </div>
  );
}

export type PickOpt = string | { v: string; label: string; note?: string };

/** One choice out of a list, as the same dropdown (your choice of 24 November: the new dropdown wherever there's a
 *  selection). `options`: the values, or {v, label, note} where what's shown differs from the value. */
export function Pick({ label, value, options, set }: { label: string; value: string; options: PickOpt[]; set: (v: string) => void }) {
  const vs = options.map((o) => (typeof o === "string" ? o : o.v));
  const lab = new Map(options.map((o) => (typeof o === "string" ? [o, o] : [o.v, o.label])));
  const notes = new Map(options.flatMap((o) => (typeof o !== "string" && o.note ? [[o.v, o.note] as const] : [])));
  return <Drop label={label} all={vs} on={vs.includes(value) ? [value] : []} multi={false} keepOne none={lab.get(value) ?? value}
    say={(x) => lab.get(x) ?? x} note={notes.size ? (x) => notes.get(x) ?? "" : undefined} set={(v) => { if (v[0] != null) set(v[0]); }} />;
}
