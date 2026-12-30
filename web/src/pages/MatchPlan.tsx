// Opponent preview → Match plan (the owner's order of 15 December): their form and the predicted result, the toss,
// the score to make and what to keep them to, their key and weakest batters, their usual totals, the average where the
// match is, their bowlers and lower order, your players who must prove themselves, head to head, ideas for the match,
// the series, a suggested XI and records within reach. One pick for where the match is drives every venue part.
import type { ReactNode } from "react";
import { Link } from "react-router";
import type { LastTime, NGrid, Outcome, PlanWhere, PreviewPage } from "../api";
import { Explain, Lamps, Logo, Luck, Missing, PName, three, Tile } from "../kit/base";
import { MadeHow, StopThree } from "../kit/oppolook";
import { NewFaces } from "../kit/round9";
import { Grid, Md } from "../kit/teams";
import { T } from "../shell/names";
import { poss } from "../notes/common";
import * as NP from "../notes/preview";
import { calls, f1, ofThem, plural, rnd, sgn } from "../format";
import { CARD } from "../kit/sizes";

type P = PreviewPage;

/** A tile's title with the team's badge in front (only teams that have one). */
export function Titled({ team, text }: { team: string; text: string }) {
  return <span className="row2" style={{ gap: 10 }}><Logo team={team} size={CARD} />{text}</span>;
}
export const WHERE = ["Home", "Away", "Neutral"];

/** The Home / Away / Neutral buttons. */
export function WherePick({ w, set }: { w: string; set: (x: string) => void }) {
  return <div className="itabs" style={{ gridColumn: "auto", margin: 0 }}>{WHERE.map((x) => (
    <button key={x} className={x === w ? "on" : ""} onClick={() => set(x)}>{x}</button>))}</div>;
}

const Lines = ({ x }: { x?: PlanWhere }) => x ? <>
  {x.line && <div className="plain"><T>{x.line}</T></div>}
  {(x.lines ?? []).map((l) => <div key={l} className="plain"><T>{l}</T></div>)}
</> : <div className="plain">Nothing here yet.</div>;

const CALL_ICON: Record<string, string> = { bat: "🏏", bowl: "🎯", either: "🪙" };

export function MatchPlan({ d, w, setWhere, keep, aim, toTab }: {
  d: P; w: string; setWhere: (x: string) => void; keep: string; aim: ReactNode; toTab: (t: string) => void;
}) {
  const h = d.head!, b = d.body!, m = b.missing ?? {}, me = d.mine === "—" ? "" : d.mine;
  const pr = h.predicted?.[w];
  const multi = b.kind === "multi";
  return <>
    <Tile span={12} title="Where is the match?">
      <div className="field" style={{ marginTop: 0 }}><WherePick w={w} set={setWhere} />
        <span className="plain">{w === "Home" ? "in your country (or at your ground)" : w === "Away" ? "in their country (or at their ground)" : "on a neutral ground"}: every part below that depends on the venue follows this.</span></div>
    </Tile>

    {/* 1. the opponent's form, and the predicted result */}
    {h.form && h.form.map((f) => <Tile key={f.team} span={me ? 6 : 12} title={<Titled team={f.team} text={`${f.team} in form`} />} right="last 5 against their usual" note={NP.form(f)}>
      {f.rows.length ? <table className="c"><tbody>{f.rows.map((r) => (
        <tr key={r.player}><td><PName p={r.player} px={21} /></td><td><span className="why">{r.what}: {r.line}</span><div className="how">last 5: {r.last}</div></td>
          <td className="r"><span className="tn">{r.lift}</span></td></tr>))}</tbody></table>
        : <div className="note">Nobody is hot right now: nobody's last 5 are in the best tenth of their own innings.</div>}</Tile>)}
    {me && <Tile span={12} title="🔮 Predicted result" note={pr ? NP.predicted(d, w) : undefined}>
      {pr ? <><div className="plain"><b>{pr.line}</b></div><Grid t={pr.steps} />
        {pr.movers && pr.movers.length > 0 && <div className="plain mvl"><b>Who moves it most:</b>{pr.movers.map((x) => (
          <span className="mvr" key={x.player}><Logo team={x.team} size={32} /><PName p={x.player} px={18} /><b className={x.points >= 0 ? "up" : "down"}>{sgn(x.points, 1)}</b></span>))}
          <span className="how">points of {poss(me)} chance, against a usual player in the same place</span></div>}
        <div className="note">{pr.note}</div></> : <Missing why={h.missing.predicted} />}</Tile>}

    {/* 2. the toss */}
    <Tile span={6} title="🪙 At the toss" note={b.toss?.note ? <p>{b.toss.note}</p> : undefined}>
      {!b.toss ? <Missing why={m.toss} /> : b.toss.none ? <div className="plain">{b.toss.none}</div> : (() => {
        const x = b.toss.venues?.[w];
        return x ? <><div className="hl" style={{ fontSize: 30 }}>{CALL_ICON[x.kind ?? "either"]} {x.call}</div>
          <Lines x={{ lines: x.lines }} />{x.few && <div className="note">Few games behind this: treat it as a lean, not a rule.</div>}</> : null;
      })()}</Tile>

    {/* 3. the score to make, and what to keep them to */}
    <Tile span={6} title={multi ? "🎯 First-innings totals here" : "🎯 Score to make, total to keep them to"} note={b.scores?.note ? <p>{b.scores.note}</p> : undefined}>
      {!b.scores ? <Missing why={m.scores} /> : b.scores.none ? <div className="plain">{b.scores.none}</div> : (() => {
        const x = b.scores.venues?.[w];
        return x ? <><div className="plain"><b><T>{x.bat ?? ""}</T></b></div><div className="plain"><b><T>{x.bowl ?? ""}</T></b></div>
          {x.also && <div className="plain"><T>{x.also}</T></div>}</> : null;
      })()}
      {b.lead_worth && <div className="note"><T>{b.lead_worth}</T></div>}
      {me && <details className="more"><summary>More: how sure it is, and every game against them here</summary>{aim}</details>}
    </Tile>

    {/* 4. their key batters to get early, and their weakest (top 6) */}
    <Tile span={12} title={<Titled team={d.opp} text={`${d.opp}: batters to get early, and their weakest`} />} right="their top 6 as they pick it now" note={b.key_batters?.note ? <p>{b.key_batters.note}</p> : undefined}>
      {!b.key_batters ? <Missing why={m.key_batters} /> : b.key_batters.none ? <div className="plain"><T>{b.key_batters.none}</T></div> : <>
        <div className="k3">Get them early</div>{b.key_batters.key && <Grid t={b.key_batters.key} keep={keep} />}
        <div className="k3" style={{ marginTop: 12 }}>Their weakest</div>
        {b.key_batters.weak ? <Grid t={b.key_batters.weak} keep={keep} /> : <div className="plain">None of their top 6 is below the usual batter here.</div>}
        <div className="note">{b.key_batters.note}</div></>}</Tile>

    {(b.three || m.three) && <Tile span={6} title="Stop these three" right={d.opp} note={b.three ? NP.stop(b) : undefined}>
      {b.three ? <><StopThree d={b.three} me={me} /><div className="plain"><T>{b.three.tell}</T></div><Explain {...three(b.three)} /></> : <Missing why={m.three} />}</Tile>}
    {(b.made || m.made) && <Tile span={6} title="In sixes, fours or running?" right={d.opp} note={b.made ? NP.made(b) : undefined}>
      {b.made ? <><MadeHow d={b.made} opp={d.opp} /><div className="plain"><T>{b.made.tell}</T></div><Explain {...three(b.made)} /></> : <Missing why={m.made} />}</Tile>}

    {/* 5. their usual totals, 6. the average where the match is */}
    <Tile span={6} title={<Titled team={d.opp} text={`${d.opp}: their usual totals`} />} note={b.their_totals?.note ? <p>{b.their_totals.note}</p> : undefined}>
      {!b.their_totals ? <Missing why={m.their_totals} /> : b.their_totals.none ? <div className="plain">{b.their_totals.none}</div> : <>
        <div className="glabel">{b.their_totals.venues?.[w]?.where || w}</div><Lines x={b.their_totals.venues?.[w]} />
        <div className="glabel">Everywhere</div><Lines x={b.their_totals.venues?.All} /></>}</Tile>
    <Tile span={6} title="🏟️ The average where the match is" note={b.venue_avg?.note ? <p>{b.venue_avg.note}</p> : undefined}>
      {!b.venue_avg ? <Missing why={m.venue_avg} /> : b.venue_avg.none ? <div className="plain">{b.venue_avg.none}</div> : <Lines x={b.venue_avg.venues?.[w]} />}</Tile>

    {/* 7. their best and weakest bowlers, and the rest of their batting */}
    <Tile span={12} title={<Titled team={d.opp} text={`${d.opp}: their best and weakest`} />} right="bowlers, then their lower order" note={b.best_worst?.note ? <p>{b.best_worst.note}</p> : undefined}>
      {!b.best_worst ? <Missing why={m.best_worst} /> : b.best_worst.none ? <div className="plain"><T>{b.best_worst.none}</T></div> : <>
        <div className="k3">Best bowlers: play them carefully</div>{b.best_worst.best_bowl ? <Grid t={b.best_worst.best_bowl} keep={keep} /> : <div className="plain">No regular bowlers yet.</div>}
        <div className="k3" style={{ marginTop: 12 }}>Weakest bowlers: go after them</div>{b.best_worst.weak_bowl ? <Grid t={b.best_worst.weak_bowl} keep={keep} /> : <div className="plain">None of their bowlers is below the usual here.</div>}
        {b.best_worst.rest && <><div className="k3" style={{ marginTop: 12 }}>Their lower order (the rest of their side, up to no. 8)</div><Grid t={b.best_worst.rest} keep={keep} /></>}
        <div className="note">{b.best_worst.note}</div></>}</Tile>

    {/* 8. your players who must prove themselves */}
    {me && <Tile span={12} title={<Titled team={me} text={`${me}: players who must prove themselves`} />} right="a poor last series or a lean run" note={b.prove?.note ? <p>{b.prove.note}</p> : undefined}>
      {!b.prove ? <Missing why={m.prove} /> : b.prove.none ? <div className="plain"><T>{b.prove.none}</T></div> : <>{b.prove.rows && <Grid t={b.prove.rows} keep={keep} />}
        <div className="note">{b.prove.note}</div></>}</Tile>}

    {/* 9. head to head, in short */}
    {me && <Tile span={b.series ? 6 : 12} title="🤝 Head to head">
      {!b.h2h_short ? <Missing why={m.h2h_short} /> : b.h2h_short.none ? <div className="plain"><T>{b.h2h_short.none}</T></div> : <>
        <div className="field" style={{ marginTop: 0 }}><span className="plain" style={{ flex: 1 }}><T>{b.h2h_short.line ?? ""}</T></span>
          {b.h2h_short.last5 && <Lamps seq={b.h2h_short.last5 as Outcome[]} />}</div></>}
      <button className="btn quiet sm" onClick={() => toTab("Head to head")}>Every meeting and who gets whom out →</button></Tile>}

    {/* 11. the series, beside the head to head (each stood alone on half a row) */}
    {b.series && <Tile span={6} title="🏆 The series">
      <div className="plain"><b><T>{b.series.line}</T></b></div>
      {b.series.momentum && <div className="plain" style={{ marginTop: 6 }}><T>{b.series.momentum}</T></div>}
      <div className="field">{b.series.games.map((id, i) => <Link key={id} className="lk" to={`/matches/${id}${keep}`}>Game {i + 1} →</Link>)}</div></Tile>}

    {/* how your plans have gone (your request of 18 December): which calls worked, which failed, what to change */}
    {me && b.plans_record && <PlansRecord r={b.plans_record} me={me} keep={keep} />}
    {/* last time v them (your request of 18 December) */}
    {me && b.last_time && <LastTimeTile t={b.last_time} me={me} opp={d.opp} keep={keep} />}
    {/* who has come in and who has gone since (round 9, your pick N11) */}
    {me && b.new_faces && <Tile span={12} title={<Titled team={d.opp} text={`New faces since you last met ${d.opp}`} />} right="how far to trust your old plan" note={NP.faces(b)}>
      <NewFaces f={b.new_faces} opp={d.opp} /></Tile>}
    {me && m.new_faces && <Tile span={12} title={<Titled team={d.opp} text={`New faces since you last met ${d.opp}`} />}><Missing why={m.new_faces} /></Tile>}
    {/* 10. ideas for the match */}
    <Tile span={12} title="💡 Ideas for the match" note={h.plan ? NP.plan(d) : undefined}>
      {h.plan && h.plan.length > 0 && <><div className="k3">The game plan</div><ul className="dots plan">{h.plan.map((x, i) => <li key={x}><Md s={x} /> <Luck m={h.plan_lucks?.[i]} /></li>)}</ul></>}
      {!b.ideas ? <Missing why={m.ideas} /> : b.ideas.none ? <div className="plain">{b.ideas.none}</div> : <div className="ideas">
        {(b.ideas.groups ?? []).map((g) => <div key={g.title}><div className="k3">{g.title}</div>
          <ul className="dots">{g.lines.map((l, i) => <li key={l}><T>{l}</T> <Luck m={g.lucks?.[i]} /></li>)}</ul></div>)}</div>}</Tile>

    {/* 12. a suggested XI */}
    {me && <SuggestedXI b={b} me={me} opp={d.opp} w={w} keep={keep} />}

    {/* 13. records within reach, last */}
    {h.reach && h.reach.length > 0 && <Tile span={12} title="🏁 Records within reach in this match" right="one good match away, either side" note={NP.reach(d)}>
      <ul className="dots">{h.reach.map((r) => <li key={r.text}><T>{r.text}</T></li>)}</ul></Tile>}
  </>;
}

/** The suggested XI in batting order, what each is worth to the side, your chance with it against the one with your last
 *  eleven, and a way into the XI lab with it (round 9, your pick N3). On the Match plan and beside your squad against them. */
export function SuggestedXI({ b, me, opp, w, keep }: { b: NonNullable<P["body"]>; me: string; opp: string; w: string; keep: string }) {
  const x = b.suggested, c = x?.chance?.[w];
  const lab = x?.table ? `/teams/planner?${new URLSearchParams({ tab: "XI lab", section: x.section ?? "", team: me, opp, at: w.toLowerCase(), xi: x.table.rows.map((r) => String(r[1])).join("|") })}${keep ? `&${keep.slice(1)}` : ""}` : "";
  return (
    <Tile span={12} title={<Titled team={me} text={`Suggested XI for ${me}`} />} right="batting order, openers, new ball" note={x?.note ? <p>{x.note}</p> : undefined}>
      {!x ? <Missing why={b.missing.suggested} /> : x.none ? <div className="plain"><T>{x.none}</T></div> : <>
        <div className="plain">Openers: <b><T>{(x.openers ?? []).join(" and ") || "–"}</T></b> · New ball: <b><T>{(x.new_ball ?? []).join(" and ") || "–"}</T></b></div>
        {c && <div className="plain" style={{ marginTop: 6 }}>Your chance {w === "Home" ? "at home" : w === "Away" ? "away" : "on a neutral ground"} with this eleven: <b>{rnd(c.win)}%</b>
          {Math.abs(c.moved) < 0.05 ? ", the same as with your last one" : <>, <b className={c.moved > 0 ? "up" : "down"}>{f1(Math.abs(c.moved))} points {c.moved > 0 ? "more" : "less"}</b> than with your last one</>}.</div>}
        {x.changes && <div className="plain" style={{ marginTop: 6 }}><T>{x.changes}</T></div>}
        {x.table && <Grid t={x.table as NGrid} keep={keep} />}
        <div className="field"><Link className="btn sm" to={lab}>Open it in the XI lab →</Link></div>
        <div className="note">{x.note}</div></>}</Tile>
  );
}

/** The last time you met them (your request of 18 December): every one of your players by their mark out of 10, with
 *  what they did, those not in your side now marked; and their best three. */
function LastTimeTile({ t, me, opp, keep }: { t: LastTime; me: string; opp: string; keep: string }) {
  const row = (r: { player: string; mark: number; did: string; games: number }, gone?: boolean) => (
    <tr key={r.player} className={gone ? "dimrow" : undefined}><td><PName p={r.player} px={19} />{gone && <div className="how">not in your side now</div>}</td>
      <td><span className="why">{r.did}</span>{r.games > 1 && <div className="how">{r.games} games</div>}</td>
      <td className="r"><span className="tn"><b>{r.mark.toFixed(1)}</b></span><small> / 10</small></td></tr>);
  const half = Math.ceil(t.yours.length / 2);
  return (
    <Tile span={12} title={<Titled team={opp} text={`🔁 Last time v ${opp}`} />} right={t.result}
      note={<><p>{t.label}: how each player did, for picking your side. Marks out of 10 are {t.how}: 5 is an ordinary series, 8 or more one of the best; one match can't make more than 8.5, two 9.3. Players who haven't played in your last 5 games here are marked “not in your side now”.</p></>}>
      <div className="plain"><b><T>{t.label}</T></b> · <T>{t.result}</T></div>
      {/* (your eleven in two halves, their best three beside them: one long list left half the box empty, 23 December) */}
      <div className="lastm">
        <div style={{ gridColumn: "span 2" }}><div className="plain" style={{ marginTop: 8 }}><b>{me}</b></div>
          <div className="lastm-h">{[t.yours.slice(0, half), t.yours.slice(half)].map((part, k) => <table className="c" key={k}><tbody>{part.map((r) => row(r, r.gone))}</tbody></table>)}</div></div>
        <div><div className="plain" style={{ marginTop: 8 }}><b>{opp}: their best 3</b></div>
          <table className="c"><tbody>{t.theirs.map((r) => row(r))}</tbody></table></div>
      </div>
      <div className="field">{t.games.map((id, i) => <Link key={id} className="lk" to={`/matches/${id}${keep}`}>Game {i + 1} →</Link>)}</div>
    </Tile>
  );
}

/** How your plans have gone (your request of 18 December): your last games here, each plan against what happened
 *  (open any for every call, sorted into worked and failed with how to do better), the record of each kind of call,
 *  and the things to change. */
function PlansRecord({ r, me, keep }: { r: NonNullable<PreviewPage["body"]>["plans_record"] & object; me: string; keep: string }) {
  const hits = r.games.reduce((a, g) => a + g.hits, 0), judged = r.games.reduce((a, g) => a + g.judged, 0);
  return (
    <Tile span={12} title={`📋 How your plans have gone · ${me}`} right={`${calls(hits, judged, "worked", "didn't work")} in the last ${ofThem(r.games.length, "game")}`}
      note={<p>{r.games.length === 1 ? "The match plan of your last game here" : <>Your last {plural(r.games.length, "game")} here, each match plan</>} as it stood before the game (worked out again from the games before it) against what happened: ✓ a call that worked, ✗ one that didn't. Open a game for every call, sorted into what worked and what didn't, with how to do better under each one that failed. The record by kind of call shows which parts of the plan to trust and which to rethink.</p>}>
      <div className="row2" style={{ gap: 26, flexWrap: "wrap", alignItems: "flex-start" }}>
        <div style={{ flex: "3 1 520px" }}><div className="glabel">Game by game</div>
          <table className="c why"><tbody>{r.games.map((g) => (
            <tr key={g.match_id}><td style={{ whiteSpace: "nowrap" }}><Link className="lk" to={`/matches/${g.match_id}${keep}#plan`}>v {g.opp} · {g.date}</Link><div className="how">{me} {g.result}</div></td>
              <td className="r"><span className="tn"><b>{g.hits}</b></span><small> of {g.judged}</small></td>
              <td><span className="how">{g.failed.length ? `✗ ${counted(g.failed)}` : "every call worked"}</span></td>
              <td className="r"><Link className="lk" to={`/matches/${g.match_id}${keep}#plan`}>every call →</Link></td></tr>))}</tbody></table></div>
        <div style={{ flex: "2 1 320px" }}><div className="glabel">By kind of call</div>
          <table className="c"><thead><tr><th>Call</th><th className="r">Worked</th><th className="r">Failed</th></tr></thead><tbody>{r.kinds.map((k) => (
            <tr key={k.what}><td>{k.failed > k.worked ? <b>{k.what}</b> : k.what}</td><td className="r"><span className="tn">{k.worked}</span></td>
              <td className="r"><span className="tn" style={k.failed > k.worked ? { color: "var(--loss-t)", fontWeight: 700 } : undefined}>{k.failed}</span></td></tr>))}</tbody></table></div>
      </div>
      {(r.weakest.length > 0 || r.tips.length > 0) && <div style={{ marginTop: 10 }}><div className="glabel">What to change</div>
        {r.weakest.map((x) => <div key={x.what} className="plain">⚠️ <b>{x.what}</b> failed {x.failed} of {x.of}: <T>{x.advice}</T></div>)}
        {r.tips.map((x) => <div key={`${x.what}|${x.when}`} className="plain" style={{ marginTop: 4 }}>💡 <b>{x.what}</b> <span className="how">({x.when})</span>: <T>{x.tip}</T></div>)}</div>}
    </Tile>
  );
}

/** "Score to make, Had to prove themselves, Had to prove themselves" as "Score to make · Had to prove themselves ×2" */
function counted(xs: string[]): string {
  const n = new Map<string, number>();
  for (const x of xs) n.set(x, (n.get(x) ?? 0) + 1);
  return [...n].map(([x, k]) => (k > 1 ? `${x} ×${k}` : x)).join(" · ");
}
