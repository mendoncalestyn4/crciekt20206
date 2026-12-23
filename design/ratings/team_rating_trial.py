# the size of a win: by the margin, by the balls left too, or by how much of the match the winners were on top
src = open("/tmp/claude-0/-home-user-crciekt20206/db8ebe3d-6d6c-58e2-9ecc-4739d2cc52d6/scratchpad/r9/rate/t3.py").read().split('show("now: K20/32", run())')[0]
exec(src)
import wc2; M = wc2.Model(c)
inn2 = {k: g for k, g in c.innings.sort_values("innings_no").groupby("match_id")}; fow = {k: g.sort_values("wicket").score.tolist() for k, g in c.fow.groupby(["match_id", "innings_no"])}
bal = {k: int(g.balls.iloc[-1]) for k, g in inn2.items()}
base = m.mg.copy()
show("now", run())
show("margin", run(mov=.7, k_new=2, new_n=20))
def withballs(r):
    x = margin(r)
    if r.kind != "multi" and pd.notna(r.margin_wickets) and r.winner and not r.rain and r.format in wc2.QUOTA:
        left = max(wc2.QUOTA[r.format] - bal.get(r.match_id, 0), 0) / wc2.QUOTA[r.format]; x = min(2.0, r.margin_wickets / 10 + left * 4)
    return x
m["mg"] = [withballs(r) for r in m.itertuples()]; print("  middle", m[m.winner != ""].groupby("kind").mg.median().round(2).to_dict())
for mv in (.4, .6, .8): show(f"margin with the balls left {mv}", run(mov=mv, k_new=2, new_n=20))
tops = {}
for r in m.itertuples():
    g = inn2.get(r.match_id)
    if g is None or not r.winner or r.rain: continue
    try: l = M.line(r.kind, r.section, r.format, [(i.team, int(i.runs), int(i.balls), fow.get((r.match_id, i.innings_no), [])) for i in g.itertuples()])
    except Exception: continue
    tops[r.match_id] = float((l.share if r.winner == g.team.iloc[0] else 1 - l.share).mean())
m["mg"] = [np.clip((tops.get(i, .64) - .35) / .29 * .6 / .6 * .6, 0, 2) if w else .6 for i, w in zip(m.match_id, m.winner)]; print("  middle", m[m.winner != ""].groupby("kind").mg.median().round(2).to_dict())
for mv in (.6, 1.0, 1.4): show(f"on top through the match {mv}", run(mov=mv, k_new=2, new_n=20))
m["mg"] = (base + m.mg) / 2
for mv in (.6, 1.0): show(f"both {mv}", run(mov=mv, k_new=2, new_n=20))
