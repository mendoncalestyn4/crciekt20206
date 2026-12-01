"""Deep test step 6e: the Inbox's messages for several teams, their figures counted again from the cards: each
milestone's runs or wickets to go, each result's wins and losses, each series score, and each "knocking on the door"
player's runs, innings and average (or wickets and average) in the last two seasons. python -I deep6e.py <save>"""
import sys, pickle, re
sys.path[:0] = ["/home/user/crciekt20206"]
from pathlib import Path
c = pickle.load(open(Path(sys.argv[1]) / "career.pickle", "rb")); c.count_fielding = False
from ccstats import depth as DP
m, bat, bowl = c.matches, c.batting, c.bowling
probs, checked = [], 0
SEC = {"T20Is": "T20Is", "ODIs": "ODIs", "Tests": "Tests"}
for team in ("England", "India", "Australia", "Pakistan", "Gujarat Titans", "Titans", "Mumbai Indians", "Sri Lanka"):
    for msg in DP.inbox(c, team):
        k, title, body = msg["kind"], msg["title"], msg["body"]
        if k == "milestone":
            mm = re.match(r"(.+) needs (\d+) for ([\d,]+) (runs|wickets|wkts|matches)", title)
            sec = re.search(r"in (.+?):", body).group(1)
            p, need, target, what = mm.group(1), int(mm.group(2)), int(mm.group(3).replace(",", "")), mm.group(4)
            ids = set(m[m.section == sec].match_id)
            if what == "matches":   # every match played, batted or bowled in it or not
                have = len(set(bat[bat.match_id.isin(ids) & (bat.player == p)].match_id)
                           | set(bowl[bowl.match_id.isin(ids) & (bowl.player == p)].match_id))
            else:
                have = (bat[bat.match_id.isin(ids) & (bat.player == p)].runs.sum() if what == "runs"
                        else bowl[bowl.match_id.isin(ids) & (bowl.player == p)].wickets.sum())
            if target - have != need:
                probs.append(f"{team} · {title}: has {have}, so {target - have} to go")
            checked += 1
        elif k == "result" and re.search(r"(\d+) won, (\d+) lost", title):
            ev, season = re.match(r"(.+) (\d{4}(?:/\d+)?):", title).groups()
            g = m[(m.event == ev) & (m.season.astype(str) == season) & ((m.home == team) | (m.away == team))]
            w, l = map(int, re.search(r"(\d+) won, (\d+) lost", title).groups())
            # (a tie stays a tie here, super over or not, as the message lists ties apart: "1 tied")
            got = (int((g.winner == team).sum()), int(((g.winner != team) & (g.winner != "")).sum()))
            if got != (w, l):
                probs.append(f"{team} · {title}: the cards give {got}")
            checked += 1
        elif k == "result" and title.startswith("Series"):
            mm = re.match(r"Series (won|lost|drawn|level) (\d+)–(\d+) v (.+?)(?: \(|$)", title)
            if not mm:
                continue
            opp, a, b = mm.group(4), int(mm.group(2)), int(mm.group(3))
            fmt = re.search(r"\d+ (Tests?|ODIs?|T20Is?)", body)
            sec = {"Test": "Tests", "ODI": "ODIs", "T20I": "T20Is"}[fmt.group(1).rstrip("s")] if fmt else ""
            g = m[(m.series_id != "") & (m.section == sec) & (((m.home == team) & (m.away == opp)) | ((m.home == opp) & (m.away == team)))]
            g = g[g.date <= msg["date"]]
            last = g[g.series_id == g.sort_values(["date", "match_id"]).series_id.iloc[-1]] if len(g) else g
            mine, theirs = int((last.winner == team).sum()), int((last.winner == opp).sum())
            want = (a, b) if mm.group(1) != "lost" else (a, b)
            if (mine, theirs) != want:
                probs.append(f"{team} · {title}: the cards give {mine}–{theirs}")
            checked += 1
        elif k == "knocking" or (k == "struggling" and " in the last two seasons" in body):
            # the player's figures over the feeder competitions' last two seasons each, every team together
            from ccstats import scouting as SC
            sec = msg["section"]
            if k == "knocking":
                p = re.match(r"(.+) is knocking", title).group(1)
                fig = body
            else:
                mm = re.search(r"\. ([^.]+?) \(([^)]+)\): ([^.]+?) in the last two seasons", body)
                if not mm:
                    continue
                p, fig = mm.group(1), mm.group(3)
            ids = set()
            for f in SC.feeders(c, team, sec):
                fm = m[m.section == f]
                order = fm.sort_values(["date", "match_id"]).season.astype(str)
                last2 = list(dict.fromkeys(order[::-1]))[:2]
                ids |= set(fm[fm.season.astype(str).isin(last2)].match_id)
            mr = re.match(r"([\d,]+) runs in (\d+) innings at ([\d.]+)", fig)
            mw = re.match(r"(\d+) wkts at ([\d.]+)", fig)
            if mr:
                bb = bat[bat.match_id.isin(ids) & (bat.player == p) & bat.did_bat]
                ok = (int(bb.runs.sum()), len(bb)) == (int(mr.group(1).replace(",", "")), int(mr.group(2))) and \
                    bb.out.sum() and abs(bb.runs.sum() / bb.out.sum() - float(mr.group(3))) < 0.051
                got = f"{int(bb.runs.sum())} runs in {len(bb)} innings"
            elif mw:
                ww = bowl[bowl.match_id.isin(ids) & (bowl.player == p) & (bowl.balls > 0)]
                ok = int(ww.wickets.sum()) == int(mw.group(1)) and ww.wickets.sum() and \
                    abs(ww.runs.sum() / ww.wickets.sum() - float(mw.group(2))) < 0.051
                got = f"{int(ww.wickets.sum())} wkts"
            else:
                continue
            if not ok:
                probs.append(f"{team} · {title}: says {fig[:60]}; the cards give {got}")
            checked += 1
print(f"{checked} messages checked; {len(probs)} differ"); print("\n".join(probs[:60]))
