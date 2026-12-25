// Check 71, the search: found.mjs ITEMS.json: is every player, team and competition of a career found by the whole name, by the surname, by an initial with the start of the surname, without the
// apostrophe, and with a slip of the finger (two letters changed over, one left out)? ITEMS.json: what /api/search says. Runs web/src/kit/smart.ts itself:
//   node --experimental-strip-types tools/deepcheck/found.mjs ITEMS.json
import { readFileSync } from "node:fs";
import { direct, index, saidAs, search } from "../../web/src/kit/smart.ts";

const items = JSON.parse(readFileSync(process.argv[2], "utf8")).items;
const said = saidAs(items, (i) => i.label, (i) => i.sub), names = index(items.filter((i) => i.kind !== "match"), (i) => i.label, (i) => i.sub);
const MOST = 40, NEAR = 12;
const look = (q) => { const d = direct(said, q, MOST); return d.hits.length ? { at: d.hits, more: d.more, how: "direct" } : { at: search(names, q, NEAR).hits.map((h) => h.item), more: 0, how: "near" }; };
const bad = {}, n = {};
const ask = (what, q, want, first = false) => {
  n[what] = (n[what] ?? 0) + 1;
  const got = look(q), same = (i) => i.label.replace(/ \([^)]*\)$/, "") === want.label.replace(/ \([^)]*\)$/, "");
  if (/letter|slip/.test(what) && (got.how === "direct" || got.at.some(same))) return;             // (the slip is somebody else's very name; or a list full of players of the same name)
  const k = got.at.indexOf(want);
  if (k < 0 && !(got.more > 0 && what.startsWith("surname")) || first && k > 0 && got.at[0].label.toLowerCase() !== q.toLowerCase()) (bad[what] ??= []).push(`${q} -> ${k < 0 ? "not there" : `number ${k + 1}`} of ${got.at.length}${got.more ? ` and ${got.more} more` : ""} (${got.how}): ${got.at.slice(0, 3).map((i) => i.label).join(", ")}`);
};
const slip = (w, k) => w.slice(0, k) + (w[k + 1] ?? "") + w[k] + w.slice(k + 2);
let long = 0;
for (const i of items) {
  if (i.kind === "match") continue;
  ask("whole name", i.label, i, true);
  if (i.kind !== "player") { ask("whole name, small letters", i.label.toLowerCase(), i, true); const w = i.label.split(" ").sort((a, b) => b.length - a.length)[0]; if (w.length > 5) ask("a slip", i.label.replace(w, slip(w, 2)), i); continue; }
  const bare = i.label.replace(/ \([^)]*\)$/, ""), [first, ...rest] = bare.split(" "), last = rest.join(" ");
  if (!last) continue;
  if (direct(said, last, MOST).more) long++;
  ask("surname", last.toLowerCase(), i);
  ask("initial and the start of the surname", `${first} ${last.slice(0, 5)}`.toLowerCase(), i);
  if (/'/.test(last)) ask("without the apostrophe", bare.replace(/'/g, ""), i);
  const w = last.split(" ").sort((a, b) => b.length - a.length)[0];
  if (w.length >= 6) { ask("two letters changed over", bare.replace(w, slip(w, 2)), i); ask("a letter left out", bare.replace(w, w.slice(0, 3) + w.slice(4)), i); }
}
console.log(JSON.stringify(n), `surnames that need an initial as well: ${long}`);
for (const [k, v] of Object.entries(bad)) { console.log(`${k}: ${v.length} not found`); v.slice(0, 6).forEach((x) => console.log("   ", x)); }
process.exit(Object.keys(bad).length ? 1 : 0);
