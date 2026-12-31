// How wide words are on screen, for the charts that place their own words (so nothing is ever cut or on top of something
// else), and how players are said in a small space.
import { useEffect, useState } from "react";
import { nameOf } from "../format";
import { NUMF } from "./look";

let pen: CanvasRenderingContext2D | null = null, exact: CanvasRenderingContext2D | null = null;
const kept = new Map<string, number>();

/** Some computers' browsers round every letter to whole dots, so a word is drawn up to 5% wider than it's measured at another size (a page at 90% is another size). Words in a drawing never
 *  are: styles.css asks for them exactly (text-rendering: geometricPrecision), and this measures them so ("Wommamowmmwow40", the name over its runs; 30 December). */
export function drawnWidth(words: string, font: string): number {
  if (!exact) { exact = document.createElement("canvas").getContext("2d"); if (exact) exact.textRendering = "geometricPrecision"; }
  if (!exact) return words.length * 8;
  if (exact.font !== font) exact.font = font;
  return exact.measureText(words).width;
}

/** The width of some words, in the page's own pixels, at a size, weight and typeface: the wider of the two ways a browser may draw them (in a drawing, or on the page itself). */
export function wide(words: string, px: number, weight = 600, face = "Inter"): number {
  const key = `${weight} ${px} ${face} ${words}`;
  const was = kept.get(key);
  if (was != null) return was;
  pen ??= document.createElement("canvas").getContext("2d");
  if (!pen) return words.length * px * 0.62;
  pen.font = `${weight} ${px}px '${face}', Inter, sans-serif`;
  const w = Math.max(pen.measureText(words).width, drawnWidth(words, pen.font));
  if (kept.size > 6000) kept.clear();
  // (kept only once the site's own typefaces are in: before that the measure is of another face)
  if (document.fonts?.check?.(`${weight} ${px}px '${face}'`) ?? true) kept.set(key, w);
  return w;
}
/** How wide a name is, as it's shown (a long team behind it is said short), at `px` in the names' own letters, with the spacing names have (styles.css, .pn). */
export const nameWide = (whole: string, px: number) => { const t = nameOf(whole); return wide(t.toUpperCase(), px, 400, "Bebas Neue") + (t.length * 0.045 + (t.split(" ").length - 1) * 0.08) * px; };
/** The room the longest of these names needs at `px`; `most` at the widest. */
export const nameRoom = (names: string[], px: number, most: number) => Math.min(most, Math.ceil(Math.max(0, ...names.map((t) => nameWide(t, px)))) + 5);
/** Where a figure goes beside its bar so that no mark runs through it: the first of `spots` (left edges, px) where it, `need` px wide, crosses none of `marks` and ends
 *  before `end`; the last of them when none does (31 December: the usual's dashed line stood through 71%, 22%, 11 and 12). */
export const clearSpot = (spots: number[], need: number, marks: number[], end: number): number =>
  spots.find((s) => s >= 0 && s + need <= end && marks.every((m) => m < s - 3 || m > s + need + 3)) ?? spots[spots.length - 1]!;
export const numWide = (words: string, px: number) => wide(words, px, 700, NUMF);

/** A name on as many lines as it takes to stand in `most` pixels, broken between its words, never inside one ("Durban's Super Gia / nts" until 25 December). */
export function onLines(name: string, px: number, most: number, face = "Bebas Neue", weight = 400): string[] {
  const out: string[] = [];
  for (const word of name.split(" ")) {
    const last = out[out.length - 1];
    if (last != null && wide(`${last} ${word}`.toUpperCase(), px, weight, face) <= most) out[out.length - 1] = `${last} ${word}`;
    else out.push(word);
  }
  return out;
}

/** Whether a dashed line (at `ref`) would run through the figure standing right of a bar `value` long, on an axis up to
 *  `max`, and the figure fits inside the bar instead. (The plot is taken as 420 pixels: the narrowest these tiles get.) */
export const throughLine = (value: number, ref: number | null | undefined, max: number, words: string, px: number): boolean => {
  if (ref == null || value > ref || max <= 0) return false;
  const w = numWide(words, px), at = (v: number) => (v / max) * 420;
  return at(ref) - at(value) < w + 9 && at(value) > w + 12;
};

const rgb = (hex: string) => [0, 2, 4].map((i) => parseInt(hex.replace("#", "").slice(i, i + 2), 16));
const light = (hex: string) => {
  const c = rgb(hex).map((x) => { const v = x / 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * c[0]! + 0.7152 * c[1]! + 0.0722 * c[2]!;
};
/** The words on a coloured shape: white on a dark colour, dark on a light one (the night look's gold and blue are light). */
export const inkOn = (hex: string): string => { const l = light(hex) + 0.05, white = 1.05 / l; return white >= 4.5 || white >= l / 0.0592 ? "#ffffff" : "#0f1b2d"; };      // (0.0592: the dark ink's own light, and 0.05)
const takesWhite = (hex: string): boolean => 1.05 / (light(hex) + 0.05) >= 3;

/** A colour deep enough for small white words on it (4.5 to 1); a light one that takes dark words stays as it is. */
export function under(hex: string): string {
  if (!takesWhite(hex)) return hex;
  let c = hex;
  for (let i = 1; i <= 20 && 1.05 / (light(c) + 0.05) < 4.5; i++)
    c = `#${rgb(hex).map((v) => Math.round(v * (1 - i / 20)).toString(16).padStart(2, "0")).join("")}`;
  return c;
}

/** Draws again once the site's typefaces are in, so nothing stays placed by another face's widths. */
export function useFonts(): boolean {
  const [ready, setReady] = useState(() => typeof document === "undefined" || document.fonts?.status === "loaded");
  useEffect(() => {
    if (ready) return;
    let on = true;
    void document.fonts?.ready.then(() => { if (on) { kept.clear(); setReady(true); } });
    return () => { on = false; };
  }, [ready]);
  return ready;
}

/** How each player is said where there's little room: the surname, or the full name when two here share it. */
export function shortNames(names: string[]): (name: string) => string {
  const last = (n: string) => n.split(" ").slice(1).join(" ") || n;
  const count = new Map<string, Set<string>>();
  names.forEach((n) => { const s = last(n); count.set(s, (count.get(s) ?? new Set()).add(n)); });
  return (n) => ((count.get(last(n))?.size ?? 1) > 1 ? n : last(n));
}

/** How a stand's batters are said ("≈ A & B", "A with B, C or another", "two of A, B and C"), or one line of it, in its
 *  pieces: each player's name, and the words between them. */
// (never inside a bracket: two players of one name are told apart by their team, "J Khan (Trinidad & Tobago)": 25 December)
const BETWEEN = /(≈ |two of | & | &$| with | with$| or another$| and others$| or |, |,$| and | and$)(?![^()]*\))/;
export const whoParts = (who: string) => who.split(BETWEEN).filter(Boolean).map((x) => ({ x, name: !BETWEEN.test(x) }));
/** "≈ A Sharma & H Gopal" with the names said short: "≈ Sharma & Gopal". */
export const shortWho = (who: string, say: (name: string) => string) => whoParts(who).map(({ x, name }) => (name ? say(x) : x)).join("");
/** The same on two lines, broken after the word between the batters: ["A with", "B or C"]; null when there's nowhere to break. */
export function twoLines(who: string): [string, string] | null {
  const bare = who.replace(/\([^()]*\)/g, (x) => "_".repeat(x.length));       // (the word between the two, not one in a team's name)
  const cut = [" with ", " & ", who.endsWith(" and others") ? ", " : " and "].find((c) => bare.includes(c)), i = cut ? bare.lastIndexOf(cut) : -1;
  return cut && i > 0 ? [who.slice(0, i) + cut.trimEnd(), who.slice(i + cut.length)] : null;
}
