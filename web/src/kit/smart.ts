// The smart search (your answers of 12 December): built in, no internet, instant. It understands spelling mistakes
// ("trophys"), other words for the same thing ("cups" → trophies, "elo" → ratings), word endings ("bowlers" → bowler)
// and phrases ("best bowler", "start again"), and when nothing matches well it still suggests the closest.

// words that mean the same thing here, each group read as one word
const SAME: string[][] = [
  ["trophy", "cup", "title", "champion", "honour", "honor", "winner", "silverware", "won"],
  ["best", "top", "leader", "most", "highest", "greatest", "leading", "number one"],
  ["bowler", "bowling", "wicket", "spell", "economy", "haul", "fivefor", "five-for"],
  ["batter", "batting", "batsman", "batsmen", "run", "innings", "hitter", "scorer"],
  ["record", "milestone", "landmark", "achievement", "feat"],
  ["rank", "ranking", "rating", "elo", "rated", "strength"],
  ["schedule", "fixture", "upcoming", "next", "program", "programme", "plan"],
  ["calendar", "month", "date", "day"],
  ["compare", "versus", "vs", "against", "head", "comparison", "side by side"],
  ["form", "recent", "streak", "hot", "cold", "lately"],
  ["backup", "restore", "undo", "copy"],
  ["colour", "color", "theme", "dark", "night", "light", "look", "mode", "appearance"],
  ["size", "zoom", "bigger", "smaller", "large", "small", "text"],
  ["delete", "reset", "remove", "wipe", "erase", "clear", "start again", "new career", "fresh"],
  ["team", "side", "club", "country", "nation", "franchise"],
  ["squad", "xi", "lineup", "line-up", "selection", "pick", "picked", "eleven"],
  ["predict", "prediction", "odds", "chance", "probability", "forecast", "win chance"],
  ["partnership", "stand", "pair", "duo"],
  ["potm", "mom", "man of the match", "player of the match"],
  ["chase", "target", "aim", "par", "required", "enough"],
  ["six", "sixes", "boundary", "boundaries", "four", "fours", "hitting"],
  ["debut", "first", "maiden", "rookie", "new"],
  ["hundred", "century", "ton", "100", "fifty", "50"],
  ["season", "year", "yearly"],
  ["history", "era", "over time", "past", "then", "timeline"],
  ["impact", "mvp", "valuable", "influence"],
  ["scout", "scouting", "newcomer", "bring in", "knocking", "replacement", "candidate"],
  ["problem", "error", "bug", "broken", "wrong", "issue", "fix"],
  ["match", "game", "fixture", "scorecard", "result"],
  ["player", "cricketer", "person", "name"],
  ["review", "wrapped", "summary", "awards", "of the year"],
  ["logo", "badge", "crest", "picture", "image", "flag"],
  ["home", "away", "neutral", "venue", "ground"],
  ["help", "guide", "feature", "features", "how", "everything"],
  ["inbox", "message", "news", "alert", "notification"],
  ["luck", "lucky", "unlucky", "fortune"],
  ["data", "check", "duplicate", "same name", "merge", "join", "split", "spelling"],
  ["table", "standings", "points", "ladder", "bracket", "knockout"],
  ["world cup", "wc", "tournament", "icc"],
  ["wtc", "world test championship", "test championship"],
  ["goal", "target", "aim", "objective"],
];
const STOP = new Set(["the", "a", "an", "of", "in", "for", "my", "me", "show", "where", "how", "is", "what", "to", "i", "see", "find",
  "page", "and", "or", "who", "which", "can", "do", "does", "on", "at", "with", "by", "all", "any", "get", "want", "list"]);

/** a word cut to its stem: lower case, plural and -ing / -ed endings off ("bowlers" → "bowler", "batting" → "batt") */
export function stem(w: string): string {
  let s = w.toLowerCase().replace(/[^a-z0-9-]/g, "");
  if (s.length > 4 && s.endsWith("ies")) s = s.slice(0, -3) + "y";
  else if (s.length > 4 && s.endsWith("es") && !s.endsWith("ses")) s = s.slice(0, -2);
  else if (s.length > 3 && s.endsWith("s") && !s.endsWith("ss")) s = s.slice(0, -1);
  if (s.length > 5 && s.endsWith("ing")) s = s.slice(0, -3);
  else if (s.length > 4 && s.endsWith("ed")) s = s.slice(0, -2);
  return s;
}

const GROUP = new Map<string, number>();
const PHRASES: [string, number][] = [];
SAME.forEach((g, i) => g.forEach((w) => { if (w.includes(" ")) PHRASES.push([w, i]); else GROUP.set(stem(w), i); }));

/** how far apart two words are (letters changed, added, dropped or swapped) */
function apart(a: string, b: string, most: number): number {
  if (Math.abs(a.length - b.length) > most) return most + 1;
  const d = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)] as number[]);
  for (let j = 1; j <= b.length; j++) d[0]![j] = j;
  for (let i = 1; i <= a.length; i++) {
    let low = most + 1;
    for (let j = 1; j <= b.length; j++) {
      const c = a[i - 1] === b[j - 1] ? 0 : 1;
      let v = Math.min(d[i - 1]![j]! + 1, d[i]![j - 1]! + 1, d[i - 1]![j - 1]! + c);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) v = Math.min(v, d[i - 2]![j - 2]! + 1);
      d[i]![j] = v;
      low = Math.min(low, v);
    }
    if (low > most) return most + 1;
  }
  return d[a.length]![b.length]!;
}

/** the words of a text, and its meaning groups (a phrase such as "start again" counts as one group) */
function read(text: string): { words: string[]; raw: string[]; groups: Set<number> } {
  const low = ` ${text.toLowerCase().replace(/[^a-z0-9 -]/g, " ").replace(/\s+/g, " ")} `;
  const groups = new Set<number>();
  for (const [p, g] of PHRASES) if (low.includes(` ${p} `)) groups.add(g);
  const raw = low.trim().split(" ").filter((w) => w && !STOP.has(w)), words = raw.map(stem).filter(Boolean);
  for (const w of words) { const g = GROUP.get(w); if (g != null) groups.add(g); }
  return { words, raw, groups };
}

export type Indexed<T> = { item: T; name: ReturnType<typeof read>; rest: ReturnType<typeof read> };

/** made once for a list: each item's name and the rest of its text, read */
export function index<T>(items: T[], name: (x: T) => string, rest: (x: T) => string): Indexed<T>[] {
  return items.map((item) => ({ item, name: read(name(item)), rest: read(rest(item)) }));
}

/** how well one word of the search matches a text: the very word, the start of one, the same meaning, or a near
 *  spelling */
function wordScore(w: string, g: number | undefined, t: ReturnType<typeof read>): number {
  let best = 0;
  for (const x of t.words) {
    if (x === w) return 3;
    if (w.length >= 3 && (x.startsWith(w) || (w.length >= 5 && w.startsWith(x) && x.length >= 4))) best = Math.max(best, 2.4);
    else if (w.length >= 5 && best < 1.6) {   // (a short word spelt one letter off is another word: best, west)
      const most = w.length >= 7 ? 2 : 1;
      if (apart(w, x, most) <= most) best = Math.max(best, 1.6);
    }
  }
  if (g != null && t.groups.has(g)) best = Math.max(best, 1.8);   // (the very word anywhere beats the same meaning in a name)
  return best;
}

/** The items that match a search, best first, each with its score; `closest` when nothing matches well (the best
 *  few anyway, as suggestions). */
export function search<T>(list: Indexed<T>[], query: string, most = 12): { hits: { item: T; score: number }[]; closest: boolean } {
  const q = read(query);
  const words = q.words;
  if (!words.length && !q.groups.size) return { hits: [], closest: false };
  // (a name isn't a word with an ending: "aleis" for Alexis, "fieding" for Fielding, too short to compare once the "s" or the "ing" is off: 25 December)
  const whole = new Map(q.raw.map((r) => [stem(r), r] as const));
  const near = (w: string, t: ReturnType<typeof read>) => { const r = whole.get(w) ?? w, most = r.length >= 7 ? 2 : 1; return r.length >= 5 && t.raw.some((x) => apart(r, x, most) <= most) ? 1.6 : 0; };
  // a phrase of the search ("start again") counts once for its meaning
  // each different word worked out once, however often it's typed, and at most 16 of them (16 December: a long
  // pasted text made the search slow): the score is the same as working out every word one by one
  const phrase = words.length >= 2 && words.length <= 6 ? ` ${words.join(" ")} ` : "";
  const times = new Map<string, number>();
  for (const w of words) if (times.has(w) || times.size < 16) times.set(w, (times.get(w) ?? 0) + 1);
  const scored = list.map((e) => {
    let total = 0, named = 0, missed = 0;
    for (const [w, k] of times) {
      const g = GROUP.get(w);
      const inName = wordScore(w, g, e.name) || near(w, e.name), inRest = wordScore(w, g, e.rest);
      const s = Math.max(inName * 1.4, inRest);
      if (s === 0) missed += k;
      total += s * k;
      named += inName > 0 ? k : 0;
    }
    for (const g of q.groups) if (e.name.groups.has(g) || e.rest.groups.has(g)) total += 1.5;
    const n = Math.max(1, [...times.values()].reduce((a, b) => a + b, 0));
    // the search's words together, in order, as the item says them ("win the toss") beat the same words far apart
    // (18 December: the match plan's "toss" and "went on to win" tied with Bat or bowl first?)
    const together = phrase && (` ${e.name.words.join(" ")} `.includes(phrase) || ` ${e.rest.words.join(" ")} `.includes(phrase)) ? 0.5 : 0;
    // every word matching counts most: a search of three words wants all three
    return { item: e.item, score: total / n - missed * 0.9 + (named === n ? 0.6 : 0) + together };
  }).filter((x) => x.score > 0).sort((a, b) => b.score - a.score);
  const good = scored.filter((x) => x.score >= 1.8);
  return good.length ? { hits: good.slice(0, most), closest: false } : { hits: scored.slice(0, 5), closest: scored.length > 0 };
}

/** A name as it's typed: small letters, no accents, a plain apostrophe. */
const typed = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[’`]/g, "'").toLowerCase();
export type Said<T> = { item: T; all: string; words: string[]; name: string };

/** made once for a list: each item as it's typed (and without its apostrophes too: "dsouza") */
export function saidAs<T>(items: T[], name: (x: T) => string, rest: (x: T) => string): Said<T>[] {
  return items.map((item) => {
    const n = typed(name(item)), bare = n.replace(/'/g, "");
    return { item, name: n, all: `${n} ${bare === n ? "" : bare} ${typed(rest(item))}`, words: [...new Set([...n.split(/[^\p{L}\p{N}']+/u), ...bare.split(/[^\p{L}\p{N}]+/u)])].filter(Boolean) };
  });
}

/** Everything that has every word of the search in it, the ones it names first: the very name, then those with each word as a word of their own, then as the start of one,
 *  then anywhere ("ali": M Ali before A Khalid, who once came first by the alphabet and filled the list; "kent": the county before S Kentridge: 25 December). */
export function direct<T>(list: Said<T>[], query: string, most: number): { hits: T[]; more: number } {
  const q = typed(query).trim(), words = q.split(/\s+/).filter(Boolean);
  const by: T[][] = [[], [], [], []];
  for (const e of list) {
    if (!words.every((w) => e.all.includes(w))) continue;
    by[!words.length || e.name === q ? 0 : words.every((w) => e.words.includes(w)) ? 1 : words.every((w) => e.words.some((x) => x.startsWith(w))) ? 2 : 3]!.push(e.item);
  }
  const all = by.flat();
  return { hits: all.slice(0, most), more: Math.max(0, all.length - most) };
}
