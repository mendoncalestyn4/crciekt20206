// The Matches section's pieces: the best games and your notes on a match (its charts are in kit/matchcharts.tsx).
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { post, type BestGame } from "../api";
import { ab, dayY, f1, ord } from "../format";
import { Logo, Name } from "./base";

/** The best games: the rating, the match with both badges, when, and why. */
export function BestTable({ rows, showSection, keep }: { rows: BestGame[]; showSection: boolean; keep: string }) {
  return (
    <table className="c best"><thead><tr><th className="r">Rating</th><th>Match</th><th>When</th><th>Why</th></tr></thead>
      <tbody>{rows.map((r) => (
        <tr key={r.id}>
          <td className="r"><Link to={`/matches/${r.id}${keep}`} className="rate">{f1(r.rating)}</Link>
            <div className="how">{ord(r.rank)} of {r.of}</div></td>
          <td><Link to={`/matches/${r.id}${keep}`} className="cell" style={{ textDecoration: "none" }}>
            {/* (a side with no picture keeps the picture's room, so the names centre: found with a match where only one side has one) */}
            <Logo team={r.home} size={44} room={[r.home, r.away]} /><Name p={`${ab(r.home)} v ${ab(r.away)}`} px={22} /><Logo team={r.away} size={44} room={[r.home, r.away]} /></Link>
            <div className="how">{r.result}</div></td>
          <td><span className="row2" style={{ gap: 8 }}><span className="cslot"><Logo comp={r.event} size={40} /></span><span><span className="tn dimn" style={{ whiteSpace: "nowrap" }}>{dayY(r.date)}</span>
            <div className="how" style={{ whiteSpace: "nowrap" }}>{showSection ? r.name : r.name === r.section ? "" : r.name}</div></span></span></td>
          <td><span className="why">{r.why}</span></td></tr>))}</tbody></table>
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
