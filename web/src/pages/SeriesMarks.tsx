// Seasons · Series marks (the owner's request of 15 December): every series played, saved, with every player's mark out
// of 10 (both sides, best first), the team of the series and who improved most. Picked like Honours: whose series, the
// competitions, then the series; it opens on your team's latest series.
import { useQuery } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router";
import { get, type SeriesMarksPage } from "../api";
import { Drop, Missing, Pick, PName, Tile } from "../kit/base";
import { WordIn } from "../kit/teams";
import { Mark, MarksTable } from "../kit/myteam";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import { SEASON_PAGES } from "./Competitions";

export function SeriesMarks() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const group = params.get("group") ?? "", comp = params.get("comp") ?? "", series = params.get("series") ?? "";
  const q = useQuery({ queryKey: ["seriesmarks", group, comp, series, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<SeriesMarksPage>(`/api/seriesmarks?group=${encodeURIComponent(group)}&comp=${encodeURIComponent(comp)}&series=${encodeURIComponent(series)}`) });
  useReady(Boolean(q.data || q.error || noCareer), `${group}|${comp}|${series}`);
  const on = SEASON_PAGES.findIndex((p) => p.to === "/seasons/marks");
  const head = <Head title="Seasons" crumb="Series marks · every player's mark out of 10, every series" chips={SEASON_PAGES.map((p) => p.label)} on={on}
    onChip={(i) => go(`${SEASON_PAGES[i]!.to}${keep}`)} />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Marking every series…</div></>;
  const d = q.data, b = d.body, roles = b?.team.map((p) => p.role) ?? [];
  const open = (g: string, c: string[], s: string) => {   // (every competition of the group ticked, or none: nothing in the address)
    const p = new URLSearchParams(); if (g) p.set("group", g); if (c.length && c.length < d.comps.length) p.set("comp", c.join("|")); if (s) p.set("series", s); if (nation) p.set("nation", nation);
    go(`/seasons/marks${p.toString() ? `?${p.toString()}` : ""}`);
  };
  return (
    <>
      {head}
      <div className="grid">
        {d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : <>
          <Tile span={12} title="Which series" note={<p>Pick whose series (every team, national sides, franchise leagues or domestic competitions), then the competition and the series. It opens on your team's latest series; ⭐ marks your team's.</p>}>
            <div className="field honpick">
              {d.groups.length > 1 && <div className="seg" role="group" aria-label="Teams">{d.groups.map((g) => (
                <button key={g} className={g === d.group ? "on" : ""} onClick={() => open(g, [], "")}>{g}</button>))}</div>}
              <Drop label="Competition" all={d.comps} on={d.ticked} keepOne local set={(v) => open(d.group, v, "")} />
              <Pick label="Series" value={d.pick} options={d.series.map((s) => ({ v: s.v, label: `${s.mine ? "⭐ " : ""}${s.label}` }))}
                set={(v) => open(d.group, d.ticked, v)} /></div></Tile>
          {b && <>
            {b.sides.map((side) => (
              <Tile key={side.team} span={12} title={`${side.mine ? "⭐ " : ""}${side.team} · ${side.label}`} right="every player, best first" note={<p>{b.note}</p>}>
                <MarksTable r={{ players: side.rows }} keep={keep} /></Tile>))}
            <Tile span={12} title="Team of the series" right="both sides, by their marks" note={<p>The best eleven of the series from both sides: the six best batters, the four best bowlers and the best of the rest, each by their mark.</p>}>
              <table className="c"><thead><tr><th>Player</th><th>Role</th><th className="r">Mark</th><th>In the series</th></tr></thead>
                <tbody>{b.team.map((p) => (
                  <tr key={p.player + p.team}><td><PName p={p.player} px={20} /><div className="how">{p.team}</div></td><td><WordIn v={p.role} all={roles} /></td>
                    <td className="r"><Mark v={Number(p.said)} /></td><td><span className="why">{p.line}</span></td></tr>))}</tbody></table></Tile>
            <Tile span={12} title="Most improved" right="on their last series in the format" note={<p>The player whose mark rose most on their own last series in this format (a rise of 1.5 or more).</p>}>
              {b.improved ? <div className="plain"><b>{b.improved.player}</b> ({b.improved.team}): {b.improved.now}, up {b.improved.rise} on
                {" "}{b.improved.before} {b.improved.before_label}.</div> : <div className="plain">No one rose by 1.5 or more on their last series.</div>}</Tile>
          </>}
        </>}
      </div>
    </>
  );
}
