// The frame of every page: the rail with the nine sections, the live news of new matches, the search box (Ctrl K),
// and your team's colours.
import { Daily, TeamsAsk } from "../pages/Settings";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, NavLink, useLocation, useSearchParams } from "react-router";
import { ApiError, AWAY, get, post, type CareerInfo, type InboxPage, type ProblemsPage, type Theme } from "../api";
import { ab, dayY, STAT_WORDS } from "../format";
import { refit, settle } from "../fit";
import { explainTables } from "../howto";
import { ThemeProvider } from "../theme";
import { Broken } from "./Broken";
import { Finder } from "./Finder";
import { NamesProvider } from "./names";
import { PlayerMenu } from "./PlayerMenu";
import { listen } from "./news";
import { Tour, UpdateBar, useProgram, useSiteSize, type ProgramInfo } from "./Program";

const I = (d: ReactNode) => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">{d}</svg>;
export const SECTIONS: { to: string; label: string; icon: ReactNode }[] = [
  { to: "/", label: "My team", icon: I(<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" />) },
  { to: "/inbox", label: "Inbox", icon: I(<><path d="M3 13l3-8h12l3 8v6a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z" /><path d="M3 13h5l1.5 3h5L16 13h5" /></>) },
  { to: "/players", label: "Players", icon: I(<><circle cx="12" cy="8" r="4" /><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6" /></>) },
  { to: "/matches", label: "Matches", icon: I(<><rect x="3" y="5" width="18" height="14" rx="3" /><path d="M12 5v14M3 12h18" /></>) },
  { to: "/teams", label: "Teams", icon: I(<><circle cx="9" cy="8" r="3.5" /><circle cx="17" cy="9" r="2.5" /><path d="M2 20c1-3.5 3.8-5.5 7-5.5s6 2 7 5.5M15 14.6c2.6-.3 5 1.2 6 4.4" /></>) },
  { to: "/seasons", label: "Seasons", icon: I(<path d="M4 19V9M10 19V5M16 19v-7M22 19H2" />) },
  { to: "/fixtures", label: "Fixtures", icon: I(<><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" /></>) },
  { to: "/leaders", label: "Leaders", icon: I(<path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0zM17 6h3a3 3 0 0 1-3 4M7 6H4a3 3 0 0 0 3 4" />) },
  { to: "/insights", label: "Insights", icon: I(<path d="M3 17l6-6 4 4 8-8M21 7v5M21 7h-5" />) },
  { to: "/settings", label: "Settings", icon: I(<><circle cx="12" cy="12" r="3.2" /><circle cx="12" cy="12" r="7" /><path d="M12 2.5v2.5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8" /></>) },
];

type Shared = { career: CareerInfo | null; noCareer: boolean; openFinder: () => void; nation: string;
  logos: { teams: Set<string>; comps: Set<string> } };
const ShellContext = createContext<Shared>({ career: null, noCareer: false, openFinder: () => {}, nation: "",
  logos: { teams: new Set(), comps: new Set() } });
export const useShell = () => useContext(ShellContext);

type Toast = { id: number; kind: "new" | "rec" | "bad" | "good"; title: string; text: string };

/** The top of a page: title and where you are, choices, the date in your career, the search box. */
export function Head({ title, crumb, chips, on = 0, onChip }: {
  title: ReactNode; crumb: ReactNode; chips?: string[]; on?: number; onChip?: (i: number) => void;
}) {
  const { career, openFinder } = useShell();
  const team = career?.my_teams[0], box = useRef<HTMLDivElement>(null), [low, setLow] = useState(false);
  // the page's buttons go to a line of their own when they don't fit beside the title, the date and the search box: those three stay on the first
  // line on every page (found on 23 December: on Player stories the search box dropped under the title)
  useLayoutEffect(() => {
    const el = box.current;
    if (!el || !chips?.length) return setLow(false);
    const wide = (x: Element | null) => { if (!x) return 0; const g = document.createRange(); g.selectNodeContents(x); return g.getBoundingClientRect().width; };
    const fit = () => {
      const all = el.getBoundingClientRect().width, px = all / (el.offsetWidth || 1), buttons = [...el.querySelectorAll(".chips > *")];
      const need = Math.max(wide(el.querySelector("h1")), wide(el.querySelector(".crumb"))) + buttons.reduce((a, b) => a + b.getBoundingClientRect().width, 0)
        + [...el.querySelectorAll(":scope > .clock, :scope > .pill")].reduce((a, b) => a + b.getBoundingClientRect().width, 0) + (8 * (buttons.length - 1) + 16 * 3 + 8) * px;
      setLow(need > all);
    };
    fit();
    const sizes = new ResizeObserver(fit); sizes.observe(el);
    document.fonts.addEventListener("loadingdone", fit);
    return () => { sizes.disconnect(); document.fonts.removeEventListener("loadingdone", fit); };
  }, [chips?.join("|"), title, crumb, career?.latest, team]);
  return (
    <div className="head" ref={box}>
      <div><h1>{title}</h1><div className="crumb">{crumb}</div></div>
      {chips && chips.length > 0 && <div className={`chips${low ? " low" : ""}`}>{chips.map((c, i) => onChip
        ? <button key={c} className={i === on ? "on" : ""} onClick={() => onChip(i)}>{c}</button>
        : <span key={c} className={i === on ? "on" : ""}>{c}</span>)}</div>}
      {career?.latest && <span className="clock" title="The date of the latest match in this career">{team ? `${ab(team)} · ` : ""}{dayY(career.latest).toUpperCase()}</span>}
      <button className="pill" data-tour="search" onClick={openFinder} title="Search for a player, team, competition or match">🔍 Search anything <kbd>Ctrl K</kbd></button>
    </div>
  );
}

/** What only the menu and the header ask for, again and again while the site gets ready. */
const MENU = new Set(["program", "warmup", "problems", "logos", "names", "search"]);

export function Shell({ children }: { children: ReactNode }) {
  const [params] = useSearchParams();
  const nation = params.get("nation") ?? "";
  const program = useProgram();
  useSiteSize();
  const qc = useQueryClient();
  const loc = useLocation();
  const theme = useQuery({ queryKey: ["theme", nation], queryFn: () => get<Theme>(`/api/theme${nation ? `?nation=${encodeURIComponent(nation)}` : ""}`) });
  const career = useQuery({ queryKey: ["career"], queryFn: () => get<CareerInfo>("/api/career"), retry: (n, e) => !(e instanceof ApiError && e.status === 404) && n < 2 });
  const logos = useQuery({ queryKey: ["logos"], queryFn: () => get<{ teams: string[]; comps: string[] }>("/api/logos") });
  // the unread count on the Inbox in the rail (asked again when new matches arrive, like every page's numbers)
  const inbox = useQuery({ queryKey: ["inbox"], queryFn: () => get<InboxPage>("/api/inbox"), enabled: Boolean(career.data), retry: false });
  // the red count on Settings: problems the site noticed (asked again every half minute, and as soon as a page reports one)
  // getting every page ready (the speed work): a small bar in the menu while it's going, checked every 2 seconds then
  const ready = useQuery({ queryKey: ["warmup"], queryFn: () => get<{ done: number; total: number; busy: boolean }>("/api/warmup"),
    retry: false, refetchInterval: (q) => (q.state.data?.busy === false ? 30_000 : 2_000) });
  const problems = useQuery({ queryKey: ["problems"], queryFn: () => get<ProblemsPage>("/api/problems"), retry: false, refetchInterval: 30_000 });
  const [finder, setFinder] = useState(false);
  const [toasts, setToasts] = useState<Toast[]>([]);
  const [away, setAway] = useState(false);
  const [watch, setWatch] = useState<{ at: number; folders: number } | null>(null);

  // the page you're on, noted (your choice of 14 November: the program reopens where you left off), a second after
  // you arrive so passing pages aren't noted
  useEffect(() => {
    const page = loc.pathname + loc.search;
    const wait = window.setTimeout(() => { void post("/api/program", { action: "page", page }).catch(() => undefined); }, 1000);
    return () => window.clearTimeout(wait);
  }, [loc.pathname, loc.search]);

  // on every page: every table heading that's a short stat name shows its meaning on hover (one list: STAT_WORDS),
  // and every average, strike rate and economy in a table the sum behind it (howto.ts); done again for a table each
  // time it changes, and only for the tables that changed (15 December: going over every table on the page at every
  // change anywhere, even the getting-ready bar's count, cost frames while scrolling a long page)
  useEffect(() => {
    const name = (tables: Iterable<HTMLTableElement>) => {
      for (const t of tables) {
        t.querySelectorAll<HTMLTableCellElement>("th:not([title])").forEach((th) => {
          const w = STAT_WORDS[(th.textContent ?? "").replace(/[▾▴]/g, "").trim()];
          if (w) th.title = w;
        });
      }
      explainTables(tables);
    };
    name(document.querySelectorAll<HTMLTableElement>("table"));
    let queued = 0;
    const touched = new Set<HTMLTableElement>();
    const watch = new MutationObserver((recs) => {
      for (const r of recs) {
        const at = r.target instanceof Element ? r.target : r.target.parentElement;
        const t = at?.closest("table");
        if (t) touched.add(t as HTMLTableElement);
        else r.addedNodes.forEach((a) => {
          if (!(a instanceof Element)) return;
          if (a instanceof HTMLTableElement) touched.add(a);
          a.querySelectorAll<HTMLTableElement>("table").forEach((x) => touched.add(x));
        });
      }
      if (touched.size && !queued) queued = requestAnimationFrame(() => { queued = 0; const ts = [...touched]; touched.clear(); name(ts); });
    });
    watch.observe(document.body, { childList: true, subtree: true, characterData: true });
    return () => { watch.disconnect(); cancelAnimationFrame(queued); };
  }, []);

  // Ctrl K (or /) opens the search box from anywhere
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.key === "k" && (e.ctrlKey || e.metaKey)) || (e.key === "/" && !(e.target instanceof HTMLInputElement))) {
        e.preventDefault();
        setFinder(true);
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);

  // the news of new matches: the folder is looked at every two seconds by the server
  useEffect(() => {
    let n = 0;
    const toast = (kind: Toast["kind"], title: string, text: string) => {
      const id = ++n + Date.now();
      setToasts((ts) => [...ts.slice(-4), { id, kind, title, text }]);
      window.setTimeout(() => setToasts((ts) => ts.filter((x) => x.id !== id)), 10000);
    };
    return listen({
      event: (e) => {
        if ((e as { type: string }).type === "focus") { window.focus(); return; }   // the program opened again: this window comes forward
        if (e.type === "checked") setWatch({ at: e.at, folders: e.folders });
        else if (e.type === "matches" || e.type === "news") {     // (the records and alerts come a few seconds after the matches: the pages never wait for them, 24 December)
          if (e.type === "matches") toast("new", "New matches", `${e.added} new match${e.added > 1 ? "es" : ""} added to ${e.career}`);
          e.records.forEach((r) => toast("rec", "New record!", r));
          (e.alerts ?? []).forEach((a) => toast((a.kind === "streak" && a.title.startsWith("A losing")) || a.kind === "slump" ? "bad" : "good", a.title, a.text));
        } else if (e.type === "failed") {
          toast("bad", "Couldn't read", `${e.files.length} file${e.files.length > 1 ? "s" : ""} couldn't be read: ${e.files.map((f) => f.file).join(", ")}`);
        }
      },
      // the program closed (or updated) and opened again under this window: every page asks again, for what came in meanwhile was told to nobody; a new version of the site is loaded
      // afresh (25 December: an open page went on with the numbers it had, and one opened while the program was away stayed empty)
      again: (other) => {
        const was = other ? qc.getQueryData<ProgramInfo>(["program"])?.version : undefined;
        if (was) void get<ProgramInfo>("/api/program").then((p) => { if (p.version && p.version !== was) window.location.reload(); }).catch(() => undefined);
        void qc.invalidateQueries();
      },
      away: setAway,
    });
  }, [qc]);

  // nothing may spill out of its tile: fitted again when the window changes size
  useEffect(() => {
    let timer = 0;
    const again = () => { window.clearTimeout(timer); timer = window.setTimeout(() => refit(), 150); };
    const opened = () => { window.clearTimeout(timer); timer = window.setTimeout(() => refit(), 20); };      // (what's inside a fold-out has no size till it's opened)
    document.addEventListener("toggle", opened, true);
    const clicked = () => { window.setTimeout(() => settle(), 60); };            // (what a click brought into the page keeps inside its box too)
    document.addEventListener("click", clicked);
    window.addEventListener("resize", again);
    // (a chart whose own box became wider or narrower: its names were made to fit the one before. No more than three times in a row, should the fitting itself ever move the box)
    let moved = 0, last = 0;
    const wider = () => { if (document.body.dataset.ready !== "1") return; const t = Date.now(); moved = t - last < 2000 ? moved + 1 : 1; last = t; if (moved <= 3) again(); };
    window.addEventListener("chart-width", wider);
    // (and when what a page shows changes while it's open, a match just in, the last of its numbers arriving: the strip of results kept its hidden ones and showed a new one cut in half at
    // the edge, 25 December. What only the menu shows doesn't count, and a page still opening is fitted by itself: ready.ts)
    const has = new WeakMap<object, unknown>();
    const off = qc.getQueryCache().subscribe((e) => {
      if (e.type !== "updated" || e.action.type !== "success" || MENU.has(String(e.query.queryKey[0]))) return;
      const was = has.get(e.query), now = e.query.state.data as unknown;
      has.set(e.query, now);
      if (was !== now && document.body.dataset.ready === "1") again();
    });
    return () => { off(); window.removeEventListener("resize", again); window.removeEventListener("chart-width", wider); document.removeEventListener("toggle", opened, true); document.removeEventListener("click", clicked); };
  }, [qc]);

  // what every page reads from here, made again only when it changes (15 December: made afresh at every redraw of the
  // menu, each progress-bar step every 2 seconds redrew every page in full, mid-scroll)
  const noCareer = career.error instanceof ApiError && career.error.status === 404;
  const shared = useMemo<Shared>(() => ({ career: career.data ?? null, noCareer, openFinder: () => setFinder(true), nation,
    logos: { teams: new Set(logos.data?.teams ?? []), comps: new Set(logos.data?.comps ?? []) } }), [career.data, noCareer, nation, logos.data]);
  if (!theme.data || !logos.data) return theme.error ? <div className="main"><div className="empty">{String(theme.error)}</div></div> : null;
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  return (
    <ThemeProvider theme={theme.data}>
      <ShellContext.Provider value={shared}><NamesProvider on={Boolean(career.data)}>
        <nav className="rail"><div className="rail-in"><div className="rail-list">
          <Link className="mark" to={`/${keep}`} title="Stats Pack">SP</Link>
          {SECTIONS.map((s) => (
            <NavLink key={s.to} to={`${s.to}${keep}`} end={s.to === "/"} data-tour={s.label.toLowerCase().replace(/ /g, "-")}
              className={({ isActive }) => `nav ${isActive || (s.to === "/settings" && loc.pathname === "/style-guide") ? "on" : ""}`}>
              {s.icon}{s.label}{s.to === "/inbox" && (inbox.data?.unread ?? 0) > 0 && <b className="badge">{inbox.data!.unread > 99 ? "99+" : inbox.data!.unread}</b>}
              {s.to === "/settings" && (problems.data?.count ?? 0) > 0 && <b className="badge bad" title="Problems the site noticed: see Settings → Problems">{problems.data!.count > 99 ? "99+" : problems.data!.count}</b>}
              {s.to === "/settings" && !(problems.data?.count) && program.data?.updated && <b className="badge new" title="Updated: see Settings → What's new">new</b>}</NavLink>))}
          <div className="rail-foot">{ready.data?.busy && ready.data.total > 0 && <div className="ready" title="Getting every page ready, your team and players first: the site can be used meanwhile, and a page not ready yet works itself out when you open it">
            Getting<br />ready {Math.round((ready.data.done / ready.data.total) * 100)}%<span className="bar"><i style={{ width: `${Math.round((ready.data.done / ready.data.total) * 100)}%` }} /></span></div>}
          {watch && watch.folders > 0 && <div className="watch" title={`Watching ${watch.folders} Scorecards folder${watch.folders > 1 ? "s" : ""}; new matches are added by themselves`}>
            <i />Watching<br />{new Date(watch.at * 1000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}</div>}</div>
        </div></div></nav>
        <main className="main">{away && <div className="updatebar bad"><span>{AWAY}</span></div>}<UpdateBar /><Broken at={loc.pathname + loc.search}>{children}</Broken></main>
        {finder && <Finder close={() => setFinder(false)} keep={keep} />}
        <PlayerMenu keep={keep} />
        <TeamsAsk />
        <Daily />
        <Tour />
        {toasts.length > 0 && <div className="toasts">{toasts.map((x) => (
          <div key={x.id} className={`toast ${x.kind}`}><div><b>{x.title}</b>{x.text}</div>
            <button onClick={() => setToasts((ts) => ts.filter((y) => y.id !== x.id))} aria-label="Close">✕</button></div>))}</div>}
      </NamesProvider></ShellContext.Provider>
    </ThemeProvider>
  );
}
