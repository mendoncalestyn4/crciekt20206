// The Inbox: what happened lately for your teams, newest first, one message each (series results and the best by
// marks, who is struggling and who could replace them, who is knocking on the door from domestic cricket,
// milestones in sight). Unread ones are lit; tap one to mark it read; ✕ removes it. Saved with your career.
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { get, post, type InboxPage } from "../api";
import { Missing, Pick, Tile } from "../kit/base";
import { Msg } from "../kit/fm";
import { useReady } from "../ready";
import { Head, useShell } from "../shell/Shell";

const KINDS = [["all", "Everything"], ["result", "Results"], ["selection", "Selection"], ["plan", "How the plan went"], ["struggling", "Who to replace"], ["knocking", "Knocking on the door"],
  ["milestone", "Milestones"]] as const;

export function useInbox() {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["inbox"], queryFn: () => get<InboxPage>("/api/inbox"), retry: false });
  const change = useMutation({
    mutationFn: (b: { read?: string[]; remove?: string[] }) => post<InboxPage>("/api/inbox", { read: b.read ?? [], remove: b.remove ?? [] }),
    onSuccess: (d) => qc.setQueryData(["inbox"], d),
  });
  return { q, read: (ids: string[]) => ids.length && change.mutate({ read: ids }), remove: (ids: string[]) => change.mutate({ remove: ids }) };
}

export function Inbox() {
  const { nation } = useShell();
  const keep = nation ? `?nation=${encodeURIComponent(nation)}` : "";
  const { q, read, remove } = useInbox();
  const [kind, setKind] = useState<string>("all");
  const [team, setTeam] = useState<string>("");
  useReady(Boolean(q.data || q.error), `${kind}|${team}`);
  if (q.error) return <><Head title="Inbox" crumb="Your news" /><div className="grid"><Tile span={12}><Missing why={String(q.error)} /></Tile></div></>;
  // (still being worked out for one of your teams: the whole list comes at once, never half of it)
  if (!q.data || q.data.working) return <><Head title="Inbox" crumb="Your news" /><div className="empty working">Reading your news…</div></>;
  const d = q.data;
  const shown = d.messages.filter((m) => (kind === "all" || m.kind === kind) && (!team || m.team === team));
  const unread = shown.filter((m) => !m.read && !m.earlier);
  const now = shown.filter((m) => !m.earlier), before = shown.filter((m) => m.earlier);
  return (
    <>
      <Head title="Inbox" crumb={`${d.unread} new · your teams' latest news`} />
      <div className="grid">
        <Tile span={12} title={`${now.length} message${now.length === 1 ? "" : "s"} this season${before.length ? ` · ${before.length} earlier` : ""}`} right={d.teams.length > 1 ? undefined : d.teams[0]} note={<p>Your teams' news, newest first, written from each batch of matches taken in: new records, goals reached, series won, milestones, career bests, streaks and ranking moves. This season's news comes first (the career's last 12 months{d.since ? `, since ${d.since}` : ""}); older news, and news of a team you haven't played for in that time, is folded under Earlier and isn't counted as new. Show one kind or one team with the picks; opening a message marks it read ({d.unread} unread now).</p>}>
          <div className="drops">
            <Pick label="Show" value={kind} options={KINDS.map(([k, l]) => ({ v: k!, label: l! }))} set={setKind} />
            {d.teams.length > 1 && <Pick label="Team" value={team} options={[{ v: "", label: "All your teams" }, ...d.teams]} set={setTeam} />}
          </div>
          <div className="field">
            <button className="btn quiet" disabled={!unread.length} onClick={() => read(unread.map((m) => m.id))}>Mark all read</button>
            <span className="note" style={{ margin: 0 }}>Tap a message to mark it read; ✕ removes it. New ones have a gold dot; read ones are shaded.</span></div>
          {now.length ? <div className="inbox" style={{ marginTop: 10 }}>{now.map((m) => (
            <Msg key={m.id} m={m} keep={keep} read={m.read} onOpen={() => !m.read && read([m.id])} onRemove={() => remove([m.id])} />))}</div>
            : <div className="note">Nothing this season{kind !== "all" ? " of this kind" : ""}. News arrives after every series.</div>}
          {before.length > 0 && <details className="olderones" style={{ marginTop: 14 }}>
            <summary className="plain"><b>Earlier</b> · {before.length} message{before.length === 1 ? "" : "s"} from before this season, or about a team you haven't played for since</summary>
            <div className="inbox" style={{ marginTop: 10 }}>{before.map((m) => (
              <Msg key={m.id} m={m} keep={keep} read={true} onOpen={() => !m.read && read([m.id])} onRemove={() => remove([m.id])} />))}</div>
          </details>}
        </Tile>
      </div>
    </>
  );
}
