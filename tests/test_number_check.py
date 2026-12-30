"""The site checks its own numbers while it has nothing to do (24 December, the owner: "a number check which checks the numbers and if incase they don't match it finds
the error and fixes it … when the site doesn't have any work … and make it write what's the error so u can fix it when I paste the ss"): server/numbercheck.py and the
second counter it goes by, ccstats/secondcount.py."""

from __future__ import annotations

import copy
import json
import re
import shutil
import time
from pathlib import Path

import pytest

from ccstats import keep as KEEP
from ccstats import secondcount as SC
from ccstats.loader import Career
from server import cache as CA
from server import numbercheck as NC
from server import playerpage as PP
from server.app import create_app
from server.cache import kept
from serverkit import FIXTURES, LATEST, Live, make_pc

HERE = Path(__file__).parent


def _career(files=FIXTURES, name="Mine"):
    c = Career.build(name, [(p.name, p.read_bytes()) for p in files])
    c.count_fielding = False
    return c


@pytest.fixture(scope="module")
def career():
    return _career()


def _check(c, page=None, books=None, place=None, stamp="now", mine=("England",), only=None):
    return NC.Check(c, stamp, page or (lambda p: PP.page(c, p, *PP.picks(c, p))), books or NC.site_books(c, list(mine), kept), list(mine), place, only)


def _run(k):
    return sum(1 for _ in k.steps())


def _some(c, players=25, also=()):
    """Everything there is to look at, but of the players only so many (each one's whole page is made): enough for a wrong number to be found among right ones."""
    m, who = c.matches, sorted(set(c.batting.player))
    return dict(cards=set(m.source), teams=set(m.section), records=set(m.section), players={*who[::max(1, len(who) // players)], *also})


@pytest.mark.parametrize("folder", ["fixtures", "fixtures_declare", "fixtures_rain", "fixtures_super", "fixtures_stress", "fixtures_2026"])
def test_every_number_of_every_test_scorecard_agrees(folder):
    """Every kind of card there is (declared, rain, super overs, two players with one name): each figure on it, on every player's page, every side's record and every
    record book, against a count of its own."""
    c = _career(sorted(f for f in (HERE / folder).rglob("*") if f.suffix in (".txt", ".zip")))
    k = _check(c, only=_some(c))
    _run(k)
    assert k.found == [] and k.finished
    assert k.of["cards"] == len(c.matches) and k.of["players"] == len(set(c.batting.player)) and k.of["records"] == c.matches.section.nunique()
    assert k.figures > 100 * len(c.matches) and k.at["cards"] == len(c.matches)


def test_a_wrong_number_on_a_page_is_found_and_said(career):
    """One figure changed on one page: the page, who, the competition, which number, what the site says and what the scorecards say are all in one line."""
    who = career.batting.groupby("player").runs.sum().idxmax()
    real = PP.page(career, who, *PP.picks(career, who))
    wrong = copy.deepcopy(real)
    row = wrong["bat_table"]["rows"][0]
    row["Runs"] = str(int(row["Runs"]) + 7)
    k = _check(career, page=lambda p: wrong if p == who else PP.page(career, p, *PP.picks(career, p)), only=_some(career, 10, [who]))
    _run(k)
    assert len(k.found) == 1
    x = k.found[0]
    assert (x["page"], x["who"], x["section"], x["what"]) == ("Player page", who, row["section"], "batting: Runs")
    assert x["site"] == row["Runs"] and x["cards"].replace(",", "") == str(int(row["Runs"]) - 7)
    (said,) = NC.told(k.found)
    assert said["where"] == f"Player page · {row['section']}"
    assert who in said["what"] and x["site"] in said["what"] and x["cards"] in said["what"] and "it's the adding up" in said["what"]
    assert len(said["what"]) < 400, "one picture is enough"


def test_a_wrong_line_in_the_sites_tables_is_traced_to_its_scorecard():
    """A batter's runs read wrongly from one card: the card is named, with what it says, and so is the player's total that it spoils."""
    c = _career()
    at = c.batting[c.batting.did_bat & (c.batting.runs > 20)].index[3]
    r = c.batting.loc[at]
    c.batting.loc[at, "runs"] = int(r.runs) + 10
    k = _check(c, only=_some(c, 5, [r.player]))
    _run(k)
    card = c.matches.set_index("match_id").source[r.match_id]
    line = [x for x in k.found if x["page"] == "Scorecard"]
    assert [(x["who"], x["file"], x["site"], x["cards"]) for x in line] == [(r.player, card, str(int(r.runs) + 10), str(int(r.runs)))]
    assert "with the bat: runs" in line[0]["what"] and card in line[0]["where"]
    total = [x for x in k.found if x["page"] == "Player page" and x["who"] == r.player and x["what"] == "batting: Runs"]
    assert total and all(card in x["where"] for x in total), "the total says which card it is"
    assert k.again()["cards"] == [card] and r.player in k.again()["players"]


def test_a_winner_nobody_was_and_runs_nobody_made_are_found():
    """A tie (a super over settles who goes through, not the match), a draw and a washout have no winner, and a game abandoned without a ball has no byes either: a wrong
    one slipped past the check (deep check 67, 25 December)."""
    c = _career(sorted(f for d in ("fixtures", "fixtures_rain", "fixtures_super") for f in (HERE / d).glob("*.txt")))
    m, begun = c.matches, c.innings.groupby("match_id")[["runs", "balls", "extras"]].sum().sum(axis=1)
    ties, off = m[m.result_type == "tie"], [x for x in begun.index[begun == 0]]
    assert len(ties) and off
    for mid, table, col, value in ((ties.match_id.iloc[0], "matches", "winner", ties.home.iloc[0]), *((off[0], "innings", x, 1) for x in ("byes", "leg_byes", "wides", "no_balls", "extras", "runs", "all_out"))):
        f = getattr(c, table)
        at = f.index[f.match_id == mid][0]
        was = f.at[at, col]
        f.at[at, col] = bool(value) if col == "all_out" else value
        k = _check(c, only=dict(cards={m.set_index("match_id").source[mid]}, teams=set(), records=set(), players=set()))
        _run(k)
        f.at[at, col] = was
        assert [x["page"] for x in k.found] == ["Scorecard"], (table, col, k.found)


def test_the_innings_a_match_ended_in_whoever_followed_on():
    """381, 173, 158/1 and 444/3, drawn: the side with 444 followed on and closed its innings ("444/3d" on the site); the check read the card's order and called it wrong (25 December)."""
    inn = lambda team, total, wkts: dict(team=team, total=total, wkts=wkts, all_out=wkts == 10, bat=[])        # noqa: E731
    card = [inn("A", 381, 10), inn("B", 173, 10), inn("A", 158, 1), inn("B", 444, 3)]
    assert SC.ended_in(card, "", "") is card[2]
    same = [inn("A", 381, 10), inn("B", 250, 10), inn("A", 158, 1), inn("B", 200, 3)]                     # (B behind: nobody followed on)
    assert SC.ended_in(same, "", "") is same[3]
    assert SC.ended_in(card, "wickets", "A") is card[2] and SC.ended_in(card, "runs", "A") is card[3] and SC.ended_in(card, "runs", "B") is card[2]
    level = [inn("A", 300, 10), inn("B", 100, 10), inn("A", 50, 10), inn("B", 250, 7)]                       # (a tie: whoever was bowled out level batted last)
    assert SC.ended_in(level, "", "") is level[2]
    assert SC.ended_in(card[:2], "", "") is card[1]


def test_wrong_records_and_team_records_are_found(career):
    real = NC.site_books(career, ["England"], kept)

    def books(what, sec):
        got = copy.deepcopy(real(what, sec))
        if sec == "Tests" and what == "teams":
            got["England"]["won"] += 1
        if sec == "Tests" and what == "records":
            t = next(t for g in got["groups"] for t in g["tables"] if t["title"] == "Highest individual scores")
            t["rows"][1][2] = "400 (500)"
        return got
    k = _check(career, books=books, only=_some(career, 1))
    _run(k)
    assert {(x["page"], x["who"], x["what"]) for x in k.found} == {("Team page", "England", "won"), ("Records", "Highest individual scores", "Highest individual scores")}
    assert any("400 (500)" in x["site"] for x in k.found)


def test_every_kind_of_number_it_shows_is_looked_at(career):
    """25 December (deep check 67): one wrong number of every kind put in, one at a time. A side's win %, its runs a wicket, its net run rate, and five of the ten record lists
    (the highest and lowest totals, the biggest wins, the partnerships, the best bowling in a match) were never looked at."""
    real = NC.site_books(career, ["England"], kept)
    secs = sorted(career.matches.section.unique())
    slipped, kinds = [], set()
    for sec in secs:
        sides, records = copy.deepcopy(real("teams", sec)), copy.deepcopy(real("records", sec))

        def wrong(career=career, sec=sec, sides=sides, records=records):
            k = _check(career, books=lambda what, s: sides if what == "teams" else records, only=dict(cards=set(), players=set(), teams={sec}, records={sec}))
            _run(k)
            return k.found
        assert wrong() == []
        team = max(sides, key=lambda x: sides[x]["played"])
        for what, v in list(sides[team].items()):
            if what == "team" or v is None or v != v:
                continue
            sides[team][what] = v + 1
            if not any(x["who"] == team and x["page"] == "Team page" for x in wrong()):
                slipped.append((sec, team, what))
            kinds.add(what)
            sides[team][what] = v
        for t_ in (t_ for g in records["groups"] for t_ in g["tables"] if t_["rows"]):
            r = t_["rows"][len(t_["rows"]) // 2]
            was = r[2]
            r[2] = re.sub(r"\d+", lambda m: str(int(m[0]) + 1), was, count=1)
            if not any(x["page"] == "Records" and x["what"] == t_["title"] for x in wrong()):
                slipped.append((sec, t_["title"], was))
            kinds.add(t_["title"])
            r[2] = was
    # (a side with a match the weather had a hand in: its net run rate and its average first innings go by rules no card shows)
    slipped = [x for x in slipped if x[2] not in ("nrr", "first_innings_avg", "first_n")]
    assert not slipped, slipped[:10]
    assert {"win_pct", "rr_for", "nrr", "rpw_against", "Highest team totals", "Lowest completed totals", "Biggest wins by runs", "Highest partnerships", "Best bowling in a match", "Most chases finished"} <= kinds


def test_the_records_of_a_career_of_one_match_agree_too():
    """Lists that aren't full yet: the page leaves out what is nobody's record ("0/24", a season's "0"), and so does the count of its own (find 461: it would have said they were missing)."""
    for f in sorted(p for p in (HERE / "fixtures").rglob("*.txt"))[:12] + sorted((HERE / "fixtures_rain").glob("*.txt")):
        c = _career([f])
        k = _check(c, only=dict(cards=set(), players=set(), teams=set(), records=set(c.matches.section)))
        _run(k)
        assert not k.found, (f.name, k.found[:2])
        said = [str(r[2]) for g in NC.site_books(c, [], kept)("records", c.matches.section.iloc[0])["groups"] for t in g["tables"] if t["title"] not in ("Lowest completed totals", "Innings wins") for r in t["rows"]]
        assert not [v for v in said if v.startswith("0")] and (said or not c.innings.balls.sum() or "rain" in str(f))          # (a washed-out match has no records at all)


def test_a_match_washed_out_after_the_toss_is_among_no_records():
    """"Southern Brave 0/0" stood fifth among The Hundred's highest totals: the card has an innings nobody bowled a ball of."""
    c = _career(sorted((HERE / "fixtures_rain").glob("*.txt")))
    assert ((c.innings.balls == 0) & (c.innings.runs == 0)).any()
    t = next(t for g in NC.site_books(c, [], kept)("records", "The Hundred")["groups"] for t in g["tables"] if t["title"] == "Highest team totals")
    assert t["rows"] and not any(str(r[2]).startswith("0") for r in t["rows"])


def test_one_fault_many_times_over_is_one_line(career):
    """Every player's average a point too high: one line, the first two in full and how many more there are."""
    def page(p):
        d = copy.deepcopy(PP.page(career, p, *PP.picks(career, p)))
        for r in (d["bat_table"] or {"rows": []})["rows"]:
            if r["Avg"] != "–":
                r["Avg"] = f"{float(r['Avg']) + 1:.2f}"
        return d
    k = _check(career, page=page, only=_some(career, 60))
    _run(k)
    said = NC.told(k.found)
    assert len(k.found) > 40 and all(x["what"] == "batting: Avg" for x in k.found if x["page"] == "Player page")
    assert len(said) <= career.matches.section.nunique() and f"{sum(x['section'] == said[0]['where'].split(' · ', 1)[1] for x in k.found)} numbers wrong" in said[0]["what"]
    assert "more like it" in said[0]["what"] and len(said[0]["what"]) < 500


def test_it_carries_on_where_it_was_and_starts_over_when_anything_changes(tmp_path):
    career = _career(FIXTURES[:4])
    asked: list = []

    def page(p):
        asked.append(p)
        return PP.page(career, p, *PP.picks(career, p))
    place = tmp_path / "numbers.json"
    a = _check(career, page, place=place)
    steps = a.steps()
    for _ in range(len(career.matches) + 30):
        next(steps)
    steps.close()                                   # (stopped: another page asked for, or the program closed)
    assert len(asked) == 30 and a.finished is None
    first = list(asked)
    asked.clear()
    b = _check(career, page, place=place)
    assert b.at["players"] == a.at["players"] and b.progress()["stages"][0]["at"] == len(career.matches)
    _run(b)
    assert not set(first[:-1]) & set(asked) and set(first) | set(asked) == set(career.batting.player), "nobody again but the one it was on, nobody left out"
    assert b.finished and b.found == []
    asked.clear()
    assert _run(_check(career, page, place=place)) == 0 and not asked, "everything agreed: it rests"
    c = _check(career, page, place=place, stamp="another match")
    assert c.at["players"] == 0 and not c.finished
    _run(c)
    assert set(asked) == set(career.batting.player)


def test_a_match_the_site_put_right_counts_as_it_stands_there(career):
    """A card that didn't add up and was put right (listed on Data check) isn't an error: the figures are the site's for that match."""
    c = _career()
    mid = str(c.batting.match_id.iloc[0])
    at = c.batting[(c.batting.match_id == mid) & c.batting.did_bat].index[0]
    c.batting.loc[at, "runs"] += 3
    c.corrections = __import__("pandas").DataFrame([{**dict.fromkeys(c.corrections.columns, ""), "match_id": mid}])
    k = _check(c, only=_some(c, 5, [c.batting.player[at]]))
    _run(k)
    assert [x for x in k.found if x["page"] in ("Scorecard", "Player page")] == []


# --------------------------------------------------------------------------- in the program itself
def _wait(live, until, most=240):
    end = time.time() + most
    while time.time() < end:
        n = json.loads(live.get("/api/problems")[2])
        if n.get("numbers") and until(n):
            return n
        time.sleep(0.1)
    raise AssertionError(f"not in time: {n}")


@pytest.fixture()
def quick(monkeypatch):
    monkeypatch.setenv("STATS_PACK_NUMBER_CHECK", "1")
    before = KEEP.DIR
    CA._LAST.clear()            # (a career of the same cards in another test: its pages are never brought over)
    yield
    KEEP.DIR = before
    CA._LAST.clear()


def test_the_program_checks_itself_when_theres_nothing_to_do(tmp_path, quick):
    """Ready, and nothing asked for: it goes through everything by itself, says so in Settings → Problems, rests, and starts over when a match comes in."""
    store, folder, _ = make_pc(tmp_path, files=[f for f in FIXTURES if f not in LATEST][:4])
    app = create_app(store, watch_every=0.2)
    live = Live(app)
    try:
        n = _wait(live, lambda n: n["numbers"]["finished"])
        assert n["count"] == 0 and n["numbers"]["wrong"] == 0
        assert [s["at"] == s["of"] and s["of"] > 0 for s in n["numbers"]["stages"]] == [True] * 4 and n["numbers"]["stages"][0]["of"] == 4
        done = n["numbers"]["finished"]
        time.sleep(1.5)
        assert json.loads(live.get("/api/problems")[2])["numbers"]["finished"] == done, "it rests"
        shutil.copy(LATEST[0], folder / LATEST[0].name)
        n = _wait(live, lambda n: n["numbers"]["finished"] and n["numbers"]["stages"][0]["of"] == 5)
        assert n["count"] == 0 and n["numbers"]["finished"] > done
    finally:
        live.stop()


def test_it_steps_aside_for_anything_you_open(tmp_path, quick, monkeypatch):
    """While pages are being asked for nothing is checked; it goes on afterwards."""
    store, _, _ = make_pc(tmp_path, n=4)
    seen: list = []
    real = NC.Check._player
    monkeypatch.setattr(NC.Check, "_player", lambda self, p: (seen.append(time.time()), time.sleep(0.02), real(self, p)))
    app = create_app(store, watch_every=0.2)
    live = Live(app)
    try:
        _wait(live, lambda n: n["numbers"]["stages"][1]["at"] > 5)
        busy = []
        for _ in range(12):
            a = time.time()
            assert live.get("/api/competitions")[0] in (200, 404)
            busy.append((a, time.time()))
            time.sleep(0.1)
        late = [t for t in seen if busy[1][0] + 0.1 < t < busy[-1][1]]
        assert not late, "it went on while pages were being asked for"
        assert _wait(live, lambda n: n["numbers"]["finished"])["count"] == 0
    finally:
        live.stop()


def test_wrong_saved_work_is_put_right_by_itself(tmp_path, quick):
    """A saved page with a wrong number in it: found, worked out again from the scorecards alone, everything saved thrown away and made afresh, and said; the
    page is right then, and the numbers are looked at once more."""
    store, _, _ = make_pc(tmp_path, n=4)
    app = create_app(store, watch_every=0)
    c = app.state.site.career()
    who = c.batting.groupby("player").runs.sum().idxmax()
    picks = PP.picks(c, who)
    good = PP.page(c, who, *picks)
    bad = copy.deepcopy(good)
    bad["bat_table"]["rows"][0]["Runs"] = "99999"
    CA.put(c, ("player", who) + picks, bad)
    assert CA.save(c)
    CA._LAST.clear()
    app = create_app(store, watch_every=0.2)
    live = Live(app)
    try:
        n = _wait(live, lambda n: n["count"] and n["numbers"]["finished"] and n["numbers"]["wrong"] == 0)
        (x,) = n["problems"]
        assert x["kind"] == "number" and who in x["what"] and "99,999" in x["what"].replace("99999", "99,999") and "Put right" in x["what"]
        assert live.json(f"/api/player?name={who}")["bat_table"]["rows"][0]["Runs"] == good["bat_table"]["rows"][0]["Runs"]
    finally:
        live.stop()


def test_a_mistake_of_the_sites_own_is_listed_to_be_fixed(tmp_path, quick, monkeypatch):
    """A number that's wrong however often it's worked out: listed once, with everything needed to fix it, and never worked out for ever."""
    store, _, _ = make_pc(tmp_path, n=4)
    c = store.load("My career")[0]
    who, real, thrown = c.batting.groupby("player").runs.sum().idxmax(), PP.page, []

    def page(career, player, *a, **k):
        d = real(career, player, *a, **k)
        if player == who and d.get("bat_table"):
            d["bat_table"]["rows"][0]["Runs"] = "12345"
        return d
    monkeypatch.setattr(PP, "page", page)
    monkeypatch.setattr(NC, "fresh", _fresh_here)
    monkeypatch.setattr("concurrent.futures.ProcessPoolExecutor", _Here)
    app = create_app(store, watch_every=0.2)
    live = Live(app)
    try:
        n = _wait(live, lambda n: n["count"])
        (x,) = n["problems"]
        assert x["kind"] == "number" and "12345" in x["what"].replace(",", "") and who in x["what"] and "own sum is wrong" in x["what"]
        assert who in n["report"]
        time.sleep(1.5)
        n = json.loads(live.get("/api/problems")[2])
        assert n["count"] == 1 and n["problems"][0]["count"] == 1 and n["numbers"]["finished"], "said once"
        assert not thrown
    finally:
        live.stop()


class _Here:
    """A helper that does its work here (so a mistake put in for the test is there too)."""

    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def submit(self, fn, *a):
        got = fn(*a)
        return type("Done", (), {"result": lambda self: got})()


def _fresh_here(home, name, only, mine, picked):
    from ccstats.local import CareerStore
    c = CareerStore(Path(home)).load(name)[0]
    c.count_fielding = False
    k = NC.Check(c, "", lambda p: PP.page(c, p, *PP.picks(c, p, *picked)), NC.site_books(c, mine, kept), mine, only=only)
    for _ in k.steps():
        pass
    return k.found


def test_the_second_counter_shares_no_code_with_the_sites_reader():
    """It only means something if the two are separate: nothing of the site's parser, loader or sums is used by it."""
    text = (Path(SC.__file__)).read_text(encoding="utf-8")
    assert "from ." not in text and "import ccstats" not in text and "from ccstats" not in text


def test_how_far_the_check_has_come_is_said_with_the_word_that_fits():
    """"1 scorecards" would be wrong on the first career anybody makes: the word fits how many there are."""
    for kind, (one, several) in NC.WORDS.items():
        assert one != several and not one.endswith("cards"), kind
    c = NC.Check.__new__(NC.Check)
    c.finished, c.figures, c.found = None, 0, []
    c.at, c.of = dict.fromkeys(NC.STAGES, 0), dict(cards=1, players=0, teams=2, records=1)
    assert [x["what"] for x in c.progress()["stages"]] == ["scorecard", "players' pages", "sides' records", "competition's record book"]
