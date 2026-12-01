"""Deep test step 6d: every league table on the save (every competition and season) against a fresh count from the
results and innings, by each competition's printed rule: played, won, lost, points; and in limited overs the net run
rate wherever no game of that season was shortened by rain (a shortened game's allowed overs and par score aren't on
the cards, so those seasons' net run rates are left to the site's own checks).
python -I deep6d.py <save folder>"""
import sys, pickle
sys.path[:0] = ["/home/user/crciekt20206"]
from pathlib import Path
c = pickle.load(open(Path(sys.argv[1]) / "career.pickle", "rb")); c.count_fielding = False
from server import comppage as CP
m, inn = c.matches, c.innings
LIMITED = {"T20", "T20I", "ODI", "List A", "The Hundred"}
QUOTA = {"T20": 120, "T20I": 120, "ODI": 300, "List A": 300, "The Hundred": 100}
probs, checked, nrr_checked = [], 0, 0

def lead_side(mid):
    """Ranji: the side ahead on first innings, '' when not decided (the side batting second neither passed the total nor
    finished its innings)"""
    g = inn[inn.match_id == mid].sort_values("innings_no")
    firsts = g[g.team_innings == 1]
    if len(firsts) < 2:
        return ""
    a, b = firsts.iloc[0], firsts.iloc[1]
    if b.runs > a.runs:
        return b.team
    if b.all_out or b.declared:
        return a.team if a.runs > b.runs else ""
    return ""

for (ev, season), g in m.groupby(["event", "season"]):
    d = CP.page(c, {"event": ev, "season": str(season)}, [])
    lg = d.get("league") or {}
    if not lg or "every team" in lg.get("title", "").lower():
        continue          # a bilateral record, not a league
    league = g[~g.knockout]
    fmt = league.format.iloc[0] if len(league) else ""
    rain_season = league.rain.astype(bool).any()
    for grp in lg.get("groups", []):
        cols = grp["cols"]
        if "P" not in cols:
            continue
        for row in grp["rows"]:
            team = str(row[cols.index("Team")]).replace("🏆 ", "").strip()
            mine = league[(league.home == team) | (league.away == team)]
            so = (mine.result_type == "tie") & (mine.tiebreak_winner != "") & mine.format.isin(LIMITED)
            won = int((mine.winner == team).sum() + (so & (mine.tiebreak_winner == team)).sum())
            lost = int(((mine.winner != team) & (mine.winner != "")).sum() + (so & (mine.tiebreak_winner != team)).sum())
            ties = int(((mine.result_type == "tie") & ~so).sum())
            nr = int((mine.result_type == "no result").sum())
            draws = int((mine.result_type == "draw").sum())
            if fmt in LIMITED:
                pts = 2 * won + ties + nr
            elif ev == "County Championship":
                pts = 16 * won + 8 * (draws + ties + nr)
            elif ev == "Ranji Trophy":
                pts = 0
                for r in mine.itertuples():
                    if r.winner == team:
                        pts += 7 if (r.innings_win or r.margin_wickets == 10) else 6
                    elif r.result_type == "draw":
                        pts += 3 if lead_side(r.match_id) == team else 1
                    elif r.result_type == "tie":
                        pts += 3
                    elif r.result_type == "no result":
                        pts += 1
            else:
                pts = None
            got = {k: int(row[cols.index(k)]) for k in ("P", "W", "L") if k in cols}
            exp = {"P": len(mine), "W": won, "L": lost}
            if got != {k: exp[k] for k in got}:
                probs.append(f"{ev} {season} · {team}: page {got} v count {exp}")
            if pts is not None and "Pts" in cols and int(float(row[cols.index("Pts")])) != pts:
                probs.append(f"{ev} {season} · {team}: page {row[cols.index('Pts')]} points v count {pts}")
            if fmt in LIMITED and not rain_season and "NRR" in cols and row[cols.index("NRR")] not in ("–", ""):
                f_r = f_b = a_r = a_b = 0
                for r in mine[mine.result_type != "no result"].itertuples():
                    for x in inn[inn.match_id == r.match_id].itertuples():
                        balls = QUOTA[r.format] if x.all_out else x.balls
                        if x.team == team:
                            f_r += x.runs; f_b += balls
                        else:
                            a_r += x.runs; a_b += balls
                if f_b and a_b:
                    nrr = f_r / f_b * 6 - a_r / a_b * 6
                    if abs(float(row[cols.index("NRR")]) - nrr) > 0.0015:
                        probs.append(f"{ev} {season} · {team}: page NRR {row[cols.index('NRR')]} v count {nrr:+.3f}")
                    nrr_checked += 1
            checked += 1
print(f"{checked} league rows checked ({nrr_checked} net run rates); {len(probs)} differ"); print("\n".join(probs[:80]))
