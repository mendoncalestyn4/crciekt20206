"""25 December (deep checks 19 and 69): who the site picks. The best eleven of several competitions ticked together, the side as it is now, and who keeps wicket."""

from __future__ import annotations

import pytest

from ccstats import knocking as KN
from ccstats import matchplan as MP
from ccstats import scouting as SC
from ccstats import seasonal as SE
from fakecareer import Book, side


def _names(side: str, n: int = 11) -> list[str]:
    return [f"{side} {chr(65 + k)}" for k in range(n)]


def _game(b: Book, mid: str, day: str, home: str, away: str, sides: dict, bowls: dict | None = None, section: str = "ODIs", fmt: str = "ODI", level: str = "International",
          country: str = "", scores: dict | None = None, balls: dict | None = None):
    b.match(mid, day, home, away, section=section, fmt=fmt, level=level, country=country, winner=home)
    for no, (team, opp) in enumerate(((home, away), (away, home)), start=1):
        b.inns(mid, no, team, opp, [(p, (scores or {}).get(p, 20), (balls or {}).get(p, 20), True) for p in sides[team]][:11])
        attack = (bowls or {}).get(opp) or sides[opp][6:11]
        b.bowl(mid, no, opp, team, [(p, 24, 30, 1) for p in attack])
    return b


def test_a_bowler_with_a_keepers_name_is_not_the_keeper():
    """A county's suggested eleven had nobody to keep wicket: one of its bowlers has the name of another country's keeper, so the only real keeper could go."""
    b, sides = Book(), {"Kent": ["P One", "P Two", "K Eeper", "P Four", "P Five", "P Six", "J Same", "P Eight", "P Nine", "P Ten", "P Eleven"], "Surrey": _names("S")}
    for k in range(6):
        _game(b, f"c{k}", f"2026-05-{k + 1:02d}", "Kent", "Surrey", sides, section="One-Day Cup", level="Domestic", country="England")
    b.catch("c1", 2, "Kent", "K Eeper", "stumped")
    far = {"Nepal": ["N A", "J Same", *_names("N")[2:]], "Oman": _names("O")}
    for k in range(6):
        _game(b, f"n{k}", f"2026-03-{k + 1:02d}", "Nepal", "Oman", far)
        b.catch(f"n{k}", 2, "Nepal", "J Same", "stumped")
    c = b.career()
    assert SC._keepers(c) == {"K Eeper", "J Same"}
    assert SC.keepers_for(c, "Kent") == {"K Eeper"}
    assert "J Same" in SC.keepers_for(c, "Nepal")


def test_whoever_stumped_for_the_side_is_its_keeper_though_they_bowl_too():
    b, sides = Book(), {"Kent": _names("K"), "Surrey": _names("S")}
    for k in range(6):          # (K A keeps in one match and bowls in the five others)
        _game(b, f"c{k}", f"2026-05-{k + 1:02d}", "Kent", "Surrey", sides, bowls={"Kent": (["K A"] if k else []) + _names("K")[7:11]}, section="One-Day Cup", level="Domestic", country="England")
    b.catch("c0", 2, "Kent", "K A", "stumped")
    assert SC.keepers_for(b.career(), "Kent") == {"K A"}


def test_no_change_ever_leaves_an_eleven_without_a_keeper():
    """Whatever the strongest eleven is, somebody in it can keep wicket when somebody in the last one could, and that's judged for this side."""
    b = Book()
    sides = {"Kent": ["P One", "P Two", "K Eeper", "P Four", "P Five", "P Six", "J Same", "P Eight", "P Nine", "P Ten", "P Eleven"], "Surrey": _names("S")}
    good = {"P New": 90}
    for k in range(8):
        side = dict(sides)
        if k < 6:              # (somebody far better with the bat, left out of the last two)
            side["Kent"] = ["P New" if p == "K Eeper" else p for p in sides["Kent"]] if k % 2 else sides["Kent"]
        _game(b, f"c{k}", f"2026-05-{k + 1:02d}", "Kent", "Surrey", side, section="One-Day Cup", level="Domestic", country="England", scores=dict(good, **{"K Eeper": 2}))
    b.catch("c0", 2, "Kent", "K Eeper", "stumped")
    for k in range(4):
        _game(b, f"n{k}", f"2026-03-{k + 1:02d}", "Nepal", "Oman", {"Nepal": ["N A", "J Same", *_names("N")[2:]], "Oman": _names("O")})
        b.catch(f"n{k}", 2, "Nepal", "J Same", "stumped")
    c = b.career()
    best = KN.strongest(c, "One-Day Cup", "Kent", sides["Kent"], ["P New"])
    assert "K Eeper" in best
    s = MP.suggested_xi(c, list(c.matches.match_id[c.matches.section == "One-Day Cup"]), "Kent")
    assert [x["player"] for x in s["xi"] if "keeps wicket" in x["role"]] == ["K Eeper"] and s["shape"]["keeper"]


def test_the_side_as_it_is_now_is_never_years_old():
    """A side's last five tournament games can go back many years: whoever only played in the old ones isn't in the side now."""
    b, new, old = Book(), _names("New"), _names("Old")
    b_ = _names("B")
    for k, day in enumerate(("2024-06-01", "2024-06-05", "2024-06-09")):
        _game(b, f"o{k}", day, "A", "B", {"A": old, "B": b_}, section="T20Is", fmt="T20I")
    for k, day in enumerate(("2028-06-01", "2028-06-05")):
        _game(b, f"n{k}", day, "A", "B", {"A": new, "B": b_}, section="T20Is", fmt="T20I")
    c = b.career()
    assert set(MP.current_side(c, list(c.matches.match_id), "A").player) == set(new)


def test_the_best_eleven_of_two_formats_goes_by_each_ones_own_usual():
    """ODIs and T20Is ticked together: raw averages put whoever played the longer one first. Now each player's runs stand beside what the usual batter there made of the same."""
    b = Book()
    a, z = _names("A"), _names("Z")
    twenty = ["Tee Star", *a[1:]]
    for k in range(6):         # ODIs: everybody makes 50, A A 60 (a fifth better than usual)
        _game(b, f"o{k}", f"2026-01-{k + 1:02d}", "A", "Z", {"A": a, "Z": z}, scores={p: 60 if p == "A A" else 50 for p in a + z}, balls={p: 50 for p in a + z})
    for k in range(7):         # T20Is: everybody makes 10, Tee Star 40 (four times the usual)
        _game(b, f"t{k}", f"2026-02-{k + 1:02d}", "A", "Z", {"A": twenty, "Z": z}, section="T20Is", fmt="T20I", scores={p: 40 if p == "Tee Star" else 10 for p in twenty + z},
              balls={p: 10 for p in twenty + z} | {"Tee Star": 40})
    c = b.career()
    x = SE.best_xi(c, list(c.matches.match_id), team="A")
    first = x[x.slot.str.startswith("Opener")]
    assert first.player.iloc[0] == "Tee Star" and "better than usual" in first.why.iloc[0], first.to_string()
    assert x.attrs["kind"] == "several"
    one = SE.best_xi(c, list(c.matches.match_id[c.matches.section == "ODIs"]), team="A")
    assert one.attrs["kind"] == "one" and one.player.iloc[0] == "A A" and "usual" not in one.why.iloc[0].replace("usually", "")


def test_the_shape_of_an_eleven_is_the_sides_own():
    """Two formats together: a finisher only where this side has played more T20s than anything else, whatever the other sides have played."""
    b = Book()
    a, z, q = _names("A"), _names("Z"), _names("Q")
    for k in range(3):
        _game(b, f"t{k}", f"2026-02-{k + 1:02d}", "A", "Z", {"A": a, "Z": z}, section="T20Is", fmt="T20I")
    _game(b, "o0", "2026-01-01", "A", "Z", {"A": a, "Z": z})
    for k in range(9):
        _game(b, f"q{k}", f"2026-03-{k + 1:02d}", "Q", "Z", {"Q": q, "Z": z})
    c = b.career()
    assert any(s.startswith("Finisher") for s in SE.best_xi(c, list(c.matches.match_id), team="A").slot)
    assert not any(s.startswith("Finisher") for s in SE.best_xi(c, list(c.matches.match_id), team="Q").slot)


@pytest.mark.parametrize("name", ["_keepers"])
def test_nobody_asks_for_every_keeper_there_is(name):
    """Who keeps wicket is asked for a side (`keepers_for`): the plain list of names with a stumping mixes up two men with one name."""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    used = [f"{p.name}:{k}" for d in ("ccstats", "server") for p in sorted((root / d).glob("*.py")) for k, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1)
            if re.search(rf"\b{name}\(", line) and p.name != "scouting.py"]
    assert not used, used


def test_level_is_level_wherever_places_are_given():
    """25 December: a player's attributes gave two with the same share a mark apart, by a hair of the adding up (3 of 15 against 1 of 5). A place is always given on rounded numbers, or on whole ones."""
    import re
    from pathlib import Path

    import pandas as pd

    from ccstats import attributes as AT
    same = pd.Series([0.1 + 0.2, 0.3, 0.3, 0.1])
    assert same[0] != same[1] and AT._score(same, False).tolist()[:3] == [AT._score(same, False)[1]] * 3
    whole = ("d.runs.rank", "d.wickets.rank", ".taken.rank", 'groupby("wicket").runs.rank', "v.rank(ascending=asc")          # (whole numbers, and one rounded on the line above)
    root = Path(__file__).resolve().parents[1]
    bad = [f"{p.name}:{k} {line.strip()[:120]}" for d in ("ccstats", "server") for p in sorted((root / d).glob("*.py")) for k, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1)
           if re.search(r"\.rank\((?!\()", line) and "round(" not in line and not any(w in line for w in whole)]
    assert not bad, bad
    # the same where places are looked up in a sorted list: only among whole numbers, days, or figures rounded first (a season's worth, a series' mark: 25 December)
    fine = {"bygroup.py", "logo_look.py", "planning.py", "playerdeep.py", "rankings.py", "realluck.py", "timeleft.py", "walkin.py", "winprob.py"}               # (codes, days, ages, scores, chances run together, the lightness of a dot of a picture)
    looks = {p.name for d in ("ccstats", "server") for p in (root / d).glob("*.py") if "searchsorted(" in p.read_text(encoding="utf-8")} - fine
    assert looks == {"marks.py", "ranking.py", "storylook.py"} and all(re.search(r"round\([59]\)", (root / "ccstats" / f).read_text(encoding="utf-8")) for f in looks), looks


def test_the_last_eleven_of_a_side_washed_out_last_time():
    """25 December: when a side's last match was abandoned without a ball, its last eleven was nobody at all: eleven empty places, 40 runs worse than usual, and the predicted result with it.
    Whatever is said about a side's players reads the same with the washed-out match on the end as without it."""
    from ccstats import winprob as WP
    from ccstats import worth as W

    def book(washed: bool):
        b, a, z = Book(), _names("A"), _names("Z")
        for k in range(8):
            _game(b, f"o{k}", f"2026-01-{k + 1:02d}", "A" if k % 2 else "Z", "Z" if k % 2 else "A", {"A": a, "Z": z}, scores={p: 20 + 3 * n for n, p in enumerate(a)})
        b.catch("o1", 2, "A", "A C", "stumped")
        if washed:
            b.match("w", "2026-02-01", "A", "Z", section="ODIs", fmt="ODI", result="no result", rain=True)
        return b.career()
    dry, wet = book(False), book(True)
    ids = lambda c: list(c.matches.match_id)       # noqa: E731
    assert W.xis(wet, "ODIs", "A") == W.xis(dry, "ODIs", "A") and len(W.xis(wet, "ODIs", "A", 1)[0]) == 11
    p, q = WP.predict(dry, ids(dry), "A", "Z", "home"), WP.predict(wet, ids(wet), "A", "Z", "home")
    assert q["elevens"]["xi"] == p["elevens"]["xi"] and abs(q["elevens"]["runs"] - p["elevens"]["runs"]) < 1e-9
    assert [s[2] for s in q["steps"] if s[0] == "The two elevens"] == [s[2] for s in p["steps"] if s[0] == "The two elevens"]
    assert [x["player"] for x in MP.suggested_xi(wet, ids(wet), "A")["xi"]] == [x["player"] for x in MP.suggested_xi(dry, ids(dry), "A")["xi"]]
    assert set(MP.current_side(wet, ids(wet), "A").player) == set(MP.current_side(dry, ids(dry), "A").player)
    assert KN.lately(wet, "A", "ODIs") is not None and [x["best"] for x in KN.look(wet, "A", "ODIs")["places"]] == [x["best"] for x in KN.look(dry, "A", "ODIs")["places"]]


def test_a_player_of_the_match_who_neither_batted_nor_took_a_wicket():
    """25 December (a tied game in The Hundred on a made-up career): the page of the match, both sides' pages and the insights fell over on the headline."""
    from ccstats import matchstory as MS
    b, a, z = Book(), _names("A"), _names("Z")
    _game(b, "m", "2026-07-01", "A", "Z", {"A": a, "Z": z})
    b.m[-1].update(player_of_match="A K", winner="", loser="", result_type="tie", tiebreak_winner="A")
    for r in b.b:
        if r["player"] == "A K":
            r.update(did_bat=False, runs=0, balls=0, out=False, how_out="dnb")
    for r in b.w:
        if r["player"] == "A K":
            r["wickets"] = 0
    c = b.career()
    assert MS.pom_headline(c, "m") == "A K is player of the match"
    assert MS.pom_did(c, "m") == "0 for 30"


def test_a_match_in_the_side_counts_though_they_did_nothing_in_it():
    """The cricketer of the year's matches, and the player of the series', left out every match they neither batted nor bowled in."""
    from ccstats import players as PL
    b, a, z = Book(), _names("A"), _names("Z")
    for k in range(3):
        _game(b, f"m{k}", f"2026-07-0{k + 1}", "A", "Z", {"A": a, "Z": z}, scores={"A A": 90})
        b.m[-1].update(series_id="s1", series_match_no=k + 1.0, series_length=3.0)
    for r in b.b:
        if r["player"] == "A A" and r["match_id"] == "m2":
            r.update(did_bat=False, runs=0, balls=0, out=False, how_out="dnb")
    c = b.career()
    y = SE.year_review(c, "2026")
    assert y["cricketer"].set_index("player").matches["A A"] == 3
    s = PL.player_of_series(c, list(c.matches.match_id)).iloc[0]
    assert (s.player, s.matches) == ("A A", 3)


def test_a_badge_says_what_they_did_in_the_final():
    """Player of the Match in three finals read " ·  · " on the player's card."""
    from ccstats import playerdeep as PD
    b, a, z = Book(), _names("A"), _names("Z")
    for k in range(2):
        _game(b, f"m{k}", f"202{6 + k}-07-01", "A", "Z", {"A": a, "Z": z}, scores={"A A": 70 + k})
        b.m[-1].update(stage="Final", knockout=True, player_of_match="A A")
    got = PD.achievements(b.career())
    got = got[(got.player == "A A") & (got.badge == "Player of the Match in a final")]
    assert sorted(got.detail) == ["70", "71"]


def test_totals_never_differ_by_less_than_nothing():
    """A rain game the side with fewer runs won "differed by -22"."""
    from types import SimpleNamespace

    from ccstats.parser import _apart
    from server.matchpage import _rain
    assert _apart({"A": 100, "B": 122}, "A", "B") == "B made 22 more in all" and _apart({"A": 122, "B": 100}, "A", "B") == "the totals differ by 22"
    r = SimpleNamespace(rain=True, result_type="win", loser="B", margin_note="Rain-affected: won by 3 runs by the rain rule (DLS); the totals differ by -22.")
    assert "B made 22 more." in _rain(r) and "-22" not in _rain(r)
    r.margin_note = "Rain-affected: won by 3 runs by the rain rule (DLS); the totals differ by 22."
    assert "the totals differ by 22." in _rain(r)


def test_a_first_season_is_the_first_one_in_the_side():
    """Settling in: somebody in the side in the career's first season, without an innings in it, may have played for years before: their first season isn't known, and isn't the year after."""
    from ccstats import patterns as PT
    b, a, z = Book(), _names("A"), _names("Z")
    old, new = [*a[:10], "O Ldie"], [*a[:9], "O Ldie", "N Ew"]
    for y, side in ((2026, old), (2027, new), (2028, new)):
        for k in range(4):
            _game(b, f"m{y}{k}", f"{y}-05-0{k + 1}", "A", "Z", {"A": side, "Z": z}, section="T20 Blast", fmt="T20", level="Domestic", country="England")
    for r in b.b:
        if r["player"] == "O Ldie" and r["match_id"].startswith("m2026"):
            r.update(did_bat=False, runs=0, balls=0, out=False, how_out="dnb")
    c = b.career()
    b_, _ = PT.tag(c, list(c.matches.match_id))
    of = lambda p: b_[b_.player == p]       # noqa: E731
    assert not of("O Ldie").season_counts.any() and of("N Ew").season_counts.all()
    assert of("N Ew").first_season.tolist() == [True] * 4 + [False] * 4


def test_a_wicket_without_a_run_isnt_worth_endlessly_many():
    """A bowler with wickets and no run conceded over several days: a wicket counts three times at most, and the page works (with Tests and ODIs ticked together it fell over)."""
    b, a, z = Book(), _names("A"), _names("Z")
    for k in range(3):
        _game(b, f"o{k}", f"2026-01-0{k + 1}", "A", "Z", {"A": a, "Z": z})
        _game(b, f"t{k}", f"2026-02-0{k + 1}", "A", "Z", {"A": a, "Z": z}, section="Tests", fmt="Test")
    for r in b.w:
        if r["player"] == "A K" and r["match_id"].startswith("t"):
            r["runs"] = 0
    c = b.career()
    ids = c.matches.match_id
    x = SE.best_xi(c, list(ids[c.matches.section == "Tests"]), team="A")
    d, _ = SE.player_pool(c, list(ids[c.matches.section == "Tests"]), "A")
    assert float(d.set_index("player").bowl_score["A K"]) == 3 * 3.0 and "A K" in set(x.player)
    both = SE.best_xi(c, list(ids), team="A")
    assert "than usual" in both.set_index("player").why["A K"]


def test_a_handful_of_a_seasons_cards_dont_say_how_it_is_played():
    """Six of an IPL's games with the final among them: "2 games each" was read from them, and the race was over after two."""
    from ccstats import shapes as SH
    b, teams = Book(), [f"T{k}" for k in range(10)]
    for k in range(5):
        b.match(f"g{k}", f"2026-04-0{k + 1}", teams[2 * k], teams[2 * k + 1], section="Indian Premier League", fmt="T20", level="Franchise", country="India", winner=teams[2 * k])
    b.match("final", "2026-05-20", teams[0], teams[2], section="Indian Premier League", fmt="T20", level="Franchise", country="India", winner=teams[0], stage="Final")
    got = SH.shape(b.career(), "Indian Premier League", "2026")
    assert (got.games, got.places) == (SH.GAME["Indian Premier League"].games, SH.GAME["Indian Premier League"].places)


def test_a_side_without_a_run_or_without_a_wicket_has_an_honours_board():
    """25 December (careers with wild innings on purpose): a side that had taken no wicket yet, every one of its victims run out, had no honours board but an error."""
    from ccstats import teamlook as TL
    b = Book()
    b.match("m", "2026-01-01", "A", "Z", section="ODIs", fmt="ODI", winner="Z")
    b.inns("m", 1, "A", "Z", [(p, 0, 3, True) for p in _names("A")]).inns("m", 2, "Z", "A", [("Z A", 1, 1, False), ("Z B", 0, 0, False)])
    b.bowl("m", 1, "Z", "A", [("Z K", 33, 0, 0)]).bowl("m", 2, "A", "Z", [("A K", 1, 1, 0)])
    c = b.career()
    for side in ("A", "Z"):
        h = TL.honours(c, c.matches.match_id, side)
        assert h["bowl"] == [] and [x["player"] for x in h["bat"]] == ([] if side == "A" else ["Z A"])


def test_a_tournament_round_the_first_of_april_is_in_one_season_everywhere():
    """A side whose only match of a cup was on 29 March, most of the cup in April: Month by month put it in the season just over (from that side's own matches of the cup), the season's calendar in the
    new one (from all of it). One rule for every page: seasonal.april_of (deep check 58, 29 December)."""
    import re
    from ccstats import seasonal as SN
    from server import insightspage as IP
    from server import styleguide as SG
    b = Book()
    def played(mid, date, home, away, event):
        b.match(mid, date, home, away, section=event, fmt="List A", level="Domestic", country="India", winner=home, event=event, season="2028")
        for no, team, opp in ((1, home, away), (2, away, home)):
            b.inns(mid, no, team, opp, side(team[0], [40, 30, 20, 10, 5, 4, 3, 2, 1, 1, 0]))
    played("own", "2028-03-29", "Mumbai", "Saurashtra", "Vijay Hazare Trophy")
    for k, day in enumerate(("04-02", "04-04", "04-06", "04-08")):
        played(f"rest{k}", f"2028-{day}", "Delhi", "Kerala", "Vijay Hazare Trophy")
    played("league", "2028-04-10", "Mumbai", "Kerala", "Ranji Trophy")
    c = b.career()
    assert SN.april_of(c)["own"] == 2028 and SN.april_of(c, ["Ranji Trophy"]).index.tolist() == ["league"]
    got = IP._months(c, "Mumbai", "", "", ["Mumbai"])
    assert (got["season"], [x["id"] for m in got["months"] for x in m["matches"]]) == ("2028–29", ["own", "league"])
    cal = SG.calendar(c, "Mumbai")
    assert cal["year"] == 2028 and len(cal["results"]) == 2
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    # nobody works it out from part of the career by themselves any more
    for f in [*(root / "ccstats").glob("*.py"), *(root / "server").glob("*.py")]:
        for line in f.read_text(encoding="utf-8").splitlines():
            assert not re.search(r"(?<!def )\bapril_seasons\(", line) or "career.matches" in line, (f.name, line.strip())
