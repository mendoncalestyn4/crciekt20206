// Two charts for Insights, the owner's picks of 22 December (NEW_SITE_PLAN.md section 30): a side's season month by month
// (7D) and how far each player is from the next landmark (13D).
import type { Landmark, Result } from "../api";
import { ab, dayY, fmtOf, plural } from "../format";
import { useTheme } from "../theme";
import { Logo, MatchLink, PName } from "./base";
import { inkOn, under } from "./measure";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const FIRST: Record<Result["outcome"], string> = { W: "", L: "", D: "Drew\u00a0", T: "Tied\u00a0", NR: "No result " };

/** Every month as a pile of matches: wins (and draws, ties and no results, in grey) on top of the line, defeats under it,
 *  the first of the month nearest the line; each block opens its match. */
export function MonthPiles({ months }: { months: { month: string; matches: Result[]; said: string }[] }) {
  const t = useTheme(), win = under(t.win), loss = under(t.loss), even = under(t.grey);
  const one = new Set(months.flatMap((m) => m.matches.map((r) => r.section))).size === 1;
  const block = (r: Result) => (
    <MatchLink key={r.id} id={r.id} className={`mp-b ${r.outcome}`} title={`${dayY(r.date)} v ${r.opp}: ${r.result} (open the match)`}>{FIRST[r.outcome]}<span>v {ab(r.opp)}{one ? "" : ` · ${fmtOf(r.section)}`}</span></MatchLink>);
  return (
    <div className="mp" data-chart style={{ gridTemplateColumns: `repeat(${months.length}, minmax(0, ${months.length < 6 ? "230px" : "1fr"}))`,
      ["--w" as string]: win, ["--wi" as string]: inkOn(win), ["--l" as string]: loss, ["--li" as string]: inkOn(loss), ["--e" as string]: even, ["--ei" as string]: inkOn(even) }}>
      {months.map((m) => (
        <div className="mp-c" key={m.month}>
          <div className="up">{m.matches.filter((r) => r.outcome !== "L").reverse().map(block)}</div>
          <div className="mo">{MONTHS[Number(m.month.slice(5)) - 1]}</div>
          <div className="dn">{m.matches.filter((r) => r.outcome === "L").map(block)}</div>
          <div className="sa">{m.said.split(", ").map((x) => x.replace(/ /g, "\u00a0")).join(", ")}</div>
        </div>))}
    </div>
  );
}

/** How far each player is along the road from the last landmark to the next, what they still need, about how many innings that
 *  should take, and (for a side with a schedule) the match it should come in. */
export function LandmarkRoads({ rows, what }: { rows: Landmark[]; what: "runs" | "wickets" }) {
  const n = (v: number) => v.toLocaleString("en-GB"), unit = (k: number) => (k === 1 ? what.slice(0, -1) : what);
  return (
    <div className="lm" data-chart>
      {rows.map((r) => { const done = ((r.total - r.start) / (r.landmark - r.start)) * 100; return (
        <div className={`lm-r${r.closest ? " near" : ""}`} key={r.player} title={`${r.player}: ${n(r.total)} ${unit(r.total)} in ${plural(r.innings, "innings", "innings")}; ${n(r.need)} more for ${n(r.landmark)}${r.when ? `, ${r.when}` : ""}`}>
          <Logo team={r.team} size={42} exact fallback /><span className="who"><PName p={r.player} px={29} /><small>{n(r.total)} {unit(r.total)}{r.closest ? " · the closest" : ""}</small></span>
          <span className="from">{n(r.start)}</span>
          <span className="way"><span className="road"><i style={{ width: `${done}%` }} /><b style={{ left: `${done}%` }} /></span>{r.when && <small>{r.when}</small>}</span>
          <svg className="flag" viewBox="0 0 34 44" aria-hidden><path d="M 3 1 V 43 M 3 2 H 32 L 25 10.5 L 32 19 H 3 Z" /></svg>
          <span className="to"><b>{n(r.landmark)}</b><small>{n(r.need)} more, {r.inns === 1 ? "the next innings" : `about ${r.inns} inns`}</small></span>
        </div>); })}
    </div>
  );
}
