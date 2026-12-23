// Rivalries (stage 2): every pair of teams that have met in a competition, the record between them, and who has done
// best in those games, as the old site's Rivalries page shows it.
import { useQuery } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router";
import { get, type LeaderRow, type RivalriesPage, remember } from "../api";
import { Drop, Explain, Missing, Pick, PName, Tile } from "../kit/base";
import { fmtOf } from "../format";
import { Grid, TeamIn, WordIn } from "../kit/teams";
import { T } from "../shell/names";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";

import { TEAM_PAGES } from "./Teams";

function Leaders({ rows, value, unit }: { rows: LeaderRow[]; value: string; unit: string }) {
  const teams = rows.map((r) => r.team), notes = rows.map((r) => r.note ?? "");
  return (
    <div className="scrollx"><table className="c"><thead><tr><th>Player</th><th>Team</th><th className="r">{unit}</th><th></th></tr></thead>
      <tbody>{rows.map((r) => (
        <tr key={`${r.player}|${r.team}`}><td><PName p={r.player} px={20} /></td><td><TeamIn team={r.team} all={teams} /></td>
          <td className="r"><span className="tn">{String(r[value])}</span></td><td><WordIn v={r.note ?? ""} all={notes} /></td></tr>))}</tbody></table></div>
  );
}

export function Rivalries() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const want = { section: params.get("section") ?? "", pick: params.get("pick") ?? "", season: params.get("season") ?? "" };
  const qs = Object.entries(want).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
  const q = useQuery({ queryKey: ["rivalries", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<RivalriesPage>(`/api/rivalries?${qs}`) });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    if (!("season" in changes)) remember(changes);
    const next: Record<string, string> = { ...want, ...changes };
    if ("section" in changes) Object.assign(next, { pick: "", season: "" });
    if (nation) next.nation = nation;
    go(`/teams/rivalries?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <Head title="Teams" crumb="Rivalries · who has the upper hand" chips={TEAM_PAGES.map((p) => p.label)} on={4}
    onChip={(i) => go(`${TEAM_PAGES[i]!.to}${keep}`)} />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Finding every rivalry…</div></>;
  const d = q.data, c = d.close, m = c?.missing ?? {};
  return (
    <>
      {head}
      <div className="grid">
        <Tile span={12} title="Pick a competition">
          <div className="plain">Every pair of teams that have met, the record between them, and who has done best in those games. Several
            competitions ticked are counted together.</div>
          <div className="drops">{d.choices.length > 1 && <Drop label="Competition" all={d.choices.map((x) => x.section)} on={d.ticked} set={(v) => set({ section: v.join("|") })} keepOne say={fmtOf} />}
            {d.seasons && <Drop label="Seasons" all={d.seasons} on={d.picked_seasons ?? []} none="All seasons" set={(v) => set({ season: v.join("|") })} />}</div>
          {d.gone && <div className="note">{d.gone}</div>}
        </Tile>
        {d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : <>
          {d.table && <Tile span={12} title="The most played rivalries">
            <Grid t={d.table} keep={keep} />{d.table.note && <div className="note">{d.table.note}</div>}</Tile>}
          <Tile span={12} title="One rivalry close up" note={<p>Pick any pair of teams that have met here to see the boxes below for just their games: the streaks between them, who scored the most runs and took the most wickets against each other, and every meeting.</p>}>
            <div className="drops"><Pick label="Rivalry" value={d.pick} options={d.pairs.map((p) => ({ v: p.key, label: p.label }))} set={(v) => set({ pick: v })} /></div>
          </Tile>
          {c && <>
            {c.streak && <Tile span={12} title={`🔥 Streaks · ${c.a} v ${c.b}`} note={<><p>The run of results between the two right now, and the longest run either side has had against the other (a draw, tie or no result ends a run).</p><p>Here: {c.streak.now} {c.streak.longest}</p>{c.streak.note ? <p>{c.streak.note}</p> : null}</>}>
              <div className="plain"><b><T>{c.streak.now}</T></b></div><div className="plain"><T>{c.streak.longest}</T></div>
              <div className="note">{c.streak.note}</div></Tile>}
            <Tile span={6} title={`Most runs · ${c.a} v ${c.b}`}>
              {m.runs ? <Missing why={m.runs} /> : c.runs ? <><Leaders rows={c.runs.rows} value="runs" unit="Runs" />
                <Explain shows={c.runs.shows} for_={c.runs.for_} /></> : <Missing why="No runs in these games yet." />}
            </Tile>
            <Tile span={6} title={`Most wickets · ${c.a} v ${c.b}`}>
              {m.wickets ? <Missing why={m.wickets} /> : c.wickets ? <><Leaders rows={c.wickets.rows} value="wickets" unit="Wkts" />
                <Explain shows={c.wickets.shows} for_={c.wickets.for_} /></> : <Missing why="No wickets in these games yet." />}
            </Tile>
            <Tile span={12} title="Every meeting">
              {m.meetings ? <Missing why={m.meetings} /> : c.meetings ? <Grid t={c.meetings} keep={keep} /> : <Missing />}
            </Tile>
          </>}
        </>}
      </div>
    </>
  );
}
