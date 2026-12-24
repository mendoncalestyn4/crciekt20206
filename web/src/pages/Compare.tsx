// Compare players (stage 3): up to four side by side (your answer 22: the competition dropdown with tick boxes): the fight card, the
// start, the peak and now, whose is it? (the owner's picks of 23 December), and "plays like" (answers 12, 15, 16). Every number comes from
// the server (server/comparepage.py); the page only shows it.
import { useQuery } from "@tanstack/react-query";
import { useNavigate, useSearchParams } from "react-router";
import { get, type ComparePage, remember } from "../api";
import { Drop, Explain, Missing, Pick, Tile, three } from "../kit/base";
import { FightCard, ThreeRounds, WhoseIsIt } from "../kit/comparelook";
import { pickColours } from "../kit/insights";
import * as NC from "../notes/compare";
import { Grid } from "../kit/teams";
import { T } from "../shell/names";
import { useReady } from "../ready";
import { useShell } from "../shell/Shell";
import { useTheme } from "../theme";
import { gridNote, poss } from "../notes/common";
import { PlayersHead } from "./Stories";
import { plural } from "../format";

const KEYS = ["section", "season", "disc", "players", "like"];

export function Compare() {
  const { career, noCareer, nation } = useShell();
  const t = useTheme();
  const [params] = useSearchParams();
  const go = useNavigate();
  const want = Object.fromEntries(KEYS.map((k) => [k, params.get(k) ?? ""]));
  const qs = KEYS.filter((k) => want[k]).map((k) => `${k}=${encodeURIComponent(want[k]!)}`).join("&");
  const q = useQuery({ queryKey: ["compare", qs, career?.name], enabled: Boolean(career), retry: false,
    queryFn: () => get<ComparePage>(`/api/compare?${qs}`), placeholderData: (was) => was });
  useReady(Boolean(q.data || q.error || noCareer), qs);
  const set = (changes: Record<string, string>) => {
    if (changes.section) remember({ section: changes.section });
    if (changes.season) remember({ season: changes.season });
    const next: Record<string, string> = { ...want, ...changes };
    if ("section" in changes || "season" in changes || "disc" in changes) Object.assign(next, { like: "" });
    if (nation) next.nation = nation;
    go(`/players/compare?${new URLSearchParams(Object.entries(next).filter(([, v]) => v)).toString()}`);
  };
  const head = <PlayersHead on={2} crumb="Compare players · side by side" />;
  if (noCareer) return <>{head}<div className="grid"><Tile span={12} title="No career yet"><div className="plain">Add a career in Settings first.</div></Tile></div></>;
  if (q.error) return <>{head}<div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  if (!q.data) return <>{head}<div className="empty">Lining them up…</div></>;
  const d = q.data;
  if (!d.choices.length) return <>{head}<div className="grid"><Tile span={12}><Missing why={d.none} /></Tile></div></>;
  const comps = d.choices.map((c) => c.section);
  const note = (x: string) => plural(d.choices.find((c) => c.section === x)?.matches ?? 0, "match");
  const order = d.players ?? [];
  const pal = pickColours(t, d.yours);
  const add = (p: string) => set({ players: [...order, p].join("|") });
  return (
    <>
      {head}
      <div className="grid">
        <div className="intro">Pick a competition and up to four players. They go round by round on every measure, then career against career.</div>
        <Tile span={12} className="pickbar"><div className="drops">
          <Drop label="Competition" all={comps} on={d.ticked ?? []} set={(v) => set({ section: v.join("|"), players: "" })} keepOne note={note} />
          <Pick label="Season" value={d.season ?? ""} options={[{ v: "", label: "All seasons" }, ...(d.seasons ?? [])]} set={(v) => set({ season: v })} />
          <Pick label="Discipline" value={d.disc ?? "Batting"} options={d.discs ?? []} set={(v) => set({ disc: v, players: "" })} />
          {d.names && <Drop label="Players (up to 4)" all={d.names} on={order} set={(v) => set({ players: v.slice(0, 4).join("|") })} keepOne />}
        </div>
        {order.length > 0 && <div className="pickkey">{order.map((p, i) => <span key={p}><i style={{ background: pal[i] }} /><T>{p}</T></span>)}</div>}
        {d.combined && <div className="note">{d.combined}</div>}</Tile>
        {d.few && <Tile span={12}><div className="plain">{d.few}</div></Tile>}

        {d.fight && <Tile span={12} title="The fight card" right={d.where} note={NC.fight(d.fight, order)}><FightCard f={d.fight} order={order} yours={d.yours} />
          {d.fight.tell && <div className="plain">{d.fight.tell}</div>}<Explain {...three(d.fight)} /></Tile>}
        {order.length > 1 && <Tile span={12} title="The start, the peak and now" right={d.rounds ? d.rounds.measure : d.where} note={d.rounds ? NC.rounds(d.rounds) : undefined}>{d.rounds ? <><ThreeRounds r={d.rounds} yours={d.yours} />
          {d.rounds.tell && <div className="plain">{d.rounds.tell}</div>}<Explain {...three(d.rounds)} /></> : <div className="plain">Once each of them has ten innings here, their first, best and last ones are set against each other.</div>}</Tile>}
        {d.things && <Tile span={12} title="Whose is it? What each one has" right={d.where} note={NC.things(d.things)}><WhoseIsIt w={d.things} yours={d.yours} /><Explain {...three(d.things)} /></Tile>}
        {d.summary && order.length > 0 && <Tile span={12} title="All the figures" right={d.where} note={gridNote("The players picked side by side on every figure here, each in their own column.", d.summary)}><Grid t={{ ...d.summary, dim: [], badges: [] }} /></Tile>}
        {d.like && <Tile span={12} title={`Plays like ${d.like.player}`} right={d.like.section} note={<><p>The players whose figures here are most like {poss(d.like.player)}, the closest first, with how alike they are and their own figures; add any of them to the comparison (four at most).</p>{d.like.own ? <p>{d.like.player}: {d.like.own}</p> : null}{d.like.note ? <p>{d.like.note}</p> : null}{d.like.rows[0] ? <p>Closest: {d.like.rows[0].player} ({d.like.rows[0].alike}), {d.like.rows[0].figures}.</p> : null}</>}>
          {order.length > 1 && <div className="drops" style={{ marginBottom: 10 }}><Pick label="Find who plays like" value={d.like.player} options={order} set={(v) => set({ like: v })} /></div>}
          {d.like.none ? <div className="plain">{d.like.none}</div> : <>
            {d.like.own && <div className="plain" style={{ marginBottom: 8 }}><T>{d.like.player}</T>: {d.like.own}</div>}
            <div className="likes">{d.like.rows.map((r) => (
              <div key={r.player} className="like">
                <div className="alike">{r.alike}</div>
                <div><T>{r.player}</T> <span className="why">{r.team}</span><div className="note" style={{ marginTop: 2 }}>{r.figures}</div></div>
                {r.picked ? <span className="why">In the comparison</span>
                  : d.like!.full ? <span className="why">Remove one first (four is the most)</span>
                  : <button className="btn quiet sm" onClick={() => add(r.player)}>Add to the comparison</button>}
              </div>))}</div></>}
          <div className="note">{d.like.note}</div></Tile>}

      </div>
    </>
  );
}
