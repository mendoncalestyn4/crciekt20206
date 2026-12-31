// Nothing may spill out of its tile (the approved rule; design/mockups/check_fit.py checks it). After a page is
// drawn, and again when the window changes size:
//   * the latest-results strip shows only the results that fit;
//   * a table wider than its tile, or the part of it that's its own, is scaled down to fit;
//   * a number or name reaching past its tile's edge, or text wider than its own box, shrinks just enough.
// Every change is undone first, so a wider window gets the full sizes back. Charts keep their own labels inside.

import { cssRect } from "./zoom";
const shrunk = new Set<HTMLElement>();

function undo(): void {
  for (const el of shrunk) {
    el.style.fontSize = el.dataset.fitFs ?? "";
    el.style.zoom = el.dataset.fitZoom ?? "";
    delete el.dataset.fitFs;
    delete el.dataset.fitZoom;
    el.classList.remove("stk", "mid");
    if (el.classList.contains("wraps")) { el.classList.remove("wraps"); el.querySelectorAll(".wr").forEach((c) => c.classList.remove("wr")); }
    if (el.dataset.fitTie) { const t = words(el); if (t) t.textContent = (t.textContent ?? "").replace("\u00a0", " "); delete el.dataset.fitTie; }
    if (el.dataset.fitWs) { el.style.whiteSpace = ""; delete el.dataset.fitWs; }
  }
  shrunk.clear();
  document.querySelectorAll<HTMLElement>(".tk[data-fit-hidden]").forEach((k) => {
    k.style.display = "";
    delete k.dataset.fitHidden;
  });
}

function room(t: Element): [number, number] {
  const cs = getComputedStyle(t), r = cssRect(t);
  return [r.left + parseFloat(cs.paddingLeft), r.right - parseFloat(cs.paddingRight)];
}

function shrink(el: HTMLElement, avail: number): void {
  for (let i = 0; i < 4; i++) {
    const w = cssRect(el).width;
    if (w <= avail + 0.5) break;
    if (!shrunk.has(el)) {
      el.dataset.fitFs = el.style.fontSize;
      shrunk.add(el);
    }
    el.style.fontSize = `${parseFloat(getComputedStyle(el).fontSize) * Math.max(0.4, avail / w) * 0.98}px`;
  }
}

/** A name broken in the middle of a word ("HANGARGEK / AR") is drawn smaller instead, till the word fits its place; never under the smallest size for words. */
function unsplit(el: HTMLElement): void {
  const text = [...el.childNodes].find((n) => n.nodeType === 3 && (n.textContent ?? "").trim());
  if (!text) return;
  const least = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--z") || "1"), floor = 12.2 / (least || 1);
  for (let i = 0; i < 4; i++) {
    let need = 1, at = 0;
    for (const w of (text.textContent ?? "").split(/([ \n\t]+|(?<=[-–/]))/)) {
      if (w.trim()) {
        const r = document.createRange(); r.setStart(text, at); r.setEnd(text, at + w.length);
        const bits = [...r.getClientRects()].filter((b) => b.width > 0);
        if (new Set(bits.map((b) => Math.round(b.top))).size > 1 && true) need = Math.min(need, Math.max(...bits.map((b) => b.width)) / bits.reduce((a, b) => a + b.width, 0));
      }
      at += w.length;
    }
    const now = parseFloat(getComputedStyle(el).fontSize);
    if (need >= 1 || now <= floor) return;
    if (!shrunk.has(el)) { el.dataset.fitFs = el.style.fontSize; shrunk.add(el); }
    el.style.fontSize = `${Math.max(floor, now * need * 0.97)}px`;
  }
}

/** The first text of a name, where its words are. */
const words = (el: HTMLElement) => [...el.childNodes].find((n) => n.nodeType === 3 && (n.textContent ?? "").trim());

/** An initial left alone on its line ("T / WILLIAMSON"): tied to its surname, and the two drawn smaller till they stand on one line inside their own place; the rest of the name ("(Kerala)", "-Jones")
 *  may still go on the next. (30 December. The first way put the whole name on one line and looked only at the table's width: "R Wimmeramommaw" ran over the mark beside it.) */
function together(el: HTMLElement): void {
  const text = words(el), m = /^\s*\p{Lu}{1,3}( )[^\s\-–/]+[-–/]?/u.exec(text?.textContent ?? "");
  if (!text || !m) return;
  const gap = m[0].indexOf(" ", m[0].search(/\S/)), start = m[0].search(/\S/), end = m[0].length;
  const lines = (from: number, to: number) => { const r = document.createRange(); r.setStart(text, from); r.setEnd(text, to); return [...r.getClientRects()].filter((q) => q.width > 0); };
  const one = lines(start, gap)[0], two = lines(end - 1, end)[0];
  if (!one || !two || two.top < one.top + one.height / 2) return;
  const was = el.style.fontSize, floor = Math.max(parseFloat(getComputedStyle(el).fontSize) * 0.6, 12.2 / (parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--z") || "1") || 1));
  const table = el.closest("table"), box = (table ?? el).parentElement!, place = el.closest("td, th") ?? el.parentElement!;
  const out = () => {
    const q = lines(start, end), top = q[0]?.top ?? 0;
    return q.some((x) => Math.abs(x.top - top) > x.height / 2) || cssRect(el).right > room(place)[1] + 0.5 || el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0
      || !!table && cssRect(table).width > room(box)[1] - room(box)[0] + 0.5;
  };
  const tie = (on: boolean) => { const t = text.textContent!; text.textContent = `${t.slice(0, gap)}${on ? "\u00a0" : " "}${t.slice(gap + 1)}`; };
  tie(true); el.dataset.fitTie = "1";
  if (!shrunk.has(el)) { el.dataset.fitFs = was; shrunk.add(el); }
  for (let i = 0; i < 12 && out(); i++) {
    const now = parseFloat(getComputedStyle(el).fontSize);
    if (now <= floor + 0.05) { el.style.fontSize = was; tie(false); delete el.dataset.fitTie; return; }
    el.style.fontSize = `${Math.max(floor, now * 0.95)}px`;
  }
}

/** A name (or a box's title with its ⓘ: "Strike rate ⓘ" stood on the edge of a narrow box) that has to stay on one line and is wider than its place ("D FERREIRA (TITANS)" over the card beside it): smaller till it fits, and at the smallest size on two lines. */
function squeeze(el: HTMLElement, avail: number, whole: HTMLElement = el): void {
  const z = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--z") || "1"), floor = 12.2 / (z || 1);
  for (let i = 0; i < 4 && whole.scrollWidth > avail + 1; i++) {
    const now = parseFloat(getComputedStyle(el).fontSize);
    if (now <= floor + 0.05) { if (!el.dataset.fitWs) { el.dataset.fitWs = "1"; el.style.whiteSpace = "normal"; shrunk.add(el); } return; }
    if (!shrunk.has(el)) { el.dataset.fitFs = el.style.fontSize; shrunk.add(el); }
    el.style.fontSize = `${Math.max(floor, now * (whole === el ? avail / el.scrollWidth : 1 - (whole.scrollWidth - avail) / Math.max(1, el.scrollWidth)) * 0.985)}px`;
  }
}

export function keepInside(root: ParentNode = document): void {
  root.querySelectorAll(".ticker").forEach((t) => {
    const edge = cssRect(t).right - 18;
    t.querySelectorAll<HTMLElement>(".tk").forEach((k) => {
      if (cssRect(k).right > edge) {
        k.style.display = "none";
        k.dataset.fitHidden = "1";
      }
    });
  });
  root.querySelectorAll<HTMLElement>(".t .pn").forEach((el) => { if (!el.closest("svg")) together(el); });
  tablesInside(root);
  root.querySelectorAll<HTMLElement>(".t .nm, .t .pn, .hero h2, .hero .side b").forEach((el) => {
    const box = el.closest(".t, .hero");
    if (!box || el.closest("table")) return;
    shrink(el, room(box)[1] - cssRect(el).left);
    // (a name in the middle of a line of words has no width of its own to run out of: it's held to the box its line stands in. "U LIYANAARACHCHI" ran over the card beside it, 30 December)
    if (getComputedStyle(el).display !== "inline") return;
    let own = el.parentElement;
    while (own && own !== box && getComputedStyle(own).display === "inline") own = own.parentElement;
    if (!own || own === box || own.clientWidth < 40) return;
    const has = room(own)[1] - cssRect(el).left, w = cssRect(el).width;
    if (w > has + 0.5 && has > w * 0.45) shrink(el, has);
  });
  root.querySelectorAll<HTMLElement>(".t .pn, .hero .pn").forEach((el) => { if (!el.closest("svg")) unsplit(el); });
  root.querySelectorAll<HTMLElement>(".sub > .t .tlw").forEach((el) => { const tl = el.querySelector<HTMLElement>(".tl"); if (tl) squeeze(tl, el.clientWidth, el); });
  root.querySelectorAll<HTMLElement>(".t *, .hero *").forEach((el) => {
    if (el.closest("svg") || el.closest("table")) return;
    const own = [...el.childNodes].some((n) => n.nodeType === 3 && (n.textContent ?? "").trim());
    if (own && getComputedStyle(el).display !== "inline" && el.scrollWidth > el.clientWidth + 1 && el.clientWidth > 0)
      if (el.classList.contains("pn")) squeeze(el, el.clientWidth); else shrink(el, el.clientWidth);
  });
}

/** Whether what's written in a name's room stands on more than one line. */
function twoLines(el: HTMLElement): boolean {
  const r = document.createRange(); r.selectNodeContents(el);
  const at = [...r.getClientRects()].filter((q) => q.width > 0 && q.height > 0);
  const first = Math.min(...at.map((q) => q.bottom));          // (the span around the words counts as one box of both lines)
  return at.some((q) => q.top > first - 2);
}

/** The tables alone. (A page just opened does this before it's drawn for the first time: its wide tables stood over the edge of their tiles
 *  till the charts had come to rest, 30 December.) */
export function tablesInside(root: ParentNode = document): void {
  root.querySelectorAll<HTMLElement>(".t table").forEach((tb) => {
    const tile = tb.closest(".t");
    if (!tile) return;
    // (two sides that don't fit beside each other stand one under the other in every row, as wide as the longer of them, so they stand under their heading: on two lines by themselves
    // their column kept the room of one line and they stood 39px to the left of it, 31 December)
    if (!tb.classList.contains("stk") && [...tb.querySelectorAll(".badged > span + span:not(.evn):not(.why)")].some((s) => cssRect(s).top > cssRect(s.previousElementSibling!).bottom - 4)) {
      if (!shrunk.has(tb)) { tb.dataset.fitFs = tb.style.fontSize; tb.dataset.fitZoom = tb.style.zoom; shrunk.add(tb); }
      tb.classList.add("stk");
    }
    // (a column whose words go on two lines leaves room beside them: then every column of words stands in the middle under its heading, each line of it, in both halves of a list. The owner, 31 December,
    // of the scores and results: "Doesn't look aligned, center align")
    if (!tb.classList.contains("mid") && [...tb.querySelectorAll<HTMLElement>("td > .evn:not(.in)")].some(twoLines))
      for (const x of tb.closest(".side2")?.querySelectorAll<HTMLElement>("table") ?? [tb]) {
        if (!shrunk.has(x)) { x.dataset.fitFs = x.style.fontSize; x.dataset.fitZoom = x.style.zoom; shrunk.add(x); }
        x.classList.add("mid");
      }
    // (its own box, not only the tile: one of two tables side by side reached over the tile's edge, found on 23 December)
    let box = tb.parentElement;
    while (box && box !== tile && !cssRect(box).width) box = box.parentElement;
    const [l, r] = room(tile), [pl, pr] = box ? room(box) : [l, r], w = cssRect(tb).width, has = Math.min(r - l, pr - pl);
    let now = w;
    if (has > 0 && w > has + 0.5) {
      // (more than a tenth too wide: its long words, a club's whole name most often, go on two lines first; drawn smaller straight away, the logos and the
      // figures of a whole table were hard to see for one long name)
      if (has < w * 0.9 && !tb.classList.contains("wraps")) {
        tb.classList.add("wraps");
        shrunk.add(tb);
        tb.dataset.fitZoom = tb.style.zoom;
        tb.querySelectorAll("td, th").forEach((c) => { if ((c.textContent ?? "").trim().length > 16) c.classList.add("wr"); });
        now = cssRect(tb).width;          // (measured again at once: left for the next frame, every such table stood over its edge for a moment at each fitting, 30 December)
        if (now <= has + 0.5) return;
      }
      if (!shrunk.has(tb)) {
        tb.dataset.fitZoom = tb.style.zoom;
        shrunk.add(tb);
      }
      // (looked at again each time: a browser that rounds its letters to whole pixels can draw the smaller words as wide as before, and a table was left 2 to 4 pixels over its box, 25 December)
      for (let i = 0; i < 6 && now > has + 0.5; i++, now = cssRect(tb).width)
        tb.style.zoom = String(Math.floor(parseFloat(tb.style.zoom || "1") * Math.min(has / now, i ? 0.995 : 1) * 1000) / 1000);
    }
  });
}

/** How often a chart's own width has changed since the page came, and who wants to know: what was fitted at the width before is fitted again. */
export let widths = 0;
export function widthMoved(): void { widths++; window.dispatchEvent(new Event("chart-width")); }

/** Run the fit after each frame until the layout stops moving (a shrink can move what follows it). */
export function settle(done: () => void = () => {}, left = 3): void {
  keepInside();
  requestAnimationFrame(() => (left > 1 ? settle(done, left - 1) : done()));
}

/** From scratch: every size back to the design's, then fitted again (a resize, new data). */
export function refit(done?: () => void): void {
  undo();
  settle(done);
}
