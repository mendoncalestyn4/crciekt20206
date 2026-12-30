// A date picker that opens on the month you picked (Fixtures → Add matches, your answers of 12 December): it opens
// on `open` (or on the date already picked), only the days from `min` to `max` can be picked, and the arrows go no
// further than those months. Our own little calendar, so it opens on the game's year (the browser's own date box opens
// on today's real date, years before the game's).
import { useEffect, useRef, useState } from "react";
import { keepIn } from "../zoom";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const SHORT = MONTHS.map((m) => m.slice(0, 3));

const pad = (n: number) => String(n).padStart(2, "0");
/** months counted from year 0 (so the next month is +1) */
const monthOf = (iso: string) => Number(iso.slice(0, 4)) * 12 + Number(iso.slice(5, 7)) - 1;
const daysIn = (k: number) => new Date(Math.floor(k / 12), (k % 12) + 1, 0).getDate();
const isoOf = (k: number, d: number) => `${Math.floor(k / 12)}-${pad((k % 12) + 1)}-${pad(d)}`;

/** The first day of a month ("2031-02") */
export const firstOf = (month: string) => `${month}-01`;
/** The last day of the month after the one a day is in */
export function endOfNextMonth(iso: string) {
  const k = monthOf(iso) + 1;
  return isoOf(k, daysIn(k));
}
/** The day after */
export function dayAfter(iso: string) {
  const k = monthOf(iso), d = Number(iso.slice(8, 10));
  return d < daysIn(k) ? isoOf(k, d + 1) : isoOf(k + 1, 1);
}
/** The first day of a month written "Jan 2030" (an empty one, or one that can't be read: "") */
export function fromWords(month: string) {
  const m = /^\s*([A-Za-z]{3})[a-z]*\s+(\d{4})\s*$/.exec(month), k = m ? SHORT.findIndex((s) => s.toLowerCase() === m[1]!.toLowerCase()) : -1;
  return k < 0 ? "" : `${m![2]}-${pad(k + 1)}-01`;
}
/** "12 Feb 2031" */
export function said(iso: string) {
  return `${Number(iso.slice(8, 10))} ${SHORT[Number(iso.slice(5, 7)) - 1]} ${iso.slice(0, 4)}`;
}

/** `must`: a day is always picked (no "Clear"). Where the days reach over more than a year, « and » go a year at a time. */
export function DatePick({ value, min, max, open, label, onChange, must = false, id }: {
  value: string; min: string; max: string; open: string; label: string; onChange: (v: string) => void; must?: boolean; id?: string;
}) {
  const [shown, setShown] = useState(false);
  // a date already picked outside the months allowed (an older schedule) is still shown, and its month allowed
  const lo = Math.min(monthOf(min), value ? monthOf(value) : Infinity);
  const hi = Math.max(monthOf(max), value ? monthOf(value) : -Infinity);
  const [at, setAt] = useState(monthOf(value || open));
  const years = hi - lo > 12, step = (k: number) => setAt(Math.min(hi, Math.max(lo, at + k)));
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!shown) return;
    setAt(Math.min(hi, Math.max(lo, monthOf(value || open))));
    const away = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setShown(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setShown(false); };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", key); };
  }, [shown]);   // eslint-disable-line react-hooks/exhaustive-deps
  const first = (new Date(Math.floor(at / 12), at % 12, 1).getDay() + 6) % 7;
  return (
    <div className="dp" ref={box}>
      <button type="button" id={id} className={`dp-btn${value ? "" : " unset"}`} aria-label={value ? `${label}: ${said(value)}` : label} aria-expanded={shown}
        onClick={() => setShown(!shown)}>{value ? said(value) : "Pick a date"} <span aria-hidden>📅</span></button>
      {shown && <div className="dp-pop" ref={keepIn} role="dialog" aria-label={label}>
        <div className="dp-h">
          <span>{years && <button type="button" className="btn quiet sm" aria-label="Year before" disabled={at <= lo} onClick={() => step(-12)}>«</button>}
            <button type="button" className="btn quiet sm" aria-label="Month before" disabled={at <= lo} onClick={() => step(-1)}>‹</button></span>
          <b>{(years ? SHORT : MONTHS)[at % 12]} {Math.floor(at / 12)}</b>
          <span><button type="button" className="btn quiet sm" aria-label="Month after" disabled={at >= hi} onClick={() => step(1)}>›</button>
            {years && <button type="button" className="btn quiet sm" aria-label="Year after" disabled={at >= hi} onClick={() => step(12)}>»</button>}</span>
        </div>
        <div className="dp-g">{DAYS.map((d) => <span key={d} className="dn">{d.slice(0, 2)}</span>)}
          {Array.from({ length: first }, (_, k) => <span key={`e${k}`} />)}
          {Array.from({ length: daysIn(at) }, (_, k) => {
            const day = isoOf(at, k + 1), ok = (day >= min && day <= max) || day === value;
            return <button type="button" key={day} className={`dp-d${day === value ? " on" : ""}`} disabled={!ok}
              aria-label={said(day)} onClick={() => { onChange(day); setShown(false); }}>{k + 1}</button>;
          })}</div>
        {value && !must && <div className="dp-f"><button type="button" className="btn quiet sm" onClick={() => { onChange(""); setShown(false); }}>Clear (don't know)</button></div>}
      </div>}
    </div>
  );
}
