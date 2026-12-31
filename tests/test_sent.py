"""25 December (deep check 21): what is sent to the site with something else where a word, a number or a list belongs. A number sent as your teams gave an error page; a list sent as a
goal's player was kept in the career's settings, and the page that shows the goals failed from then on. Now everything is checked at the door (server/sent.py), and a number or a month
no schedule can have is refused in plain words."""

from __future__ import annotations

import itertools
import json
import re
from pathlib import Path

import pytest

from ccstats import datacheck as DC
from ccstats import fixtures as FX
from server import sent
from server.app import create_app
from serverkit import Live, make_pc

ROOT = Path(__file__).resolve().parents[1]
WRONG = [None, True, 0, -5, 12.5, 1e308, "", "x", "9999-12", "2027-14", "../../x", [], [1], ["x"], [[]], [None], {}, {"a": 1}, {"a": {"b": []}}, [{"a": 1}], [{"player": ["x"]}]]

SERIES = dict(team="England", opponent="India", format="ODI", n=3, venue="home", month="2030-01", dates=["2030-01-02", "", ""], competition="")
TOURNAMENT = dict(team="England", kind="tournament", name="World Cup", format="ODI", month="2031-10", games=9, hosts=["India"])
GOAL = dict(kind="player", player="J Root", format="ODI", what="runs", target=500, year="2030", section="ODIs", season="2030", opponent="India", series="India · 3 ODIs · Jan 2030", n=5)
RIGHT = {
    "/api/fixtures": {
        "add_series": SERIES, "add_tournament": TOURNAMENT, "preview": SERIES, "read_lines": dict(team="England", text="India 3 ODIs home Jan 2031"),
        "add_lines": dict(team="England", text="India 3 ODIs home Jan 2031"), "change": {**SERIES, "series": "x"}, "delete": dict(team="England", series="x"), "fix": dict(team="England", series="x", kind="y"),
        "save_table": dict(team="England", rows=[dict(id="", series="", opponent="India", format="ODI", no=1, venue="home", month="2030-02", date="2030-02-01", games=0)]),
        "undo": dict(team="England", id="x"), "note": dict(team="England", series="x", text="y"), "goal_add": dict(team="England", goal=GOAL), "goals_add": dict(team="England", goals=[GOAL]),
        "goal_remove": dict(team="England", id="x"), "delete_all": dict(team="England")},
    "/api/settings": {
        "add_folder": dict(name="x", folder="/nowhere"), "rename": dict(name="My career", new="My career"), "remove": dict(name="x", sure=True), "teams": dict(teams=["England"]), "teams_never": {},
        "backup_now": {}, "restore": dict(file="x"), "logos_folder": dict(folder=""), "reset": dict(sure="no")},
    "/api/datacheck": {a: dict(player="J Root", team="England", new_name="x", name="J Root", keep="x", other="y", match_id="x", all=False, kind="split", key={"player": "x", "team": "y"}, preview=True) for a in
                       ("undo_auto_split", "resplit", "first_always", "split_shared", "split_country", "one_player", "split", "join", "keep_apart", "count_it", "leave_out", "undo")},
    "/api/hosts": {"": dict(competition="World Cup", year=2031, hosts=["India"])},
    "/api/notes": {"": dict(match="x", text="y")},
    "/api/remember": {"": dict(kind="season", value="2030")},
    "/api/careers/current": {"": dict(name="My career")},
    "/api/inbox": {"": dict(read=["x"], remove=["y"])},
    "/api/problems": {"": dict(clear=["x"], report=dict(what="x", where="y", detail="z"))},
    "/api/program": {"page": dict(page="/"), "size": dict(size=90), "notes": dict(on=True), "seen": {}, "tour_done": {}},
    "/api/daily": {"": {}},
    "/api/upload": {"": dict(token="", files=[dict(name="x.txt", data="eA==")])},
}


@pytest.fixture
def pc(tmp_path):
    store, _, _ = make_pc(tmp_path, n=8, team="England")
    s = Live(create_app(store, web=store.root / "nothing", watch_every=0))
    yield s, store
    s.stop()


def test_every_change_the_site_takes_is_tried_here():
    """A new kind of change, or a new way in, is added to the list above (else this test looks at less than there is)."""
    said = {p: set(re.findall(r'action == "(\w+)"', (ROOT / p).read_text(encoding="utf-8"))) for p in ("server/app.py", "server/fixturespage.py", "ccstats/datacheck.py")}
    here = {a for way in RIGHT.values() for a in way}
    assert not set().union(*said.values()) - here - {"browse", "demo", "focus", "update", "tour_again"}
    ways = set(re.findall(r'Route\("(/api/[^"]+)"[^\n]*"POST"', (ROOT / "server/app.py").read_text(encoding="utf-8")))
    assert not ways - set(RIGHT) - {"/api/quit"}, ways - set(RIGHT)


@pytest.mark.parametrize("way", list(RIGHT))
def test_a_wrong_value_in_any_box_is_never_an_error_page(pc, way):
    s, store = pc
    bad, n = [], 0
    for action, body in RIGHT[way].items():
        whole = {**body, **({"action": action} if action else {})}
        tries = [{**whole, k: v} for k, v in itertools.product(whole, WRONG)]
        for box in ("goal", "goals", "rows", "files", "report"):           # (and each word inside a box)
            if box in whole:
                inner = whole[box][0] if isinstance(whole[box], list) else whole[box]
                tries += [{**whole, box: [{**inner, k: v}] if isinstance(whole[box], list) else {**inner, k: v}} for k, v in itertools.product(inner, WRONG)]
        if way == "/api/fixtures" and action == "goal_add":                # (every kind of goal has its own boxes)
            tries += [{**whole, "goal": {**GOAL, "kind": kind, k: v}} for kind in ("series", "wtc", "wins", "title", "top", "home", "away", "no1", "rival", "streak", "topscorer", "average", "hauls")
                      for k, v in itertools.product(("target", "n", "season", "player"), (12.5, "x", True, [], {}, -5, 1e308, ""))]
        for b in tries:
            if way == "/api/fixtures" and b.get("team") != "England" and b is not tries[0]:
                continue
            status, _, got = s.post(way, b)
            n += 1
            if status >= 500:
                bad.append((status, json.dumps(b)[:200], got[:120]))
    assert not bad, (len(bad), bad[:5])
    assert n or way in ("/api/daily",)
    for tab in ("Schedule", "Goals", "Change or delete", "Season"):          # what was kept opens
        status, _, got = s.get(f"/api/fixtures?tab={tab.replace(' ', '%20')}")
        assert status in (200, 404) and not json.loads(got).get("body", {}).get("missing"), (tab, got[:300])
    if way == "/api/settings":            # (renamed and removed on the way)
        return
    kept = store.load_settings("My career", fresh=True)[1]
    for r in kept.fixtures:
        assert not r["month"] or FX.a_month(int(r["month"][:4]), int(r["month"][5:])) == r["month"], r
    for g in kept.goals:
        assert all(v is None or isinstance(v, (str, int, float, bool)) for v in g.values()), g


def test_what_is_right_goes_through_the_door():
    for way in RIGHT.values():
        for body in way.values():
            assert sent.checked(body) is body
    for no in ([], None, 1, "x"):
        with pytest.raises(ValueError):
            sent.checked(no)


def test_whole_numbers_are_read_and_the_rest_said():
    assert [sent.whole(v, 1, 10, "How many", 1) for v in (None, "", "3", 3, 3.0, "10")] == [1, 1, 3, 3, 3, 10]
    for v, words in ((12.5, "How many has to be a whole number."), ("x", "How many has to be a whole number."), (True, "How many has to be a whole number."), (11, "How many has to be from 1 to 10."),
                     (-1, "How many has to be from 1 to 10."), (float("nan"), "How many has to be a whole number.")):
        with pytest.raises(sent.Refused) as e:
            sent.whole(v, 1, 10, "How many", 1)
        assert str(e.value) == words


@pytest.mark.parametrize("line, why", [("Australia 3 ODIs home May 2999", "no month “may 2999”"), ("World Cup T20I Feb 0001", "no month “feb 0001”"), ("England 5 T20Is 2027-14", "no month “2027-14”"),
                                       ("England test 1/1/9999", "couldn't read the date"), ("World Cup ODI Oct 2027 99999 matches", "99,999 games in one tournament")])
def test_a_typed_line_with_a_month_or_a_number_no_schedule_has(line, why):
    rows, errs = FX.parse_lines(line, "India", ["Australia", "England"])
    assert not rows and len(errs) == 1 and why in errs[0].lower().replace("couldn't", "couldn't"), errs


def test_a_month_no_calendar_has_kept_by_an_older_version_still_opens(pc):
    s, store = pc
    st = store.load_settings("My career", fresh=True)[1]
    st.fixtures = [dict(id=f"z{k}", team="England", series=f"Odd {k}", opponent="India" if k % 2 else "", format="ODI", no=k % 2, venue="", date="", month=m, games=0) for k, m in
                   enumerate(("2027-14", "0001-02", "9999-01", "zzzz", "2999-05"))]
    store.save_settings(st)
    s.app.state.site.forget("My career") if hasattr(s.app.state, "site") else None
    for tab in ("Schedule", "Goals", "Change%20or%20delete", "Season"):
        status, _, got = s.get(f"/api/fixtures?tab={tab}")
        assert status == 200 and not json.loads(got).get("body", {}).get("missing"), (tab, got[:300])
    assert [r["month"] for r in store.load_settings("My career", fresh=True)[1].fixtures] == [""] * 5
    fine = [dict(id="a", month="2027-01", date=""), dict(id="b", month="", date="2027-01-05")]
    assert FX.sound(fine) is fine and FX.sound([*fine, dict(id="c", month="2027-13", date="2027-03-05"), dict(id="d", month="2027-02", date="2027-02-31")])[2:] == [
        dict(id="c", month="2027-03", date="2027-03-05"), dict(id="d", month="2027-02", date="")]


def test_only_a_change_in_the_list_is_undone(pc):
    s, store = pc
    c = store.load("My career")[0]
    for kind, key in itertools.product(("split", "merge", "exclude", "include", "one_player", "keep_together", "auto_join", "keep_apart", "zz"), ("x", None, 1, ["a"], ["a", "b"], {}, {"player": "x"})):
        with pytest.raises(DC.Refused):
            DC.change(c, "undo", dict(kind=kind, key=key))
