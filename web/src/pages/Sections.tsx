// A page for an address that leads nowhere (every section is built: the "coming here" pages went at the switch-over).
import { Tile } from "../kit/base";
import { useReady } from "../ready";
import { Head } from "../shell/Shell";

export function NotFound() {
  useReady(true);
  return (
    <>
      <Head title="Not found" crumb="There's no page here" />
      <div className="grid"><Tile span={12} title="Try the rail on the left, or search (Ctrl K)"><div className="plain">The address may be old or mistyped.</div></Tile></div>
    </>
  );
}
