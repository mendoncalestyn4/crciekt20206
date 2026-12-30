"""Overall, one format, or any together, everywhere (the owner's rule of 23 December): with one competition every list is the
plain one; with several, what adds up is added up, and what is compared is set against its own competition's usual, never a Test
average beside a T20 one. Counted again here with plain loops. And every page opens every way, with the picker or a line saying
why not."""

from __future__ import annotations

import copy
import math
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import longcareer as LC
from ccstats import insights as I
from ccstats import patterns as PT
from ccstats import playerdeep as PD
from ccstats import players as PL
from ccstats import teamdeep as TD
from ccstats import together as TG
from ccstats import togetherwhole as TW
from ccstats import whatfor as WF
from ccstats.competitions import BRIEF, KNOWN, brief, ordered
from ccstats.loader import Career
from server import teampage as TPG
from server.app import create_app
from serverkit import FIXTURES, Live, make_pc

ROOT = Path(__file__).resolve().parents[1]
INT = ["Tests", "ODIs", "T20Is"]


@pytest.fixture(scope="module")
def two():
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


@pytest.fixture(scope="module")
def every(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("together")
    pc = make_pc(tmp, team="India", files=FIXTURES)
    web = tmp / "dist"
    (web / "assets").mkdir(parents=True)
    (web / "index.html").write_text("<!doctype html><title>Stats Pack</title><div id=root></div>")
    s = Live(create_app(pc[0], web=web, watch_every=0))
    yield s
    s.stop()


def ids(c, *secs) -> list[str]:
    return list(c.matches[c.matches.section.isin(secs)].match_id)


def near(a, b, tol=1e-9) -> bool:
    a, b = (math.nan if x is None else float(x) for x in (a, b))
    return (a != a and b != b) or abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def rows(c, d: pd.DataFrame):
    sec = c.matches.set_index("match_id").section
    return d.assign(section=d.match_id.map(sec)) if "section" not in d else d


# --------------------------------------------------------------------------- one competition: the plain function
@pytest.mark.parametrize("sec", ["Tests", "ODIs", "Indian Premier League"])
def test_one_competition_is_the_plain_list(two, sec):
    """Every "together" list with one competition ticked is the plain one of its page, only without the players its job isn't
    (bowlers out of the lists that judge batting, batters out of those that judge bowling)."""
    own = ids(two, sec)
    does = {side: WF.who(two, [sec], side) for side in ("bat", "bowl")}

    def same(got, plain, side=""):
        if side:
            plain = plain[plain.player.isin(does[side])]
        a, b = (x.sort_values(list(plain.columns[:2]), kind="stable").reset_index(drop=True)[list(plain.columns)] for x in (got, plain))
        pd.testing.assert_frame_equal(a, b, check_dtype=False)

    for k, side in enumerate(("bat", "bowl")):
        same(TG.form_guide(two, own)[k], PL.form_guide(two, own)[k], side)
        same(TG.win_when(two, own)[k], PL.win_when(two, own)[k], side)
        same(TG.heroes_in_defeat(two, own)[k], PL.heroes_in_defeat(two, own)[k])
        same(TG.clutch(two, own)[k], TD.clutch(two, own)[k], side)
        for s in ("bounce", "starters", "settling", "halves"):
            a, b = TG.pattern(two, own, s, side), PT.table(two, own, s, side)
            assert list(a.player) == [p for p in b.player if p in does[side]]
    same(TG.after_hundred(two, own), PL.after_hundred(two, own))
    same(TG.batting_pairs(two, own), PL.batting_pairs(two, own))
    same(TG.bowling_pairs(two, own), PL.bowling_pairs(two, own))
    same(TG.what_wins(two, own), PL.what_wins(two, own))
    same(TG.expected_wins(two, own), PL.expected_wins(two, own))
    same(TG.match_winners(two, own), PL.match_winners(two, own))
    same(TG.dependence(two, own), PL.dependence(two, own))
    same(TG.adjusted_averages(two, own), PL.adjusted_averages(two, own), "bat")
    same(TG.adjusted_bowling(two, own), PL.adjusted_bowling(two, own), "bowl")
    same(TG.runs_above_expected(two, own), PL.runs_above_expected(two, own), "bat")
    same(TG.match_impact(two, own), PD.match_impact(two, own))
    same(TG.upsets(two, [sec]), PL.upsets(two, sec))
    assert [s for s, _ in TG.fastest(two, own)] == [sec]


# --------------------------------------------------------------------------- several: added up
def test_what_adds_up_is_added_up(two):
    """Pairs, match-winners, expected wins and what wins games over three formats: each format's own counts added up."""
    own, each = ids(two, *INT), [ids(two, s) for s in INT]
    got = TG.batting_pairs(two, own, "", 1).set_index(["pair", "team"])
    n = defaultdict(lambda: [0, 0, 0, 0])
    for sec, e in zip(INT, each):
        for r in PL.batting_pairs(two, e, "", 1).itertuples():
            v = n[r.pair, r.team]
            v[0], v[1], v[2], v[3] = v[0] + r.stands, v[1] + r.runs, max(v[2], r.best), v[3] + r.big_stands
    assert len(got) == len(n) and all((g.stands, g.runs, g.best, g.big_stands) == tuple(n[k]) for k, g in zip(got.index, got.itertuples()))
    won = {k: 0 for k in INT}
    d = TG.match_winners(two, own)
    singles = pd.concat([PL.match_winners(two, e) for e in each])
    assert d.match_winning.sum() == singles.match_winning.sum()
    m = two.matches[two.matches.section.isin(INT)]
    for r in d.head(40).itertuples():
        assert r.team_wins == int((m.winner == r.team).sum())
        assert r.match_winning == int(singles[(singles.player == r.player) & (singles.team == r.team)].match_winning.sum())
    e = TG.expected_wins(two, own).set_index("team")
    one = pd.concat([PL.expected_wins(two, x) for x in each]).groupby("team")[["played", "won", "expected"]].sum()
    for t, r in e.iterrows():
        assert (r.played, r.won) == (one.played[t], one.won[t]) and near(r.expected, one.expected[t]) and near(r.luck, r.won - r.expected)
    w = TG.what_wins(two, own)
    big = w[w.measure == TG.BIG_STANDS].iloc[0]
    parts = [PL.what_wins(two, x) for x in each]
    of = [p[p.measure.str.fullmatch(r"More \d+\+ stands")].iloc[0] for p in parts]
    assert big.games == sum(p.games for p in of) and near(big.won_pct, sum(p.games * p.won_pct for p in of) / big.games)
    assert won


# --------------------------------------------------------------------------- several: each beside its own usual
def test_a_figure_is_set_beside_the_same_mix_of_competitions(two):
    """"After a hundred" and "Clutch" over three formats: the figure beside it is the player's usual in the same formats, as many
    innings of each; found again with plain loops."""
    own = ids(two, *INT)
    sec_of = two.matches.set_index("match_id").section
    inn = PL.innings(two, own)
    by = defaultdict(list)
    for r in inn.itertuples():
        by[r.player].append((sec_of[r.match_id], r.runs, bool(r.out), r.match_id, r.innings_no))
    got = TG.after_hundred(two, own).set_index("player")
    seen = 0
    for p, xs in by.items():
        after = [k for k in range(1, len(xs)) if xs[k - 1][1] >= 100]
        if not after:
            assert p not in got.index
            continue
        runs, outs = 0.0, 0.0
        for s in {xs[k][0] for k in after}:
            n, there = sum(xs[k][0] == s for k in after), [x for x in xs if x[0] == s]
            runs += n * sum(x[1] for x in there) / len(there)
            outs += n * sum(x[2] for x in there) / len(there)
        g = got.loc[p]
        assert g.hundreds == sum(x[1] >= 100 for x in xs)
        out_then = sum(xs[k][2] for k in after)                  # (never out in them: no average)
        assert (near(g.next_avg, sum(xs[k][1] for k in after) / out_then) if out_then else np.isnan(g.next_avg)) and near(g.average, runs / outs), p
        seen += len({x[0] for x in xs}) > 1
    assert seen > 3
    # clutch: the pressure games of each format on its own, then the rest of the player's innings in the same formats
    big, fourth = set(), set()
    for s in INT:
        a, b = TD.pressure_games(two, ids(two, s))
        big, fourth = big | a, fourth | b
    bat, _ = TG.clutch(two, own)
    assert len(bat) > 5
    for r in bat.itertuples():
        on = [x for x in by[r.player] if x[3] in big or (x[3], x[4]) in fourth]
        off = [x for x in by[r.player] if not (x[3] in big or (x[3], x[4]) in fourth)]
        both = {x[0] for x in on} & {x[0] for x in off}
        on, off = [x for x in on if x[0] in both], [x for x in off if x[0] in both]
        out_then = sum(x[2] for x in on)
        assert (r.clutch_innings, r.other_innings) == (len(on), len(off)) and (near(r.clutch_avg, sum(x[1] for x in on) / out_then) if out_then else np.isnan(r.clutch_avg))
        u = v = 0.0
        for s in both:
            n, there = sum(x[0] == s for x in on), [x for x in off if x[0] == s]
            u += n * sum(x[1] for x in there) / len(there)
            v += n * sum(x[2] for x in there) / len(there)
        assert near(r.other_avg, u / v), r.player


def test_merit_lists_go_by_how_rare_it_was_in_its_own_competition(two):
    """The biggest match impacts and the heroes in defeat of several formats: ranked by the share of all the matches (innings) of
    the same competition that were as good."""
    d = TG.match_impact(two, ids(two, *INT))
    for s in INT:
        x = PD.match_impact(two, ids(two, s))
        here = d[d.section == s]
        assert len(here) == len(x)
        v = np.sort(x.impact.to_numpy())
        for r in here.sample(25, random_state=1).itertuples():
            assert near(r.share, (len(v) - np.searchsorted(v, r.impact, side="left")) / len(v)) and near(r.times, r.impact / x.impact.mean())
    bat, bowl = TG.heroes_in_defeat(two, ids(two, *INT))
    assert list(bat.share) == sorted(bat.share) and list(bowl.share) == sorted(bowl.share) and set(bat.result) == {"L"}
    sec_of = two.matches.set_index("match_id").section
    inn = PL.innings(two, ids(two, *INT))
    sec = inn.match_id.map(sec_of)
    for r in bat.itertuples():
        there = inn[sec == r.section]
        good = ((there.runs > r.runs) | ((there.runs == r.runs) & (there.balls <= r.balls))).sum()
        assert near(r.share, good / len(there))


def scaled(c, sec, k: int):
    """The same career with every run of one competition worth `k` times as much."""
    x = copy.copy(c)
    x.__dict__ = {a: b for a, b in c.__dict__.items() if a not in ("_kept", "_on_career")}
    here = set(ids(c, sec))
    x.batting = c.batting.assign(runs=np.where(c.batting.match_id.isin(here), c.batting.runs * k, c.batting.runs))
    x.innings = c.innings.assign(runs=np.where(c.innings.match_id.isin(here), c.innings.runs * k, c.innings.runs))
    return x


def test_a_competition_with_more_runs_moves_nobody_up(two):
    """Each competition is set against its own usual before anything is added up: were every run of the T20Is worth three, the
    shares of the usual (fair averages, the scoring of each year, is this total enough) would be exactly the same."""
    more, own = scaled(two, "T20Is", 3), ids(two, *INT)
    a, b = (TG.adjusted_averages(c, own).set_index("player") for c in (two, more))
    assert len(a) > 20 and list(a.index) == list(b.index)
    assert np.allclose(a.adjusted.astype(float), b.adjusted.astype(float), equal_nan=True)
    x, y = (TW.by_year(c, INT) for c in (two, more))
    assert np.allclose(x.runs_per_wicket.astype(float), y.runs_per_wicket.astype(float)) and np.allclose(x.first_innings_avg.astype(float), y.first_innings_avg.astype(float))
    s, t = (TW.par_by_strength(c, own, TW.totals(c, own)) for c in (two, more))
    pd.testing.assert_frame_equal(s, t)
    # (and the plain averages do move, so the check would notice)
    assert not np.allclose(a.average.astype(float), b.average.astype(float), equal_nan=True)


def test_is_this_total_enough_counted_again(two):
    """Several competitions: every first innings of a finished match as a share of its own competition's usual, in tens."""
    own = ids(two, *INT)
    d = TW.totals(two, own)
    first = {}
    for sec in INT:
        f = I.first_innings(two, ids(two, sec))
        usual = f.runs.sum() / len(f)
        first.update({r.match_id: (r.runs / usual * 100, r.outcome) for r in f.itertuples()})
    assert len(d) == len(first) and all(near(r.share, first[r.match_id][0]) for r in d.itertuples())
    for r in TW.par_by_strength(two, own, d).itertuples():                 # (a tie is neither won nor lost, so it's in no share)
        here = [o for s, o in first.values() if o != "tied" and r.low <= math.floor(s / 20) * 20 < r.low + 20]
        won = sum(n * p / 100 for n, p in ((r.stronger_n, r.stronger_pct), (r.weaker_n, r.weaker_pct)) if n)
        assert r.stronger_n + r.weaker_n == len(here) and near(won, here.count("won"))
    c = TW.chance_with(d, 100)
    assert c["at_least"]["matches"] == sum(s >= 100 and o != "tied" for s, o in first.values()) and c["below"]["won"] == sum(o == "won" for s, o in first.values() if s < 100)


def test_breakouts_go_by_the_same_competitions_before(two):
    """Several competitions: a player's year beside their earlier years in the same ones, each as a share of a usual innings."""
    d = TW.player_years(two, INT)
    year = sorted(d.year.unique())[-1]
    bat, bowl = TW.breakouts(two, INT, year)
    assert len(bat) > 3 and len(bowl) > 2
    for job, t in (("bat", bat), ("bowl", bowl)):
        mine = d[(d.job == job) & d.does]
        for r in t.itertuples():
            x = mine[mine.player == r.player]
            now, old = {}, {}
            for q in x.itertuples():
                v = (now if q.year == year else old if q.year < year else {}).setdefault(q.section, [0, 0.0])
                v[0], v[1] = v[0] + q.innings, v[1] + q.value * q.innings
            both = set(now) & set(old)
            n = sum(now[s][0] for s in both)
            assert r.now_innings == n >= 5 and near(r.now, sum(now[s][1] for s in both) / n)
            assert near(r.before, sum(now[s][0] * old[s][1] / old[s][0] for s in both) / n) and near(r.jump, r.now - r.before)


def test_a_season_of_several_is_an_april_to_march_year(two):
    """Every match in one year, a league or tournament whole in the year most of it is played in; and the same on every page."""
    y = TW.years(two, INT + ["Indian Premier League"])
    m = two.matches[two.matches.section.isin(INT + ["Indian Premier League"])].set_index("match_id")
    assert set(y.index) == set(m.index) and all(re.fullmatch(r"\d{4}–\d\d", v) for v in y)
    ipl = m[m.section == "Indian Premier League"]
    assert (ipl.assign(y=y).groupby("season").y.nunique() == 1).all()
    for i in m[(m.section != "Indian Premier League") & (m.event == m.section)].index[:200]:
        d = m.date[i]
        assert int(y[i][:4]) == (d.year if d.month >= 4 else d.year - 1)
    assert dict(TPG.year_labels(two, INT + ["Indian Premier League"])) == dict(y)


# --------------------------------------------------------------------------- names, "Overall", every page
def test_a_competitions_short_name_is_the_same_in_the_pages_and_on_the_server():
    """The short names are kept twice (the pages' and the server's): the same list, and none lost in a comment."""
    text = (ROOT / "web/src/format.ts").read_text(encoding="utf-8")
    text = re.sub(r"(^|\s)//.*", "", text)          # (what is in a comment isn't in the list)
    got = {}
    for name in ("FORMAT", "SHORT"):
        body = re.search(rf"const {name}: Record<string, string> = \{{(.*?)\n?\}};", text, re.S).group(1)
        got.update({a or b: v for a, b, v in re.findall(r'(?:"([^"]+)"|(\w+)): "([^"]+)"', body)})
    assert got == BRIEF
    long = sorted({name for name, *_ in KNOWN.values() if brief(name) == name and len(name) > 16})
    assert not long, f"no short name for {long}"
    assert brief("County Championship · Division 1") == "County D1" and brief("Tour matches · First-class") == "Tour FC"


def bad(x, at="") -> list[str]:
    """Every part of an answer that couldn't be worked out."""
    out = []
    if isinstance(x, dict):
        if x.get("missing"):
            out.append(f"{at}: {x['missing']}")
        out += [e for k, v in x.items() if k != "missing" for e in bad(v, f"{at}.{k}")]
    elif isinstance(x, list):
        out += [e for i, v in enumerate(x[:40]) for e in bad(v, f"{at}[{i}]")]
    return out


def ticked_of(d: dict):
    return d.get("ticked") if "ticked" in d else (d.get("page") or {}).get("ticked")


def tabs_of(which: str) -> list[str]:
    from server import analyticspage, insightspage, leaderspage, storiespage
    return dict(stories=storiespage.TABS, analytics=analyticspage.TABS, insights=insightspage.TABS, rankings=leaderspage.RANK_TABS, hall=leaderspage.HALL_TABS,
                team=TPG.TABS)[which]


# the pages with the picker, and every tab of theirs
PAGES = [(f"/api/{w}?tab={t}&", t) for w in ("stories", "analytics", "insights", "rankings", "hall") for t in tabs_of(w)] + \
    [(f"/api/team?team=India&tab={t}&", t) for t in tabs_of("team")] + \
    [(p, "") for p in ("/api/statbystat?", "/api/records?", "/api/rivalries?", "/api/compare?", "/api/teamvteam?a=India&", "/api/teamleaders?", "/api/player?name=J Bumrah&",
                       "/api/xray?team=India&", "/api/myteam?")]
ONE_AT_A_TIME = {"Score to aim for", "Chase calculator", "The captain's handbook", "Team ratings"}


@pytest.mark.parametrize("path,tab", PAGES, ids=[re.sub(r"[?&].*?tab=|[?&]$|/api/", " ", p).strip() for p, _ in PAGES])
def test_every_page_opens_overall_on_one_and_on_two(every, path, tab):
    """Every page and tab: Overall, one competition, and two together, nothing missing, and it counts exactly the ones asked for
    (one at a time only where mixing would be wrong, and then it says why)."""
    c = every.app.state.site.career()
    theirs = lambda secs: [s for s in ordered(c.matches, secs)]     # noqa: E731
    m = c.matches
    if "team=India" in path or "myteam" in path:      # (Team vs team takes any two teams: every competition is offered)
        m = m[(m.home == "India") | (m.away == "India")]
    elif "/api/player" in path:
        m = m[m.match_id.isin(c.bowling[c.bowling.player == "J Bumrah"].match_id)]
    all_, checked = theirs(m.section.unique()), 0
    picks = [("Overall", all_), (all_[0], all_[:1]), ("|".join(all_[:2]), all_[:2])] if len(all_) > 1 else [("Overall", all_), (all_[0], all_)]
    for asked, want in picks:
        if tab == "Month by month":       # (one side's season: every format it plays, or the ones ticked there)
            d = every.json(f"{path}team=India&formats={'' if asked == 'Overall' else asked}")
            assert not bad(d) and (d["ticked"] or d["formats"]) == ([s for s in d["formats"] if s in asked.split("|")] or d["formats"]), (asked, d["ticked"])
            checked += 1
            continue
        d = every.json(f"{path}section={asked}")
        assert not bad(d), (path, asked, bad(d)[:3])
        got = ticked_of(d)
        if got is None:
            continue
        checked += 1
        if tab in ONE_AT_A_TIME:
            assert len(got) == 1 and "One competition at a time" in d["one_only"], (path, asked, got)
        else:
            assert set(got) <= set(want) and (got == want or d.get("options") or "matches" in str(d.get("choices"))[:300]), (path, asked, got, want)
            assert len(got) == len(want) or len(got) > 1 or asked != "Overall" or len(d.get("options") or [1]) == 1, (path, asked, got)
    assert checked or path.startswith(("/api/xray", "/api/myteam", "/api/player")), path


def test_overall_is_remembered_from_page_to_page(every):
    """Overall ticked on one page: the next opens on every competition too, and stays Overall when a new competition begins."""
    r = every.post("/api/remember", dict(kind="section", value="Overall"))
    try:
        assert r[0] == 200
        d = every.json("/api/stories")
        c = every.app.state.site.career()
        assert d["ticked"] == ordered(c.matches, c.matches.section.unique())
        t = every.json("/api/team?team=India")["page"]
        played = c.matches[(c.matches.home == "India") | (c.matches.away == "India")].section
        assert t["ticked"] == ordered(c.matches, played.unique())
    finally:
        every.post("/api/remember", dict(kind="section", value="Tests"))


def test_no_page_is_without_the_picker_unless_it_says_why():
    """Every page with a competition or format picker lets several be ticked; the ones that take one at a time are on this list,
    each with its line on the page saying why (the owner's rule of 23 December)."""
    one = {"Preview.tsx": "It plans one match, so it stays with one format", "Planner.tsx": "Everything here plans one match, so it stays with one competition",
           "Competitions.tsx": "One at a time: a points table, a bracket and a title race belong to one competition", "Leaders.tsx": "one_only", "Insights.tsx": "one_only",
           "Fixtures.tsx": ""}          # (adding and changing your fixtures: each match has one format)
    for f in sorted((ROOT / "web/src/pages").glob("*.tsx")):
        text = re.sub(r"\s+", " ", f.read_text(encoding="utf-8"))
        single = re.findall(r'<Pick (?:key="\w+" )?label="(?:Competition|Format|Formats)"', text)
        assert not single or f.name in one, f"{f.name} takes one competition at a time: let several be ticked, or say why"
        if single:
            assert one[f.name] in text, f"{f.name} doesn't say why it takes one at a time"
    several = [f.name for f in (ROOT / "web/src/pages").glob("*.tsx") if re.search(r"<Formats |<FormatTicks |<Drop label=\"(Competition|Formats)\"", f.read_text(encoding="utf-8"))]
    assert set(several) >= {"Stories.tsx", "Insights.tsx", "Leaders.tsx", "Teams.tsx", "TeamVsTeam.tsx", "Rivalries.tsx", "TeamLeaders.tsx", "Compare.tsx", "Players.tsx",
                            "Matches.tsx", "MyTeam.tsx", "Honours.tsx", "SeriesMarks.tsx", "Review.tsx", "Season.tsx", "Fixtures.tsx"}


def test_exactly_enough_over_several_formats_is_enough(monkeypatch):
    """A batter out 2 times of 15 needed in one format, 2 of 12 and 7 of 10 in the others has exactly enough; added up it's 0.9999999999999999, and they were "still settling" (deep check 58, 29 December)."""
    import pandas as pd
    from ccstats import players as PL
    from ccstats import together as TG
    need, outs = {"a": "t20", "b": "one", "c": "multi"}, {"a": 2, "b": 2, "c": 7}
    monkeypatch.setattr(TG, "apart", lambda career, ids: [(k, k) for k in need])
    monkeypatch.setattr(PL, "adjusted_averages", lambda career, own, n: pd.DataFrame([dict(player="A", innings=outs[own] + 2, runs=100, outs=outs[own], adj_runs=100.0, team="X")]))
    monkeypatch.setattr(PL, "kind_of_ids", lambda career, own: need[own])
    monkeypatch.setattr(PL, "innings", lambda career, own: pd.DataFrame(dict(runs=[300], out=[10])))
    assert TG._fair(None, None, "bat", 1).tag.tolist() == ["reliable"]

