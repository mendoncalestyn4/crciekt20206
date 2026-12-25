// The news from the program (new matches, records, alerts, files that couldn't be read), for every open window of the site.
//
// A browser keeps at most six connections open to one site, and the news takes one for as long as a window is open: with six pages open in tabs, the seventh never opened, and none of the six
// could ask for anything any more (25 December, deep check 34). So at most SLOTS of all the open pages keep one of their own (the first page opened, and the ones you can see), and tell the
// others everything they hear. The browser hands a page's place to the next one the moment it's closed.
import type { Live } from "../api";

const SLOTS = 3, CHANNEL = "stats-pack-news";
type Heard = Live & { news?: number };
type Passed = { id: number; run: string; e: Heard } | { away: boolean } | /** a page just opened: how do things stand? */ { hi: true };
export type Ears = {
  /** something happened */
  event: (e: Live) => void;
  /** whatever is on the page is to be asked for again (new matches; or something passed this page by; `other`: it's another run of the program, an update perhaps) */
  again: (other: boolean) => void;
  /** the program isn't there (true), or it's back */
  away: (is: boolean) => void;
};

export function listen(to: Ears): () => void {
  let es: EventSource | null = null, over = false, own = 0, late = 0, retry = 0, run = "", news = -1, last = -1, owed = false;
  const others = "BroadcastChannel" in window ? new BroadcastChannel(CHANNEL) : null;
  const stop = new AbortController();
  // (a page nobody sees asks again when it's looked at; but for the one that keeps the connection: that's the window you left open beside the game)
  const again = (other: boolean) => { if (document.visibilityState === "visible" || own) to.again(other); else owed = true; };

  const hear = (id: number, of: string, e: Heard) => {
    if (e.type === "hello") {
      const other = run !== "" && run !== of, passed = run !== "" && (other || e.news !== news);
      if (run !== of) last = id;
      run = of;
      news = e.news;
      if (passed) again(other);
      return;
    }
    if (of === run && id <= last) return;              // (heard from another page already)
    last = id;
    news = e.news ?? news;
    to.event(e);
    if (e.type === "matches") again(false);
  };
  const open = () => {
    if (es || over || !own) return;
    es = new EventSource("/api/events");
    es.onopen = () => { window.clearTimeout(late); to.away(false); others?.postMessage({ away: false } satisfies Passed); };
    es.onerror = () => {
      window.clearTimeout(late);
      late = window.setTimeout(() => { to.away(true); others?.postMessage({ away: true } satisfies Passed); }, 2500);
      if (es?.readyState === EventSource.CLOSED) {      // (the browser has given up: tried again)
        es = null;
        window.clearTimeout(retry);
        retry = window.setTimeout(open, 3000);
      }
    };
    es.onmessage = (m: MessageEvent<string>) => {
      const e = JSON.parse(m.data) as Heard, hello = e.type === "hello", id = hello ? -1 : Number(m.lastEventId) || 0, of = hello ? e.run : run;
      hear(id, of, e);
      others?.postMessage({ id, run: of, e } satisfies Passed);
    };
  };
  const shut = () => { window.clearTimeout(late); window.clearTimeout(retry); es?.close(); es = null; };
  if (others) {
    others.onmessage = (m: MessageEvent<Passed>) => {
      const d = m.data;
      if ("hi" in d) { if (es && run) others.postMessage({ id: last, run, e: { type: "hello", run, news } } satisfies Passed); }
      else if (es) return;
      else if ("away" in d) to.away(d.away);
      else if ("e" in d) hear(d.id, d.run, d.e);         // (anything else: a page of another version of the site, open since before an update)
    };
    others.postMessage({ hi: true } satisfies Passed);         // (so it knows from the start what it has heard: the next hello may be from another run of the program)
  }

  /** One of the places, for as long as it's wanted: the page keeps the connection while it has any. */
  const place = (name: string, signal: AbortSignal) => {
    void navigator.locks.request(`${CHANNEL}-${name}`, { signal }, () => new Promise<void>((done) => {
      if (over || signal.aborted) { done(); return; }
      own++;
      open();
      signal.addEventListener("abort", () => { own--; if (!own) shut(); done(); }, { once: true });
    })).catch(() => undefined);                          // (not wanted any more before its turn came)
  };
  let seen: AbortController | null = null;
  const look = () => {
    const visible = document.visibilityState === "visible";
    if (visible && owed) { owed = false; to.again(false); }
    if (visible && !seen) { seen = new AbortController(); place(String(1 + Math.floor(Math.random() * (SLOTS - 1))), seen.signal); }
    else if (!visible && seen) { seen.abort(); seen = null; }
  };
  if (navigator.locks && others) {
    place("0", stop.signal);
    look();
    document.addEventListener("visibilitychange", look);
  } else { own = 1; open(); }
  return () => { over = true; document.removeEventListener("visibilitychange", look); seen?.abort(); stop.abort(); shut(); others?.close(); };
}
