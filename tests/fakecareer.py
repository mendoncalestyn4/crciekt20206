"""Made-up careers for tests that need numbers worked out by hand: a few matches written straight into the engine's
tables (no scorecard files), with only what the code under test reads."""

from __future__ import annotations

from types import SimpleNamespace

import pandas as pd

from ccstats.loader import AUTO_SPLIT_COLUMNS, NM_JOIN_COLUMNS, Fixes


class Book:
    def __init__(self):
        self.m, self.i, self.b, self.w, self.f = [], [], [], [], []

    def match(self, mid: str, date: str, home: str, away: str, *, section: str = "Tests", fmt: str = "Test",
              level: str = "International", country: str = "", competition: str = "", series: str = "",
              no: float | None = None, length: float | None = None, winner: str = "", result: str = "win",
              rain: bool = False, event: str = "", season: str = "", stage: str = "", neutral: bool = False):
        self.m.append(dict(match_id=mid, date=pd.Timestamp(date), season=season or date[:4],
                           competition=competition or section, section=section, event=event or section, format=fmt,
                           level=level, country=country, stage=stage, knockout=bool(stage), neutral=neutral,
                           series_id=series, series_match_no=no, series_length=length, home=home, away=away,
                           winner=winner, loser=(away if winner == home else home) if winner else "", result_type=result,
                           rain=rain, source=f"{mid}.txt"))
        return self

    def inns(self, mid: str, no: int, team: str, opp: str, bats, extras: int = 0, balls: int | None = None):
        """`bats`: (player, runs, balls, out) in batting order; the total is their runs plus `extras`."""
        runs = sum(r for _, r, _, _ in bats) + extras
        wkts = sum(1 for *_, o in bats if o)
        for pos, (p, r, bl, o) in enumerate(bats, start=1):
            self.b.append(dict(match_id=mid, innings_no=no, team=team, opposition=opp, player=p, position=pos,
                               did_bat=True, runs=r, balls=bl, fours=0, sixes=0, out=o,
                               how_out="caught" if o else "not out", dismissal="", bowler="", fielder="",
                               fielder_resolved=False))
        self.i.append(dict(match_id=mid, innings_no=no, team=team, opposition=opp, runs=runs, wickets=wkts,
                           balls=balls if balls is not None else sum(bl for _, _, bl, _ in bats)))
        return self

    def bowl(self, mid: str, no: int, team: str, opp: str, spells):
        """`spells`: (player, balls, runs, wickets[, dots]) for the side bowling in innings `no`, in the order they came on."""
        for p, bl, r, wk, *dots in spells:
            self.w.append(dict(match_id=mid, innings_no=no, team=team, opposition=opp, player=p, balls=bl, runs=r,
                               wickets=wk, maidens=0, dots=dots[0] if dots else 0, counted_in_balls=False))
        return self

    def catch(self, mid: str, no: int, team: str, player: str, kind: str = "caught"):
        self.f.append(dict(match_id=mid, innings_no=no, team=team, opposition="", player=player, printed=player,
                           kind=kind, batter="", bowler="", resolved=True, credit_key=""))
        return self

    def career(self, name: str = "Made up"):
        f_cols = ["match_id", "innings_no", "team", "opposition", "player", "printed", "kind", "batter", "bowler",
                  "resolved", "credit_key"]
        w_cols = ["match_id", "innings_no", "team", "opposition", "player", "balls", "runs", "wickets", "maidens", "dots", "counted_in_balls"]
        # every column a read scorecard has, so the made-up career can go wherever a real one goes: who batted first, the
        # result in words, which innings of the side's own it is; what these cards don't say is empty
        first, own = {}, {}
        for i in sorted(self.i, key=lambda r: r["innings_no"]):
            first.setdefault(i["match_id"], i["team"])
            k = (i["match_id"], i["team"])
            own[k] = own.get(k, 0) + 1
            home = next((r["home"] for r in self.m if r["match_id"] == i["match_id"]), "")
            for c, v in dict(team_innings=own[k], all_out=i["wickets"] >= 10, declared=False, counted_in_balls=False, extras=0, byes=0,
                             leg_byes=0, wides=0, no_balls=0, uncharged=0, home=i["team"] == home,
                             batting_first=first[i["match_id"]] == i["team"]).items():
                i.setdefault(c, v)
        said = {"draw": "Match drawn", "tie": "Match tied", "no result": "No result"}
        for r in self.m:
            for c, v in dict(batted_first=first.get(r["match_id"], ""), title="", recognised=True, tiebreak_winner="", margin_runs=None,
                             margin_wickets=None, innings_win=False, margin_note="", super_over=False, player_of_match="",
                             result=f"{r['winner']} won" if r["winner"] else said.get(r["result_type"], "")).items():
                r.setdefault(c, v)
        # (a career of results alone, with no scorecard written in, still has every table's columns)
        i_cols = ["match_id", "innings_no", "team", "opposition", "runs", "wickets", "balls", "team_innings", "all_out", "declared",
                  "counted_in_balls", "extras", "byes", "leg_byes", "wides", "no_balls", "uncharged", "home", "batting_first"]
        b_cols = ["match_id", "innings_no", "team", "opposition", "player", "position", "did_bat", "runs", "balls", "fours", "sixes", "out",
                  "how_out", "dismissal", "bowler", "fielder", "fielder_resolved"]
        got = dict(matches=pd.DataFrame(self.m), innings=pd.DataFrame(self.i, columns=None if self.i else i_cols),
                   batting=pd.DataFrame(self.b, columns=None if self.b else b_cols), bowling=pd.DataFrame(self.w, columns=w_cols),
                   fielding=pd.DataFrame(self.f, columns=f_cols),
                   # (these scorecards don't say when each wicket fell)
                   fow=pd.DataFrame(columns=["match_id", "innings_no", "team", "wicket", "score"]))
        from ccstats.loader import TYPES
        for k, d in got.items():             # (a table without rows has its types, as the loader gives a real one)
            if d.empty:
                got[k] = d.astype({c: v for c, v in TYPES[k].items() if c in d.columns})
        # (nothing joined, split or corrected by hand, as in a career nobody has touched)
        return SimpleNamespace(name=name, times={}, texts={}, fixes=Fixes(), auto_joins=pd.DataFrame(columns=NM_JOIN_COLUMNS), auto_splits=pd.DataFrame(columns=AUTO_SPLIT_COLUMNS), **got)


def side(prefix: str, runs: list[int], outs: int = 10, balls_each: int = 30):
    """Eleven batters called prefix1..prefix11 with these runs (padded with 0s); the first `outs` are out."""
    runs = list(runs) + [0] * (11 - len(runs))
    return [(f"{prefix}{k + 1}", r, balls_each, k < outs) for k, r in enumerate(runs)]
