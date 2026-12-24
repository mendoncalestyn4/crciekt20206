// The five ways to be out, each as a little picture (charts 23A and 23D): the ball in the hands, the stumps hit, the pad in
// front, the run-out, the gloves behind. Things, never players (the owner: no player art).
export const WAY: Record<string, { name: string; c: string }> = {
  caught: { name: "Caught", c: "#2a78d6" }, bowled: { name: "Bowled", c: "#c0453f" }, lbw: { name: "Lbw", c: "#c06a16" }, "run out": { name: "Run out", c: "#7455c0" }, stumped: { name: "Stumped", c: "#1f8577" } };
export const wayOf = (w: string) => WAY[w] ?? { name: w ? w[0]!.toUpperCase() + w.slice(1) : "Other", c: "#66758f" };

const Ball = ({ x, y, r }: { x: number; y: number; r: number }) => (
  <g><circle cx={x} cy={y} r={r} fill="#b3392f" /><path d={`M ${x - r * 0.3} ${y - r * 0.92} Q ${x + r * 0.35} ${y} ${x - r * 0.3} ${y + r * 0.92}`} fill="none" stroke="#fff" strokeWidth={Math.max(1.4, r * 0.11)} opacity=".85" /></g>);
const Stump = ({ x, y = 62, h, turn = 0 }: { x: number; y?: number; h: number; turn?: number }) => (
  <rect x={x - 4.5} y={y - h} width="9" height={h} rx="4" fill="#d8b06a" stroke="#9c7430" transform={`rotate(${turn} ${x} ${y})`} />);
const Gone = ({ d }: { d: [number, number, number, number][] }) => <>{d.map(([a, b, c, e], i) => <line key={i} x1={a} y1={b} x2={c} y2={e} stroke="#a9b4c8" strokeWidth="3" strokeLinecap="round" />)}</>;

const PICTURE: Record<string, React.ReactNode> = {
  caught: <><path d="M -58 6 C -52 50 -24 62 0 62 C 24 62 52 50 58 6 C 44 28 24 34 0 34 C -24 34 -44 28 -58 6 Z" fill="#e8bd95" stroke="#b98357" strokeWidth="2" /><Ball x={0} y={8} r={22} />
    <Gone d={[[-16, -58, -13, -26], [0, -58, 0, -26], [16, -58, 13, -26]]} /></>,
  bowled: <><Stump x={-28} h={100} turn={-9} /><Stump x={0} h={100} turn={17} /><Stump x={34} h={100} /><rect x="-38" y="-60" width="32" height="7" rx="3" fill="#b98a3e" transform="rotate(-28 -20 -56)" />
    <rect x="22" y="-62" width="32" height="7" rx="3" fill="#b98a3e" transform="rotate(34 38 -58)" /><Ball x={-8} y={22} r={17} /></>,
  lbw: <><Stump x={34} h={94} /><Stump x={50} h={94} /><Stump x={66} h={94} /><path d="M -38 -52 Q -14 -60 -8 -48 L -2 40 Q 20 44 22 60 H -36 Q -46 0 -38 -52 Z" fill="#f7f9fd" stroke="#8794b0" strokeWidth="2.5" />
    {[-30, -10, 10].map((q) => <line key={q} x1="-38" y1={q} x2="-6" y2={q} stroke="#8794b0" strokeWidth="2" />)}<Ball x={-58} y={-6} r={15} /><line x1="-40" y1="-4" x2="62" y2="14" stroke="#c0453f" strokeWidth="3" strokeDasharray="6 6" /></>,
  "run out": <><line x1="-66" y1="62" x2="66" y2="62" stroke="#c9d2e2" strokeWidth="6" /><Stump x={34} y={58} h={86} turn={12} /><Stump x={52} y={58} h={86} turn={22} />
    <g transform="rotate(-24 -30 30)"><rect x="-74" y="22" width="74" height="17" rx="6" fill="#e2bd78" stroke="#a87c38" strokeWidth="1.5" /><rect x="-104" y="26" width="34" height="8" rx="4" fill="#3a4a68" /></g>
    <Gone d={[[-96, -30, -62, -30], [-82, -16, -48, -16], [-68, -2, -34, -2]]} /></>,
  stumped: <><Stump x={26} h={92} turn={10} /><Stump x={44} h={92} /><path d="M -50 -6 q 4 -34 16 -34 q 8 0 9 14 q 4 -20 15 -18 q 9 2 8 20 q 6 -14 14 -8 q 7 6 0 26 q -8 30 -34 30 q -26 0 -28 -30 Z" fill="#2f9c8c" stroke="#1f6d62" strokeWidth="2.5" />
    <Ball x={-12} y={8} r={13} /></>,
};
export function WayPic({ way, px = 120 }: { way: string; px?: number }) {
  return <svg className="wayp" viewBox="-110 -76 220 152" style={{ height: px }} aria-hidden>{PICTURE[way] ?? <Ball x={0} y={0} r={26} />}</svg>;
}
