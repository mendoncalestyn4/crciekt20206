// How numbers, dates and names are written on the site (as on the old site: en-GB, '–' for nothing).

/** Rounds the way the server does (Python: an exact half goes to the even whole number, so 62.5 is 62 and 63.5 is 64),
 *  so a number worked out on the page and the same number from the server always read the same. */
export const rnd = (v: number) => (v - Math.floor(v) === 0.5 ? (Math.floor(v) % 2 === 0 ? Math.floor(v) : Math.floor(v) + 1) : Math.round(v));
const minus = (v: number, t: string) => (v < 0 && /[1-9]/.test(t) ? "−" : "") + t;                  // (one minus on the whole site, and never on a nought)
export const f0 = (v: number | null | undefined) => (v == null || Number.isNaN(v) ? "–" : minus(v, Math.abs(rnd(v)).toLocaleString("en-GB")));
/** A cell of a table as it's written: 1,995 runs with its comma, a season, a year or a rating (by the column's name) without ("4095" in a player's tables: 30 December). */
export const thou = (v: string | number | null | undefined, head = "") => {
  if (v == null) return "–";
  const s = String(v), m = /^(\d{4,})(\*|\.\d+)?$/.exec(s);
  return m && !/season|year|elo|rating/i.test(head) ? Number(m[1]).toLocaleString("en-GB") + (m[2] ?? "") : s;
};
/** A team rating (Elo): 1394, never "1,394" (one way on the whole site: a figure on a scale, not a count). */
export const elo = (v: number | null | undefined) => (v == null || Number.isNaN(v) ? "–" : String(rnd(v)));
/** `d` decimal places the way the server writes them (an exact half to the even last digit: 30.25 is 30.2, 30.35 is
 *  30.4), where the browser's own way would take every half up. */
export const fx = (v: number, d: number) => {
  const exact = Math.abs(v).toFixed(Math.min(100, d + 30));   // the number's own digits, far enough to see a tie
  const [whole, frac = ""] = exact.split(".");
  if (!/^50*$/.test(frac.slice(d))) return minus(v, Math.abs(v).toFixed(d));
  const cut = d ? `${whole}.${frac.slice(0, d)}` : whole!;
  const odd = Number(cut.slice(-1)) % 2 === 1;
  const out = odd ? (Number(cut) + 10 ** -d).toFixed(d) : cut;
  return minus(v, out);
};
export const f1 = (v: number | null | undefined) => (v == null || Number.isNaN(v) ? "–" : fx(+v, 1));
export const f2 = (v: number | null | undefined) => (v == null || Number.isNaN(v) ? "–" : fx(+v, 2));
/** A gap with its sign: "+3", "−0.4", and plain "0" when it comes to nothing (never "−0" or "+0.0"). */
export const sgn = (v: number, dec = 0) => { const s = fx(Math.abs(v), dec); return Number(s) === 0 ? s : `${v > 0 ? "+" : "−"}${s}`; };
/** A gap from the usual: "+14%", "−3%", and from two and a half times the usual on "6.4×" (nobody can picture "+1013%"): the same rule as the server's (ccstats/stats.py, on_usual). */
export const onUsual = (v: number | null | undefined) => (v == null || Number.isNaN(v) ? "–" : Math.round(v) >= 150 ? `${(1 + v / 100).toLocaleString("en-GB", { minimumFractionDigits: 1, maximumFractionDigits: 1 })}×` : `${sgn(v)}%`);
export const pct = (v: number | null | undefined) => (v == null || Number.isNaN(v) ? "–" : `${f0(v)}%`);

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** '12 Mar' */
export const day = (d: string) => { const [, m, dd] = d.split("-"); return `${+(dd ?? 0)} ${MONTHS[+(m ?? 1) - 1]}`; };
/** Dates on a chart's axis: '12 Mar', or "12 Mar '26" when the chart runs over more than one year. */
export const dayer = (dates: string[]) => {
  const years = new Set(dates.map((d) => d.slice(0, 4)));
  return years.size > 1 ? (d: string) => `${day(d)} ’${d.slice(2, 4)}` : day;
};
/** '12 Mar 2026' */
export const dayY = (d: string) => `${day(d)} ${d.slice(0, 4)}`;
/** 1st, 2nd, 3rd, 11th, 22nd */
export const ord = (n: number) => {
  const s = ["th", "st", "nd", "rd"], v = n % 100;
  return n + (s[(v - 20) % 10] ?? s[v] ?? "th");
};
/** 'a' or 'an' for the word or number that follows, by how it's said (ccstats/stats.a_an): an 8-wicket haul, an
 *  eliminator, a one-day game. */
export const aAn = (word: string | number) => {
  const w = String(word).trim(), digits = /^[\d,]+/.exec(w)?.[0].replace(/,/g, "");
  if (digits) {
    let n = Number(digits);
    while (n >= 1000) n = Math.floor(n / 1000);
    return n === 8 || n === 11 || n === 18 || (n >= 80 && n <= 89) || (n >= 800 && n <= 899) ? "an" : "a";
  }
  const low = w.toLowerCase();
  if (/^(one|once|uni|use|usu|eu|ufo|uk)/.test(low)) return "a";
  if (/^(hour|honest|honour|heir)/.test(low)) return "an";
  return /^[aeiou]/.test(low) ? "an" : "a";
};
/** balls as overs: 51 -> '8.3' */
export const overs = (b: number) => `${Math.floor(b / 6)}${b % 6 ? "." + (b % 6) : ""}`;
export const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
/** A number and the word for what it counts: '1 match', '3 matches', '1,204 runs', '1 fifty', '2 innings' (the same rules
 *  as `counted` on the server). Every counted word on a page goes through it: a one-match career said "1 matches". */
export const plural = (n: number, one: string, many = /(innings|inns|series)$/.test(one) ? one : /[^aeiou]y$/.test(one) ? `${one.slice(0, -1)}ies`
  : /(ch|sh|ss|x)$/.test(one) ? `${one}es` : `${one}s`) => `${n.toLocaleString("en-GB")} ${n === 1 ? one : many}`;
/** The number after "the", "their" or "the last": "3 matches", and of one only "match", never "the last 1 match". */
export const ofThem = (n: number, one: string, many?: string) => (n === 1 ? one : plural(n, one, many));
/** "3 of 5 calls worked", "the one call worked", "no call to judge": how many of a plan's calls did. */
export const calls = (hits: number, judged: number, did: string, didnt: string) => (!judged ? "no call to judge" : judged === 1 ? `the one call ${hits ? did : didnt}` : `${hits.toLocaleString("en-GB")} of ${plural(judged, "call")} ${did}`);
/** A series' score in words, from one side: "won 2–1", "lost 0–3", "drew 1–1"; one that can still be caught is only led. */
/** The share of the matches won, %, out of those won, lost or drawn (a tie or no result is left out): the server's rule (ccstats/stats.py, win_pct) and the only one,
 *  on every page (My team's own season left the draws out, and batting first or chasing counted the washed-out games as not won: until 30 December). */
export const wonPct = (won: number, lost: number, drawn = 0) => (won + lost + drawn ? (won / (won + lost + drawn)) * 100 : null);
/** a record, always in this order: won–lost, or won–drawn–lost when there were draws */
export const wdl = (won: number, drawn: number | null | undefined, lost: number) => (drawn ? `${won}–${drawn}–${lost}` : `${won}–${lost}`);
export const seriesWord = (s: { won: number; lost: number; left?: number }) => `${s.left && s.left >= Math.abs(s.won - s.lost)
  ? (s.won > s.lost ? "lead" : s.won < s.lost ? "trail" : "level") : s.won > s.lost ? "won" : s.won < s.lost ? "lost" : "drew"} ${s.won}–${s.lost}`;
export const initials = (p: string) => p.split(" ").map((x) => x[0] ?? "").join("").slice(0, 2);

// short names: a country's usual three letters, a franchise's initials ('Chennai Super Kings' -> CSK)
const ABBR: Record<string, string> = {
  India: "IND", England: "ENG", Australia: "AUS", Pakistan: "PAK", Bangladesh: "BAN", Ireland: "IRE", Afghanistan: "AFG",
  Zimbabwe: "ZIM", Netherlands: "NED", Scotland: "SCO", Nepal: "NEP", "Sunrisers Hyderabad": "SRH", "Punjab Kings": "PBKS",
  "South Africa": "SA",
};
export const ab = (t: string) => {
  if (ABBR[t]) return ABBR[t];
  const words = t.split(/\s+/).filter((w) => /^[A-Za-z]/.test(w));
  return words.length > 1 ? words.map((w) => w[0]).join("").slice(0, 5).toUpperCase() : t.slice(0, 3).toUpperCase();
};

// (two players of one name are told apart by their team; a long team's name, "H Conway (Trinidad and Tobago Red Force Cricket Club)", took three lines over the row below: its short
// name, the whole of it under the mouse: 25 December)
const APART = /^(.+) \((.{17,})\)$/;
/** A player's name as the site shows it. */
export const nameOf = (p: string) => { const m = APART.exec(p); return m ? `${m[1]} (${ab(m[2]!)})` : p; };
/** '245/6', or '180' when all out */
export const score = (runs: number, wickets: number, allOut: boolean, declared = false) =>
  `${runs}${allOut ? "" : "/" + wickets}${declared ? "d" : ""}`;
/** the format word for a section: 'ODIs' -> 'ODI' */
export const FORMAT: Record<string, string> = { T20Is: "T20I", ODIs: "ODI", Tests: "Test" };
// a competition's short name, for labels in a small space (the full name stays in titles)
const SHORT: Record<string, string> = {
  // every competition in the game, shortened so it still reads (your request of 14 November: "COCD1" said nothing)
  "County Championship": "County", "One-Day Cup": "One-Day Cup", "T20 Blast": "Blast", "The Hundred": "Hundred",
  "Sheffield Shield": "Shield", "Marsh One-Day Cup": "Marsh Cup", "Big Bash League": "Big Bash",
  "Ranji Trophy": "Ranji", "Vijay Hazare Trophy": "Vijay Hazare", "Syed Mushtaq Ali Trophy": "Mushtaq Ali",
  "Indian Premier League": "IPL", "Plunket Shield": "Plunket", "Ford Trophy": "Ford Trophy", "Super Smash": "Super Smash",
  "CSA 4-Day Series": "CSA 4-Day", "CSA One-Day Cup": "CSA One-Day", "CSA T20 Challenge": "CSA T20",
  "CSA T20 Knock-Out": "CSA T20 KO", "SA20": "SA20", "West Indies Championship": "WI 4-Day", "Super50 Cup": "Super50",
  "Caribbean Premier League": "CPL", "Quaid-e-Azam Trophy": "Quaid-e-Azam", "President's Trophy": "President's",
  "Pakistan Cup": "Pakistan Cup", "National T20 Cup": "National T20", "Pakistan Super League": "PSL",
  "National Cricket League": "NCL", "Dhaka Premier Division Cricket League": "Dhaka Premier", "NCL T20": "NCL T20",
  "Bangladesh Premier League": "BPL", "Ahmad Shah Abdali First Class Tournament": "Ahmad Shah Abdali",
  // (the game cuts names at 40 letters)
  "Ghazi Amanullah Khan Regional One Day To": "Ghazi Amanullah", "Shpageeza Cricket League": "Shpageeza", "Major League Cricket": "MLC",
  "World Test Championship Final": "WTC final",
  "Inter-Provincial Championship": "Inter-Pro 4-Day", "Inter-Provincial Cup": "Inter-Pro Cup",
  "Inter-Provincial Trophy": "Inter-Pro T20", "Major League Tournament": "Major League",
  "Major Clubs Limited Over Tournament": "Major Clubs 50", "Major Clubs T20 Tournament": "Major Clubs T20",
  "Lanka Premier League": "LPL", "Logan Cup": "Logan Cup", "Pro50 Championship": "Pro50",
  "Domestic T20 Competition": "Domestic T20", "First-class": "FC", "Tour matches": "Tour",
};
/** the format word for a section ('ODIs' -> 'ODI'), or a competition's short name that still reads
 *  ('County Championship · Division 1' -> 'County D1', 'CSA One-Day Cup · Division 1' -> 'CSA One-Day D1',
 *  'Pakistan Super League' -> 'PSL'); a name the game may have that isn't listed keeps its full name. */
export const fmtOf = (section: string): string => {
  if (FORMAT[section]) return FORMAT[section];
  if (SHORT[section]) return SHORT[section];
  const div = /^(.*) · Division (\d)$/.exec(section);
  if (div) return `${fmtOf(div[1]!)} D${div[2]}`;
  const part = /^(.*) · (.*)$/.exec(section);   // 'Tour matches · First-class' -> 'Tour FC'
  if (part && SHORT[part[1]!]) return `${SHORT[part[1]!]} ${SHORT[part[2]!] ?? part[2]}`;
  return section;
};

/** A whole competition, short ("Tests", "ODIs", "IPL"), where `fmtOf` says one match of it ("TEST v ENG"): a row, a title or a record of many games. */
export const fmtsOf = (section: string): string => (FORMAT[section] ? section : fmtOf(section));

/** A format's games inside a sentence: "Tests", "T20s", "first-class games", "one-day games" (ccstats/stats.py games_of says the same). */
export const gamesOf = (fmt: string): string => (["Test", "ODI", "T20I", "T20"].includes(fmt) ? `${fmt}s` : `${({ "First-class": "first-class", "The Hundred": "Hundred", "List A": "one-day" } as Record<string, string>)[fmt] ?? fmt} games`);

/** Every competition counted together, as a page's address and the pick remembered from page to page say it (the server turns
 *  it into the competitions there are: server/app.py). */
export const OVERALL = "Overall";

/** What every page says on a career with no matches yet (the same words the server uses, server/styleguide.py). */
export const NO_MATCHES = "No matches in this career yet. Play a match in Cricket Captain (with Autosave scorecards on in Options) and this page fills in within about 20 seconds.";

/** One name per stat (your pick of 14 November): every table heading uses the short name here, and the big number
 *  tiles and charts the full words; hovering a short heading anywhere on the site shows what it means. Where batting
 *  and bowling use the same short name for two figures, both meanings are given. tests/test_web.py checks every page's
 *  headings against this list. */
export const STAT_WORDS: Record<string, string> = {
  Mat: "Matches played", Inns: "Innings", NO: "Not outs", Runs: "Runs", HS: "Highest score (* = not out)",
  Avg: "Average: batting, runs per time out; bowling, runs per wicket", BF: "Balls faced",
  SR: "Strike rate: batting, runs per 100 balls; bowling, balls per wicket", "100": "Hundreds", "50": "Fifties (50–99)",
  "0": "Ducks (out for nought)", "4s": "Fours", "6s": "Sixes", Overs: "Overs (six balls; The Hundred's balls are turned into overs)",
  Mdns: "Maidens (printed on longer-format cards)", Dots: "Dot balls (printed on T20 and Hundred cards)",
  Wkts: "Wickets", BBI: "Best bowling in an innings", BBM: "Best bowling in a match", Econ: "Economy: runs per over",
  "4w": "Four wickets in an innings", "4w+": "Four or more wickets in an innings", "5w": "Five or more wickets in an innings",
  "10m": "Ten or more wickets in a match", P: "Played", W: "Won", L: "Lost", D: "Drawn", T: "Tied", NRR: "Net run rate",
  Pts: "Points", "Win %": "Wins out of games played", "Avg score": "Runs per innings (a team's total)", "Runs/wkt": "Runs scored per wicket lost",
  "Conceded/wkt": "Runs conceded per wicket taken", "Run rate": "Runs scored per over",
};
