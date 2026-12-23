// The Matches section's pieces: the best games and your notes on a match (its charts are in kit/matchcharts.tsx).
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { post, type BestGame } from "../api";
import { ab, dayY, f1, ord } from "../format";
import { Logo } from "./base";
import { Even, widest } from "./even";
import { ROW } from "./sizes";

/** The best games: the rating, the match on one line between its badges with the result under it, when and in what, and why. */
export function BestTable({ rows, showSection, keep }: { rows: BestGame[]; showSection: boolean; keep: string }) {
  // (every row's two short names take the widest one's room, so the badges stand in straight lines down the page)
  const home = widest(rows.map((r) => ab(r.home)), "Bebas Neue"), away = widest(rows.map((r) => ab(r.away)), "Bebas Neue");
  const where = (r: BestGame) => (showSection ? r.name : r.name === r.section ? "" : r.name);
  return (
    <table className="c best"><thead><tr><th className="r">Rating</th><th>Match</th><th className="lead">When</th><th className="lead">Why</th></tr></thead>
      <tbody>{rows.map((r) => (
        <tr key={r.id}>
          <td className="r"><Link to={`/matches/${r.id}${keep}`} className="rate">{f1(r.rating)}</Link>
            <div className="how">{ord(r.rank)} of {r.of.toLocaleString("en-GB")}</div></td>
          <td><Link to={`/matches/${r.id}${keep}`} className="bgm" title="Open the match">
            <Logo team={r.home} size={ROW} fallback /><Even w={home} className="pn end"><span>{ab(r.home)}</span></Even><i>v</i>
            <Even w={away} className="pn"><span>{ab(r.away)}</span></Even><Logo team={r.away} size={ROW} fallback /></Link>
            <div className="how">{r.result}</div></td>
          <td className="lead"><span className="tn dimn">{dayY(r.date)}</span>{where(r) && <div className="how bgw"><Logo comp={r.event} size={ROW} />{where(r)}</div>}</td>
          <td className="lead"><span className="why">{r.why.charAt(0).toUpperCase() + r.why.slice(1)}</span></td></tr>))}</tbody></table>
  );
}

/** Your note on a match: saved with the career on this PC (the old site shows the same notes). */
export function NoteBox({ mid, note }: { mid: string; note: string }) {
  const qc = useQueryClient();
  const [text, setText] = useState(note);
  const [said, setSaid] = useState("");
  const save = useMutation({
    mutationFn: () => post<{ note: string; saved: boolean }>("/api/notes", { match: mid, text }),
    onSuccess: (r) => { setSaid(r.saved ? "Note saved" : "Note removed"); void qc.invalidateQueries({ queryKey: ["match", mid] }); },
    onError: (e) => setSaid(`Not saved: ${String(e)}`),
  });
  return (
    <div className="notebox">
      <textarea value={text} onChange={(e) => { setText(e.target.value); setSaid(""); }} rows={4} maxLength={5000}
        placeholder="e.g. rested Bumrah, regretted it · went spin-heavy on a turner" aria-label="Your notes on this match" />
      <div className="field"><button className="btn" onClick={() => save.mutate()} disabled={save.isPending || text.trim() === note.trim()}>Save note</button>
        {said && <span className="saved">📝 {said}</span>}</div>
      <div className="note">Saved with this career on this PC. Your notes also show on My team.</div>
    </div>
  );
}
