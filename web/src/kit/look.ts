// The chart kit's sizes and colours: the approved word and number scales, and the theme's colours for axes, values,
// my team's bars and everyone else's.
import type { Theme } from "../api";

export const TS = 1.45;   // words: about 45% bigger than the first mock-ups
export const SC = 1.05;   // numbers: about 5% bigger
// chart words and numbers never under 12 pixels on screen at the size picked (the owner, 3 December)
export const floor = () => Math.ceil(12.2 / (parseFloat(getComputedStyle(document.documentElement).zoom) || 1));
export const ts = (px: number) => Math.max(Math.round(px * TS), floor());
export const sc = (px: number) => Math.max(Math.round(px * SC), floor());
/** A size the page's own words have (css: max(var(--fmin), 15px)): what's measured to be placed must be as big as what's drawn. */
export const fl = (px: number) => Math.max(px, floor());
/** How wide a won, lost or drawn lamp stands (styles.css .wl: never under 1.8 times the smallest letters). */
export const lampPx = () => Math.max(29, Math.ceil(floor() * 1.8));
export const NUMF = "Space Grotesk";

export function look(t: Theme) {
  return {
    AX: { axisLabel: { color: t.dim, fontFamily: "Inter", fontSize: ts(11), hideOverlap: true }, axisLine: { lineStyle: { color: t.edge } },
      axisTick: { show: false }, splitLine: { lineStyle: { color: t.split } } },
    VAL: (px: number) => ({ fontFamily: NUMF, fontWeight: 700, fontSize: sc(px), color: t.led }),
    TT: { backgroundColor: t.page, borderColor: t.edge, textStyle: { color: t.ink, fontFamily: "Inter" } },
    MINE: t.led,          // my team in every chart
    OTHER: t.other,       // everyone else
    glow: (colour: string) => (t.glow ? { shadowBlur: 10, shadowColor: colour } : {}),
  };
}
