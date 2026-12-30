"""The owner's rule of 23 December ("I can see Bumrah, a bowler, with one column being runs in a match"; "the bowlers get bowlers
stats only"): wherever the site judges, compares, ranks, describes or suggests a player, a bowler is said in bowling, a batter
in batting, an all-rounder in both (ccstats/whatfor.py). One test for the rule itself, then one for each place that uses it,
on two made-up seasons of every kind of cricket."""

from __future__ import annotations

import re
from collections import defaultdict

import numpy as np
import pandas as pd
import pytest

import longcareer as LC
from ccstats import whatfor as WF
from ccstats.loader import Career
from ccstats.stats import KIND

RUNS, WKTS = re.compile(r"\d+\*? runs?\b"), re.compile(r"\d+ (wickets?|wkts?)\b")


@pytest.fixture(scope="module")
def two():
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


@pytest.fixture(scope="module")
def job(two):
    return WF.jobs(two)


def ids(c, sec):
    return list(c.matches[c.matches.section == sec].match_id)


# --------------------------------------------------------------------------- the rule
def test_what_each_player_is_in_a_side_for_counted_again(two):
    """Balls a match against what makes a bowler there (with two matches' worth of the rest of their cricket), where they bat and
    what they make: worked out again by plain loops."""
    m = {r.match_id: r for r in two.matches.itertuples()}
    least = {"t20": 9, "one": 24, "multi": 60}
    games, balls, pos, runs = defaultdict(set), defaultdict(int), defaultdict(list), defaultdict(list)
    for r in two.batting.itertuples():
        k = (m[r.match_id].section, r.player)
        games[k].add(r.match_id)
        pos[k].append(r.position)
        if r.did_bat:
            runs[k].append(r.runs)
    for r in two.bowling.itertuples():
        balls[(m[r.match_id].section, r.player)] += r.balls
    top = {}
    for sec in {k[0] for k in games}:
        v = [r.runs for r in two.batting.itertuples() if m[r.match_id].section == sec and r.did_bat and r.position <= 7]
        top[sec] = sum(v) / len(v)
    t = WF.table(two)
    assert set(t.index) == set(games)
    for (sec, p), g in games.items():
        x = lambda k: balls[k] / (len(games[k]) * least[KIND[m[next(iter(games[k]))].format]])   # noqa: E731
        rest = [k for k in games if k[1] == p and k[0] != sec] if len(games) < 0 else None
        assert rest is None
        q = t.loc[(sec, p)]
        assert q.games == len(g) and q.place == np.median(pos[(sec, p)])
        clear = x((sec, p)) if len(g) >= 6 else None
        if clear is not None and (clear > 1.8 or clear < 0.4):         # far enough from the line that nothing elsewhere can turn it
            assert (q.job != "bat") == (clear > 1), (sec, p, clear, q.job)
        if q.job == "both":
            assert q.place <= 7.5 and (sum(runs[(sec, p)]) + 4 * top[sec]) / (len(runs[(sec, p)]) + 5) >= 0.6 * top[sec] - 1e-9
    n = t[t.games >= 5].job.value_counts()
    assert n["bat"] > n["bowl"] > n.get("both", 0) > 0


def test_a_job_over_several_competitions():
    """The same in every one is their job; a batter in one and a bowler in another is both; the odd match elsewhere decides nothing."""
    from types import SimpleNamespace
    t = pd.DataFrame([("Tests", "A", 40, "bowl"), ("T20Is", "A", 30, "bowl"), ("Tests", "B", 40, "bat"), ("T20Is", "B", 30, "bowl"), ("Tests", "C", 40, "bat"), ("Tour", "C", 1, "bowl")],
                     columns=["section", "player", "games", "job"]).set_index(["section", "player"])
    c = SimpleNamespace(matches=pd.DataFrame(dict(match_id=[])), name="x")
    import ccstats.whatfor as W2
    was = W2.table
    try:
        W2.table = lambda career: t
        assert W2.jobs(c) == dict(A="bowl", B="both", C="bat")
        assert W2.jobs(c, "Tests") == dict(A="bowl", B="bat", C="bat") and W2.jobs(c, ["T20Is"]) == dict(A="bowl", B="bowl")
    finally:
        W2.table = was


def test_how_it_is_said():
    assert WF.did("bowl", 12, 3) == "3 wickets" and WF.did("bat", 76, 1) == "76 runs" and WF.did("both", 1, 1) == "1 run, 1 wicket"
    # the other half only when it was really something
    assert WF.did("bowl", 55, 0) == "55 runs, 0 wickets" and WF.did("bowl", 34, 2, "t20") == "34 runs, 2 wickets" and WF.did("bowl", 34, 2, "one") == "2 wickets"
    assert WF.did("bat", 20, 4) == "20 runs, 4 wickets" and WF.did("bat", 312, 5, "many") == "312 runs" and WF.did("bowl", 90, 21, "many", wkts="wkt") == "21 wkts"
    assert WF.did(None, 10, 2) == "10 runs, 2 wickets"


# --------------------------------------------------------------------------- each place
def test_the_marks_and_what_they_did_in_a_series(two):
    from ccstats.marks import series_marks
    s = series_marks(two)
    t = WF.table(two).job
    sec = dict(zip(two.matches.match_id, two.matches.section))
    n = 0
    for r in s.itertuples():
        j = t.get((sec[r.best_match], r.player), "both")
        bat, bowl = bool(RUNS.search(r.line)), bool(WKTS.search(r.line))
        if j == "bowl" and bat and bowl:            # (only when the bat is what the mark is for)
            assert r.runs >= 10, r
        if j == "bowl" and r.wickets >= 5 and r.conceded / r.wickets < 22:      # (bowled well: that's what the mark is for)
            assert bowl and not bat, r
            n += 1
        if j == "bat" and r.wickets == 0:
            assert not bowl, r
    assert n > 30


def test_the_squad_a_bowlers_form_is_their_wickets(two):
    from ccstats import myteam as MT
    n = 0
    for team, sec in (("India", "ODIs"), ("England", "Tests"), ("Mumbai Indians", "Indian Premier League"), ("Kaveri", "Ranji Trophy")):
        season = str(sorted(two.matches[two.matches.section == sec].season.astype(str).unique())[-1])
        sq = MT.squad(two, team, sec, season)
        m = two.matches[(two.matches.section == sec) & (two.matches.season.astype(str) == season) & ((two.matches.home == team) | (two.matches.away == team))].sort_values("date")
        order = {x: i for i, x in enumerate(m.match_id)}
        for r in sq.itertuples():
            assert r.job == WF.jobs(two, sec).get(r.player, "both")
            if r.job == "bowl" and r.bowled:
                w = sorted((order[x.match_id], x.innings_no, x.wickets) for x in two.bowling.itertuples() if x.match_id in order and x.player == r.player and x.team == team and x.balls > 0)
                assert r.last5_of == "wickets" and r.last5.split() == [str(x[2]) for x in w][-5:]
                n += 1
            else:
                assert r.last5_of == "runs"
        for a in MT.alerts(two, team, sec, season):
            who = next((r for r in sq.itertuples() if r.player in a), None)
            if who is not None and who.job == "bowl":
                assert "run" not in a, a
    assert n > 10


def test_the_alerts_a_bowler_never_has_a_lean_spell_with_the_bat(two):
    from ccstats.alerts import form_alerts
    for team in ("India", "England", "Mumbai Indians"):
        m = two.matches[(two.matches.home == team) | (two.matches.away == team)].sort_values("date")
        for k in range(1, 6):
            for key, _, title, text in form_alerts(two, m.iloc[-20 * k:-20 * k + 6], [team]):
                kind, player, sec = key.split("|")[:3]
                j = WF.jobs(two, sec).get(player)
                assert not (j == "bowl" and kind in ("formbat", "slumpbat")) and not (j == "bat" and kind in ("formbowl", "slumpbowl")), (title, text)


def test_knocking_the_lab_and_the_suggested_eleven(two):
    """Knocking on the door is the page the owner saw it on: a bowler's change is told in bowling alone, a batter's in batting."""
    from ccstats import matchplan as MP
    from server import round9 as R9
    kinds = defaultdict(int)
    for sec in ("Tests", "ODIs", "T20Is", "Indian Premier League", "Ranji Trophy", "Big Bash League"):
        for team in sorted(set(two.matches[two.matches.section == sec].home)):
            d = R9.knocking(two, sec, team)
            for x in d.get("changes") or []:
                kinds[x["job"]] += 1
                said = " ".join([t["label"] for t in x["tape"]] + x["table"]["cols"] + [x["gain"]])
                if x["job"] == "bowl":
                    assert not re.search(r"\bbat\b|Batting|Strike rate|^Average|\badd\b", said) and "save" in x["gain"], (sec, team, said)
                elif x["job"] == "bat":
                    assert not re.search(r"\bball\b|[Bb]owling|Wickets|Economy|\bsave\b", said) and "add" in x["gain"], (sec, team, said)
                assert x["kind"] == {"bat": "Batter", "bowl": "Bowler", "both": "All-rounder"}[x["job"]]
        t = sorted(set(two.matches[two.matches.section == sec].home))[0]
        for r in MP.suggested_xi(two, ids(two, sec), t)["xi"]:
            assert not (r["role"].startswith("bowler") and r["bat"]) and not (r["role"].startswith("batter") and r["bowl"]), r
    assert kinds["bat"] > 5 and kinds["bowl"] > 5, dict(kinds)


def test_the_fringe_on_plain_averages():
    """Three who played one match of six: a bowler who made 40 and took nothing isn't there (it was for runs before), a bowler with
    four wickets is there for wickets alone, a batter with 80 for runs."""
    from ccstats import players as PL
    from fakecareer import Book
    b = Book()
    for k in range(6):
        b.match(f"m{k}", f"2026-01-{3 * k + 1:02d}", "A", "B", section="ODIs", fmt="ODI", winner="A")
        names = [f"A{i}" for i in range(1, 12)]
        runs, took = [20] * 7 + [5] * 4, {10: 1, 11: 1, 9: 1, 8: 1}
        if k == 5:
            names[8], names[9], names[3] = "Bowls and bats", "Takes four", "Makes eighty"
            runs[8], runs[3] = 40, 80
            took = {10: 4, 9: 0, 11: 1, 8: 1}
        b.inns(f"m{k}", 1, "A", "B", [(p, r, r + 5, True) for p, r in zip(names, runs)])
        b.inns(f"m{k}", 2, "B", "A", [(f"B{i}", 15, 20, True) for i in range(1, 12)])
        b.bowl(f"m{k}", 2, "A", "B", [(names[i - 1], 60, 40, w) for i, w in took.items()])
    c = b.career()
    job = {"Bowls and bats": "bowl", "Takes four": "bowl", "Makes eighty": "bat"}
    got = {r.player: r.why for r in PL.knocking(c, c.matches.match_id, "A", job=lambda p: job.get(p, "both")).itertuples()}
    assert set(got) == {"Takes four", "Makes eighty"} and got["Takes four"] == "4.0 wickets an innings (regulars 1.0)" and "80.0 runs an innings" in got["Makes eighty"], got
    before = {r.player: r.why for r in PL.knocking(c, c.matches.match_id, "A").itertuples()}
    assert "40.0 runs an innings" in before["Bowls and bats"]
    # (find 476: "regulars 0.3 wickets an innings", the batters' odd overs among them: a bowler is held against the regular bowlers)
    for k in range(6):
        b.bowl(f"m{k}", 2, "A", "B", [(f"A{i}", 6, 5, 0) for i in (1, 2, 3, 5, 6)])
    c = b.career()
    job.update({f"A{i}": "bat" for i in range(1, 8)}, **{f"A{i}": "bowl" for i in range(8, 12)})
    got = {r.player: r.why for r in PL.knocking(c, c.matches.match_id, "A", job=job.get).itertuples()}
    assert got["Takes four"] == "4.0 wickets an innings (regulars 1.0)" and "regulars 20.0" in got["Makes eighty"], got


def test_a_players_page_tells_a_bowlers_story_in_wickets(two, job):
    from server import playerpage as PG
    games = two.batting.groupby("player").match_id.nunique()
    seen = 0
    for want in ("bowl", "bat", "both"):
        for p in [p for p in games.sort_values(ascending=False).index if job[p] == want][:3]:
            d = PG.player_page(two, p, {}) if hasattr(PG, "player_page") else PG.page(two, p, {})
            assert d["card"]["job"] == want
            sec = d["section"]
            j = WF.jobs(two, sec).get(p)
            tags = [x["tag"] for x in (d["role"] or {}).get("more", [])]
            batting = {"Consistent", "Boom or bust", "Converts", "Chaser", "Finisher", "Busy runner", "Stuck between boundaries"}
            assert j != "bowl" or not batting & set(tags), (p, tags)
            st = d["story"]
            if j == "bowl":
                assert not st["quirks"] and all(b["badge"] != "Pair" for b in st["badges"]) and all(f["what"] != "First run" for f in st["firsts"])
                assert all(not RUNS.search(r["note"]) or int(re.match(r"(\d+)", r["note"])[1]) >= 30 for r in st["impact"]["rows"])
                if st["compare"]:
                    assert not any(k.startswith("Batting") for s in st["compare"]["per"].values() for k in s)
                assert all("Batting" not in x["text"] for x in d["arc"]["lines"]) and all("bat" not in x for x in d["patterns"])
                assert d["profile"]["show"] == ["bowl"] and not d["profile"]["other"]
            elif j == "bat":
                if st["compare"]:
                    assert not any(k.startswith("Bowling") for s in st["compare"]["per"].values() for k in s)
                assert all("bowl" not in x for x in d["patterns"])
            seen += 1
    assert seen == 9


def test_the_team_of_the_series_picks_each_at_their_own_job(two):
    from server import seriesmarkspage as SM
    from ccstats.marks import series_marks
    s = series_marks(two)
    n = 0
    for sid in list(s[s.format.isin(["Test", "ODI", "T20I"])].series.unique())[:25]:
        x = s[s.series == sid]
        sec = {"Test": "Tests", "ODI": "ODIs", "T20I": "T20Is"}[x.format.iloc[0]]
        j = WF.jobs(two, sec)
        xi = SM._team_of(x, j)
        assert len({(r["player"], r["team"]) for r in xi}) == len(xi) <= 11
        for r in xi:
            assert r["role"] != "All-rounder" or j[r["player"]] == "both", r
            assert not (r["role"] == "Batter" and j[r["player"]] == "bowl") and not (r["role"] == "Bowler" and j[r["player"]] == "bat"), r
        n += len(xi) == 11
    assert n > 15


# --------------------------------------------------------------------------- every page of the site
# the lists that show everybody on purpose, and why
EVERYBODY = {
    r"/api/statbystat": "you pick the figure, and everyone who has it is listed",
    r"/api/planner Batting order \.body\.order": "a batting order has eleven places",
    r"\.tournament\.(batting|bowling)$": "a tournament's whole batting and bowling figures",
    r"/api/preview .*\.matchups": "one bowler against one batter",
    r"/api/(match|records|player|compare|matches)\b": "a scorecard, the record books, a player's own page",
}
BATTING_COLS = re.compile(r"(Runs|Inns bat|Bat avg|Batting|Bat|HS|Highest|50s?|100s?|SR bat|Runs per inns|Runs a match)")
BOWLING_COLS = re.compile(r"(Wkts|Wickets|Wkts/inns.*|Wickets a match|Econ.*|Bowl .*|Bowling average)")


def judged_wrong(d, page: str, job: dict) -> list[str]:
    """Every row of every table of an answer where a bowler is given batting figures, or a batter bowling ones."""
    from ccstats.whatfor import BIG, HAUL
    out = []

    def walk(x, path):
        if isinstance(x, dict):
            cols, rows = x.get("cols"), x.get("rows")
            if isinstance(cols, list) and rows and isinstance(rows[0], (list, tuple)):
                where = f"{page} {path}"
                if any(re.search(k, where) for k in EVERYBODY):
                    return
                bowls = "Overs" in cols or "Bowler" in cols     # (a bowling table: Runs are the runs given away)
                for r in rows:
                    who = next((v for v in r if isinstance(v, str) and v in job), None)
                    if who is None or job[who] == "both":
                        continue
                    want, least = (BATTING_COLS, BIG["many"]) if job[who] == "bowl" else (BOWLING_COLS, HAUL["many"])
                    for k, v in zip(cols, r):
                        v = str(v)
                        if not want.fullmatch(str(k)) or v in ("–", "", "None") or (bowls and k == "Runs"):
                            continue
                        n = re.fullmatch(r"([\d,]+)\*?", v)     # (really something in the other half is said: whatfor.py)
                        if not (n and int(n[1].replace(",", "")) >= least):
                            out.append(f"{where}: {who} ({job[who]}) has {k} {v}, {cols}")
            for k, v in x.items():
                walk(v, f"{path}.{k}")
        elif isinstance(x, list):
            for v in x:
                walk(v, f"{path}[]")
    walk(d, "")
    return out


def _every_page(career_files, tmp, teams):
    """Every address of the site (tools/walk.py) for these teams on this career: what each answers."""
    import sys
    from pathlib import Path
    from urllib.parse import unquote
    from serverkit import Live, make_pc
    from server.app import create_app
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / "tools")]
    import walk
    live = Live(create_app(make_pc(tmp, team=teams[0], files=career_files)[0], web=root / "web" / "dist", watch_every=0))
    try:
        c = live.app.state.site.career()
        for u in walk.addresses(c, teams):
            code, got, _ = walk.ask(live.port, u)
            yield c, unquote(u), code, got
    finally:
        live.stop()


# the tabs that mean something in one kind of cricket only, and what else may answer for another competition than the one asked
ONLY_THERE = {("/api/insights", "First-innings lead"), ("/api/insights", "Innings by innings"), ("/api/insights", "Series momentum"), ("/api/seriesmarks", ""), ("/api/player", "")}


def answered_for_another(u: str, got) -> str:
    """'' when an answer is about the competition it was asked for (one: that one; several: at least the first of them), else what it said."""
    from urllib.parse import parse_qsl, urlparse
    q = dict(parse_qsl(urlparse(u.replace(" & ", " %26 ")).query))
    asked, page = q.get("section", ""), (u.split("?")[0], q.get("tab", ""))
    if not asked or page in ONLY_THERE or not isinstance(got, dict):
        return ""
    said = " ".join(str(got.get(k)) for k in ("section", "ticked", "format", "where") if got.get(k))
    first = [s for s in asked.split("|")]
    if not said or any(s in said for s in first) and ("|" in asked or asked in said) or got.get("format") == "All":
        return ""
    return f"{page} asked for {asked}, answered for {said[:80]}"


def test_an_answer_for_another_format_is_noticed():
    u = "/api/preview?section=ODIs&format=&mine=England&opp=West Indies&tab=About them"
    assert answered_for_another(u, dict(section="Internationals", format="T20Is")) and not answered_for_another(u, dict(section="Internationals", format="ODIs"))
    assert not answered_for_another("/api/planner?section=ODIs|T20Is&team=X&tab=Partnerships", dict(section="ODIs"))
    assert answered_for_another("/api/planner?section=ODIs|T20Is&team=X&tab=Partnerships", dict(section="Tests"))


@pytest.mark.parametrize("team", ["India", "Mumbai Indians"])
def test_no_list_on_any_page_judges_a_bowler_by_runs_or_a_batter_by_wickets(tmp_path, team):
    """Every page, tab and format of the site for a country and a franchise: no list that judges, ranks or suggests players gives a
    bowler batting figures, or a batter bowling ones (EVERYBODY: the lists that show everyone on purpose). Nothing on any
    of them fails, and each answers for the format it was asked for (23 December: Opponent preview showed T20Is whatever its address said,
    and the Planner Tests when several were ticked)."""
    from serverkit import FIXTURES
    wrong, asked, jobs, elsewhere = set(), 0, {}, set()
    for c, u, code, got in _every_page(FIXTURES, tmp_path, [team]):
        jobs = jobs or WF.jobs(c)
        assert code == 200, (u, code, got)
        assert "Couldn't be worked out" not in str(got), u
        page = u.split("?")[0] + " " + (re.search(r"[?&]tab=([^&]*)", u) or ["", ""])[1]
        wrong |= {re.sub(r"\[\]", "", w) for w in judged_wrong(got, page, jobs)}
        elsewhere |= {answered_for_another(u, got)} - {""}
        asked += 1
    assert asked > 100
    assert not elsewhere, "\n".join(sorted(elsewhere)[:20])
    assert not wrong, f"{len(wrong)}:\n" + "\n".join(sorted(wrong)[:40])
