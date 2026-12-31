// Matches: find a match (by competition, team, or typing), the best games, and one match in full: the summary with
// the player of the match, the report and its excitement rating, the win chance through the match, your side's best
// and worst, your notes, the scorecard one innings at a time, and every innings wicket by wicket.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router";
import { get, type BestGames, type Finder, type MatchPage, remember } from "../api";
import { Drop, Explain, Logo, Missing, Name, Pick, PName, Tile } from "../kit/base";
import { MatchSummary, Scorecard } from "../kit/blocks";
import { MatchBlameBars } from "../kit/round9";
import { ScoreRows } from "../kit/season";
import { BestTable, NoteBox } from "../kit/match";
import { Sym } from "../kit/sym";
import { ChapterChart, ExcitementMeter, hasDrawStrip, RaceChart } from "../kit/matchcharts";
import { calls, FORMAT, NO_MATCHES, ord, thou } from "../format";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import { EXCITEMENT, POINTS, poss } from "../notes/common";
import * as N9 from "../notes/round9";
import { T } from "../shell/names";
import { ROW, CARD } from "../kit/sizes";

const PAGE = 15;   // matches listed at first, and how many more each "Show more" adds

export function MatchesHome() {
  const { nation, career } = useShell();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const [params, setParams] = useSearchParams();
  const section = params.get("section") ?? "", team = params.get("team") ?? "";
  const [typed, setTyped] = useState("");
  const [shown, setShown] = useState(PAGE);
  const f = useQuery({ queryKey: ["finder", section, team], queryFn: () =>
    get<Finder>(`/api/matches?section=${encodeURIComponent(section)}&team=${encodeURIComponent(team)}`) });
  const sec = f.data?.section ?? "";
  const best = useQuery({ queryKey: ["best", sec, team], enabled: Boolean(sec), queryFn: () =>
    get<BestGames>(`/api/matches/best?section=${encodeURIComponent(sec)}&team=${encodeURIComponent(team)}`) });
  useReady(Boolean((f.data && best.data) || f.error || best.error), `${sec}|${team}`);
  const set = (k: string, v: string) => {
    remember({ [k]: v });
    const p = new URLSearchParams(params);
    if (v) p.set(k, v); else p.delete(k);
    if (k === "section") p.delete("team");
    setParams(p);
  };
  const words = typed.toLowerCase().split(/\s+/).filter(Boolean);
  const hits = useMemo(() => (f.data?.matches ?? []).filter((m) => words.every((w) => m.label.toLowerCase().includes(w))),
    [f.data, typed]);   // eslint-disable-line react-hooks/exhaustive-deps
  const sides = useMemo(() => hits.slice(0, shown).flatMap((m) => [m.home, m.away]), [hits, shown]);          // (a side without a logo keeps its room when another here has one)
  if (f.error) return <><Head title="Matches" crumb="Find a match" /><div className="grid"><Tile span={12}><Missing why={String(f.error)} /></Tile></div></>;
  if (!f.data) return <><Head title="Matches" crumb="Find a match" /><div className="empty">Finding your matches…</div></>;
  if (career && career.matches === 0) return <><Head title="Matches" crumb="Find a match" /><div className="grid"><Tile span={12}><Missing why={NO_MATCHES} /></Tile></div></>;
  const d = f.data, all = d.section === "All sections", several = d.ticked.length > 1, every = d.sections.slice(1);
  return (
    <>
      <Head title="Matches" crumb="Find a match" />
      <div className="grid">
        <Tile span={12} title="Find a match" note={<p>Every match in the career, newest first, {d.matches.length.toLocaleString("en-GB")} in all: narrow it by competition and team, then type a team, a date, a stage like "Final" or a result. ✓ means every sum on that scorecard checked out against the others (runs, wickets, extras, the fall of wickets); ⚠ means one didn't, and opening it says which.</p>} right={`${d.matches.length.toLocaleString("en-GB")} to choose from, newest first`}>
          <div className="plain">Narrow the list by competition or team, then type to search: a team, a date, a stage like "Final", or a result.</div>
          <div className="note">International matches are grouped by format (all Tests, all ODIs, all T20Is, World Cups included); everything else, like the
            IPL, the T20 Blast and each County Championship division, is its own competition.</div>
          <div className="drops">
            {every.length > 1 && <Drop label="Competition" all={every} on={all ? every : d.ticked} keepOne local
              set={(v) => set("section", v.length === every.length ? "All sections" : v.join("|"))} />}
            <Pick label="Team" value={d.team || "All teams"} options={d.teams} set={(v) => set("team", v === "All teams" ? "" : v)} />
            <div className="drop wide"><span className="droplab">Search</span>
              <input className="typed" value={typed} onChange={(e) => { setTyped(e.target.value); setShown(PAGE); }} placeholder="Type to search, e.g. 'Final' or 'Kent'" aria-label="Search the matches" /></div>
          </div>
          <div className="mlist">{hits.slice(0, shown).map((m) => (
            <Link key={m.id} to={`/matches/${m.id}${keep}`} className="mli">
              <span className="when">{m.label.split(" · ")[0]}</span>
              <span className="cell"><Logo team={m.home} size={CARD} room={sides} /><Name p={`${m.home} v ${m.away}`} px={21} /><Logo team={m.away} size={CARD} room={sides} /></span>
              <span className="how row2" style={{ gap: 8 }}><span className="cslot"><Logo comp={m.event} size={CARD} /></span>{m.name}</span><span className="res">{m.result}{m.checked === false ? <span className="chk bad" title="A sum on this scorecard didn't add up: open it to see which"> ⚠</span>
                : <span className="chk" title="Every sum on this scorecard checked against the others"> ✓</span>}</span></Link>))}
            {!hits.length && <div className="empty">No match fits "{typed}".</div>}</div>
          {hits.length > shown && <div className="field"><button className="btn quiet" onClick={() => setShown(shown + 30)}>{hits.length - shown > 30 ? "Show 30 more" : hits.length - shown > 1 ? `Show the other ${hits.length - shown}` : "Show the last one"}</button>
            <span className="note" style={{ marginTop: 0 }}>Showing the newest {shown} of {hits.length.toLocaleString("en-GB")}; type to narrow the list.</span></div>}
        </Tile>
        <Tile span={12} title={`Our score v theirs${d.scores ? ` · ${d.scores.team} · ${d.name}` : ""}`} right={d.scores ? `the latest ${d.scores.results.length}, newest at the bottom` : undefined} note={<p>One team's total against the other side's for each of its matches here, newest at the bottom: its total in gold, the other side's in blue, joined in green when it won and red when it lost (a Test's innings each on its own line), with each competition's average totals. Games shortened by rain are left out of the averages. Pick a team above to fill it in.</p>}>
          {d.scores ? <><ScoreRows results={d.scores.results} scores={d.scores.summary} />
            <div className="note">Both totals on one line for each match: {poss(d.scores.team)} in gold, the other side's in blue, joined in green when they won and
              red when they lost; a Test's innings each on its own line. Games shortened by rain are left out of the averages.</div>
            {d.scores.summary.lines && <Explain {...d.scores.summary.lines} />}</>
            : <div className="plain">Pick a team to see its totals against the other side's, match by match (each competition's averages kept apart).</div>}
        </Tile>
        <Tile span={12} title={`Best games · ${d.name}${d.team !== "All teams" ? ` · ${d.team}` : ""}`} right="rated out of 10 for excitement" note={<p>The most exciting games here{d.team !== "All teams" ? ` of ${d.team}` : ""}, best first. {EXCITEMENT}</p>}>
          {best.data ? (best.data.rows.length ? <BestTable rows={best.data.rows} showSection={all || several} keep={keep} /> : <Missing why="No matches here yet." />)
            : <div className="empty">Rating every match…</div>}
          <div className="note">Out of 10, from the whole match: the finish up to 5 (a tie, a 1-run or last-ball win is 5, a super over 6½),
            twists and turns up to 2 (how far and how often the win chance swung), a comeback up to 1½, the stakes up to 1 (a final or
            series decider; a semi-final, or a late league game in the race to go through, 0.7; levelling a series 0.5), big moments up
            to ½ and a shock result up to ½. The rating stops at 10. Ranked within each competition.</div>
        </Tile>
      </div>
    </>
  );
}

/** one game of a competition, as said in "a usual T20I" */
const ONE_OF: Record<string, string> = { Tests: "Test", ODIs: "ODI", T20Is: "T20I" };
const TABS = ["Summary", "Scorecard", "Wicket by wicket"];
const VIEWS = ["summary", "scorecard", "wickets"];

export function MatchView() {
  const { pick = "" } = useParams();
  const { nation, career } = useShell();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const [params, setParams] = useSearchParams();   // the view is in the address, so a link or a refresh keeps it
  const tab = Math.max(0, VIEWS.indexOf(params.get("view") ?? "summary"));
  const setTab = (i: number) => { const p = new URLSearchParams(params); if (i) p.set("view", VIEWS[i]!); else p.delete("view"); setParams(p); };
  const q = useQuery({ queryKey: ["match", pick], queryFn: () => get<MatchPage>(`/api/match/${encodeURIComponent(pick)}`), retry: false });
  useReady(Boolean(q.data || q.error), `${pick}|${tab}`);
  // opened from the Inbox's "How the plan went" (#plan): straight to the plan review, once the match is in
  const hash = useLocation().hash;
  useEffect(() => {
    if (hash !== "#plan" || !q.data) return;
    const wait = window.setTimeout(() => document.getElementById("plan")?.scrollIntoView({ block: "start" }), 120);
    return () => window.clearTimeout(wait);
  }, [hash, q.data]);
  if (q.error) return <><Head title="Matches" crumb="No such match" /><div className="grid"><Tile span={12}><Missing why={String(q.error)} />
    <Link className="btn quiet" to={`/matches${keep}`}>Find a match</Link></Tile></div></>;
  if (!q.data) return <><Head title="Matches" crumb="Opening the match…" /><div className="empty">Working out the match…</div></>;
  const d = q.data;
  const m = { ...d.match, pom: d.match.pom ? { ...d.match.pom, report: d.report } : null };
  // both sides' innings beside each other: the 1st of each, then the 2nd; the side that batted first in the match first
  const first = m.cards[0]?.team ?? d.home, second = first === d.home ? d.away : d.home;
  const rounds = [...new Set(m.cards.map((c) => c.team_innings ?? 1))].sort((a, b) => a - b);
  const roundOf = (n: number) => { const no = new Map(m.cards.map((c) => [c.innings_no, c.team_innings ?? 1]));
    return d.wickets.innings.filter((i) => no.get(i.innings_no) === n && i.steps.length).sort((a, b) => Number(a.team !== first) - Number(b.team !== first)); };
  return (
    <>
      <Head title="Matches" crumb={d.kicker} chips={TABS} on={tab} onChip={setTab} />
      <div className="back"><Link to={`/matches?section=${encodeURIComponent(d.section)}${nation ? `&nation=${encodeURIComponent(nation)}` : ""}`}>← Every {d.section.startsWith("The ") ? `match in ${d.section}` : `${FORMAT[d.section] ?? d.section} match`}</Link></div>
      <div className="grid">
        {tab === 0 && <>
          <Tile span={12}><MatchSummary m={m} />
            {d.checked && (d.checked.ok
              ? <div className="note" title={`Checked: ${d.checked.checks.join("; ")}.`}><span className="chk">✓</span> Checked: every sum on this scorecard adds up
                (the totals, extras, overs, wickets, fall of wickets and the result).</div>
              : <div className="plain"><span className="chk bad">⚠</span> {d.checked.problems.length === 1 ? "One sum" : `${d.checked.problems.length} sums`} on
                this scorecard didn't add up, so treat its numbers with care: {d.checked.problems.join("; ")}.</div>)}
            {d.checked?.unclear?.length ? <div className="note">Bowlers who share a name: {d.checked.unclear.join("; ")}.</div> : null}
            {d.guessed?.length ? <div className="note">✎ Figures put right by the site (the game's card didn't add up and couldn't say
              how, so the closest fair answer is used): {d.guessed.join("; ")}.</div> : null}</Tile>
          {d.lead && <Tile span={12} title="📏 The first-innings lead" note={<p>What a lead like this one has been worth in this competition: how often the side that far ahead after both first innings went on to win (from Insights → First-innings lead).</p>}><div className="plain"><T>{d.lead}</T></div></Tile>}
          {d.rain && <Tile span={12} title="🌧️ Rain" note={<p>The scorecard shows this game was shortened by rain (a revised target or overs). Its first innings wasn't made over the full overs, so it's left out of the score-to-aim-for and total-band sums, and its excitement is judged on the margin only.</p>}><div className="plain">{d.rain}</div></Tile>}
          {d.corrected?.length ? <Tile span={12} title="✎ Scorecard put right" note={<p>The game's card didn't add up (a total, the extras, a bowler's figures or a side's name disagree with the rest of the card). Where the card itself shows what happened, the site counts it that way, and every change is listed here so nothing is hidden.</p>}>
            <div className="plain">The scorecard doesn't agree with itself; the rest of it shows what happened, so it's counted this way:</div>
            {d.corrected.map((x) => <div className="how" key={x}>{x}.</div>)}</Tile> : null}
          <Tile span={7} title="Excitement rating · out of 10" right={d.excitement ? `${ord(d.excitement.rank)} of ${d.excitement.of.toLocaleString("en-GB")}` : undefined}
            note={<p>How exciting the match was, out of 10, against every other in {d.section}. The coloured arc is made of what earned it, each part as long as the points it gave, after the one point every match starts with; the
              needle is the rating and the notch a usual game here. Beside it: each part's points, and why.</p>}>
            {d.excitement ? <><ExcitementMeter ex={d.excitement} what={ONE_OF[d.section] ?? "game here"} />
              <div className="note">The whole match counts. The finish, twists and turns (how far the win chance moved, wicket by wicket, and how often there was a new favourite) and a comeback
                can add 9 between them, any one of them most of it; the stakes add up to 1, big moments up to ½ and a shock result up to ½. Nothing is over 10.</div>{d.excitement.lines && <Explain {...d.excitement.lines} />}</>
              : <Missing why={d.match.cards.every((c) => !c.balls && !c.runs && !c.wickets) ? "Not rated: not a ball was bowled." : "Too few matches in this competition to rate yet."} />}
            {!d.match.pom && <div className="deck" style={{ marginTop: 12 }}><T>{d.report}</T></div>}
          </Tile>
          <Tile span={5} title="📝 Your notes on this match" note={<p>Your own words about this match, kept with the career (and in its backups). Only you write here; nothing on the site changes it.</p>}><NoteBox mid={d.id} note={d.note} /></Tile>
          {/* (under the notes, beside the rating: together they're about as tall as it is) */}
          {d.blame && !d.blame.none && <Tile span={5} title="Bat or ball" right={`runs against the usual · ${d.blame.team}`} note={N9.matchBlame(d.blame)}><MatchBlameBars b={d.blame} /></Tile>}
          {d.win && <Tile span={12} title="Win chance through the match" right={d.win.none ? undefined : `chance for ${d.win.team1}`}
            note={d.win.none ? undefined : <><p>The match as a tug of war: the chance of {d.win.team1} (who batted first) winning, at the start of each innings and after every wicket, from the
              runs, the wickets in hand, the target{d.win.multi ? " and the overs left" : ""}, and what they've been worth in every finished game here. The gold and blue areas show who was ahead and by how much; the middle line is even.</p>
              <p>The numbers on top are the chapters: the line is cut wherever it turned, never across two innings, and every chapter is shaded in the colour of the side that won it. Its card
              says what happened, from the scorecard, and how far the chance moved. The chapter with the biggest single swing is marked. A batter is named only when the scorecard settles who was in.</p>
              {d.win.multi && <p>Over several days a match can be drawn, so a draw counts as half a win here; point at any place for the chances of winning, drawing and losing.</p>}</>}>
            {d.win.none ? <Missing why={d.win.none} /> : <>
              <ChapterChart win={d.win} mine={career?.my_teams ?? []} />
              <div className="note">At the start of each innings and after every wicket ({d.win.team1} batted first); dotted lines: a new innings; the last point is the result.
                Above the middle {d.win.team1} were ahead, below it {d.win.team2}{d.win.multi ? `; a draw counts as half a win${hasDrawStrip(d.win) ? ", and the grey strip is the chance of one" : ""}` : ""}. The numbered
                chapters: each stretch one side won, in its colour.</div>
              <Explain is_={d.win.is_} best={d.win.best} best_label={d.win.best_label} best_id={d.win.best_id} for_={d.win.for_} /></>}
          </Tile>}
          {/* (not a ball bowled: no tables with nothing but their headings, 31 December) */}
          {d.top_scores.length > 0 && <Tile span={d.best_bowling.length ? 6 : 12} title="Top scores" note={<><p>The highest scores in the match, both sides together (* not out), with balls faced.</p>{d.top_scores[0] ? <p>Top: {d.top_scores[0].player}, {d.top_scores[0].score} off {d.top_scores[0].balls}.</p> : null}</>}>
            <table className="c"><thead><tr><th>Batter</th><th className="r">Score</th><th className="r">BF</th></tr></thead>
              <tbody>{d.top_scores.map((r) => (
                <tr key={r.player + r.team}><td><span className="cell"><Logo team={r.team} size={ROW} room={d.top_scores.map((y) => y.team)} /><PName p={r.player} px={21} /></span></td>
                  <td className="r"><span className="tn">{r.score}</span></td><td className="r"><span className="tn dimn">{thou(r.balls)}</span></td></tr>))}</tbody></table>
          </Tile>}
          {d.best_bowling.length > 0 && <Tile span={d.top_scores.length ? 6 : 12} title="Best bowling" note={<><p>The best bowling figures in the match, both sides together (most wickets, then fewest runs), with overs bowled.</p>{d.best_bowling[0] ? <p>Top: {d.best_bowling[0].player}, {d.best_bowling[0].figures} off {String(d.best_bowling[0].overs) === "1" ? "1 over" : `${d.best_bowling[0].overs} overs`}.</p> : null}</>}>
            <table className="c"><thead><tr><th>Bowler</th><th className="r">Figures</th><th className="r">Overs</th></tr></thead>
              <tbody>{d.best_bowling.map((r) => (
                <tr key={r.player + r.team}><td><span className="cell"><Logo team={r.team} size={ROW} room={d.best_bowling.map((y) => y.team)} /><PName p={r.player} px={21} /></span></td>
                  <td className="r"><span className="tn">{r.figures}</span></td><td className="r"><span className="tn dimn">{r.overs}</span></td></tr>))}</tbody></table>
          </Tile>}
          {d.sides.map((s) => (
            <Tile span={d.sides.length === 1 ? 12 : 6} key={s.team} title={`⭐ ${s.team}: best and worst in this match`} note={<><p>{poss(s.team)} three biggest contributors in this match and those who did least, by match impact: {POINTS}. No fielding counts. Did least: of those who batted in the top seven or bowled.</p>{s.best[0] ? <p>Best: {s.best[0].player}, {s.best[0].figures}.</p> : null}</>}>
              <div className="bw"><div><div className="k3">Best</div>{s.best.map((b, i) => (
                <div className="bwr" key={b.player}><Sym s={["🥇", "🥈", "🥉"][i]!} px={26} /><PName p={b.player} px={22} /><span className="how">{b.figures}</span></div>))}</div>
                <div><div className="k3">Did least</div>{s.worst.length ? s.worst.map((b) => (
                  <div className="bwr" key={b.player}><Sym s="🔻" px={24} /><PName p={b.player} px={22} /><span className="how">{b.figures}</span></div>))
                  : <div className="note">Everyone who batted or bowled chipped in.</div>}</div></div>
              <div className="note">By match impact, as on the player pages: {POINTS} (no fielding is counted). Did least: of those who batted in the top seven or bowled.</div>
            </Tile>))}
          {(d.plans ?? []).map((p, k) => (
            <Tile span={12} key={`plan-${p.team}`} id={k === 0 ? "plan" : undefined} title={`📋 ${p.team}: how the plan went`} right={p.line ? calls(p.hits ?? 0, p.judged ?? 0, "went its way", "didn't go its way") : undefined}
              note={<p>The match plan of Opponent preview as it would have looked before this match (worked out again from this competition's earlier
                games only), each point against what happened: ✓ went the plan's way, ✗ didn't, · nothing to judge (the plan said either way, or the
                player didn't play). A batter is got early when out for under {"15 in T20 cricket, 20 in one-day cricket, 25 in multi-day cricket"} (in a
                two-innings match: out both times for under that in each innings on average), and has hurt you with twice that; a player who had to
                prove themselves did so with an innings of twice that or 3 wickets (4 in multi-day cricket), and didn't with an innings out for under
                it and no wicket (a low score not out is neither). Under each call that didn't work: what went wrong and how to do better.</p>}>
              {p.none ? <div className="plain">{p.none}</div> : <>
                <div className="plain"><b><T>{p.line ?? ""}</T></b></div>
                <table className="c plan-review" style={{ marginTop: 6 }}>
                  <colgroup><col style={{ width: 36 }} /><col style={{ width: "17%" }} /><col style={{ width: "27%" }} /><col /></colgroup>
                  <thead><tr><th></th><th className="lead">The plan</th><th>Said</th><th>What happened</th></tr></thead><tbody>
                  {([["✗", "Didn't work · and how to do better"], ["✓", "Worked"], ["·", "Nothing to judge"]] as const).flatMap(([mk, head]) => {
                    const rows = (p.points ?? []).filter((x) => x.mark === mk);
                    return rows.length ? [<tr key={`h-${mk}`} className="grp"><td colSpan={4}><div className="glabel" style={{ margin: "6px 0 0" }}>{head} ({rows.length})</div></td></tr>,
                      ...rows.map((x, i) => <tr key={`${mk}-${x.what}-${i}`}><td className={`mk ${x.mark === "✓" ? "ok" : x.mark === "✗" ? "bad" : ""}`}>{x.mark}</td>
                        <td className="lead">{x.what}</td><td><T>{x.said}</T></td><td><T>{x.went}</T>{x.tip && <div className="how" style={{ marginTop: 4 }}>💡 <T>{x.tip}</T></div>}</td></tr>)] : [];
                  })}</tbody></table></>}
            </Tile>))}
        </>}
        {tab === 1 && <Scorecard m={m} mine={career?.my_teams ?? []} lines={d.two_sides} />}
        {tab === 2 && <>
          {rounds.map((n) => { const inns = roundOf(n); return (
            <Tile span={12} key={n} title={`The race, wicket by wicket${rounds.length > 1 ? ` · ${ord(n)} innings` : ""}`} right={inns.length > 1 ? "both innings on one chart" : undefined}
              note={<p>Both sides' score at the fall of each wicket on one chart (the card has no overs, so wickets are the clock): the higher line was ahead with the same wickets down, and where the gap was widest it is marked. * not all out. The grey dashed line is the usual score at each wicket in {d.wickets.section}. Point at a wicket for the stand and who was in.</p>}>
              {inns.some((i) => i.steps.length) ? <RaceChart inns={inns} par={d.wickets.par} mine={career?.my_teams ?? []} first={first} second={second} /> : <Missing why="Not a ball was bowled." />}
              {d.two_sides?.[String(n)] && <Explain {...d.two_sides[String(n)]!.race} />}
            </Tile>); })}
          <Tile span={12} title="How to read it" note={<p>How to read the wicket-by-wicket charts above, and where the usual score comes from.</p>}>
            <div className="plain">Each dot is a wicket: the score when it fell. A flat stretch is a collapse; a steep one is a big stand that rebuilt the innings. The last dot
              with a * is where an innings that wasn't all out ended.</div>
            {d.wickets.par ? <div className="plain">Grey dashed line: the usual score when each wicket falls in {d.wickets.section}. Above it is
              ahead of the game, below it behind. Each step comes from the innings that got that far, so it stops where too
              few do.</div> : <div className="plain">No usual line yet: too few {FORMAT[d.wickets.section] ?? d.wickets.section} matches to say what's usual.</div>}
            <div className="plain">The scorecard gives the score at each wicket but not the over, so this shows wickets, not overs.</div>
            {d.wickets.innings.some((i) => i.steps.length) && <Explain is_={d.wickets.is_} best={d.wickets.best} best_label={d.wickets.best_label} best_id={d.wickets.best_id} for_={d.wickets.for_} />}
          </Tile>
        </>}
      </div>
    </>
  );
}
