"""words.py HARVEST [kinds]: every sentence and label the site says (harvest.py's answers), read for what is never right, whatever the numbers are (checks 52 and 53):

  - a number of a thousand or more without its comma in a sentence (years, dates and team ratings aside);
  - "1 runs", "2 match"; "a 8", "an 5"; a word said twice; two spaces; a space before a comma; an empty bracket; "nan", "None", "undefined", "inf"; -0, +0; a hyphen for a minus; two full stops;
  - a range or a bowler's figures with a hyphen ("no. 1-2", "3-67"): 1–2 and 3/67 everywhere;
  - "he", "him", "his", "she", "her" of a player (always "they");
  - fielding (catches, stumpings) anywhere but in how somebody got out;
  - a sentence with a hole in it ("beaten by .").

`tests/test_words.py` reads the frozen answers the same way on every run. Each kind is listed once for a page and a place in its answer, with how often."""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlparse

SKIP = {"id", "ids", "links", "link", "source", "href", "to", "first_id", "last_id", "match_id", "series", "key", "icon", "logo", "csv", "date", "start", "end", "url", "file", "colour", "color", "d", "series_id", "text_", "path"}
ONE = r"(?:run|wicket|match|game|ball|over|season|hundred|fifty|six|win|defeat|duck|stand|player|side|team|batter|bowler|month|day|year|point|place|time|format|competition|session)"
MANY = r"(?:runs|wickets|matches|games|balls|overs|seasons|hundreds|fifties|sixes|fours|wins|defeats|ducks|stands|players|sides|teams|batters|bowlers|months|days|years|points|places|times|formats|competitions)"
RULES = {
    "no comma": re.compile(r"(?<![\d.,#/:\-–−A-Za-z])(?!(?:19|20)\d\d(?!\d))\d{4,}(?![\d]*[/\-–:]\d)(?![\d.]*[A-Za-z_])"),
    "1 with many": re.compile(rf"(?<![\d.,–\-/·&] )(?<![\d.,–\-/])1 {MANY}\b(?! (?:in|to) )"),
    "many with one": re.compile(rf"(?<![\dA-Za-z.,/–\-])(?:[2-9]|[1-9]\d+|\d,\d{{3}}) {ONE}\b(?!-|s| out\b)"),
    "only one of them": re.compile(r"\b(?:[Tt]heir|[Tt]hose|[Tt]hese|[Ll]ast|[Nn]ext|[Tt]he|[Ff]irst|[Oo]ther|[Yy]our|(?!Division|Group|Round|Pool)[A-Za-z]+(?:'s|s')) 1 (?!of |in |to |v |over |and |by |for |each|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\b)[a-zA-Z]|\b0 of 0\b"),
    "one were": re.compile(r"(?<![\d.,])1 of (?:the |their |these |those )?\d+ (?:\w+ )?were\b"),
    "a or an": re.compile(r"\b[aA] (?:8\d*|11|18)\b(?!-)|\ba (?:8\d*|11|18)-[a-z]|\b[aA]n (?!(?:8\d*|11|18)\b)\d|\ba (?:average|even|innings|over|hour|ODI|easy|opener|all-rounder|early|old|all)\b|\ban (?:run|wicket|match|Test|T20|batter|bowler|half)\b"),
    "a word twice": re.compile(r"\b([a-z]{2,}) \1\b"),
    "spaces": re.compile(r"  | [,.;:](?: |$)|\( | \)|\(\)"),
    "not a word": re.compile(r"\bnan\b|\bNaN\b|\bNone\b(?! (?:of|yet)\b)|\bundefined\b|\bnull\b|\binf\b|\bInfinity\b|\bNaT\b"),
    "nought with a sign": re.compile(r"(?<![\w.])[-+−]0(?:\.0+)?(?![\d.\\/])"),
    "two numbers running into each other": re.compile(r"\b(?:Division|Group|Pool|Plate) \d (?!(?:19|20)\d\d\b)\d|\bunder \d+ \d+\b(?! \d)"),          # (not a chart's axis: "out for under 10  0 10 20 30")
    "a rating's nought in brackets": re.compile(r"\b1[1-9]\d\d \(0\)"),
    "a hyphen for a minus": re.compile(r"(?:^|(?<=[ (]))-\d+(?:\.\d+)?%?(?=$|[ ),.;])"),
    "a hyphen in a range or a figure": re.compile(r"(?<![\w.:/–-])\d{1,3}-\d{1,3}(?![\w.:/–-])"),
    "stops": re.compile(r"(?<!\.)\.\.(?!\.)|,,|;\.|:\.|\.;|,\."),
    "he or she": re.compile(r"\b(?:he|him|his|she|her|hers|himself|herself|He|His|She|Her)\b"),
    "fielding": re.compile(r"\b(?:catches|stumpings|ct/st|run-out credits?)\b", re.I),
    # (nothing said as if it were something: 30 December, reading the pages through)
    "an average of nothing": re.compile(r"\b(?:at|average|averages|averaging|economy|rate) –(?=$|[ ,.;)])|\(before that –\)"),
    "nought of a thing": re.compile(r"(?<![\d.,–\-/&] )(?<![\d.,–\-/])0 (?:wins? (?:in|from|where)\b|wickets,|wickets [A-Z]|matches here|games\))|: 0 (?:runs, average|wickets)"),
    "nought of them": re.compile(r"(?<![\d.,–\-/])0 of (?:the last|the only|their last|its last|them|those|these)\b|(?<![\d.,–\-/])0 (?:still had|had no|calls|decided by)\b"
                                 r"|\b(?:won|lost|drew) 0 (?:and|,)|\bwait: 0\b|(?<![\d.,–\-/])0 (?:batting first|chasing|batting second)\b"),
    "a hole": re.compile(r"\b(?:by|for|v|against|with|and|than|to|of|from|at|in) (?:,|\.(?!\.)|\)|;|:)|(?:\S+ ){3,}(?:by|v|against|than)$"),
}
# what is right though a rule says it isn't: (the rule, what the sentence has in it)
FINE = [("no comma", re.compile(r"\bElo\b|\brated 1\d{3}\b|[Rr]ating|on 1[1-9]\d\d\b|\bat 1[1-9]\d\d\b|\(now 1\d{3}\)|, 1\d{3} \([+−]|on the 1500|, 1500$|^1\d{3} \d+%$|1000 = |1100 = |starts on 1500|^1\d{3} v 1\d{3}$|^✓ 1\d{3}$|over the last \d+, \d+ of")),
        ("no comma", re.compile(r"1000 being an average|: 1\d{3} ·.*#: \d|^\d+(?:st|nd|rd|th) · 1\d{3}$|Division 1 \d{3,4}$")),
        ("a hole", re.compile(r"\S+ : \S.*(?: ;|\.$)")),                                              # (a key: "P : Played ; W : Won", each a piece of its own on the page)
        ("no comma", re.compile(r"by an innings and \d{4} runs")),                                  # (the result as the game prints it)
        ("no comma", re.compile(r"^Only one day to draw so far: ")),                                       # (team ratings: never a comma)
        ("no comma", re.compile(r"^[\d.]+$")),                                                   # (a table's own cell: the page writes the comma, tests/test_web.py)
        ("many with one", re.compile(r"in the top \d+ over|over the \d+:|T20 hundred|T20 fifty|End of 20\d\d season|out of 10 over|\d+ match days|20\d\d season|no\. \d+ player|\d+ run stand|(?:19|20)\d\d (?:season|match|game|win|side|team|year)|best of \d+ player|T20 (?:match|game|side|team|season|player|batter|bowler)|over the last \d+\), \d+ of|one of|of \d+ here|strike rate of \d+ over \d")),
        ("many with one", re.compile(r"(?:Division|Group) \d+ (?:batter|bowler|all-rounder|side|team|match|game|season|innings|player|pair)")),
        ("1 with many", re.compile(r"(?:Division|Group|no\.|No\.|innings|number|top|rank|Round) 1 (?:matches|games|teams|sides|runs|wickets|seasons)")),
        ("a hole", re.compile(r"nothing to go by$")),
        ("fielding", re.compile(r"[Nn]o fielding|caught|Catches win"))]


def walk(v, at=""):
    if isinstance(v, dict):
        for k, x in v.items():
            if k not in SKIP:
                yield from walk(x, f"{at}.{k}")
    elif isinstance(v, list):
        for x in v:
            yield from walk(x, at + "[]")
    elif isinstance(v, str):
        yield at, v


def wrong(s: str):
    """(the rule, where it is) for everything in this sentence that is never right."""
    for name, rule in RULES.items():
        m = rule.search(s)
        if m and not any(n == name and r.search(s) for n, r in FINE):
            yield name, m


def read_all(answers):
    """{(rule, page, place in its answer): [(sentence, address), ...]} and how many were read; `answers`: (address, answer) pairs."""
    found, n = defaultdict(list), 0
    for url, got in answers:
        u = urlparse(url)
        tab = parse_qs(u.query).get("tab", [""])[0]
        page = re.sub(r"/api/match/.*", "/api/match", u.path) + (f" {tab}" if tab else "")
        for at, s in walk(got):
            n += 1
            for name, _ in wrong(s):
                found[name, page, at].append((s, url))
    return found, n


def main() -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from harvest import read as answers
    folder, kinds = sys.argv[1], (sys.argv[2].split(",") if len(sys.argv) > 2 else ["pages"])
    found, n = read_all((u, g) for u, status, g in answers(folder, *kinds) if status == 200)
    print(f"{n:,} sentences and labels read")
    by = Counter()
    for (name, _, _), got in found.items():
        by[name] += len(got)
    for name in RULES:
        ks = sorted((k for k in found if k[0] == name), key=lambda k: -len(found[k]))
        print(f"\n== {name}: {by[name]:,} in {len(ks)} places")
        for k in ks[:40]:
            s, _ = found[k][0]
            m = RULES[name].search(s)
            print(f"  {len(found[k]):5} {k[1]} {k[2]} | …{s[max(0, m.start() - 70):m.end() + 70]}…")


if __name__ == "__main__":
    main()
