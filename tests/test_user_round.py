"""What a player managing a country found: Team vs team's Home / Away, the Teams page's Home / Away for the whole
page, Opponent preview's team and opponent boxes, the next opponent from the schedule, the season calendar (April
to March, with the series still to come), every page opening on your team, and the question that asks which teams
you play as once and saves the answer."""
import json
from pathlib import Path

import pandas as pd
import pytest

from ccstats import fixtures as F
from ccstats import teamplay as TP
from ccstats.loader import Career
from ccstats.local import CareerSettings, CareerStore
from ccstats.stats import Scope

ROOT = Path(__file__).parent.parent
FIXTURES = sorted((Path(__file__).parent / "fixtures").glob("*.txt"))


@pytest.fixture(scope="module")
def career():
    return Career.build("User round", [(p.name, p.read_bytes()) for p in FIXTURES])


def ok(at):
    assert not at.exception, [e.message for e in at.exception]
    assert not [w for w in at.warning if "couldn't be shown" in w.value], [w.value for w in at.warning]
    assert not at.error, [e.value for e in at.error]


def text(at) -> str:
    return " ".join([m.value for m in at.markdown] + [c.value for c in at.caption] + [i.value for i in at.info])


def seg(at, label):
    return next(s for s in at.main.segmented_control if s.label == label)


# --------------------------------------------------------------------------- Team vs team: where


def test_scope_neutral_venue(career):
    m = career.matches
    ids = Scope(sections=["ODIs"], team="England", venue="neutral").match_ids(m)
    assert set(m[m.match_id.isin(ids)].neutral) <= {True}


# --------------------------------------------------------------------------- Teams page: Home / Away for the whole page


def test_after_result_and_revenge_by_venue(career):
    ids = career.matches[career.matches.section == "ODIs"].match_id
    g = TP.games(career, ids)
    for venue in ("home", "away"):
        a = TP.after_result(career, ids, "India", venue=venue)
        assert a.played.sum() <= (g[(g.team == "India") & (g.venue == venue)]).shape[0]
        r = TP.revenge(career, ids, "India", venue=venue)
        assert r["revenge"]["played"] + r["other"]["played"] == ((g.team == "India") & (g.venue == venue)).sum()


# --------------------------------------------------------------------------- Opponent preview


def test_upcoming(career):
    fx = F.make_series("India", "Pakistan", "ODI", 2, "away", "2026-11") + F.make_series("India", "England", "Test", 1,
                                                                                         "home", "2027-02")
    up = F.upcoming(career, fx, ["India"])
    # the last game of the West Indies series under way comes first, then the schedule in order
    assert list(up.opponent) == ["West Indies", "Pakistan", "Pakistan", "England"]
    assert list(up.no) == [3, 1, 2, 1]
    assert F.upcoming(career, fx, []).empty


# --------------------------------------------------------------------------- the season calendar


# --------------------------------------------------------------------------- every page opens on your team


# --------------------------------------------------------------------------- which teams do you play as?


def test_settings_keep_the_answer_and_read_old_and_new_files(tmp_path, career):
    store = CareerStore(tmp_path / "home")
    store.save(career, CareerSettings(name=career.name, my_teams=["India"], teams_asked=True))
    _, s = store.load_settings(career.name)
    assert s.teams_asked
    # a save from the folder watcher with an older copy of the settings never loses it
    store.save(career, CareerSettings(name=career.name))
    _, s = store.load_settings(career.name)
    assert s.teams_asked and s.my_teams == ["India"]
    # an older settings file (no teams_asked) and a newer one (a key this version doesn't know) both load
    f = store._dir(career.name) / "settings.json"
    raw = json.loads(f.read_text())
    raw.pop("teams_asked")
    raw["from_the_future"] = 1
    f.write_text(json.dumps(raw))
    _, s = store.load_settings(career.name, fresh=True)
    assert s.teams_asked is False and s.my_teams == ["India"]


# --------------------------------------------------------------------------- T20: the fifty is the big score


# --------------------------------------------------------------------------- change or delete your schedule
def test_schedule_items_change_and_delete():
    fx = (F.make_series("India", "England", "Test", 3, "away", "2027-01")
          + F.make_tournament("India", "T20 World Cup", "T20I", "2027-06", 7)
          + F.make_series("Mumbai Indians", "Chennai Super Kings", "T20", 1, "home", "2027-04"))
    items = F.schedule_items(fx, "India")
    assert [(i["kind"], i["n"], i["opponent"], i["venue"], i["month"]) for i in items] == [
        ("series", 3, "England", "away", "2027-01"), ("tournament", 1, "", "", "2027-06")]
    new = F.make_series("India", "England", "Test", 5, "home", "2027-02")
    fx2 = F.replace_item(fx, "India", items[0]["series"], new)
    assert len(fx2) == len(fx) + 2 and fx2[:5] == new  # in its place, the rest untouched
    assert [i["n"] for i in F.schedule_items(fx2, "India")] == [5, 1]
    kept, gone = F.delete_item(fx2, "India", new[0]["series"])
    assert len(gone) == 5 and all(r["series"] != new[0]["series"] for r in kept)
    kept_all, gone_all = F.delete_item(fx2, "India")
    assert [r["team"] for r in kept_all] == ["Mumbai Indians"] and len(gone_all) == 6


# --------------------------------------------------------------------------- the next match, and a date for every match
@pytest.fixture(scope="module")
def tour():
    """2026 only, with England's Tests v Pakistan stopped after the 1st (19 Aug): the 2nd and 3rd are still to come."""
    keep = [p for p in FIXTURES if "2026" in p.name and "eng_v_pak_2nd_tst" not in p.name
            and "eng_v_pak_3rd_tst" not in p.name]
    return Career.build("Tour", [(p.name, p.read_bytes()) for p in keep])


def _next(c, fx, team="England"):
    t = F.track(c, fx, auto=(team,))
    nx = t[(t.team == team) & (t.status == "next")]
    up = F.upcoming(c, fx, [team])
    assert len(nx) == 1 and len(up)
    assert (up.format.iloc[0], int(up.no.iloc[0])) == (nx.format.iloc[0], int(nx.no.iloc[0]))
    return t, nx.iloc[0]


def test_next_is_the_rest_of_the_series_under_way_however_it_was_typed(tour):
    tests = lambda **k: F.make_series("England", "Pakistan", "Test", 3, "home", **k)  # noqa: E731
    odis = lambda **k: F.make_series("England", "Pakistan", "ODI", 3, "home", **k)  # noqa: E731
    gap = pd.Timedelta(days=F.series_gaps(tour).get("Test", 8))
    cases = {"first dates": tests(date="2026-08-19") + odis(date="2026-09-20"),
             "months only": tests(month="2026-08") + odis(month="2026-08"),
             "ODIs listed first": odis(month="2026-08") + tests(month="2026-08"),
             "ODIs dated, Tests by month": tests(month="2026-08") + odis(date="2026-09-20"),
             "only the ODIs": odis(month="2026-08")}  # the Tests come from the scorecards (auto-added)
    for name, fx in cases.items():
        t, nx = _next(tour, fx)
        assert (nx.format, int(nx.no)) == ("Test", 2), name
        assert nx.anchor == pd.Timestamp("2026-08-19") + gap and nx.estimated, name  # from the 1st Test's date
        mine = t[(t.team == "England") & t.status.isin(["next", "to come"])]
        assert list(mine.format) == ["Test", "Test", "ODI", "ODI", "ODI"], name  # the Tests finish first
        assert mine.anchor.is_monotonic_increasing, name


def test_dates_you_type_are_used_and_a_series_under_way_fits_before_the_next(tour):
    fx = (F.make_series("England", "Pakistan", "Test", 3, "home", dates=["2026-08-19", "2026-08-27", "2026-09-09"])
          + F.make_series("England", "Pakistan", "ODI", 3, "home", dates=["2026-09-20", "", "2026-09-26"]))
    t, nx = _next(tour, fx)
    assert (nx.format, int(nx.no), nx.anchor, bool(nx.estimated)) == ("Test", 2, pd.Timestamp("2026-08-27"), False)
    odi = t[(t.format == "ODI") & (t.team == "England") & t.series.str.contains("Pakistan")].set_index("no")
    assert odi.anchor[1] == pd.Timestamp("2026-09-20") and odi.anchor[3] == pd.Timestamp("2026-09-26")
    assert odi.anchor[2] == pd.Timestamp("2026-09-23") and odi.estimated[2]  # halfway between the two it sits between
    # the ODIs typed for 1 Sep: the 2nd and 3rd Tests (no dates) are squeezed in before them, in order
    fx = F.make_series("England", "Pakistan", "Test", 3, "home", date="2026-08-19") + \
        F.make_series("England", "Pakistan", "ODI", 3, "home", date="2026-09-01")
    t, nx = _next(tour, fx)
    mine = t[(t.team == "England") & t.status.isin(["next", "to come"])]
    assert list(zip(mine.format, mine.no)) == [("Test", 2), ("Test", 3), ("ODI", 1), ("ODI", 2), ("ODI", 3)]
    assert pd.Timestamp("2026-08-19") < mine.anchor.iloc[0] < mine.anchor.iloc[1] < pd.Timestamp("2026-09-01")


def test_make_series_with_every_date_and_the_order_check():
    rows = F.make_series("India", "Sri Lanka", "ODI", 3, "away", "2026-11", dates=["2026-12-02", "", "2026-12-08"])
    assert [r["date"] for r in rows] == ["2026-12-02", "", "2026-12-08"]
    assert {r["month"] for r in rows} == {"2026-12"}  # the month follows the first date given
    assert rows[0]["series"] == "v Sri Lanka · 3 ODIs · away · Dec 2026"
    assert F.dates_in_order(["2026-12-02", "", "2026-12-08"]) == ""
    assert F.dates_in_order(["2026-12-02", "2026-12-05", "2026-12-04"]) == "The date of match 3 (04 Dec 2026) is before match 2 (05 Dec 2026)."
    assert "same day" in F.dates_in_order(["2026-12-02", "2026-12-02"])
    assert F.schedule_items(rows, "India")[0]["dates"] == ["2026-12-02", "", "2026-12-08"]




# ------------------------------------------------------------------ kept at the switch-over (2 December): the engine checks
# of a test that also opened the old site's player page; the new site's player page in its place
def test_t20_player_page_focuses_on_fifties():
    from ccstats import playerdeep as PD
    from ccstats.demo_league import generate
    from server import playerpage as PP
    demo = Career.build("demo", [(n, t.encode()) for n, t in generate()])
    ids = demo.matches[demo.matches.section == "Indian Premier League"].match_id
    bat = demo.batting[demo.batting.match_id.isin(ids) & demo.batting.did_bat]
    p = bat.groupby("player").runs.sum().idxmax()
    dz = PD.danger_zones(demo, ids, p)
    assert list(dz.zone) == ["0–9", "10–19", "20–49", "50+"] and PD.KEY_ZONE["t20"] == (20, 49)
    fn = PD.funnel(demo, ids, p)
    assert fn.mark.max() == 50 and fn.attrs["hundreds"] == int((bat[bat.player == p].runs >= 100).sum())
    body = str(PP.page(demo, p, section="Indian Premier League"))
    assert "Got in, out before 50 (20–49)" in body and "Hundreds, on their own" in body
