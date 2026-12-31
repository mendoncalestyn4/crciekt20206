// Tiles fit together like bricks (the owner, 23 December: "too much space"). A page's tiles stand in lines, as the grid puts them, each line as tall as
// its tallest tile. When that would leave a tile more than SNAP pixels of nothing at its foot, the next tiles fill the room under it instead, so a
// short box never stands half empty beside a long one: on every page, for every team, whatever is in them. And a tile of half the page or more with
// nothing beside it (the last of an odd number, a third team) takes the whole line.
//
// Which column each tile is in is settled when the page is whole (ready.ts) and stays: a tile that grows later (its ⓘ opened, "Show all") only moves
// what's under it.

const COLS = 12, GAP = 16;     // the page's grid (styles.css .grid)
const SNAP = 160;              // px of nothing at a tile's foot that a line may leave: the tile is stretched over it
const doing = new WeakMap<HTMLElement, () => void>();

/** Where each tile goes: its column, how far down, how much it's stretched to end level with the ones beside it, and whether it takes the whole line
 *  (`wide`: nothing stands beside it). A tile is how many columns it takes (`span`), how tall it is, how many tiles stand beside it (`lines`, 1 unless
 *  the page says 2) and whether it can be stretched; `at`: the column already settled (-1: not yet); `was`: it has the whole line now (so it isn't
 *  judged again by its height, which is another one there). Pure sums (tests/test_bricks.py). */
export type Brick = { span: number; high: number; lines: number; can: boolean; at: number; was?: boolean };
export function place(kids: Brick[]): { col: number; top: number; more: number; wide: boolean }[] {
  const y = Array<number>(COLS).fill(0), foot = Array<number>(COLS).fill(-1), deep = Array<number>(COLS).fill(0), out: { col: number; top: number; more: number; wide: boolean }[] = [];
  let line = 0;                // where the line being filled starts
  const top = (c: number, s: number) => Math.max(...y.slice(c, c + s)), alone = (k: number) => foot.filter((f) => f === k).length === kids[k]!.span;
  const level = () => {        // the line ends: every tile at its foot comes down to the longest
    const end = Math.max(...y);
    foot.forEach((k, c) => { if (k >= 0 && kids[k]!.can && y[c]! < end && alone(k)) out[k]!.more = end - y[c]!; });
    y.fill(end); foot.fill(-1); deep.fill(0); line = end;
  };
  const free = (c: number, s: number) => c + s <= COLS && foot.slice(c, c + s).every((f) => f === -1);
  // a line can end when it's full, its tiles end near enough together, and one that has two beside it has them
  const full = () => foot.every((f) => f >= 0) && Math.max(...y) - Math.min(...y) <= SNAP
    && foot.every((f) => kids[f]!.lines < 2 || foot.every((g, c) => g === f || deep[c]! >= kids[f]!.lines));
  kids.forEach(({ span: s, high, at }, k) => {
    const settled = at >= 0 && at + s <= COLS;
    let c = settled ? at : Array.from({ length: COLS - s + 1 }, (_, i) => i).find((i) => free(i, s)) ?? -1;
    if (c < 0 || !free(c, s)) {
      if (full()) { level(); if (!settled) c = 0; }
      else if (!settled) { c = 0; for (let i = 1; i + s <= COLS; i++) if (top(i, s) < top(c, s) - 1) c = i; }     // the lowest place it fits
    }
    const from = Math.max(line, top(c, s)), end = c + s;
    out[k] = { col: c, top: from, more: 0, wide: false };
    // a tile that ends a little over it, with nothing else under it, comes down to meet it
    for (let i = c; i < end; i++) {
      const f = foot[i]!;
      if (f >= 0 && kids[f]!.can && y[i]! < from && from - y[i]! <= SNAP && alone(f) && foot.every((g, j) => g !== f || (j >= c && j < end))) out[f]!.more = from - y[i]!;
    }
    for (let i = c; i < end; i++) { y[i] = from + high + GAP; foot[i] = k; deep[i] = deep[i]! + 1; }
  });
  const ends = y.filter((_, c) => foot[c]! >= 0);
  if (ends.length && Math.max(...ends) - Math.min(...ends) <= SNAP) level();
  kids.forEach((k, i) => {
    const o = out[i]!, foot = o.top + k.high;
    if (k.can && k.span * 2 >= COLS && k.span < COLS && (k.was || k.high > SNAP) && out.every((p, j) => j === i || p.top >= foot + GAP || p.top + kids[j]!.high + GAP <= o.top)) Object.assign(o, { col: 0, more: 0, wide: true });
  });
  return out;
}
declare global { interface Window { placeBricks?: typeof place } }
window.placeBricks = place;      // (for the tests)

/** What stands in a grid: its own children, and those of a wrapper that has no box of its own (one season's tiles for each format: found on 23 December
 *  stuck to each other on Season review, as only the grid's own children were placed). `wrappers`: filled with those wrappers. */
const inside = (el: Element, wrappers?: Element[]): HTMLElement[] => ([...el.children] as HTMLElement[]).flatMap((k) => {
  if (k.style.display !== "contents") return [k];
  wrappers?.push(k);
  return inside(k, wrappers);
});

/** Lays a page's grid of tiles out, and again whenever one of them changes size, comes or goes. Called by each tile as it shows; the first one does it. */
export function bricks(grid: HTMLElement): void {
  if (doing.has(grid)) return;
  const own = new WeakMap<HTMLElement, { span: number; lines: number; pad: number; edge: number }>(), column = new Map<HTMLElement, number>(), more = new WeakMap<HTMLElement, number>(), whole12 = new WeakSet<HTMLElement>();
  let settled = false, frame = 0;
  const said = (k: HTMLElement) => {
    // the page's own "span 8" (and "span 2" lines), until it's laid here as "5 / span 8"; a page that changes its mind writes its own again
    const was = own.get(k), col = /^span (\d+)/.exec(k.style.gridColumn)?.[1], lines = /^span (\d+)/.exec(k.style.gridRow)?.[1];
    if (was && !col) return was;
    const css = getComputedStyle(k), now = { span: Math.min(COLS, Number(col ?? /span (\d+)/.exec(css.gridColumn)?.[1] ?? COLS)), lines: Number(lines ?? was?.lines ?? 1),
      pad: was?.pad ?? parseFloat(css.paddingBottom), edge: Math.max(0, parseFloat(css.marginTop) || 0) + Math.max(0, parseFloat(css.marginBottom) || 0) };
    own.set(k, now);
    return now;
  };
  const lay = () => {
    if (!grid.isConnected) return;
    const kids = inside(grid).filter((k) => k.offsetHeight > 0 && getComputedStyle(k).position !== "absolute"), mine = kids.map(said);
    if (!settled) column.clear();
    grid.classList.add("bk");      // (from here each tile is only as tall as what's in it)
    const high = kids.map((k, i) => Math.ceil(k.offsetHeight + mine[i]!.edge - (more.get(k) ?? 0)));      // (its own margins too: a note stood 8px down, on the tile under it, till 31 December)
    const at = place(kids.map((k, i) => ({ span: mine[i]!.span, lines: mine[i]!.lines, high: high[i]!, can: k.classList.contains("t"), at: column.get(k) ?? -1, was: whole12.has(k) })));
    // the grid's lines: every tile's top and foot, so many pixels apart (one line a pixel would lose a hair each at the site's 90%, five on a long page)
    const end = Math.max(0, ...at.map((a, i) => a.top + high[i]! + a.more)), foot = at.map((a, i) => Math.min(a.top + high[i]! + a.more + GAP, end));      // (no gap after the last)
    const lines = [...new Set([...at.map((a) => a.top), ...foot])].sort((a, b) => a - b), rows = lines.slice(1).map((v, i) => `${v - lines[i]!}px`).join(" ");
    if (grid.style.gridTemplateRows !== rows) grid.style.gridTemplateRows = rows;
    kids.forEach((k, i) => {
      const { col, top, more: add, wide } = at[i]!;
      column.set(k, col);
      if (wide) whole12.add(k); else whole12.delete(k);
      const c = `${col + 1} / span ${wide ? COLS : mine[i]!.span}`, r = `${lines.indexOf(top) + 1} / ${lines.indexOf(foot[i]!) + 1}`;
      if (k.style.gridColumn !== c) k.style.gridColumn = c;
      if (k.style.gridRow !== r) k.style.gridRow = r;
      if ((more.get(k) ?? 0) !== add) { more.set(k, add); k.style.paddingBottom = add ? `${mine[i]!.pad + add}px` : ""; }
    });
  };
  const again = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(lay); };
  const sizes = new ResizeObserver(() => { if (grid.isConnected) again(); else stop(); });
  const kids = new MutationObserver(() => { watch(); lay(); });
  const watch = () => {
    const wrappers: Element[] = [grid];
    sizes.disconnect(); kids.disconnect();
    sizes.observe(grid); for (const k of inside(grid, wrappers)) sizes.observe(k);
    for (const w of wrappers) kids.observe(w, { childList: true });
  };
  // (the mark of the page before this one may still be up when these tiles first show: only a new one settles them)
  const whole = new MutationObserver(() => {
    if (!grid.isConnected) stop();
    else if (!settled && document.body.dataset.ready === "1") { lay(); settled = true; }
  });
  function stop(): void { cancelAnimationFrame(frame); sizes.disconnect(); kids.disconnect(); whole.disconnect(); doing.delete(grid); }
  doing.set(grid, stop);
  lay(); watch();
  whole.observe(document.body, { attributes: true, attributeFilter: ["data-ready"] });
}
