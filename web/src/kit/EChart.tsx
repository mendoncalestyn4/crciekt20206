// One chart: Apache ECharts drawn as SVG, resized with its tile, with the approved fit rules for the bigger words
// (the mock-up's chart wrapper): axis labels kept inside the chart, room on the right for line-end labels and on top
// for a legend, every label of a short category axis shown, two-line pie labels that don't overlap, and the number
// in a donut's hole shrunk with the hole.
import { BarChart, LineChart, PieChart, ScatterChart } from "echarts/charts";
import { GraphicComponent, GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, MarkPointComponent, TitleComponent, TooltipComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { LabelLayout } from "echarts/features";
import { SVGRenderer } from "echarts/renderers";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { useNames } from "../shell/names";
import { useShell } from "../shell/Shell";
import { ts } from "./look";
import { drawnWidth } from "./measure";
import { cssRect } from "../zoom";

echarts.use([BarChart, LineChart, PieChart, ScatterChart, GridComponent, TooltipComponent, LegendComponent, TitleComponent,
  MarkAreaComponent, MarkLineComponent, MarkPointComponent, GraphicComponent, LabelLayout, SVGRenderer]);
echarts.setPlatformAPI({ measureText: (words: string, font?: string) => ({ width: drawnWidth(words, font || "12px sans-serif") }) });      // (the words of a chart, measured as they're drawn)

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export type Option = Record<string, any>;

// how many charts are still drawing (the browser tests wait for none)
declare global { interface Window { chartsDrawing?: number } }
const drawing = (d: number) => { window.chartsDrawing = Math.max(0, (window.chartsDrawing ?? 0) + d); };

const wide = (v: unknown) => (typeof v === "string" ? v.replace(/ /g, " ") : v);   // a wider gap in a name

/** What a chart says under the mouse is written as a page (bold, line breaks, a colour), with names from the scorecards in it: a name is only ever words. Every tag
 *  but the few the charts use themselves is shown as it's written, never run (25 December: a player printed as "<img …>" would have been). */
const OURS = /<(?!\/?(?:b|br|small|div|i|span)(?:\s+style="[^"<>]*")?\s*\/?>)/g;
export const asWords = (html: unknown) => (typeof html === "string" ? html.replace(OURS, "&lt;") : html);
function onlyWords(opt: Option): Option {
  const wrap = (tt: Option | undefined) => (tt && typeof tt.formatter === "function" ? { ...tt, formatter: (...a: unknown[]) => asWords(tt.formatter(...a)) } : tt);
  const one = (x: Option) => (x?.tooltip ? { ...x, tooltip: wrap(x.tooltip) } : x);
  return { ...opt, ...(opt.tooltip ? { tooltip: Array.isArray(opt.tooltip) ? opt.tooltip.map(wrap) : wrap(opt.tooltip) } : {}),
    ...(opt.series ? { series: Array.isArray(opt.series) ? opt.series.map(one) : one(opt.series) } : {}) };
}

/** The approved fit rules for one chart, `width` x `height` pixels (width 0 before it's measured). `asDrawn`: a chart
 *  that places its own words and rings to fit (kit/matchcharts.tsx): left as it is. */
export function adapt(input: Option, width = 0, height = 0): Option {
  const { asDrawn, ...drawnAs } = input, given = onlyWords(drawnAs);
  if (asDrawn) return { animationDuration: 600, ...given };
  const opt: Option = { ...given };
  const series = ([] as Option[]).concat(opt.series ?? []).filter(Boolean);
  const g = opt.grid;
  if (g && !Array.isArray(g) && !g.containLabel)
    opt.grid = { ...g, containLabel: true, right: ts(g.right ?? 10),
      top: opt.legend || series.some((s) => s.endLabel) ? ts(g.top ?? 30) + 8 : g.top };
  let slot = 0;   // the room each category has across a horizontal chart, once its width is known
  for (const key of ["xAxis", "yAxis"]) {
    if (!opt[key]) continue;
    const axes = ([] as Option[]).concat(opt[key]).map((a) => {
      const ax = { ...a };
      // every axis's words at least the floor (12 pixels on screen), however many labels it has
      if (ax.axisLabel?.show !== false) ax.axisLabel = { ...(ax.axisLabel ?? {}), fontSize: Math.max(ax.axisLabel?.fontSize ?? 12, ts(0)) };
      // (below nought: a minus, not a hyphen, on every axis of numbers that doesn't write its own; an axis that doesn't say what it is, and has no names, is one of numbers)
      if ((ax.type ?? (ax.data ? "category" : "value")) === "value" && ax.axisLabel && !ax.axisLabel.formatter) ax.axisLabel = { ...ax.axisLabel, formatter: (v: number) => (v < 0 ? "−" : "") + Math.abs(v).toLocaleString("en-GB") };
      // a date axis prints each new month or year in bold through its own style ("primary"), which ignored the size: the same
      // size and typeface as the other labels
      if (ax.type === "time" && ax.axisLabel) ax.axisLabel = { ...ax.axisLabel, rich: { ...(ax.axisLabel.rich ?? {}),
        primary: { fontWeight: "bold", fontSize: ax.axisLabel.fontSize, fontFamily: ax.axisLabel.fontFamily, color: ax.axisLabel.color } } };
      if (ax.axisLabel && ax.axisLabel.fontFamily === "Bebas Neue" && !ax.axisLabel.formatter) ax.axisLabel = { ...ax.axisLabel, formatter: wide };
      const n = (ax.data ?? []).length;
      if (key === "xAxis" && ax.type === "category" && ax.show !== false && width && n) slot = (width * 0.86) / n;   // each bar's room
      if (ax.type === "category" && ax.show !== false && n <= 12 && ax.axisLabel) {
        // (never under the words' floor, 12 pixels on screen: where they still can't fit, ECharts shows every other one)
        let fs: number = Math.max(ax.axisLabel.fontSize ?? 12, ts(0)), every = true;
        if (key === "xAxis" && width && n) {   // every label shown, shrunk to fit its slot; if it still can't, ECharts skips some
          const longest = Math.max(...(ax.data as unknown[]).map((d) => Math.max(...String(d).split("\n").map((l) => l.length))), 1);
          if (longest * fs * 0.6 > slot - 4) fs = Math.max(ts(0), Math.floor((slot - 4) / (longest * 0.6)));
          every = longest * fs * 0.6 <= slot - 2;
        }
        ax.axisLabel = { ...ax.axisLabel, fontSize: fs, ...(every ? { interval: 0, hideOverlap: false } : { hideOverlap: true }) };
      }
      if (ax.type === "category") ax.triggerEvent = true;   // a player's name on the axis can be clicked (the player menu)
      return ax;
    });
    opt[key] = Array.isArray(opt[key]) ? axes : axes[0];
  }
  opt.series = series.map((sr) => {
    if (sr.type === "bar" && slot && sr.label?.show && sr.label.position === "top") {   // a number on each bar: no wider than its bar's slot
      const chars = Math.max(...(sr.data ?? []).map((d: unknown) => String((d as Option)?.value ?? d).length), 1) + 1;
      const fs = Math.min(sr.label.fontSize ?? 12, Math.floor((slot - 2) / (chars * 0.62)));
      return { ...sr, label: fs >= 10 ? { ...sr.label, fontSize: fs } : { ...sr.label, show: false } };
    }
    if (sr.type === "line" && sr.endLabel?.show !== false && sr.endLabel) return { triggerLineEvent: true, ...sr };   // the name at a line's end can be clicked
    if (sr.type !== "pie" || !sr.label || sr.label.show === false) return sr;
    const fs = Math.round((sr.label.fontSize ?? 13) * 0.9);
    const out: Option = { ...sr, label: { ...sr.label, fontSize: fs, lineHeight: Math.round(fs * 1.25) } };
    if (Array.isArray(sr.radius)) out.radius = sr.radius.map((x: unknown) => (typeof x === "string" && x.endsWith("%") ? `${parseFloat(x) * 0.8}%` : x));
    if (width && height && Array.isArray(out.radius) && out.radius.every((x: unknown) => typeof x === "string")) {
      // the labels sit beside the ring: in a narrow tile the ring gets smaller so they stay inside the chart
      const half = Math.min(width, height) / 2, outer = (parseFloat(String(out.radius[1])) / 100) * half;
      const names = (sr.data ?? []).map((d: Option) => String(d.name ?? "") + " ");
      const need = Math.max(...names.map((n: string) => n.length), 1) * fs * 0.62 + 26;   // the label, its line and a margin
      const room = width / 2 - outer;
      if (need > room) {
        const k = Math.max(0.45, (width / 2 - need) / outer);
        out.radius = out.radius.map((x: string) => `${parseFloat(x) * k}%`);
      }
    }
    if (opt.title && opt.title.textStyle)
      opt.title = { ...opt.title, itemGap: 0, textStyle: { ...opt.title.textStyle, fontSize: Math.round(opt.title.textStyle.fontSize * 0.78) },
        subtextStyle: { ...opt.title.subtextStyle, fontSize: Math.round((opt.title.subtextStyle?.fontSize ?? 14) * 0.8) } };
    return out;
  });
  return { animationDuration: 600, ...opt };
}

/** How far the chart's words reach past its left and right edge, in its own pixels. A browser may draw a word a little wider than it measured it (letters rounded to whole pixels, on some
 *  screens and at some sizes): the first letter of the longest name on the axis was cut off (25 December). */
function past(host: HTMLElement): [number, number] {
  const box = host.getBoundingClientRect(), k = box.width ? host.offsetWidth / box.width : 1;
  let l = 0, r = 0;
  host.querySelectorAll("svg text").forEach((x) => {
    const b = x.getBoundingClientRect();
    if (!b.width) return;
    l = Math.max(l, (box.left - b.left) * k);
    r = Math.max(r, (b.right - box.right) * k);
  });
  return [l, r];
}

export function EChart({ option, height, width, label }: { option: Option; height: number; width?: number; label?: string }) {
  const el = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const [w, setW] = useState(0);
  const drawn = useRef(false);   // only the first drawing is animated: a resize redraws at once
  const names = useNames();
  const known = useRef(names.set);
  known.current = names.set;
  const navigate = useNavigate();
  const { nation } = useShell();
  const go = useRef((id: string) => navigate(`/matches/${encodeURIComponent(id)}${nation ? `?nation=${encodeURIComponent(nation)}` : ""}`));
  go.current = (id: string) => navigate(`/matches/${encodeURIComponent(id)}${nation ? `?nation=${encodeURIComponent(nation)}` : ""}`);
  useEffect(() => {
    if (!el.current) return;
    const c = echarts.init(el.current, null, { renderer: "svg" });
    chart.current = c;
    // a click on a player's name (an axis label, or a bar or point named after them) opens the player menu there; a
    // bar or point that is one match (its data item says which: `match`) opens that match (every match clickable)
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    c.on("click", (p: any) => {
      const match = p.data && typeof p.data === "object" ? p.data.match : p.info?.match;   // (`info`: a name drawn on the chart)
      if (typeof match === "string" && match) { go.current(match); return; }
      const player = [p.value, p.name, p.seriesName].find((v) => typeof v === "string" && known.current.has(v));
      const ev = p.event?.event as MouseEvent | undefined;
      if (player && ev) window.dispatchEvent(new CustomEvent("player-menu", { detail: { player, x: ev.clientX, y: ev.clientY } }));
    });
    // the mouse in the chart's own pixels (the chart library reads it in screen pixels, 10% off at 90%): set on each
    // event before the library sees it, so the hover, the tooltip and a click are on the bar under the mouse
    const host = el.current;
    const inChart = (e: Event) => {
      const m = e as MouseEvent & { zrX?: number; zrY?: number };
      const r = host.getBoundingClientRect();
      if (!r.width || !r.height || m.clientX == null) return;
      m.zrX = (m.clientX - r.left) * host.offsetWidth / r.width;
      m.zrY = (m.clientY - r.top) * host.offsetHeight / r.height;
    };
    const kinds = ["mousemove", "mousedown", "mouseup", "click", "dblclick", "contextmenu", "wheel", "mousewheel",
      "pointermove", "pointerdown", "pointerup"];
    kinds.forEach((k) => host.addEventListener(k, inChart, true));
    const ro = new ResizeObserver(() => {
      c.resize();
      const now = Math.round(el.current ? cssRect(el.current).width : 0);
      setW((was) => (Math.abs(now - was) > 8 ? now : was));   // the labels are fitted again when the width really changes
    });
    ro.observe(el.current);
    return () => { kinds.forEach((k) => host.removeEventListener(k, inChart, true)); ro.disconnect(); c.dispose(); chart.current = null; };
  }, []);
  useEffect(() => {
    const c = chart.current;
    if (!c || !w) return;
    drawing(+1);
    let done = false, moved = 0, gone = false;
    const opt = adapt(option, w, height), g = opt.grid && !Array.isArray(opt.grid) && !option.asDrawn ? opt.grid = { ...opt.grid } : null;
    const finish = () => { if (!done) { done = true; drawing(-1); } };
    const finished = () => {
      const [l, r] = el.current && g ? past(el.current) : [0, 0];
      if (g && (l > 0.5 || r > 0.5) && moved < 2 && [g.left ?? 0, g.right ?? 0].every((x) => typeof x === "number")) {
        moved += 1;
        g.left = (g.left ?? 0) + (l > 0.5 ? Math.ceil(l) + 1 : 0);
        g.right = (g.right ?? 0) + (r > 0.5 ? Math.ceil(r) + 1 : 0);
        // (it finishes once more, and is looked at again; not from in here: a chart drawn without movement finishes while it's still being given its option, and takes no other then)
        queueMicrotask(() => { if (!gone) c.setOption({ animation: false, grid: { left: g.left, right: g.right } }); });
        return;
      }
      finish();
    };
    c.on("finished", finished);
    c.setOption({ ...opt, ...(drawn.current || window.matchMedia("(prefers-reduced-motion: reduce)").matches ? { animation: false } : {}) }, true);   // (nor at all where the computer asks for no movement)
    drawn.current = true;
    const t = window.setTimeout(finish, 3000);   // never wait for ever
    return () => { gone = true; c.off("finished", finished); window.clearTimeout(t); finish(); };
  }, [option, w, height]);
  // (`data-legend`: its names on top switch a line on and off, they don't open the player menu)
  return <div ref={el} data-chart data-legend={option.legend ? "" : undefined} role="img" aria-label={label} style={{ height, width: width ?? "100%" }} />;
}
