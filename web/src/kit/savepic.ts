// "Save picture": a tile (its title, chart and notes) saved as a PNG, as it looks on the page. The tile is copied with
// every style written onto it, its pictures (team badges, logos) and the site's fonts put inside the copy, drawn into
// an SVG and from there onto a canvas at twice the size, so the picture is sharp and matches the page.

let fonts: Promise<string> | null = null;

import { cssRect, pageZoom } from "../zoom";

const toData = (url: string): Promise<string> =>
  fetch(url).then((r) => r.blob()).then((b) => new Promise<string>((ok, no) => {
    const fr = new FileReader();
    fr.onload = () => ok(String(fr.result));
    fr.onerror = () => no(fr.error);
    fr.readAsDataURL(b);
  }));

/** Every @font-face of the site's own style sheets, with the font files put inside (worked out once). */
function fontRules(): Promise<string> {
  if (fonts) return fonts;
  const jobs: Promise<string>[] = [];
  for (const sheet of Array.from(document.styleSheets)) {
    let rules: CSSRuleList;
    try { rules = sheet.cssRules; } catch { continue; }   // a sheet from elsewhere can't be read
    for (const rule of Array.from(rules)) {
      if (!(rule instanceof CSSFontFaceRule)) continue;
      const css = rule.cssText, m = css.match(/url\(["']?([^"')]+)["']?\)/);
      if (!m) continue;
      const url = new URL(m[1]!, sheet.href ?? location.href).href;
      jobs.push(toData(url).then((d) => css.replace(m[0], `url("${d}")`)).catch(() => ""));
    }
  }
  fonts = Promise.all(jobs).then((r) => r.join("\n"));
  return fonts;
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

/** Whether these words sit on one line on the page. */
const oneLine = (x: Text) => {
  const r = document.createRange();
  r.selectNodeContents(x);
  const b = Array.from(r.getClientRects());
  return b.length > 0 && b.every((q) => Math.abs(q.top - b[0]!.top) < b[0]!.height / 2);
};

/** A copy of `el` with every computed style written onto it (so it looks the same outside the page). */
function copyWithStyles(el: Element): Element {
  const out = el.cloneNode(false) as Element, page = el instanceof HTMLElement;
  if (page || el instanceof SVGElement) {
    const cs = getComputedStyle(el), st = (out as HTMLElement).style;
    write(st, cs);
    if (page && cs.display.endsWith("flex") && cs.flexWrap === "wrap" && inOne(el, cs.flexDirection.startsWith("column"))) st.flexWrap = "nowrap";
  }
  const first = page ? drawn(el, "::before") : null, last = page ? drawn(el, "::after") : null;
  if (first) out.appendChild(first);
  for (const c of Array.from(el.childNodes)) {
    if (c.nodeType === Node.ELEMENT_NODE) {
      if ((c as Element).classList?.contains("savepic")) continue;   // not the button itself
      out.appendChild(copyWithStyles(c as Element));
    } else if (page && c instanceof Text && /\S{2}|\S\s+\S/.test(c.data) && oneLine(c)) {
      // on one line on the page: on one line in the picture, always (the spaces round it stay outside, where the line
      // may still turn)
      const [, before, words, after] = /^(\s*)([\s\S]*?)(\s*)$/.exec(c.data)!, keep = document.createElement("span");
      keep.style.whiteSpace = "nowrap";
      keep.textContent = words!;
      out.append(before!, keep, after!);
    } else out.appendChild(c.cloneNode(true));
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
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${Math.ceil(w * at)}" height="${Math.ceil(h * at)}"><style>${await fontRules()}</style>` +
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
