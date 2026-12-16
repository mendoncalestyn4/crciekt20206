// The new Stats Pack website: your careers' numbers from the stats server, in the look you chose.
import "./fonts.css";
import "./styles.css";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router";
import { Inbox } from "./pages/Inbox";
import { Teams } from "./pages/Teams";
import { TeamVsTeam } from "./pages/TeamVsTeam";
import { Preview } from "./pages/Preview";
import { Planner } from "./pages/Planner";
import { Rivalries } from "./pages/Rivalries";
import { Competitions } from "./pages/Competitions";
import { Season } from "./pages/Season";
import { Review } from "./pages/Review";
import { Honours } from "./pages/Honours";
import { SeriesMarks } from "./pages/SeriesMarks";
import { HallOfFame, Rankings, Records, StatByStat } from "./pages/Leaders";
import { MyTeam } from "./pages/MyTeam";
import { PlayersHome, PlayerView } from "./pages/Players";
import { MatchesHome, MatchView } from "./pages/Matches";
import { Analytics, Insights } from "./pages/Insights";
import { Stories } from "./pages/Stories";
import { Compare } from "./pages/Compare";
import { TeamLeaders } from "./pages/TeamLeaders";
import { NotFound } from "./pages/Sections";
import { Fixtures } from "./pages/Fixtures";
import { DataCheck } from "./pages/DataCheck";
import { Settings } from "./pages/Settings";
import { StyleGuide } from "./pages/StyleGuide";
import { Shell } from "./shell/Shell";
import { watchForProblems } from "./problems";
import { LogoScale } from "./kit/base";

// Double- or triple-clicking anywhere never selects text (your request of 14 November: no blue highlight); dragging
// across text still selects it, so a name or a number can still be copied, and typing boxes work as usual.
document.addEventListener("mousedown", (e) => {
  const el = e.target as HTMLElement | null;
  if (e.detail > 1 && !el?.closest("input, textarea, select, [contenteditable]")) e.preventDefault();
}, true);

// a page sent before it's whole (stage 6: its first parts at once, the rest marked "working", server/progress.py) is
// asked for again until every part is in: every half second for the first five seconds, then every second, then every
// two (found 15 December: on a career still getting ready a page went on asking twice a second for minutes, each
// answer redrawing it)
const stillWorking = (data: unknown) => Array.isArray((data as { working?: unknown } | undefined)?.working);
export const askAgainIn = (asked: number) => (asked < 10 ? 500 : asked < 30 ? 1000 : 2000);
const queries = new QueryClient({ defaultOptions: { queries: { staleTime: 60_000, refetchOnWindowFocus: false,
  refetchInterval: (q) => (stillWorking(q.state.data) ? askAgainIn(q.state.dataUpdateCount) : false) } } });
watchForProblems(queries);
// a page counts as ready only when nothing it asked for is still on its way (ready.ts): a part of a page that arrives
// later (the player page's tiles) redraws its chart, so "ready" before then was too early; nor while a page is still
// filling in its parts
// (only what the page on screen asks for: a page left while it was still filling in is never asked again, so counting
// it kept every later page from being "ready" and fitted: found 16 December going from page to page)
window.fetchingNow = () => queries.isFetching() + queries.getQueryCache().findAll({ type: "active" }).filter((q) => stillWorking(q.state.data)).length;

// Charts measure their words before drawing them: the fonts are loaded first, or the measures would be the stand-in
// font's and labels would touch (as the mock-ups did it).
const FONTS = ["400 20px 'Bebas Neue'", "500 20px 'Space Grotesk'", "600 20px 'Space Grotesk'", "700 20px 'Space Grotesk'",
  "400 16px Inter", "500 16px Inter", "600 16px Inter", "700 16px Inter"];
await Promise.all(FONTS.map((f) => document.fonts.load(f))).catch(() => undefined);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queries}>
      <BrowserRouter>
        <Shell>
          <Routes>
            <Route path="/" element={<LogoScale k={1.75}><MyTeam /></LogoScale>} />
            <Route path="/leaders" element={<StatByStat />} />
            <Route path="/leaders/records" element={<Records />} />
            <Route path="/leaders/hall" element={<HallOfFame />} />
            <Route path="/leaders/rankings" element={<Rankings />} />
            <Route path="/leaders/:pick" element={<StatByStat />} />
            <Route path="/insights" element={<Insights />} />
            <Route path="/insights/analytics" element={<Analytics />} />
            <Route path="/teams" element={<LogoScale k={1.75}><Teams /></LogoScale>} />
            <Route path="/teams/vs" element={<LogoScale k={2.5}><TeamVsTeam /></LogoScale>} />
            <Route path="/teams/preview" element={<LogoScale k={1.75}><Preview /></LogoScale>} />
            <Route path="/teams/planner" element={<Planner />} />
            <Route path="/teams/rivalries" element={<Rivalries />} />
            <Route path="/teams/leaders" element={<LogoScale k={3}><TeamLeaders /></LogoScale>} />
            <Route path="/teams/:pick" element={<LogoScale k={1.75}><Teams /></LogoScale>} />
            <Route path="/seasons" element={<LogoScale k={1.75}><Competitions /></LogoScale>} />
            <Route path="/seasons/season" element={<Season />} />
            <Route path="/seasons/review" element={<Review />} />
            <Route path="/seasons/honours" element={<Honours />} />
            <Route path="/seasons/marks" element={<SeriesMarks />} />
            <Route path="/inbox" element={<Inbox />} />
            <Route path="/fixtures" element={<LogoScale k={2.5}><Fixtures /></LogoScale>} />
            <Route path="/players" element={<PlayersHome />} />
            <Route path="/players/stories" element={<Stories />} />
            <Route path="/players/compare" element={<Compare />} />
            <Route path="/players/:pick" element={<PlayerView />} />
            <Route path="/matches" element={<LogoScale k={2.5}><MatchesHome /></LogoScale>} />
            <Route path="/matches/:pick" element={<LogoScale k={1.25}><MatchView /></LogoScale>} />
            <Route path="/settings" element={<Settings />} />
            <Route path="/settings/data-check" element={<DataCheck />} />
            <Route path="/style-guide" element={<StyleGuide />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </Shell>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
