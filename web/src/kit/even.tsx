// Names that stand in a column with something beside them (a logo before, another side after): each takes the room of the widest
// one of its column, so the logos stand in one straight line and every name starts at the same place, with the whole block
// centred under its heading (the owner, 23 December: "the logos and the country name aren't aligned").
import type { CSSProperties, ReactNode } from "react";

let ruler: CanvasRenderingContext2D | null = null;

/** The widest of these texts as they're drawn (`font`: the family; the size makes no difference to which one is widest). */
export function widest(texts: string[], font = "Inter"): string {
  ruler ??= document.createElement("canvas").getContext("2d");
  if (!ruler) return texts.reduce((a, b) => (b.length > a.length ? b : a), "");
  ruler.font = `500 20px "${font}"`;
  let best = "", most = -1;
  for (const x of new Set(texts)) { const w = ruler.measureText(x).width; if (w > most) { most = w; best = x; } }
  return best;
}

/** `w`: the widest text of the column (`widest`), in the same type as what's inside. (All that's inside is one piece: names and the words between
 *  them stood on a line each, "G Clarke / & / N Charles / (West Indies)", found on 23 December in the best stands.) */
export function Even({ w, className = "", style, children }: { w: string; className?: string; style?: CSSProperties; children: ReactNode }) {
  return <span className={`evn ${className}`.trim()} style={style} data-w={w}><span>{children}</span></span>;
}
