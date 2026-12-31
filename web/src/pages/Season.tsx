// Seasons · Season (stage 2): a whole season (April to March) on one calendar, every result and your fixtures still to
// come; every bilateral series and how it stands; how far each competition has got.
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearchParams } from "react-router";
import { get, type SeasonPage } from "../api";
import { Drop, Explain, Missing, Num, Pick, three, Tile } from "../kit/base";
import { f0, ord, plural } from "../format";
import { MonthGrid } from "../kit/calendar";
import { MonthCard, SeasonBar, SeriesScenes } from "../kit/seasonlook";
import { Grid, WordIn } from "../kit/teams";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import { T } from "../shell/names";
import { SEASON_PAGES } from "./Competitions";

export function Season() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const want = { team: params.get("team") ?? "", tab: params.get("tab") ?? "", view: params.get("view") ?? "",
    season: params.get("season") ?? "", month: params.get("month") ?? "", section: params.get("section") ?? "" };
  const qs = Object.entries(want).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
  const q = useQuery({ queryKey: ["season", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<SeasonPage>(`/api/season?${qs}`) });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    const next: Record<string, string> = { ...want, ...changes };
    if ("team" in changes) Object.assign(next, { season: "", month: "", section: "" });
    if (nation) next.nation = nation;
    go(`/seasons/season?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const on = SEASON_PAGES.findIndex((p) => p.to === "/seasons/season");
  const head = <Head title="Seasons" crumb="Season · calendar and series" chips={SEASON_PAGES.map((p) => p.label)} on={on}
    onChip={(i) => go(`${SEASON_PAGES[i]!.to}${keep}`)} />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Laying out the season…</div></>;
  const d = q.data, cal = d.calendar, sr = d.series, pr = d.progress;
  const stages = pr?.rows?.map((r) => r.stage ?? "") ?? [], tops = pr?.rows?.map((r) => r.leader ?? "") ?? [];
  return (
    <>
      {head}
      <div className="grid">
        <Tile span={12} title="Pick a team">
          <div className="plain">A whole season (April to March) on one calendar: every result, and your fixtures still to come; every
            bilateral series and how it stands, and how far each competition has got.</div>
          <div className="drops"><Pick label="Team" value={d.team} options={d.teams} set={(v) => set({ team: v })} />
            {d.options && d.options.length > 1 && <Drop label="Competition" all={d.options} on={d.ticked ?? []} set={(v) => set({ section: v.join("|") })} keepOne />}</div>
        </Tile>
        {d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : <>
          {d.ranks && d.ranks.rows.length > 0 && <Tile span={12} title={`Where ${d.team} rank`} right={`this season · ${d.ranks.season}`} note={<><p>{d.ranks.note}</p><p>Here: {d.ranks.rows.map((r) => `${r.section}: ${ord(r.runs_rank)} of ${r.teams} by runs (${f0(r.runs)}), ${ord(r.wickets_rank)} by wickets (${r.wickets}), ${plural(r.matches, "match")}`).join("; ")}.</p></>}>
            <div className="ranks">{d.ranks.rows.map((r) => (
              <div key={r.section} className="bf-side"><div className="k">{r.section}</div>
                <div className="rk"><span><Num v={ord(r.runs_rank)} px={40} /><small>of {r.teams} by runs ({f0(r.runs)})</small>
                    {r.runs_rank > 1 && <small>most: {r.runs_top}</small>}</span>
                  <span><Num v={ord(r.wickets_rank)} px={40} /><small>of {r.teams} by wickets ({r.wickets})</small>
                    {r.wickets_rank > 1 && <small>most: {r.wickets_top}</small>}</span></div>
                <div className="note" style={{ marginTop: 4 }}>{plural(r.matches, "match")}</div></div>))}</div>
            {d.ranks.note && <div className="note">{d.ranks.note}</div>}</Tile>}
          <div className="itabs">{d.tabs.map((x, i) => (
            <button key={x} className={x === d.tab ? "on" : ""} onClick={() => set({ tab: i === 0 ? "" : x })}>{x}</button>))}</div>
          {cal && (cal.none ? <Tile span={12}><Missing why={cal.none} /></Tile> : <Tile span={12} title={cal.view === "season" ? "The season" : "One month"} note={<><p>The season as a calendar (April to March, as the game's seasons run): each day with matches shows them (hover a day for its games); with a team picked, its results are coloured and its fixtures still to come are dashed. Click a played match for its scorecard. Show one month to see each day bigger.</p>{cal.caption ? <p>{cal.caption}</p> : null}{cal.best ? <p>{cal.best_label ?? "Busiest"}: {cal.best}</p> : null}</>}>
            <div className="drops">
              <Pick label="Show" value={cal.view} options={[{ v: "season", label: "Whole season" }, { v: "month", label: "One month" }]}
                set={(v) => set({ view: v === "season" ? "" : v })} />
              {cal.view === "season"
                ? <Pick label="Season" value={cal.season} options={cal.seasons.map((s) => ({ v: s.key, label: s.label.split(" (")[0]!, note: s.label.split(" (")[1]?.replace(")", "") }))} set={(v) => set({ season: v })} />
                : <Pick label="Month" value={cal.month} options={cal.months.map((s) => ({ v: s.key, label: s.label }))} set={(v) => set({ month: v })} />}
            </div>
            {cal.view === "season" ? <div data-chart>{cal.bar && <SeasonBar bar={cal.bar} team={d.team} />}<div className="mcs">{cal.grid.map((mo) => <MonthCard key={mo.key} mo={mo} keep={keep} today={cal.today} all={cal.bar?.won == null} />)}</div></div>
              : cal.grid[0] && <div data-chart><MonthGrid mo={cal.grid[0]} big keep={keep} today={cal.today} /></div>}
            {cal.caption && <div className="note">{cal.caption}</div>}
            {cal.best && <Explain {...three(cal)} />}
          </Tile>)}
          {sr && (sr.none ? <Tile span={12}><Missing why={sr.none} /></Tile> : <>
            {sr.live && <Tile span={12} title="Still going · each side's chance of winning the series"><Grid t={sr.live} />
              {sr.live.momentum?.map((x) => <div key={x} className="plain" style={{ marginTop: 6 }}><T>{x}</T></div>)}
              {sr.live.note && <div className="note">{sr.live.note}</div>}</Tile>}
            {(sr.tugs ?? []).map((tg) => <Tile key={tg.id} span={12} title={`${tg.section} · ${tg.team} v ${tg.opp}`} right={tg.story.complete ? "finished" : "under way"}
              note={<p>A panel for every match of the series, the winner's colour on it: both scores, who won and by how much, the player of the match and what they did, and the series score after it. Click a panel for its scorecard.</p>}>
              <SeriesScenes s={tg} team={tg.team ?? ""} keep={keep} /><div className="plain"><T>{tg.title}</T></div>
              {tg.lines && <Explain {...tg.lines} />}</Tile>)}
            <Tile span={12} title="Finished series · newest first">
              {sr.done ? <Grid t={sr.done} /> : <div className="plain">No series has finished yet.</div>}
              {sr.note && <div className="note">{sr.note}</div>}</Tile>
          </>)}
          {pr && (pr.none ? <Tile span={12}><Missing why={pr.none} /></Tile> : <Tile span={12} title="How far each competition has got" note={<><p>Every competition this season: how many of its matches have been played, how far along it is, the stage it's at (league, knockouts, finished) and who's top of the table. Click a name to open it on Competitions.</p>{pr.rows[0] ? <p>First: {pr.rows[0].name}, {pr.rows[0].played}.</p> : null}</>}>
            <div className="scrollx"><table className="c"><thead><tr><th>Competition</th><th>Played</th>{pr.rows.some((r) => r.pct != null) && <th>Progress</th>}<th>Stage</th><th>Top of the table</th></tr></thead>
              <tbody>{pr.rows.map((r) => (
                <tr key={r.name}><td><Link className="lk" to={`/seasons?event=${encodeURIComponent(r.event)}&season=${encodeURIComponent(r.season)}${nation ? `&nation=${encodeURIComponent(nation)}` : ""}`}>{r.name}</Link></td>
                  <td><WordIn v={r.played} all={pr.rows.map((x) => x.played)} /></td>
                  {pr.rows.some((x) => x.pct != null) && <td>{r.pct != null ? <div className="prog" title={`${Math.round(r.pct)}%`}><i style={{ width: `${r.pct}%` }} /></div> : <span className="why">first season</span>}</td>}
                  <td><WordIn v={r.stage} all={stages} /></td><td><WordIn v={r.leader} all={tops} /></td></tr>))}</tbody></table></div>
            {pr.note && <div className="note">{pr.note}</div>}
          </Tile>)}
        </>}
      </div>
    </>
  );
}
