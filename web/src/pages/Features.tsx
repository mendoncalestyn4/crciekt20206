// Settings → All features (your answers of 12 December): every feature of the site, what it's for and where it is,
// grouped as the menu is, with the smart search (kit/smart.ts) at the top; clicking one opens it, that page and tab.
import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { useNavigate } from "react-router";
import { get, type PlayersLanding, type SearchItem } from "../api";
import { FEATURES, type Feature } from "../features";
import { Tile } from "../kit/base";
import { index, search } from "../kit/smart";
import { useProgram } from "../shell/Program";
import { useShell } from "../shell/Shell";

const ALL_INDEX = index(FEATURES, (f) => f.name, (f) => `${f.what} ${f.where} ${f.section} ${f.words}`);
const WHATS_NEW = "Settings · What's new";

/** the features this copy of the site has, and their search index: What's new is only in the program */
export function useFeatures() {
  const inProgram = Boolean(useProgram().data?.program);
  return useMemo(() => inProgram ? { list: FEATURES, index: ALL_INDEX }
    : { list: FEATURES.filter((f) => f.name !== WHATS_NEW), index: ALL_INDEX.filter((e) => e.item.name !== WHATS_NEW) }, [inProgram]);
}

/** where a feature opens: one player's, team's or match's page opens on your team, your most-played player and the
 *  latest match (and the search box opens itself) */
export function useOpens() {
  const { career, openFinder, nation } = useShell();
  const players = useQuery({ queryKey: ["players"], queryFn: () => get<PlayersLanding>("/api/players"), enabled: Boolean(career), retry: false });
  const items = useQuery({ queryKey: ["search"], queryFn: () => get<{ items: SearchItem[] }>("/api/search"), enabled: Boolean(career), retry: false });
  const go = useNavigate();
  const target = (f: Feature) => {
    const team = career?.my_teams?.[0] ?? "";
    const player = players.data?.players?.[0]?.player ?? "";
    const match = items.data?.items.find((i) => i.kind === "match")?.value ?? "";
    let to = f.to.replace("{team}", team ? encodeURIComponent(team) : "").replace("/teams/?", "/teams?").replace(/\/teams\/$/, "/teams");
    if (to.includes("{player}")) to = player ? to.replace("{player}", encodeURIComponent(player)) : "/players";
    if (to.includes("{match}")) to = match ? to.replace("{match}", encodeURIComponent(match)) : "/matches";
    if (nation) to += `${to.includes("?") ? "&" : "?"}nation=${encodeURIComponent(nation)}`;
    return to;
  };
  return { target, open: (f: Feature) => { if (!f.to) openFinder(); else go(target(f)); } };
}

export function FeaturesTab() {
  const [q, setQ] = useState("");
  const { open, target } = useOpens();
  const { list, index: idx } = useFeatures();
  const found = useMemo(() => search(idx, q, 20), [q, idx]);
  const groups = useMemo(() => {
    const out: [string, Feature[]][] = [];
    for (const f of list) {
      const g = out.find(([s]) => s === f.section);
      if (g) g[1].push(f); else out.push([f.section, [f]]);
    }
    return out;
  }, [list]);
  const row = (f: Feature) => (
    <li key={f.name}><button className="featrow" data-to={f.to ? target(f) : ""} onClick={() => open(f)}>
      <b>{f.name}</b><span className="featwhat">{f.what}</span><span className="featwhere">📍 {f.where}</span></button></li>);
  return <>
    <Tile span={12} title="All features" note={<p>Every feature of the site, what it's for and where it is. Type what you're after in your own words: the search understands spelling mistakes and other words for the same thing (cups, titles, trophies), and when nothing matches exactly it suggests the closest. Click a feature to go straight there.</p>}>
      <input className="typed wide featsearch" value={q} autoFocus placeholder="What are you looking for? e.g. trophies, best bowlers, start a new career"
        aria-label="Search the features" onChange={(e) => setQ(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" && found.hits[0]) open(found.hits[0].item); }} />
      {q.trim() !== "" && <div className="feathits">
        {found.closest && <div className="note">Nothing matches “{q}” exactly. Closest:</div>}
        {!found.hits.length && <div className="note">Nothing like “{q}” yet. Try other words, or look through the list below.</div>}
        <ul className="featlist">{found.hits.map((h) => row(h.item))}</ul>
      </div>}
      <div className="note">{list.length} features, grouped as the menu is.</div>
    </Tile>
    {q.trim() === "" && groups.map(([s, fs]) => (
      <Tile key={s} span={12} title={s} note={<p>Every feature under {s}, with what it's for and where it is: click one to open it.</p>}>
        <ul className="featlist">{fs.map(row)}</ul>
      </Tile>))}
  </>;
}
