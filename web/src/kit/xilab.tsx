// The XI lab (round 9, N3): Teams → Planner. Your eleven with what each player is worth, your chance and how every change
// moves it, the best swap for each place, your squad, and anybody else in the career found by typing.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState, type CSSProperties } from "react";
import { get, type LabPlayer, type LabT } from "../api";
import { f1, plural, rnd, sgn } from "../format";
import { useTheme } from "../theme";
import { T } from "../shell/names";
import { Explain, Logo, Missing, Num, Pick, PName, three, Tile } from "./base";
import { inkOn, under } from "./measure";
import { InOut } from "./round9";

const pts = (v: number) => sgn(v, 1);
/** What a player is worth in runs a match, in their own terms: a batter adds runs, a bowler saves them ("costs" below a usual player). */
const said = (v: number, by: "bat" | "bowl") => (Math.abs(v) < 0.05 ? ["as usual", ""] : [v < 0 ? "costs" : by === "bat" ? "adds" : "saves", f1(Math.abs(v))]);

/** Those words beside a bar, in the player's own terms: a batter's batting, a bowler's bowling (the owner's rule), an all-rounder's both. */
function Value({ job, bat, bowl, small }: { job: LabPlayer["job"]; bat: number; bowl: number; small?: string }) {
  const first = job === "bowl" ? "bowl" : "bat", [a, b] = said(first === "bat" ? bat : bowl, first), [c, d] = said(bowl, "bowl");
  return <span className="xl-v"><span className={`xl-n ${first}`}>{a}{b && <b className="nm">{b}</b>}</span>
    {job === "both" && <small>{c}{d ? ` ${d}` : ""} with the ball</small>}{small && <small>{small}</small>}</span>;
}

/** What a player is worth, either side of a usual one: batting in gold, bowling in blue, each only for who is in the side for it. */
function Worth({ job, most, ...all }: { job: LabPlayer["job"]; bat: number; bowl: number; most: number }) {
  const bat = job === "bowl" ? 0 : all.bat, bowl = job === "bat" ? 0 : all.bowl;
  const part = (v: number, k: "bat" | "bowl", from: number) => (Math.abs(v) < 0.05 ? null
    : <i key={k} className={k} style={{ width: `${(Math.abs(v) / most) * 50}%`, [v < 0 ? "right" : "left"]: `${50 + (from / most) * 50}%` }} />);
  const same = bat * bowl > 0;
  return <span className="xl-w" title={`${[job !== "bowl" && `Batting ${said(bat, "bat").join(" ").trim()}`, job !== "bat" && `bowling ${said(bowl, "bowl").join(" ").trim()}`].filter(Boolean).join(", ").replace(/^b/, "B")}: runs a match against a usual player in the same place`}><u />{part(bat, "bat", 0)}{part(bowl, "bowl", same ? Math.abs(bat) : 0)}</span>;
}

/** One player who could come in: their side, what to expect here, and the button. */
function Row({ p, onIn, points, label }: { p: LabPlayer; onIn: () => void; points?: number | null; label: string }) {
  return (
    <div className="xl-p"><Logo team={p.side} size={34} fallback /><span className="xl-pn"><PName p={p.player} px={18} />
      <small>{p.expect}</small><small className={p.new ? "guess" : ""}>{p.rests}{p.playing === false ? " · hasn't played for a year" : ""}</small></span>
      {points != null && <span className="xl-up"><b className={points >= 0 ? "up" : "down"}>{pts(points)}</b><small>points</small></span>}
      <button className="btn sm" onClick={onIn}>{label}</button></div>
  );
}

export function XiLab({ lab, team, section, asked, set, busy }: { lab: LabT; team: string; section: string;
  /** the eleven in the address (names joined by "|"), "" while it's the one the lab started from */
  asked: string; set: (c: Record<string, string>) => void; /** the next answer is still on its way */ busy?: boolean }) {
  const t = useTheme();
  const [out, setOut] = useState(""), [text, setText] = useState(""), [ask, setAsk] = useState("");
  const [tab, setTab] = useState<"swaps" | "squad" | "anyone">("swaps");
  useEffect(() => { const w = window.setTimeout(() => setAsk(text.trim()), 250); return () => window.clearTimeout(w); }, [text]);
  // the eleven as picked: the address's, so a second change made before the first one's answer is in isn't lost
  const xi = asked ? asked.split("|") : lab.xi;
  useEffect(() => { if (out && lab.xi && !lab.xi.includes(out)) setOut(""); }, [lab.xi, out]);
  const found = useQuery({ queryKey: ["lab-find", section, team, ask], enabled: ask.length > 1, retry: false, placeholderData: (was) => was,
    queryFn: () => get<{ players: LabPlayer[] }>(`/api/lab/find?section=${encodeURIComponent(section)}&team=${encodeURIComponent(team)}&text=${encodeURIComponent(ask)}`) });
  if (lab.none) return <Tile span={12} title="The XI lab">{lab.opps && <div className="drops"><Pick label="Against" value={lab.opp ?? ""} options={lab.opps} set={(v) => set({ opp: v })} /></div>}<Missing why={lab.none} /></Tile>;
  const two: CSSProperties = { ["--bat" as string]: under(t.led), ["--bat-ink" as string]: inkOn(under(t.led)), ["--bowl" as string]: under(t.blue), ["--bowl-ink" as string]: inkOn(under(t.blue)) };
  const put = (next: string[]) => set({ xi: next.join("|") });
  // somebody new comes in for the player picked, for the one named, or into an empty place
  const bring = (p: string, inFor?: string) => {
    const who = inFor ?? out;
    if (xi.includes(p)) return;
    if (who && xi.includes(who)) put(xi.map((x) => (x === who ? p : x)));
    else if (xi.length < 11) put([...xi, p]);
    setOut("");
  };
  const full = xi.length >= 11, can = Boolean(out) || !full;
  const label = out ? `For ${out.split(" ").slice(1).join(" ") || out}` : full ? "Pick who goes" : "Bring in";
  const most = Math.max(1, ...lab.rows.map((r) => Math.max(Math.abs(r.bat) + Math.abs(r.bowl), Math.abs(r.worth))));
  const list = (rows: LabPlayer[]) => rows.map((p) => <Row key={p.player} p={p} label={label} onIn={() => { if (can) bring(p.player); }} points={null} />);
  const theirs = Math.max(1, ...lab.their.map((r) => Math.max(Math.abs(r.worth), Math.abs(r.bat), Math.abs(r.bowl)))), guesses = lab.rows.filter((r) => r.new).length;
  return (<>
    <Tile span={12} className="pickbar"><div className="drops">
      <Pick label="Against" value={lab.opp ?? ""} options={lab.opps ?? []} set={(v) => set({ opp: v })} />
      <Pick label="Where" value={lab.venue ?? ""} options={lab.venues ?? []} set={(v) => set({ at: v })} />
      <Pick label="Start from" value={lab.start ?? "last"} options={lab.starts ?? []} set={(v) => { setOut(""); set({ start: v === "last" ? "" : v, xi: "" }); }} />
    </div></Tile>

    <Tile span={12} title={`Your chance against ${lab.opp}`} right={busy ? "working out the new one…" : lab.same ? "with your last eleven" : "with this eleven"}
      note={<p>The site's own chance (the same as Opponent preview's predicted result), with this eleven in the place of your last one: the ratings, form, meetings and ground first, then the two elevens, each against
        the ones that earned its side's rating. {lab.note}</p>}>
      <div className="kpis">
        <div><span>{lab.team} win</span><Num v={`${rnd(lab.chance.win)}%`} px={60} style={{ color: "var(--led)" }} /></div>
        {lab.chance.draw != null && <div><span>Draw</span><Num v={`${rnd(lab.chance.draw)}%`} px={38} style={{ color: "var(--dim)" }} /></div>}
        <div><span>{lab.opp} win</span><Num v={`${rnd(lab.chance.lose)}%`} px={38} style={{ color: "var(--blue-t)" }} /></div>
        {!lab.same && <div><span>Against your last eleven</span><Num v={`${pts(lab.moved)}`} px={38} style={{ color: lab.moved >= 0 ? t.win_t : t.loss_t }} /></div>}</div>
      <div className="ct-b xl-c" data-chart title={`${lab.team} ${rnd(lab.chance.win)}%${lab.chance.draw != null ? `, draw ${rnd(lab.chance.draw)}%` : ""}, ${lab.opp} ${rnd(lab.chance.lose)}%`}>
        <i style={{ width: `${lab.chance.win}%`, background: t.led }} />{lab.chance.draw != null && <i style={{ width: `${lab.chance.draw}%`, background: t.grey }} />}<i style={{ width: `${lab.chance.lose}%`, background: t.blue }} /></div>
      {lab.warn.map((w) => <div className="plain" key={w} style={{ marginTop: 8 }}>⚠ {w}</div>)}
      <details className="more"><summary>How the chance is made</summary>{lab.steps.map((s, i) => <div className="plain" key={s.name} style={{ margin: "4px 0" }}><b>{s.name}</b> {i ? `${pts(s.points)} points` : `${rnd(s.points)}%`}: {s.why}</div>)}
        {lab.chance.draw != null && <div className="plain" style={{ margin: "4px 0" }}><b>The draw</b> {rnd(lab.chance.draw)}%: how often a match here is drawn; the steps above share out the rest.</div>}</details>
    </Tile>

    <Tile span={7} title="Your eleven" right={`${xi.length} of 11`} note={<><p>In the order they'd bat. The bar is what each is worth to the side in runs a match, against a usual player in the same place: a batter by the runs they add (gold), a bowler by the runs
      they save (blue), an all-rounder by both, to the right when it's better than usual, to the left when it costs you. Under it: your points of chance without them, a usual player in their place (everything they do for the side counts in that).</p><p>Click a player to choose who goes out, then anybody on the right to bring them in.</p></>}>
      <div className="xl" style={two} data-chart>{lab.rows.map((r) => (
        <div className={`xl-r${out === r.player ? " on" : ""}`} key={r.player}>
          <button className="xl-o" onClick={() => setOut(out === r.player ? "" : r.player)} title={`Take ${r.player} out: then pick who comes in`} aria-pressed={out === r.player}>{r.slot}</button>
          <span className="xl-pn"><PName p={r.player} px={21} />{r.new && <span className="tagx guess">a fair guess</span>}<small>{r.expect}</small></span>
          <Worth job={r.job} bat={r.bat} bowl={r.bowl} most={most} />
          <Value job={r.job} bat={r.bat} bowl={r.bowl} small={Math.abs(r.without) < 0.05 ? "no change without them" : `${pts(-r.without)} points of chance without them`} />
          <button className="xl-x" onClick={() => put(xi.filter((x) => x !== r.player))} title={`Leave ${r.player} out`} aria-label={`Leave ${r.player} out`}>✕</button></div>))}
        {Array.from({ length: Math.max(0, 11 - lab.rows.length) }, (_, i) => <div className="xl-r none" key={i}><span className="xl-o">+</span><span className="xl-pn"><small>an empty place: bring somebody in from the right</small></span></div>)}</div>
      <div className="legend" style={two}><span><i style={{ background: "var(--bat)" }} />runs added with the bat</span><span><i style={{ background: "var(--bowl)" }} />runs saved with the ball</span><span>a match, against a usual player there; the points of chance count a bowler's batting too</span></div>
      <Explain {...three(lab)} />
    </Tile>

    <Tile span={5} title="Who could come in" right={out ? `for ${out}` : undefined} note={<p>The best swaps, the most to gain first: who makes the eleven strongest in each place (a keeper and enough bowlers kept). Somebody who'd help in several places is offered where they'd help most. Your squad: everybody else who has played for the side here lately. Anyone:
      type a part of any name in the career; somebody new to this cricket gets a fair guess from what they've done elsewhere, and it says so.</p>}>
      <div className="itabs" style={{ margin: "0 0 10px" }}>{([["swaps", "Best swaps"], ["squad", "Your squad"], ["anyone", "Anyone"]] as const).map(([k, l]) => <button key={k} className={tab === k ? "on" : ""} onClick={() => setTab(k)}>{l}</button>)}</div>
      {tab === "swaps" && (full ? lab.swaps.length ? lab.swaps.map((s) => (
        <div className="xl-s" key={s.out}><div className="xl-g"><InOut way="out"><T>{s.out}</T></InOut><i aria-hidden="true">→</i><InOut way="in"><T>{s.player}</T></InOut></div><Row p={s} label="Swap" points={s.points} onIn={() => bring(s.player, s.out)} /></div>))
        : <div className="plain">No swap makes this eleven stronger: it's the best your squad and the players who can come in give.</div>
        : <><div className="note">Who would help most in the empty {xi.length === 10 ? "place" : "places"}:</div>{lab.add.map((p) => <Row key={p.player} p={p} label="Bring in" points={p.points} onIn={() => bring(p.player)} />)}</>)}
      {tab === "squad" && (lab.bench.length ? list(lab.bench) : <div className="plain">Everybody in the squad is in the eleven.</div>)}
      {tab === "anyone" && <><input className="typed" style={{ width: "100%", marginBottom: 10 }} value={text} placeholder="Type a name" aria-label="Find a player" onChange={(e) => setText(e.target.value)} />
        {ask.length < 2 ? <div className="note">Two letters or more: any player in your career, domestic ones too.</div>
          : found.data?.players.length ? list(found.data.players.filter((p) => !xi.includes(p.player))) : found.isFetching ? <div className="note">Looking…</div> : <div className="plain">Nobody in this career has "{ask}" in their name.</div>}</>}
      {tab !== "swaps" && full && !out && <div className="note">Click a number on the left to choose who goes out first.</div>}
      {tab !== "anyone" && lab.quiet && <div className="note"><T>{lab.quiet}</T></div>}
    </Tile>

    {/* (under the swaps, beside the eleven: together they're about as tall as it is) */}
    <Tile span={5} title="How well this has done so far"><div className="plain"><T>{lab.tested}</T></div><div className="note">{lab.note}{guesses ? ` ${plural(guesses, "player")} in this eleven ${guesses === 1 ? "is" : "are"} on a fair guess.` : ""}</div></Tile>

    <Tile span={12} title={`${lab.opp}: their last eleven`} right="what each is worth to them, in runs a match" note={<p>The eleven {lab.opp} played last here, each player as yours are: the runs a match they add with the bat or save with the ball, against a usual player in the same place.</p>}>
      <div className="xl-t" style={{ ...two, gridTemplateRows: `repeat(${Math.ceil(lab.their.length / 2)}, auto)` }}>{lab.their.map((r) => <div key={r.player}><i>{r.slot}</i><span className="xl-pn"><PName p={r.player} px={18} /><small>{r.expect}</small></span><Worth job={r.job} bat={r.bat} bowl={r.bowl} most={theirs} /><Value job={r.job} bat={r.bat} bowl={r.bowl} /></div>)}</div></Tile>
  </>);
}
