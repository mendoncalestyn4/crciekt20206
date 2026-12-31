// Leaders and records (stage 3): Stat by stat, Records, Hall of fame and Rankings, one section of the menu with a chip
// for each page (as Teams has). Every number comes from the server (server/leaderspage.py); the page only shows it.
import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { dayY, fmtsOf, plural, thou } from "../format";
import { useNavigate, useParams, useSearchParams } from "react-router";
import { get, type HallPage, type Race, type RankingsPage, type RecordsPage, type StatByStat, remember } from "../api";
import { Cut, Drop, Explain, Logo, MatchLink, Missing, PName, Pick, three, Tile, useCut } from "../kit/base";
import { DatePick } from "../kit/datepick";
import { Podium, RankRaceChart } from "../kit/leadercharts";
import { EachBars, FourBoxes, recordLine, Throne, TwoLists, WhatItTakes } from "../kit/leaderlook";
import { RankBars } from "../kit/leaders";
import { BestTable } from "../kit/match";
import { BestEver, PlaceRace, RaceRest, RankCards, RankingsBoard, RatingPodium, StrengthBoard, Thrones } from "../kit/ranklook";
import { GreatRace, Stretches } from "../kit/round9";
import { MedalShelf, RunsAndWickets } from "../kit/winnerslook";
import { Streaks } from "../kit/season";
import { Should } from "../kit/tosslook";
import { Rungs } from "../kit/teamlook";
import { Grid, TeamIn, WordIn } from "../kit/teams";
import { T } from "../shell/names";
import * as NL from "../notes/leaders";
import * as N9 from "../notes/round9";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import { ROW } from "../kit/sizes";
import { poss } from "../notes/common";

export const LEADER_PAGES = [{ label: "Stat by stat", to: "/leaders" }, { label: "Records", to: "/leaders/records" },
  { label: "Hall of fame", to: "/leaders/hall" }, { label: "Rankings", to: "/leaders/rankings" }];

/** A table's rows as a CSV file to save (the old site's "Download this table"). */
export function CsvButton({ cols, rows, name }: { cols: string[]; rows: (string | number | null)[][]; name: string }) {
  const save = () => {
    const cell = (v: string | number | null) => { const s = v == null ? "" : String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
    const text = [["#", ...cols], ...rows.map((r, i) => [i + 1, ...r])].map((r) => r.map(cell).join(",")).join("\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
    a.download = name;
    a.click();
    window.setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  return <button className="btn quiet sm" onClick={save}>Download this table (CSV)</button>;
}

export function LeadersHead({ on, crumb }: { on: number; crumb: ReactNode }) {
  const go = useNavigate();
  const { nation } = useShell();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  return <Head title="Leaders" crumb={crumb} chips={LEADER_PAGES.map((p) => p.label)} on={on} onChip={(i) => go(`${LEADER_PAGES[i]!.to}${keep}`)} />;
}

const KEYS = ["section", "seasons", "disc", "events", "teams", "venues", "pos", "single", "posn", "view", "top", "min", "find", "only", "stat", "measure",
  "opps", "result", "inns"];

export function StatByStat() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const { pick } = useParams();   // a competition found by the search opens here
  const want = Object.fromEntries(KEYS.map((k) => [k, params.get(k) ?? (k === "section" && pick ? pick : "")]));
  const qs = KEYS.filter((k) => want[k]).map((k) => `${k}=${encodeURIComponent(want[k]!)}`).join("&");
  const q = useQuery({ queryKey: ["statbystat", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<StatByStat>(`/api/statbystat?${qs}`), placeholderData: (was) => was });   // the page stays while the next answer comes
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    if (changes.section) remember({ section: changes.section });
    const next: Record<string, string> = { ...want, ...changes };
    if ("section" in changes) Object.assign(next, { seasons: "", events: "", teams: "", min: "", find: "", only: "" });
    if ("disc" in changes) Object.assign(next, { stat: "", min: "", pos: "", posn: "", single: "", measure: "" });
    if (nation) next.nation = nation;
    go(`/leaders?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <LeadersHead on={0} crumb="Stat by stat · who's best, who's worst" />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Ranking everyone…</div></>;
  const d = q.data;
  if (!d.choices.length) return <>{head}<div className="grid"><Tile span={12}><Missing why={d.none} /></Tile></div></>;
  const best = d.view === "Best", lk = d.look ?? {};
  const join = (v: string[]) => v.join("|");
  return (
    <>
      {head}
      <div className="grid">
        <div className="intro">Pick a competition and a stat. The podium ranks players on that one stat; under it, who has done the most of it, who does it best, and who keeps it up for a long time.</div>
        <Tile span={12} className="pickbar">
          <div className="drops">
            <Drop label="Competition" all={d.choices.map((c) => c.section)} on={d.ticked} set={(v) => set({ section: join(v) })} keepOne
              note={(x) => plural(d.choices.find((c) => c.section === x)?.matches ?? 0, "match")} />
            <Drop label="Discipline" all={d.discs} on={[d.disc]} set={(v) => set({ disc: v[0]! })} multi={false} keepOne />
            <Drop label="Seasons" all={d.seasons} on={d.picked_seasons} set={(v) => set({ seasons: join(v) })} none="All seasons" />
            {d.events.length > 1 && <Drop label="Competitions inside" all={d.events} on={d.picked_events} set={(v) => set({ events: join(v) })} none="All of them" />}
            <Drop label="Teams" all={d.teams} on={d.picked_teams} set={(v) => set({ teams: join(v) })} none="All teams" />
            <Drop label="Venue" all={d.venues} on={d.picked_venues} set={(v) => set({ venues: join(v) })} none="Anywhere" />
            <Drop label="Against" all={d.teams} on={d.picked_opps ?? []} set={(v) => set({ opps: join(v) })} none="Every opponent" />
            {d.results && <Drop label="Result" all={d.results.map((r) => r.id || "all")} on={[d.result || "all"]} multi={false} keepOne
              say={(x) => d.results!.find((r) => (r.id || "all") === x)?.label ?? x} set={(v) => set({ result: v[0] === "all" ? "" : v[0]! })} />}
            {d.innings && <Drop label="Innings" all={d.innings.map((i) => i.id)} on={d.picked_innings ?? []} none="Every innings"
              say={(x) => d.innings!.find((i) => i.id === x)?.label ?? x} set={(v) => set({ inns: join(v) })} />}
            {d.disc === "Batting" && <>
              <Drop label="Batting positions" all={[...d.groups, ...Array.from({ length: 11 }, (_, i) => `No. ${i + 1}`)]}
                on={d.single ? d.picked_single.map((n) => `No. ${n}`) : d.picked_groups} none="Every position"
                set={(v) => {
                  // a group (openers, 4 and 5...) or single positions (No. 1 to 11), never both: the kind just picked wins
                  const now = d.single ? d.picked_single.map((n) => `No. ${n}`) : d.picked_groups;
                  const added = v.find((x) => !now.includes(x)), single = added ? added.startsWith("No. ") : d.single;
                  const keep = v.filter((x) => x.startsWith("No. ") === single);
                  set(single ? { single: "1", posn: join(keep.map((x) => x.slice(4))), pos: "" } : { single: "", pos: join(keep), posn: "" });
                }} />
            </>}
          </div>
          {d.stats && <div className="drops">
            <Drop label="Stat" all={d.stats.map((s) => s.label)} on={[d.stats.find((s) => s.id === d.stat)?.label ?? ""]} multi={false} keepOne
              set={(v) => set({ stat: d.stats!.find((s) => s.label === v[0])?.id ?? "" })} />
            <Drop label="Ranking" all={["Best", "Worst"]} on={[d.view]} set={(v) => set({ view: v[0]! })} multi={false} keepOne />
            <Drop label="Show" all={d.tops} on={[d.top]} set={(v) => set({ top: v[0]! })} multi={false} keepOne say={(x) => (x === "all" ? "Everyone" : `Top ${x}`)} />
            {d.minimum && <Drop label="Minimum to qualify" all={d.minimum.options.map((o) => String(o.v))} on={[String(d.minimum.value)]} multi={false} keepOne
              say={(x) => d.minimum!.options.find((o) => String(o.v) === x)?.label ?? x} set={(v) => set({ min: v[0]! })} />}
            {d.measures && d.measures.length > 1 && <Drop label="Measure against" all={d.measures.map((m) => m.id)} on={[d.measure ?? "all"]} multi={false} keepOne
              say={(x) => d.measures!.find((m) => m.id === x)?.label ?? x} set={(v) => set({ measure: v[0]! })} />}
            {d.names && <Drop label="Find a player" all={d.names} on={d.find ? [d.find] : []} multi={false} none="Nobody" set={(v) => set({ find: v[0] ?? "" })} />}
            {d.names && <Drop label="Only these players" all={d.names} on={d.only ?? []} none="Everyone" set={(v) => set({ only: join(v) })} />}
          </div>}
          <div className="note">Several competitions picked: what is counted (runs, wickets, hundreds) is added up; an average, a strike rate and the like is each competition's
            against its own usual. Teams: only the players' games for these
            teams count. Venue: from the player's own team. Batting positions: only those innings, against the average batter there.</div>
        </Tile>
        {d.statdef && <Tile span={12}>
          <div className="plain"><b>{d.statdef.label}</b>: {d.statdef.definition}</div>
          <div className="note">{d.statdef.note}</div>
          {d.found && <div className="plain" style={{ marginTop: 8 }}><T>{d.found}</T></div>}
        </Tile>}
        {d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : <>
          {d.bars && <Tile span={12} title={d.bars.title} right={best ? "the podium" : undefined} note={NL.sbsBars(d)}>
            {best ? <Podium rows={d.bars.rows} reference={d.bars.reference} decimals={d.bars.decimals} />
              : <RankBars rows={d.bars.rows} reference={d.bars.reference} decimals={d.bars.decimals} best={false} />}
            <Explain is_={d.bars.is_} best={d.bars.best} best_label={d.bars.best_label} best_id={d.bars.best_id} for_={d.bars.for_} />
          </Tile>}
          {d.look?.lists && <Tile span={12} title="How many, and how good" right={`${lk.lists!.left.name} · ${lk.lists!.right.name}`} note={NL.sbsLists(d)}>
            <TwoLists d={lk.lists!} /><div className="plain"><T>{lk.lists!.tell}</T></div><Explain {...three(lk.lists!)} /></Tile>}
          {d.look?.each?.is_ && <Tile span={12} title={lk.each!.title} right={`${lk.each!.noun} with ${plural(lk.each!.least, "innings")} or more`} note={NL.sbsEach(d)}>
            <EachBars d={lk.each!} /><div className="plain"><T>{lk.each!.tell}</T></div><Explain {...three(lk.each!)} /></Tile>}
          {d.look?.four && <Tile span={12} title="Four boxes" right={`every ${lk.four!.noun.slice(0, -1)} in one of them`} note={NL.sbsFour(d)}>
            <FourBoxes d={lk.four!} /><div className="plain"><T>{lk.four!.tell}</T></div><Explain {...three(lk.four!)} /></Tile>}
          {(d.look?.none || d.look_missing) && <Tile span={12} title="How many, and how good"><Missing why={d.look?.none || d.look_missing} /></Tile>}
          {d.table && <Tile span={12} title={d.table.title} note={NL.sbsTable(d)}>
            <Grid t={d.table} />
            <div className="note">{d.table.note}</div>
            {d.csv && <CsvButton cols={d.table.cols} rows={d.table.rows} name={d.csv} />}
          </Tile>}
        </>}
      </div>
    </>
  );
}

const REC_KEYS = ["section", "season", "top", "team", "record", "long", "of"];

/** Records (stage 3): the record books for the competitions picked, the best stand for each wicket, the best games
 *  ever, one team's streaks and every team's longest runs, and the record timeline. */
export function Records() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const want = Object.fromEntries(REC_KEYS.map((k) => [k, params.get(k) ?? ""]));
  const qs = REC_KEYS.filter((k) => want[k]).map((k) => `${k}=${encodeURIComponent(want[k]!)}`).join("&");
  const q = useQuery({ queryKey: ["records", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<RecordsPage>(`/api/records?${qs}`), placeholderData: (was) => was });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const [open, setOpen] = useState<Set<number>>(new Set());
  const set = (changes: Record<string, string>) => {
    if (changes.section) remember({ section: changes.section });
    const next: Record<string, string> = { ...want, ...changes };
    if ("section" in changes) Object.assign(next, { season: "", team: "", record: "", long: "", of: "" });
    if (nation) next.nation = nation;
    go(`/leaders/records?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <LeadersHead on={1} crumb="Records · the record books" />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Opening the record books…</div></>;
  const d = q.data;
  if (!d.choices.length) return <>{head}<div className="grid"><Tile span={12}><Missing why={d.none} /></Tile></div></>;
  const tl = d.timeline;
  const shown = (d.stands ?? []).flatMap((w) => w.rows.filter((_, i) => i === 0 || open.has(w.wicket)));      // (the columns of the stands on show)
  const stands = { who: shown.map((r) => r.who), team: shown.map((r) => r.team), against: shown.map((r) => r.against) };
  return (
    <>
      {head}
      <div className="grid">
        <Tile span={12} className="pickbar">
          <div className="drops">
            <Drop label="Competition" all={d.choices.map((c) => c.section)} on={d.ticked} set={(v) => set({ section: v.join("|") })} keepOne
              note={(x) => plural(d.choices.find((c) => c.section === x)?.matches ?? 0, "match")} />
            <Drop label="Seasons" all={d.seasons} on={d.picked_seasons ?? []} set={(v) => set({ season: v.join("|") })} none="All seasons" />
            <Pick label="Show" value={d.top} options={d.tops.map((x) => ({ v: x, label: `Top ${x}` }))} set={(v) => set({ top: v })} />
          </div>
          <div className="note">The best (and worst) ever in the competitions picked; several are counted together. Anything set in your 10 most recent
            matches is marked 🆕.</div>
        </Tile>
        {d.pace && <Tile span={12} title="What it would take" right="to break the season's records" note={NL.pace(d)}>
          {d.pace.blocks.map((b) => (<div key={b.section} className="takb"><div className="glabel">{b.title}</div>
            <div className="sub takc">{b.parts.map((p) => (
              <div key={p.what}>{p.none ? <div className="plain">{p.none}</div> : <>
                {recordLine(p)}<WhatItTakes p={p} /><div className="plain"><T>{p.tell ?? ""}</T></div></>}</div>))}</div></div>))}
          <Explain {...three(d.pace.lines)} />
          <div className="note">{d.pace.note}</div>
        </Tile>}
        {d.races && <Tile span={12} title="🏁 Races" right="closing on the same landmark" note={<p>{d.races.note}</p>}>
          {d.races.rows.length ? d.races.rows.map((r) => <RaceRow key={`${r.section}|${r.what}|${r.landmark}`} r={r} several={d.ticked.length > 1} />)
            : <div className="plain">{d.races.none}</div>}</Tile>}
        {(d.groups ?? []).map((g) => <RecordGroup key={g.group} g={g} keep={keep} where={d.where} />)}
        {/* round 9 (your pick N10) */}
        {d.stretches && <Tile span={12} title="Best stretches ever" right={`the best ${d.stretches.n} innings in a row`} note={N9.stretches(d.stretches)}>
          <div className="drops">
            <Pick label="Innings in a row" value={String(d.stretches.n)} options={d.stretches.lengths.map(String)} set={(v) => set({ long: v })} />
            <Pick label="Who" value={d.stretches.team} options={d.stretches.teams} set={(v) => set({ of: v === d.stretches!.teams[0] ? "" : v })} /></div>
          <Stretches s={d.stretches} /></Tile>}
        {d.stands && d.stands.length > 0 && <Tile span={12} title="The best stand for each wicket" right="click a wicket for its top 5" note={NL.stands(d)}>
          <div className="scrollx"><table className="c"><thead><tr><th>Wicket</th><th className="r">Stand</th><th>Batters</th><th>Team</th><th>Against</th><th>Date</th><th /></tr></thead>
            <tbody>{d.stands.flatMap((w) => w.rows.filter((_, i) => i === 0 || open.has(w.wicket)).map((r, i) => (
              <tr key={`${w.wicket}-${i}`} className={i ? "dimrow" : ""}>
                <td>{i === 0 ? <b>{w.wicket}{["st", "nd", "rd"][w.wicket - 1] ?? "th"}</b> : <span className="why">{r.place}.</span>}</td>
                <td className="r"><span className="tn">{thou(r.runs)}</span></td><td><WordIn v={r.who} all={stands.who} /></td>
                <td><TeamIn team={r.team} all={stands.team} /></td><td><TeamIn team={r.against} all={stands.against} /></td>
                <td><MatchLink id={r.id} className="lk">{r.date}</MatchLink></td>
                <td>{i === 0 && w.rows.length > 1 && <button className="btn quiet sm" onClick={() => setOpen((o) => { const n = new Set(o); if (n.has(w.wicket)) n.delete(w.wicket); else n.add(w.wicket); return n; })}>
                  {open.has(w.wicket) ? "Hide" : "Show top 5"}</button>}</td></tr>)))}</tbody></table></div>
          <div className="note">From the fall of wickets; * means unbroken at the end of the innings. Equal stands share a place.</div>
        </Tile>}
        {d.games && <Tile span={12} title="The best games ever" right="by the excitement rating, out of 10" note={NL.games(d)}>
          {d.games.length ? <BestTable rows={d.games} showSection={d.ticked.length > 1} keep={keep} /> : <Missing why="No rated games here yet." />}
          <div className="note">Each game is rated within its own competition: how close the finish was, any comeback, what was at stake and the big moments.</div>
        </Tile>}
        <Tile span={12} title={`Streaks · ${d.team}`} note={d.streaks ? NL.streaks(d) : undefined}>
          <div className="drops"><Pick label="Team" value={d.team} options={d.teams} set={(v) => set({ team: v })} /></div>
          {d.streaks ? <><Streaks cal={d.streaks} /><Explain is_={d.streaks.is_} best={d.streaks.best} best_label={d.streaks.best_label} best_id={d.streaks.best_id} for_={d.streaks.for_} /></>
            : <Missing why="No matches here yet." />}
        </Tile>
        {d.runs && <Tile span={12} title="Every team's longest runs" note={NL.runs(d)}><Grid t={d.runs} />{d.runs.note && <div className="note">{d.runs.note}</div>}</Tile>}
        {tl && <Tile span={12} title="Record timeline" note={tl.none ? undefined : NL.timeline(d)}>
          {tl.none ? <Missing why={tl.none} /> : <>
            <div className="drops"><Pick label="Record" value={tl.pick ?? ""} options={tl.names} set={(v) => set({ record: v })} /></div>
            {tl.throne && <><Throne t={tl.throne} /><div className="plain"><T>{tl.throne.tell}</T></div></>}
            <Explain is_={tl.is_} best={tl.best} best_label={tl.best_label} best_id={tl.best_id} for_={tl.for_ ?? ""} />
            {tl.table && <Grid t={tl.table} keep={keep} />}</>}
        </Tile>}
        {d.caption && <Tile span={12}><div className="note" style={{ marginTop: 0 }}>{d.caption}</div></Tile>}
      </div>
    </>
  );
}

function RecordGroup({ g, keep, where }: { g: NonNullable<RecordsPage["groups"]>[number]; keep: string; where?: string }) {
  return (
    <>
      <div className="itabs" style={{ marginTop: 6 }}><span className="tl2">{g.group}</span></div>
      {g.tables.map((t) => (
        // (two lists side by side; the pairs' own names need the whole line)
        <Tile key={t.title} span={t.rows.some((r) => String(r[1] ?? "").length > 34) ? 12 : 6} title={t.title} note={NL.recTable(t, where)}>
          <Grid t={t} keep={keep} />
          {t.near && <div className="note"><T>{t.near}</T></div>}
        </Tile>))}
    </>
  );
}

const RK_KEYS = ["tab", "section", "what", "players", "teams", "team", "date", "seasons"];

/** Rankings (stage 3): batters, bowlers and all-rounders on the marks out of 10, the rankings history, team ratings
 *  and every team ranked by runs and wickets up to any date. */
export function Rankings() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const want = Object.fromEntries(RK_KEYS.map((k) => [k, params.get(k) ?? ""]));
  const qs = RK_KEYS.filter((k) => want[k]).map((k) => `${k}=${encodeURIComponent(want[k]!)}`).join("&");
  const q = useQuery({ queryKey: ["rankings", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<RankingsPage>(`/api/rankings?${qs}`), placeholderData: (was) => was });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    if (changes.section) remember({ section: changes.section });
    const next: Record<string, string> = { ...want, ...changes };
    if ("section" in changes || "what" in changes) Object.assign(next, { players: "", teams: "" });
    if ("section" in changes || "tab" in changes || ("what" in changes && !want.tab!.startsWith("The great"))) next.team = "";   // (the race keeps its team from runs to wickets)
    if ("section" in changes || "seasons" in changes) next.date = "";   // (a date belongs to the seasons it was picked in)
    if ("section" in changes) next.seasons = "";
    if (nation) next.nation = nation;
    go(`/leaders/rankings?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <LeadersHead on={3} crumb="Rankings · who's on top right now" />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Ranking everyone…</div></>;
  const d = q.data;
  if (!d.choices.length) return <>{head}<div className="grid"><Tile span={12}><Missing why={d.none} /></Tile></div></>;
  const race = d.tab === "The great race", rungs = 170;      // (the ladder's own room for the gaps between the sides)
  const comps = d.choices.map((c) => c.section);
  const note = (x: string) => plural(d.choices.find((c) => c.section === x)?.matches ?? 0, "match");
  const join = (v: string[]) => v.join("|");
  return (
    <>
      {head}
      <div className="grid">
        <div className="intro">Batters, bowlers and all-rounders ranked on their marks out of 10, team ratings (Elo) and every team by runs and wickets. Recent series count most, so these move as you play.</div>
        <div className="itabs">{d.tabs.map((x, i) => (
          <button key={x} className={x === d.tab ? "on" : ""} onClick={() => set({ tab: i === 0 ? "" : x })}>{x}</button>))}</div>
        <Tile span={12} className="pickbar">
          <div className="drops">
            {d.one_only ? <Pick label="Competition" value={d.ticked[0]!} options={comps.map((c) => ({ v: c, label: c, note: note(c) }))} set={(v) => set({ section: v })} />
              : <Drop label="Competition" all={comps} on={d.ticked} set={(v) => set({ section: join(v) })} keepOne note={note} />}
            {race && d.race9 && <><Pick label="The most" value={d.race9.what} options={[{ v: "runs", label: "Runs" }, { v: "wickets", label: "Wickets" }]} set={(v) => set({ what: v === "wickets" ? "bowling" : "" })} />
              <Pick label="For" value={d.race9.team} options={d.race9.teams} set={(v) => set({ team: v === d.race9!.teams[0] ? "" : v })} /></>}
            {!race && d.tab !== d.tabs[2] && d.tab !== d.tabs[3] && <Pick label="Ranking" value={d.what} options={d.kinds.map((k) => ({ v: k.id, label: k.label }))} set={(v) => set({ what: v })} />}
            {d.tab === d.tabs[1] && d.players && <Drop label="Players to draw" all={d.players} on={d.picked ?? []} set={(v) => set({ players: join(v) })} none="The top five now" />}
            {d.tab === d.tabs[2] && d.teams && <Drop label="Teams to draw" all={d.teams} on={d.picked ?? []} set={(v) => set({ teams: join(v) })} none="The top four" />}
            {d.tab === d.tabs[3] && d.seasons && <Drop label="Seasons" all={d.seasons} on={d.picked_seasons ?? []} set={(v) => set({ seasons: join(v) })} none="All seasons" />}
            {d.tab === d.tabs[3] && d.date && <div className="drop"><label className="droplab" htmlFor="rk-date">Up to</label>
              <DatePick id="rk-date" must value={d.date} min={d.first ?? d.date} max={d.last ?? d.date} open={d.date} label="Up to" onChange={(v) => v && set({ date: v })} /></div>}
            {d.tab === d.tabs[3] && d.ends && d.ends.length > 0 && <Pick label="Jump to" value={d.ends.find((e) => e.date === d.date)?.date ?? ""}
              options={[...(d.ends.some((e) => e.date === d.date) ? [] : [{ v: "", label: "Pick a season's end" }]), ...d.ends.map((e) => ({ v: e.date, label: e.label }))]}
              set={(v) => v && set({ date: v })} />}
          </div>
          {d.tab === d.tabs[0] && d.rule && <div className="note">{d.rule}</div>}
          {d.one_only && <div className="note">{d.one_only}</div>}
        </Tile>
        {d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : null}
        {d.tab === d.tabs[0] && <>
          {d.rows && <Tile span={12} title="The rankings" right="point at a rating for how it's worked out" note={NL.rankTable(d)}>
            <Cut rows={d.rows}>{(rows) => { const teams = rows.map((r) => r.team); return (
            <div className="scrollx"><table className="c"><thead><tr><th className="r">#</th><th className="lead">Player</th><th>Team</th><th className="r">Rating</th><th>Move</th>
              <th className="r">Peak</th><th>When</th><th className="r">At No. 1</th><th className="r">Inns</th><th className="r">Series</th></tr></thead>
              <tbody>{rows.map((r) => (
                <tr key={r.player} className={r.mine ? "me" : ""}><td className="r"><span className="tn">{r.rank}</span></td>
                  <td className="lead"><span className="why"><T>{r.player}</T></span></td><td><TeamIn team={r.team} all={teams} /></td>
                  <td className="r"><span className="tn how-tip" title={r.how}>{r.rating}</span></td>
                  <td><span className={`why ${r.move.startsWith("▲") ? "up" : r.move.startsWith("▼") ? "down" : ""}`}>{r.move}</span></td>
                  <td className="r"><span className="tn">{r.peak}</span></td><td><span className="why">{r.peak_date}</span></td>
                  <td className="r"><span className="tn">{r.at_one}</span></td><td className="r"><span className="tn">{r.inns}</span></td>
                  <td className="r"><span className="tn">{r.series}</span></td></tr>))}</tbody></table></div>); }}</Cut>
            <div className="note">Move: places up or down since before the competition's last match day. At No. 1: matches played in the competition while
              they were top. Peak: the best rating they reached, and when.</div></Tile>}
          {d.board && "what" in d && d.board && !("own" in d.board) && <Tile span={d.near?.length ? 7 : 12} title="The rankings board" right={`${d.kinds.find((k) => k.id === d.what)?.label.toLowerCase()} · ${d.latest || "now"}`} note={NL.rankBoard(d)}>
            <RankingsBoard b={d.board} /><div className="plain"><T>{d.board.tell}</T></div><Explain {...three(d.board)} /></Tile>}
          {d.table && <Tile span={12} title="The rankings" right="each competition's rating, combined by innings" note={NL.rankCombined(d)}><Grid t={d.table} /></Tile>}
          {d.near && d.near.length > 0 && <Tile span={5} title="Not ranked yet" right={d.need ? `${d.need} innings needed` : undefined} note={NL.near(d)}>
            <Cut rows={d.near} part={[11, 8]}>{(near) => { const teams = near.map((r) => r.team), needs = near.map((r) => r.needs); return (
            <table className="c"><thead><tr><th>Player</th><th>Team</th><th className="r">Inns</th><th className="r">Rating so far</th><th>Still needs</th></tr></thead>
              <tbody>{near.map((r) => <tr key={r.player}><td><span className="why"><T>{r.player}</T></span></td><td><TeamIn team={r.team} all={teams} /></td>
                <td className="r"><span className="tn">{r.inns}</span></td><td className="r"><span className="tn">{r.rating}</span></td><td><WordIn v={r.needs} all={needs} /></td></tr>)}</tbody></table>); }}</Cut>
          </Tile>}
        </>}
        {d.tab === d.tabs[1] && !d.none && <>
          {d.race67 && <Tile span={12} title="The race for number one" right={d.race67.days.length < d.race67.of ? `${d.race67.days.length} of the ${thou(d.race67.of)} match days` : "match day by match day"} note={NL.race67(d)}>
            <PlaceRace r={d.race67} /><RaceRest r={d.race67} />{d.race67.tell && <div className="plain"><T>{d.race67.tell}</T></div>}<Explain {...three(d.race67)} /></Tile>}
          {d.cards && d.cards.rows.length > 0 && <Tile span={12} title={d.cards.rows.length === 1 ? "The one followed" : "A card each"} right={`${d.kinds.find((k) => k.id === d.what)?.label.toLowerCase()} · ${d.where}`} note={NL.cards67(d)}>
            <RankCards c={d.cards} />{d.cards.tell && <div className="plain"><T>{d.cards.tell}</T></div>}<Explain {...three(d.cards)} /></Tile>}
          {d.thrones && <Tile span={12} title="Who sat on top, and for how long" right={plural(d.thrones.reigns.length, "reign")} note={NL.reigns(d)}>
            <Thrones t={d.thrones} /><div className="plain"><T>{d.thrones.tell}</T></div><Explain {...three(d.thrones)} /></Tile>}
          {d.peaks && <Tile span={6} title="Best ever, and where they are today" note={NL.peaks(d)}>
            <BestEver p={d.peaks} /><div className="plain"><T>{d.peaks.tell}</T></div><Explain {...three(d.peaks)} /></Tile>}
          {d.peaks && <Tile span={6} title={d.peaks.rows.length < 3 ? "The highest ever" : "The three highest ever"} note={NL.peaks(d)}>
            <RatingPodium p={d.peaks} /><div className="plain"><T>{d.peaks.podium}</T></div><Explain {...three(d.peaks.podium_lines)} /></Tile>}
          {d.reigns && <Tile span={12} title="No. 1 reigns, one by one" right="newest first" note={NL.reigns(d)}><Grid t={d.reigns} />{d.reigns.note && <div className="note">{d.reigns.note}</div>}</Tile>}
        </>}
        {d.tab === d.tabs[2] && !d.none && <>
          {d.race && <Tile span={12} title="The rank race" right={d.race.by === "season" ? "place by rating, season by season" : "place by rating, through the career"} note={NL.rankRace(d)}>
            <RankRaceChart race={d.race} />
            <Explain is_={d.race.is_} best={d.race.best} best_label={d.race.best_label} best_id={d.race.best_id} for_={d.race.for_} /></Tile>}
          {d.board && "own" in d.board && <Tile span={12} title="The strength board" right={`every side's rating · ${d.ticked[0]}`} note={NL.eloLines(d)}>
            <StrengthBoard s={d.board} />{d.board.tell && <div className="plain">{d.board.tell}</div>}<Explain {...three(d.board)} />
            {d.note && <div className="note">{d.note}</div>}</Tile>}
          {d.elo && <Tile span={5} title="Team ratings now" right="by Elo" note={NL.elo(d)}><div data-chart className="rl-1"><Rungs list={d.elo.ladder.map((x, i) => ({ ...x, place: i + 1 }))} team={d.elo.own ?? ""} room={rungs} /></div>
            <Explain is_={d.elo.is_} best={d.elo.best} best_label={d.elo.best_label} best_id={d.elo.best_id} for_={d.elo.for_} /></Tile>}
          {d.units && <Tile span={7} title="Batting and bowling ratings" right="each half of every team, 1000 = average" note={NL.units(d)}><Grid t={d.units} short={{ part: [Math.max(13, d.elo?.ladder.length ?? 0), 10] }} />{/* (as long as the ladder beside it: ten of 25 sides left half the tile's height empty) */}
            {d.units.note && <div className="note">{d.units.note}</div>}</Tile>}
          {d.teams && <Tile span={12} title="Did they do what they should?" right={`${d.team} · ${d.ticked[0]} · the latest first`} note={d.should ? NL.should(d) : undefined}>
            <div className="drops"><Pick label="Team" value={d.team ?? ""} options={d.teams} set={(v) => set({ team: v })} /></div>
            {d.should ? <><Should d={d.should} /><div className="plain">{d.should.tell}</div><Explain {...three(d.should)} /></> : <Missing why="No match with a result yet." />}
          </Tile>}
        </>}
        {d.tab === d.tabs[3] && !d.none && <>
          {d.two && <Tile span={12} title="The runs table and the wickets table" right={d.date ? `up to ${dayY(d.date)}` : undefined} note={NL.totalsTwo(d)}><RunsAndWickets d={d.two} />
            <div className="plain">{d.two.tell}</div><Explain {...three(d.two)} /></Tile>}
          {d.table && <Tile span={12} title="Every team by runs and wickets" note={NL.totals(d)}><Grid t={d.table} />{d.table.note && <div className="note">{d.table.note}</div>}</Tile>}
        </>}
        {race && d.race9 && <Tile span={12} title={`The great race · ${d.race9.what} in ${d.where ?? d.ticked[0]}${d.race9.team === d.race9.teams[0] ? "" : ` for ${d.race9.team}`}`} right={`${d.race9.by} by ${d.race9.by}`} note={N9.race(d.race9)}>
          <GreatRace r={d.race9} /></Tile>}
      </div>
    </>
  );
}

const HALL_KEYS = ["tab", "section", "season", "team"];

const NO_PLAQUES: NonNullable<HallPage["plaques"]> = [];

/** Hall of fame (stage 3): inductions with their plaques and who's next in, Player of the Match, the best batting
 *  duos, the best all-round matches and the firsts timeline. */
export function HallOfFame() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const want = Object.fromEntries(HALL_KEYS.map((k) => [k, params.get(k) ?? ""]));
  const qs = HALL_KEYS.filter((k) => want[k]).map((k) => `${k}=${encodeURIComponent(want[k]!)}`).join("&");
  const q = useQuery({ queryKey: ["hall", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<HallPage>(`/api/hall?${qs}`), placeholderData: (was) => was });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const [kind, setKind] = useState("all");
  const [fmts, setFmts] = useState<string[]>([]);      // the firsts timeline: every format, or the ones ticked
  const [plaques, restPlaques] = useCut(q.data?.plaques ?? NO_PLAQUES, { wide: [15, 12], part: [15, 12] });
  const set = (changes: Record<string, string>) => {
    if (changes.section) remember({ section: changes.section });
    const next: Record<string, string> = { ...want, ...changes };
    if ("section" in changes) next.season = "";
    if (nation) next.nation = nation;
    go(`/leaders/hall?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <LeadersHead on={2} crumb="Hall of fame · the big performers" />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Opening the Hall of fame…</div></>;
  const d = q.data;
  if (!d.choices.length) return <>{head}<div className="grid"><Tile span={12}><Missing why={d.none} /></Tile></div></>;
  const comps = d.choices.map((c) => c.section);
  const note = (x: string) => plural(d.choices.find((c) => c.section === x)?.matches ?? 0, "match");
  const firsts = d.tab === "Firsts", ind = d.tab === "Inductions";
  const played = comps.filter((c) => (d.events ?? []).some((e) => e.section === c));
  const nextIn = { team: (d.next ?? []).map((r) => r.team), section: (d.next ?? []).map((r) => r.section ?? ""), needs: (d.next ?? []).map((r) => r.needs) };
  const events = (d.events ?? []).filter((e) => (kind === "all" || e.kind === kind) && (!fmts.length || fmts.includes(e.section)));
  const years = [...new Set(events.map((e) => e.year))];
  return (
    <>
      {head}
      <div className="grid">
        <div className="intro">Players inducted when they reach a milestone, the Player of the Match awards, the best batting pairs, the best all-round performances in a single match, and every first.</div>
        <div className="itabs">{d.tabs.map((x, i) => (
          <button key={x} className={x === d.tab ? "on" : ""} onClick={() => set({ tab: i === 0 ? "" : x })}>{x}</button>))}</div>
        <Tile span={12} className="pickbar">
          <div className="drops">
            {firsts ? <><Pick label="Team" value={d.team ?? ""} options={d.teams ?? []} set={(v) => set({ team: v })} />
              <Pick label="Show" value={kind} options={[{ v: "all", label: "Everything" }, { v: "team", label: "The team's firsts" }, { v: "player", label: "Its players' firsts" }]} set={setKind} />
              {played.length > 1 && <Drop label="Competition" all={played} on={fmts.length ? fmts : played} keepOne local set={(v) => setFmts(v.length === played.length ? [] : v)} note={note} />}</>
              : <><Drop label="Competition" all={comps} on={d.ticked} set={(v) => set({ section: v.join("|") })} keepOne note={note} />
                {!ind && <Drop label="Seasons" all={d.seasons} on={d.picked_seasons ?? []} set={(v) => set({ season: v.join("|") })} none="All seasons" />}</>}
          </div>
          {ind && d.rule && <div className="note">{d.rule}</div>}
          {firsts && <div className="note">Every first in {poss(d.team)} career and its players': first match and win in each format, against each side, series and
            titles, big totals and chases; its players' first fifties, hundreds, five-fors, big stands, awards, No. 1 rankings and Hall of fame entries.</div>}
        </Tile>
        {d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : null}
        {ind && <>
          {plaques.map((p) => (
            <Tile key={p.player + (p.section ?? "")} span={4} title={p.player} right={p.section ? `${p.team} · ${fmtsOf(p.section)}` : p.team} className={`plaque${p.mine ? " mine" : ""}`} note={NL.plaque(d, p)}>
              <div className="plain"><b>Inducted {p.date}</b> <span style={{ whiteSpace: "nowrap" }}>(<MatchLink id={p.id} className="lk">the match</MatchLink>)</span></div>
              <div className="plain">{p.route}{p.also ? ` · also ${p.also}` : ""}</div>
              <div className="note">{p.figures}</div>
              {p.moments.length > 0 && <><div className="glabel" style={{ marginTop: 8 }}>Best moments</div>
                <ul className="dots">{p.moments.map((x) => <li key={x.id + x.what}><MatchLink id={x.id} className="lk">{x.what}</MatchLink> <span className="why">{x.date}</span></li>)}</ul></>}
            </Tile>))}
          {restPlaques && <div style={{ gridColumn: "1 / -1" }}>{restPlaques}</div>}
          {d.next && d.next.length > 0 && <Tile span={12} title="Next in" right="the closest, and what each still needs" note={NL.nextIn(d)}>
            <table className="c"><thead><tr><th>Player</th><th>Team</th>{d.ticked.length > 1 && <th>Competition</th>}<th className="r">How close</th><th>Still needs</th></tr></thead>
              <tbody>{d.next.map((r) => <tr key={r.player + (r.section ?? "")}><td><span className="why"><T>{r.player}</T></span></td><td><TeamIn team={r.team} all={nextIn.team} /></td>
                {d.ticked.length > 1 && <td><WordIn v={r.section ?? ""} all={nextIn.section} /></td>}<td className="r"><span className="tn">{r.share}%</span></td><td><WordIn v={r.needs} all={nextIn.needs} /></td></tr>)}</tbody></table></Tile>}
        </>}
        {d.tab === "Player of the Match" && d.shelf && <Tile span={7} title="The medal shelf" right="Player of the Match" note={NL.shelf(d)}><MedalShelf d={d.shelf} />
          <div className="plain">{d.shelf.tell}</div><Explain {...three(d.shelf)} />{d.note && <div className="note">{d.note}</div>}</Tile>}
        {(d.tab === "Batting duos" || d.tab === "All-round matches") && d.bars && <Tile span={d.tab === "All-round matches" ? 12 : 7}
          title={d.tab === "Batting duos" ? "Most runs together" : "Best all-round matches"} note={NL.hallBars(d)}>
          <RankBars rows={d.bars.rows} reference={null} decimals={0} best />
          <Explain is_={d.bars.is_} best={d.bars.best} best_label={d.bars.best_label} best_id={d.bars.best_id} for_={d.bars.for_} />
          {d.note && <div className="note">{d.note}</div>}</Tile>}
        {d.tab === "Player of the Match" && <Tile span={5} title="Big-game players" right="awards in knockouts and finals" note={d.big ? NL.big(d) : undefined}>
          {d.big ? <Grid t={d.big} /> : <Missing why="No knockout matches here yet." />}</Tile>}
        {d.tab === "Batting duos" && d.table && <Tile span={12} title="The best batting duos" note={NL.duos(d)}><Grid t={d.table} />{d.table.note && <div className="note">{d.table.note}</div>}</Tile>}
        {firsts && events.length > 0 && <Tile span={12} title={`Firsts · ${d.team}`} right={`${events.length} so far`} note={NL.firsts(d)}>
          <div className="timeline">{years.map((y) => (
            <div key={y} className="tyear"><div className="ty">{y}</div>
              {events.filter((e) => e.year === y).map((e, i) => (
                <div key={i} className={`tev ${e.kind}`}><span className="td">{e.date.slice(0, 6)}</span>
                  <span className="tw"><b>{e.what}</b> <T>{e.who}</T></span>
                  {e.id ? <MatchLink id={e.id} className="lk">match</MatchLink> : <span />}</div>))}</div>))}</div>
        </Tile>}
      </div>
    </>
  );
}

/** One milestone race: the landmark, each runner with their total, what they still need and the matches it takes at
 *  their pace, the one there first lit. */
function RaceRow({ r, several }: { r: Race; several: boolean }) {
  const unit = r.what === "runs" ? "runs" : "wickets";
  return (
    <div style={{ marginBottom: 12 }}>
      <div className="plain"><b>{r.close ? "🏁 " : ""}Race to {r.landmark.toLocaleString("en-GB")} {unit}</b>{several ? ` · ${r.section}` : ""}</div>
      <table className="c"><tbody>{r.runners.map((x) => (
        <tr key={x.player} className={x.mine ? "me" : undefined}><td><span className="cell"><Logo team={x.team} size={ROW} room={r.runners.map((y) => y.team)} /><PName p={x.player} px={18} />{x.player === r.leader && <span className="how">there first</span>}</span></td>
          <td className="r"><span className="tn">{x.total.toLocaleString("en-GB")}</span></td>
          <td><span className="how">needs {x.need.toLocaleString("en-GB")}{x.games != null ? `: about ${x.games} more match${x.games === 1 ? "" : "es"} at their pace${x.when ? `, ${x.when}` : ""}` : ": no recent " + unit}</span></td></tr>))}</tbody></table>
    </div>
  );
}
