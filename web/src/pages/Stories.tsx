// Player stories (stage 3): the old site's tabs in the same order (your answer 3), for every format together, for one, or for
// any ticked together (your rule of 23 December), and one season or all of them. Clutch, Bouncing back and Carried the team are one
// tab with the rescue innings, Under pressure (round 9, your pick B11). Every number comes from the server
// (server/storiespage.py); the page only shows it.
import { useQuery } from "@tanstack/react-query";
import { useEffect, type ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { get, type NGrid, type StoriesPage, type TwoTables, remember } from "../api";
import { Explain, Formats, Luck, Missing, Num, Pick, Tile, three, PName } from "../kit/base";
import { CarrySide, LeansOn } from "../kit/insightlook";
import { Grid, SignedBars } from "../kit/teams";
import { MatchWinners } from "../kit/winnerslook";
import { T } from "../shell/names";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import { useTheme } from "../theme";
import * as N9 from "../notes/round9";
import * as NS from "../notes/stories";

export const PLAYER_PAGES = [{ label: "Find a player", to: "/players" }, { label: "Player stories", to: "/players/stories" },
  { label: "Compare players", to: "/players/compare" }];

/** The Players section's heading, with a chip for each of its pages. */
export function PlayersHead({ on, crumb }: { on: number; crumb: string }) {
  const go = useNavigate();
  const { nation } = useShell();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  return <Head title="Players" crumb={crumb} chips={PLAYER_PAGES.map((p) => p.label)} on={on} onChip={(i) => go(`${PLAYER_PAGES[i]!.to}${keep}`)} />;
}

// the patterns' tabs (your requests of 1 December): what each compares
const PATTERN_SUB: Record<string, string> = { "Bouncing back": "the innings after a failure against all their innings", "Series starters": "the first match of a series against the later ones",
  "Settling in": "a first season here against the seasons after", "Early and late": "the first half of a season against the second" };

function Noted({ t }: { t: NGrid }) {
  return <><Grid t={t} />{t.note && <div className="note">{t.note}</div>}</>;
}

const KEYS = ["tab", "section", "season", "batter", "bowler"];

export function Stories() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const want = Object.fromEntries(KEYS.map((k) => [k, params.get(k) ?? ""]));
  const qs = KEYS.filter((k) => want[k]).map((k) => `${k}=${encodeURIComponent(want[k]!)}`).join("&");
  const q = useQuery({ queryKey: ["stories", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<StoriesPage>(`/api/stories?${qs}`), placeholderData: (was) => was });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    if (changes.section) remember({ section: changes.section });
    if (changes.season) remember({ season: changes.season });
    const next: Record<string, string> = { ...want, ...changes };
    if ("section" in changes) Object.assign(next, { season: "" });
    if (nation) next.nation = nation;
    go(`/players/stories?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <PlayersHead on={1} crumb="Player stories · the stories behind the numbers" />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Finding the stories…</div></>;
  const d = q.data;
  if (!d.choices.length) return <>{head}<div className="grid"><Tile span={12}><Missing why={d.none} /></Tile></div></>;
  const tab = d.tab;
  const none = (why?: string) => <div className="plain">{why ?? "Nothing yet."}</div>;
  const bvb = tab === "Batter v bowler", two = d.two_innings;
  return (
    <>
      {head}
      <div className="grid">
        <div className="intro">Who's in form, who's closing in on a milestone or a record, who wins games, who stands up when the team loses, and the
          odd ones: nervous nineties, pairs and not-outs.</div>
        <div className="itabs">{d.tabs.map((x, i) => (
          <button key={x} className={x === tab ? "on" : ""} onClick={() => set({ tab: i === 0 ? "" : x })}>{x}</button>))}</div>
        <Tile span={12} className="pickbar"><div className="drops">
          <Formats d={d} set={(v) => set({ section: v })} />
          <Pick label="Season" value={d.season ?? ""} options={[{ v: "", label: "All seasons" }, ...(d.seasons ?? [])]} set={(v) => set({ season: v })} />
          {bvb && d.batters && <Pick label="Batter" value={d.batter ?? ""} options={[{ v: "", label: "Pick a batter" }, ...d.batters]} set={(v) => set({ batter: v })} />}
          {bvb && d.bowlers && <Pick label="Bowler" value={d.bowler ?? ""} options={[{ v: "", label: "Pick a bowler" }, ...d.bowlers]} set={(v) => set({ bowler: v })} />}
        </div>
</Tile>

        {tab === "Form guide" && <>
          <Tile span={12} title="Batters" right="last 5 innings (oldest first), against their own average" note={NS.table(NS.WHAT.formBat, d.bat, undefined, d.note)}>{d.bat ? <Grid t={d.bat} /> : none(d.bat_none)}</Tile>
          <Tile span={12} title="Bowlers" right="last 5 innings, wickets per innings against their own" note={NS.table(NS.WHAT.formBowl, d.bowl, undefined, d.note)}>{d.bowl ? <Grid t={d.bowl} /> : none(d.bowl_none)}</Tile>
          {d.note && <div className="note" style={{ gridColumn: "span 12" }}>{d.note}</div>}
        </>}

        {tab === "Milestones and records" && <>
          <Tile span={6} title="Milestone watch" right="all seasons" note={NS.table(NS.WHAT.miles, d.miles)}>{d.miles ? <Grid t={d.miles} /> : none(d.miles_none)}</Tile>
          <Tile span={6} title="Record watch" right="could fall" note={NS.table(NS.WHAT.records, d.records)}>{d.records ? <Noted t={d.records} /> : none(d.records_none)}</Tile>
        </>}

        {tab === "Win when they fire" && d.parts?.map((p) => <Tile key={p.title} span={12} title={p.title} right="their team's win % in those games and in the rest" note={NS.table(NS.WHAT.fire, p.table, { "Win % then": "their team's win % in the matches they did it", "Win % otherwise": "their team's win % in their other matches", Lift: "how much higher, in percentage points" })}>
          {p.table ? <Grid t={p.table} /> : none(p.none)}</Tile>)}

        {tab === "Heroes in defeat" && <>
          <Tile span={12} title="Best innings in a losing side" note={NS.table(NS.WHAT.heroesBat, d.bat)}>{d.bat ? <Grid t={d.bat} /> : none()}</Tile>
          <Tile span={12} title="Best bowling in a losing side" note={NS.table(NS.WHAT.heroesBowl, d.bowl)}>{d.bowl ? <Grid t={d.bowl} /> : none()}</Tile>
        </>}

        {tab === "Under pressure" && <Pressure d={d} none={none} />}

        {tab === "Quirks" && <>
          <Tile span={6} title="Nervous nineties" right="out for 90–99" note={NS.table(NS.WHAT.nineties, d.nineties)}>{d.nineties ? <Grid t={d.nineties} /> : none("Nobody yet.")}</Tile>
          <Tile span={6} title="Not out" right="most unbeaten" note={NS.table(NS.WHAT.notOuts, d.not_outs, { "%": "the share of their innings unbeaten" })}>{d.not_outs ? <Grid t={d.not_outs} /> : none("Nobody yet.")}</Tile>
          {two && <Tile span={6} title="Pairs" right="0 twice in a match" note={NS.table(NS.WHAT.pairs, d.pairs, { Pairs: "matches out for 0 twice" })}>{d.pairs ? <Grid t={d.pairs} /> : none("Nobody yet.")}</Tile>}
        </>}

        {tab === "After a hundred" && <Tile span={12} title="The innings after a hundred" right="do they kick on or come back down?" note={NS.table(NS.WHAT.after, d.after, { "Next innings": "their score in the innings after each hundred", "Avg overall": "their batting average in every innings here" })}>{d.after ? <Grid t={d.after} /> : none(d.after_none)}</Tile>}

        {tab === "Debut classes" && <>
          <Tile span={12} title="Debut classes" right="all seasons · newest class first" note={d.classes?.note ? <p>{d.classes.note}</p> : undefined}>
            {d.classes ? <Grid t={d.classes} /> : none(d.classes_none)}</Tile>
          {(d.still ?? []).length > 0 && <Tile span={12} title="Still playing, class by class" note={<p>Each class's players who played in the latest season here, your players first lit.</p>}>
            {d.still!.map((c) => <div key={c.season} style={{ marginBottom: 8 }}><span className="glabel" style={{ marginRight: 12 }}>{c.season}</span>
              {c.players.map((p, i) => <span key={p.player}>{i ? ", " : ""}<PName p={p.player} px={17} style={p.mine ? { fontWeight: 700 } : undefined} /></span>)}
              {c.more ? <span className="how"> and {c.more} more</span> : null}</div>)}</Tile>}
        </>}

        {["Series starters", "Settling in", "Early and late"].includes(tab) && <Pattern name={tab} d={d} none={none} />}

        {tab === "Pairs" && <>
          <Tile span={12} title="Batting partners" right="stands together (2+)" note={NS.table(NS.WHAT.batPairs, d.bat, { Avg: "runs per stand that was broken", Best: "their highest stand (* unbroken)", "50+": "stands of 50 or more", "30+": "stands of 30 or more", "100+": "stands of 100 or more" })}>{d.bat ? <Noted t={d.bat} /> : none("No pairs yet.")}</Tile>
          <Tile span={12} title="Bowling partners" right="both bowled in the same innings (3+)" note={NS.table(NS.WHAT.bowlPairs, d.bowl, { Inns: "innings they both bowled in", Wkts: "their wickets added together", "Wkts/inns": "their wickets together per innings", Econ: "their runs per over together" })}>{d.bowl ? <Grid t={d.bowl} /> : none("No pairs yet.")}</Tile>
          <Tile span={12} title="Partnership chemistry" right="named pairs (3+ stands) against the average stand for the same wickets" note={NS.table(NS.WHAT.chem, d.chem, { Expected: "what the average pair makes for the same wickets here", Chemistry: "their average stand against expected, in %" })}>{d.chem ? <Noted t={d.chem} /> : none(d.chem_none)}</Tile>
          <Tile span={12} title="Strike-rate pressure" right="how fast their partners score with them (top-7 batters)" note={NS.table(NS.WHAT.pressure, d.pressure, { Effect: "their partners' strike rate with them against otherwise, in %" })}>{d.pressure ? <Noted t={d.pressure} /> : none(d.pressure_none)}</Tile>
        </>}

        {tab === "Player of the Series" && <Tile span={12} title="Player of the Series" right="most impact over each bilateral series" note={NS.table(NS.WHAT.series, d.series)}>{d.series ? <Noted t={d.series} /> : none(d.series_none)}</Tile>}

        {tab === "Upsets" && <Tile span={12} title={`Biggest upsets in ${d.sec}`} right="wins the ratings gave the least chance (all seasons)" note={NS.table(NS.WHAT.upsets, d.upsets, { "Their chance": "the winner's chance before the game, from the two ratings" })}>{d.upsets ? <Noted t={d.upsets} /> : none(d.upsets_none)}</Tile>}

        {tab === "Fastest to" && <>
          {d.fast_note && <div className="note" style={{ gridColumn: "span 12" }}>{d.fast_note}</div>}
          {d.fast ? d.fast.map((g) => <Tile key={g.title} span={6} title={g.title} right={g.right} note={NS.table(NS.WHAT.fast, g.table, { Took: "how many innings (or matches) it took", Reached: "the day they got there" }, d.fast_note)}><Grid t={g.table} /></Tile>) : <Tile span={12}>{none(d.fast_none)}</Tile>}
        </>}

        {tab === "Match impact" && (d.top ? <>
          <Tile span={12} title="Biggest single-match impact" note={NS.table(NS.WHAT.impactTop, d.top, { Did: "their runs and wickets in the match" })}><Grid t={d.top} /></Tile>
          {d.per && <Tile span={12} title="The match-winners" right={`regulars only: ${d.per.least} matches or more`} note={NS.perMatch(d)}><MatchWinners d={d.per} /><div className="plain">{d.per.tell}</div><Explain {...three(d.per)} /></Tile>}</>
          : <Tile span={12}>{none(d.impact_none)}</Tile>)}

        {tab === "Badges" && <>
          <Tile span={7} title={`Badges earned in ${d.sec}`} right="newest first" note={NS.table(NS.WHAT.badges, d.badges, undefined, d.badge_note)}>{d.badges ? <Grid t={d.badges} /> : none(d.badges_none)}</Tile>
          <Tile span={5} title="How common each badge is here" note={NS.table(NS.WHAT.common, d.common, undefined, d.badge_note)}>{d.common && <Grid t={d.common} />}
            <div className="note">{d.badge_note}</div></Tile>
          {d.team_badges && <Tile span={12} title="Titles and clean sweeps" right="your teams, newest first" note={NS.table(NS.WHAT.titles, d.team_badges)}><Grid t={d.team_badges} /></Tile>}
        </>}

        {bvb && <Tile span={12} title={d.batter && d.bowler ? `${d.batter} v ${d.bowler}` : d.one_title ?? "Batter v bowler"} right={d.where} note={d.kpis ? NS.bvbBoth(d) : d.one ? NS.table(NS.WHAT.bvbOne, d.one) : undefined}>
          {d.pick && none(d.pick)}
          {d.one_none && none(d.one_none)}
          {d.one && <><div className="plain" style={{ marginBottom: 8 }}>Most dismissals first; pick one above for every innings between them.</div><Grid t={d.one} /></>}
          {d.both_none && none(d.both_none)}
          {d.kpis && <div className="kpis">{d.kpis.map((k) => <div key={k.k}><span>{k.k}</span><Num v={k.v} px={40} how={k.how || undefined} /></div>)}</div>}
          {d.verdict && <div className="verdict2" style={{ marginTop: 10 }}>{d.verdict}{d.luck && <Luck m={d.luck} />}</div>}
          {d.meetings && <Noted t={d.meetings} />}
        </Tile>}

        {tab === "Partnership breakers" && <>
          {d.breakers_note && <div className="note" style={{ gridColumn: "span 12" }}>{d.breakers_note}</div>}
          <Tile span={12} title="Partnership breakers" right="bowlers who ended the most stands of 50 and more" note={NS.breakersTile(d)}>
            {d.breakers ? <><Grid t={d.breakers} /><Explain {...three(d)} /></> : none(d.breakers_none)}</Tile>
          {d.biggest && <Tile span={12} title="The biggest stands broken" right="and who broke them" note={NS.table(NS.WHAT.biggest, d.biggest)}><Grid t={d.biggest} /></Tile>}
        </>}
      </div>
    </>
  );
}

type None = (why?: string) => ReactNode;

/** One situation, batting and bowling: how each player does in it against the rest of their cricket. */
function Pattern({ name, d, none, id }: { name: string; d: TwoTables; none: None; id?: string }) {
  return <>
    <Tile span={12} id={id} title={`${name} · batting`} right={PATTERN_SUB[name]} note={NS.pattern(d, "bat", d.bat)}>{d.bat ? <Noted t={d.bat} /> : none(d.bat_none)}</Tile>
    <Tile span={12} title={`${name} · bowling`} right={PATTERN_SUB[name]} note={NS.pattern(d, "bowl", d.bowl)}>{d.bowl ? <Noted t={d.bowl} /> : none(d.bowl_none)}</Tile>
    {d.note && <Tile span={12}><div className="note"><T>{d.note}</T></div></Tile>}</>;
}

/** Under pressure (round 9, your pick B11): who scores when the side is in trouble and the best rescue innings, then big games
 *  (Clutch), who carries their team and the innings after a failure (Bouncing back). An old tab's address opens it at that
 *  part (`at`). */
function Pressure({ d, none }: { d: StoriesPage; none: None }) {
  const t = useTheme(), at = d.at;
  useEffect(() => {
    if (!at) return;
    const wait = window.setTimeout(() => document.getElementById(`up-${at}`)?.scrollIntoView({ block: "start" }), 120);
    return () => window.clearTimeout(wait);
  }, [at]);
  const c = d.clutch ?? {}, one = d.carried ?? {};
  return <>
    <Tile span={12} title="When the side is in trouble" right="coming in at no. 4 to 8 with one of the lowest scores for that wicket" note={N9.trouble(d)}>
      {d.trouble ? <><Noted t={d.trouble} />{d.trouble_lines && <Explain {...three(d.trouble_lines)} />}</> : none(d.trouble_none)}</Tile>
    <Tile span={12} title="The best rescue innings" right="the highest scores by somebody who came in then" note={N9.rescues(d)}>{d.rescues ? <Grid t={d.rescues} /> : none("Nobody has had to rescue an innings yet.")}</Tile>
    <Tile span={12} id="up-clutch" title="Batters in big games" right="average then against average otherwise (top-7 batters)"
      note={NS.table(NS.WHAT.clutchBat, c.bat, { Lift: "how much higher their average is in big games, in %" }, c.clutch_note)}>{c.bat ? <Grid t={c.bat} /> : none(c.bat_none)}
      {c.clutch_note && <div className="note">{c.clutch_note}</div>}</Tile>
    <Tile span={12} title="Bowlers in big games" right="wickets per innings then against otherwise"
      note={NS.table(NS.WHAT.clutchBowl, c.bowl, { Otherwise: "wickets per innings in every other game", Lift: "how much higher their wickets per innings is in big games, in %" }, c.clutch_note)}>
      {c.bowl ? <Grid t={c.bowl} /> : none(c.bowl_none)}</Tile>
    {one.leans && <Tile span={12} id="up-carried" title="The one each side leans on" right={one.leans.right} note={one.leans.cards ? NS.leans(one.leans) : undefined}>
      {one.leans.cards ? <><LeansOn l={one.leans} /><div className="plain"><T>{one.leans.tell ?? ""}</T></div><Explain is_={one.leans.is_} best={one.leans.best} best_label={one.leans.best_label} for_={one.leans.for_ ?? ""} />
        {one.share && <details className="more"><summary>The biggest shares of all (5+ innings)</summary><SignedBars rows={one.share.rows} colour={t.blue} /><Explain {...three(one.share)} /></details>}</> : none(one.leans.none)}</Tile>}
    {one.leans?.side && <Tile span={12} title={`Who carries ${one.leans.side.team}?`} right={one.leans.side.right} note={NS.leansSide(one.leans.side)}>
      <CarrySide s={one.leans.side} /><div className="plain"><T>{one.leans.side.tell}</T></div><Explain {...three(one.leans.side)} /></Tile>}
    <Tile span={12} title="One-man shows" right="in one innings" note={NS.table(NS.WHAT.one, one.one, { Share: "their runs as a share of the team total" })}>{one.one ? <Grid t={one.one} /> : none()}</Tile>
    {d.bounce && <Pattern name="Bouncing back" d={d.bounce} none={none} id="up-bounce" />}
  </>;
}
