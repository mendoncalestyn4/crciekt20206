"""A figure is rounded once, where it's shown (30 December: a team rated 1452.51 stood as 1452 on the strength board and 1453 on the ladder beside it, because the first had gone through
"1452.5"). Here: every figure the server rounds to a tenth (or a hundredth) and the page rounds again, by its name. A pair that only shares a name, or that is shown to those same places, is on the
list below once somebody has looked at it."""
import collections
import glob
import os
import re

ROOT = os.path.join(os.path.dirname(__file__), "..")
# name: the server's (or the engine's) file > the page's file
LOOKED_AT = {
    "average": {"breakers.py > playerlook.tsx", "round9.py > playerlook.tsx"}, "ball": {"winnerslook.py > versus.tsx"}, "bat": {"ranking.py > round9.tsx", "winnerslook.py > round9.tsx", "winnerslook.py > versus.tsx", "ranking.py > versus.tsx"},
    "bowl": {"ranking.py > Insights.tsx", "ranking.py > round9.tsx"}, "change": {"ranklook.py > insightlook.tsx", "ranklook.py > upclose.tsx"}, "done": {"fixturespage.py > Fixtures.tsx"},
    "elo": {"styleguide.py > *"}, "peak": {"ranklook.py > ranklook.tsx"}, "gain": {"round9.py > MyTeam.tsx", "round9.py > myteam.tsx"}, "now": {"ranklook.py > leaderlook.tsx", "ranklook.py > seasonboards.tsx", "ranklook.py > upclose.tsx"},
    "r": {"styleguide.py > *"}, "rating": {"leaderspage.py > StyleGuide.tsx", "leaderspage.py > fm.tsx", "leaderspage.py > match.tsx", "leaderspage.py > matchcharts.tsx"},
    "v": {"boxlook.py > matchcharts.tsx", "boxlook.py > round9.tsx", "insightspage.py > matchcharts.tsx", "insightspage.py > round9.tsx"}, "wickets": {"round9.py > *"}, "y": {"analyticspage.py > insightlook.tsx"},
    "value": {f"{a} > *" for a in ("insightspage.py", "leaderspage.py", "ranklook.py", "storiespage.py", "winnerslook.py")}}


def _files(*kinds):
    return sorted(f for k in kinds for f in glob.glob(os.path.join(ROOT, *k.split("/")), recursive=True))


def pairs() -> set:
    """(the figure's name, "server file > page file") of every figure rounded to fewer places again on a page."""
    served = collections.defaultdict(set)
    for f in _files("server/*.py", "ccstats/*.py"):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                for m in re.finditer(r"\bround\(", line):
                    i, deep = m.end(), 1
                    while i < len(line) and deep:
                        deep += (line[i] == "(") - (line[i] == ")")
                        i += 1
                    places = re.search(r",\s*([123])$", line[m.end():i - 1])
                    name = re.search(r'(\w+)=[^=,]*$', line[:m.start()]) or re.search(r'"(\w+)":\s*(?:None if [^,()]* else |\[|float\()?$', line[:m.start()])
                    if places and name:
                        served[name.group(1)].add((os.path.basename(f), int(places.group(1))))
    out = set()
    for f in _files("web/src/**/*.tsx", "web/src/**/*.ts"):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                for m in re.finditer(r"\b(f0|elo|rnd|pct|sgn|onUsual|f1|plural|Math\.round)\((?:Math\.abs\()?(?:[\w.!\[\]]+?)\.(\w+)!?\)?(?:,\s*(\d))?", line):
                    fn, name = m.group(1), m.group(2)
                    places = 1 if fn == "f1" else int(m.group(3)) if fn == "sgn" and m.group(3) else 0
                    out |= {(name, f"{a} > {os.path.basename(f)}") for a, n in served[name] if n > places}
    return out


def test_a_figure_is_rounded_once():
    new = sorted((n, p) for n, p in pairs() if not {p, p.split(" > ")[0] + " > *"} & LOOKED_AT.get(n, set()))
    assert not new, "rounded by the server and again by the page: send it whole (or to six places), or put it on the list here once you've seen it isn't the same figure: " + "; ".join(f"{n}: {p}" for n, p in new)


def test_the_check_sees_one():
    """(the strength board's as it was)"""
    line = "rows.append(dict(rank=i, team=r.team, elo=round(float(r.elo), 1), peak=2))"
    m = re.search(r"\bround\(", line)
    assert re.search(r'(\w+)=[^=,]*$', line[:m.start()]).group(1) == "elo"
    assert any(n == "elo" for n, _ in pairs())
