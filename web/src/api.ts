// Questions to the stats server (server/app.py). Every number on the site comes from there: the website never does
// its own cricket maths.

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
  /** Said on the page as it is ("Error: " in front of it is no English). */
  override toString(): string {
    return this.message;
  }
}

/** What's said while the program is closed under an open window. */
export const AWAY = "The Stats Pack isn't running. Open it again and this page carries on by itself.";

/** A question to the server; when nobody is there to answer it, that's said in words. */
async function ask(path: string, how: RequestInit): Promise<Response> {
  try {
    return await fetch(path, how);
  } catch (e) {
    if (e instanceof DOMException && e.name === "AbortError") throw e;
    throw new ApiError(0, AWAY);
  }
}

export async function get<T>(path: string): Promise<T> {
  const r = await ask(path, { headers: { Accept: "application/json" } });
  if (!r.ok) {
    let message = `The server said ${r.status}.`;
    try {
      message = ((await r.json()) as { error?: string }).error ?? message;
    } catch {
      /* not JSON: keep the plain message */
    }
    throw new ApiError(r.status, message);
  }
  return (await r.json()) as T;
}

/** Keep the section, season, team or competition you just picked, so every page opens on it (the old site's
 * remembered picks). `as` renames a page's own key (e.g. Opponent preview's format is a section). */
const KINDS = new Set(["section", "season", "team", "event"]);
export function remember(changes: Record<string, string>, as: Record<string, string> = {}) {
  for (const [k, v] of Object.entries(changes)) {
    const kind = as[k] ?? k;
    if (KINDS.has(kind) && v) void post("/api/remember", { kind, value: v }).catch(() => undefined);
  }
}

export async function post<T>(path: string, body: unknown): Promise<T> {
  const r = await ask(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new ApiError(r.status, ((await r.json().catch(() => ({}))) as { error?: string }).error ?? `The server said ${r.status}.`);
  return (await r.json()) as T;
}

export type Theme = {
  nation: string | null; dark: boolean; glow: boolean;
  page: string; rail: string; rail_ink: string; rail_on: string; rail_on_ink: string; main: string; line: [string, string];
  tile: string; tile2: string; edge: string; deep: string; track: string; meter: string; ppl: string; ppl_edge: string;
  split: string; other: string; ink: string; dim: string; soft: string; blue: string; gold: string; dimn: string;
  win_t: string; loss_t: string; blue_t: string; orange_t: string; warm_t: string; grey_t: string; gold_t: string;      // (the same colours as words: 4.5 to 1 on every ground)
  win: string; loss: string; orange: string; led: string; led_ink: string; warm: string; cream: string; grey: string; violet: string; teal: string;
  /** the always-dark panels (the series on TV, the scoreboards), in the side's own colour */
  tv1: string; tv2: string; tv3: string; board: string;
};

export type Careers = { careers: string[]; current: string | null; folders: string[] };
export type CareerInfo = {
  name: string; matches: number; sections: string[]; seasons: string[]; my_teams: string[]; my_teams_picked: string[];
  folder: string; checked_at: number | null; latest: string | null; teams_asked?: boolean;
};
export type SearchItem = { kind: "player" | "team" | "section" | "match"; value: string; label: string; sub: string };

export type Outcome = "W" | "L" | "D" | "T" | "NR";
export type Innings = { runs: number; wkts: number; all_out: boolean; declared: boolean };
export type Result = {
  id: string; date: string; section: string; event: string; opp: string; outcome: Outcome; result: string; us: string;
  /** how it counts in its series' score: a tie won in the super over is a win there */
  counts?: "W" | "L" | "";
  them: string; no: number | null; of: number | null; series: string; headline: string;
  margin_runs: number | null; margin_wickets: number | null; innings_win: boolean; rain: boolean; batted_first: boolean;
  venue: "home" | "away" | "neutral"; host: string; ours: Innings[]; theirs: Innings[]; pom: string; pom_team: string;
};
export type Record_ = { played: number; won: number; lost: number; drawn: number; other: number };
/** The form line (server/styleguide.py form()): the share of the last n won after each match, and so on. */
export type Form = { n: number; pct: (number | null)[]; best: number | null; worst: number | null;
  trend: { now: number | null; prev: number | null; word: "" | "up" | "down" | "level" } | null;
  groups: { series: string; opp: string; start: number; end: number; won: number; lost: number; left?: number }[]; lines?: Three };
/** A shared piece's three lines under its chart (design/CHART_LINES.md), kept under its own `lines` key. */
export type Three = { is_: string; best: string; best_label?: string; best_id?: string; for_: string };
export type Run = { o: Outcome; start: number; end: number; n: number };
export type Calendar = { year: number; start: string; end: string; results: Result[]; best: number | null;
  months: (Record_ & { year: number; month: number; names: string[]; extra: Result[] })[];
  formats: { section: string; kind: "multi" | "one" | "t20" }[]; streaks: Run[]; lines?: Three; record_lines?: Three; runs_lines?: Three };
export type Venues = { home: Record_; away: Record_; neutral: Record_; nation: boolean;
  hosts: (Record_ & { host: string; venue: "home" | "away" | "neutral"; outcomes: Outcome[] })[]; lines?: Three; /** the same for the list of hosts */ host_lines?: Three; /** few enough at each host to draw every result */ each: boolean;
  /** competition by competition (18C); each match only when there are few enough to draw one by one */
  rows: ({ section: string } & Record<"home" | "away" | "neutral", Record_ & { matches: { id: string; opp: string; outcome: Outcome; date: string; result: string }[] }>)[] };
/** The team talk (41D): their batters and bowlers in form, their stands against every team's, and what to do about it. */
export type TeamTalkT = { batters: { player: string; runs: number; said: string; note: string }[]; bowlers: { player: string; wickets: number; said: string; note: string }[];
  stands: { wicket: number; value: number; said: string; note: string }[]; worst: number | null; so: { k: "bat" | "bowl" | "stand"; text: string }[]; tell: string } & Three;
/** The six best with their last five innings (21E): [runs or wickets, not out, 2 gold / 1 blue / 0]. */
export type HonoursT = { bat: HonoursRow[]; bowl: HonoursRow[]; star: [string, string]; haul: [string, string]; fast: boolean; white: boolean; gold_bat: string; blue_bat: string; gold_bowl: string; tell: string } & Three;
export type HonoursRow = { player: string; runs?: number; wickets?: number; innings: number; average: number | null; rate: number | null; big: number; last: [number, boolean, 0 | 1 | 2][] };
export type Strength = { id: string; date: string; section: string; opp: string; outcome: Outcome; me: number; them: number; gap: number };
export type Brief = { score: number; opp: string; date: string; result: string } | null;
export type BatFirst = { first: { played: number; won: number; lost: number; drawn: number }; chase: { played: number; won: number; lost: number; drawn: number };
  multi: boolean; avg_set?: number | null; lowest_defended?: Brief; highest_lost?: Brief; highest_chased?: Brief; lowest_missed?: Brief };
export type Scores = Record_ & { avg_made: number | null; avg_conceded: number | null; shows?: string; for_?: string; lines?: Three };
export type Winners = { players: { player: string; matches: { id: string; date: string; section: string; opp: string; headline: string; /** "90 and 161", "4 for 28" */ did?: string }[] }[];
  wins: number; others: number; /** the dates need their year (more than one season) */ years?: boolean; shows?: string; for_?: string; line?: string; lines?: Three };
export type BatRow = { player: string; position: number; did_bat: boolean; how_out: string; dismissal: string; runs: number;
  balls: number; fours: number; sixes: number; out: boolean };
export type BowlRow = { player: string; balls: number; maidens: number | null; runs: number; wickets: number; dots: number | null };
export type Card = { innings_no: number; team: string; runs: number; wickets: number; balls: number; overs: string;
  all_out: boolean; declared: boolean; extras: number; bat: BatRow[]; bowl: BowlRow[]; fow: { wicket: number; score: number }[];
  // on the Matches page: as the scorecard prints it
  team_innings?: number; length?: string; total_text?: string; extras_text?: string; followed_on?: boolean;
  counted_in_balls?: boolean; how_fell?: Record<string, number> };
export type Figures = {
  bat: { runs: number; balls: number; fours: number; sixes: number; innings: number; notout: boolean; text: string } | null;
  bowl: { wickets: number; runs: number; balls: number; text: string } | null;
};
export type Pom = Figures & { player: string; team: string; headline: string; report: string };
/** who batted together (ccstats/whobatted.py): `who` "A & B", "≈ A & B" (the most likely pair, `chance` % sure) or "A with B or C" */
export type StandWho = { who?: string; likely?: boolean; chance?: number | null; why?: string };
export type Stand = { innings_no: number; team: string; wicket: number; runs: number; start?: number; end?: number; unbroken: boolean;
  batter1: string; batter2: string } & StandWho;
export type Match = { id: string; date: string; section: string; event: string; home: string; away: string; result: string;
  no: number | null; of: number | null; cards: Card[]; pom: Pom | null; stands: Stand[] };
export type Leader = { player: string; team: string; innings: number; runs?: number; balls: number; average: number | null;
  strike_rate?: number | null; sixes?: number; fours?: number; high_score_text?: string; wickets?: number; economy?: number | null;
  best?: string };
export type Star = {
  player: string; team: string; section: string; season: string; innings: { date: string; opp: string; runs: number; balls: number; out: boolean }[];
  percentiles: Record<string, number>; pool: number; among: string; runs: number; fours: number; sixes: number; from4: number;
  from6: number; running: number; outs: number; how_out: Record<string, number>;
  formats: { section: string; innings: number; runs: number; average: number | null; strike_rate: number | null;
    high_score_text: string; fours: number; sixes: number; hundreds: number; fifties: number; parts?: Parts }[];
  rating: { value: number; rank: number } | null;
};
export type Banner = { section: string; season: string; elo: number | null; moved: number | null; rank: number | null;
  teams: number; record: { played: number; won: number; lost: number; drawn: number; tied: number; no_result: number } };
export type Series = {
  id: string; section: string; team?: string; opp: string;
  story: { headline: string; deck: string; flow: string; won: number; lost: number; opponent: string; complete: boolean;
    results: Outcome[]; player_of_series: { player: string; team: string; runs: number; wickets: number; matches: number } | null };
  matches: Result[]; progress: { won: number; lost: number }[]; decider: boolean; shows?: string; for_?: string; lines?: Three;
  /** the player of each match and what they did ("63 (37)", "56 & 143 · 5 for 61"), and the TV graphic's own three lines */
  stars?: ({ player: string; team: string; text: string } | null)[]; tv?: Three;
  most_runs: { player: string; team: string; runs: number; balls: number; inns: number; outs: number; hs: number; hs_no: boolean }[];
  most_wickets: { player: string; team: string; wickets: number; runs: number; balls: number; economy: number }[];
};
export type Elo = { table: { rank: number; team: string; elo: number; played: number; peak: number }[]; teams: string[];
  snaps: { date: string; elo: Record<string, number>; rank: Record<string, number> }[] };
/** what a player is in a side for: a bowler is said by their bowling alone, a batter by their batting (the owner's rule, ccstats/whatfor.py) */
export type Job = "bat" | "bowl" | "both";
export type SquadRow = { player: string; job?: Job; last5_of?: "runs" | "wickets"; games: number; runs: number; average: number | null; strike_rate: number | null;
  wickets: number; economy: number | null; last5: string; form: string; bowled?: boolean; parts?: Parts };
export type StyleGuide = {
  career: string; matches: number; team: string | null; mine: boolean; section?: string; season?: string; format?: string;
  missing: Record<string, string>;
  banner?: Banner[] | null; results?: Result[] | null; this_season?: Result[] | null;
  form?: Form | null; scores?: Scores | null; bat_first?: BatFirst | null; calendar?: Calendar | null; venues?: Venues | null;
  strength?: Strength[] | null; winners?: Winners | null;
  leaders?: { runs: Leader[]; wickets: Leader[]; sixes: Leader[]; average: Leader[]; strike_rate: Leader[]; economy: Leader[] } | null;
  star?: Star | null; match?: Match | null; match_test?: Match | null; series?: Series | null; elo?: Elo | null;
  ratings?: { bat: { player: string; team: string; batting: number }[]; bowl: { player: string; team: string; bowling: number }[] } | null;
  squad?: SquadRow[] | null;
};

type News = { career: string; records: string[]; alerts?: { kind: string; title: string; text: string }[] };
export type Live = ({ type: "matches"; added: number } & News) | ({ type: "news" } & News)
  | { type: "datacheck"; career: string; message: string } | { type: "problem"; what: string }
  | { type: "failed"; career: string; files: { file: string; reason: string }[] }
  | { type: "checked"; at: number; folders: number }
  /** the first word on every connection: which run of the program it is, and how much news it has had (every other one says how much with it) */
  | { type: "hello"; run: string; news: number };

// ------------------------------------------------------------------ Matches (server/matchpage.py)
export type FinderItem = { id: string; label: string; date: string; home: string; away: string; section: string; event: string; name: string; result: string;
  checked?: boolean };
export type Finder = { section: string; ticked: string[]; name: string; team: string; sections: string[]; teams: string[]; matches: FinderItem[];
  scores?: { results: Result[]; summary: Scores; team: string } | null };
export type BestGame = { id: string; rating: number; rank: number; of: number; home: string; away: string; date: string;
  section: string; event: string; name: string; result: string; why: string; finish: number; twists?: number; comeback: number; stakes: number; show: number; shock?: number };
export type BestGames = { section: string; team: string; rows: BestGame[] };
export type Excitement = { rating: number; rank: number; of: number; why: string; start?: number; finish: number; twists?: number; comeback: number; stakes: number; show: number; shock?: number; whys?: string[]; usual?: number; tenths: number[]; lines?: Three };
/** `v`: the tug of war's number (the win chance of the side batting first; over several days a draw counts half) */
export type WinPoint = { label: string; W: number | null; D: number | null; L: number | null; note: string; v?: number | null; at?: string };
/** one stretch of the match one side won (ccstats/chapters.py): from point `a` to point `b`; `{t}` in the title is `team`, `{x}` the side batting */
export type Chapter = { a: number; b: number; no: number; side: number; gain: string; title: string; team: string; batting: string; words: string;
  before: number; after: number; swing: boolean };
export type WinChance = { none?: string; team1: string; team2: string; multi: boolean; starts: number[]; points: WinPoint[]; chapters?: Chapter[]; shows: string; for_: string;
  is_?: string; best?: string; best_label?: string; best_id?: string };
export type WicketStep = { wicket: number; score: number; start: number; stand: number; unbroken: boolean; batters: string[] } & StandWho;
export type Wickets = { innings: { innings_no: number; team: string; total: string; all_out: boolean; label: string; steps: WicketStep[] }[];
  par: { wicket: number; par: number; innings: number }[] | null; section: string; shows: string; for_: string;
  is_: string; best: string; best_label: string; best_id?: string };
export type PlanReview = { team: string; opp?: string; none?: string; line?: string; hits?: number; judged?: number;
  points?: { what: string; said: string; went: string; mark: string; tip?: string }[] };
export type MatchPage = {
  id: string; kicker: string; name: string; series: string; date: string; section: string; event: string; stage: string;
  home: string; away: string; home_score: string; away_score: string; result: string; player_of_match: string; rain: string; corrected?: string[]; guessed?: string[];
  /** a multi-day game's first-innings lead and what such leads have been worth (round 8, idea 12) */
  lead?: string;
  /** the lines under the charts with both sides' innings beside each other, for the 1st innings and the 2nd */
  two_sides?: Record<string, { face: Three; race: Three; fell: Three }>;
  /** the "checked ✓" mark: every sum on the scorecard checked against the others when it was read */
  checked?: { ok: boolean; problems: string[]; checks: string[]; unclear?: string[] };
  source: string; note: string; match: Match; report: string; excitement: Excitement | null; win: WinChance | null; wickets: Wickets;
  sides: { team: string; best: { player: string; figures: string }[]; worst: { player: string; figures: string }[] }[];
  /** what was behind the result, the batting or the bowling (round 9) */
  blame?: MatchBlame | null;
  /** how the plan went (15 December): the match plan as it was before the match, against what happened */
  plans?: PlanReview[];
  top_scores: { player: string; team: string; score: string; balls: number }[];
  best_bowling: { player: string; team: string; figures: string; overs: string }[];
};

// ------------------------------------------------------------------ My team (server/myteam.py)
export type MarkRow = { player: string; mark: number; rank: number; of: number; games: number; line: string; best: string; best_match: string };
export type Pick = { player: string; role: string; gain: number; clears: boolean; keeper: boolean; spinner: boolean; country: string;
  capped: boolean; shared: boolean; how: string; side: string; where: string; bat: string; bowl: string; raw_bat: string; raw_bowl: string };
export type ScoutingPage = { team: string; sections: { section: string; series: string; advice: Advice[]; none: string;
  /** round 9: what domestic numbers turn into here, and how past call-ups went against what was expected */
  check?: ScoutCheckT | null }[] };
export type SelectionPage = { team: string; rules: string; recall_line?: string; recall_rule?: string; sections: { section: string; matches: number; none: string; changes?: string;
  dropped: { player: string; did: string; date: string; id: string; left_out: string; next_id: string }[]; more_dropped: number;
  kept: { player: string; did: string; date: string; id: string; kept_for: string; next_id: string }[]; more_kept: number;
  /** recalls (round 8, idea 24): brought back after missing 3+ of the side's games, newest first */
  recalls?: { player: string; missed: number; date: string; id: string; did: string; better: "at least" | "below" | "mixed" }[] }[] };
export type Advice = { player: string; role: string; why: string; verdict: string; elsewhere?: string; own: { bat: string; bowl: string; raw_bat: string; raw_bowl: string }; picks: Pick[] };
export type ReportCard = { series: string; label: string; format: string; among: string; section: string; start: string; end: string; players: MarkRow[];
  earlier: { label: string; series: string; format: string; top: { player: string; mark: number }[] }[]; advice: Advice[] };
export type BannerTile = Banner & { position: [string, string, number, number] | null; /** every side rated there, the best first */ ladder: { team: string; elo: number }[] };
export type SeriesItem = { key: string; opp: string; event: string; section: string; start: string; end: string; won: number; lost: number;
  other: number; played: number; tournament: boolean; /** matches still to come */ left?: number };
export type SectionBlock = {
  section: string; season: string; missing: Record<string, string>;
  so_far: { last5: Outcome[]; line: string; card: { subject: string; grade: string; why: string }[] } | null;
  among?: AmongT | null; stood?: LeagueDays | null; squad: (SquadRow & { recent: boolean })[] | null;
  stars: { bat: { player: string; runs: number; average: number | null; form: string }[]; bowl: { player: string; wickets: number; economy: number | null }[] } | null;
  alerts: string[] | null; headlines: string[] | null; milestones: { player: string; chasing: string; needs: string; when: string }[] | null;
  reach?: { player: string; needs: string; record: string; holder: string; now: string }[] | null;
  /** season projections (15 December): your players' runs and wickets at today's rate, while the season is under way */
  projections?: { season: string; left: string; note: string; rows: { player: string; what: string; so_far: number; matches: number; left: number; projected: number;
    record: number; holder: string; beats: boolean; section?: string }[] } | null;
  era?: { text: string; link: string } | null;
  honours?: HonoursT | null;
  how_you_win: { first: { pct: string; won: number; decided: number }; second: { word: string; pct: string; won: number; decided: number }; extra: string;
    /** the winning recipe's top ingredient (round 8, idea 14) */
    recipe?: string } | null;
  /** round 9: the record since the last World Cup (or final) and who has each job; every job against the other sides' */
  since_cup?: SinceCupT | null; xray?: XRayT | null;
  /** several competitions counted together (your rule of 23 December): which, as a title says them, the World Cup (or final) of each, and
   *  any other era under way */
  sections?: string[]; name?: string; since_cups?: (SinceCupT & { section: string })[] | null; more_eras?: { text: string; link: string }[];
  rivals: { rows: { opponent: string; played: number; record: string; win_pct: string; favourite: boolean; bogey: boolean; luck?: LuckMark | null }[];
    next: { team: string; note: string }[] } | null;
  trophies: { section: string; season: string; how: string; runners_up: string }[] | null;
  records: { what: string; detail: string; section?: string }[] | null;
};
export type MyTeam = {
  /** the season at the top: the formats played in it, and the ones ticked (none: every one) */
  /** the season shown, when it's over ("2038–39"); "" while it's still going */
  over?: string; season_formats?: { all: string[]; on: string[] }; ticked?: string[];
  /** the parts still being worked out (a page sent before it's whole: server/progress.py) */
  working?: string[];
  teams: string[]; team: string; mine: boolean; asked?: string; datacheck?: string[]; missing: Record<string, string>; sections?: string[]; section?: string;
  /** your teams are picked but none has a match in the career yet, and why (server/myteam.py waiting) */
  waiting?: { teams: string[]; lines: string[]; matches: number };
  banner?: { tiles: BannerTile[]; caption: string; lines?: Three } | null; ticker?: Result[] | null;
  latest?: { result: Result; kicker: string; name: string; report: string } | null;
  after?: { opponent: string; date: string; lines: { k: string; text: string; up: boolean | null }[]; news: string[];
    form: { player: string; arrow: string; text: string }[]; match_id: string } | null;
  next_up?: { played: number; total: number; next: { what: string; venue: string; when: string; opponent: string;
    chance: { win: number; draw: number | null; lose: number } | null; aim?: string } | null; under_way: string[] } | null;
  report?: ReportCard | null; season?: Calendar | null; boards?: BoardsT | null; forms?: { section: string; results: Result[]; form: Form }[] | null; form_lines?: Three | null; blame?: Blame | null;
  series?: SeriesItem[] | null; tug?: Series | null; venues?: Venues | null; winners?: Winners | null; scores?: Scores | null;
  history?: { season: string; section: string; played: number; won: number; lost: number; drawn: number; tied: number;
    no_result: number; win_pct: number | null; finish: string }[] | null;
  notes?: { id: string; date: string; home: string; away: string; note: string }[] | null;
  on_this_day?: { id: string; date: string; years: number; section: string; opponent: string; outcome: string; result: string; moments: string[] }[] | null;
  block?: SectionBlock | null;
  depth?: Depth | null;
  career?: { matches: number; sections: number; seasons: number; players: number; runs: number; wickets: number; headlines: string[] } | null;
};

// ------------------------------------------------------------------ Players (server/playerpage.py)
/** One bar of a split (a season, home or away...), with what the tooltip adds. */
export type Bar = { label: string; value: number | null; note?: string; n?: number; runs?: number; ref?: number };
/** The player against everyone here, for one band or position; `key`: the band that matters most in this format. */
export type Pair = { label: string; me: number | null; all: number | null; note?: string; key?: boolean };
export type Split = { title?: string; top?: string | null; rows: Bar[]; shows: string; for_: string; luck?: LuckMark | null };
/** Who gets whom out: beside how often it was, how often it would usually have been, and whether each is more than luck. */
export type Duels = Split & { is_?: string; best?: string; best_label?: string; usual?: number[]; lucks?: LuckMark[] };
/** The three lines under a chart (design/CHART_LINES.md), written by the server; `shows` is the older second line. */
export type Lines = { is_?: string; best?: string; best_label?: string; best_id?: string; shows?: string; for_?: string; luck?: LuckMark | null };
export type FormT = { values: number[]; rolling: (number | null)[]; labels: string[]; ids?: string[]; window: number; overall: number | null; shows: string; for_: string;
  /** batting only: each innings' season, and the skyline's own sentence */
  seasons?: string[]; tell?: string };
/** A band of the danger meter: `state` against every batter there (server/playerpage.py _band_states). */
export type Band = Pair & { state: "hot" | "more" | "safer" | "same" | "big" | "small" | "early" };
/** The standard batting or bowling table: `first` is "section" or "season", every other column a number as printed. */
export type RecordTableT = { cols: string[]; first: string; help: Record<string, string>; rows: Record<string, string | number | null>[] };
export type PlayersLanding = {
  players: { player: string; team: string; teams: string[]; matches: number; sections: string[] }[];
  squads: { team: string; section: string; season: string;
    players: { player: string; job?: Job; games: number; runs: number; average: number | null; wickets: number; economy: number | null; bowled?: boolean; parts?: Parts }[] }[];
};
/** Shares of the runs, in points of 100. */
export type Mix = { four: number; six: number; run: number };
export type SeasonRow = { season: string; innings: number; runs: number; outs: number; average: number | null; usual: number | null; stars: number; hundreds: number; fifties: number };
/** How they've been out, each way beside the usual (23A); `state`: more or less than luck would give. */
export type WaysOutT = { rows: { way: string; n: number; share: number; usual: number | null; state: "more" | "less" | "bit_more" | "bit_less" | "same" }[]; n: number; tell: string } & Lines;
/** Four questions about every innings (25E), and who finishes the job (25H). */
export type ConvertT = { rows: { ask: string; what: string; t20: string; least: number | null; could: number; did: number; share: number | null; usual: number | null }[];
  finish: ({ rows: { place: number; player: string; team: string; chances: number; done: number; share: number; usual: number; me: boolean }[]; of: number; least: number;
    start: string; end: string; usual: number; single: boolean; mine: { chances: number; done: number } | null } & Lines) | null } & Lines;
/** A split whose two halves are set against each other (26D): `pair` the two, `ahead` the one with the better average. */
export type MatchUp = Split & { by: "first" | "venue" | "strength" | "outcome"; pair: [string, string]; ahead: string | null; is_?: string; best?: string; best_label?: string };
export type PlaceYear = { season: string; usual: number; dots: { position: number; innings: number; runs: number; outs: number; average: number | null; usual: number | null }[] };
/** The four scoreboards (28E): coming in with the side in trouble, behind, ahead, on top; `means`: what that is in each competition. */
export type WalkInT = { boards: ({ name: string; n: number; average: number | null; usual: number | null; least: number | null; at: string; stars: number; runs: number; outs: number;
    best: { score: string; at: string; opp: string; id: string }; means: { section: string; words: string }[] } | null)[];
  opening: { n: number; runs: number; outs: number; average: number | null; usual: number | null; least: number | null } | null; unknown: number; stars: string; tell: string } & Lines;
/** What each match was worth, told three ways (30E, 30F, 30G): `rows` season by season, `several`: as % of the usual match in the same formats. */
export type StoryLookT = { rows: { season: string; matches: number; won: number; value: number; usual: number; place: number | null; of: number }[]; several: boolean; unit: string; usual: number;
  average: number; matches: number; who: string; here: string; usual_said: string; rank: { tell: string } & Lines;
  acts: ({ top: number; top_said: string; tell: string; acts: { act: "arrival" | "top" | "since"; name: string; seasons: number[]; at_top: number; matches: number; value: number;
    best: { value: number; opp: string; id: string; section: string } }[] } & Lines) | null;
  five?: { tell: string; cards: { id: string; value: number; times: number | null; opp: string; section: string; date: string; did: string; outcome: "W" | "L" | "D"; result: string }[] } & Lines };
/** Every opponent on its shelf (29A) by `ratio`, their average against it over their usual one. */
export type AgainstT = { rows: { team: string; innings: number; runs: number; outs: number; average: number | null; own: number; ratio: number | null; hundreds: number; fifties: number;
    high: number; shelf: number | null }[]; shelves: { name: string; says: string }[]; own: number | null; dec: number; few: number; single: boolean; tell: string } & Lines;
/** The bowler's plan (23D): three stages of an innings, and the way that works on them more than on others. */
export type PlanT = { cards: { name: string; span: string; reached: number; out: number; past: number | null; past_usual: number | null;
    way: { way: string; n: number; share: number; usual: number; real: boolean } | null }[]; tell: string } & Lines;
/** Every situation, every format (28G). */
export type SituationsT = { rows: { section: string; cells: { name: string; n: number; average: number | null; usual: number | null; least: number | null; at: string | null }[] }[]; tell: string } & Lines;
export type Batting = {
  kpis: { innings: number; runs: number; average: number | null; strike_rate: number | null; high_score: string; hundreds: number; fifties: number;
    outs: number; balls: number };
  form: FormT; compare: ({ pool: number; values: Record<string, number> } & Lines) | null;
  /** their own best stretch of innings here (round 9), one for each competition ticked */
  stretch?: BestStretch[];
  /** dry spells (round 8, idea 22; ccstats/dryspells.py) */
  dry?: DrySpell[] | null;
  /** the owner's picks of 23 December (server/playerlook.py): the ground, five ways to go, the seasons, conversion */
  runs_from: { fours: number; sixes: number; running: number; n4: number; n6: number; empty?: boolean; tell?: string; share?: Mix; whole?: Mix; usual?: Mix | null } & Lines;
  seasons: { rows: SeasonRow[]; star: string; tell: string } & Lines; how_out: WaysOutT | null; convert: ConvertT | null;
  danger: { key: string; dismissals: number; rows: Band[]; shows: string; for_: string } | null;
  funnel: { rows: { mark: number; pct: number | null; all_pct: number | null; highlight: boolean }[]; extra: string; shows: string; for_: string } | null;
  season_table: RecordTableT;
  splits: { overall: number | null; stronger: string; rows: MatchUp[] } & Lines;
  positions: { best_position: number | null; is_?: string; best?: string; best_label?: string; best_id?: string; luck?: LuckMark | null; shows: string; for_: string;
    table: { position: number; innings: number; runs: number; not_outs: number; average: number | null; strike_rate: number | null;
      fifties: number; hundreds: number; high: string; all_average: number | null; edge: number | null; best: boolean; small: boolean; parts?: Parts }[];
    /** where they batted season by season, and how it went (27B): `few`, fewer innings than this drawn grey */
    years: PlaceYear[]; few: number } | null;
  came_in: WalkInT & { rescue: { at: string; score: string; balls: number; against: string; date: string; id: string; section: string }[] };
  consistency: { bar: number; past_bar_pct: number | null; single_figures_pct: number | null; golden_ducks: number; conversion_pct: number | null };
  nemesis: Duels | null; streaks: { streak: string; longest: number; current: number }[];
  chasing: { won_innings: number; won_average: number | null; lost_innings: number; lost_average: number | null; not_out_in_wins: number;
    finished?: number; finish_runs?: number } | null;
  /** strike rotation (round 8, idea 4): runs per 100 balls that weren't fours or sixes, against the usual at their position */
  rotation?: { value: number | null; balls: number; runs: number; enough: boolean; min: number; position: number | null;
    usual: number | null; shows: string } | null;
  against: AgainstT;
  /** formats ticked together: the parts shown one block per format (server/playerpage.py _several) */
  each?: Partial<{ [K in "danger" | "funnel" | "consistency" | "streaks"]: Each<NonNullable<Batting[K]>>[] }>;
};
/** One format's own block of a part, when several formats are ticked together. */
export type Each<X> = { section: string; data: X | null; missing?: string };
export type Bowling = {
  kpis: { wickets: number; average: number | null; economy: number | null; strike_rate: number | null; best: string; hauls: number;
    runs: number; balls: number; innings: number };
  now: BowlNowT; series: BowlSeriesT; ways: BowlWaysT | null; cards: BowlSeasonsT; dry?: DrySpell[] | null; stretch?: BestStretch[];
  match_pattern: { none?: string; first: string; second: string; both: string; best: string; shows?: string; for_?: string } | null;
  with_without: { rows: { label: string; spells: number; wickets: number; economy: string; maidens: string; parts?: Parts }[]; shows?: string; for_?: string };
  breakers?: { text: string; for_: string };
  season_table: RecordTableT; quality: Split | null; bunnies: Duels | null; streaks: { streak: string; longest: number; current: number }[];
  splits: { overall: number | null; rows: Split[] };
  each?: Partial<{ [K in "match_pattern" | "with_without" | "streaks"]: Each<NonNullable<Bowling[K]>>[] }>;
};
export type Story = {
  impact: { rows: { label: string; value: number; won: boolean; note: string; id?: string }[]; shows: string; for_: string } | null;
  look?: StoryLookT | null; awards?: AwardsT | null;
  milestones: { unit: string; rows: { milestone: string; took: string; fastest: string; date: string }[] };
  badges: { badge: string; detail: string; id: string; date: string }[];
  firsts: { date: string; what: string; detail: string; id: string; against: string }[];
  fires: { rows: { label: string; times: number; when: string; other: string }[]; none: string };
  quirks: string[];
  compare: { seasons: string[]; per: Record<string, Record<string, { v: number | null; text: string; better: "high" | "low" | null }>> } | null;
  each?: Partial<{ [K in "compare" | "milestones" | "fires"]: Each<NonNullable<Story[K]>>[] }>;
};
export type Bounce = { shown: boolean; poor: number; followed: number; after: string; usual: string; after_avg: number | null;
  usual_avg: number | null; line: string };
/** Their record with the filters ticked: any series and opponents (your request of 1 December). */
export type PlayerFiltered = { player: string; series: string[]; opponents: string[]; matches: number; said: string; none?: string;
  batting?: GridT | null; bowling?: GridT | null; by_series?: GridT; by_opponent?: GridT; games?: GridT };
export type PlayerPage = {
  /** the parts still being worked out (a page sent before it's whole: server/progress.py) */
  working?: string[];
  /** a name not in this career (an old link): said why, and nothing else comes with it */
  absent?: string;
  player: string; teams: string[]; matches: number; missing: Record<string, string>;
  filters?: { series: { key: string; label: string; matches: number }[]; opponents: string[] } | null;
  /** how they do in four situations, each ticked competition on its own (your requests of 1 December) */
  patterns?: { section: string; bat?: GridT; bowl?: GridT; note: string }[] | null;
  card: { job?: Job; matches: number; sections: number; runs: number; best_score: string; wickets: number; best_bowling: string; badges: number;
    last10: number[]; last10_said?: string[]; last10_is?: string; last10_best?: string; last10_for?: string; badge_list: { badge: string; detail: string; times: number }[] } | null;
  bat_table: RecordTableT | null; bowl_table: RecordTableT | null;
  formats: { rows: { section: string; matches: number; runs: number; average: number | null; bat_vs: number | null; strike_rate: number | null;
    sr_vs: number | null; wickets: number; bowl_average: number | null; bowl_vs: number | null; parts?: Parts }[]; tabs: Record<"bat" | "bowl", { best: string[]; shows: string }>; for_: string } | null;
  share: { section: string; season: string; team: string; matches: number; team_matches: number; runs: number; team_runs: number;
    run_share: number | null; wickets: number; team_wickets: number; wicket_share: number | null }[] | null;
  won: { id: string; section: string; opp: string; date: string; headline: string }[] | null;
  winners?: (Winners & { line: string }) | null;
  big?: { none: string; section?: string; rows?: { team: string; big: number; ordinary: number; big_bat: string; ord_bat: string;
    big_bowl: string; ord_bowl: string; big_sr: string; ord_sr: string; big_econ: string; ord_econ: string }[] } | null;
  countries?: (GridT & { nation: boolean; lucks?: { bat: (LuckMark | null)[]; bowl: (LuckMark | null)[] } }) | null;
  bounce?: { bat?: Bounce; bowl?: Bounce } | null;
  marks: { series: string; team: string; label: string; mark: number; rank: number; of: number; line: string; best: string; best_match: string }[] | null;
  journey: { first: string; last: string; team: string; section: string; season: string; matches: number; runs: number; wickets: number }[] | null;
  section: string; season: string; sections: string[]; seasons: string[];
  /** the formats ticked (one, or several counted together); one_length: they are all the same length of game */
  ticked: string[]; one_length?: boolean;
  each?: { bat_innings?: Each<ByInnings>[]; bowl_innings?: Each<ByInnings>[]; profile?: Each<NonNullable<PlayerPage["profile"]>>[] };
  /** where they bat and how much they bowl, and what kind of batter and bowler they are, each with why (15 December) */
  role: { role: string; tags: string[]; usual_position: number | null; more?: { tag: string; why: string }[] } | null;
  tabs: string[]; open: string; batting: Batting | null; bowling: Bowling | null;
  bat_innings?: ByInnings | null; bowl_innings?: ByInnings | null;
  story: Story | null;
  arc?: { lines: { section: string; verdict: "ahead" | "on" | "behind"; text: string }[]; none?: string; for_: string } | null;
  profile?: ({ attributes: Attributes; report: ScoutReport; show: ("bat" | "bowl")[]; other: string } & Lines) | null;
};

// ------------------------------------------------------------------ Innings by innings (ccstats/byinnings.py): sections the tile switches
// between, each a table whose columns say how to show them (n a figure, m a dim figure, d a difference where + is better, x text)
export type InningsMarks = { slot: string; label: string; innings: number; small: boolean; best?: boolean; weakest?: boolean };
export type InningsCol = { k: string; label: string; t: "n" | "m" | "d" | "x"; dec: number; help: string; unit: string };
export type InningsRow = InningsMarks & Record<string, string | number | boolean | null>;
export type InningsView = { key: string; label: string; cols: InningsCol[]; rows: InningsRow[]; total?: Record<string, string | number | null>;
  shows: string; for_: string; parts?: Parts[]; total_parts?: Parts; verdict?: string;
  /** real or luck (round 9): beside the best and the weakest innings the verdict names */
  lucks?: (LuckMark & { what: string })[] };
export type ByInnings = { kind: string; title: string; right: string; views: InningsView[]; rule: string; note: string };

// ------------------------------------------------------------------ Attributes, scout report, squad depth, inbox (ccstats/attributes.py, ccstats/depth.py)
export type Attr = { name: string; score: number | null; text: string };
export type Attributes = { section: string; kind: string; bat: Attr[]; bowl: Attr[]; bat_overall: number | null; bowl_overall: number | null;
  pool: { bat: number; bowl: number }; short: Record<string, string> };
export type ScoutReport = { verdict: string; role?: string; overall?: number; main?: string; strengths: string[]; weaknesses: string[]; notes: string[]; none: string };
export type DepthPlayer = { player: string; starts: boolean; rating: number | null; spinner: boolean; marks: number[]; games: number };
export type Depth = { section: string; series: string; pool?: string; roles: { role: string; usual: number; starters: DepthPlayer[]; backups: DepthPlayer[];
  waiting: { player: string; side: string; gain: number | null; clears: boolean; bat: string; bowl: string; raw_bat: string; raw_bowl: string }[] }[] };
export type InboxMsg = { date: string; kind: "result" | "plan" | "selection" | "struggling" | "knocking" | "milestone"; title: string; body: string; section: string;
  series: string; player: string; match: string };
export type InboxItem = InboxMsg & { id: string; team: string; read: boolean;
  /** before this season (the career's last 12 months), or about a team you haven't played for in it (round 8, idea 15) */
  earlier?: boolean };
export type InboxPage = {
  /** still being worked out for one of your teams (server/progress.py) */
  working?: string[]; teams: string[]; messages: InboxItem[];
  /** this season's unread messages only */
  unread: number;
  /** the date this season's news starts from */
  since?: string };

// ------------------------------------------------------------------ Teams (stage 2)
export type GridT = { cols: string[]; rows: (string | number | null)[][]; num: number[]; hi: boolean[]; links: (string | null)[]; dim?: boolean[]; bold?: number;
  badges?: number[]; parts?: (Parts | null)[];
  /** real or luck (round 9): a mark for each row, in a column of its own at the end */
  luck?: (LuckMark | null)[];
  /** ⭐, 👻 or 🏆 for each row ("" for none), after the name in the first column (or in `mark_col`) */
  marks?: string[]; mark_col?: number;
  /** a column of names (players, pairs) shown with their team's badge: who_teams[i] is row i's team */
  who_col?: number; who_teams?: (string | null)[] };   // badges: the columns that name teams ("India", or "India v Australia"), each shown with its badge
/** The numbers a row's average, strike rate or economy is made from, when the row doesn't show them (web/src/howto.ts):
 *  batting runs, times out, balls faced and innings; bowling runs, balls, wickets and innings; `what` names what the average is
 *  over when it isn't times out ("stands"). */
export type Parts = { runs?: number; outs?: number; bf?: number; inns?: number; what?: string; bruns?: number; bballs?: number; wkts?: number; binns?: number };
export type Noted = { title?: string; right?: string; note?: string; none?: string };
export type NGrid = GridT & Noted;
export type SignedBar = { label: string; value: number; text: string; note?: string };
/** A league's table after every match day (60B, 60D: server/leaguelook.py). `of`: the games each plays; `day`: 1 for the first match day */
export type LeagueDays = { picked: string; group: string; days: string[]; places: number; counts: "point" | "win"; done: boolean; tell: string;
  teams: { team: string; mine: boolean; places: (number | null)[]; points: (number | null)[]; games: { day: number; o: string; id: string; opp: string }[]; of: number }[] } & Three;
export type Explained = { shows: string; for_: string; is_?: string; best?: string; best_label?: string; best_id?: string; luck?: LuckMark | null };
export type TeamChoice = { section: string; matches: number; seasons: string[]; teams: string[]; todo: string[]; neutral: boolean };
export type TeamHead = { none: string; elsewhere?: string[]; kpis?: { k: string; v: string; how?: string }[]; last5?: string[]; runs?: string;
  venue_note?: string; ratings?: string; limited?: boolean };
export type Contribution = { player: string; matches: number; runs: number; run_share: number; wickets: number; wicket_share: number };
/** The team page's picked charts (server/teamlook.py). A place among the sides: "strong" the top third, "weak" the last. */
export type Zone = "strong" | "middle" | "weak" | "";
type Told = Three & { tell: string };
export type AverageT = { one: boolean; sides: number; none?: string; score: [number, number, number]; limits: Record<"strong" | "middle" | "weak", string>;
  /** `usual`: the average side's from the same games; `sides`: every side with its step on the ladder; `above`: how many of them beat the average */
  rows: { id: string; label: string; word: string; mine: string; usual: string; pct: number; says: string; won: "mine" | "usual" | ""; place: number; of: number; zone: Zone; best: { team: string; text: string };
    mine_step: string; above: number; sides: [string, string][] }[];
  tickets: { section: string; label: string; word: string; text: string; place: number; of: number; zone: Zone }[];
  formats: { section: string; kind: string; matches: number; cells: Record<string, { text: string; pct: number; says: string; place: number; of: number; zone: Zone }> }[];
  fight: Told; ladders: Told; board: Told; table?: Three };
export type ExpectedT = { most: number; tell: string; worst: { id: string; text: string } | null; groups: { key: "up" | "down" | "level"; label: string; played: number; won: number; lost: number; drawn: number; other: number; expect: number;
  matches: { id: string; opp: string; outcome: Outcome; date: string; gap: number; win: number; section: string }[]; sides: { opp: string; played: number; won: number; expect: number }[];
  by: { section: string; played: number; won: number; expect: number }[] }[] } & Three;
export type InningsT = { total: number; usual: number; tell: string; rows: { wicket: number; average: number; usual: number; stands: number; best: string; gap: number; tone: "up" | "down" | "";
  pair: { a: string; b: string; runs: number; stands: number; best: string } | null }[] } & Three;
export type ShelvesT = { limits: string[]; even: number; tell: string; rows: { player: string; share: number; shelf: "carried" | "helped" | "seen"; job: string; bat: boolean; did: string; matches: number }[] } & Three;
export type WayT = { id: string; label: string; word: string; mine: string; usual: string; value: number; average: number; pct: number; z: number; plain: boolean; called: string; place: string };
export type IdentityT = { ways: WayT[]; card: WayT[]; matches: number; formats: { section: string; kind: string; matches: number; ways: WayT[]; rest: WayT[] }[]; idcard: Told; bars: Three; styles?: Told };
export type TeamBody = {
  missing: Record<string, string>;
  then_now?: { note: string; blocks: { section: string; none: string; comps: ThenNow[] }[] } | null;
  eras?: { note: string; blocks: { section: string; none: string; eras: Era[]; seasons: NGrid }[] } | null;
  vs_average?: AverageT | null;
  strength?: ExpectedT | null;
  venues?: (Venues & Explained) | null;
  streaks?: ({ results: Result[]; streaks: Run[] } & Explained) | null;
  honours?: HonoursT | null;
  stands?: InningsT | null;
  openers?: GridT | null; collapses?: GridT | null; carry?: (GridT & Explained) | null; usual?: (GridT & Explained & { line?: string }) | null; big_stands?: GridT | null;
  contribution?: (ShelvesT & { shares: Contribution[]; team_runs: number; team_wickets: number }) | null;
  how_they_play?: (IdentityT & { every: boolean }) | null;
  /** the last eleven man by man, when the first three fail, whose batting goes deepest, and the wides and no-balls of every side (69E, F, G, 71A) */
  order?: DeepOrderT | null; fail?: DeepFailT | null; deepest?: DeepestT | null; free?: FreeRunsT | null;
  every_team?: NGrid | null;
  bat_first?: (TossT & { table: NGrid | null }) | null; close?: (NGrid & { games: GridT | null }) | null; start?: NGrid | null; targets?: NGrid | null;
  dominance?: NGrid | null; comebacks?: NGrid | null; chases?: NGrid | null; recipe?: NGrid | null;
  stages?: GridT | null; bounce?: GridT | null; opponents?: GridT | null; fortress?: NGrid | null; revenge?: GridT | null;
  race?: ({ options: string[]; picked: string; none: string } & Partial<Omit<LeagueDays, "picked">>) | null; halves?: GridT | null;
  has_series?: boolean; multi?: boolean; first_blood?: GridT | null; deciders?: GridT | null; second_innings?: GridT | null;
  follow_on?: GridT | null;
  best_xi?: NGrid | null; by_innings_bat?: NGrid | null; by_innings_bowl?: NGrid | null;
  changes?: { right: string; steps: { title: string; ins: GridT; outs: GridT }[]; none: string; note: string } | null;
  results?: GridT | null;
  /** round 9: bat or ball, the map, and every job against the other sides' */
  blame?: Blame | null; map?: WhereMapT | null; xray?: XRayT[] | null;
};
/** section: the competitions ticked ("Tests|ODIs", counted together); name: as the page says them ("Tests + ODIs");
 *  seasons: the competition's own, or April-to-March years when several are ticked; played: the team's competitions. */
export type TeamPage = { choices: TeamChoice[]; played?: string[]; page: { section: string; ticked: string[]; name: string; seasons: string[];
  season: string; team: string; venue: string; tab: string; tabs: string[]; head: TeamHead; body: TeamBody | null } | null };
export type TapeRow = { label: string; a: number; b: number; at: string; bt: string; a_better: boolean; b_better: boolean; edge: number; gap: string };
export type Dot = { player: string; team: string; x: number; y: number; note: string[] };
export type TeamBarRow = { player: string; team: string; value: number; note: string[] };
/** Team against team, the picked charts (server/versuslook.py). */
type WonWay = { won: number; decided: number; lost: number; drawn: number; pct: number | null; every: number | null };
export type TossT = { rows: { section: string; kind: string; first: WonWay; second: WonWay; call: "first" | "second" | "few" | ""; multi: boolean; facts: { label: string; score: number; opp?: string; date?: string; result?: string }[] }[]; tell: string } & Three;
type DuelMan = { player: string; value: number; avg: string; rate: string; sub: string; avg_won: boolean; rate_won: boolean };
export type DuelsT = { bat: [DuelMan | null, DuelMan | null][]; ball: [DuelMan | null, DuelMan | null][]; score_bat: [number, number]; score_ball: [number, number]; one: boolean; fast: boolean;
  heads: { bat: string[]; ball: string[] }; duel: Told; boards: Three };
export type AddedT = { panels: { team: string; kind: "bat" | "ball"; name: string; total: number; rows: { player: string; value: number }[] }[];
  together: { player: string; team: string; bat: number | null; ball: number | null; both: number }[]; best: Told; sum: Told };
export type TvtBody = {
  missing: Record<string, string>;
  tiles?: { team: string; sub: string; figures: { k: string; v: string; up: boolean }[] }[] | null;
  tape?: ({ rows: TapeRow[]; verdict: string } & Explained) | null;
  meetings?: { none: string; line: string; rows: { id: string; date: string; stage: string; match: string; result: string }[] } | null;
  bat_first?: { sides: (TossT & { team: string })[] } | null;
  duels?: DuelsT | null;
  added?: AddedT | null;
};
export type TvtPage = { choices: TeamChoice[]; page: { section: string; ticked: string[]; name: string; seasons: string[]; season: string; teams: string[]; todo: string[]; a: string; b: string;
  others?: string[]; which: string; ground: string; grounds: { key: string; label: string }[]; where_help?: string; info: string; none: string;
  body?: TvtBody } | null };
export type Fig = { k: string; v: string };
export type DangerMan = { player: string; points: number; matches: number; role: "bat" | "bowl" | "both"; line: string;
  innings: { id: string; date: string; opp: string; text: string }[]; spells: { id: string; date: string; opp: string; text: string }[] };
export type HowTheyPlay = { none: string; season?: string; this?: string; last?: string; showing_last?: boolean; matches?: number;
  note?: string; summary?: string; bowling?: string[]; batting?: string[]; parts?: GridT; rules?: string };
/** One venue's lines in the match plan (Home / Away / Neutral, or All). */
export type PlanWhere = { line?: string; lines?: string[]; call?: string; kind?: string; lean?: number; few?: boolean; bat?: string; bowl?: string;
  also?: string; where?: string; games?: number };
type PlanVenues = { none?: string; venues?: Record<string, PlanWhere>; note?: string; kind?: string };
export type LastTime = { label: string; result: string; how: string; games: string[];
  yours: { player: string; mark: number; did: string; games: number; gone: boolean }[];
  theirs: { player: string; mark: number; did: string; games: number }[] };
export type PreviewBody = {
  missing: Record<string, string>; none?: string; how?: HowTheyPlay | null;
  kind?: string; toss?: PlanVenues | null; scores?: PlanVenues | null; their_totals?: PlanVenues | null; venue_avg?: PlanVenues | null;
  key_batters?: { none?: string; key?: GridT; weak?: GridT | null; note?: string } | null;
  three?: StopThreeT | null; made?: MadeHowT | null;
  best_worst?: { none?: string; best_bowl?: GridT | null; weak_bowl?: GridT | null; rest?: GridT | null; note?: string } | null;
  prove?: { none?: string; rows?: GridT | null; note?: string } | null;
  h2h_short?: { none?: string; line?: string; last5?: string[] } | null;
  ideas?: { none?: string; groups?: { title: string; lines: string[]; lucks?: (LuckMark | null)[] }[] } | null;
  series?: { live: boolean; line: string; games: string[]; momentum?: string } | null;
  /** your last games here, plan against what happened (the owner, 18 December) */
  plans_record?: { games: { match_id: string; date: string; opp: string; result: string; hits: number; judged: number; worked: string[]; failed: string[] }[];
    kinds: { what: string; worked: number; failed: number }[]; tips: { what: string; when: string; tip: string }[]; weakest: { what: string; failed: number; of: number; advice: string }[] } | null;
  /** what a first-innings lead has been worth here, multi-day only (round 8, idea 12) */
  lead_worth?: string | null;
  /** the last time you met them here, for picking the side (server/matchplanpage.py; ccstats/preview.last_time) */
  last_time?: LastTime | null;
  suggested?: { none?: string; table?: GridT; new_ball?: string[]; openers?: string[]; note?: string; section?: string;
    /** who comes in for whom, against your last eleven, in words */
    changes?: string;
    /** your chance with this eleven against the one with your last, by where it's played (round 9) */
    chance?: Record<string, { win: number; last: number; moved: number }> | null } | null;
  /** who has come in and who has gone since you last met (round 9) */
  new_faces?: NewFacesT | null;
  danger?: ({ none: string; season?: string; note?: string; men: DangerMan[] } & Partial<Explained>) | null;
  big_players?: ((GridT & Explained & { none: "" }) | { none: string }) | null;
  by_country?: ({ none: string; venues: Record<string, (GridT & { none: ""; place: string }) | { none: string; place: string }> } & Partial<Explained>) | null;
  h2h?: { never: string; other?: string; kpis?: Fig[]; last5?: string[]; how?: string; typical?: string;
    keys?: { title: string; rows: string[][]; dim: boolean[] }[];
    cards?: { id: string; date: string; event: string; sides: { team: string; score: string; top_bat: string; top_bowl: string }[]; potm: string; story: string }[] } | null;
  matchups?: (NGrid | { title: string; none: string })[] | null;
  bat_first?: ((BatFirst & Explained & { who: string; none?: undefined }) | { none: string }) | null;
  where?: ((Venues & Explained & { who: string; none?: undefined }) | { none: string }) | null;
  talk?: TeamTalkT | null; key_wicket?: GridT | null; attack?: NGrid | null; styles?: GridT | null;
  chase?: (NGrid & { extremes: { label: string; text: string; id: string }[] }) | null;
  venues?: Record<string, NGrid> | null; big?: GridT | null; trend?: { last: string[]; line: string } | null;
  ways?: WaysOutUsT | null; aims?: AimsT | null; rings?: PartRingsT | null;
  sbs?: NGrid | null;
  xi?: { title: string; right: string; none: string; bat: GridT | null; bowl: GridT | null; lines: string[]; note?: string } | null;
};
export type PreviewPage = { choices: { section: string; matches: number }[]; section: string; formats: string[]; format: string;
  mine_opts: string[]; mine: string; opp: string; opp_opts: { team: string; label: string }[]; none: string; elsewhere: string[];
  tabs: string[]; tab: string; mine_note?: string; where_note?: string; mu?: boolean; cur?: boolean; htp?: string;
  /** your next match is in a tournament whose hosts you picked (server/previewpage.py _hosted) */
  hosted?: { title: string; lines: string[] } | null;
  head?: { missing: Record<string, string>; kpis: Fig[]; last5: string[]; caption: string; where_default: string;
    predicted?: Record<string, { line: string; steps: GridT; note: string; movers?: { player: string; team: string; points: number }[] }> | null; plan?: string[] | null; plan_lucks?: (LuckMark | null)[] | null;
    form?: { team: string; rows: { player: string; what: string; last: string; line: string; lift: string }[] }[] | null;
    reach?: { player: string; team: string; text: string }[] | null;
    aim?: { none: string; kind: string; note?: string; rests?: string; few?: string; sure?: string;
      venues: Record<string, { line: string; warn?: string; they?: string; meetings?: GridT | null; none?: string; games?: GridT | null }> } | null };
  body?: PreviewBody };

// ------------------------------------------------------------------ Settings → Problems
export type Problem = { id: string; kind: "part" | "server" | "page" | "scorecard" | "number"; where: string; what: string; detail: string;
  career: string; first: string; last: string; count: number };
/** how far the check of the site's own numbers has got (server/numbercheck.py) */
export type NumbersT = { finished: number | null; figures: number; wrong: number; stages: { what: string; at: number; of: number }[] };
export type ProblemsPage = { problems: Problem[]; count: number; report: string; numbers?: NumbersT | null };

type Noneable<X> = X | { none: string };
export type PlannerPage = { choices: TeamChoice[]; section: string; season: string; teams: string[]; team: string; tabs: string[]; tab: string;
  none: string; tip: string;
  body?: { missing: Record<string, string>; none?: string; recent?: boolean;
    qualification?: { events: string[]; event: string; games: number; places: number; default_games: number; default_places: number;
      line: string; table: GridT | null; note: string; none?: string } | null;
    order?: { none: string; top7?: GridT | null; every?: GridT } | null;
    plan?: Noneable<NGrid> | null; knocking?: Noneable<NGrid> | null; batting?: Noneable<GridT> | null; bowling?: Noneable<GridT> | null;
    /** round 9: who bowls when, who is really knocking on the door, the stand to expect of every pair, the XI lab */
    real_plan?: BowlPlan | null; door?: DoorT | null; expected?: PairsT | null; lab?: LabT } };
export type LeaderRow = { player: string; team: string; note: string } & Record<string, string | number>;
export type RivalriesPage = { choices: TeamChoice[]; section: string; ticked: string[]; name: string; none: string; table?: NGrid; pairs: { key: string; label: string }[]; pick: string;
  /** the seasons there are and the ones ticked (none: every one); `gone`: the pair asked for didn't meet in them */
  seasons?: string[]; picked_seasons?: string[]; gone?: string;
  close?: { missing: Record<string, string>; a: string; b: string; runs?: ({ rows: LeaderRow[] } & Explained) | null;
    wickets?: ({ rows: LeaderRow[] } & Explained) | null; meetings?: GridT | null; streak?: { now: string; longest: string; note: string } } };

// ------------------------------------------------------------------ Seasons · Competitions (stage 2)
export type CompGrid = GridT & { note?: string; label?: string; teams?: string[]; heading?: string };
/** Who wins the title, day by day (56F), and one side's road to the trophy (56G): server/racelook.py. */
export type TitleRaceT = Explained & { days: { date: string; games: number; words: Record<string, string[]>; rest: string[]; next: Record<string, string>; others: number }[];
  sides: { team: string; out: number | null; chance: (number | null)[] }[]; champions: string[]; plate: number; what: string; never: string; tell: string };
export type RoadStop = { id: string; date: string; opp: string; o: "W" | "L" | "D" | "T" | "N"; how: string; stage: string; chance: number | null; text: string; moved: number | null; day: number | null };
export type TrophyRoadT = Explained & { team: string; stops: RoadStop[]; state: "won" | "shared" | "out" | "open" | "none"; gone: string; head: string; line: string; champions: string[]; tell: string };
/** A knockout game, the road to the cup (63A) and knockout night (63C): server/cuplook.py. */
export type KoGame = { id: string; date: string; stage: string; result: string; by: string; teams: { team: string; score: string; runs: number; won: boolean }[]; best: string;
  bat: { player: string; team: string; text: string; balls: number } | null; ball: { player: string; team: string; text: string } | null; through: string };
export type CupRoadT = Explained & { final: KoGame | null; nodes: (KoGame & { level: number; side: "l" | "r"; to: string; slot: number })[]; champion: string; shared: string[]; waiting: string[];
  games: number; rest: KoGame[]; tell: string };
export type CupNightT = Explained & { cup: string; cups: { v: string; label: string }[]; event: string; season: string; games: KoGame[]; tell: string };
export type CompRace = { knockouts: boolean; many: boolean; games: number; places: number; extra: number; default_games: number;
  default_places: number; fixed: boolean; default_extra: number; state: string; what: string; teams: string[]; pick: string; groups: CompGrid[];
  title: TitleRaceT | null; road: TrophyRoadT | null; note: string; caption?: string };
/** One tournament (or one series) at a glance (your request of 1 December). */
export type Tour = { word?: string; missing: Record<string, string>; what: string; awards: (GridT & Noted) | null; teams: (GridT & Noted) | null;
  batting: (GridT & Noted) | null; bowling: (GridT & Noted) | null; openers: (GridT & Noted) | null; pairs: (GridT & Noted) | null;
  bowl_pairs: (GridT & Noted) | null };
export type CompPage = { choices: { event: string; matches: number; seasons: string[] }[]; event: string; season: string; none: string;
  tabs?: string[]; tab?: string; tournament?: Tour;
  every?: GridT & { note?: string };
  missing?: Record<string, string>; bilateral?: boolean; race_on?: boolean;
  league?: { title: string; groups: CompGrid[]; note: string } | null;
  knockouts?: { road: CupRoadT | null; beside: KoGame[]; note?: string } | null;
  series?: { table: CompGrid; each: { label: string; team: string; id: string; teams: string; matches: GridT }[] } | null;
  series_pick?: number;
  series_one?: { missing: Record<string, string>; team: string; ladder?: Series | null; xi?: (NGrid & { title: string }) | null; tournament?: Tour | null } | null;
  wtc?: { cycles: { key: string; label: string }[]; cycle: string; tables: Record<string, CompGrid>; note: string } | null;
  race?: { missing: Record<string, string>; race?: CompRace | null };
  hosts?: Hosts | null };
/** A tournament played with no home side, and who hosted it (server/comppage.py hosts_part; ccstats/hosts.py). */
export type Hosts = { competition: string; year: number; hosts: string[]; teams: string[]; others: string[]; max: number;
  record: GridT | null; line: string };

// ------------------------------------------------------------------ Seasons · Season (stage 2)
export type CalChip = { kind: "W" | "L" | "D" | "T" | "NR" | "UP" | "N"; text: string; tip: string; id: string | null; opp?: string; code?: string;
  long?: string; event?: string; games?: { id: string; text: string; result: string }[] };
export type CalMonth = { key: string; year: number; month: number; name: string; first: number; days_in: number;
  days: Record<string, CalChip[]>; notes: { kind: "played" | "tocome"; text: string }[]; won: number; drawn?: number; lost: number; played: number;
  /** each series or tournament of the month added up */
  foot?: { opp: string; comp: string; name: string; code: string; won: number; drawn: number; lost: number; other: number }[];
  /** series and tournaments of the schedule in this month, without dates yet */
  coming?: { opp: string; name: string; where: string; n: number; text: string }[];
  extra?: CalChip[]; mark?: string; best?: boolean };
export type CalBar = { when: string; played: number; left?: number; won?: number; drawn?: number; lost?: number; other?: number;
  sections: { section: string; kind: string; played: number; won?: number; drawn?: number; lost?: number; other?: number }[] };
/** When it says 70%, is it 70%? and the biggest surprises (server/fixturespage.py _predictions). */
export type HowSureT = { options: string[]; ticked: string[]; team: string; games: number; tell: string; summary: string; table: GridT; lines: Three; shock: Three | null;
  groups: { lo: number; hi: number; name: string; games: number; right: number; said: number; did: number; wobble: number; tone: "fair" | "off" | "wrong" }[];
  wrong: { id: string; date: string; section: string; opp: string; mine: number; won: boolean }[] };
/** The poster of a season (server/seasonlook.py). */
type PosterRecord = { played: number; won: number; drawn: number; lost: number; tied: number; no_result: number; win_pct: number | null };
export type PosterT = { title: string; team: string; record: PosterRecord; star: { player: string; line: string; more: string; points: string } | null; star_name: string; game_name: string;
  cards: { key: string; name: string; big: string; who: string; sub: string; id: string | null; player: boolean; /** in the row of its own at the foot */ foot: boolean }[]; matches: { id: string; opp: string; o: Outcome; date: string }[]; sides: { opp: string; played: number; won: number }[];
  game: { title: string; why: string; rank: string; rating: string; id: string } | null;
  panels: { section: string; kind: string; record: PosterRecord; player: string; line: string; rows: { name: string; player: string; big: string; id?: string | null }[] }[] };
export type SeasonPage = { teams: string[]; team: string; tabs: string[]; tab: string; none: string; options?: string[]; ticked?: string[];
  ranks?: { season: string; note?: string; rows: { section: string; teams: number; matches: number; runs: number; wickets: number;
    runs_rank: number; wickets_rank: number; runs_top: string; wickets_top: string }[] };
  calendar?: { view: "season" | "month"; seasons: { key: string; label: string }[]; season: string; months: { key: string; label: string }[];
    month: string; today: string; grid: CalMonth[]; bar?: CalBar; caption?: string; shows?: string; for_?: string; none?: string; is_?: string; best?: string; best_label?: string; best_id?: string;
    options?: string[]; ticked?: string[] };
  series?: { none: string; live: (GridT & { note?: string; momentum?: string[] }) | null; done: GridT | null; note?: string; tugs?: (Series & { title: string })[] };
  progress?: { none: string; rows: { name: string; event: string; season: string; played: string; pct: number | null; stage: string; leader: string }[]; note?: string } };

// ------------------------------------------------------------------ Seasons · Season review and Honours (stage 2)
export type XiGrid = (GridT & { title: string; note?: string }) | { title: string; none: string };
export type ReviewPage = { choices: { key: string; section: string; season: string; label: string }[]; pick: string; section: string;
  season: string; none: string; wrapped?: { missing: Record<string, string>; wrapped?: Wrap | null };
  winners?: { missing: Record<string, string>; winners?: (Winners & { team: string; yours: boolean }) | null };
  year?: { missing: Record<string, string>; year?: { title: string; counts: { label: string; value: number }[]; cricketer: GridT | null;
    formats: { format: string; matches: number; player: GridT | null; most: string; xi: XiGrid }[]; note: string } | null };
  season_review?: { missing: Record<string, string>; review?: { title: string; complete: boolean; matches: number; champion: string;
    champions: { team: string; how: string; runners_up: string; section: string }[]; final: { id: string; teams: string; result: string; pom: string } | null;
    leaders: GridT | null; xi: XiGrid; best: GridT | null; upset: { id: string; text: string; why: string } | "";
    records: (GridT & { note?: string }) | null; records_none: string;
    report_cards: { team: string; card: { subject: string; grade: string; why: string }[] }[] } | null };
  mvp?: { missing: Record<string, string>; mvp?: { points: "impact" | "ipl"; choose: boolean; none?: string; board?: MvpBoardT; three?: MvpThreeT; note: string } | null } };
/** The most valuable players: the board (64A), and the best with the bat, the ball and both (64B): server/mvplook.py. */
export type MvpRow = { player: string; team: string; matches: number; batting: number; bowling: number; points: number; per: number };
export type MvpBoardT = Explained & { rows: MvpRow[]; tell: string };
export type MvpThreeT = Explained & { bat: MvpRow[]; ball: MvpRow[]; both: MvpRow[]; tell: string };
export type WrapSlide = { key: string; kicker: string; head: string; big: string; unit: string; lines: string[]; id: string | null };
/** `comps`: the competitions the team played in what's picked (`view`: the season, the whole April-to-March season, the career) */
export type Wrap = { none: string; comps: string[]; ticked: string[]; teams: string[]; team: string; section?: string; season?: string;
  slides?: WrapSlide[]; poster?: PosterT | Record<string, never>; note?: string; view: string; views: { v: string; label: string }[] };
export type HonoursPage = { tabs: string[]; tab: string; none: string; boards?: (GridT & { title: string })[]; note?: string;
  cabinet?: GridT | null; cabinet_none?: string;
  /** which teams' titles (your answer of 12 December): All, International, Franchise, Domestic, then the competitions ticked */
  groups?: string[]; group?: string; comps?: string[]; ticked?: string[] };

/** Seasons · Series marks (15 December) */
export type SeriesMarkRow = { player: string; mark: number; said: string; games: number; line: string; best: string; best_match: string; rank: number; of: number };
export type SeriesMarksPage = { groups: string[]; group: string; comps: string[]; ticked: string[]; series: { v: string; label: string; mine: boolean }[];
  pick: string; none: string; body?: { label: string; format: string; start: string; end: string; note: string;
    sides: { team: string; mine: boolean; label: string; rows: SeriesMarkRow[] }[];
    team: { player: string; team: string; role: string; said: string; line: string }[];
    improved: { player: string; team: string; rise: number; now: string; before: string; before_label: string } | null } };

// ---------------------------------------------------------------- stage 3: Leaders and records
export type SbsBar = { player: string; team: string; value: number; text: string; hi: boolean; sub?: string; id?: string;
  /** Stat by stat only: the place (level ones share it), how far behind the leader, and the podium's own line */
  place?: number; behind?: string; line?: string; badge?: string | null };
/** Every team's place by rating at the end of each season (server/leaderspage.py _rank_race) */
export type RankRaceT = { labels: string[]; by: "season" | "day"; of: number;
  teams: { team: string; ranks: (number | null)[]; ratings: (number | null)[]; mine: boolean; follow: boolean }[] } & Explained;
/** The Insights, Analytics and Stories pages' picked charts (server/insightlook.py, 23 December). */
export type GoalsT = { boards: { key: string; name: string; says: string; rows: { section: string; kind: string; value: number; beyond: boolean; text: string }[]; others: { section: string; value: number; beyond: boolean; text: string }[] }[]; tell: string; note: string } & Three;
export type HomeBoardsT = { boards: { name: string; kind: string; home: number; away: number; says: string; tone: "" | "home" | "away"; rpw: string; level: number; drawn: boolean }[];
  lines: { name: string; home: number; away: number; says: string; tone: "" | "home" | "away" }[]; tell: string } & Three;
/** won, drawn, lost */
export type WDL = [number, number, number];
/** won, drawn, lost, tied */
export type WDLT = [number, number, number, number];
export type HomeSidesT = { rows: { team: string; home: number; away: number; gap: number; says: string; tone: "" | "home" | "away"; sure: boolean; mine: boolean; hr: WDL; ar: WDL }[]; tell: string; few: number; least: number } & Three;
export type OwnHomeT = { teams: string[]; team: string; none?: string; home?: WDLT; away?: WDLT; home_pct?: string; away_pct?: string; rows: { opp: string; h: WDLT; a: WDLT }[]; tell?: string } & Partial<Three>;
export type WallT = { cards: { id: string; label: string; dec: number; points: { season: string; v: number; text: string; matches: number }[]; low: number; high: number; way: -1 | 0 | 1; says: string }[]; tell: string; span: string };
export type ThenT = { cards: { id: string; label: string; a: string; b: string; change: string; way: -1 | 0 | 1; says: string; was: string; now: string }[]; tell: string };
export type WearT = { rows: { no: number; value: string; change: number; n: number; total: number; out: number }[]; several: boolean; tell: string };
export type ChasedT = { rows: { band: string; won: number; other: number; lost: number; played: number; pct: number }[]; drawn: boolean; tell: string } & Three;
export type WinsT = { names: string[]; cols: { section: string; name: string; kind: string; cells: Record<string, number>; best: string }[]; more: number; tell: string } & Three;
export type ParT = { boards: { section: string; kind: string; rows: { player: string; team: string; above: number; pct: number; runs: number; mine: boolean; twice: boolean }[] }[]; tell: string };
export type AnswersT = { wins: { name: string; value: number }[]; luck: { team: string; won: number; due: number; luck: number }[]; par: { player: string; team: string; runs: number; due: number; above: number }[]; several: boolean; tell: string };
export type LeansT = { none?: string; cards?: { team: string; player: string; share: number; innings: number; good: string | null; goods: number; bad: string | null; bads: number; mine: boolean }[]; fires?: string; fails?: string; several?: boolean; tell?: string; right?: string;
  side?: { team: string; right: string; even: number; tell: string; cols: { section: string; kind: string; rows: { player: string; share: number; innings: number; says: string }[] }[] } & Three } & Partial<Three>;
/** Insights: a side up close and a player up close (server/upclose.py), the charts picked for analysis on 23 December. */
export type OneMatch = { id: string; opp: string; o: Outcome; section: string; date: string };
export type ChainsT = { rows: { o: "W" | "L"; n: number; start: string; end: string; matches: OneMatch[]; by: (OneMatch & { headline: string; result: string }) | null }[]; of: number; tell: string } & Three;
export type NextT = { sides: { o: "W" | "L"; title: string; n: number; tied: number; same: number; pct: number | null; says: string; matches: OneMatch[]; tally: WDL; lasted: number[] }[]; tell: string } & Three;
export type HeroesT = { players: { player: string; n: number; did: string[] }[]; more: number; rest: number; heroes: number; wins: number; others: number; each: boolean; even: number; top: number; tell: string } & Three;
export type PlacesT = { cards: { section: string; kind: string; place: number; of: number; rows: { season: string; place: number | null; of: number }[]; above: { team: string; points: number } | null; below: { team: string; points: number } | null }[]; tell: string } & Three;
export type TwoSeasonsT = { now: string; before: string; parts: { what: string; rows: { player: string; now: number; before: number; innings: number; innings_before: number; change: number; new: boolean }[] }[]; tell: string } & Three;
export type StepsT = { rows: { position: number; share: number; usual: number; innings: number; says: string }[]; groups: { name: string; start: number; end: number; share: number; usual: number }[]; tell: string } & Three;
/** The rankings' picked charts (59B, 59D, 67A-C, 68A, 68C, 73B, 73D: server/ranklook.py). */
export type RankRow10 = { rank: number; player: string; team: string; value: number; text: string; move: string; peak: number; peak_text: string; when: string; at_best: boolean; mine: boolean };
export type RankTen = { rows: RankRow10[]; tell: string } & Three;
export type AmongT = { halves: { what: string; name: string; rows: (Partial<RankRow10> & { player: string; team: string; value: number; text: string; mine: boolean; would?: number; needs?: string })[]; ranked: string[]; near: string[] }[]; tell: string } & Three;
export type RaceT = { days: string[]; of: number; lanes: number; more: boolean; players: { player: string; team: string; ranks: (number | null)[]; now: number | null; rating: string }[]; tell: string } & Three;
export type CardsT = { rows: { player: string; team: string; rank: number | null; rating: string; change: number; since: string; single: boolean; last: string; points: [string, number][]; best: string; best_at: number; best_day: string; best_now: boolean }[]; tell: string } & Three;
export type ThronesT = { reigns: { players: string[]; team: string; matches: number; start: string; to: string }[]; people: { player: string; team: string; matches: number; reigns: number; now: number | null }[]; total: number; held: boolean; tell: string } & Three;
export type PeaksT = { rows: { rank: number; player: string; team: string; value: number; text: string; when: string; now: number | null; now_text: string }[]; tell: string; podium: string; podium_lines: Three } & Three;
export type StrengthT = { rows: { rank: number; team: string; elo: number; peak: number; at_peak: boolean; played: number; road: number[]; last: Outcome[]; ids: string[]; mine: boolean; follow: boolean }[]; own: string | null; low: number; high: number; games: number; tell: string } & Three;
export type ChanceT = { sections: { section: string; rows: { team: string; pct: number; elo: number; rank: number }[]; elo: number; rank: number; of: number; harder: number; level: number }[]; tell: string } & Three;
/** The season's boards and the road ahead (57A, 57C, 58A, 58D: server/seasonboards.py). */
export type Won = { won: number; drawn: number; lost: number; tied: number; no_result: number; other: number; played: number; pct: number | null; said: string };
export type BoardsT = Won & { rows: (Won & { section: string; left: number; last: Won | null })[]; last: Won | null; label: string; before: string; left: number; tell: string };
export type BallsT = { rows: (Won & { name: string; balls: { o: string; opp: string; section: string; id?: string; date?: string; win?: number }[] })[]; every: boolean; now: Won & { name: string }; head: { said: string } | null; left: number; more: number; tell: string } & Three;
export type RoadSeries = { opponent: string; name: string; games: string; n: number; format: string; when: string; month: string; win: number; draw: number; lose: number; level: "easy" | "even" | "hard"; known: boolean; expect: number };
export type RoadT = { months: { key: string; name: string; year: number; games: number; series: RoadSeries[] }[]; now: string; other: number; heading: string; low: number; high: number; tell: string; drawn: boolean };
export type LeftT = { boxes: { level: "easy" | "even" | "hard"; name: string; what: string; n: number; rows: RoadSeries[]; expect: number }[]; n: number; season: string; tell: string } & Three;
// How a side's batters get out and where its runs come from (65A, 65B, 66K, 66L, 66H, 66I: the owner's picks of 30 December). Shares are as printed (%).
export type WaysOutUsT = { rows: { way: string; n: number; share: number; usual: number; diff: number; state: string }[]; n: number; tell: string } & Three;
export type AimsT = { rows: { place: number; player: string; outs: number; ways: Record<string, number>; last: string[]; aim: "straight" | "air" | "either" | "" }[]; date: string; id: string; tell: string } & Three;
export type PartRingsT = { rows: { part: string; name: string; places: string; runs: number; share: number; usual: number; diff: number; state: "more" | "less" | "same"; who: { player: string; runs: number }[] }[]; runs: number; tell: string } & Three;
export type RunRingT = { rows: { player: string; runs: number; part: string; share: number }[]; groups: { part: string; name: string; runs: number; share: number }[]; runs: number; tell: string } & Three;
export type StopThreeT = { rows: { place: number; player: string; n: number; runs: number; each: number; usual: number; rate: number | null; share: number; way: string; how: string; by: { player: string; n: number }[] }[];
  others: string[]; each: number | null; date: string; id: string; tell: string } & Three;
export type MadeHowT = { rows: { how: string; runs: number; share: number; usual: number }[]; runs: number; who: { player: string; sixes: number; fours: number; runs: number; share: number }[]; tell: string } & Three;
export type SideT = { ring?: RunRingT; night?: CupNightT; teams: string[]; team: string; seasons: string[]; season: string; where: string; balls?: BallsT; left?: LeftT; chance?: ChanceT; chains?: ChainsT; next?: NextT; heroes?: HeroesT; places?: PlacesT; pairs?: TwoSeasonsT; steps?: StepsT; given?: GivenT };
export type OnePlayerT = { names: string[]; none?: string; player?: string; team?: string; where?: string; why?: string; plan?: PlanT | null; situations?: SituationsT; situations_none?: string; against?: AgainstT;
  /** a bowler's own four (61G, 61H, 62D, 70B) */
  bowl?: { kinds: BowlKindsT; brings: BowlReachT; whose: BowlWhoseT | null; seasons: BowlSeasonsT | null } };
/** A bowler's picked charts (server/bowlerlook.py): now against their usual (61E: `lo` the worse end of the line, `hi` the better), series by series (61F), four ways (62A), season by season (70A,
 *  70B), what kind of spell (61G: `up` wickets beyond the usual innings, `cost` runs an over ÷ the usual), what a spell brings (61H), who they get, and how (62D). */
/** How deep the batting goes and the free runs given away (69E, 69F, 69G, 71A, 71B): server/deepbat.py. */
export type DeepOrderT = { rows: { place: number; player: string; n: number; runs: number | null; usual: number; diff: number | null; state: "up" | "down" | "same" | "none"; ok: boolean }[]; deep: number; of: number; date: string; id: string; opp: string; tell: string } & Three;
export type DeepFailT = { rows: { key: "fail" | "job" | "shine"; name: string; word: string; n: number; won: number; total: number | null; usual_total: number | null; usual_win: number | null;
  innings: { id: string; o: string; opp: string; date: string; first: number; total: number; section: string }[] }[]; n: number; tell: string } & Three;
export type DeepestT = { rows: { team: string; place: number; n: number; mid: number; tail: number; after: number; first: number | null; mine: boolean }[]; one: boolean; usual: number; usual_first: number; tell: string;
  shares: { label: string; value: number; runs: number; ref: number }[] | null } & Three;
export type FreeRunsT = { rows: { team: string; place: number; n: number; wides: number; no_balls: number; value: number; mine: boolean; gave_w: number; gave_n: number; note: string }[]; one: boolean; usual: number; tell: string } & Three;
export type GivenT = { rows: { id: string; date: string; opp: string; o: string; section: string; gave: number; got: number }[]; gave: number; got: number; tell: string } & Three;
export type BowlNowT = { state: "hot" | "well" | "same" | "quiet" | "cold" | "early"; word: string; n: number; last: { w: number; runs: number; opp: string; date: string; id: string; section: string }[];
  rows: { key: string; name: string; better: "more" | "fewer"; dec: number; now: number | null; own: number | null; usual: number | null; good: boolean | null; lo: number; hi: number }[]; tell: string } & Three;
export type BowlSeriesT = { rows: { name: string; team: string; comp: string; year: string; section: string; innings: { w: number; runs: number; opp: string; id: string }[]; wickets: number; runs: number;
  average: number | null; own: number | null; good: boolean | null }[]; own: number | null; tell: string } & Three;
export type BowlWaysT = { rows: { way: string; n: number; share: number; usual: number; state: "more" | "less" | "bit_more" | "bit_less" | "same" }[]; n: number; tell: string } & Three;
export type BowlSeasonsT = { rows: { season: string; matches: number; innings: number; wickets: number; runs: number; average: number | null; economy: number | null; usual: number | null; off: number | null;
  text: string; said?: string; best: { w: number; runs: number; opp: string; id: string } }[]; tell: string } & Three;
export type BowlKindsT = { rows: { w: number; runs: number; economy: number; cost: number | null; up: number; kind: string; opp: string; date: string; id: string }[]; n: number;
  kinds: { key: "winner" | "dear" | "quiet" | "bad"; name: string; what: string; n: number }[]; need: number | null; economy: number | null; usual: number | null; tell: string } & Three;
export type BowlReachT = { rows: { at: number; n: number; share: number; usual: number; last: number; state: string }[]; n: number; last: number; tell: string } & Three;
export type BowlWhoseT = { ways: string[]; rows: { key: string; name: string; where: string; cells: number[]; n: number }[]; all: number[]; n: number; tell: string } & Three;
/** Stat by stat's picked charts (server/leaderlook.py): how many and how good (46D), four boxes (46E), the figure from every innings (46F). */
export type LookRow = { player: string; team: string; innings: number; many: string; good: string; value: number | null; mine: boolean; find: boolean; line?: string; said?: string };
export type TwoListsT = { innings: boolean; left: { name: string; rows: LookRow[] }; right: { name: string; rows: LookRow[] }; both: string[]; tell: string } & Three;
export type FourT = { boxes: { key: "new" | "great" | "learn" | "serve"; name: string; said: string; count: number; rows: LookRow[] }[]; noun: string; lot: number; tell: string } & Three;
export type EachT = { rows: LookRow[]; average: number | null; average_text: string; title: string; low: boolean; noun: string; least: number; fair: boolean; tell: string } & Three;
/** The record timeline as reigns (47A), and what it would take to break the season's records (48B). */
export type ThroneT = { reigns: { n: number; holder: string; team: string; value: string; /** "(20 inns, 2036)" */ more: string; start: string; until: string | null; days: number; long: string; id: string; player: boolean; mine: boolean }[]; tell: string; start: string; end: string };
export type TakesT = { what: string; none?: string; dec?: number; record?: number; holder?: string; tell?: string;
  rows: { player: string; team: string; usual: number; need: number; chance: number; says: string; word: string; tone: "good" | "near" | "far" | "no"; now: number; left: number; matches: number; projected: number; by: string }[]; best?: string };
export type StatByStat = {
  choices: { section: string; matches: number }[]; ticked: string[]; section: string; seasons: string[]; picked_seasons: string[];
  discs: string[]; disc: string; events: string[]; picked_events: string[]; teams: string[]; picked_teams: string[];
  venues: string[]; picked_venues: string[]; groups: string[]; picked_groups: string[];
  picked_opps?: string[]; results?: { id: string; label: string }[]; result?: string;
  innings?: { id: string; label: string }[]; picked_innings?: string[];
  single: boolean; picked_single: number[]; view: "Best" | "Worst"; tops: string[]; top: string;
  stats?: { id: string; label: string }[]; stat?: string; measures?: { id: string; label: string }[]; measure?: string;
  minimum?: { options: { v: number; label: string }[]; value: number }; names?: string[]; find?: string; only?: string[];
  statdef?: { label: string; definition: string; note: string }; none?: string; found?: string;
  bars?: { title: string; rows: SbsBar[]; reference: number | null; decimals: number; lower: boolean } & Explained;
  look?: { none?: string; lists?: TwoListsT; four?: FourT; each?: EachT }; look_missing?: string; table?: NGrid & { bold: number }; csv?: string;
};
export type RecTable = GridT & { title: string; near: string };
export type RecordsPage = {
  choices: { section: string; matches: number }[]; ticked: string[]; section: string; seasons: string[]; season: string; picked_seasons?: string[]; tops: string[];
  top: string; teams: string[]; team: string; none?: string; where?: string; groups?: { group: string; tables: RecTable[] }[]; caption?: string;
  pace?: { blocks: { section: string; title: string; parts: TakesT[] }[]; lines: Three; note: string } | null;
  /** milestone races (round 8, idea 20; ccstats/races.py) */
  races?: { rows: Race[]; note: string; none: string } | null;
  stands?: { wicket: number; rows: { place: number; runs: string; who: string; team: string; against: string; date: string; id: string }[] }[];
  games?: BestGame[]; runs?: NGrid; streaks?: ({ results: Result[]; streaks: Run[] } & Explained) | null; stretches?: StretchesT | null;
  timeline?: { names: string[]; none?: string; pick?: string; unit?: string; end?: string;
    throne?: ThroneT; table?: GridT } & Partial<Explained>;
};
export type RankRow = { rank: number; player: string; team: string; rating: string; move: string; peak: string; peak_date: string;
  at_one: number; inns: number; series: number; how: string; mine: boolean };
export type RankingsPage = {
  choices: { section: string; matches: number }[]; ticked: string[]; section: string; tabs: string[]; tab: string; where?: string; one_only?: string;
  kinds: { id: string; label: string }[]; what: string; none?: string; rule?: string; combined?: boolean; latest?: string;
  seasons?: string[]; picked_seasons?: string[];
  rows?: RankRow[]; near?: { player: string; team: string; inns: number; rating: string; needs: string }[]; need?: number;
  table?: NGrid; two?: TwoTablesT; board?: RankTen | StrengthT | null;
  players?: string[]; picked?: string[]; race67?: RaceT; cards?: CardsT; thrones?: ThronesT | null; peaks?: PeaksT | null; reigns?: NGrid;
  teams?: string[]; elo?: { ladder: { team: string; elo: number; note: string }[]; own: string | null } & Explained; race?: RankRaceT | null; note?: string; units?: NGrid; team?: string;
  should?: ShouldT | null;
  date?: string; first?: string; last?: string; ends?: { label: string; date: string }[]; race9?: GreatRaceT;
};
/** The best of the best (server/winnerslook.py): 74A, 74C, 78E, 82E, 83B, 83D. */
export type ShelfT = Explained & { rows: { place: number; player: string; team: string; awards: number; matches: number; rate: number | null; mine: boolean }[]; of: number; tell: string };
export type AwardsT = Explained & { rows: { id: string; date: string; opp: string; section: string; how: "bat" | "ball" | "both" | ""; bat: string; ball: string; balls: number; best: number; wickets: number }[]; n: number; tell: string };
export type TotalRow = { place: number; team: string; matches: number; value: number; per: string; mine: boolean };
export type TwoTablesT = Explained & { runs: TotalRow[]; wickets: TotalRow[]; several: boolean; tell: string };
export type PodiumRow = { place: number; player: string; team: string; matches: number; text: string; value: number; bat: number; ball: number; how: string; times: string | null; mine: boolean };
export type PodiumT = Explained & { rows: PodiumRow[]; regulars: number; least: number; usual: string; several: boolean; tell: string };
export type ImprovedRow = { player: string; team: string; teams: string; value: number; jump: string; now: string; before: string; now_v: number; before_v: number; now_n: number; before_n: number; sure: boolean; mine: boolean };
export type StarsT = Explained & { cards: (ImprovedRow & { job: "batter" | "bowler" })[]; tell: string };
export type ImprovedT = Explained & { bat: ImprovedRow[]; ball: ImprovedRow[]; tell: string };
export type Plaque = { player: string; team: string; date: string; id: string; route: string; also: string; figures: string;
  moments: { what: string; date: string; id: string }[]; mine: boolean; section?: string };
export type HallPage = {
  choices: { section: string; matches: number }[]; ticked: string[]; section: string; tabs: string[]; tab: string; seasons: string[]; season: string; picked_seasons?: string[];
  none?: string; rule?: string; plaques?: Plaque[]; next?: { player: string; team: string; share: number; needs: string; section?: string }[];
  bars?: { rows: SbsBar[] } & Explained; shelf?: ShelfT; big?: GridT | null; note?: string; table?: NGrid;
  teams?: string[]; team?: string; events?: { date: string; year: number; kind: string; what: string; who: string; id: string | null; section: string }[];
};

/** How safe a score is (77A): every first innings of each competition by whether it won, and three flags. Against whom it's enough (77D). */
export type FlagsT = { strips: { section: string; dots: [number, "W" | "L" | "D"][]; flags: { key: "even" | "three" | "nine"; runs: number; word: string; says: string }[]; tell: string; n: number; drawn: boolean }[] } & Three;
type HalfT = { n: number; v: number | null; text: string };
export type EnoughT = { rows: { band: string; strong: HalfT; weak: HalfT }[]; tell: string } & Three;
/** Rising, holding, fading (75E): a side's players, their last seasons against the ones before; `bars` every season of theirs. */
export type PhaseRow = { player: string; job: "bat" | "ball"; now: string; was: string; now_v: number; was_v: number; move: number; size: number; last: number; seasons: number; bars: (number | null)[]; phase: "rising" | "holding" | "fading"; mine?: boolean };
export type PhasesT = { team: string; rows: PhaseRow[]; seasons: string[]; tell: string; none: string } & Three;
/** Win the toss, bat or bowl (80A): each way the share won, the usual side's, and every match with the total that mattered. */
export type TossRow = { id: string; date: string; opp: string; o: Outcome; how: string; total: number | null; word: string };
export type TossHalf = { key: "first" | "second"; name: string; pct: number | null; usual: number | null; record: string; n: number; rows: TossRow[]; facts: { label: string; score: number; opp: string; date: string }[] };
export type TossRingsT = { halves: TossHalf[]; avg: number | null; multi: boolean; who: string; tell: string } & Three;
/** You and the usual side (80D): how often a side wins each way, beside everybody, and what to do at the toss. */
export type BesideT = { team: string; teams: string[]; halves: { name: string; won: number; of: number; pct: number | null; usual: number | null; games: number }[]; verdict: { do: string; way: "first" | "second" | ""; line: string; sure: string }; tell: string } & Three;
/** Giants, equals and small fry (79C): every match in one of three groups by the other side's rating before it. */
export type GroupsT = { groups: { key: "strong" | "even" | "weak"; name: string; says: string; won: number; lost: number; drawn: number; n: number; record: string; rows: { id: string; date: string; opp: string; o: Outcome; how: string; gap: number }[] }[]; who: string; tell: string } & Three;
/** Did they do what they should (79B): the chance before every match, and what happened. */
export type ShouldT = { rows: { id: string; date: string; opp: string; o: Outcome; win: number; draw: number; text: string; how: string; tag: string }[]; who: string; multi: boolean; due: string; won: number; tell: string } & Three;
/** Insights (stage 3, server/insightspage.py): one competition at a time; each tab fills only its own part. */
export type InsightSide = { title: string; none?: string; label?: string; value?: string; small?: string; note?: string };
export type HomeRow = { label: string; section: string; home: number; away: number; other: number; home_text: string; away_text: string; other_text: string };
export type SeasonChart = { usual?: number; label: string; id: string; dec: number; points: { season: string; v: number; text: string; matches: number }[] } & Three;
/** One tile of the round-8 Insights tabs (server/insightspage.py _tile): lines, a table, the note under its ⓘ. */
export type InfoTile = { title: string; lines: string[]; table: GridT | null; note: string; right: string; none: string; span: number };
export type InsightsPage = {
  choices: { section: string; matches: number }[]; tabs: string[]; tab: string; options?: string[]; section?: string; none?: string;
  /** the competitions counted, inside a sentence ("Tests and ODIs together"); why a tab is one competition at a time (empty when it isn't) */
  where?: string; one_only?: string; seasons_note?: string;
  /** Is this total enough? with several: `score` is a share (%) of the usual total, `means` what that is in runs in each */
  several?: boolean; means?: NGrid;
  /** the round-8 tabs: first-innings lead, series momentum, rain games, prediction record */
  tiles?: InfoTile[];
  seasons?: string[]; season?: string; what?: string; score?: number; default?: number; multi?: boolean;
  fading?: { title: string; sub: string; none?: string; note?: string;
    rows?: { player: string; team: string; what: string; now: string; before: string; drop: string; line: string; pick: string }[] };
  board?: { label: string; pct: string; line: string; res: string }; teams?: string[]; team?: string;
  sides?: InsightSide[]; sides_note?: string; flags?: FlagsT | null; against?: EnoughT;
  kind?: string; aim?: NGrid; aim_none?: string; aim_lines?: Lines;
  rings?: TossRingsT; groups?: GroupsT | null;
  target?: number; now?: number; down?: number; won?: string; kpis?: { k: string; v: string }[]; line?: string; table?: NGrid;
  /** what home is worth (50D, 50E, 50F), and every competition's own bar */
  home?: { rows: HomeRow[] } & Three; boards?: HomeBoardsT | null; sides_?: HomeSidesT | null; own?: OwnHomeT;
  side?: SideT; up?: OnePlayerT;
  goals?: GoalsT | null; chased?: ChasedT | null; wall?: WallT; then?: ThenT; by_season?: NGrid;
  one?: string; charts?: SeasonChart[];
  mins?: number[]; min?: number; earlier?: boolean; first?: string;
  stars?: StarsT; improved?: ImprovedT; improved_none?: string; note?: string;
  innings?: { rows: SignedBar[]; wear: WearT } & Three; innings_none?: string; lead?: NGrid; lead_none?: string; follow?: NGrid; follow_none?: string;
  phases?: PhasesT; arc_none?: string; arc_charts?: ArcChart[]; arc_mine?: ArcTable; arc_top?: ArcTable; arc_note?: string;
  /** month by month: a side's season in piles of matches; `formats` it played, `ticked` the ones picked (none: every one) */
  months?: { month: string; matches: Result[]; said: string }[]; formats?: string[]; ticked?: string[]; record?: string; unbeaten?: string;
  /** next landmark: how far each player is from the next `step` runs or wickets here */
  what_?: "runs" | "wickets"; order?: "most" | "closest"; step?: number; landmarks?: Landmark[]; land_none?: string; land_of?: number;
  /** round 9: what the career has proved about each kind of cricket; a multi-day chase with the overs left */
  handbook?: HandbookT; chase?: ChaseTime;
} & Explained;
export type Landmark = { player: string; team: string; total: number; innings: number; start: number; landmark: number; need: number; inns: number; closest: boolean;
  /** the match of your schedule it should come in: "around the 2nd Test v India (Jul 2039)"; "" with nothing scheduled for their side */
  when: string };
export type ArcPoint = { n: number; label: string; v: number; text: string; players: number };
export type ArcChart = { id: string; title: string; sub: string; none?: string; lines: { name: string; points: ArcPoint[] }[] } & Partial<Three>;
export type ArcRow = { player: string; team: string; what: string; seasons: number; own: string; usual: string; diff: string;
  verdict: "ahead" | "on" | "behind"; line: string };
export type ArcTable = { title: string; sub: string; none?: string; rows: ArcRow[] };

/** Analytics (stage 3, server/analyticspage.py): any competitions together, and one season or all; each tab fills only its own
 *  part. `where`: what's counted, inside a sentence; `least` is null with several, and `least_said` says each format's. */
export type QuadPoint = { player: string; team: string; x: number; y: number; style: string };
export type Quad = { points: QuadPoint[]; x_label: string; y_label: string; x_ref: number; y_ref: number; x_low: boolean; y_low: boolean;
  corners: string[] } & Three;
/** The style map as four kinds (54A, 54C): `fam` a player's place in `boxes`; `named` the few whose names are on it. */
export type FamiliesT = Omit<Quad, "points"> & { points: (QuadPoint & { fam: number; mine: boolean; named: boolean })[]; boxes: { name: string; says: string; tone: "win" | "fast" | "calm" | "none"; count: number }[]; noun: string; tell: string };
/** What kind of batter (72A): four boxes; `text` what each is in theirs for ("30+ in 71%", or points more than the usual with several formats). */
export type BatterBoxesT = { boxes: { name: string; says: string; tone: "win" | "gold" | "calm" | "loss"; n: number; by: string; rows: { player: string; team: string; innings: number; low: string; big: string; text: string; mine: boolean }[] }[]; several: boolean; tell: string } & Three;
/** Who has had the luck (76E, 76H): matches won against the matches their runs deserved. */
export type LuckRow = { team: string; won: number; of: number; due: string; text: string; v: number; mine: boolean; few: boolean };
export type LuckColumnsT = { lucky: LuckRow[]; even: LuckRow[]; unlucky: LuckRow[]; tell: string } & Three;
export type DialT = { teams: string[]; team: string; me: LuckRow; top: LuckRow[]; low: LuckRow[]; span: number; tell: string } & Three;
export type AnalyticsPage = {
  choices: { section: string; matches: number }[]; tabs: string[]; tab: string; section?: string; ticked?: string[]; where?: string; seasons?: string[]; season?: string; none?: string;
  rae?: { rows: SignedBar[] } & Three; rae_table?: NGrid; rae_none?: string;
  par?: ParT | null; wins_grid?: WinsT | null; answers?: AnswersT;
  bat?: NGrid | FamiliesT; bowl?: NGrid | FamiliesT; bat_none?: string; bowl_none?: string; note?: string; least?: number | null; least_said?: string;
  wins?: { rows: SignedBar[]; reference: number } & Three; wins_none?: string;
  luck?: LuckColumnsT; dial?: DialT; luck_none?: string;
  table?: NGrid; table_none?: string; leans?: NGrid; leans_none?: string; leans_head?: string;
  teams?: string[]; team?: string; winners?: Winners & { team: string; yours: boolean };
  boom?: BatterBoxesT; boom_table?: NGrid; boom_none?: string; form?: NGrid; form_none?: string;
  toss?: { verdict: string; line: string }; toss_none?: string; beside?: BesideT | null; teams_table?: NGrid; comps_table?: NGrid;
  /** round 9: what usually happens after a slump or a purple patch, and who is in one now */
  after_slump?: SlumpsT;
};

/** One side of a pattern or clutch part: batters and bowlers, each a table or why there's none. */
export type TwoTables = { bat?: NGrid; bowl?: NGrid; bat_none?: string; bowl_none?: string; note?: string; clutch_note?: string };
/** Player stories (stage 3, server/storiespage.py): each tab fills only its own part. */
export type StoriesPage = {
  /** Under pressure (round 9): the part an old tab's address opens at, and the parts themselves */
  at?: string; clutch?: TwoTables; carried?: StoriesCarried; bounce?: TwoTables;
  /** real or luck for the two picked in Batter v bowler */
  luck?: LuckMark | null;
  /** debut classes (round 8, idea 7) */
  classes?: NGrid | null; classes_none?: string; still?: { season: string; players: { player: string; team: string; mine: boolean }[]; more: number }[];
  choices: { section: string; matches: number }[]; tabs: string[]; tab: string; ticked?: string[]; section?: string; seasons?: string[];
  season?: string; none?: string; note?: string; sec?: string;
  bat?: NGrid; bowl?: NGrid; bat_none?: string; bowl_none?: string;
  miles?: NGrid; miles_none?: string; records?: NGrid; records_none?: string;
  parts?: { title: string; none?: string; table?: NGrid }[];
  one?: NGrid; share?: { rows: SignedBar[] } & Three; share_none?: string;
  nineties?: NGrid; pairs?: NGrid; not_outs?: NGrid; two_innings?: boolean; after?: NGrid; after_none?: string;
  chem?: NGrid; chem_none?: string; pressure?: NGrid; pressure_none?: string;
  breakers?: NGrid; breakers_none?: string; breakers_note?: string; biggest?: NGrid; is_?: string; best?: string; for_?: string; best_label?: string; best_id?: string;
  series?: NGrid; series_none?: string; upsets?: NGrid; upsets_none?: string;
  fast?: { title: string; right: string; table: NGrid }[]; fast_none?: string; fast_note?: string;
  top?: NGrid; per?: PodiumT; impact_none?: string;
  badges?: NGrid; badges_none?: string; common?: NGrid; badge_note?: string; team_badges?: NGrid | null;
  batter?: string; bowler?: string; where?: string; batters?: PickOptT[]; bowlers?: PickOptT[]; one_none?: string; one_title?: string;
  pick?: string; both_none?: string; kpis?: { k: string; v: string; how?: string }[]; verdict?: string; meetings?: NGrid;
  clutch_note?: string;
} & Partial<TroubleT>;
export type StoriesCarried = { leans?: LeansT; one?: NGrid; share?: { rows: SignedBar[] } & Three; share_none?: string };
export type PickOptT = { v: string; label: string; note?: string };

/** Compare players (stage 3, server/comparepage.py). */
export type ComparePage = {
  choices: { section: string; matches: number }[]; ticked?: string[]; section?: string; seasons?: string[]; season?: string;
  discs?: string[]; disc?: string; none?: string; names?: string[]; players?: string[]; /** which of them play for one of your teams */ yours?: boolean[]; where?: string; one?: boolean; few?: string;
  summary?: GridT; combined?: string;
  /** the fight card (31A): a round for each measure; `small`: the plain figure where `values` are against the usual */
  fight?: { rows: { id: string; label: string; values: string[]; small: string[]; won: boolean[]; usual: string; what: string; low: boolean }[]; score: number[]; innings: number[]; teams: string[]; tell: string } & Three;
  /** the start, the peak and now (32F), and whose is it? (32H) */
  rounds?: ({ players: string[]; n: number; score: number[]; up: boolean; measure: string; tell: string;
    rows: { name: string; sub: string; values: (number | null)[]; shown: string[]; when: string[]; won: boolean[] }[] } & Three) | null;
  things?: ({ players: string[]; cards: { name: string; values: string[]; own: boolean[] }[] } & Three) | null;
  like?: { player: string; section: string; full: boolean; own: string; none: string; note: string;
    rows: { player: string; team: string; alike: string; figures: string; picked: boolean }[] };
};

/** Team leaders (stage 3, server/leaderteams.py). */
export type TLRow = { player: string; share: string; value: number; matches: number; gone: boolean };
export type TeamLeadersPage = {
  choices: { section: string; matches: number }[]; section?: string; ticked?: string[]; where?: string; seasons?: string[]; season?: string; picked_seasons?: string[]; none?: string;
  teams?: string[]; picked?: string[]; all?: boolean; note?: string;
  blocks?: { team: string; yours: boolean; runs: TLRow[]; wickets: TLRow[]; team_runs: number; team_wickets: number; matches: number; no_wickets?: string }[];
};

/** Teams · Then and now (stage 5): the latest season beside one earlier season. */
export type ThenNow = { ago: number; label: string; then: string; now: string;
  rows: { what: string; then: string; now: string; better: "then" | "now" | null }[];
  came_in: { player: string; games: number }[]; went_out: { player: string; games: number }[];
  stayed: { player: string; then: number; now: number }[] };
/** Teams · Eras (stage 5): a stretch of seasons near the top of the ratings. */
export type Era = { name: string; first: string; last: string; seasons: string[];
  ranks: { season: string; rank: number; teams: number; rating: number }[]; matches: number; won: number; lost: number; drawn: number; tied: number; no_result: number;
  win_pct: number | null; peak: number; peak_season: string; outside: string;
  runs: { player: string; value: number }[]; wickets: { player: string; value: number }[] };

/** One dry spell (ccstats/dryspells.py): the innings or spells since a landmark, against the longest wait ever. */
export type DrySpell = { what: string; noun: string; now: number; longest: number; unit: string; last: string; last_id: string;
  record: boolean; never: boolean; text: string };

/** A milestone race (ccstats/races.py): runners closing on the same landmark, best placed first. */
export type Race = { section: string; text: string; close: boolean; leader: string; what: string; landmark: number;
  runners: { player: string; mine: boolean; team: string; total: number; need: number; games: number | null;
    /** the match of their side's schedule that is; "" with nothing scheduled */
    when: string }[] };

// ------------------------------------------------------------------ round 9, the owner's 19 picks (server/round9.py)
/** What a mark says: beyond luck, could be luck, or too few to say; `tip`: what that means there. */
export type LuckMark = { state: "real" | "luck" | "small" | "early"; tip: string };
type BatBall = { lost: { n: number; bat: number; ball: number }; won: { n: number; bat: number; ball: number } };
export type Blame = Lines & { none: string; rows: { section: string; now: BatBall | null; all: BatBall }[]; verdict?: string; when?: string };
export type MatchBlame = { none?: string; team: string; won: boolean; mainly: "bat" | "ball"; near: boolean; bat: number; bowl: number; text: string };
type Tally = { played: number; won: number; lost: number; drawn: number; tied: number; no_result: number };
export type SinceCupT = Lines & { title: string; label: string; match: string; winner: string; played: number; record: Tally; win_pct: number | null; counted: number; ready: number; of: number;
  rows: (Tally & { opponent: string; last: string; last_id: string })[]; verdict: string; note: string;
  jobs: { job: string; side: "bat" | "bowl"; places: number; state: "settled" | "nearly" | "open" | "early"; word: string; share: number; of: number; tried: number; players: { player: string; games: number }[] }[] };
/** `comps`: the side's competitions, to tick on the tile; `several`: they're counted together, so averages and rates are a share (%) of the
 *  usual in the same competitions and worth a share of the runs a side makes in a match. */
export type XRayT = Lines & { section?: string; several?: boolean; comps?: string[]; seasons: string[]; picked: string[]; shown: string[]; none: string; verdict?: string; white?: boolean;
  rows: { job: string; side: "bat" | "bowl"; place: number; of: number; weak: boolean; average: number | null; rate: number | null; average_place: number | null; rate_place: number | null;
    usual_average: number | null; usual_rate: number | null; best_team: string; best_average: number | null; best_rate: number | null; rate_word: string; worth: number;
    who: { player: string; innings: number; average: number | null; rate: number | null }[]; dots: { team: string; worth: number }[] }[] };
export type StretchesT = { lengths: number[]; n: number; team: string; teams: string[]; note: string; parts: (Lines & { side: "bat" | "bowl"; title: string; none: string; count?: number;
  rows: { place: number; player: string; team: string; average: number; line: string; mine: boolean; start: string; end: string; when: string; first_id: string; last_id: string }[] })[] };
export type BestStretch = { text: string; n: number; place: number; of: number; first_id: string; last_id: string; start: string; end: string };
export type GreatRaceT = Lines & { what: "runs" | "wickets"; team: string; teams: string[]; by: "season" | "month"; steps: string[]; top: number; none: string;
  players: { player: string; team: string; v: number[]; mine: boolean }[]; story?: { step: number; text: string }[] };
export type HandbookT = { matches: number; kind: string; proved: number; waiting: number; intro: string;
  rules: { key: string; title: string; say: string; n: number; rests: string; sure: string; need: number; needs?: string; rows: (string | number)[][]; cols: string[]; tab: string; why: string }[] };
export type MapPlace = Tally & { place: string; town: string; lat: number | null; lon: number | null; pct: number | null; own: boolean;
  games: { id: string; date: string; opp: string; outcome: Outcome; result: string; section: string }[] };
export type WhereMapT = Lines & { map: string; places: MapPlace[]; nowhere: MapPlace | null };
type Face = { player: string; games: number; of: number; /** null: the cards never say where they'd bat (their side didn't bat in any of those matches) */ position: number | null; did: string; verdict: string; first: string };
export type NewFacesT = { line: string; last: string; last_id: string; new: Face[]; gone: Face[]; stayed: number; games: number; note?: string };
type AfterSlump = { n: number; share: number; back: number; still: number; part: number };
export type SlumpsT = Lines & { where: string; next: AfterSlump | null; patch: AfterSlump | null; /** what to do about it */ advice: string; none: string; line: string; slumps: GridT | null; patchs: GridT | null };
export type ChaseTime = Lines & { left: number; need: number; longest: number; n: number; own: number; none: string; line: string; note?: string;
  wickets: GridT; bars: { left: number; win: number; draw: number; lose: number; on: boolean }[] };
export type PairsT = Lines & { none: string; note?: string; rows: { a: string; b: string; wicket: number; wicket_said: string; expect: number; usual: number | null; over: number | null; share: number;
  stands: number; runs: number; average: number | null; best: number; known: boolean }[] };
export type BowlPlan = Lines & { none: string; kind: "t20" | "one" | "multi"; order: string[]; unit: string; total: string; runs: number; usual: number; short: number; verdict: string; note?: string;
  rows: { player: string; job: string; overs: string; runs: number; wickets: number; economy: number; average: number; new: boolean; spells: number }[];
  others: { player: string; economy: number; average: number }[] };
/** One change: who is in the last eleven (out) and who should come in, their figures side by side in the job's own terms (server/round9.py knocking). */
export type DoorChange = { job: "bat" | "bowl" | "both"; kind: string; player: string; role: string; lately: string; into: { player: string; side: string; role: string; lately: string; rests: string };
  tape: { label: string; out: string; into: string; better: "in" | "out" | "" }[]; /** "save 10.7 runs a match" */ gain: string;
  /** the next best for the same place (runs a match better than the one in the team), and how many more there are */ others: { player: string; gain: number }[]; more: number; table: GridT; /** the last eleven with this change made, for the XI lab */ swap: string };
export type DoorT = Lines & { none: string; note?: string; say?: string; day?: string; /** why nobody from outside the side can be judged */ quiet?: string;
  /** the most to gain first */ changes?: DoorChange[] };
export type ScoutCheckT = { section: string; none: string; conversions: NGrid | null; carry: { what: string; share: number; players: number; own: boolean }[]; carry_lines?: Lines;
  score: { job: string; n: number; better: number; as_expected: number; worse: number; expected: number; did: number; trust: string }[]; mine: NGrid | null;
  starts: (Lines & { players: number; team: string; blocks: { label: string; innings: number; average: number; usual: number; share: number }[] }) | null };
export type TroubleT = { trouble: NGrid | null; trouble_none: string; trouble_lines?: Lines; rescues: GridT | null };
/** A player in the XI lab: what to expect here, what it rests on, runs a match above (or below) a usual player. */
export type LabPlayer = { player: string; side: string; job: "bat" | "bowl" | "both"; expect: string; games: number; other: number; new: boolean; worth: number; rests: string; inside?: boolean; playing?: boolean;
  /** runs a match added with the bat and saved with the ball (null: not what they're in a side for) */ bat: number | null; bowl: number | null };
type Chance = { win: number; draw: number | null; lose: number };
export type LabT = Lines & { none: string; /** why nobody from outside the squad is offered */ quiet?: string; opp?: string; opps?: string[]; venue?: string; venues?: { v: string; label: string }[]; start?: string; starts?: { v: string; label: string }[];
  xi: string[]; last: string[]; same: boolean; chance: Chance; was: Chance; moved: number; multi: boolean; team: string; section: string; warn: string[]; tested: string; note: string;
  rows: (LabPlayer & { slot: number; bat: number; bowl: number; main: boolean; points: number; without: number })[];
  swaps: (LabPlayer & { out: string; runs: number; points: number })[]; add: (LabPlayer & { runs: number; points: number })[]; bench: LabPlayer[];
  strength: { mine: number; usual: number; theirs: number; theirs_usual: number; run: number };
  their: (LabPlayer & { slot: number; bat: number; bowl: number; points: number })[]; steps: { name: string; why: string; points: number }[] };
