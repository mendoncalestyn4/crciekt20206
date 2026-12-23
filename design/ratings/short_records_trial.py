# short records at the top of a list: how much of a gap is real?  pairs, seasons that broke out, sides that lean on one player, home records, chases
import load, numpy as np, pandas as pd, warnings
warnings.filterwarnings("ignore")
c = load.career()
from ccstats import partnerships as PS, players as PL, teamdeep as TD, insights as IN, teamplay as TP
from ccstats.stats import KIND, Scope, player_tables, bars_for
rng = np.random.default_rng(2)
def pull(a, n, b, k):   # variance between, from two halves: how many of these at the usual must be added so the first half says the second best
    best = min(((np.mean((a * n / (n + q) - b) ** 2), q) for q in (0, 1, 2, 3, 5, 8, 12, 20, 30, 50, 80, 120, 200, 400)), key=lambda t: t[0]); return best[1]
print("partnerships (chemistry):")
for sec in ("Tests", "ODIs", "T20Is"):
    ids = c.matches[c.matches.section == sec].match_id; s = PS.stands(c, ids); s = s[s.known]; e = s.wicket.map(s.groupby("wicket").runs.mean()); s = s.assign(pair=[" & ".join(sorted(t)) for t in zip(s.batter1, s.batter2)], d=s.runs / e - 1, h=rng.random(len(s)) < .5)
    g = s.groupby(["pair", "team", "h"]).d.agg(["mean", "size"]).unstack("h").dropna(); a, n, b = g[("mean", True)].to_numpy(), g[("size", True)].to_numpy(), g[("mean", False)].to_numpy()
    top = TD.chemistry(c, ids).head(5); print(f"  {sec}: stands to add {pull(a, n, b, 0)} ({len(g)} pairs); top now: " + "; ".join(f"{r.pair} {r.chemistry:+.0f}% from {r.stands}" for r in top.itertuples()))
print("breakouts:")
for sec, ss in (("ODIs", "2035"), ("T20Is", "2034"), ("Tests", "2033"), ("Syed Mushtaq Ali Trophy", "2030")):
    seasons = sorted(c.matches[c.matches.section == sec].season.unique()); se = next((x for x in seasons if ss in str(x)), seasons[-1])
    bat, bowl = IN.breakouts(c, sec, se); print(f"  {sec} {se}: " + "; ".join(f"{r.player} {r.jump:+.1f} ({int(r.now_innings)} now, {int(r.before_innings)} before)" for r in bat.head(4).itertuples()))
    # does a season's jump hold the season after?
R = []
for sec in ("Tests", "ODIs", "T20Is"):
    seasons = sorted(c.matches[c.matches.section == sec].season.unique()); T = {s: player_tables(c, Scope(sections=[sec], seasons=[s]))[0].set_index("player")[["innings", "runs_above_average"]] for s in seasons}
    for x, y, z in zip(seasons, seasons[1:], seasons[2:]):
        j = T[x].join(T[y], rsuffix="1", how="inner").join(T[z], rsuffix="2", how="inner"); j = j[(j.innings >= 5) & (j.innings1 >= 5) & (j.innings2 >= 5)]
        R.append(pd.DataFrame(dict(sec=sec, was=j.runs_above_average / j.innings, now=j.runs_above_average1 / j.innings1, nxt=j.runs_above_average2 / j.innings2, n=j.innings1, n0=j.innings)))
R = pd.concat(R)
for sec, g in R.groupby("sec"):
    up = g[(g.now - g.was) > (g.now - g.was).quantile(.9)]; X = np.column_stack([np.ones(len(g)), g.was, g.now]); bt = np.linalg.lstsq(X, g.nxt, rcond=None)[0]
    print(f"  {sec}: the top tenth of jumps rose {(up.now - up.was).mean():.1f} an innings; the season after they were {(up.nxt - up.was).mean():+.1f} on where they started, so {((up.nxt - up.was).mean() / (up.now - up.was).mean()):.0%} of it held")
print("leaning on one player (win % when they fire, less when they don't):")
for sec in ("Tests", "ODIs", "T20Is"):
    ids = c.matches[c.matches.section == sec].match_id.to_numpy(); pick = rng.random(len(ids)) < .5; a, b = PL.dependence(c, ids[pick]), PL.dependence(c, ids[~pick])
    full = PL.dependence(c, ids); print(f"  {sec}: the first half's top names in the second half's: {len(set(zip(a.team, a.player)) & set(zip(b.team, b.player)))} of {len(a)}; top now: " + "; ".join(f"{r.team} {r.player} +{r.gap:.0f} (fired {r.fired} of {r.games})" for r in full.head(4).itertuples()))
print("home records (fortress):")
for sec in ("Tests", "ODIs", "T20Is", "Syed Mushtaq Ali Trophy", "Ranji Trophy"):
    f = TD.fortress(c, c.matches[c.matches.section == sec].match_id); print(f"  {sec}: " + "; ".join(f"{r.team} {r.win_pct:.0f}% ({r.won}-{r.lost})" for r in f.head(5).itertuples()), "average", round(f.attrs["average"]))
print("the toss: how often 'a clear edge' would be said by luck alone")
for n in (20, 30, 50, 100):
    x = rng.binomial(n, .5, 20000) / n * 100; print(f"  {n} games: {np.mean(np.abs(x - 50) >= 10):.0%} of fair competitions get 'a clear edge', {np.mean((np.abs(x - 50) >= 4)):.0%} at least 'a slight edge'")
