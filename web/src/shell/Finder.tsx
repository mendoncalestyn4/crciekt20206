// The search box (Ctrl K): players, teams, competitions and matches, the same list as the old site's, and every feature
// of the site (your answer of 12 December), found the smart way (kit/smart.ts): spelling mistakes and other words too.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router";
import { get, type SearchItem } from "../api";
import type { Feature } from "../features";
import { direct, index, saidAs, search } from "../kit/smart";
import { useFeatures, useOpens } from "../pages/Features";

const KIND = { player: "Player", team: "Team", section: "Competition", match: "Match" };
const PAGE = { player: "/players/", team: "/teams/", section: "/leaders/", match: "/matches/" };

export function Finder({ close, keep }: { close: () => void; keep: string }) {
  const items = useQuery({ queryKey: ["search"], queryFn: () => get<{ items: SearchItem[] }>("/api/search") });
  const [q, setQ] = useState("");
  const [on, setOn] = useState(0);
  const go = useNavigate();
  const box = useRef<HTMLInputElement>(null);
  useEffect(() => box.current?.focus(), []);
  const { open } = useOpens();
  // names spelt a little differently (players, teams, competitions; matches are found by their teams' names)
  const names = useMemo(() => index((items.data?.items ?? []).filter((i) => i.kind !== "match"), (i) => i.label, (i) => i.sub), [items.data]);
  const said = useMemo(() => saidAs(items.data?.items ?? [], (i) => i.label, (i) => i.sub), [items.data]);
  const featIndex = useFeatures().index;
  const feats = useMemo(() => (q.trim() ? search(featIndex, q, 5) : { hits: [], closest: false }), [q, featIndex]);
  const found = useMemo(() => {
    const plain = direct(said, q, 40);
    // names spelt differently only when nothing else is found (a feature that matches well is the answer)
    if (!q.trim() || plain.hits.length || (feats.hits.length && !feats.closest)) return { list: plain.hits, more: plain.more, near: false };
    const near = search(names, q, 12);
    return { list: near.hits.map((h) => h.item), more: 0, near: near.hits.length > 0 };
  }, [q, said, names, feats]);
  // features that match go first, then players, teams, competitions and matches; a feature that's only a near
  // guess is offered only when nothing else is found
  const fs = feats.closest && found.list.length ? [] : feats.hits.map((h) => ({ f: h.item }));
  const rows: ({ f: Feature } | { i: SearchItem })[] = [...fs, ...found.list.map((i) => ({ i }))];
  const pick = (r: { f: Feature } | { i: SearchItem } | undefined) => {
    if (!r) return;
    close();
    if ("f" in r) { open(r.f); return; }
    go(`${PAGE[r.i.kind]}${encodeURIComponent(r.i.value)}${keep}`);
  };
  return (
    <div className="veil" onMouseDown={(e) => { if (e.target === e.currentTarget) close(); }}>
      <div className="finder" role="dialog" aria-label="Search">
        <input ref={box} value={q} placeholder="Player, team, competition, match or feature" aria-label="Search"
          onChange={(e) => { setQ(e.target.value); setOn(0); }}
          onKeyDown={(e) => {
            if (e.key === "Escape") close();
            else if (e.key === "ArrowDown") { e.preventDefault(); setOn((n) => Math.min(n + 1, rows.length - 1)); }
            else if (e.key === "ArrowUp") { e.preventDefault(); setOn((n) => Math.max(n - 1, 0)); }
            else if (e.key === "Enter") pick(rows[on]);
          }} />
        {items.isLoading && <div className="none">Loading…</div>}
        {items.error && <div className="none">Search needs a career: open one in Settings.</div>}
        {items.data && !rows.length && <div className="none">Nothing matches “{q}”.</div>}
        {((found.near && (!feats.hits.length || feats.closest)) || (feats.closest && !found.list.length)) && rows.length > 0 &&
          <div className="none">Nothing matches “{q}” exactly. Closest:</div>}
        <ul>{rows.map((r, k) => "f" in r ? (
          <li key={"f" + r.f.name} className={k === on ? "on" : ""} onMouseEnter={() => setOn(k)} onClick={() => pick(r)}>
            <span className="kind">Feature</span><span className="what">{r.f.name}</span>
            <span className="where">{r.f.where}</span></li>) : (
          <li key={r.i.kind + r.i.value} className={k === on ? "on" : ""} onMouseEnter={() => setOn(k)} onClick={() => pick(r)}>
            <span className="kind">{KIND[r.i.kind]}</span><span className="what">{r.i.label}</span>
            <span className="where">{r.i.kind === "match" ? r.i.sub : ""}</span></li>))}</ul>
        {found.more > 0 && q.trim() !== "" && <div className="none">and {found.more.toLocaleString("en-GB")} more: type a bit more of the name.</div>}
      </div>
    </div>
  );
}
