# tags, hall of fame, margins, team form grades: how many get each, and does the word fit?
import load, numpy as np, pandas as pd, warnings, collections
warnings.filterwarnings("ignore")
c = load.career()
import wc2
from ccstats import tags as TG, hall as H, teamdeep as TD, teamplay as TP
from ccstats.stats import KIND, bars_for
from ccstats.whatfor import jobs
for sec in ("Tests", "ODIs", "T20Is", "Ranji Trophy"):
    m = c.matches[c.matches.section == sec]; ids = m.match_id; kind = KIND[m.format.iloc[0]]; j = jobs(c, sec)
    b = c.batting[c.batting.match_id.isin(ids)]; n = b.groupby("player").match_id.nunique(); reg = n[n >= (15 if kind != "multi" else 12)].index; cnt = collections.Counter(); jobn = collections.Counter(j.get(p, "both") for p in reg)
    for p in list(reg)[:160]:
        for t in TG.player_tags(c, ids, p, kind, j.get(p, "both")): cnt[t["tag"]] += 1
    k = min(160, len(reg)); print(f"{sec}: of {k} regulars ({dict(jobn)}): " + ", ".join(f"{a} {v / k:.0%}" for a, v in cnt.most_common()))
try:
    import inspect; print([n for n, f in inspect.getmembers(H, inspect.isfunction)][:30])
except Exception as e: print(e)
# margins: how sure was the win at the last wicket (the new chance), by the word used today
M = wc2.Model(c); inn = {k: g for k, g in c.innings.sort_values("innings_no").groupby("match_id")}
fow = {k: g.sort_values("wicket").score.tolist() for k, g in c.fow.groupby(["match_id", "innings_no"])}
rows = []
for sec in ("Tests", "ODIs", "T20Is", "Syed Mushtaq Ali Trophy"):
    for q in c.matches[(c.matches.section == sec) & (c.matches.winner != "") & ~c.matches.rain].itertuples():
        g = inn.get(q.match_id); kind = KIND[q.format]
        if g is None or (kind != "multi" and len(g) != 2): continue
        ii = [(i.team, int(i.runs), int(i.balls), fow.get((q.match_id, i.innings_no), [])) for i in g.itertuples()]
        l = M.line(kind, q.section, q.format, ii); p = l.share if q.winner == ii[0][0] else 1 - l.share; left = wc2.QUOTA[q.format] - ii[-1][2] if kind != "multi" else np.nan
        rows.append((sec, kind, TD.margin_class(q, kind), q.margin_wickets, q.margin_runs, left, p.mean(), p.tail(4).mean(), q.result))
d = pd.DataFrame(rows, columns="sec kind word wkts runs left mean end result".split())
print(d.groupby(["kind", "word"]).agg(n=("mean", "size"), chance_through_the_match=("mean", "mean"), near_the_end=("end", "mean")).round(2).to_string())
x = d[(d.kind != "multi") & d.wkts.notna()]
print("won with 6 balls or fewer left:", x[x.left <= 6].groupby(["kind", "word"]).size().to_dict()); print("won by 5 to 7 wickets with 30+ balls (T20) or 90+ (one-day) left:", x[(x.left >= x.kind.map({"t20": 30, "one": 90})) & x.wkts.between(5, 7)].groupby(["kind", "word"]).size().to_dict())
# the form grade over several days: draws
for sec in ("Tests", "Ranji Trophy", "County Championship · Division 1", "Sheffield Shield", "ODIs", "T20Is"):
    g = TP.games(c, c.matches[c.matches.section == sec].match_id); r = []
    for t, x in g.groupby("team"):
        o = x.sort_values("date").outcome.tolist()
        for i in range(5, len(o), 5): r.append(o[i-5:i].count("W"))
    r = np.array(r); print(f"form grades {sec}: " + ", ".join(f"{a} {np.mean(np.isin(r, k)):.0%}" for a, k in (("A", (4, 5)), ("B", (3,)), ("C", (2,)), ("D", (1,)), ("E", (0,)))), f"| draws {np.mean(g.outcome == 'D'):.0%}")
