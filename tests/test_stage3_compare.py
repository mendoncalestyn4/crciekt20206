"""Stage 3, Compare players (your answers 12, 15, 16, 22): up to four players, the competition dropdown with tick boxes
(runs above average and runs saved each against its own competition when several are ticked), every figure equal to
the Stat by stat tables, the career curves counted again from the scorecards, and "plays like" counted again by hand
(inside one competition only, the nearest on the figures it says, the player never matched with himself)."""

from __future__ import annotations

import json
import math

import numpy as np
import pytest

from ccstats import compare as CP
from ccstats import deep as D
from ccstats import demo_league as DL
from ccstats import leaders as L
from ccstats.loader import Career
from ccstats.stats import Scope, signed_num
from server import comparepage as CPg
from serverkit import FIXTURES


@pytest.fixture(scope="module")
def career():
    c = Career.build("Test career", [(f.name, f.read_bytes()) for f in FIXTURES])
    c.count_fielding = False
    return c


@pytest.fixture(scope="module")
def league():
    files = DL.generate((2026, 2027, 2028))
    c = Career.build("Demo", [(n, t.encode() if isinstance(t, str) else t) for n, t in files])
    c.count_fielding = False
    return c


def page(c, **q):
    return CPg.compare_page(c, {k: str(v) for k, v in q.items()}, ["India"])


def test_defaults_and_at_most_four(career):
    d = page(career, section="ODIs")
    assert len(d["players"]) == 2 and d["ticked"] == ["ODIs"]
    names = d["names"][:6]
    d = page(career, section="ODIs", players="|".join(names))
    assert d["players"] == names[:4]
    assert page(career, section="ODIs", players="Nobody|Else")["players"] == d["players"][:0] + page(career, section="ODIs")["players"]


def test_figures_equal_stat_by_stat(career):
    for disc in ("Batting", "Bowling"):
        d = page(career, section="ODIs|T20Is", disc=disc)
        table, _ = L.tables(career, Scope(sections=["ODIs", "T20Is"]), disc)
        t = table.set_index("player")
        col = "runs_above_average" if disc == "Batting" else "runs_saved"
        label = "Runs added" if disc == "Batting" else "Runs saved"
        row = next(r for r in d["summary"]["rows"] if r[0] == label)
        for p, v in zip(d["players"], row[1:]):
            assert v == signed_num(t.loc[p, col])
        # the fight card, several formats: a rate is each one's against its own usual, added up; the plain figure small beside it
        rows, i = d["fight"]["rows"], L.stats_for(L.board(career, Scope(sections=["ODIs", "T20Is"]), disc, "").base, disc)
        assert d["combined"] and {r["usual"] for r in rows} == {"", "against the usual in each", "% of a usual innings in each"}
        for r in rows:
            st = next(s for s in i if s.id == r["id"])
            if r["usual"] == "against the usual in each":
                fair, _ = D.fair_index(career, Scope(sections=["ODIs", "T20Is"]), disc, st.id, "section")
                assert r["values"] == [f"{1 + fair[p] / 100:.1f}×" if p in fair and fair[p] >= 150 else f"{fair[p]:+.0f}%".replace("-", "−").replace("+0%", "0%").replace("−0%", "0%") if p in fair else "–" for p in d["players"]], r
        assert d["fight"]["score"] == [sum(r["won"][k] and sum(r["won"]) == 1 for r in rows) for k in range(len(d["players"]))]
    d = page(career, section="ODIs")
    assert any(r["usual"].startswith("usual ") for r in d["fight"]["rows"]) and not any("in each" in r["usual"] for r in d["fight"]["rows"])


def test_whose_is_it_and_the_three_rounds_counted_again(league):
    """What stands where the career curves did (32F, 32H): both players' totals on the cards, and the start, the peak and now from their own innings."""
    sec = league.matches.section.iloc[0]
    d = page(league, section=sec)
    m = league.matches.set_index("match_id")
    b = league.batting[league.batting.did_bat & league.batting.match_id.map(m.section).eq(sec)]
    own = {p: b[b.player == p].assign(date=lambda x: x.match_id.map(m.date)).sort_values(["date", "match_id", "innings_no"], kind="stable") for p in d["things"]["players"]}
    card = {c["name"]: c for c in d["things"]["cards"]}
    assert card["Runs"]["values"] == [f"{x.runs.sum():,}" for x in own.values()] and card["Highest score"]["values"] == [str(x.runs.max()) for x in own.values()]
    assert card["Runs"]["own"] == [x.runs.sum() == max(y.runs.sum() for y in own.values()) and len({y.runs.sum() for y in own.values()}) > 1 for x in own.values()]
    r = d["rounds"]
    for row, cut in ((r["rows"][0], lambda x: x.head(r["n"])), (r["rows"][2], lambda x: x.tail(r["n"]))):
        for v, x in zip(row["values"], own.values()):
            assert v == pytest.approx(cut(x).runs.sum() / cut(x).out.sum(), abs=0.006)


def test_plays_like_counted_again(league):
    sec = league.matches.section.iloc[0]
    for disc in ("Batting", "Bowling"):
        pool = CP._pool(league, sec, [], disc)
        cols = [c for c, _ in CP.FEATURES[disc]]
        x = pool[cols].astype(float)
        z = ((x - x.median()) / x.std(ddof=0)).fillna(0)
        me = pool.player.iloc[0]
        got = CP.plays_like(league, sec, [], me, disc)
        assert len(got) == 3 and me not in set(got.player)
        mz = z[pool.player == me].iloc[0]
        by_hand = {p: 100 * math.exp(-float(np.mean([(z.loc[i, c] - mz[c]) ** 2 for c in cols])) / 2)
                   for i, p in pool.player.items() if p != me}
        best = sorted(by_hand.items(), key=lambda kv: (-kv[1], kv[0]))[:3]
        assert list(got.player) == [p for p, _ in best]
        assert list(got.alike.round(6)) == [round(v, 6) for _, v in best]
        # only players of this one competition
        ids = set(league.matches[league.matches.section == sec].match_id)
        b = league.batting if disc == "Batting" else league.bowling
        assert set(got.player) <= set(b[b.match_id.isin(ids)].player)


def test_plays_like_on_the_page(league):
    sec = league.matches.section.iloc[0]
    pool = CP._pool(league, sec, [], "Batting")
    four = list(pool.player[:4])
    d = page(league, section=sec, players="|".join(four), like=four[1])
    assert d["like"]["player"] == four[1] and d["like"]["full"] and len(d["like"]["rows"]) == 3
    d = page(league, section=sec, players=four[0])
    assert not d["like"]["full"]


@pytest.mark.parametrize("which", ["career", "league"])
def test_every_competition_season_and_discipline(career, league, which):
    c = career if which == "career" else league
    for disc in ("Batting", "Bowling"):
        for sec in c.matches.section.unique():
            for season in [""] + sorted(map(str, c.matches[c.matches.section == sec].season.unique())):
                assert json.dumps(page(c, section=sec, season=season, disc=disc))


def test_empty_career_and_odd_addresses(career):
    assert CPg.compare_page(Career.build("Empty", []), {}, [])["none"]
    for q in (dict(section="x"), dict(disc="x"), dict(season="x"), dict(like="Nobody")):
        assert json.dumps(page(career, **q))
