// Every word on the site goes through here on its way to the page (React's own jsx, with one thing added): what has to be read in one go is kept on one line. A date came
// apart as "25 Jun / 2030", a season as "2027– / 28", a score as "New Zealand 2– / 1 Sri Lanka", a range as "300– / 349", and a line began with the "·" that ends the word before
// (31 December, on a dozen pages: the owner's pictures). Only the room between two letters is said differently (a space that doesn't break, a joiner that isn't drawn): no
// other element, size or colour. `held` is tried by tests/test_words_held.py, and tests/layout_rules.js looks for anything still coming apart (come).
import { Fragment, jsx as one, jsxs as many } from "react/jsx-runtime";
import type { ElementType, Key } from "react";

export { Fragment };
export type { JSX } from "react/jsx-runtime";

const NB = "\u00a0", WJ = "\u2060";
const MON = "(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec|January|February|March|April|June|July|August|September|October|November|December)";
const RULES: [RegExp, string][] = [
  [new RegExp(`(\\d{1,2}) (${MON}) (\\d{4})\\b`, "g"), `$1${NB}$2${NB}$3`], [new RegExp(`\\b(\\d{1,2}) (${MON})\\b`, "g"), `$1${NB}$2`], [new RegExp(`\\b(${MON}) (\\d{4})\\b`, "g"), `$1${NB}$2`],
  [/(\d[)*]?)([–-])(?=\d)/g, `$1${WJ}$2${WJ}`],                                                  // 2027–28, 2–1, 300–349, 24-13
  [/(\d)-(?=(?:wicket|run|match|ball|over|day|innings|Test)\b)/g, `$1${WJ}-${WJ}`], [/\b([Nn]ot|[Oo]ne|[Aa]ll|[Rr]un)-(?=(?:out|day|round))/g, `$1${WJ}-${WJ}`],
  [/ ([·&|]) (?=\S)/g, `${NB}$1 `],                                                              // the mark ends a line, never begins one
  [/(\d) (?=(?:runs?|wickets?|wkts?|balls?|overs?|pts|points?|inns|innings|matches|games?|months?|days?|years?)\b)/g, `$1${NB}`],
  [/\b(\d+) of (?=\d)/g, `$1${NB}of${NB}`], [/\b(usual|best) (?=[\d+−])/g, `$1${NB}`], [/(\d\*?) (?=(?:Test|ODI|T20I)\b)/g, `$1${NB}`],            // 7 of 10, usual 8.57, 2/81 Test
  [/ (?=\d{1,3}%?[.)]?$)/, NB],                                                                   // ("Shown from / 3.": a number is never a line of its own)
  [/\((\d+) (\w{1,8})\)/g, `($1${NB}$2)`], [/(\d) (?=(?:tied|NR)\b)/g, `$1${NB}`], [/(\btied,) (?=\d)/g, `$1${NB}`],      // (1 tied), (1 tied, 2 NR)
  [/(\S) (?=\((?:\d{1,4}|once|twice|\d+ times)\))/g, `$1${NB}`],                                 // W Anjum (6), N Thakur (once)
  [/\b(Sri|South|West|New|Hong) (?=(?:Lanka|Africa|Indies|Zealand|Kong)\b)/g, `$1${NB}`],
  [/([\u2705\u274c\u231b\u23f3\u26a0\u2b50\u{1f300}-\u{1faff}]\ufe0f?) (?=\S)/gu, `$1${NB}`],    // a symbol and its word
];
const NAME = /\b([A-Z]{1,3}) (?=[A-Z][a-z'’]+)/g, ANY = /[\d·&|]|(?:ot|ne|ll|un)-(?:out|day|round)|[A-Z] [A-Z]|(?:Sri|South|West|New|Hong) |[\u231b-\u2b50\u{1f300}-\u{1faff}]/u;

/** A text with what belongs together held together. A name on its own ("P Scott") may still go on two lines where it's meant to: only among other words is it kept whole. */
export function held(s: string): string {
  if (s.length < 4 || !ANY.test(s)) return s;
  let out = s;
  for (const [find, by] of RULES) out = out.replace(find, by);
  return out.length > 24 ? out.replace(NAME, `$1${NB}`) : out;
}

const LEFT = new Set(["text", "tspan", "title", "option", "textarea", "style", "script", "pre", "code"]);        // (nothing in these is ever broken into lines, or it's typed text)
const num = (x: unknown) => typeof x === "number" || (typeof x === "string" && /\d[)*]?$/.test(x)), starts = (x: unknown) => typeof x === "number" || (typeof x === "string" && /^\d/.test(x));

function words(children: unknown): unknown {
  if (typeof children === "string") return held(children);
  if (!Array.isArray(children)) return children;
  let out: unknown[] | null = null;
  for (let i = 0; i < children.length; i++) {
    const c = children[i] as unknown;
    if (Array.isArray(c)) { const x = words(c); if (x !== c) (out ??= children.slice())[i] = x; continue; }      // (a sentence taken apart at its names: "12 / Dec" in a headline, 31 December)
    if (typeof c !== "string") continue;
    // (the mark between two names that are elements of their own ends the line too: "K Skinner / & / P Donovan")
    if (/^ [·&|] $/.test(c)) { (out ??= children.slice())[i] = `${NB}${c[1]} `; continue; }
    // (a score written in pieces, {won}–{lost}: the dash between two of them)
    const h = (c === "–" || c === "-") && num(children[i - 1]) && starts(children[i + 1]) ? `${WJ}${c}${WJ}` : held(c);
    if (h !== c) (out ??= children.slice())[i] = h;
  }
  return out ?? children;
}

type Props = Record<string, unknown> & { children?: unknown };
const kept = (type: unknown, props: Props): Props => {
  if (props.children == null || (typeof type === "string" ? LEFT.has(type) : type !== Fragment)) return props;
  const c = words(props.children);
  return c === props.children ? props : { ...props, children: c };
};

export const jsx = (type: ElementType, props: Props, key?: Key) => one(type, kept(type, props), key);
export const jsxs = (type: ElementType, props: Props, key?: Key) => many(type, kept(type, props), key);
