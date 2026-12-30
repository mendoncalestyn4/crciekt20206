// The five ways to be out, each as a little picture (charts 23A and 23D): the ball in the hands, the stumps hit, the pad in
// front, the run-out, the gloves behind. Things, never players (the owner: no player art). Drawn since 30 December by the site's own symbols (Set 3).
import { Sym } from "./sym";

export const WAY: Record<string, { name: string; c: string }> = {
  caught: { name: "Caught", c: "#2872cb" }, bowled: { name: "Bowled", c: "#c0453f" }, lbw: { name: "Lbw", c: "#ad5f13" }, "run out": { name: "Run out", c: "#7455c0" }, stumped: { name: "Stumped", c: "#1f8577" } };
export const wayOf = (w: string) => WAY[w] ?? { name: w ? w[0]!.toUpperCase() + w.slice(1) : "Other", c: "#66758f" };

export function WayPic({ way, px = 120 }: { way: string; px?: number }) { return <Sym s={way in WAY ? way : "ball"} px={px} className="wayp" />; }
