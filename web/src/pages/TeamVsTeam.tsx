// Team v team (stage 2): two teams in one competition and season, against each other (only their meetings) or each
// against anyone (each side's own games, to size up two sides that haven't met), at any ground or one side's home.
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { get, type TvtPage, remember } from "../api";
import { Explain, FormatTicks, Logo, Missing, Num, Pick, three, Tile } from "../kit/base";
import { WhoIsBetter } from "../kit/teams";
import { AddedUp, BestWorst, Duels, TossRows, TwoBoards } from "../kit/versuslook";
import { dayY, NO_MATCHES, plural } from "../format";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import { T } from "../shell/names";
import { poss } from "../notes/common";
import * as NV from "../notes/versus";
import { TEAM_PAGES } from "./Teams";
import { TOP } from "../kit/sizes";

export function TeamVsTeam() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const [all, setAll] = useState(false);
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const want = { section: params.get("section") ?? "", season: params.get("season") ?? "", a: params.get("a") ?? "",
    b: params.get("b") ?? "", which: params.get("which") ?? "", ground: params.get("ground") ?? "" };
  const qs = Object.entries(want).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");
  const q = useQuery({ queryKey: ["teamvteam", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<TvtPage>(`/api/teamvteam?${qs}`) });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    remember(changes);
    const next: Record<string, string> = { ...want, ...changes };
    if ("section" in changes) Object.assign(next, { season: "", a: want.a, b: "", which: "", ground: "" });
    if ("a" in changes || "b" in changes || "season" in changes) Object.assign(next, { which: "", ground: "" });
    if ("which" in changes) next.ground = "";
    if (nation) next.nation = nation;
    go(`/teams/vs?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <Head title="Teams" crumb="Team v team · head to head" chips={TEAM_PAGES.map((p) => p.label)} on={1}
    onChip={(i) => go(`${TEAM_PAGES[i]!.to}${keep}`)} />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Putting the two teams side by side…</div></>;
  const d = q.data, p = d.page;
  if (!p) return <>{head}<div className="grid"><Tile span={12}><Missing why={NO_MATCHES} /></Tile></div></>;
  const b = p.body, m = b?.missing ?? {};
  const mark = (t: string) => `${t}${p.todo.includes(t) ? " (no games)" : ""}`;
  return (
    <>
      {head}
      <div className="grid">
        <Tile span={12} title="Pick a competition and two teams">
          <div className="plain">Against each other: only their meetings, at any ground or one side's home. Against anyone: each team's own games, to
            size up two sides that haven't met (home games next to away games, as for a game at one team's ground). Several competitions ticked
            are counted together, each compared with its own average.</div>
          <div className="drops">
            <FormatTicks all={d.choices.map((c) => c.section)} on={p.ticked} set={(v) => set({ section: v.join("|") })} />
            <Pick label="Season" value={p.season || "All seasons"} options={["All seasons", ...p.seasons]}
              set={(v) => set({ season: v === "All seasons" ? "" : v })} />
            {p.teams.length >= 2 && <>
              <Pick label="Team A" value={p.a} options={p.teams.map((t) => ({ v: t, label: mark(t) }))} set={(v) => set({ a: v, b: "" })} />
              <Pick label="Team B" value={p.b} options={(p.others ?? []).map((t) => ({ v: t, label: mark(t) }))} set={(v) => set({ b: v })} />
            </>}
          </div>
          {p.grounds.length > 0 && <>
            <div className="drops">
              <Pick label="Matches" value={p.which} options={[{ v: "each", label: "Against each other" }, { v: "any", label: "Against anyone" }]} set={(v) => set({ which: v })} />
              <Pick label="Where" value={p.ground} options={p.grounds.map((g) => ({ v: g.key, label: g.label }))} set={(v) => set({ ground: v })} />
            </div>
            {p.where_help && <div className="note">{p.where_help}</div>}</>}
        </Tile>
        {p.none ? <Tile span={12} title={p.teams.length >= 2 ? `${p.a} v ${p.b}` : p.name}><div className="plain"><T>{p.none}</T></div></Tile> : !b ? null : <>
          {p.info && <Tile span={12} title="Whose games these are" note={<p>Which games each side's figures come from: head to head when they have met, or each side against everyone (at the venue picked) when they haven't.</p>}><div className="plain"><T>{p.info}</T></div></Tile>}
          {b.tiles ? b.tiles.map((tl, i) => (
            <Tile key={tl.team} span={6} title={tl.team} className={i === 0 ? "tvA" : "tvB"} note={<><p>{poss(tl.team)} record in {tl.sub}: played, won–lost, win % (out of every game played), net run rate in white-ball cricket (runs per over scored less conceded) or draws in multi-day cricket, and their highest total. A figure in green is better than the other side's.</p><p>Here: {tl.figures.map((f) => `${f.k} ${f.v}`).join(" · ")}.</p></>}>
              <div className="row2" style={{ gap: 18, flexWrap: "wrap" }}><Logo team={tl.team} size={TOP} />
                <div className="kpis">{tl.figures.map((f) => <div key={f.k}><span>{f.k}</span><Num v={f.v} px={30} style={f.up ? { color: "var(--win-t)" } : undefined} /></div>)}</div></div>
              <div className="note">{tl.sub}</div>
            </Tile>)) : <Tile span={12}><Missing why={m.tiles} /></Tile>}
          <Tile span={12} title="Tale of the tape" right="who's better, and by how much" note={b.tape ? <><p>One bar for each measure, pointing at the side that's better and as long as its lead: {p.a} to the left in gold,
            {" "}{p.b} to the right in blue. The lead is a share of the lower figure (171 against 105 is 63% more); for a win % it's the difference in points. The figures themselves are at the two ends. For runs conceded per wicket and economy the lower figure
            is the better one.</p><p>{poss(p.a)} biggest lead is at the top, {poss(p.b)} at the bottom. Here: {b.tape.shows}</p></> : undefined}>
            {b.tape ? <><div className="plain"><b>{b.tape.verdict}</b></div><WhoIsBetter rows={b.tape.rows} a={p.a} b={p.b} />
              <Explain {...three(b.tape)} /></> : <Missing why={m.tape} />}</Tile>
          <Tile span={12} title="Head to head" note={b.meetings && !b.meetings.none ? <><p>Every meeting between the two in this competition, newest first (the first 8, the rest a click away); click one for its scorecard.</p><p>Here: {b.meetings.line}</p></> : undefined}>
            {!b.meetings ? <Missing why={m.meetings} /> : b.meetings.none ? <div className="plain"><T>{b.meetings.none}</T></div> : <>
              <div className="plain"><b><T>{b.meetings.line}</T></b></div>
              <div className="meets two">{b.meetings.rows.slice(0, 8).map((r) => (
                <Link key={r.id} to={`/matches/${r.id}${keep}`} className="meet"><b>{dayY(r.date)}</b>{r.stage ? ` · ${r.stage}` : ""} · {r.match}
                  <span className="how">{r.result}</span></Link>))}</div>
              {b.meetings.rows.length > 8 && (all
                ? <div className="meets two">{b.meetings.rows.slice(8).map((r) => (
                  <Link key={r.id} to={`/matches/${r.id}${keep}`} className="meet"><b>{dayY(r.date)}</b>{r.stage ? ` · ${r.stage}` : ""} · {r.match}
                    <span className="how">{r.result}</span></Link>))}</div>
                : <button className="btn quiet" style={{ marginTop: 10 }} onClick={() => setAll(true)}>All {b.meetings.rows.length} meetings</button>)}</>}
          </Tile>
          {b.bat_first ? b.bat_first.sides.map((x, i) => (
            <Tile key={x.team} span={6} title={`${x.team}: bat or bowl?`} right={x.rows.length > 1 ? "format by format" : undefined} className={i === 0 ? "tvA" : "tvB"} note={x.rows.length ? NV.toss(x) : undefined}>
              {x.rows.length ? <><TossRows t={x} /><div className="plain">{x.tell}</div><Explain {...three(x)} /></> : <div className="plain">No games decided here yet.</div>}</Tile>))
            : <Tile span={12} title="Bat or bowl?"><Missing why={m.bat_first} /></Tile>}
          <div className="part"><span className="tl2">Player by player</span></div>
          {b.duels && (b.duels.bat.length > 0 || b.duels.ball.length > 0) ? <>
            <Tile span={12} title="Bat against bat, ball against ball" right={`${p.a} v ${p.b}`} note={NV.duels(b.duels)}><Duels d={b.duels} a={p.a} b={p.b} /><div className="plain">{b.duels.duel.tell}</div><Explain {...three(b.duels.duel)} /></Tile>
            <Tile span={12} title="The two honours boards" right={`${p.a} v ${p.b}`} note={NV.boards(b.duels)}><TwoBoards d={b.duels} a={p.a} b={p.b} /><Explain {...three(b.duels.boards)} /></Tile></>
            : <Tile span={12} title="Bat against bat, ball against ball">{m.duels ? <Missing why={m.duels} /> : <div className="plain">Nobody has batted or bowled here yet.</div>}</Tile>}
          {b.added?.together.length ? <>
            <Tile span={12} title="The best and the worst, with bat and ball" right={`${p.a} v ${p.b}`} note={NV.best(p.ticked.length > 1)}><BestWorst d={b.added} a={p.a} /><div className="plain">{b.added.best.tell}</div><Explain {...three(b.added.best)} /></Tile>
            <Tile span={12} title="Bat and ball added up" right={plural(b.added.together.length, "player")} note={NV.sum(b.added, p.ticked.length > 1)}><AddedUp d={b.added} a={p.a} b={p.b} />{b.added.sum.tell && <div className="plain">{b.added.sum.tell}</div>}<Explain {...three(b.added.sum)} /></Tile></>
            : m.added ? <Tile span={12} title="The best and the worst, with bat and ball"><Missing why={m.added} /></Tile> : null}
        </>}
      </div>
    </>
  );
}
