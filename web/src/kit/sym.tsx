// A symbol of Set 3 (the owner's pick of 30 December: 2D drawings with one clean ink line) as a picture of any size: the font of web/src/fonts/symbols.woff2 (made by tools/symbols/make.sh)
// drawn in a square. In words and headings the symbols need nothing: every 🏆 or ⚠️ is drawn with the same font (see fonts.css).
import type { CSSProperties } from "react";

/** The ones no emoji stands for. */
export const SYM = { cup: "\ue001", caught: "\ue002", bowled: "\ue003", lbw: "\ue004", "run out": "\ue005", stumped: "\ue006", crown: "\ue007", ball: "\ue008" } as const;
export type SymName = keyof typeof SYM;

export function Sym({ s, px, className, style, title }: { s: SymName | (string & {}); px?: number; className?: string; style?: CSSProperties; title?: string }) {
  // (a symbol is 1.13 of the letters' size, its middle 0.35 of it above their line: tools/symbols/font.py)
  return <svg className={`sym${className ? ` ${className}` : ""}`} viewBox="0 0 100 100" style={{ ...(px ? { width: px, height: px } : {}), ...style }} {...(title ? { role: "img", "aria-label": title } : { "aria-hidden": true })}>
    <text x="50" y="81" textAnchor="middle" style={{ font: "400 88.5px Inter" }}>{SYM[s as SymName] ?? s}</text></svg>;
}
