// The site's size (Settings → Colours → Size; 90% to start) scales the whole page. The browser then measures things in
// screen pixels (getBoundingClientRect, a mouse's clientX) while the page places things in its own pixels, 10% apart at
// 90%: every measurement used to place something goes through here, so a menu opens where you clicked and a chart's
// hover shows the bar under the mouse (found by the size check, 3 December: it showed the bar 10% to the left).

/** The page's scale: 0.9 at 90%, 1 at 100%. */
export function pageZoom(): number {
  const z = parseFloat(getComputedStyle(document.documentElement).zoom || "1");
  return z > 0 ? z : 1;
}

/** An element's box in the page's own pixels (what style.left, style.width and font sizes use). */
export function cssRect(el: Element): { left: number; top: number; right: number; bottom: number; width: number; height: number } {
  const r = el.getBoundingClientRect(), z = pageZoom();
  return { left: r.left / z, top: r.top / z, right: r.right / z, bottom: r.bottom / z, width: r.width / z, height: r.height / z };
}

/** The window's size in the page's own pixels. */
export function viewport(): { width: number; height: number } {
  const z = pageZoom();
  return { width: innerWidth / z, height: innerHeight / z };
}

/** A list that opens under its button stays inside the window: moved left when it would reach past the right edge (the whole page then got wider, with a
 *  scroll bar along the bottom, for as long as it was open). Its place is `left: 0` of what it hangs from. */
export function keepIn(m: HTMLElement | null): void {
  if (!m) return;
  m.style.left = "0px";
  const over = cssRect(m).right - (viewport().width - 26);          // (26: the page's own scroll bar and a little air)
  if (over > 0) m.style.left = `${-Math.ceil(over)}px`;
}

const NARROWEST = 1280;        // the page's own pixels across that every page needs (styles.css: body's min-width; index.html says it too)
let bar = -1;                  // how wide this window's scroll bar is (nothing where it lies over the page)

/** The size picked, or a little smaller in a window too narrow for it (Windows at 150% or 175%, a small laptop): the whole page is always there from side to side,
 *  never a scroll bar along the bottom (25 December, every page looked at in every shape of window). */
export function fitting(z: number): number {
  if (bar < 0) { const d = document.createElement("div"); d.style.cssText = "position:absolute;top:-99px;width:50px;height:50px;overflow:scroll"; document.body.appendChild(d); bar = Math.max(0, d.offsetWidth - d.clientWidth); d.remove(); }
  return Math.min(z, Math.floor(((innerWidth - Math.ceil(bar * 1.01)) / NARROWEST) * 1000) / 1000);
}
