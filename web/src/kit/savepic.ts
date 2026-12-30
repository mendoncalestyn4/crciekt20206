// "Save picture": a tile (its title, chart and notes) saved as a PNG, as it looks on the page. The tile is copied with
// every style written onto it, its pictures (team badges, logos) and the site's fonts put inside the copy, drawn into
// an SVG and from there onto a canvas at twice the size, so the picture is sharp and matches the page.

type Face = { css: string; symbols: boolean; of: string };
let fonts: Promise<Face[]> | null = null;

import { cssRect, pageZoom } from "../zoom";

const toData = (url: string): Promise<string> =>
  fetch(url).then((r) => r.blob()).then((b) => new Promise<string>((ok, no) => {
    const fr = new FileReader();
    fr.onload = () => ok(String(fr.result));
    fr.onerror = () => no(fr.error);
    fr.readAsDataURL(b);
  }));

/** Every @font-face of the site's own style sheets, with the font files put inside (worked out once). */
function faces(): Promise<Face[]> {
  if (fonts) return fonts;
  const jobs: Promise<Face>[] = [], got = new Map<string, Promise<string>>();       // (the symbols are one file for eight faces: read once)
  for (const sheet of Array.from(document.styleSheets)) {
    let rules: CSSRuleList;
    try { rules = sheet.cssRules; } catch { continue; }   // a sheet from elsewhere can't be read
    for (const rule of Array.from(rules)) {
      if (!(rule instanceof CSSFontFaceRule)) continue;
      const css = rule.cssText, m = css.match(/url\(["']?([^"')]+)["']?\)/);
      if (!m) continue;
      const url = new URL(m[1]!, sheet.href ?? location.href).href;
      if (!got.has(url)) got.set(url, toData(url));
      const face = { symbols: /symbols[^/]*$/.test(url), of: faceOf(rule.style.getPropertyValue("font-family"), rule.style.getPropertyValue("font-weight")) };
      jobs.push(got.get(url)!.then((d) => ({ ...face, css: css.replace(m[0], `url("${d}")`) })).catch(() => ({ ...face, css: "" })));
    }
  }
  fonts = Promise.all(jobs);
  return fonts;
}
const faceOf = (family: string, weight: string) => `${family.split(",")[0]!.replace(/["']/g, "").trim()} ${weight}`;
const SYMBOL = /[\u2328\u23e9-\u23ff\u2694-\u27a1\u2b50\ue001-\ue0ff]|[\u{1f000}-\u{1faff}]/u;

/** The faces this copy needs: every one of letters, and the symbols (a file of 165 KB) only for the weights that have one in them. */
async function fontRules(copy: HTMLElement): Promise<string> {
  const all = await faces(), used = new Set<string>(), w = document.createTreeWalker(copy, NodeFilter.SHOW_TEXT);
  for (let n = w.nextNode(); n; n = w.nextNode()) {
    if (!SYMBOL.test(n.nodeValue ?? "")) continue;
    for (let p = n.parentElement as HTMLElement | null; p; p = p.parentElement) if (p.style?.fontFamily) { used.add(faceOf(p.style.fontFamily, p.style.fontWeight || "400")); break; }
  }
  const known = new Set(all.filter((f) => f.symbols).map((f) => f.of)), strange = [...used].some((f) => !known.has(f));      // (a weight no face has: all of them, the browser picks)
  return all.filter((f) => !f.symbols || (used.size && (strange || used.has(f.of)))).map((f) => f.css).join("\n");
}

const write = (to: CSSStyleDeclaration, cs: CSSStyleDeclaration) => {
  for (let i = 0; i < cs.length; i++) {
    const p = cs[i]!;
    let v = cs.getPropertyValue(p);
    // (a line is drawn in whole dots, its part of a dot dropped: a hair more, or 4 dots, written 4.444px at 90%, become 3)
    if (/^(border-.*|outline|column-rule)-width$/.test(p) && v !== "0px" && v.endsWith("px")) v = `${parseFloat(v) + 0.02}px`;
    to.setProperty(p, v, cs.getPropertyPriority(p));
  }
};

/** Whether the pieces of a row (or a column) that may go over to a second one are all in the first. */
const inOne = (el: Element, column: boolean) => {
  const b = Array.from(el.children).map((c) => c.getBoundingClientRect()).filter((r) => r.width > 0);
  return b.every((r, i) => i === 0 || (column ? r.top >= b[i - 1]!.bottom - 1 : r.left >= b[i - 1]!.right - 1));
};

/** What the style sheet draws before or after a piece (the tile's coloured edge, a scoreboard's legs, a battery's tip) as
 *  a piece of its own: a copy has no style sheet, so it would be missing from the picture. */
function drawn(el: Element, which: "::before" | "::after"): Element | null {
  const cs = getComputedStyle(el, which), said = cs.content;
  if (!said || said === "none" || said === "normal" || cs.display === "none") return null;
  const out = document.createElement("span");
  write(out.style, cs);
  out.textContent = said.startsWith('"') ? said.slice(1, -1) : "";
  return out;
}

/** Where the words of one box stand on the page: the last thing put on the line being filled, for each box that holds a run of words. */
type Lines = Map<Element, DOMRect | null>;

/** Whether `r` stands on the same line as what came before it: beside it, after it. (A line that turned starts again further left, or in the next column.) */
const beside = (was: DOMRect, r: DOMRect) => r.left >= was.right - 1 && Math.min(was.bottom, r.bottom) - Math.max(was.top, r.top) > 0.3 * Math.min(was.height, r.height);

/** The box whose lines a word or a picture inside `el` is part of (none for a piece of a flex box, which stands on its own). */
function boxOf(el: Element | null): Element | null {
  let x = el;
  while (x && getComputedStyle(x).display === "inline") x = x.parentElement;
  return x && !/flex|grid/.test(getComputedStyle(x).display) ? x : null;
}

/** The words of one text on the page, a line of the picture for every line of the page: letters come out a hair wider or narrower in a picture, and where a
 *  line turned by that hair a word went to the next one (on Windows, 23 December). So the picture never turns a line by itself: it turns where the page did. */
function wordsOf(c: Text, box: Element | null, lines: Lines): Node[] {
  const out: Node[] = [], all = c.data, range = document.createRange();
  let was = box ? lines.get(box) ?? null : null, line = "", end = 0;
  const put = (from: number, to: number) => {            // a word, or a letter of a word that is itself on two lines ("first-" at the end of one, "class" on the next)
    range.setStart(c, from); range.setEnd(c, to);
    const at = Array.from(range.getClientRects()).filter((r) => r.width > 0), first = at[0], last = at[at.length - 1];
    if (to - from > 1 && at.some((r, i) => i > 0 && !beside(at[i - 1]!, r))) { for (let i = from; i < to; i++) put(i, i + 1); return; }
    line += all.slice(end, from);                      // (the space before it)
    if (first && was && !beside(was, first)) { out.push(document.createTextNode(line), document.createElement("br")); line = ""; }
    line += all.slice(from, to); end = to;
    if (last) was = last;
  };
  for (const m of all.matchAll(/\S+/g)) put(m.index, m.index + m[0].length);
  out.push(document.createTextNode(line + all.slice(end)));
  if (box) lines.set(box, was);
  else if (out.length > 1) { const one = document.createElement("span"); one.append(...out); return [one]; }      // (words straight in a flex box are one piece of it)
  return out;
}

/** The room under a box that comes from the last piece in it, whose own margin goes through the box's bottom edge: a copy has its height written on it, and there it would stop at the edge and be
 *  lost (what came after some scoreboards stood right against them in the picture, 25 December). */
function under(el: Element, cs = getComputedStyle(el)): number {
  const own = parseFloat(cs.marginBottom) || 0;
  if (cs.display !== "block" || parseFloat(cs.paddingBottom) || parseFloat(cs.borderBottomWidth) || cs.overflowY !== "visible") return own;
  const last = Array.from(el.children).reverse().find((c) => { const k = getComputedStyle(c); return k.display !== "none" && k.position !== "absolute" && k.position !== "fixed" && k.float === "none"; });
  if (!last || !/^(block|flex|grid|table|flow-root)$/.test(getComputedStyle(last).display) || Math.abs(last.getBoundingClientRect().bottom - el.getBoundingClientRect().bottom) > 1) return own;
  return Math.max(own, under(last));
}

/** A copy of `el` with every computed style written onto it (so it looks the same outside the page), its lines turning where they turn on the page. */
function copyWithStyles(el: Element, lines: Lines = new Map()): Element {
  const out = el.cloneNode(false) as Element, page = el instanceof HTMLElement;
  let kept = false;                                     // (words whose spaces and lines are already their own: left alone)
  if (page || el instanceof SVGElement) {
    const cs = getComputedStyle(el), st = (out as HTMLElement).style;
    write(st, cs);
    kept = cs.whiteSpace.startsWith("pre") || cs.whiteSpace === "break-spaces";
    if (page && !kept) st.whiteSpace = "nowrap";
    if (page && under(el, cs) > (parseFloat(cs.marginBottom) || 0)) st.marginBottom = `${under(el, cs)}px`;
    if (page && cs.display.endsWith("flex") && cs.flexWrap === "wrap" && inOne(el, cs.flexDirection.startsWith("column"))) st.flexWrap = "nowrap";
  }
  const first = page ? drawn(el, "::before") : null, last = page ? drawn(el, "::after") : null;
  if (first) out.appendChild(first);
  for (const c of Array.from(el.childNodes)) {
    if (c.nodeType === Node.ELEMENT_NODE) {
      if ((c as Element).classList?.contains("savepic")) continue;   // not the button itself
      // a picture, a chip or a badge in a run of words: part of its line, and the line may turn before it
      if (page) {
        const how = getComputedStyle(c as Element).display, whole = how.startsWith("inline-") || how === "inline" && /^(img|svg|canvas)$/i.test((c as Element).tagName);
        const box = whole || c instanceof HTMLBRElement ? boxOf(el) : null, r = (c as Element).getBoundingClientRect(), was = box ? lines.get(box) ?? null : null;
        if (box && c instanceof HTMLBRElement) lines.set(box, null);
        else if (box && r.width > 0) { if (was && !beside(was, r)) out.appendChild(document.createElement("br")); lines.set(box, r); }
      }
      out.appendChild(copyWithStyles(c as Element, lines));
    } else if (page && c instanceof Text && !kept && /\S/.test(c.data)) out.append(...wordsOf(c, boxOf(el), lines));
    else out.appendChild(c.cloneNode(true));
  }
  if (last) out.appendChild(last);
  if (el instanceof HTMLCanvasElement) {   // a canvas copies blank: its picture instead
    const img = document.createElement("img");
    img.src = el.toDataURL("image/png");
    img.setAttribute("style", (out as HTMLElement).getAttribute("style") ?? "");
    return img;
  }
  return out;
}

/** Saves the tile `el` as `name`.png. */
export async function savePicture(el: HTMLElement, name: string): Promise<void> {
  const r = cssRect(el), w = Math.ceil(r.width), h = Math.ceil(r.height);
  // laid out at the very size it has on this screen (the page's size times the screen's own), then drawn at twice the
  // page's own pixels: letters are a hair wider or narrower at another size, so at the site's 90% the copy, laid out
  // at 100%, broke words over two lines in room measured for one ("by 87 / runs": 23 December)
  const at = pageZoom() * (window.devicePixelRatio || 1);
  const copy = copyWithStyles(el) as HTMLElement;
  copy.style.margin = "0";
  // the pictures inside (badges, logos), put in the copy itself: an SVG drawn as a picture loads nothing from outside
  await Promise.all(Array.from(copy.querySelectorAll("img")).map(async (img) => {
    const src = img.getAttribute("src") ?? "";
    if (src && !src.startsWith("data:")) img.setAttribute("src", await toData(src).catch(() => ""));
  }));
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${Math.ceil(w * at)}" height="${Math.ceil(h * at)}"><style>${await fontRules(copy)}</style>` +
    `<foreignObject width="100%" height="100%"><div xmlns="http://www.w3.org/1999/xhtml" style="zoom:${at}">${new XMLSerializer().serializeToString(copy)}</div></foreignObject></svg>`;
  const img = new Image();
  await new Promise<void>((ok, no) => { img.onload = () => ok(); img.onerror = () => no(new Error("The picture couldn't be drawn.")); img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`; });
  const scale = 2, c = document.createElement("canvas");
  c.width = w * scale; c.height = h * scale;
  const g = c.getContext("2d")!;
  g.fillStyle = getComputedStyle(document.body).backgroundColor || "#0e1a3c";
  g.fillRect(0, 0, c.width, c.height);
  g.scale(scale / at, scale / at);
  g.drawImage(img, 0, 0);
  const a = document.createElement("a");
  a.download = `${name}.png`;
  a.href = c.toDataURL("image/png");
  a.click();
}

/** A file name from a tile's title: "Batting first or chasing · ODIs" -> "batting-first-or-chasing-odis". */
export const slugOf = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 80) || "chart";
