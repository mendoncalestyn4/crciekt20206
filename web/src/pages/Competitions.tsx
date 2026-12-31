// Seasons · Competitions (stage 2): one competition as it's run in one season: the league table, the title race, the
// knockouts, every series and the World Test Championship, as the old site's Competitions page shows them.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { get, type CompPage, type Hosts, post, remember, type Tour } from "../api";
import { Explain, Logo, Missing, Pick, three, Tile } from "../kit/base";
import { RoadToTrophy, WhoWins } from "../kit/racelook";
import { Aside, CupRoad } from "../kit/cuplook";
import { TvTable } from "../kit/blocks";
import { SeriesTV } from "../kit/teamcharts";
import { Grid } from "../kit/teams";
import { aAn, f1, f2, overs, plural } from "../format";
import * as NC from "../notes/seasons";
import { poss } from "../notes/common";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import { T } from "../shell/names";
import { HEAD } from "../kit/sizes";

/** The Seasons section's pages, switched from the top of each. */
export const SEASON_PAGES = [{ label: "Competitions", to: "/seasons" }, { label: "Season", to: "/seasons/season" },
  { label: "Season review", to: "/seasons/review" }, { label: "Honours", to: "/seasons/honours" }, { label: "Series marks", to: "/seasons/marks" }];

export function Competitions() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const [cycle, setCycle] = useState("");
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const want = { event: params.get("event") ?? "", season: params.get("season") ?? "", games: params.get("games") ?? "",
    places: params.get("places") ?? "", extra: params.get("extra") ?? "", pick: params.get("pick") ?? "", series: params.get("series") ?? "",
    tab: params.get("tab") ?? "" };
  const qs = Object.entries(want).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
  const q = useQuery({ queryKey: ["competition", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<CompPage>(`/api/competition?${qs}`) });
  useReady(Boolean(q.data || q.error || noCareer), `${qs}|${cycle}`);
  const set = (changes: Record<string, string>) => {
    remember(changes);
    const next: Record<string, string> = { ...want, ...changes };
    if ("event" in changes) Object.assign(next, { season: "", games: "", places: "", extra: "", pick: "", series: "" });
    if ("season" in changes) Object.assign(next, { games: "", places: "", extra: "", series: "" });
    if (nation) next.nation = nation;
    go(`/seasons?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <Head title="Seasons" crumb="Competitions · tables, brackets and series" chips={SEASON_PAGES.map((p) => p.label)} on={0}
    onChip={(i) => go(`${SEASON_PAGES[i]!.to}${keep}`)} />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Working out the tables…</div></>;
  const d = q.data, m = d.missing ?? {}, ch = d.choices.find((c) => c.event === d.event);
  const r = d.race?.race, rm = d.race?.missing ?? {};
  const known = r?.fixed ? "Its knockouts have been played: your scorecards show who went through." : undefined;
  const shown = Boolean(d.league || d.knockouts || d.series || d.wtc);
  const cyc = d.wtc ? (cycle && d.wtc.tables[cycle] ? cycle : d.wtc.cycle) : "";
  return (
    <>
      {head}
      <div className="grid">
        <Tile span={12} title="Pick a competition and a season">
          <div className="plain">A competition as it's run: the ODI World Cup on its own, every bilateral ODI series together, each
            County Championship division apart. One at a time: a points table, a bracket and a title race belong to one competition.</div>
          {d.choices.length > 0 && <div className="drops">
            <Pick label="Competition" value={d.event} options={d.choices.map((c) => ({ v: c.event, label: c.event, note: plural(c.matches, "match") }))} set={(v) => set({ event: v })} />
            <Pick label="Season" value={d.season} options={ch?.seasons ?? []} set={(v) => set({ season: v })} />
            {d.event && <div className="drop"><Logo comp={d.event} size={HEAD} /></div>}
          </div>}
          {d.tabs && d.tabs.length > 1 && <div className="itabs" style={{ marginTop: 12 }}>{d.tabs.map((x, i) => (
            <button key={x} className={x === d.tab ? "on" : ""} onClick={() => set({ tab: i ? x : "" })}>{x}</button>))}</div>}
        </Tile>
        {d.hosts && <HostsTile key={`${d.hosts.competition}|${d.hosts.year}|${d.hosts.hosts.join("|")}`} h={d.hosts} />}
        {d.tab === "Tournament" && !d.none && (d.tournament ? <TourTiles t={d.tournament} keep={keep} word={d.tournament.word ?? "tournament"} />
          : <Tile span={12}><Missing why="The tournament couldn't be worked out." /></Tile>)}
        {d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : d.tab === "Tournament" ? null : <>
          {m.league ? <Tile span={12} title="League table"><Missing why={m.league} /></Tile> : d.league && <Tile span={12} title={d.league.title}>
            {d.league.groups.map((g, i) => <div key={i}>{g.label && <div className="glabel">{g.label}</div>}<Grid t={g} keep={keep} />
              {g.note && <div className="note"><T>{g.note}</T></div>}</div>)}
            {d.league.note && <div className="note">{d.league.note}</div>}
          </Tile>}
          {d.race_on && (rm.race ? <Tile span={12} title="Title race"><Missing why={rm.race} /></Tile> : r && <><Tile span={12} title="Title race" note={r.title ? NC.whoWins(d) : undefined}>
            {(r.title || r.groups.length > 0 || !r.fixed) && <div className="drops">
              <div className="drop"><label className="droplab" htmlFor="cp-games">League games per team</label>
                <input id="cp-games" className="typed num" type="number" min={1} max={60} value={r.games} disabled={r.fixed} title={known} onChange={(e) => set({ games: e.target.value })} /></div>
              <div className="drop"><label className="droplab" htmlFor="cp-places">Places that go through{r.many ? " (per group)" : ""}</label>
                <input id="cp-places" className="typed num" type="number" min={1} max={16} value={r.places} disabled={!r.knockouts || r.fixed} title={known}
                  onChange={(e) => set({ places: e.target.value })} /></div>
              {r.many && <div className="drop"><label className="droplab" htmlFor="cp-extra" title="The Blast also takes the two best third-placed sides.">…and the best next-placed sides</label>
                <input id="cp-extra" className="typed num" type="number" min={0} max={8} value={r.extra} disabled={!r.knockouts || r.fixed} title={known}
                  onChange={(e) => set({ extra: e.target.value })} /></div>}
              {r.teams.length > 0 && <Pick label="Team in colour" value={r.pick} options={r.teams} set={(v) => set({ pick: v })} />}
            </div>}
            {r.title && <><WhoWins d={r.title} pick={r.pick} right={`${d.event} ${d.season}`} /><div className="plain">{r.title.tell}</div><Explain {...three(r.title)} /></>}
            {r.groups.length > 0 && <div className="glabel" style={{ marginTop: 18 }}>The table and the chances now</div>}
            {r.groups.map((g, i) => <div key={i}>{g.label && <div className="glabel">{g.label}</div>}<Grid t={g} /></div>)}
            {r.caption && <div className="note">{r.caption}</div>}
            {(r.title || r.groups.length > 0) && <div className="note">{r.note}</div>}
          </Tile>
          {r.road && <Tile span={12} title={`${poss(r.road.team)} road to the trophy`} note={NC.trophyRoad(d)}><RoadToTrophy d={r.road} right={`${d.event} ${d.season}`} />
            {r.road.tell && <div className="plain">{r.road.tell}</div>}<Explain {...three(r.road)} /></Tile>}</>)}
          {m.knockouts ? <Tile span={12} title="Knockouts"><Missing why={m.knockouts} /></Tile> : d.knockouts && (d.knockouts.road || d.knockouts.beside.length > 0) && <Tile span={12} title={d.knockouts.road ? "The road to the cup" : "Knockouts"} right={`${d.event} ${d.season}`} note={NC.road(d)}>
            {d.knockouts.road && <><CupRoad d={d.knockouts.road} /><div className="plain">{d.knockouts.road.tell}</div></>}
            {d.knockouts.note && <div className="plain">{d.knockouts.note}</div>}
            <Aside games={[...(d.knockouts.road?.rest ?? []), ...d.knockouts.beside]} />
            {d.knockouts.road && <Explain {...three(d.knockouts.road)} />}
          </Tile>}
          {m.series ? <Tile span={12} title="Series"><Missing why={m.series} /></Tile> : d.series && <>
            <Tile span={12} title="Series"><Grid t={d.series.table} />{d.series.table.note && <div className="note">{d.series.table.note}</div>}</Tile>
            <Tile span={12} title="One series, match by match">
              <div className="drops long"><Pick label="Series" value={String(d.series_pick ?? 0)} options={d.series.each.map((s, i) => ({ v: String(i), label: s.label }))}
                set={(v) => set({ series: v })} /></div>
              {(() => { const e = d.series!.each[d.series_pick ?? 0], one = d.series_one, l = one?.ladder;
                if (!e) return null;
                return <>
                  {l ? <><div style={{ marginTop: 14 }}><SeriesTV s={l} team={one!.team} /></div><div className="plain"><T>{l.story.deck}</T></div>{l.tv && <Explain {...l.tv} />}</>
                    : <>{one?.missing.ladder && <Missing why={one.missing.ladder} />}<div className="glabel" style={{ marginTop: 16 }}>Every match</div><Grid t={e.matches} keep={keep} /></>}
                </>; })()}
            </Tile>
            {d.series_one?.ladder && (() => { const one = d.series_one!, l = one.ladder!;
              return <>
                <Tile span={6} title="Most runs in the series" note={<><p>The top run-scorers of the series picked, both sides, with their innings, highest score (* not out) and strike rate (runs per 100 balls); your team's players lit.</p>{l.most_runs[0] ? <p>Top: {String(l.most_runs[0].player)}, {plural(Number(l.most_runs[0].runs), "run")}.</p> : null}</>}>
                  <TvTable rows={l.most_runs} mine={one.team} cols={[["Runs", (x) => x.runs], ["Inns", (x) => x.inns], ["HS", (x) => `${x.hs}${x.hs_no ? "*" : ""}`], ["SR", (x) => (x.balls ? f1((x.runs / x.balls) * 100) : "–")]]} parts={(x) => ({ runs: x.runs, bf: x.balls, inns: x.inns })} /></Tile>
                <Tile span={6} title="Most wickets in the series" note={<><p>The top wicket-takers of the series picked, both sides, with the runs they gave away, overs and economy (runs per over); your team's players lit.</p>{l.most_wickets[0] ? <p>Top: {String(l.most_wickets[0].player)}, {plural(Number(l.most_wickets[0].wickets), "wicket")}.</p> : null}</>}>
                  <TvTable rows={l.most_wickets} mine={one.team} cols={[["Wkts", (x) => x.wickets], ["Runs", (x) => x.runs], ["Overs", (x) => overs(x.balls)], ["Econ", (x) => f2(x.economy)]]} /></Tile>
              </>; })()}
            {d.series_one?.tournament && <TourTiles t={d.series_one.tournament} keep={keep} word="series" />}
            {d.series_one?.missing.xi ? <Tile span={12} title="Team of the series"><Missing why={d.series_one.missing.xi} /></Tile>
              : d.series_one?.xi && <Tile span={12} title={d.series_one.xi.title}>{d.series_one.xi.none ? <div className="plain">{d.series_one.xi.none}</div>
                : <><Grid t={d.series_one.xi} keep={keep} />{d.series_one.xi.note && <div className="note">{d.series_one.xi.note}</div>}</>}</Tile>}
          </>}
          {m.wtc ? <Tile span={12} title="World Test Championship"><Missing why={m.wtc} /></Tile> : d.wtc && <Tile span={12} title="World Test Championship">
            <div className="drops"><Pick label="Cycle" value={cyc} options={d.wtc.cycles.map((c) => ({ v: c.key, label: c.label }))} set={setCycle} /></div>
            {d.wtc.tables[cyc] && <><Grid t={d.wtc.tables[cyc]!} />
              {d.wtc.tables[cyc]!.heading && <div className="plain" style={{ marginTop: 12 }}><b>{d.wtc.tables[cyc]!.heading}</b></div>}</>}
            <div className="note">{d.wtc.note}</div>
          </Tile>}
          {!shown && <Tile span={12}><Missing why="No league, knockout or series matches in this competition and season yet." /></Tile>}
        </>}
        {d.every && d.every.rows.length > 0 && <Tile span={12} title="Every competition in this career">
          <Grid t={d.every} />{d.every.note && <div className="note">{d.every.note}</div>}</Tile>}
      </div>
    </>
  );
}

/** One tournament (or one series) at a glance (your request of 1 December): the best player, batter, bowler and
 *  all-rounder; every team ranked with its batting and bowling; who's batting and bowling best; the best openers,
 *  batting pairs and bowling pairs. */
/** Who hosted a tournament played with no home side (your request of 18 December): up to three countries, saved with
 *  the career. The hosts' games then count as home for them everywhere on the site. */
function HostsTile({ h }: { h: Hosts }) {
  const qc = useQueryClient();
  const [picked, setPicked] = useState<string[]>(() => [...h.hosts, "", "", ""].slice(0, h.max));
  const [busy, setBusy] = useState(false);
  const [said, setSaid] = useState("");
  const options = [{ v: "", label: "—" }, ...h.teams.map((t) => ({ v: t, label: t, note: "played in it" })),
    ...h.others.map((t) => ({ v: t, label: t }))];
  const now = picked.filter(Boolean);
  const changed = now.join("|") !== h.hosts.join("|");
  const save = (hosts: string[]) => {
    setBusy(true);
    post<{ message: string }>("/api/hosts", { competition: h.competition, year: h.year, hosts })
      .then((r) => { setSaid(r.message); return qc.invalidateQueries(); })
      .catch((e) => setSaid(String(e)))
      .finally(() => setBusy(false));
  };
  return (
    <Tile span={12} title={`🏟️ Hosted in · ${h.competition} ${h.year}`} right={h.hosts.length ? h.hosts.join(" & ") : "neutral grounds"}
      note={<><p>The scorecards can't say where {aAn(h.competition)} {h.competition} was played, so every game counts as on a neutral ground until you pick its hosts (up to {h.max}, for co-hosts). Then a host's games count as home for them and away for their opponents everywhere on the site (home and away records, home advantage, the toss, the score to aim for), and every game of it counts as played in the hosts' country in the records by country (the player page's country by country, who travels well).</p>{h.line ? <p>{h.line}</p> : null}</>}>
      <div className="plain">{h.hosts.length
        ? <>Hosted in {h.hosts.map((x, i) => <span key={x}>{i ? " & " : ""}<Logo team={x} size={34} /> <T>{x}</T></span>)}.</>
        : "Not picked yet: every game counts as on a neutral ground."}</div>
      <div className="drops">
        {picked.map((v, i) => <Pick key={i} label={i ? `Co-host ${i}` : "Host"} value={v} options={options}
          set={(x) => setPicked(picked.map((p, j) => (j === i ? x : p)))} />)}
      </div>
      <div className="field">
        <button className="btn" disabled={busy || !changed} onClick={() => save(now)}>Save the hosts</button>
        {h.hosts.length > 0 && <button className="btn quiet" disabled={busy} onClick={() => { setPicked(Array(h.max).fill("")); save([]); }}>Clear (neutral grounds)</button>}
        {said && <span className="note" style={{ marginTop: 0 }}>{said}</span>}
      </div>
      {h.record && <><div className="plain" style={{ marginTop: 10 }}><b>Hosts at their own tournaments</b></div><Grid t={h.record} /></>}
    </Tile>
  );
}

function TourTiles({ t, keep, word }: { t: Tour; keep: string; word: string }) {
  const m = t.missing ?? {};
  const one = (key: keyof Tour, title: string, span = 12) => {
    const g = t[key] as (Tour["awards"]);
    if (m[key as string]) return <Tile key={key as string} span={span} title={title}><Missing why={m[key as string]} /></Tile>;
    if (!g) return null;
    const what: Record<string, string> = {
      openers: `The opening pairs with the most runs together in this ${word}, from the fall of wickets where the card shows who opened.`,
      pairs: `The batting pairs with the most runs together in this ${word}, from stands where the card shows who batted together.`,
      bowl_pairs: `Two bowlers who bowled in the same innings in this ${word}: their wickets and runs together.`,
    };
    // (a box with nothing to show yet still says what it will show)
    return <Tile key={key as string} span={span} title={title} note={g.none && what[key as string] ? <p>{what[key as string]} {g.none}</p> : undefined}>
      {g.none ? <div className="plain">{g.none}</div>
      : <><Grid t={g} keep={keep} />{g.note && <div className="note"><T>{g.note}</T></div>}</>}</Tile>;
  };
  return <>
    {one("awards", `The best of the ${word}`)}
    {word !== "series" && one("teams", "Every team ranked")}
    {one("batting", "Who's batting best")}
    {one("bowling", "Who's bowling best")}
    {one("openers", "The best openers", 6)}
    {one("pairs", "The best batting pairs", 6)}
    {one("bowl_pairs", "The best bowling pairs")}
  </>;
}
