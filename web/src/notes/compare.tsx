// The ⓘ notes of the Compare players page.
import type { ReactNode } from "react";
import type { ComparePage } from "../api";

const here = (x: { best: string; best_label?: string }) => (x.best ? <p>{x.best_label ?? "Top"}: {x.best}.</p> : null);
const worth = (f: NonNullable<ComparePage["fight"]>) => (f.rows.some((r) => r.id === "runs_saved")
  ? "Runs saved: fewer than the usual bowler gives away from as many balls, every wicket more than usual counted in runs (over several days, for as many wickets)."
  : "Runs added: more than the usual batter in the same place in the order makes from as many balls, every time out fewer than usual counted in runs (over several days, for as many times out).") + " It's for each innings; the whole of them is the small number.";
export const fight = (f: NonNullable<ComparePage["fight"]>, who: string[]): ReactNode => <><p>{f.is_}</p>
  <p>Point at a round for what it measures. A round goes to the better number as it's printed; level rounds go to nobody. {who.length > 2 ? "With more than two players a round goes to the best of them all." : ""} Under a measure: the usual figure in the competition. {worth(f)}</p>{here(f)}</>;
export const rounds = (r: NonNullable<ComparePage["rounds"]>): ReactNode => <><p>{r.is_}</p><p>{r.n} innings each time, because everyone here has played at least twice that many (never more than 50). The years are when those innings were.</p>{here(r)}</>;
export const things = (w: NonNullable<ComparePage["things"]>): ReactNode => <><p>{w.is_}</p><p>Counted from every scorecard here. “Seasons with more” counts the seasons they all played; “innings to” is how many it took them to get to the highest mark they've all reached.</p>{here(w)}</>;
