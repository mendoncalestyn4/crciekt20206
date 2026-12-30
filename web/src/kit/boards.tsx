// The ground's scoreboards, for the picked charts that are one (the owner's picks of 23 December: 21E, 25E, 28E, 28G, 39E,
// 49F, 50D, 53F): dark whatever the page, the figures on flip tiles, and a pill that says better or worse in words.
import type { CSSProperties, ReactNode } from "react";
import { fx } from "../format";
import { useTheme } from "../theme";
import { inkOn, under } from "./measure";

/** A figure on flip tiles: every digit on its own, "1,425" or "54.5" or "38/2" read as printed. */
export function Flip({ v, px, label }: { v: string | number; px: number; label?: string }) {
  return <span className="flip" style={{ fontSize: px }} role="img" aria-label={label ?? String(v)}>{[...String(v)].map((c, i) => (/\d/.test(c) ? <i key={i}>{c}</i> : <b key={i}>{c}</b>))}</span>;
}

/** One board: a title over a panel, what's under it, and its two legs when it stands on its own. */
export function Board({ title, sub, children, foot, legs = true, className, style }: { title?: ReactNode; sub?: ReactNode; children: ReactNode; foot?: ReactNode; legs?: boolean; className?: string; style?: CSSProperties }) {
  return (
    <div className={`bd${legs ? " legs" : ""}${className ? ` ${className}` : ""}`} style={style}>
      <div className="bd-in">{title != null && <div className="bd-t">{title}</div>}{sub != null && <div className="bd-s">{sub}</div>}{children}</div>
      {legs && <div className="bd-l" aria-hidden><i /><i /></div>}
      {foot != null && <div className="bd-f">{foot}</div>}
    </div>
  );
}

/** "▲ 9 better", "▼ 4 worse", "as usual": a gap in words and an arrow, never in colour alone. `unit` goes after the number; `n`: how many innings (or goes) it rests on, "too early" under five,
 *  as everywhere else ("▲ 87 better" from two innings, over a line saying it's too early to say, until 30 December). */
export function Gap({ v, dec = 0, words = ["better", "worse"], none = "as usual", unit = "", least, n }: { v: number | null; dec?: number; words?: [string, string]; none?: string; unit?: string; least?: number; n?: number }) {
  const t = useTheme();
  if (v == null) return null;
  if (n != null && n < 5) return <span className="gap" style={{ background: under(t.grey), color: inkOn(under(t.grey)) }}>too early</span>;
  const said = fx(Math.abs(v), dec), flat = Number(said) === 0 || (least != null && Math.abs(v) < least);
  const c = under(flat ? t.grey : v > 0 ? t.win : t.loss);
  return <span className="gap" style={{ background: c, color: inkOn(c) }}>{flat ? (Number(said) !== 0 && Math.abs(v) >= Math.max(1, 0.25 * (least ?? 0)) ? "could be luck" : none) : `${v > 0 ? "▲" : "▼"} ${said}${unit} ${words[v > 0 ? 0 : 1]}`}</span>;
}

/** The colours every picked chart shares: good, bad, and the two sides, each with the words that read on it (`-ink`), and as words themselves (`-t`: deep on a light
 *  page, bright on a dark one). */
export function useInks(): CSSProperties {
  const t = useTheme(), good = under(t.win), bad = under(t.loss), a = under(t.led), b = under(t.blue), mid = under(t.warm);
  return { ["--good" as string]: good, ["--good-ink" as string]: inkOn(good), ["--bad" as string]: bad, ["--bad-ink" as string]: inkOn(bad), ["--one" as string]: a, ["--one-ink" as string]: inkOn(a),
    ["--two" as string]: b, ["--two-ink" as string]: inkOn(b), ["--mid" as string]: mid, ["--mid-ink" as string]: inkOn(mid),
    ["--good-t" as string]: t.win_t, ["--bad-t" as string]: t.loss_t, ["--one-t" as string]: t.led, ["--two-t" as string]: t.blue_t, ["--mid-t" as string]: t.warm_t };
}
