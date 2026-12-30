"""What a player is worth in runs ("Runs added", "Runs saved"), and when somebody is called clearly ahead or fading (check 77, 25 December). The owner, of the fight card: "How is it 721 above
average see if this is a bug": it was a whole career's total, it counted a batter's speed and never that they stay in (a bowler's wickets did count), and one chart had a rule of its own. So: one
rule for the whole site, both halves of the job in it, what everybody added comes to nothing, and every word like "clearly" goes by how much luck alone makes of so many innings."""

from __future__ import annotations

import re

import numpy as np
import pandas as pd
import pytest

import longcareer as LC
from ccstats import arc as ARC
from ccstats import insights as I
from ccstats import leaders as L
from ccstats import togetherwhole as TW
from ccstats import versuslook as VL
from ccstats.loader import Career
from ccstats.stats import KIND, WICKET_VALUE, Scope, UsualBatter, player_tables, runs_saved, stat_definitions, worth_words
from fakecareer import Book
from server import comparepage as CPg
from server import insightspage as IP
from server import leaderspage as LP


@pytest.fixture(scope="module")
def two():
    """Two made-up seasons of every kind of cricket (1,278 matches)."""
    c = Career.build("Two seasons", [(n, t.encode()) for n, t in LC.generate(seasons=2)])
    c.count_fielding = False
    return c


def _kinds(c) -> dict[str, str]:
    m = c.matches.drop_duplicates("section")
    return {s: KIND.get(f, "t20") for s, f in zip(m.section, m.format)}


def _place(b: pd.DataFrame) -> pd.Series:
    """Each innings' place: one where fewer than twenty have been out goes with the next, until there are twenty between them; what's left over at the end with the last that had enough."""
    outs, groups = b.groupby("position").out.sum().to_dict(), [[]]
    for p in range(1, 12):
        groups[-1].append(p)
        if sum(outs.get(q, 0) for q in groups[-1]) >= 20:
            groups.append([])
    if len(groups) > 1:
        left = groups.pop()
        groups[-1] += left
    return b.position.map({p: g[0] for g in groups for p in g})


def test_what_a_batter_adds_counted_innings_by_innings(two):
    """Every batter of every competition, counted again an innings at a time."""
    seen = 0
    for sec, kind in _kinds(two).items():
        ids = set(two.matches.match_id[two.matches.section == sec])
        b = two.batting[two.batting.match_id.isin(ids) & two.batting.did_bat].copy()
        b["out"], b["at"] = b.out.astype(float), _place(b.assign(out=b.out.astype(float)))
        g = b.groupby("at")[["runs", "balls", "out"]].transform("sum")
        if kind == "multi":
            v = b.runs - b.out * (g.runs / g.out.where(g.out > 0)).fillna(0)
            v = v.where(g.out > 0, 0)
        else:
            v = b.runs - b.balls * g.runs / g.balls + (b.balls * g.out / g.balls - b.out) * WICKET_VALUE[kind]
        want = v.groupby(b.player).sum()
        got = player_tables(two, Scope(sections=[sec]))[0].set_index("player")
        got = got[got.innings > 0].runs_above_average
        assert set(got.index) == set(want.index) and np.allclose(got.sort_index(), want.sort_index(), atol=1e-6), sec
        seen += len(got)
    assert seen > 500


def test_one_rule_for_every_page(two):
    """Team v team's chart and the leaders' figures say the same of everybody (there were two rules: one counted the wicket, one didn't)."""
    for sec in ("Tests", "ODIs", "T20Is"):
        m = two.matches[two.matches.section == sec]
        ids = list(m.match_id)
        d = pd.concat([VL.added(two, [(ids, ids)], t) for t in sorted(set(m.home) | set(m.away))]).groupby("player")[["bat", "ball"]].sum()
        bat, bowl, _, _ = player_tables(two, Scope(sections=[sec]))
        for col, t, c in (("bat", bat[bat.innings > 0], "runs_above_average"), ("ball", bowl, "runs_saved")):
            assert np.allclose(d[col].reindex(t.player).to_numpy(), t[c].to_numpy(), atol=1e-6), (sec, col)


def test_what_everybody_added_comes_to_nothing(two):
    """Somebody's plus is somebody else's minus, in every competition and every season of it, with the bat and with the ball."""
    n = 0
    for (sec, season), g in two.matches.groupby(["section", "season"]):
        bat, bowl, _, _ = player_tables(two, Scope(sections=[sec], seasons=[season]))
        assert abs(bat.runs_above_average.sum()) < 1e-6 and abs(bowl.runs_saved.sum()) < 1e-6, (sec, season)
        n += 1
    assert n >= 20


def test_both_halves_of_the_job_count_and_the_place_is_their_own():
    """Thirty innings at each place: openers score fast, number elevens don't last. Doing what's usual in your place is nothing added, for either; the same runs from the same balls for
    fewer times out is more, and so is making them faster."""
    pos = np.repeat([1, 11], 30)
    runs, balls, outs = np.where(pos == 1, 30, 3), np.where(pos == 1, 20, 5), np.ones(60)
    for kind, wicket in (("t20", 8), ("one", 14)):
        u = UsualBatter(kind, pos, runs, balls, outs)
        me = lambda p, r, b, o: float(u.added([0], 1, [p], [r], [b], [o])[0])     # noqa: E731,B023
        assert me(1, 30, 20, 1) == me(11, 3, 5, 1) == 0
        assert me(1, 30, 20, 0) == wicket and me(11, 3, 5, 0) == wicket              # (one time out fewer than usual)
        assert me(1, 36, 20, 1) == 6 and me(1, 30, 24, 1) == pytest.approx(30 - 36 + (24 / 20 - 1) * wicket)
        assert me(11, 30, 20, 1) > me(1, 30, 20, 1)
    u = UsualBatter("multi", pos, runs, balls, outs)
    assert float(u.added([0], 1, [1], [100], [150], [1])[0]) == 70 and float(u.added([0], 1, [11], [100], [150], [1])[0]) == 97
    # a place where hardly anybody has been out shares its usual with the others like it; nobody out at all: nothing to go by
    thin = UsualBatter("t20", [9, 10], [10, 20], [10, 10], [1, 1])
    assert float(thin.added([0, 1], 2, [9, 10], [10, 20], [10, 10], [1, 1]).sum()) == 0
    assert np.isnan(UsualBatter("multi", [1, 2], [5, 0], [9, 3], [0, 0]).added([0, 1], 2, [1, 2], [5, 0], [9, 3], [0, 0])).all()
    # the ball: the runs and the wickets
    assert runs_saved("t20", 24, 20, 2, (240, 300, 10)) == (24 * 300 / 240 - 20) + (2 - 1) * 8
    assert runs_saved("one", 60, 40, 0, (600, 500, 0)) == 10                                     # (nobody has a wicket: the runs alone)
    assert runs_saved("multi", 120, 40, 2, (1200, 600, 20)) == 20


def test_an_innings_of_theirs_several_formats_together(two):
    """One competition: runs an innings. Several: a share of a usual innings in each, added up, so a Test innings and a T20 one count alike."""
    secs = ["Tests", "T20Is"]
    for disc, col in (("Batting", "runs_above_average"), ("Bowling", "runs_saved")):
        one = L.an_innings(two, Scope(sections=["Tests"]), disc)
        t = {s: dict(zip(("bat", "bowl", "f", "base"), player_tables(two, Scope(sections=[s])))) for s in secs}
        d = {s: t[s]["bat" if disc == "Batting" else "bowl"].set_index("player") for s in secs}
        p = next(x for x in one.index if x in d["T20Is"].index and d["T20Is"].innings[x] > 0)
        assert one[p] == pytest.approx(d["Tests"][col][p] / d["Tests"].innings[p])
        ids = {s: set(two.matches.match_id[two.matches.section == s]) for s in secs}
        if disc == "Batting":
            usual = {s: two.batting[two.batting.match_id.isin(ids[s]) & two.batting.did_bat].runs.mean() for s in secs}
        else:
            usual = {s: two.bowling[two.bowling.match_id.isin(ids[s]) & (two.bowling.balls > 0)].runs.mean() for s in secs}
        both = L.an_innings(two, Scope(sections=secs), disc)
        assert both[p] == pytest.approx(sum(d[s][col][p] for s in secs) / sum(d[s].innings[p] * usual[s] for s in secs) * 100, rel=1e-9)


def test_the_fight_card_says_what_can_be_believed(two):
    """Runs added are for each innings, with a sign, the whole of them small beside it; the round goes to the better innings, not the longer career; "the clearest round" is never a figure
    round nought (its gap is always many times itself), and a % against the usual is compared as what it is a % of."""
    for sec, one in (("T20Is", True), ("Tests", True), ("Tests|T20Is", False)):
        for disc, name in (("Batting", "Runs added"), ("Bowling", "Runs saved")):
            d = CPg.compare_page(two, dict(section=sec, disc=disc), [])
            f = d["fight"]
            r = f["rows"][[x["label"].startswith(name) for x in f["rows"]].index(True)]
            each = L.an_innings(two, Scope(sections=sec.split("|")), disc)
            assert r["label"] == f"{name} an innings" and r["usual"]
            for p, v, s in zip(d["players"], r["values"], r["small"]):
                assert re.fullmatch(r"0|[+−][\d,]+\.\d" if one else r"0%|[+−]\d+%", v), v
                assert float(v.strip("%").replace("−", "-").replace(",", "")) == pytest.approx(each[p], abs=0.051 if one else 0.51)
                assert re.fullmatch(r"(0|[+−][\d,]+) in all", s), s
            best = max(d["players"], key=lambda p: each[p])
            if sum(r["won"]) == 1:
                assert d["players"][r["won"].index(True)] == best
            assert name.lower() not in f["tell"].lower(), f["tell"]
            # the clearest and the closest, worked out again from what the card prints
            gaps = {}
            for x in f["rows"]:
                if x["label"].startswith(name) or sum(x["won"]) != 1:
                    continue
                a, b = (float(v.strip("%").replace("−", "-").replace(",", "")) for v in x["values"])
                if not x["usual"] and max(a, b) < 10:          # (2 chases finished against 1 isn't a clear round)
                    continue
                a, b = (100 + a, 100 + b) if x["usual"] == "against the usual in each" else (a, b)
                gaps[x["label"]] = abs(a - b) / ((abs(a) + abs(b)) / 2)
            if not gaps:
                assert not f["tell"]
                continue
            said = re.match(r"The clearest round: (.+?), ", f["tell"])[1].lower()
            assert gaps[next(k for k in gaps if k.lower() == said)] > 0.93 * max(gaps.values()), (f["tell"], gaps)


def test_what_a_figure_is_is_said_for_every_kind_ticked(two):
    """With several formats ticked the words were the most common one's only, and "Chases finished" was gone when that was a Test."""
    say = lambda secs: {s.id: s.definition for s in stat_definitions(player_tables(two, Scope(sections=secs))[3])["bat"]}      # noqa: E731
    t, w, both = say(["Tests"]), say(["T20Is"]), say(["Tests", "T20Is", "ODIs"])
    assert "times out" in t["runs_above_average"] and "balls" not in t["runs_above_average"] and "chases_finished" not in t
    assert "8 runs" in w["runs_above_average"] and "20 or more of their own" in w["chases_finished"] and "multi-day" not in w["strike_rate"]
    assert all(x in both["runs_above_average"] for x in ("8 runs in a T20", "14 runs in a one-day game", "over several days"))
    assert "20 or more in a T20 and 30 or more in a one-day game" in both["chases_finished"] and "multi-day" in both["strike_rate"]
    few = Scope(sections=["Tests", "T20Is"], only=(*two.matches.match_id[two.matches.section == "Tests"], *two.matches.match_id[two.matches.section == "T20Is"][:3]))
    assert "chases_finished" in {s.id for s in stat_definitions(player_tables(two, few)[3])["bat"]}
    for kinds in (("multi",), ("one",), ("t20",), ("one", "t20"), ("multi", "one", "t20")):
        for side in ("bat", "bowl"):
            text = worth_words(kinds, side)
            assert text.count(".") == 2 and "  " not in text and ("multi" in kinds) == ("for as many" in text), text


def test_the_leaders_say_it_with_its_sign(two):
    for disc, stat, name in (("Batting", "runs_above_average", "Runs added"), ("Bowling", "runs_saved", "Runs saved")):
        for sec in ("T20Is", "Tests|T20Is"):
            d = LP.stat_by_stat(two, dict(section=sec, disc=disc, stat=stat, top="all", min="0"), [])
            assert d["statdef"]["label"] == name and all(re.fullmatch(r"0|[+−][\d,]+", r["text"]) for r in d["bars"]["rows"])
            assert name in d["table"]["cols"] and re.search(r", [+−][\d,]+$", d["bars"]["best"])
            each = d["look"]["each"]
            assert all(re.fullmatch(r"0%?|[+−][\d.,]+%?", r["good"]) for r in each["rows"]) and each["average"] == 0
            assert each["rows"][0]["good"].endswith("%") == ("|" in sec)


# --------------------------------------------------------------------------- ahead, behind, fading: more than luck
def test_how_much_an_innings_goes_up_and_down_counted_again(two):
    for sec, kind in _kinds(two).items():
        ids = set(two.matches.match_id[two.matches.section == sec])
        b = two.batting[two.batting.match_id.isin(ids) & two.batting.did_bat]
        cols = (b.position, b.runs, b.balls, b.out.astype(float))
        v = pd.Series(UsualBatter(kind, *cols).added(np.arange(len(b)), len(b), *cols)).fillna(0)
        who = b.player.reset_index(drop=True)
        off = ((v - v.groupby(who).transform("mean")) ** 2).sum()
        start = ARC.WOBBLE["bat"][kind]
        assert ARC.wobble(two, sec)["bat"] == pytest.approx(np.sqrt((off + 100 * start ** 2) / (len(v) - who.nunique() + 100)), abs=0.0051), sec


def test_ahead_and_fading_are_more_than_luck_in_every_format(two):
    """With innings dealt out at random between a player's seasons (nobody changes), about one in twenty is called ahead, as many behind, and as many fading, whatever the format."""
    rnd = np.random.default_rng(5)
    for kind, size in (("t20", 10.2), ("one", 16.0), ("multi", 34.3)):
        rows = []
        for p in range(1500):
            for n in (1, 2, 3):
                k = int(rnd.integers(5, 40))
                rows.append(dict(player=f"P{p}", job="bat", season=str(2030 + n), n=n, innings=k, value=float(rnd.normal(0, size) / np.sqrt(k)), from_start=False, teams="A", luck=size ** 2 / k))
        v = ARC.verdicts(None, "x", pd.DataFrame(rows))
        share = v.verdict.value_counts(normalize=True)
        assert 0.03 < share["ahead"] < 0.075 and 0.03 < share["behind"] < 0.075, (kind, dict(share))
    # the bar itself, and it's the same one for the breakouts and for several formats together
    sec, kind = "T20Is", "t20"
    seasons = sorted(two.matches[two.matches.section == sec].season.unique())
    bat, bowl = I.breakouts(two, sec, seasons[-1], 3)
    one = ARC.wobble(two, sec)
    for d, job in ((bat, "bat"), (bowl, "bowl")):
        assert len(d) and np.allclose(d.fade, 1.64 * one[job] * np.sqrt(1 / d.now_innings + 1 / d.before_innings))
    y = TW.years(two, [sec]).max()
    got, _ = TW.breakouts(two, [sec], y, 3)
    d = TW.player_years(two, [sec])
    for r in got.head(5).itertuples():
        w = d[(d.player == r.player) & (d.job == "bat") & (d.year == y)].wob.iloc[0]
        assert r.fade == pytest.approx(1.64 * w * np.sqrt(1 / r.now_innings + 1 / r.before_innings))


def test_the_arc_sets_one_season_against_the_same_season():
    """The usual curve ends at the 3rd season. Somebody whose next season with enough innings is their 9th can't be set against it; whoever has a 2nd and a 9th is compared at the 2nd, in both
    halves of the sentence (they were set against the usual at the curve's end: a player who hadn't changed was "ahead")."""
    row = lambda p, n, v: dict(player=p, job="bat", season=str(2030 + n), n=n, innings=30, value=v, from_start=False, teams="A", luck=1.0)     # noqa: E731
    per = pd.DataFrame([row(f"U{i}", n, v) for i in range(4) for n, v in ((1, 0.0), (2, 5.0), (3, 12.0))] + [row("Gap", 1, 2.0), row("Gap", 9, 30.0)] + [row("Two", 1, 1.0), row("Two", 2, 6.0), row("Two", 9, -20.0)])
    v = ARC.verdicts(None, "Tests", per).set_index("player")
    assert "Gap" not in v.index and set(v.index) == {"U0", "U1", "U2", "U3", "Two"}
    two_ = v.loc["Two"]
    assert (two_.first_n, two_.last_n, two_.own, two_.verdict) == (1, 2, 5.0, "on") and two_.usual == pytest.approx(5.0) and v.loc["U0"].last_n == 3
    text = ARC.sentence(two_.rename({}).to_frame().T.assign(job="bat").iloc[0], "Tests")
    assert text.startswith("Batting in Tests: 5.0 more runs added an innings in their 2nd season here than in their 1st")


def test_the_words_of_it_on_the_pages(two):
    """No page says "above average" of a player's runs any more, and the notes say how the bar is set."""
    m = two.matches[two.matches.section == "T20Is"]
    season = str(sorted(m.season.unique())[-1])
    d = IP.insights_page(two, dict(tab="Breakout players", section="T20Is", season=season), ["India"])
    assert "runs added an innings by a batter, runs saved by a bowler" in d["improved"]["is_"] and "luck alone" in (d["fading"].get("note") or d["fading"]["none"])
    d = IP.insights_page(two, dict(tab="Career arc", section="T20Is"), ["India"])
    assert "luck alone" in d["arc_note"] and "above average" not in str(d)
