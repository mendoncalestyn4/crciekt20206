"""A super-over win counts in a series score (found by the deep check, 19 December: a series South Africa led 1–0 after
winning a tied T20I in the super over was told as "level at 0–0"). Cricket counts it so (India's 5–0 over New Zealand
in 2020 had two super-over wins); the match itself stays a tie in the records. The whole kind: every place a series
score is told says the same, counted here on its own from the matches table.

On 23 December ten more places were found that still left it out (the last series against a side, the series this season,
the goals, the Hall of fame's first series win...), so there are two checks for the whole kind now: the same tours twice,
once with every third one-day and T20 game won in a super over and once with those games won outright, where everything
that says a series score must say the same; and the code itself read, where no function may count a series' wins from the
matches' own winners."""

import ast
import random
import re
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

from ccstats import alerts as AL
from ccstats import bigpicture as BP
from ccstats import depth as DP
from ccstats import excitement as EX
from ccstats import goals as GL
from ccstats import hall as HL
from ccstats import keep as KEEP
from ccstats import matchplan as MP
from ccstats import matchstory as MS
from ccstats import planning as PLN
from ccstats import playerdeep as PD
from ccstats import preview as PV
from ccstats import seasonal as SN
from ccstats import tables as TB
from ccstats import teamplay as TP
from ccstats import teamreport as TR
from ccstats import winprob as WP
from ccstats import wrapped as WR
from ccstats.loader import Career
from ccstats.stats import left_in_series, rest_said, series_score, series_winner
from server import comppage as CP
from server import myteam as MTP
from server import seasonpage as SP
from server import styleguide as SG

HERE = Path(__file__).parent


@pytest.fixture(scope="module")
def career():
    files = [f for d in ("fixtures_super",) for f in sorted((HERE / d).glob("*.txt"))]
    return Career.build("super", [(f.name, f.read_bytes()) for f in files])


def own_count(m, sid):
    """The series score counted here: the winner, or a tie's super-over winner."""
    g = m[m.series_id == sid]
    out: dict = {}
    for r in g.itertuples():
        w = r.winner or (r.tiebreak_winner if r.result_type == "tie" else "")
        if w:
            out[w] = out.get(w, 0) + 1
    return out


def test_the_rule():
    assert series_winner("India", "win", "") == "India"
    assert series_winner("", "tie", "South Africa") == "South Africa"     # won the super over
    assert series_winner("", "tie", "") == ""                             # a tie with no super over
    assert series_winner("", "draw", "Knights") == ""                     # a drawn final on run rate: no series win
    assert series_winner(None, "no result", None) == ""


def test_every_series_score_counts_a_super_over_win(career):
    m = career.matches
    so = m[(m.result_type == "tie") & (m.tiebreak_winner != "") & (m.series_id != "")]
    assert len(so) >= 1, "the test cards have a super-over game in a series"
    for r in so.itertuples():
        want = own_count(m, r.series_id)
        winner, loser = r.tiebreak_winner, (r.away if r.tiebreak_winner == r.home else r.home)
        assert want.get(winner, 0) >= 1
        # the match report's last sentence
        rep = WP.match_report(career, r.match_id)
        assert f"{winner} " in rep.split(". ")[-1] and "level" not in rep.split(". ")[-1], rep
        # the series list
        st = TB.series_table(career, m.match_id)
        row = st[st.series_id == r.series_id].iloc[0]
        assert row.score.startswith(f"{winner} {want[winner]}–{want.get(loser, 0)}"), row.score
        # the match plan's series state, from either side
        s = MP.series_state(career, list(m.match_id), loser, winner)
        assert (s["mine"], s["theirs"]) == (want.get(loser, 0), want[winner]) and winner in s["state"], s
        # the series story and its ladder
        ids = list(m[m.series_id == r.series_id].match_id)
        story = MS.series_story(career, ids, winner)
        assert "level" not in story["headline"].lower(), story["headline"]
        lad = SG.series_of(career, r.series_id, winner)
        assert lad["progress"][-1] == dict(won=want[winner], lost=want.get(loser, 0))
        # the team page's series games: the score going in and how it ended
        sg = TP.series_games(career, ids)
        mine = sg[(sg.team == winner) & (sg.series_id == r.series_id)]
        assert mine.series_won.any() or not mine.complete.all()


# ------------------------------------------------------------------ the whole kind: the same tours twice
@pytest.fixture(scope="module")
def tours():
    """Two made-up tours (Tests, one-day games and T20Is: six series between four sides), as cards."""
    import longcareer as LC
    rng, files = random.Random(11), []
    world = LC.World(2026, 1, rng)
    world.season_begins(2026)
    LC._tours(world, 2026, date(2026, 6, 10), rng, files)
    who = lambda text: text.splitlines()[1]      # noqa: E731  ("England v India")
    two = list(dict.fromkeys(who(t) for _, t in files))[:2]
    return Career.build("tours", [(n, t.encode("utf-8")) for n, t in files if who(t) in two])


def twin(c, tied: bool):
    """The tours with every third short game of a series settled by a super over (`tied`), or won outright."""
    m = c.matches.copy()
    short = m.index[(m.series_id != "") & m.format.isin(["ODI", "T20I"]) & (m.winner != "")]
    for i in dict.fromkeys([*short[::3], *short[1::4]]):
        w = m.at[i, "winner"]
        m.loc[i, ["margin_runs", "margin_wickets"]] = pd.NA
        m.at[i, "result"] = f"{w} won (super over)"
        if tied:
            m.at[i, "tiebreak_winner"], m.at[i, "result_type"], m.at[i, "winner"], m.at[i, "loser"] = w, "tie", "", ""
    assert not tied or (m.result_type == "tie").sum() >= 5
    return KEEP.copy_with(c, matches=m)


def every_series_score(c) -> dict:
    """Everything in the engine and on the pages that says how a series stands or ended, for this career."""
    m = c.matches
    ids, teams = list(m.match_id), sorted(set(m.home) | set(m.away))
    out: dict = {}
    s = m[m.series_id != ""]
    ends = s.sort_values("date").groupby("series_id").source.last()
    for sid, g in s.groupby("series_id"):
        a, b, sec = g.home.iloc[0], g.away.iloc[0], list(m[m.section == g.section.iloc[0]].match_id)
        story = MS.series_story(c, list(g.match_id), a)
        out["story", sid] = (story["won"], story["lost"], story["results"], story["headline"], story["flow"])
        out["ladder", sid] = SG.series_of(c, sid, b)["progress"]
        out["shows", sid] = SG.series_of(c, sid, b)["shows"]
        out["plan", sid] = {k: MP.series_state(c, sec, a, b)[k] for k in ("mine", "theirs", "drawn", "state")}
        out["last time", sid] = PV.last_time(c, sec, a, b)["result"]
        out["history", sid] = [(r["score"], r["result"]) for r in PLN.series_history(c, a, b, g.format.iloc[0])["rows"]]
        out["inbox", sid] = {k: DP._result(c, a, g.match_id)[k] for k in ("won", "lost", "other")}
        out["points", sid] = [EX.stakes(SimpleNamespace(**r._asdict()), g) for r in g.itertuples(index=False)]
        for mid in g.match_id if g.format.iloc[0] != "Test" else ():      # (a Test has no super over, and takes longest)
            out["after", mid] = SN.after_match(c, a, mid)["series"]
            out["report", mid] = WP.match_report(c, mid).split(". ")[-1]
        out["comp", sid] = next(e["score"] for e in TB.series_table(c, g.match_id).to_dict("records"))
        rv = TR.series_review(c, list(g.match_id), a)
        out["review", sid] = [(x["label"], x["won"], x["lost"]) for x in [dict(rv["now"], label="now"), *rv["earlier"]]]
    out["states"] = BP._series_states(c, ids).to_dict("records")
    for team in teams:
        out["first", team] = [(e.what, e.who, e.date) for e in HL._firsts(c, team).itertuples() if "series" in e.what.lower() or "sweep" in e.what.lower()]
        if team in (s.home.iloc[0], s.away.iloc[-1]):
            out["best", team] = WR.career_wrapped(c, team).get("best_series")
        out["badges", team] = [(b.badge, b.detail) for b in PD.team_achievements(c, team).itertuples() if "sweep" in b.badge]
        out["goals", team] = [GL._away_series(c, team, f, 2026) for f in ("Test", "ODI", "T20I")]
        said, seen = AL.check(c, [], [team], [], {})
        out["alerts", team] = [x["text"] for x in AL.check(c, list(ends), [team], [], dict(seen, said=[]))[0] if x["kind"] == "series"]
        out["blood", team] = TP.first_blood(c, ids, team).to_dict("records")
        rs = SG.in_played_order(c, SG.results(c, team))
        out["list", team] = [(x["key"], x["won"], x["lost"], x["other"], x["left"]) for x in MTP.series_list(rs, team)]
        out["form", team] = [(x["series"], x["won"], x["lost"]) for x in SG.form(rs)["groups"]]
        out["season", team] = (SP._series(c, team)["done"] or {}).get("rows")
    return out


def test_a_super_over_win_is_a_win_wherever_a_series_score_is_said(tours):
    a, b = every_series_score(twin(tours, True)), every_series_score(twin(tours, False))
    assert len(a) > 90 and a.keys() == b.keys()
    assert any(a["alerts", t] for t in {k[1] for k in a if k[0] == "alerts"}) and any(a["best", t] for t in {k[1] for k in a if k[0] == "best"})
    differ = {k: (a[k], b[k]) for k in a if repr(a[k]) != repr(b[k])}
    assert not differ, list(differ.items())[:6]


def test_no_function_counts_a_series_by_itself():
    """Read from the code: a function that looks at a series (its id, its length, its matches so far) and counts wins must
    count them with stats.series_winners / series_score, or from results rows' `counts`."""
    root, loose = HERE.parent, []
    at_a_series = re.compile(r"\bseries_id\b|\bseries_length\b|\bseries_match_no\b|\bseries_games\(|\[\"series\"\]")
    counts_wins = re.compile(r"\.(?:winner|loser)\s*==|outcome\"?\]?\s*==\s*[\"'][WL]|\.count\(\"[WL]\"\)|\bwinner in\b|\.won\.sum\(")
    fair = re.compile(r"series_winners?\(|series_score\(|\[\"counts\"\]|get\(\"counts\"|\.counts\b")
    # looked at one by one: they count matches, not a series (building the tables, the World Test Championship's points,
    # each match's own outcome, wins batting first in a league, the schedule and a calendar month, which know super overs)
    not_a_series = {("loader.py", "build_tables"), ("seasonal.py", "wtc_table"), ("teamplay.py", "_games"), ("comppage.py", "_body"),
                    ("fixturespage.py", "_schedule"), ("seasonpage.py", "_month")}
    for d in ("ccstats", "server"):
        for f in sorted((root / d).glob("*.py")):
            src = f.read_text(encoding="utf-8")
            for n in ast.walk(ast.parse(src)):
                if isinstance(n, ast.FunctionDef):
                    text = ast.get_source_segment(src, n) or ""
                    if at_a_series.search(text) and counts_wins.search(text) and not fair.search(text) and (f.name, n.name) not in not_a_series:
                        loose.append(f"{f.name}: {n.name}")
    assert not loose, loose


# ------------------------------------------------------------------ a match nobody won is said as what it was
def test_a_washed_out_match_is_never_said_as_drawn(tours):
    m = tours.matches
    sid = m[(m.format == "ODI")].series_id.iloc[0]
    g = m[m.series_id == sid].sort_values("series_match_no")
    assert len(g) == 3
    a, b = g.home.iloc[0], g.away.iloc[0]

    def as_if(*ends):       # the series' three matches ending so: a side's name, "draw", "tie", "no result"
        x = m.copy()
        for i, w in zip(g.index, ends):
            won = w in (a, b)
            x.loc[i, ["winner", "loser", "tiebreak_winner"]] = [w if won else "", (b if w == a else a) if won else "", ""]
            x.at[i, "result_type"] = "win" if won else w
            x.at[i, "result"] = f"{w} won by 5 runs" if won else "Match abandoned" if w == "no result" else f"Match {w}n" if w == "draw" else "Match tied"
        return KEEP.copy_with(tours, matches=x)
    c = as_if(a, "no result", b)
    here = c.matches[c.matches.series_id == sid]
    assert series_score(here, a) == (1, 1, 1) and rest_said(here) == "1 no result"
    st = MS.series_story(c, list(g.match_id), a)
    assert st["results"] == ["W", "NR", "L"] and st["flow"] == "won the first, had no result in the next and lost the last"
    assert MS.series_story(as_if(a, "no result", a), list(g.match_id), a)["headline"] == f"{a} beat {b} 2–0"       # (a sweep is every match)
    assert MS.series_story(as_if(a, a, a), list(g.match_id), a)["headline"] == f"{a} sweep {b} 3–0"
    assert MS.series_story(as_if("tie", a, "no result"), list(g.match_id), a)["flow"] == "tied the first, won the next and had no result in the last"
    assert SG.series_of(c, sid, a)["shows"].startswith(f"The series with {b} was level, 1–1 (1 no result).")
    assert SN.after_match(c, a, g.match_id.iloc[1])["series"]["rest"] == "1 no result"
    two = as_if("tie", "no result", "no result")
    assert rest_said(two.matches[two.matches.series_id == sid]) == "1 tied, 2 no result"
    row = [r for r in PLN.series_history(two, a, b, "ODI")["rows"] if r["series_id"] == sid][0]
    assert row["score"] == "0–0 (1 tied, 2 no result)" and row["result"] == "drawn"


def test_a_series_still_being_played_is_led_not_won(tours):
    """After its first match a series said "won 1–0" in My team's list, the form line and the Inbox (23 December)."""
    m = tours.matches
    last = m[m.series_id != ""].sort_values("date").iloc[-1]
    sid = last.series_id
    g = m[m.series_id == sid].sort_values("series_match_no")
    team = g.winner[g.winner != ""].iloc[0]
    for n in (1, 2, 3):
        keep = set(g.match_id.iloc[:n]) | set(m[m.date < g.date.min()].match_id)
        c = KEEP.copy_with(tours, **{t: getattr(tours, t)[getattr(tours, t).match_id.isin(keep)] for t in ("matches", "innings", "batting", "bowling", "fow", "fielding")})
        here = c.matches[c.matches.series_id == sid]
        w, lo, _ = series_score(here, team)
        assert left_in_series(here) == 3 - n
        rs = SG.in_played_order(c, SG.results(c, team))
        assert MTP.series_list(rs, team)[0]["left"] == 3 - n and SG.form(rs)["groups"][-1]["left"] == 3 - n
        assert all(x["left"] == 0 for x in MTP.series_list(rs, team)[1:]) and all(x["left"] == 0 for x in SG.form(rs)["groups"][:-1])
        title = next(x["title"] for x in DP.inbox(c, team, series=2) if x["kind"] == "result")
        word = "level" if w == lo else "up" if w > lo else "down"
        said = "won" if w > lo else "lost" if w < lo else "drawn"
        # (2–0 up with one to play: the series is won, and there's one to play)
        caught = abs(w - lo) <= 3 - n
        assert title.startswith(f"{w}–{lo} {word} v " if n < 3 and caught else f"Series {said} {w}–{lo} v "), title
        assert (f", {3 - n} to play" in title) == (n < 3), title
        best = WR.career_wrapped(c, team).get("best_series")
        assert best is None or (best["id"] in set(g.match_id)) <= (w - lo > 3 - n), best      # (nor the best one ever won)


def test_the_pages_word_for_a_series():
    ts = (HERE.parent / "web" / "src" / "format.ts").read_text(encoding="utf-8")
    assert "export const seriesWord" in ts
    # nobody writes "won 2–1" on a page by hand: it always goes through seriesWord, which knows one still being played
    loose = [f"{f.name}" for f in (HERE.parent / "web" / "src").rglob("*.tsx") if re.search(r"`(?:won|lost|drew) \$\{\w+\.won\}[–-]", f.read_text(encoding="utf-8"))]
    assert not loose, loose
