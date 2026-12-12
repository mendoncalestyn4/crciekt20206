// Seasons · Honours (stage 2): every competition's winners season by season, with the top run-scorer and wicket-taker,
// and each team's trophy cabinet.
import { useQuery } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router";
import { get, type HonoursPage } from "../api";
import { Missing, Pick, Tile } from "../kit/base";
import { LogoScale } from "../kit/base";
import { Grid } from "../kit/teams";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";
import { SEASON_PAGES } from "./Competitions";

export function Honours() {
  const { career, noCareer, nation } = useShell();
  const [params] = useSearchParams();
  const go = useNavigate();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const tab = params.get("tab") ?? "", group = params.get("group") ?? "", comp = params.get("comp") ?? "";
  const q = useQuery({ queryKey: ["honours", tab, group, comp, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<HonoursPage>(`/api/honours?tab=${encodeURIComponent(tab)}&group=${encodeURIComponent(group)}&comp=${encodeURIComponent(comp)}`) });
  useReady(Boolean(q.data || q.error || noCareer), `${tab}|${group}|${comp}`);
  const on = SEASON_PAGES.findIndex((p) => p.to === "/seasons/honours");
  const head = <Head title="Seasons" crumb="Honours · champions and trophy cabinets" chips={SEASON_PAGES.map((p) => p.label)} on={on}
    onChip={(i) => go(`${SEASON_PAGES[i]!.to}${keep}`)} />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Polishing the trophies…</div></>;
  const d = q.data;
  // the tab, the group of teams and the competition stay in the address, each kept when another changes
  const open = (t: string, g: string, c: string) => {
    const p = new URLSearchParams(); if (t && t !== d.tabs[0]) p.set("tab", t); if (g) p.set("group", g); if (c) p.set("comp", c);
    if (nation) p.set("nation", nation);
    go(`/seasons/honours${p.toString() ? `?${p.toString()}` : ""}`);
  };
  const setTab = (i: number) => open(d.tabs[i]!, d.group ?? "", d.comp ?? "");
  return (
    <>
      {head}
      <div className="grid">
        {d.none ? <Tile span={12}><Missing why={d.none} /></Tile> : <>
          <div className="itabs">{d.tabs.map((x, i) => <button key={x} className={x === d.tab ? "on" : ""} onClick={() => setTab(i)}>{x}</button>)}</div>
          {d.groups && d.groups.length > 1 && <Tile span={12} title="Which titles" note={<p>Pick whose titles to see: every team, national sides (World Cups and the other international tournaments), franchise leagues or domestic competitions; then one competition, or all of them in that group.</p>}>
            <div className="field honpick"><div className="seg" role="group" aria-label="Teams">{d.groups.map((g) => (
              <button key={g} className={g === d.group ? "on" : ""} onClick={() => open(d.tab, g, "")}>{g}</button>))}</div>
              {d.comps && d.comps.length > 1 && <Pick label="Competition" value={d.comp || "All"}
                options={[{ v: "All", label: `All ${d.group === "All" ? "competitions" : (d.group ?? "").toLowerCase() + " competitions"}` }, ...d.comps.map((c) => ({ v: c, label: c }))]}
                set={(v) => open(d.tab, d.group ?? "", v === "All" ? "" : v)} />}</div></Tile>}
          {d.boards?.map((b) => <Tile key={b.title} span={12} title={b.title}><Grid t={b} /></Tile>)}
          {d.note && <Tile span={12}><div className="note">{d.note}</div></Tile>}
          {d.tab === "Trophy cabinets" && <LogoScale k={2.5}><Tile span={12} title="Trophy cabinets">
            {d.cabinet ? <Grid t={d.cabinet} /> : <div className="plain">{d.cabinet_none ?? "No titles decided yet."}</div>}
            <div className="note">One row a team; a shared title counts for both sides.</div></Tile></LogoScale>}
        </>}
      </div>
    </>
  );
}
