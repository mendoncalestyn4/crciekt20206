"""Stage 4, the new alerts and the daily summary (your picks of 26 November). Each alert counted
again by hand from the scorecards, said once only, only for your teams; nothing old pops up the first time; the daily
summary shows once a day what happened since. (The weekly recheck became the check of the numbers: test_number_check.py.)"""

from __future__ import annotations

import json
import shutil
import time

import pytest

from ccstats import alerts as AL
from ccstats import fixtures as FX
from ccstats.loader import Career
from server.app import create_app
from serverkit import FIXTURES, Live, by_date, make_pc


def build(files):
    c = Career.build("t", [(f.name, f.read_bytes()) for f in files])
    c.count_fielding = False
    return c


def test_first_run_says_nothing_then_each_alert_once():
    files = sorted(FIXTURES, key=by_date)
    c = build(files)
    team = "England"
    out, seen = AL.check(c, list(c.matches.source), [team], [], {})
    assert out == [] and seen["started"]                       # nothing old pops up
    # a streak counted by hand: the run England are on in each format, alerted only at 3, 5 or 10
    out2, seen2 = AL.check(c, list(c.matches.source), [team], [], dict(seen, said=[]))
    m = c.matches
    for fmt in m[(m.home == team) | (m.away == team)].format.unique():
        tm = m[((m.home == team) | (m.away == team)) & (m.format == fmt)].sort_values(["date", "match_id"])
        outs = [FX._outcome(r, team) for r in tm.itertuples() if FX._outcome(r, team) != "NR"]
        run = 0
        for o in reversed(outs):
            if o != outs[-1]:
                break
            run += 1
        expect = (outs[-1] == "W" and run in AL.STREAK_WINS) or (outs[-1] == "L" and run in AL.STREAK_LOSSES)
        got = any(a["kind"] == "streak" and f"{fmt}s in a row" in a["text"] for a in out2)
        assert got == expect, (fmt, outs, run)
    again, _ = AL.check(c, list(c.matches.source), [team], [], seen2)
    assert again == []                                          # said once only


def test_only_your_teams():
    c = build(FIXTURES)
    _, seen = AL.check(c, [], ["Nobody FC"], [], {})
    out, _ = AL.check(c, list(c.matches.source), ["Nobody FC"], [], dict(seen, said=[]))
    assert out == []


def test_goal_reached_and_series_won_counted_again():
    c = build(FIXTURES)
    team = "England"
    m = c.matches
    tm = m[(m.home == team) | (m.away == team)]
    wins = sum(FX._outcome(r, team) == "W" for r in tm[tm.format == "Test"].itertuples())
    year = str(tm[tm.format == "Test"].date.dt.year.iloc[0])
    g = dict(id="g1", kind="wins", team=team, format="Test", target=1, year=year)
    _, seen = AL.check(c, [], [team], [], {})
    out, _ = AL.check(c, list(m.source), [team], [g], dict(seen, said=[]))
    reached = [a for a in out if a["kind"] == "goal"]
    assert bool(reached) == (wins >= 1)
    # series won: a bilateral series England won by more than half its games
    for sid, s in tm[tm.series_id.fillna("") != ""].groupby("series_id"):
        n = int(s.series_length.iloc[0] or 0)
        won = sum(FX._outcome(r, team) == "W" for r in s.itertuples())
        if n >= 2 and won > n // 2:
            assert any(a["kind"] == "series" and "series" in a["text"] for a in out)
            break


def test_alerts_arrive_with_new_matches_and_are_logged(tmp_path):
    files = sorted(FIXTURES, key=by_date)
    store, folder, game = make_pc(tmp_path, files=files[:-6], team="England")
    s = Live(create_app(store, web=tmp_path / "nothing", watch_every=0.2))
    try:
        for _ in range(100):
            if store.load_settings("My career")[1].alerts_seen.get("started"):
                break
            time.sleep(0.1)
        assert store.load_settings("My career")[1].alerts_seen.get("started")
        for f in files[-6:]:
            shutil.copy(f, folder / f.name)
        # the site reads scorecards as they appear, so the six can come in more than one batch (as from the game)
        def counted(log):
            return sum(int(x["text"].split(" ")[0]) for x in log if x["kind"] == "matches")
        for _ in range(300):
            log = store.load_settings("My career")[1].alert_log
            if counted(log) >= 6:
                break
            time.sleep(0.1)
        log = store.load_settings("My career")[1].alert_log
        assert counted(log) == 6, log
        assert all(x["text"].endswith(("new match", "new matches")) for x in log if x["kind"] == "matches")
    finally:
        s.stop()


def test_daily_summary_once_a_day(tmp_path):
    store, _, _ = make_pc(tmp_path, n=5)
    s = Live(create_app(store, web=tmp_path / "nothing", watch_every=0))
    try:
        assert s.json("/api/daily")["show"] is False            # the very first day: counting starts
        st = store.load_settings("My career")[1]
        st.daily = {"day": "2000-01-01", "at": time.time() - 100}
        st.alert_log = [dict(at=time.time() - 50, kind="matches", title="New matches", text="3 new matches"),
                        dict(at=time.time() - 40, kind="goal", title="Goal reached!", text="England: 1 Test win")]
        store.save_settings(st)
        d = s.json("/api/daily")
        assert d["show"] and d["matches"] == 3 and d["groups"][0]["title"] == "Goal reached!"
        s.post("/api/daily", {})
        assert s.json("/api/daily")["show"] is False            # seen for today
    finally:
        s.stop()


def test_a_series_whose_length_isnt_printed_never_stops_the_alerts():
    """Found by the deep check on your career: a series with no length printed stopped every alert for that batch."""
    import numpy as np
    c = build(FIXTURES)
    team = "England"
    m = c.matches
    sid = m[((m.home == team) | (m.away == team)) & (m.series_id.fillna("") != "")].series_id.iloc[0]
    _, seen = AL.check(c, [], [team], [], {})
    full, _ = AL.check(c, list(m.source), [team], [], dict(seen, said=[]))
    c.matches = m.assign(series_length=np.where(m.series_id == sid, np.nan, m.series_length))
    out, _ = AL.check(c, list(c.matches.source), [team], [], dict(seen, said=[]))
    # every other alert still arrives; only that series' "won" can't be judged without its length
    assert [a for a in full if a["kind"] != "series"] == [a for a in out if a["kind"] != "series"]
    assert len([a for a in full if a["kind"] != "series"]) > 0


@pytest.fixture(scope="module")
def seasons():
    """Two made-up seasons, some 300 matches."""
    import longcareer as LC
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


def test_the_quick_sums_of_a_batch_are_the_plain_ones(seasons, monkeypatch):
    """A batch of 233 new matches took 22 seconds of sums (24 December): every player's innings looked for in the whole table, for each player of each match. The races won and
    the milestones of every match, each beside the plain way: everybody's sums before the match, and after it."""
    from ccstats import players as PL
    from ccstats import races as RA
    monkeypatch.setattr(RA, "STEP", {"runs": 150, "wickets": 5})           # (landmarks near enough for two seasons to have races)
    monkeypatch.setattr(RA, "RARE", 40)
    monkeypatch.setattr(PL, "STEPS", {k: tuple(sorted({*v, *range(500, 3000, 100), *range(50, 90, 5)})) for k, v in PL.STEPS.items()} | {"hundreds": (1, 2, 3)})
    c = seasons
    m = c.matches

    def won(ids, match_id, label):
        import pandas as pd
        order = list(m[m.match_id.isin(ids)].sort_values(["date", "match_id"]).match_id)
        k = order.index(match_id)
        before, after, day, out = RA._tallies(c, order[:k]), RA._tallies(c, order[:k + 1]), m.set_index("match_id").date[match_id], []
        for what in ("runs", "wickets"):
            a, b = after[what].set_index("player").total, before[what].set_index("player")
            for p in a.index:
                was, now = int(b.total.get(p, 0)) if p in b.index else 0, int(a[p])
                lm = ((was // RA.STEP[what]) + 1) * RA.STEP[what]
                if not (was < lm <= now) or int((b.total >= lm).sum()) >= RA.RARE:
                    continue
                rivals = b[(b.index != p) & (b["last"] >= day - pd.Timedelta(days=365)) & (b.total < lm) & (b.total >= (1 - RA.RACE_WITHIN) * lm)]
                if len(rivals):
                    r = rivals.sort_values("total", ascending=False).iloc[0]
                    out.append(f"{p} wins the race to {lm:,} {label} {what} ({r.name} is on {int(r.total):,})")
        return out

    def miles(ids, match_id):
        order = list(m[m.match_id.isin(ids)].sort_values(["date", "match_id"]).match_id)
        upto = set(order[:order.index(match_id) + 1])
        b, w, out = c.batting[c.batting.match_id.isin(upto)], c.bowling[c.bowling.match_id.isin(upto)], []
        here_b, here_w = b[b.match_id == match_id], w[w.match_id == match_id]
        for p, x in here_b[here_b.did_bat].groupby("player"):
            mine = b[b.player == p]
            total = int(mine.runs[mine.did_bat].sum())
            out += [f"{p} passes {s:,} runs" for s in PL.STEPS["runs"] if total - int(x.runs.sum()) < s <= total and s >= 500]
            n, new = int((mine.runs >= 100).sum()), int((x.runs >= 100).sum())
            out += [f"{p} makes hundred number {s}" for s in PL.STEPS["hundreds"] if n - new < s <= n]
        for p, x in here_w.groupby("player"):
            total = int(w[w.player == p].wickets.sum())
            out += [f"{p} reaches {s} wickets" for s in PL.STEPS["wickets"] if total - int(x.wickets.sum()) < s <= total and s >= 50]
        for p in here_b.player.unique():
            if (n := b[b.player == p].match_id.nunique()) in PL.STEPS["matches"] and n >= 50:
                out.append(f"{p} plays match number {n}")
        return out
    races = miles_ = 0
    for sec in m.section.value_counts().index[:6]:
        ids = m.match_id[m.section == sec]
        some = list(ids)[::4]
        got = RA.won_in(c, ids, some, sec)
        for i in some:
            assert got[i] == won(set(ids), i, sec) == RA.won_now(c, ids, i, sec), (sec, i)
            lines = PL.milestones_reached(c, ids, i)
            assert lines == miles(set(ids), i), (sec, i)
            races, miles_ = races + len(got[i]), miles_ + len(lines)
    assert races >= 10 and miles_ >= 10, (races, miles_)
    assert RA.won_now(c, m.match_id[m.section == "Tests"], "not a match") == [] == PL.milestones_reached(c, m.match_id, "not a match")


def test_career_bests_counted_again_from_the_whole_tables(seasons):
    c, m = seasons, seasons.matches
    mine = list(m.home.value_counts().index[:6])
    new = m.sort_values(["date", "match_id"]).tail(120)
    got, _ = AL.check(c, list(new.source), mine, [], {"started": True})
    got = {a["text"] for a in got if a["kind"] == "best"}
    from ccstats.whatfor import BIG, jobs
    from ccstats.stats import KIND, games_of
    want = set()
    for r in new.itertuples():
        job, day = jobs(c, r.section), m.set_index("match_id").date
        fmt = set(m.match_id[(m.format == r.format)])
        for t in {r.home, r.away} & set(mine):
            for p in set(c.batting.player[(c.batting.match_id == r.match_id) & (c.batting.team == t)]):
                b = c.batting[(c.batting.player == p) & c.batting.did_bat & c.batting.match_id.isin(fmt)]
                now, was = b[b.match_id == r.match_id], b[b.match_id.map(day) < r.date]
                if len(now) and len(was) >= AL.MIN_BEST and now.runs.max() > was.runs.max() and (job.get(p) != "bowl" or now.runs.max() >= BIG[KIND[r.format]]):
                    want.add(f"{p} makes {now.runs.max()}, a career best in {games_of(r.format)} (was {was.runs.max()}).")
            for p in set(c.bowling.player[(c.bowling.match_id == r.match_id) & (c.bowling.team == t)]):
                w = c.bowling[(c.bowling.player == p) & c.bowling.match_id.isin(fmt)]
                now, was = w[w.match_id == r.match_id], w[w.match_id.map(day) < r.date]
                if was.match_id.nunique() >= AL.MIN_BEST:
                    a, b = (min((-x, y) for x, y in zip(d.wickets, d.runs)) for d in (now, was))
                    if a < b and -a[0] >= (3 if job.get(p) == "bat" else 1):
                        want.add(f"{p} takes {-a[0]}/{a[1]}, career-best bowling in {games_of(r.format)} (was {-b[0]}/{b[1]}).")
    assert got == want and len(want) >= 20, (len(got), len(want), list(got ^ want)[:5])


def test_my_team_never_waits_for_the_news_of_a_batch(tmp_path, monkeypatch):
    """The news of new matches (records and alerts) is worked out after My team's page or beside it, never before: with a batch of 233 the page came half a minute late (24
    December)."""
    import threading
    from server import myteam
    from server import site as S
    store, folder, _ = make_pc(tmp_path, n=6, team="India")
    free, asked, made = threading.Event(), threading.Event(), []
    news, page = S.Site.news, myteam.page

    def slow(self, career, added):
        if added:                        # (the news of these matches takes as long as this test likes)
            asked.set()
            assert free.wait(240)
        return news(self, career, added)

    def noted(career, *a, **kw):
        out = page(career, *a, **kw)
        made.append((len(career.matches), free.is_set()))
        return out
    monkeypatch.setattr(S.Site, "news", slow)
    monkeypatch.setattr(myteam, "page", noted)
    live = Live(create_app(store, watch_every=0.3))

    def until(what, most=200):
        end = time.time() + most
        while time.time() < end and not what():
            time.sleep(0.05)
        return what()
    try:
        assert until(lambda: made)                       # (the opening: My team is there)
        n = made[-1][0]
        for f in FIXTURES[6:8]:
            shutil.copy2(f, folder / f.name)
        assert asked.wait(60)
        assert until(lambda: any(k > n and not late for k, late in made)), made         # (made with the new matches in it while their news is still being worked out)
        assert live.json("/api/career")["matches"] > n and not free.is_set()
    finally:
        free.set()
        live.stop()
