"""A career of one match, and of three from different competitions: where most counts are 1 and many averages rest on
nothing. Found while finishing the 15 charts (22 December): a one-match career said "1 matches", "1 wickets" and "1
stands" in 44 places, and a team page's extras tile couldn't be worked out while nobody had given an extra away yet.

The whole kind, on every version: every answer the pages ask for (the addresses of the frozen copy, turned to the
career's own players, teams and matches) works, no part of it "couldn't be worked out", and no counted word is wrong
for one. Weekly: every test scorecard as a career of its own."""

from __future__ import annotations

import json
import re
import sys
import urllib.parse
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
import freeze  # noqa: E402
from serverkit import FIXTURES, Live, make_pc  # noqa: E402

# every word the site counts things in (their "one" form is the word without its ending)
MANY = ("matches|games|wins|defeats|losses|draws|ties|dismissals|wickets|runs|fifties|hundreds|seasons|balls|overs|stands|players|"
        "teams|points|times|spells|hauls|titles|finals|sixes|fours|ducks|tosses|chases|places|years|days|names|meetings|others|"
        "measures|formats|Tests|ODIs|T20Is|cards|scorecards|files|results|bowlers|batters|openers|partnerships|upsets|competitions|"
        "leagues|cups|months|weeks|hours|minutes|seconds|awards|trophies|tournaments|calls|scores|totals|grounds|venues|sides|units|"
        "maidens|goals|notes|changes|pairs|swings|groups|stages|rounds|streaks|features|badges|wkts|awards|landmarks")
# ("1 matches", but not "3.1 overs", "2/1 ...", "1–1 runs", nor two innings ("0 & 1 runs") or "Division 1 games")
ONE_OF_MANY = re.compile(r"(?<![\w.,–/\-*:+×≥])(?<!\d & )(?<!\d\* & )(?<!Division )1 (?:" + MANY + r")\b")


# (and a format in front of another word: "T20I games", never "T20Is games")
FORMATS_AS_WORDS = re.compile(r"\b(?:T20Is|ODIs|Tests) (?:games?|match(?:es)?|chases?|innings|players?|teams?|batters?|bowlers?|records?|average|series|wins?)\b")


# (a name ending in s takes just the apostrophe: "Gujarat Titans' chance", never "Titans's": 23 December, on 17 pages)
ENDS_IN_S = re.compile(r"[A-Za-z]s['’]s\b")
# (an innings has ten wickets: "About 249 for 11 for an innings", a bowling plan of 24 December)
OVER_TEN = re.compile(r"\b\d{3}(?: for |/)(?:1[1-9]|[2-9]\d)\b(?![\d.]| (?:match|game|inning|over|ball|run|day|season|year)|%)")
SLIPS = (ONE_OF_MANY, FORMATS_AS_WORDS, ENDS_IN_S, OVER_TEN)


def words_of(x, where=""):
    """Every sentence in an answer, with where it sits."""
    if isinstance(x, dict):
        for k, v in x.items():
            yield from words_of(v, f"{where}.{k}")
    elif isinstance(x, list):
        for v in x:
            yield from words_of(v, f"{where}[]")
    elif isinstance(x, str):
        yield where, x


def blank_lines(x, where=""):
    """Every chart (a part with what it is and what it's for) with one of its three lines left blank: with nothing to name yet the second one says so (24
    December: ten charts had a blank one on a career of a few matches)."""
    if isinstance(x, dict):
        if "is_" in x and "for_" in x and not x.get("empty"):
            yield from (f"{where}.{k}" for k in ("is_", "best", "for_") if not (isinstance(x.get(k), str) and x[k].strip()))
        for k, v in x.items():
            yield from blank_lines(v, f"{where}.{k}")
    elif isinstance(x, list):
        for v in x:
            yield from blank_lines(v, f"{where}[]")


# the pages with the "Overall, one, or any together" picker
TOGETHER = {f"/api/{x}" for x in ("stories", "analytics", "insights", "rankings", "hall", "team", "teamvteam", "statbystat", "records", "rivalries", "compare",
                                  "teamleaders", "player", "myteam", "xray")}


def every_answer(live) -> dict:
    """Every address the pages ask, for this career: each player, each team and each match in the places the frozen
    copy names the test career's."""
    names = live.json("/api/names")["names"]
    c = live.app.state.site.career()
    teams = sorted(set(c.matches.home) | set(c.matches.away))
    ask = set()
    for u in json.loads((ROOT / "tests" / "frozen" / "urls.json").read_text(encoding="utf-8")):
        base, _, q = u.partition("?")
        kv = dict(urllib.parse.parse_qsl(q, keep_blank_values=True))
        if kv.get("name"):
            for x in names[:44]:
                ask.add((base, tuple({**kv, "name": x, "section": "", "opps": "", "series": ""}.items())))
        elif "team" in kv:
            for x in ["", *teams[:4]]:
                ask.add((base, tuple({**kv, "team": x, "section": ""}.items()) if "section" in kv else tuple({**kv, "team": x}.items())))
        elif "/api/match/" not in base:
            ask.add((base, tuple(kv.items())))
    if c.matches.section.nunique() > 1:      # (and every page with every format together: the owner's rule of 23 December)
        ask |= {(b, tuple({**dict(k), "section": "Overall"}.items())) for b, k in ask if b in TOGETHER}
    urls = [b + ("?" + urllib.parse.urlencode(list(k), quote_via=urllib.parse.quote) if k else "") for b, k in ask]
    return freeze.ask(live, sorted(urls) + ["/api/match/" + i for i in c.matches.match_id[:6]])


def look(files, tmp):
    from server.app import create_app
    store, _, _ = make_pc(tmp, files=files)
    store.save_preference("tour_done", True)
    live = Live(create_app(store, web=ROOT / "web" / "dist", watch_every=0))
    try:
        got = every_answer(live)
    finally:
        live.stop()
    assert len(got) > 150
    broken = {u: v["error"] for u, v in got.items() if isinstance(v, dict) and set(v) == {"error"}}
    assert not broken, broken
    said = [(u.split("?")[0], where, words) for u, v in got.items() for where, words in words_of(v)]
    lost = sorted({(a, b, w[:120]) for a, b, w in said if "Couldn't be worked out" in w})
    assert not lost, lost
    blank = sorted({(u.split("?")[0], where) for u, v in got.items() for where in blank_lines(v)})
    assert not blank, blank
    wrong = sorted({(a, b, w[max(0, m.start() - 40):m.end() + 30]) for a, b, w in said for r in SLIPS for m in r.finditer(w)})
    assert not wrong, wrong[:20]


TINY = {"one match": ["10_jul_2026-wrc_v_glc_blast_-_s.txt"],
        "one match, not an extra in it": ["17_jul_2026-nht_v_knt_blast_-_sf.txt"],
        "a Test, an ODI and a franchise game": ["16_may_2026-ban_v_pak_2nd_tst.txt", "17_apr_2026-ban_v_nz_1st_odi.txt", "17_apr_2026-gjt_v_klk_ipl.txt"]}


@pytest.mark.parametrize("which", list(TINY))
def test_every_answer_of_a_tiny_career(tmp_path, which):
    files = [f for f in FIXTURES if f.name in TINY[which]]
    assert len(files) == len(TINY[which])
    look(files, tmp_path)


@pytest.mark.weekly
@pytest.mark.parametrize("i", range(len(FIXTURES)), ids=[f.stem for f in FIXTURES])
def test_every_scorecard_as_a_career_of_its_own(tmp_path, i):
    look([FIXTURES[i]], tmp_path)


def test_counting_words():
    """One rule for them all, the same on the server (`counted`) and on the pages (`plural`)."""
    from ccstats.stats import counted
    said = {(1, "match"): "1 match", (0, "match"): "0 matches", (2, "match"): "2 matches", (1204, "run"): "1,204 runs", (1, "fifty"): "1 fifty",
            (3, "fifty"): "3 fifties", (1, "innings"): "1 innings", (4, "innings"): "4 innings", (5, "inns"): "5 inns", (1, "six"): "1 six",
            (2, "six"): "2 sixes", (2, "loss"): "2 losses", (6, "day"): "6 days", (2, "T20I series"): "2 T20I series", (1, "ODI chase"): "1 ODI chase"}
    assert {k: counted(*k) for k in said} == said
    ts = (ROOT / "web" / "src" / "format.ts").read_text(encoding="utf-8")
    assert "(innings|inns|series)$" in ts and "[^aeiou]y$" in ts and "(ch|sh|ss|x)$" in ts
    # and no page counts by itself: a number put straight before a word that has a form for one
    loose = []
    for f in (ROOT / "web" / "src").rglob("*.ts*"):
        if f.name in ("features.ts",):
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), start=1):
            if re.search(r"\?\? \"\"\} (?:matches|games)`", line):
                loose.append(f"{f.name}:{i}")
    assert not loose, loose
