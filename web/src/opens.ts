// What makes a name open the player menu (shell/PlayerMenu.tsx), wherever it is drawn: a click, and Tab with Enter just the same. The one place that
// writes data-player, so no name can be reached with the mouse only (25 December: those on a match's two boards and inside its charts were).
export const opens = (player: string) => ({ "data-player": player, role: "button", tabIndex: 0 }) as const;
