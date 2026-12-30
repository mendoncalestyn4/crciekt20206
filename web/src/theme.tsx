// Your team's colours on every page: the server's colour tokens (server/theme.py) as CSS variables, and the same
// tokens for the charts.
import { createContext, useContext, useLayoutEffect, type ReactNode } from "react";
import type { Theme } from "./api";

const ThemeContext = createContext<Theme | null>(null);

export function useTheme(): Theme {
  const t = useContext(ThemeContext);
  if (!t) throw new Error("useTheme outside ThemeProvider");
  return t;
}

/** A mark's colour as words: the same colour, deep or light enough to be read (server/theme.py); any other colour as it is. */
export const asWords = (t: Theme, c: string): string => ({ [t.win]: t.win_t, [t.loss]: t.loss_t, [t.blue]: t.blue_t, [t.orange]: t.orange_t, [t.warm]: t.warm_t, [t.grey]: t.grey_t, [t.gold]: t.gold_t, [t.led]: t.led })[c] ?? c;

export function ThemeProvider({ theme, children }: { theme: Theme; children: ReactNode }) {
  useLayoutEffect(() => {
    const s = document.documentElement.style;
    for (const [k, v] of Object.entries(theme)) if (typeof v === "string") s.setProperty(`--${k.replace(/_/g, "-")}`, v);
    s.setProperty("--line1", theme.line[0]);
    s.setProperty("--line2", theme.line[1]);
    document.body.classList.toggle("glow", theme.glow);
    document.body.classList.toggle("light", !theme.dark);
  }, [theme]);
  return <ThemeContext.Provider value={theme}>{children}</ThemeContext.Provider>;
}
