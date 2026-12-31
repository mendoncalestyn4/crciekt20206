// Insights (stage 3): questions about whole competitions: every format together, one, or any ticked (your rule of 23 December),
// each against its own usual; only what plans one match is one at a time. Is this total enough, the score to aim for against every side (new, your answer 7), the chase calculator, home
// advantage, season by season, breakout players and innings by innings. Every number comes from the server
// (server/insightspage.py); the page only shows it.
import { BowlAgainst, SpellBrings, SpellKinds, Tell, WhoAndHow } from "../kit/bowlerlook";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState, type ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { get, type AnalyticsPage, type ArcTable, type FamiliesT, type InsightsPage, type NGrid, remember } from "../api";
import { Drop, Explain, Formats, Missing, Num, Pick, Tile, three } from "../kit/base";
import { PName } from "../kit/base";
import { LandmarkRoads, MonthPiles } from "../kit/insightcharts";
import { Chased, Families, HomeBoards, HomeSides, OwnHome, ParBoards, PitchWear, ThenNow, ThreeAnswers, ThreeTotals, TrendWall, WinsGrid } from "../kit/insightlook";
import { CupNight } from "../kit/cuplook";
import { RunRing } from "../kit/oppolook";
import { Against, BatterBoxes, Flags, LuckColumns, LuckDial, Phases } from "../kit/boxlook";
import { Breakouts, Improved } from "../kit/winnerslook";
import { GivenGot } from "../kit/deepbat";
import { ArcLines, HomeBars } from "../kit/insights";
import { ChaseBars, Handbook, Slumps } from "../kit/round9";
import { BesideUsual, Groups, TossRings } from "../kit/tosslook";
import { BowlersPlan, Situations, Wheel } from "../kit/playerlook";
import { Cabinet } from "../kit/teamlook";
import { Grid, SignedBars, TeamIn, WordIn } from "../kit/teams";
import { ChanceLine } from "../kit/ranklook";
import { EasyHard, EveryBall } from "../kit/seasonboards";
import { ElevenSteps, HeroRing, NextOne, PlaceCards, RunChains, SeasonPairs } from "../kit/upclose";
import { T } from "../shell/names";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import * as NI from "../notes/insights";
import * as N9 from "../notes/round9";
import { aAn, plural } from "../format";
import { poss } from "../notes/common";

export const INSIGHT_PAGES = [{ label: "Insights", to: "/insights" }, { label: "Analytics", to: "/insights/analytics" }];

export function InsightsHead({ on, crumb }: { on: number; crumb: string }) {
  const go = useNavigate();
  const { nation } = useShell();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  return <Head title="Insights" crumb={crumb} chips={INSIGHT_PAGES.map((p) => p.label)} on={on} onChip={(i) => go(`${INSIGHT_PAGES[i]!.to}${keep}`)} />;
}

const KEYS = ["tab", "section", "season", "team", "score", "target", "now", "down", "left", "min", "formats", "what", "order", "player", "cup"];

/** A number typed into the page: sent once you stop typing (or press Enter), so a three-figure score isn't asked for
 *  three times on the way. */
function Typed({ id, label, value, min, max, set }: { id: string; label: string; value: number; min: number; max: number; set: (v: string) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  useEffect(() => {
    if (text === String(value) || text.trim() === "" || !Number.isFinite(Number(text))) return;
    const wait = window.setTimeout(() => set(text), 450);
    return () => window.clearTimeout(wait);
  }, [text, value, set]);
  return (
    <div className="drop"><label className="droplab" htmlFor={id}>{label}</label>
      <input id={id} className="typed num" type="number" min={min} max={max} value={text} onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && text.trim() !== "") set(text); }} /></div>
  );
}

export function Insights() {
  const { career, noCareer, nation } = useShell();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const [params] = useSearchParams();
  const go = useNavigate();
  const want = Object.fromEntries(KEYS.map((k) => [k, params.get(k) ?? ""]));
  const qs = KEYS.filter((k) => want[k]).map((k) => `${k}=${encodeURIComponent(want[k]!)}`).join("&");
  const q = useQuery({ queryKey: ["insights", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<InsightsPage>(`/api/insights?${qs}`), placeholderData: (was) => was });   // the page stays while the next answer comes
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    if (changes.section) remember({ section: changes.section });
    const next: Record<string, string> = { ...want, ...changes };
    if ("section" in changes) Object.assign(next, { season: "", score: "", target: "", now: "", left: "" });
    if ("tab" in changes) Object.assign(next, { season: "", score: "", target: "", now: "", down: "", left: "", min: "", formats: "", what: "", order: "", player: "", cup: "" });
    if (nation) next.nation = nation;
    go(`/insights?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <InsightsHead on={0} crumb="The bigger picture · what wins games here" />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Working it out…</div></>;
  const d = q.data, fades = { teams: d.fading?.rows?.map((r) => r.team) ?? [], whats: d.fading?.rows?.map((r) => r.what) ?? [], picks: d.fading?.rows?.map((r) => r.pick) ?? [] };
  if (!d.choices.length) return <>{head}<div className="grid"><Tile span={12}><Missing why={d.none} /></Tile></div></>;
  const tab = d.tab;
  const note = (x: string) => plural(d.choices.find((c) => c.section === x)?.matches ?? 0, "match");
  const comp = !d.options?.length ? null : d.one_only
    ? <Pick label="Competition" value={d.section ?? ""} options={d.options.map((c) => ({ v: c, label: c, note: note(c) }))} set={(v) => set({ section: v })} />
    : <Drop label="Competition" all={d.options} on={d.ticked ?? []} set={(v) => set({ section: v.join("|") })} keepOne note={note} />;
  const oneOnly = d.one_only ? <div className="note">{d.one_only}</div> : null;
  return (
    <>
      {head}
      <div className="grid">
        <div className="intro">Questions about whole competitions, together or one by one: what total wins games, how much home matters, how scoring changes from season to
          season, and who has suddenly got better.</div>
        <div className="itabs">{d.tabs.map((x, i) => (
          <button key={x} className={x === tab ? "on" : ""} onClick={() => set({ tab: i === 0 ? "" : x })}>{x}</button>))}</div>

        {tab === d.tabs[0] && <>
          <Tile span={12} className="pickbar"><div className="drops">
            {comp}
            {d.seasons && <Pick label="Season" value={d.season ?? ""} options={[{ v: "", label: "All seasons" }, ...d.seasons]} set={(v) => set({ season: v })} />}
            {d.score != null && <Typed id="in-score" label={d.several ? "Share of the usual total (%)" : `Type ${aAn(d.what ?? "")} ${d.what}`} value={d.score} min={0} max={d.several ? 400 : 1500} set={(v) => set({ score: v })} />}
            {d.teams && <Pick label="Only this team's games" value={d.team ?? ""} options={d.teams} set={(v) => set({ team: v })} />}
          </div></Tile>
          {d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : <>
            {d.goals && <Tile span={12} title="Three totals to aim for" right="batting first" note={NI.goals(d)}>
              <ThreeTotals g={d.goals} /><div className="plain">{d.goals.tell}</div><Explain {...three(d.goals)} />{d.goals.note && <div className="note">{d.goals.note}</div>}</Tile>}
            {d.flags && <Tile span={12} title="How safe is your score?" right={`batting first · ${d.where ?? d.section}`} note={NI.flags(d)}>
              <Flags d={d.flags} /><Explain {...three(d.flags)} /></Tile>}
            {d.board && <Tile span={12} title={d.board.label} note={NI.board(d)}>
              <div className="kpis"><div><span>Won with {d.score}{d.several ? "% of the usual total" : ""} or more</span><Num v={d.board.pct} px={56} /></div></div>
              <div className="plain" style={{ marginTop: 6 }}>{d.board.line}. {d.board.res}.</div></Tile>}
            {d.means && <Tile span={12} title="What that is in runs" right="in each competition" note={NI.means(d)}><Grid t={d.means} />{d.means.note && <div className="note">{d.means.note}</div>}</Tile>}
            {d.sides?.map((s) => (
              <Tile key={s.title} span={6} title={<T>{s.title}</T>} note={NI.side(d, s)}>
                {s.none ? <div className="plain">{s.none}</div> : <>
                  <div className="kpis"><div><span>{s.label}</span><Num v={s.value} px={44} />{s.small && <span className="why" style={{ marginLeft: 10 }}>{s.small}</span>}</div></div>
                  <div className="note">{s.note}</div></>}
              </Tile>))}
            {d.sides_note && <div className="note" style={{ gridColumn: "span 12" }}>{d.sides_note}</div>}
            {d.against && <Tile span={12} title="Enough against whom?" right={`batting first · ${d.where ?? d.section}`} note={NI.against(d)}>
              <Against d={d.against} /><div className="plain">{d.against.tell}</div><Explain {...three(d.against)} /></Tile>}
          </>}
        </>}

        {tab === d.tabs[1] && <>
          <Tile span={12} className="pickbar"><div className="drops">
            {comp}
            {d.teams && <Pick label="Team" value={d.team ?? ""} options={d.teams} set={(v) => set({ team: v })} />}
          </div>{oneOnly}</Tile>
          <Tile span={12} title={d.kind === "multi" ? `🎯 ${d.team}: first-innings totals that won, drew and lost` : `🎯 ${d.team}: the score to aim for batting first`} note={d.aim ? NI.aim(d) : undefined}>
            {d.aim_none ? <Missing why={d.aim_none} /> : d.aim && <><Grid t={d.aim} />{d.aim.note && <div className="note"><T>{d.aim.note}</T></div>}</>}
            {d.aim_lines && <Explain {...three(d.aim_lines)} />}
          </Tile>
          {d.rings && <Tile span={12} title="Win the toss: bat or bowl?" right={`${d.team} · ${d.where}`} note={NI.rings(d)}><TossRings d={d.rings} /><div className="plain">{d.rings.tell}</div><Explain {...three(d.rings)} /></Tile>}
          {d.groups && <Tile span={12} title="Giants, equals and small fry" right={`${d.team} · by the ratings before each match`} note={NI.groups(d)}><Groups d={d.groups} /><div className="plain">{d.groups.tell}</div><Explain {...three(d.groups)} /></Tile>}
        </>}

        {tab === d.tabs[2] && <>
          <Tile span={12} className="pickbar"><div className="drops">
            {comp}
            {d.target != null && <Typed id="in-target" label="Target" value={d.target} min={1} max={1000} set={(v) => set({ target: v })} />}
            {d.now != null && <Typed id="in-now" label="Score now" value={d.now} min={0} max={1000} set={(v) => set({ now: v })} />}
            {d.down != null && <Pick label="Wickets down" value={String(d.down)} options={Array.from({ length: 10 }, (_, i) => String(i))} set={(v) => set({ down: v })} />}
            {d.chase && <Typed id="in-left" label="Overs left" value={d.chase.left} min={1} max={d.chase.longest} set={(v) => set({ left: v })} />}
          </div>{oneOnly}</Tile>
          <Tile span={12} title="The chasing side's chance" right={d.chase ? "with the time left counted" : undefined} note={d.won ? undefined : d.chase ? N9.chaseTime(d.chase) : NI.chase(d)}>
            {d.won ? <div className="plain">{d.won}</div> : <>
              <div className="kpis">{d.kpis?.map((k) => <div key={k.k}><span>{k.k}</span><Num v={k.v} px={48} /></div>)}</div>
              <div className="plain" style={{ marginTop: 8 }}>{d.line}</div>
              {d.chase ? <><div style={{ marginTop: 10 }}><Grid t={d.chase.wickets} /></div><ChaseBars c={d.chase} /><div className="note">{d.chase.note}</div></>
                : d.table && <div style={{ marginTop: 10 }}><Grid t={d.table} />{d.table.note && <div className="note">{d.table.note}</div>}</div>}</>}
          </Tile>
          {d.chased && <ChasedTile d={d} />}
        </>}

        {tab === d.tabs[3] && (d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : d.home && <>
          <Tile span={12} className="pickbar"><div className="drops">{comp}</div></Tile>
          {d.boards && <Tile span={12} title="Home against away, on the scoreboard" right="every match at a home ground" note={NI.homeBoards(d)}>
            <HomeBoards h={d.boards} /><div className="plain">{d.boards.tell}</div><Explain {...three(d.boards)} />
            {d.home.rows.length > 1 && <details className="more"><summary>Competition by competition: won at home, won away and neither</summary><HomeBars rows={d.home.rows} /><Explain {...three(d.home)} /></details>}</Tile>}
          {d.sides_ && <Tile span={12} title="Who's hard to beat at home?" right={`${plural(d.sides_.rows.length, "side")}, the biggest gain from home first`} note={NI.homeSides(d)}>
            <HomeSides d={d.sides_} /><div className="plain"><T>{d.sides_.tell}</T></div><Explain {...three(d.sides_)} />
            {d.sides_.few > 0 && <div className="note">{plural(d.sides_.few, "side")} left out: fewer than {d.sides_.least} matches at home or away.</div>}</Tile>}
          {d.own && <Tile span={12} title={`${d.own.team}, home and away`} right="against everybody" note={d.own.home ? NI.ownHome(d) : undefined}>
            <div className="drops"><Pick label="Team" value={d.own.team} options={d.own.teams} set={(v) => set({ team: v })} /></div>
            <OwnHome o={d.own} />{d.own.tell && <div className="plain">{d.own.tell}</div>}{d.own.is_ && <Explain is_={d.own.is_} best={d.own.best} best_label={d.own.best_label} for_={d.own.for_} />}</Tile>}</>)}

        {tab === d.tabs[4] && <>
          <Tile span={12} className="pickbar"><div className="drops">{comp}</div>{d.seasons_note && <div className="note">{d.seasons_note}</div>}</Tile>
          {d.one && <Tile span={12}><div className="plain">{d.one}</div></Tile>}
          {d.wall && <Tile span={12} title="Six trends on one wall" right={d.wall.span} note={NI.wall(d)}>
            <TrendWall w={d.wall} /><div className="plain">{d.wall.tell}</div>
            <Explain is_={`Six measures of ${d.where ?? "it"}, season by season: the line is the figure, the grey band is what's normal here (most seasons are in it), and the label says whether it's really going anywhere.`}
              best={(d.charts ?? []).filter((c) => c.best).map((c) => `${c.label.split(" (")[0]}: ${c.best!.replace(/\.$/, "")}`).join("; ")} best_label="First to latest" for_="Whether the game is changing: batting easier or harder, scoring faster, more in boundaries, and whether batting first pays." />
            {d.by_season && <details className="more"><summary>Every season's figures</summary><Grid t={d.by_season} /></details>}</Tile>}
          {d.then && <Tile span={12} title="Then and now" right={d.then.cards.some((c) => c.was.includes(" and ")) ? "the first seasons against the latest" : "the first season against the latest"} note={NI.then(d)}>
            <ThenNow t={d.then} /><div className="plain">{d.then.tell}</div>
            <Explain is_={`A card for each measure: what it was in the ${d.then.cards.some((c) => c.was.includes(" and ")) ? "first two seasons, what it is in the latest two" : "first season, what it is in the latest"}, and the change (seasons count by their matches).`} best={d.then.cards.map((c) => `${c.label.split(" (")[0]} ${c.change}${c.change.endsWith("%") ? "" : /^\D?1$/.test(c.change) ? " point" : " points"}`).join("; ")} best_label="The change"
              for_="What's different from when this career began. Five in every 100 or more (three points for a share) is a change; less than that is noise." /></Tile>}
        </>}

        {tab === d.tabs[5] && <>
          <Tile span={12} className="pickbar"><div className="drops">
            {comp}
            {d.seasons && <Pick label="Season" value={d.season ?? ""} options={d.seasons} set={(v) => set({ season: v })} />}
            {d.mins && d.earlier && <Pick label="Minimum innings in both" value={String(d.min)} options={d.mins.map(String)} set={(v) => set({ min: v })} />}
          </div>
          {d.earlier && <div className="note">Innings needed in this season and in the earlier ones.</div>}</Tile>
          {d.first ? <Tile span={12}><div className="plain">{d.first}</div></Tile> : <>
            {d.improved_none && <Tile span={12} title="Breakout of the season"><div className="plain">{d.improved_none}</div></Tile>}
            {d.stars && <Tile span={6} title="Breakout of the season" right={d.season} note={NI.stars(d)}><Breakouts d={d.stars} /><div className="plain">{d.stars.tell}</div><Explain {...three(d.stars)} /></Tile>}
            {d.improved && <Tile span={6} title="The most improved" right={d.season} note={NI.improved(d)}><Improved d={d.improved} /><div className="plain">{d.improved.tell}</div><Explain {...three(d.improved)} /></Tile>}
            {d.fading && <Tile span={12} title={d.fading.title} right={d.fading.sub} note={NI.fading(d)}>
              {d.fading.none ? <div className="plain">{d.fading.none}</div> : <><table className="c"><thead><tr><th>Player</th><th>Team</th><th>Fading in</th>
                <th className="r">Drop</th><th>Suggested replacement</th></tr></thead><tbody>{d.fading.rows?.map((r) => (
                <tr key={r.player + r.what}><td><PName p={r.player} px={21} /><div className="how">{r.line}</div></td><td><TeamIn team={r.team} all={fades.teams} /></td>
                  <td><WordIn v={r.what} all={fades.whats} /></td><td className="r"><span className="tn">{r.drop}</span></td><td><WordIn v={r.pick} all={fades.picks} /></td></tr>))}</tbody></table>
                {d.fading.note && <div className="note">{d.fading.note}</div>}</>}</Tile>}
            {d.note && <div className="note" style={{ gridColumn: "span 12" }}>{d.note}</div>}
          </>}
        </>}

        {tab === d.tabs[6] && (d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : <>
          <Tile span={12} className="pickbar"><div className="drops">{comp}</div></Tile>
          <Tile span={12} title="Watch the pitch wear" right="each innings of the match" note={d.innings ? NI.innings(d) : undefined}>
            {d.innings_none ? <div className="plain">{d.innings_none}</div> : d.innings && <><PitchWear w={d.innings.wear} /><div className="plain">{d.innings.wear.tell}</div><Explain {...three(d.innings)} /></>}
          </Tile>
          {d.chased && <ChasedTile d={d} />}
          <Tile span={6} title="First-innings lead" right="the side that led" note={d.lead ? NI.lead(d) : undefined}>
            {d.lead_none ? <div className="plain">{d.lead_none}</div> : d.lead && <><Grid t={d.lead} />{d.lead.note && <div className="note">{d.lead.note}</div>}</>}
          </Tile>
          <Tile span={6} title="Follow-on and declarations" right="how often each won" note={d.follow ? NI.follow(d) : undefined}>
            {d.follow_none ? <div className="plain">{d.follow_none}</div> : d.follow && <><Grid t={d.follow} />{d.follow.note && <div className="note">{d.follow.note}</div>}</>}
          </Tile>
        </>)}

        {tab === "Career arc" && <>
          <Tile span={12} className="pickbar"><div className="drops">{comp}{d.teams && <Pick label="Team" value={d.team ?? ""} options={d.teams} set={(v) => set({ team: v })} />}</div></Tile>
          {d.phases && <Tile span={12} title="Rising, holding, fading" right={`${d.phases.team} · ${d.where ?? d.section}`} note={NI.phases(d)}>
            {d.phases.none ? <div className="plain">{d.phases.none}</div> : <><Phases d={d.phases} several={(d.ticked?.length ?? 1) > 1} /><div className="plain"><T>{d.phases.tell}</T></div><Explain {...three(d.phases)} /></>}</Tile>}
          {d.arc_none ? <Tile span={12}><div className="plain">{d.arc_none}</div></Tile> : <>
            {d.arc_mine && <ArcTiles t={d.arc_mine} note={d.arc_note} />}
            {d.arc_top && <ArcTiles t={d.arc_top} note={d.arc_note} />}
            {d.arc_charts?.map((c) => <Tile key={c.id} span={6} title={c.title} right={c.sub} note={c.none ? undefined : NI.arcChart(c, d.arc_note)}>
              {c.none ? <div className="plain">{c.none}</div> : <><ArcLines c={c} /><Explain {...three(c)} /></>}</Tile>)}
            {d.arc_note && <div className="note" style={{ gridColumn: "span 12" }}>{d.arc_note}</div>}
          </>}
        </>}

        {/* 22 December: a side's season month by month, and each player's next landmark */}
        {d.months && <>
          <Tile span={12} className="pickbar"><div className="drops">
            {d.teams && <Pick label="Team" value={d.team ?? ""} options={d.teams} set={(v) => set({ team: v, season: "", formats: "" })} />}
            {d.seasons && <Pick label="Season" value={d.season ?? ""} options={d.seasons} set={(v) => set({ season: v, formats: "" })} />}
            {d.formats && d.formats.length > 1 && <Drop label="Competition" all={d.formats} on={d.ticked?.length ? d.ticked : d.formats} keepOne local set={(v) => set({ formats: v.length === d.formats!.length ? "" : v.join("|") })} />}
          </div></Tile>
          <Tile span={12} title={`Month by month · ${d.team} ${d.season}`} right="wins on top, defeats underneath" note={NI.months(d)}>
            <MonthPiles months={d.months} />
            <div className="plain"><b>{d.record}</b> in all{d.unbeaten ? `; not a defeat in ${d.unbeaten}` : ""}.</div>
            <Explain is_={d.is_} best={d.best} best_label={d.best_label} for_={d.for_} /></Tile>
        </>}
        {d.what_ && <>
          <Tile span={12} className="pickbar"><div className="drops">
            {comp}
            <Pick label="Landmark" value={d.what_} options={[{ v: "runs", label: "Runs" }, { v: "wickets", label: "Wickets" }]} set={(v) => set({ what: v === "runs" ? "" : v })} />
            {d.teams && <Pick label="Team" value={d.team ?? ""} options={d.teams} set={(v) => set({ team: v })} />}
            <Pick label="Order" value={d.order ?? "most"} options={[{ v: "most", label: `Most ${d.what_} first` }, { v: "closest", label: "Closest first" }]} set={(v) => set({ order: v === "most" ? "" : v })} />
          </div></Tile>
          <Tile span={12} title={`Next landmark · ${d.where ?? d.section}`} right="how far away is it?" note={d.landmarks ? NI.landmarks(d) : undefined}>
            {d.landmarks ? <><LandmarkRoads rows={d.landmarks} what={d.what_} />
              {(d.land_of ?? 0) > d.landmarks.length && <div className="note">The first {d.landmarks.length} of {plural(d.land_of ?? 0, "player")} who have played here in the last year.</div>}
              <Explain is_={d.is_} best={d.best} best_label={d.best_label} for_={d.for_} /></> : <div className="plain">{d.land_none}</div>}</Tile>
        </>}

        {/* round 9 (your pick N9): the rules this career has proved */}
        {d.handbook && <>
          <Tile span={12} className="pickbar"><div className="drops">{comp}</div>{oneOnly}</Tile>
          <Tile span={12} title={`The captain's handbook · ${d.section}`} right={d.handbook.waiting ? `${d.handbook.proved ? `${plural(d.handbook.proved, "rule")} so far, ` : ""}${d.handbook.waiting} still waiting` : `${plural(d.handbook.proved, "rule")}`} note={N9.handbook(d.handbook)}>
            <div className="plain" style={{ marginBottom: 10 }}>{d.handbook.intro} Counted again after every match.</div>
            <Handbook h={d.handbook} section={d.section ?? ""} /></Tile></>}

        {/* 23 December: the charts picked for analysis, a side and a player up close */}
        {d.side && <SideUpClose d={d} comp={comp} set={set} />}
        {d.up && <PlayerUpClose d={d} comp={comp} set={set} />}

        {/* round 8: first-innings lead, series momentum, rain games, the prediction record */}
        {d.tiles && <>
          <Tile span={12} className="pickbar"><div className="drops">{comp}</div></Tile>
          {d.tiles.map((x) => <Tile key={x.title} span={x.span || 12} title={x.title} right={x.right || undefined} note={x.note ? <p>{x.note}</p> : undefined}>
            {x.none ? <div className="plain">{x.none}</div> : <>
              {x.lines.map((l, i) => <div key={i} className="plain" style={{ marginTop: i ? 6 : 0 }}><T>{l}</T></div>)}
              {x.table && <div style={{ marginTop: x.lines.length ? 10 : 0 }}><Grid t={x.table} keep={keep} /></div>}</>}</Tile>)}
        </>}
      </div>
    </>
  );
}

type Setter = (changes: Record<string, string>) => void;
/** A side up close: what follows a win and a defeat, who wins the matches, the place season by season, this season against last, and what each place
 *  in the order gives (17B, 17D, 19C, 20D, 21H, 22E: the owner's picks of 23 December for analysis), and the free runs given and got (71B). */
function SideUpClose({ d, comp, set }: { d: InsightsPage; comp: ReactNode; set: Setter }) {
  const s = d.side!;
  return <>
    <Tile span={12} className="pickbar"><div className="drops">
      {comp}
      <Pick label="Team" value={s.team} options={s.teams} set={(v) => set({ team: v, season: "", cup: "" })} />
      <Pick label="Season" value={s.season} options={[{ v: "all", label: "All seasons" }, ...s.seasons]} set={(v) => set({ season: v, cup: "" })} />
    </div></Tile>
    {s.balls && <Tile span={12} title="The season, match by match" right={`${s.team}, ${s.where}`} note={NI.balls(d)}>
      <EveryBall b={s.balls} /><div className="plain">{s.balls.tell}</div><Explain {...three(s.balls)} /></Tile>}
    {s.left && <Tile span={12} title="Easy, even, hard" right={`${plural(s.left.n, "match")} left in ${s.left.season}`} note={NI.left(d)}>
      <EasyHard l={s.left} /><div className="plain">{s.left.tell}</div><Explain {...three(s.left)} /></Tile>}
    {s.chance && <Tile span={12} title="Your chance against each of them" right={`${s.team} · on neutral ground`} note={NI.chance(d)}>
      <ChanceLine c={s.chance} /><div className="plain">{s.chance.tell}</div><Explain {...three(s.chance)} /></Tile>}
    {s.chains && <Tile span={12} title="Who broke each run?" right={s.chains.of > s.chains.rows.length ? `the ${s.chains.rows.length} longest of ${s.chains.of}` : "every run of two or more, and what ended it"} note={NI.chains(d)}>
      <RunChains c={s.chains} /><div className="plain">{s.chains.tell}</div><Explain {...three(s.chains)} /></Tile>}
    {s.next && <Tile span={12} title="What happens next?" right="after a win, and after a defeat" note={NI.next(d)}>
      <NextOne n={s.next} /><div className="plain">{s.next.tell}</div><Explain {...three(s.next)} /></Tile>}
    {!s.chains && !s.next && <Tile span={12} title="Who broke each run?"><Missing why={`${s.team} haven't played enough in ${s.where} yet.`} /></Tile>}
    {s.heroes && <Tile span={12} title="One player, or the whole team?" right={`how the ${plural(s.heroes.wins, "win")} were shared`} note={NI.heroes(d)}>
      <HeroRing h={s.heroes} /><div className="plain"><T>{s.heroes.tell}</T></div><Explain {...three(s.heroes)} /></Tile>}
    {s.places && <Tile span={12} title="The rank, season by season" right={`where ${s.team} finished every season`} note={NI.places(d)}>
      <PlaceCards p={s.places} /><div className="plain">{s.places.tell}</div><Explain {...three(s.places)} /></Tile>}
    {s.pairs && <Tile span={12} title="This season against last" right={`${s.pairs.now} and ${s.pairs.before}`} note={NI.pairs(d)}>
      <SeasonPairs p={s.pairs} /><div className="plain"><T>{s.pairs.tell}</T></div><Explain {...three(s.pairs)} /></Tile>}
    {s.steps && <Tile span={12} title="Batting depth: the eleven steps" right={`${s.team}, ${s.where}`} note={NI.steps(d)}>
      <ElevenSteps s={s.steps} /><div className="plain">{s.steps.tell}</div><Explain {...three(s.steps)} /></Tile>}
    {s.ring && <Tile span={12} title="Where the runs come from, player by player" right={`${s.team}, ${s.where}`} note={NI.ring(d)}>
      <RunRing d={s.ring} /><div className="plain"><T>{s.ring.tell}</T></div><Explain {...three(s.ring)} /></Tile>}
    {s.given && <Tile span={12} title="Given and got" right="wides and no-balls, game by game" note={NI.given(d)}>
      <GivenGot d={s.given} several={(d.ticked?.length ?? 1) > 1} /><div className="plain">{s.given.tell}</div><Explain {...three(s.given)} /></Tile>}
    {s.night && <Tile span={12} title="Knockout night, game by game" right={`${s.night.event} ${s.night.season}`} note={NI.night(d)}>
      {s.night.cups.length > 1 && <div className="drops"><Pick label="Cup" value={s.night.cup} options={s.night.cups} set={(v) => set({ cup: v })} /></div>}
      <CupNight d={s.night} team={s.team} /><div className="plain"><T>{s.night.tell}</T></div><Explain {...three(s.night)} /></Tile>}
  </>;
}

/** A player up close, for batters and all-rounders: the bowler's plan (23D), every situation in every format (28G) and the wheel of opponents (29D). */
function PlayerUpClose({ d, comp, set }: { d: InsightsPage; comp: ReactNode; set: Setter }) {
  const u = d.up!, right = u.where ? `${u.team ?? ""}${u.team ? ", " : ""}${u.where}` : undefined;
  return <>
    <Tile span={12} className="pickbar"><div className="drops">
      {comp}
      {u.names.length > 0 && <Drop label="Player" all={u.names} on={u.player ? [u.player] : []} multi={false} keepOne set={(v) => set({ player: v[0] ?? "" })} />}
    </div><div className="note">{u.why || "Batters and all-rounders, the most runs first, then the bowlers, the most wickets first. A batter's charts are about batting, a bowler's about bowling, an all-rounder has both."}</div></Tile>
    {u.none ? <Tile span={12}><Missing why={u.none} /></Tile> : <>
      {u.plan && <Tile span={12} title="The bowler's plan" right={<T>{`how to get ${u.player} out, stage by stage`}</T>} note={NI.plan(d)}><BowlersPlan p={u.plan} /><Explain {...three(u.plan)} /></Tile>}
      {u.situations && <Tile span={12} title="Every situation, every format" right={right} note={NI.situations(d)}><Situations s={u.situations} /><Explain {...three(u.situations)} /></Tile>}
      {u.situations_none && <Tile span={12} title="Every situation, every format" right={right}><Missing why={u.situations_none} /></Tile>}
      {u.against && <Tile span={12} title="The wheel of opponents" right="how far they reach against each side" note={NI.wheel(d)}><Wheel a={u.against} />{u.against.tell && <div className="plain">{u.against.tell}</div>}<Explain {...three(u.against)} /></Tile>}
      {u.bowl && <Tile span={12} title="What kind of spell was it?" right={right} note={NI.spellKinds(d)}><SpellKinds k={u.bowl.kinds} /><Tell x={u.bowl.kinds} /><Explain {...three(u.bowl.kinds)} /></Tile>}
      {u.bowl && <Tile span={12} title="What a spell brings" right={right} note={NI.spellBrings(d)}><SpellBrings b={u.bowl.brings} /><Tell x={u.bowl.brings} /><Explain {...three(u.bowl.brings)} /></Tile>}
      {u.bowl?.whose && <Tile span={u.bowl.seasons ? 6 : 12} title="Who they get, and how" right={plural(u.bowl.whose.n, "wicket")} note={NI.whoAndHow(d)}><WhoAndHow w={u.bowl.whose} /><Tell x={u.bowl.whose} /><Explain {...three(u.bowl.whose)} /></Tile>}
      {u.bowl?.seasons && <Tile span={u.bowl.whose ? 6 : 12} title="Against the season's usual" right="runs a wicket" note={NI.seasonUsual(d)}><BowlAgainst s={u.bowl.seasons} /><Tell x={u.bowl.seasons} /><Explain {...three(u.bowl.seasons)} /></Tile>}
    </>}
  </>;
}

/** What can be chased? (52C): the fourth innings on Innings by innings, any chase in the Chase calculator's format. */
function ChasedTile({ d }: { d: InsightsPage }) {
  const c = d.chased!;
  return <Tile span={12} title="What can be chased?" right={c.is_.startsWith("Every fourth") ? "the fourth innings" : "by the target"} note={NI.chased(d)}><Chased c={c} />{c.tell && <div className="plain">{c.tell}</div>}<Explain {...three(c)} /></Tile>;
}

/** A table of players against the usual career curve: what they did, the usual change over the same seasons, and the
 *  verdict (ahead in the win colour, behind in the loss colour). */
function ArcTiles({ t, note }: { t: ArcTable; note?: string }) {
  const teams = t.rows.map((r) => r.team), whats = t.rows.map((r) => r.what);
  return (
    <Tile span={12} title={t.title} right={t.sub} note={t.none ? undefined : NI.arcTable(t, note)}>
      {t.none ? <div className="plain">{t.none}</div> : <table className="c"><thead><tr><th>Player</th><th>Team</th><th>In</th>
        <th className="r">Seasons</th><th className="r">Their change</th><th className="r">Usual</th><th>Against the curve</th></tr></thead>
        <tbody>{t.rows.map((r) => (
          <tr key={r.player + r.what}><td><PName p={r.player} px={21} /><div className="how">{r.line}</div></td><td><TeamIn team={r.team} all={teams} /></td>
            <td><WordIn v={r.what} all={whats} /></td><td className="r"><span className="tn dimn">{r.seasons}</span></td>
            <td className="r"><span className="tn">{r.own}</span></td><td className="r"><span className="tn dimn">{r.usual}</span></td>
            <td><span className={`arcv ${r.verdict}`}>{r.verdict === "on" ? "on it" : r.verdict}</span></td></tr>))}</tbody></table>}
    </Tile>
  );
}

const AN_KEYS = ["tab", "section", "season", "team"];

/** A table with its note under it. */
function Noted({ t }: { t: NGrid }) {
  return <><Grid t={t} />{t.note && <div className="note">{t.note}</div>}</>;
}

/** Analytics (stage 3): the deeper numbers for every format together, one, or any ticked, kept as its own page (your answer 2), with
 *  the match-winners chart (your answer 14). Every number comes from the server (server/analyticspage.py). */
export function Analytics() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const want = Object.fromEntries(AN_KEYS.map((k) => [k, params.get(k) ?? ""]));
  const qs = AN_KEYS.filter((k) => want[k]).map((k) => `${k}=${encodeURIComponent(want[k]!)}`).join("&");
  const q = useQuery({ queryKey: ["analytics", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<AnalyticsPage>(`/api/analytics?${qs}`), placeholderData: (was) => was });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    if (changes.section) remember({ section: changes.section });
    if ("season" in changes && changes.season) remember({ season: changes.season });
    const next: Record<string, string> = { ...want, ...changes };
    if ("section" in changes) Object.assign(next, { season: "", team: "" });
    if (nation) next.nation = nation;
    go(`/insights/analytics?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <InsightsHead on={1} crumb="Under the bonnet · the deeper numbers" />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Working it out…</div></>;
  const d = q.data;
  if (!d.choices.length) return <>{head}<div className="grid"><Tile span={12}><Missing why={d.none} /></Tile></div></>;
  const tab = d.tab, T_ = d.tabs;
  const none = (why?: string) => <div className="plain">{why}</div>;
  return (
    <>
      {head}
      <div className="grid">
        <div className="intro">Deeper numbers for every format together, for one, or for any you tick: runs against what the situation called for, averages made fair, what really wins
          games, luck, match-winners, styles, consistency and whether a run of form is real.</div>
        <div className="itabs">{T_.map((x, i) => (
          <button key={x} className={x === tab ? "on" : ""} onClick={() => set({ tab: i === 0 ? "" : x })}>{x}</button>))}</div>
        <Tile span={12} className="pickbar"><div className="drops">
          <Formats d={d} set={(v) => set({ section: v })} />
          <Pick label="Season" value={d.season ?? ""} options={[{ v: "", label: "All seasons" }, ...(d.seasons ?? [])]} set={(v) => set({ season: v })} />
          {tab === T_[4] && d.teams && <Pick label="Match-winners of" value={d.team ?? ""} options={d.teams} set={(v) => set({ team: v })} />}
        </div></Tile>

        {tab === T_[0] && <>
          <Tile span={12} title={d.par ? `Above par: the honours board${d.par.boards.length > 1 ? "s" : ""}` : "Runs above expected"} right="against the average batter in the same spot" note={d.rae ? NI.rae(d) : undefined}>
            {d.rae ? <>{d.par ? <><ParBoards p={d.par} /><div className="plain"><T>{d.par.tell}</T></div></> : <SignedBars rows={d.rae.rows} />}<Explain {...three(d.rae)} /></> : none(d.rae_none)}</Tile>
          {d.rae_table && <Tile span={12} title="Everyone with 5+ innings" note={NI.raeTable(d)}><Noted t={d.rae_table} /></Tile>}
        </>}

        {tab === T_[1] && <>
          <Tile span={6} title="Batting averages made fair" note={d.bat ? NI.fair(d, "bat") : undefined}>{d.bat ? <Noted t={d.bat as NGrid} /> : none(d.bat_none)}</Tile>
          <Tile span={6} title="Bowling averages made fair" right="lower is better" note={d.bowl ? NI.fair(d, "bowl") : undefined}>{d.bowl ? <Noted t={d.bowl as NGrid} /> : none(d.bowl_none)}</Tile>
          {d.note && <div className="note" style={{ gridColumn: "span 12" }}>{d.note}</div>}
        </>}

        {tab === T_[2] && <Tile span={12} title={d.wins_grid && d.wins_grid.cols.length > 1 ? "What wins, in every format" : "What wins games"} right="do more of it than the other side, and win this often in 100" note={d.wins ? NI.wins(d) : undefined}>
          {d.wins_grid ? <><WinsGrid w={d.wins_grid} /><div className="plain">{d.wins_grid.tell}</div><Explain {...three(d.wins_grid)} />
            {d.wins_grid.more > 0 && <div className="note">{plural(d.wins_grid.more, "more competition")} counted in All together: tick fewer to see each one.</div>}</> : none(d.wins_none)}</Tile>}

        {tab === T_[3] && d.answers && <Tile span={12} title="Three questions, three answers" right={d.where} note={NI.answers(d)}>
          <ThreeAnswers a={d.answers} /><div className="plain"><T>{d.answers.tell}</T></div>
          <Explain is_="Three cards: the things that win most games here (how many times in 100 the side that did more of it won), the sides who have won more or fewer than their runs deserve, and the batters furthest above what the average batter makes in the same spots."
            best={d.answers.tell.replace(/\.$/, "")} best_label="The answers" for_="The whole tab at a glance; What wins games and Runs above expected have the full lists, and luck's is underneath." /></Tile>}
        {tab === T_[3] && (d.luck ? <>
          <Tile span={12} title="Lucky, as deserved, unlucky" right={d.where} note={NI.luck(d)}><LuckColumns d={d.luck} /><div className="plain"><T>{d.luck.tell}</T></div><Explain {...three(d.luck)} /></Tile>
          {d.dial && <Tile span={12} title="Who has had the luck?" right={d.where} note={NI.dial(d)}>
            <div className="drops"><Pick label="On the dial" value={d.dial.team} options={d.dial.teams} set={(v) => set({ team: v })} /></div>
            <LuckDial d={d.dial} /><div className="plain"><T>{d.dial.tell}</T></div><Explain {...three(d.dial)} /></Tile>}</>
          : <Tile span={12} title="Lucky, as deserved, unlucky">{none(d.luck_none)}</Tile>)}

        {tab === T_[4] && <>
          {d.winners && <Tile span={12} title={`Who won ${poss(d.winners.team)} matches`} right="their players of the match in their wins" note={d.winners.players.length ? NI.winners(d) : undefined}>
            {d.winners.players.length ? <><Cabinet w={d.winners} />{d.winners.lines && <Explain {...three(d.winners.lines)} />}</> : none(d.winners.shows)}</Tile>}
          <Tile span={6} title="Match-winners" right="the winners' biggest contributor in each win" note={d.table ? NI.mwTable(d) : undefined}>{d.table ? <Noted t={d.table} /> : none(d.table_none)}</Tile>
          <Tile span={6} title="Who each team leans on" right={d.leans_head ?? ""} note={d.leans ? NI.leans(d) : undefined}>{d.leans ? <Noted t={d.leans} /> : none(d.leans_none)}</Tile>
        </>}

        {tab === T_[5] && <>
          {(["bat", "bowl"] as const).map((k) => { const q = d[k] as FamiliesT | undefined, bat = k === "bat"; return (
            <Tile key={k} span={12} title={`Four kinds of ${bat ? "batter" : "bowler"}`} right={d.least ? `everybody with ${d.least} balls ${bat ? "faced" : "bowled"}` : "against the usual in the same formats"} note={q ? NI.styles(d, k) : undefined}>
              {q ? <><Families q={q} /><div className="plain">{q.tell}</div><Explain {...three(q)} /></> : none(bat ? d.bat_none : d.bowl_none)}</Tile>); })}
          {d.note && <div className="note" style={{ gridColumn: "span 12" }}>{d.note}</div>}
        </>}

        {tab === T_[6] && (d.boom ? <>
          <Tile span={12} title="What kind of batter?" right={`${d.where} · 8 innings or more`} note={NI.boom(d)}><BatterBoxes d={d.boom} /><div className="plain"><T>{d.boom.tell}</T></div><Explain {...three(d.boom)} /></Tile>
          {d.boom_table && <Tile span={12} title="Batter by batter" note={NI.boomTable(d)}><Noted t={d.boom_table} /></Tile>}</>
          : <Tile span={12} title="What kind of batter?">{none(d.boom_none)}</Tile>)}

        {tab === T_[7] && <Tile span={12} title="Is the form real?" right="last 8 innings against their earlier innings" note={d.form ? NI.form(d) : undefined}>
          {d.form ? <Noted t={d.form} /> : none(d.form_none)}</Tile>}
        {tab === T_[7] && d.after_slump && <Tile span={12} title="What usually happens next" right="after ten bad innings, and after ten great ones" note={N9.slumps(d.after_slump)}>
          <Slumps s={d.after_slump} /></Tile>}

        {tab === T_[8] && <>
          <Tile span={12} title="Bat or bowl first?" note={d.toss ? NI.toss(d) : undefined}>
            {d.toss ? <><div className="verdict2">{d.toss.verdict}</div><div className="plain">{d.toss.line}</div></> : none(d.toss_none)}</Tile>
          {d.beside && <Tile span={12} title="You and the usual side" right={d.where} note={NI.beside(d)}>
            <div className="drops"><Pick label="Team" value={d.beside.team} options={d.beside.teams} set={(v) => set({ team: v })} /></div>
            <BesideUsual d={d.beside} /><div className="plain">{d.beside.tell}</div><Explain {...three(d.beside)} /></Tile>}
          {d.comps_table && <Tile span={12} title="Competition by competition" right="each one on its own" note={NI.tossComps(d)}><Noted t={d.comps_table} /></Tile>}
          {d.teams_table && <Tile span={12} title="Team by team" right="their own win % each way" note={NI.tossTeams(d)}><Noted t={d.teams_table} /></Tile>}
        </>}
      </div>
    </>
  );
}
