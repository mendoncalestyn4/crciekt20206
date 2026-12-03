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
