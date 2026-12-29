// The team talk (41D, the owner's pick of 23 December, design/chart-ideas/README.md): the dressing-room board with what to do about a side.
// Every number and every line comes from the server (server/previewpage.py _team_talk); this only draws it.
import type { TeamTalkT } from "../api";
import { ord, onUsual } from "../format";
import { Name, PName } from "./base";

const Line = () => <svg className="tt-u" viewBox="0 0 280 12" preserveAspectRatio="none" aria-hidden><path d="M2 5 Q 140 12 278 3" /></svg>;
const Ring = () => <svg className="tt-o" viewBox="0 0 350 62" preserveAspectRatio="none" aria-hidden><path d="M28 6 L 316 2 Q 346 3 348 30 Q 346 57 314 58 L 30 60 Q 2 58 2 34 Q 2 24 6 18" /></svg>;

export function TeamTalk({ t }: { t: TeamTalkT }) {
  const runs = Math.max(1, ...t.batters.map((b) => b.runs)), wk = Math.max(1, ...t.bowlers.map((b) => b.wickets)), far = Math.max(10, ...t.stands.map((s) => Math.abs(s.value)));
  const Bar = ({ w, v, on, note }: { w: number; v: string; on: boolean; note: string }) => <span className={`tt-b${on ? " on" : ""}`} title={note}><i style={{ width: `calc((100% - 62px) * ${Math.max(0.02, w)})` }} /><b className="nm">{v}</b></span>;
  return (
    <div data-chart className="talk"><div className="talk-in">
      <div className="tt-c k-bat"><span className="pn tt-h">1. Get them early</span><Line /><small>runs in the last ten matches</small>
        {t.batters.map((b, i) => <div className="tt-r" key={b.player}><span><PName p={b.player} px={22} /><small>{b.said}</small></span><Bar w={b.runs / runs} v={String(b.runs)} on={i < 2} note={b.note} /></div>)}{!t.batters.length && <p>No innings here yet.</p>}</div>
      <div className="tt-c k-bowl"><span className="pn tt-h">2. Be careful</span><Line /><small>wickets in the last ten matches</small>
        {t.bowlers.map((b, i) => <div className="tt-r" key={b.player}><span><PName p={b.player} px={22} /><small>{b.said}</small></span><Bar w={b.wickets / wk} v={String(b.wickets)} on={i < 2} note={b.note} /></div>)}{!t.bowlers.length && <p>No wickets here yet.</p>}</div>
      <div className="tt-c k-stand"><span className="pn tt-h">3. Then squeeze</span><Line /><small>their average stand against other sides’</small>
        {t.stands.map((s) => <div className={`tt-r${s.wicket === t.worst ? " ring" : ""}`} key={s.wicket}>{s.wicket === t.worst && <Ring />}<span><Name p={`${ord(s.wicket)} wicket`} px={22} /><small>{s.said}</small></span>
          <Bar w={Math.abs(s.value) / far} v={onUsual(s.value)} on={s.wicket === t.worst} note={`${s.said}, from ${s.note}`} /></div>)}{!t.stands.length && <p>Not enough stands here yet.</p>}</div>
      <div className="tt-so"><b className="pn">So</b><svg viewBox="0 0 46 20" width="46" height="20" aria-hidden><path d="M2 10 H 42 M 32 2 L 43 10 L 32 18" /></svg>{t.so.map((s) => <span key={s.k} className={`pn k-${s.k}`}>{s.text}</span>)}</div></div>
      <div className="tt-pens" aria-hidden><i /><i /><i /></div></div>
  );
}
