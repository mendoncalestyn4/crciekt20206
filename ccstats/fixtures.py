"""Your schedule.  You add series and tournaments on the Fixtures page (with the
pickers, or typed one per line); each fixture is ticked off when its scorecard
turns up, matched by teams, format and order (dates are optional: a fixture takes
its exact date from its scorecard).  On top of that: the next match, series
previews and live series situations, the World Test Championship race with your
remaining Tests, milestone countdowns, season goals, series reports, a year
calendar, and home / away taken from your schedule."""

from __future__ import annotations

import re
import uuid
from itertools import product

import numpy as np
import pandas as pd

from . import hidden
from .bygroup import of_player
from . import names as NM
from .competitions import KNOWN
from .stats import begun_in, FORMAT_GAME, a_day, counted, ordinal, poss, the_counted
from .stats import on_day

FORMATS = ["Test", "ODI", "T20I", "T20", "The Hundred", "List A", "First-class"]
INTL = {"Test", "ODI", "T20I"}
# every national side in the game, spelt as the game prints it ("UAE", "USA"); World XI A / B aren't countries
NATIONS = {real for country, _, real in NM.TEAMS if country == "International" and not real.startswith("World XI")}
ABBR = {"eng": "England", "aus": "Australia", "ind": "India", "nz": "New Zealand", "sa": "South Africa",
        "rsa": "South Africa", "wi": "West Indies", "sl": "Sri Lanka", "pak": "Pakistan", "ban": "Bangladesh",
        "bang": "Bangladesh", "afg": "Afghanistan", "ire": "Ireland", "zim": "Zimbabwe", "sco": "Scotland",
        "ned": "Netherlands", "uae": "UAE", "nep": "Nepal", "png": "Papua New Guinea", "hk": "Hong Kong",
        # teams' own short forms (from the game's team names; only the ones no other team shares)
        "csk": "Chennai Super Kings", "kkr": "Kolkata Knight Riders", "rcb": "Royal Challengers Bengaluru",
        "mi": "Mumbai Indians", "lsg": "Lucknow Super Giants", "srh": "Sunrisers Hyderabad", "pbks": "Punjab Kings",
        "dsg": "Durban's Super Giants", "jsk": "Joburg Super Kings", "tkr": "Trinbago Knight Riders",
        "ssc": "Sinhalese Sports Club", "ncc": "Nondescripts", "ccc": "Combined Campuses and Colleges"}
# other spellings of a country, as the game prints it
COUNTRY_SPELLINGS = {"united arab emirates": "uae", "united states of america": "usa", "united states": "usa"}
TOURNAMENTS = ["T20 World Cup", "ODI World Cup", "Champions Trophy", "Asia Cup", "World Test Championship Final"]
TOURNAMENT_FORMAT = {"T20 World Cup": "T20I", "ODI World Cup": "ODI", "Champions Trophy": "ODI",
                     "World Test Championship Final": "Test"}
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
COLUMNS = ["id", "team", "series", "opponent", "format", "no", "venue", "date", "month", "games"]


def new_id() -> str:
    return uuid.uuid4().hex[:10]


def month_label(month: str) -> str:
    """'2027-01' -> 'Jan 2027'."""
    if not month:
        return ""
    y, mo = month.split("-")
    return f"{MONTHS[int(mo) - 1]} {y}"


def plural(fmt: str, n: int) -> str:
    word = FORMAT_GAME.get(fmt, fmt)
    return f"{n} {word}{'' if n == 1 else 's'}"


def series_label(opponent: str, fmt: str, n: int, venue: str, month: str, date: str = "") -> str:
    when = month_label(month) if month else ""
    if n == 1 and date:
        when = on_day(date)
    bits = [f"v {opponent}", plural(fmt, n)] + ([venue] if venue else []) + ([when] if when else [])
    return " · ".join(bits)


def make_series(team: str, opponent: str, fmt: str, n: int, venue: str = "", month: str = "", date: str = "",
                dates: list[str] | None = None) -> list[dict]:
    """Rows for a series of n matches (1 = a one-off). `date` is the first match's date; `dates` gives each
    match's ('' where it isn't known yet). The month is the first known date's, if any."""
    dates = [str(d or "") for d in (dates or [])][:n]
    dates += [""] * (n - len(dates))
    if date and not dates[0]:
        dates[0] = date
    known = [d for d in dates if d]
    if known:
        month = pd.Timestamp(known[0]).strftime("%Y-%m")
    label = series_label(opponent, fmt, n, venue, month, dates[0])
    return [dict(id=new_id(), team=team, series=label, opponent=opponent, format=fmt, no=k, venue=venue,
                 date=dates[k - 1], month=month, games=0) for k in range(1, n + 1)]


def dates_in_order(dates: list) -> str:
    """'' when the known dates (blanks skipped) go forward match by match; otherwise what's wrong."""
    last = None
    for k, d in enumerate(dates, start=1):
        if not d:
            continue
        d = pd.Timestamp(d)
        if last is not None and d <= last[1]:
            return (f"The date of match {k} ({on_day(d)}) is "
                    + ("the same day as" if d == last[1] else "before") + f" match {last[0]} ({on_day(last[1])}).")
        last = (k, d)
    return ""


def make_tournament(team: str, name: str, fmt: str, month: str = "", games: int = 0) -> list[dict]:
    label = name + (f" · {month_label(month)}" if month else "")
    # no venue: a tournament's home and away (a World Cup at home, an IPL home game) come from the scorecards
    return [dict(id=new_id(), team=team, series=label, opponent="", format=fmt, no=0, venue="", date="",
                 month=month, games=int(games or 0))]


# --------------------------------------------------------------------------- #
# typing it instead: one series, match or tournament per line
# --------------------------------------------------------------------------- #

MON_NAMES = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
_FMT_WORDS = r"(tests?|odis?|t20is?|t20s?|one-?day(?:ers?)?|hundred|list a|first-class|fc)"
RE_ISO = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
RE_DMY = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?[\s/.-]+((?:{MON_NAMES})[a-z]*\.?|\d{{1,2}})[\s/.-]+(\d{{4}})\b")
RE_MON_YEAR = re.compile(rf"\b((?:{MON_NAMES}))[a-z]*\.?\s+(\d{{4}})\b")
RE_YEAR_MON = re.compile(r"\b(\d{4})-(\d{1,2})\b")


def _mon_num(word: str) -> int:
    return [x.lower() for x in MONTHS].index(word[:3].lower()) + 1


MOST_GAMES = 60        # in one tournament (no side has ever played as many)


def a_month(year: int, month: int) -> str | None:
    """A month of the schedule, "2027-01", or None for one a career can't have: a slip in the year ("May 2999") or a 13th month was kept, and no page could count the days to it
    (25 December)."""
    return f"{year:04d}-{month:02d}" if 1 <= month <= 12 and 1900 <= year <= 2200 else None


def sound(rows: list[dict]) -> list[dict]:
    """The schedule as kept, with a month or a day no calendar has (kept by an older version, before `a_month`) left blank: every page can count on the rest."""
    def ok(r: dict) -> bool:
        month, date = str(r.get("month") or ""), str(r.get("date") or "")
        m = RE_YEAR_MON.fullmatch(month)
        return (not month or (m is not None and a_month(int(m.group(1)), int(m.group(2))) is not None)) and (not date or a_day(date) is not None)

    def put_right(r: dict) -> dict:
        day = a_day(r.get("date") or "")
        m = RE_YEAR_MON.fullmatch(str(r.get("month") or ""))
        date = f"{day:%Y-%m-%d}" if day is not None else ""
        return dict(r, date=date, month=(a_month(int(m.group(1)), int(m.group(2))) if m else None) or date[:7])
    return rows if all(map(ok, rows)) else [r if ok(r) else put_right(r) for r in rows]


def _fmt_of(word: str) -> str:
    w = word.lower()
    if w.startswith("test"):
        return "Test"
    if w.startswith("odi") or w.startswith("one"):
        return "ODI"
    if w.startswith("t20i"):
        return "T20I"
    if w.startswith("t20"):
        return "T20"
    if "hundred" in w:
        return "The Hundred"
    if w == "list a":
        return "List A"
    return "First-class"


TOURNEY_RE = re.compile(r"\b(cup|trophy|championship|league|tournament|wtc|final|qualifier[12]?|eliminator[12]?)\b")
_NOT_TEAM = {"test", "tests", "odis", "t20s", "t20is", "home", "away", "neutral", "match", "matches", "games", "series"}
_TRAILING_FMT = re.compile(r"tests?|odis?|t20is?|t20s?|fc|first-class")
# a format word followed by one of these starts a name ("T20 World Cup", "T20 Blast", "ODI Super League")
_NAME_AFTER_FMT = {"world", "blast", "cup", "league", "challenge", "championship", "bash", "trophy", "series", "super",
                   "final", "qualifier", "smash", "cricket", "competition"}
_KNOWN_KEYS = sorted(KNOWN, key=lambda k: (-len(k), k))  # the longest name first ("t20 world cup" before "world cup")
_KNOWN_NAMES = {v[0] for v in KNOWN.values()}  # the site's own competition names
_ALIASES = {"ipl": "indian premier league", "psl": "pakistan super league", "bbl": "big bash league",
            "cpl": "caribbean premier league", "bpl": "bangladesh premier league", "lpl": "lanka premier league",
            "mlc": "major league cricket"}
# a stage names no event of its own (a tournament's knockout games come with it by themselves); "Qualifier 1"
# is joined up first ("qualifier1") so its number is never read as a day or a match count
_STAGE_NO = re.compile(r"\b(qualifier|eliminator)\s+([12])\b(?!\s*(?:matches|match|games|game)\b)")
_STAGE_WORDS = re.compile(r"(?<![a-z])(?:(?:semi|quarter)[- ]?)?finals?(?![a-z])|(?<![a-z])(?:qualifier|eliminator)[12](?![0-9])"
                          r"|(?<![a-z])eliminator(?![a-z])|(?<![a-z])play-?offs?(?![a-z])")
_PLACEHOLDER = r"\b(?:tbc|tba|tbd|opponent|opposition|winner)\b|\?+"  # "v TBC", "v ?": the opponent isn't known yet
_MODIFIERS = r"u19|u-19|under-19|under 19|legends|women's|womens|women|emerging|youth|masters|veterans"


def _exact_team(text: str, known: list[str]) -> tuple[str, str]:
    """(team, text without it): a full team name (longest first), else a short form (NZ, SA, WI)."""
    low = f" {text} "
    for t in sorted(set(known), key=lambda t: (-len(t), t)):  # longest first, then A-Z: the same every run
        mm = re.search(rf"(?<![a-z]){re.escape(t.lower())}(?![a-z])", low)
        if mm:
            return t, low[:mm.start()] + " " + low[mm.end():]
    for w in low.split():
        if w in ABBR and ABBR[w] in known:
            return ABBR[w], re.sub(rf"(?<![a-z]){re.escape(w)}(?![a-z])", " ", low)
    return "", low


def _guess_team(parts: list[str], known: list[str]) -> tuple[str, str, list[str]]:
    """A team from one word of these parts of the line ("Kolkata", "Austral"): the first word of 4+ letters
    that starts a word of exactly one team's name.  (team, that word, the teams a word could mean when it
    fits several and no word fits one)."""
    unsure: list[str] = []
    for part in parts:
        for w in part.split():
            if len(w) < 4 or w in _NOT_TEAM or not re.fullmatch(r"[a-z][a-z'.-]*", w):
                continue
            hits = sorted({t for t in known if any(x.startswith(w) for x in t.lower().split())})
            if len(hits) == 1:
                return hits[0], w, []
            if len(hits) > 1 and not unsure:
                unsure = hits
    return "", "", unsure


def _tidy(text: str) -> str:
    """Lower case; short forms spelt out (IPL, PSL, BBL …); brackets gone; "T20I World Cup" is the T20 World Cup;
    a stage's number joined to it ("qualifier1")."""
    s = f" {text.lower()} "
    s = re.sub(r"[\[\]·,;|–—]", " ", s)  # round brackets stay until "(h)" / "(a)" are read
    s = re.sub(rf"\b({'|'.join(_ALIASES)})\b", lambda mm: _ALIASES[mm.group(1)], s)
    s = re.sub(rf"\b({'|'.join(COUNTRY_SPELLINGS)})\b", lambda mm: COUNTRY_SPELLINGS[mm.group(1)], s)
    s = re.sub(r"\bt20is?(?=\s+world\b)", "t20", s)
    return _STAGE_NO.sub(r"\1\2", s)


def _known_competition(s: str) -> tuple[str, tuple | None, tuple | None, str]:
    """In tidied text: (its title, the competition's entry when the title is exactly a competition the site knows,
    the competition named in it at all, the text without that name).  "U19 World Cup", "Legends World Cup"
    and an international "… Qualifier" are events of their own: titled so, with no entry; a sponsor's name
    ("Royal London", "Vitality") is dropped.  ("World Cup 2027" isn't "World Cup 20", the T20 one.)"""
    km = next((mm for k in _KNOWN_KEYS for mm in [re.search(rf"(?<![a-z0-9]){re.escape(k)}(?![a-z0-9])", s)] if mm), None)
    if not km:
        return "", None, None, s
    key = km.group(0)
    base = KNOWN[key]
    rest = re.sub(rf"(?<![a-z0-9]){re.escape(key)}(?![a-z0-9])", " ", s)
    mod = re.search(rf"\b({_MODIFIERS})\s+(?:[a-z0-9-]+\s+)?{re.escape(key)}", s)
    qual = base[2] == "International" and re.search(r"\bqualifiers?\b", rest)
    if mod or qual:
        title = " ".join(x for x in ((mod.group(1).capitalize() if mod else ""), base[0], "Qualifier" if qual else "") if x)
        return title, None, base, rest
    return base[0], base, base, rest


def canonical_tournament(name: str) -> str:
    """The site's name for a tournament name typed anywhere (the picker's "Other…" too): "IPL" -> Indian
    Premier League, "Vitality Blast" -> T20 Blast, "U19 World Cup" -> U19 ODI World Cup; a name the site
    doesn't know is kept as typed, without any stage ("Big Bash semi-final" -> Big Bash)."""
    title, _, _, _ = _known_competition(re.sub(r"[()]", " ", _tidy(name)))
    if title:
        return title
    plain = re.sub(r"(?i)\b((?:semi|quarter)[- ]?finals?|finals?|play-?offs?|eliminator(?:\s*[12])?|qualifier\s*[12])\b",
                   " ", name)
    return " ".join(plain.split()) or " ".join(name.split())


def parse_line(line: str, team: str, known: list[str]) -> tuple[list[dict], str]:
    """Rows for one typed line, or an explanation of what's missing.

    A competition the site knows is found by its name first (its words are never a team's).  The opponent: a
    full team name or a short form (NZ, SA) anywhere else in the line; otherwise one word of it ("Kolkata",
    "Austral"), looked for only in the parts of the line that aren't a tournament's name.  Beside a known
    competition with no "v", a country is where it's played, never the opponent ("T20 World Cup in India",
    "IPL in India"); in a league a franchise or county named is ("IPL Mumbai Indians").  A line with "v" and
    a number of matches ("… v Austral 3 Tests") is a series.  Without an opponent it's a tournament; a format
    typed with it ("IPL T20", "Asia Cup (T20I)") is used as typed, and format words inside a name ("T20 World
    Cup", "One-Day Cup") only help work it out.  A stage ("final", "Qualifier 1") names no event of its own."""
    raw = line.strip()
    if not raw or raw.startswith("#"):
        return [], ""
    s = _tidy(raw)
    date = month = ""
    try:
        if (m := RE_ISO.search(s)):
            date = pd.Timestamp(int(m.group(1)), int(m.group(2)), int(m.group(3))).strftime("%Y-%m-%d")
            s = s.replace(m.group(0), " ")
        elif (m := RE_DMY.search(s)):
            mo = m.group(2)
            date = pd.Timestamp(int(m.group(3)), int(mo) if mo.isdigit() else _mon_num(mo),
                                int(m.group(1))).strftime("%Y-%m-%d")
            s = s.replace(m.group(0), " ")
        if date and a_month(int(date[:4]), int(date[5:7])) is None:
            raise ValueError(date)
    except (ValueError, IndexError):
        return [], f"couldn't read the date in “{raw}”"
    if date:
        month = date[:7]
    elif (m := RE_MON_YEAR.search(s) or RE_YEAR_MON.search(s)):
        month = a_month(*((int(m.group(2)), _mon_num(m.group(1))) if m.re is RE_MON_YEAR else (int(m.group(1)), int(m.group(2)))))
        if month is None:
            return [], f"there's no month “{m.group(0).strip()}” (in “{raw}”)"
        s = s.replace(m.group(0), " ")
    venue = ""
    mv = re.search(r"\b(home|away|neutral)\b|\((h|a|n)\)|(?:^|\s)@(?=\s)", s)
    if mv:
        venue = {"h": "home", "a": "away", "n": "neutral"}.get((mv.group(2) or ""), mv.group(1) or "away")
        s = s.replace(mv.group(0), " ")
    s = re.sub(r"[()]", " ", s)  # "Asia Cup (T20I)"
    fmt, n = "", None
    mc = re.search(rf"\b(\d+|{'|'.join(WORDS)})\s*(?:x\s*)?{_FMT_WORDS}\b", s)
    if mc:
        n = int(mc.group(1)) if mc.group(1).isdigit() else WORDS[mc.group(1)]
        fmt = _fmt_of(mc.group(2))
        s = s.replace(mc.group(0), " ")
    games = 0
    mg = re.search(r"\b(\d+)\s*(?:matches|match|games|game)\b", s)
    if mg:
        games = int(mg.group(1))
        s = s.replace(mg.group(0), " ")
        if games > MOST_GAMES:
            return [], f"{games:,} games in one tournament? Check “{raw}”"
    s = re.sub(rf"(?<![a-z]){re.escape(team.lower())}(?![a-z])", " ", s)  # your own team isn't the opponent
    others = sorted(set(known) - {team}, key=lambda t: (-len(t), t))  # longest first, then A-Z: the same every run
    title, comp, named_comp, team_text = _known_competition(s)
    parts = re.split(r"\b(?:v|vs|versus|against)\b", team_text)
    has_v = len(parts) > 1
    later = " ".join(parts[1:])
    placeholder = has_v and re.match(rf"\s*(?:{_PLACEHOLDER})", later)  # "final v TBC", "v ?"
    opp, rest = "", team_text
    if not placeholder:
        if named_comp and not has_v:
            # beside a known competition: a country is where it's played; in a league, a franchise or county
            # named is the opponent ("IPL Mumbai Indians Apr 2027")
            if named_comp[2] != "International":
                clubs = [t for t in others if t not in NATIONS]
                opp, rest = _exact_team(re.sub(rf"\b({'|'.join(map(re.escape, ABBR))})\b", " ", team_text), clubs)
        else:
            opp, rest = _exact_team(team_text, others)
            if not opp:
                guess, word, unsure = _guess_team([x for x in parts if not TOURNEY_RE.search(x)], others)
                if guess:
                    opp, rest = guess, re.sub(rf"(?<![a-z]){re.escape(word)}(?![a-z])", " ", team_text)
                elif unsure:
                    return [], f"“{raw}” could mean {' or '.join(unsure[:3])}: write more of the name"
                elif has_v and (n or games) and later.strip():
                    return [], f"couldn't find the team after “v” in “{raw}”: check the spelling of the opponent"
    if opp:
        if not fmt:
            mf = re.search(rf"\b{_FMT_WORDS}\b", rest)  # a format typed on the line comes first…
            if mf:
                fmt = _fmt_of(mf.group(1))
            elif named_comp and named_comp[1]:  # …else the competition's ("IPL Mumbai Indians 1 match": a T20)
                fmt = named_comp[1]
        if not fmt:
            return [], f"say the format (Tests, ODIs or T20Is) in “{raw}”"
        if fmt == "T20" and opp in NATIONS:  # a T20 between countries is a T20I; a franchise game stays T20
            fmt = "T20I"
        if fmt == "T20I" and opp not in NATIONS:
            fmt = "T20"
        n = n or games or 1
        if n > 10:
            return [], f"{n} matches in one series? Check “{raw}”"
        return make_series(team, opp, fmt, n, venue, month, date), ""
    # a tournament: a format word typed with it is used as typed; one that starts a name is part of the name
    tokens = s.split()
    typed, name_tokens = fmt, []
    for i, w in enumerate(tokens):
        nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
        if _TRAILING_FMT.fullmatch(w) and nxt not in _NAME_AFTER_FMT:
            typed = typed or _fmt_of(w)
            if w in {"t20i", "t20is"} and not fmt:  # "T20I" beats a "T20" typed earlier
                typed = "T20I"
            continue
        name_tokens.append(w)
    if not title:
        # the name is the part of the line that reads like one (before "v", or after it: "v TBC … Cup"), without
        # a stage or a placeholder
        text = " ".join(name_tokens)
        bits = re.split(r"\b(?:v|vs|versus|against)\b", text)
        name_bit = next((b for b in bits if TOURNEY_RE.search(b)), bits[0] if bits[0].strip() else " ".join(bits))
        name_bit = _STAGE_WORDS.sub(" ", re.sub(rf"(?:{_PLACEHOLDER})", " ", name_bit))
        name = " ".join(w for w in re.sub(r"\b(the|in|at|of|for)\b", " ", name_bit).split() if w)
        staged = bool(_STAGE_WORDS.search(text))  # "Big Bash semi-final": a tournament's name before its stage
        if not name or not (staged or re.search(r"cup|trophy|championship|league|tournament|wtc|series|games|qualifier", name)):
            return [], (f"say which tournament in “{raw}”" if TOURNEY_RE.search(text) else
                        f"couldn't find a team or a tournament in “{raw}”: check the spelling of the opponent")
        if "wtc" in name.split() or "test championship" in name:
            name = "world test championship final"
        title = " ".join(w.upper() if re.fullmatch(r"t20i?|odi|wtc|ipl", w) else w.capitalize() for w in name.split())
        comp = KNOWN.get(name) or KNOWN.get(f"the {name}")
        if comp:
            title = comp[0]
    known_t = next((t for t in TOURNAMENTS if t.lower() == title.lower()), title)
    tf = typed or TOURNAMENT_FORMAT.get(known_t) or (named_comp[1] if named_comp and named_comp[1] else "") or (
        "T20I" if "T20" in title else "Test" if "Test" in title or "WTC" in title
        else "ODI" if "Cup" in title or "Trophy" in title else "")
    if tf == "T20" and team in NATIONS:
        tf = "T20I"
    icc = known_t in TOURNAMENT_FORMAT or "World Cup" in title or bool(named_comp and named_comp[2] == "International")
    if not typed and team not in NATIONS and not icc:
        # worked out from the name for a franchise or county: its own formats (a county's "One-Day Cup" is List A)
        tf = {"T20I": "T20", "ODI": "List A", "Test": "First-class"}.get(tf, tf)
    if not tf:
        return [], f"say the format for “{raw}” (e.g. add ODI or T20I)"
    return make_tournament(team, known_t, tf, month, games or (n or 0)), ""


def parse_lines(text: str, team: str, known: list[str]) -> tuple[list[dict], list[str]]:
    rows, errors = [], []
    for line in text.splitlines():
        r, e = parse_line(line, team, known)
        rows += r
        if e:
            errors.append(e)
    return rows, errors


def schedule_items(fixtures: list[dict], team: str) -> list[dict]:
    """What you added for a team, one entry per series or tournament (earliest first): its name, kind, opponent,
    format, number of matches, home or away, month, the first match's date if given, and its rows."""
    items: dict[str, dict] = {}
    for r in fixtures:
        if r.get("team") != team:
            continue
        it = items.setdefault(r["series"], dict(series=r["series"], kind="series" if r.get("opponent") else "tournament",
                                                rows=[]))
        it["rows"].append(r)
    out = []
    for it in items.values():
        rows = sorted(it["rows"], key=lambda x: int(x.get("no") or 0))
        first = rows[0]
        it.update(rows=rows, opponent=first.get("opponent", ""), format=first.get("format", ""),
                  venue=first.get("venue", ""), month=next((x["month"] for x in rows if x.get("month")), ""),
                  date=next((x["date"] for x in rows if x.get("date")), ""), n=len(rows),
                  dates=[x.get("date") or "" for x in rows], games=int(first.get("games") or 0))
        out.append(it)
    return sorted(out, key=lambda it: (it["date"] or (it["month"] + "-01" if it["month"] else "9999"), it["series"]))


def replace_item(fixtures: list[dict], team: str, series: str, new_rows: list[dict]) -> list[dict]:
    """The schedule with one series (or tournament) swapped for new rows, where it was in the list."""
    out, done = [], False
    for r in fixtures:
        if r.get("team") == team and r.get("series") == series:
            if not done:
                out.extend(new_rows)
                done = True
            continue
        out.append(r)
    return out if done else out + new_rows


def delete_item(fixtures: list[dict], team: str, series: str | None = None) -> tuple[list[dict], list[dict]]:
    """(the schedule without that series, or without all of the team's schedule when `series` is None; what was
    taken out, so it can be put back)."""
    gone = [r for r in fixtures if r.get("team") == team and (series is None or r.get("series") == series)]
    keep = [r for r in fixtures if not (r.get("team") == team and (series is None or r.get("series") == series))]
    return keep, gone


def merge(existing: list[dict], new: list[dict]) -> tuple[list[dict], int]:
    """Add new rows, skipping any series already in the schedule (same team, label and match number)."""
    have = {(r["team"], r["series"], int(r["no"])) for r in existing}
    added = [r for r in new if (r["team"], r["series"], int(r["no"])) not in have]
    return existing + added, len(added)


# --------------------------------------------------------------------------- #
# 141 · ticking fixtures off as their scorecards arrive
# --------------------------------------------------------------------------- #

BILATERAL = {"Test", "ODI", "T20I"}


def _month_start(month: str):
    d = a_day(f"{month}-01") if month else None       # (a month no calendar has, kept by an older version: no month)
    return pd.NaT if d is None else d


def _outcome(r, team: str) -> str:
    """How a match went for a side, as every record on the site has it: a tie is a tie, whoever won the super over. (Until 25 December the season's calendar, its tallies and the year's poster had
    a super over's winner down as having won the match, and the same side's record on Teams and My team had it tied.)"""
    if r.winner:
        return "W" if r.winner == team else "L"
    return {"draw": "D", "tie": "T"}.get(r.result_type, "NR")


def _counted(r, team: str) -> str:
    """What a match counts as in a series' score, or towards a number of wins: a super over's winner has won it (stats.series_winner)."""
    win = r.winner or (r.tiebreak_winner if r.result_type == "tie" else "")
    return ("W" if win == team else "L") if win else _outcome(r, team)


def _score(career, mid: str, team: str) -> str:
    return _scores(career).get((mid, team)) or "–"


def _scores(career) -> dict:
    """{(match, side): its totals there as they're said, "326/8" or "210 & 145/3d"}, every match's in one go."""
    from .keep import on_career

    def make():
        i = begun_in(career).sort_values("innings_no", kind="stable")
        out: dict = {}
        for mid, team, runs, wkts, all_out, declared in zip(*(i[c].tolist() for c in ("match_id", "team", "runs", "wickets", "all_out", "declared"))):
            out.setdefault((mid, team), []).append(f"{runs:,}" if all_out else f"{runs:,}/{wkts}{'d' if declared else ''}")
        return {k: " & ".join(x) for k, x in out.items()}
    return on_career(career, ("scores_said",), make) if hasattr(career, "matches") else make()


KO_NEXT = {"Quarter-final": "Semi-final", "Semi-final": "Final", "Qualifier 1": "Final", "Qualifier 2": "Final"}
AUTO = " · auto-added"


def _through(r) -> str:
    """Who went through: the winner, or the side a drawn or tied knockout was settled for."""
    return r.winner or r.tiebreak_winner or ""


def knockout_next(career, mine: pd.DataFrame, team: str) -> tuple[str, str] | None:
    """After the team's latest match in a tournament (`mine`: their matches in it):
    (the knockout game they play next, who against if that's decided yet), or None
    when there's none to come (knocked out, the final played, or still in the group).
    The opponent comes from the other knockout games already in the files: the
    other semi-final's winner, the Eliminator's winner for Qualifier 2, and so on."""
    if mine.empty:
        return None
    last = mine.sort_values(["date", "match_id"]).iloc[-1]
    if not last.knockout or last.stage == "Final":
        return None
    m = career.matches
    ev = m[(m.event == last.event) & (m.season == last.season) & m.knockout]
    won = _through(last) == team
    if won:
        nxt = KO_NEXT.get(last.stage)
        if last.stage == "Eliminator":  # IPL: on to Qualifier 2; The Hundred: straight to the final
            sec = m[(m.section == last.section) & m.stage.isin(["Qualifier 1", "Qualifier 2"])]
            nxt = "Qualifier 2" if len(sec) else "Final"
        if not nxt:
            return None
    elif last.stage == "Qualifier 1":
        nxt = "Qualifier 2"  # the loser of Qualifier 1 gets a second go
    else:
        return None  # knocked out (or a knockout with no result we can't settle)

    def winner_of(stage):  # the other side through from that stage (the team itself is never its own opponent)
        w = {_through(r) for r in ev[ev.stage == stage].itertuples()} - {"", team}
        return w.pop() if len(w) == 1 else ""

    def loser_of(stage):
        g = ev[ev.stage == stage]
        lo = {(r.away if _through(r) == r.home else r.home) for r in g.itertuples() if _through(r)} - {team}
        return lo.pop() if len(lo) == 1 else ""

    opp = ""
    if nxt == "Final" and last.stage == "Semi-final":
        opp = winner_of("Semi-final")
    elif nxt == "Final" and last.stage == "Qualifier 1":
        opp = winner_of("Qualifier 2")
    elif nxt == "Final" and last.stage == "Qualifier 2":
        opp = winner_of("Qualifier 1")
    elif nxt == "Qualifier 2" and last.stage == "Qualifier 1":
        opp = winner_of("Eliminator")
    elif nxt == "Qualifier 2" and last.stage == "Eliminator":
        opp = loser_of("Qualifier 1")
    return nxt, opp


def _auto_since(career, fx: pd.DataFrame, team: str, anchor_of):
    """From when a team's unscheduled matches are added to its schedule: the start of
    the year of its latest match (or of the season that match is in, if that began
    earlier), or the start of its schedule if that's earlier still."""
    mine = fx[fx.team == team]
    anchors = [a - pd.Timedelta(days=15) for a in (anchor_of(r) for _, r in mine.iterrows()) if pd.notna(a)]
    m = career.matches
    g = m[(m.home == team) | (m.away == team)]
    if g.empty:
        return min(anchors) if anchors else None
    last = g.sort_values("date", kind="stable").iloc[-1]
    season_start = g[(g.section == last.section) & (g.season == last.season)].date.min()
    return min([pd.Timestamp(year=last.date.year, month=1, day=1), season_start] + anchors)


def _event_ok(title: str, words: list[str], event: str) -> bool:
    """Is this competition-as-run (an event) the tournament in the schedule called `title`?"""
    if title in _KNOWN_NAMES:  # exactly that competition (or a division of it: "County Championship · Division 1")
        return event == title or event.startswith(title + " ·")
    ev = event.lower()
    if not all(w in ev for w in words):
        return False
    # "World Cup" isn't the U19 World Cup or a qualifier: a word that makes another event must be in the name too
    extra = re.findall(rf"\b(qualifier|{_MODIFIERS})\b", ev)
    return all(x in title.lower() for x in extra)


DEFAULT_GAP = {"Test": 8, "First-class": 7}  # days from one match of a series to the next; 2 for the shorter formats


def series_gaps(career) -> dict:
    """Days from one match of a series to the next, by format: the career's own (its series' average gap, once it
    has a few), else 8 for a Test, 7 for a first-class game and 2 for the rest."""
    gaps = dict(DEFAULT_GAP)
    m = career.matches
    s = m[m.series_id != ""].sort_values(["series_id", "date"])
    if len(s):
        d = s.assign(gap=s.groupby("series_id").date.diff().dt.days).dropna(subset=["gap"])
        for fmt, g in d.groupby("format"):
            if len(g) >= 3:
                gaps[fmt] = max(1, int(round(float(g.gap.mean()))))
    return gaps


def _text(v) -> str:
    return v if isinstance(v, str) else ""


def place(t: pd.DataFrame, m: pd.DataFrame, gaps: dict) -> pd.DataFrame:
    """When each fixture is, or should be (`anchor`), and whether that's worked out from a date near it
    (`estimated`); fixtures long gone without a scorecard marked, and each team's next one.

    - played: its scorecard's date. To come: the date you gave it.
    - the rest of a series: from the match before it (or after it) with a date, the format's usual gap apart
      (between two dates: spread evenly); with no date in the series at all, its month.
    - the game is played in date order, so what's left of a series under way comes before a series still to
      start (squeezed in before one you gave a date), and a series known only by its month waits until after
      the team's last game and whatever is under way."""
    day = pd.Timedelta(days=1)
    far = pd.Timestamp("2200-01-01")

    def gap_of(fmt) -> pd.Timedelta:
        return pd.Timedelta(days=gaps.get(fmt, 2))

    t = t.copy()
    t["date"] = [_text(d) for d in t["date"]]
    t["month"] = [_text(d) for d in t["month"]]
    t["anchor"] = pd.Series(pd.NaT, index=t.index, dtype="datetime64[ns]")
    t["estimated"] = False
    own_of = t["_anchor"] if "_anchor" in t.columns else pd.Series(pd.NaT, index=t.index)
    for _, g in t.groupby(["team", "series"], sort=False):
        g = g.sort_values("no", kind="stable")
        played = g[g.status == "played"]
        if not (g.kind == "match").all():  # a tournament: its games by date, what's left the day after the last
            last = pd.to_datetime(played.played_date).max() if len(played) else pd.NaT
            for i, r in g.iterrows():
                if r["status"] == "played":
                    t.at[i, "anchor"] = r["played_date"]
                elif pd.notna(last):
                    t.at[i, "anchor"] = last + day
                else:
                    starts = _month_start(r["month"])
                    t.at[i, "anchor"] = (far if pd.isna(starts) else starts) + day * int(r["no"] or 0)
            continue
        gp = gap_of(g.format.iloc[0])
        dated = {int(r["no"]): pd.Timestamp(r["played_date"]) for _, r in played.iterrows()}
        last_played = max(dated.values()) if dated else None
        for _, r in g[g.status != "played"].iterrows():
            if r["date"]:
                d = pd.Timestamp(r["date"])
                if last_played is None or d > last_played:  # a date before a match already played can't be right
                    dated[int(r["no"])] = d
        nos = sorted(dated)
        for i, r in g.iterrows():
            no = int(r["no"] or 0)
            if r["status"] == "played":
                t.at[i, "anchor"] = r["played_date"]
            elif pd.notna(own_of[i]):  # a match of a series under way whose scorecard is missing
                t.at[i, "anchor"] = own_of[i]
            elif no in dated:
                t.at[i, "anchor"] = dated[no]
            else:
                before, after = [j for j in nos if j < no], [j for j in nos if j > no]
                if before and after:
                    j1, j2 = max(before), min(after)
                    t.at[i, "anchor"] = dated[j1] + (dated[j2] - dated[j1]) * ((no - j1) / (j2 - j1))
                elif before:
                    t.at[i, "anchor"] = dated[max(before)] + gp * (no - max(before))
                elif after:
                    t.at[i, "anchor"] = dated[min(after)] - gp * (min(after) - no)
                else:
                    t.at[i, "anchor"] = (_month_start(r["month"]) if r["month"] else far) + gp * max(no - 1, 0)
                    continue
                t.at[i, "estimated"] = True
    t = t.drop(columns=["_anchor"], errors="ignore")
    # a fixture whose time has long gone with no scorecard (wrong month or opponent, or a file the game didn't save)
    last_of = {}
    for team, g in t.groupby("team"):
        last_of[team] = last = m[(m.home == team) | (m.away == team)].date.max()
        if pd.notna(last):
            stale = g[(g.status == "to come") & (g.anchor < last - pd.Timedelta(days=30))]
            t.loc[stale.index, "status"] = "no scorecard"
    # each team's fixtures still to come, in the order the game will play them
    for team, g in t.groupby("team", sort=False):
        todo = g[g.status == "to come"]
        if todo.empty:
            continue
        started = set(g[g.status == "played"].series)
        blocks = list(todo.groupby("series", sort=False))
        under = [(s, b) for s, b in blocks if s in started]
        fresh = [(s, b) for s, b in blocks if s not in started]
        hard = [t.loc[b.index, "anchor"].min() for _, b in fresh if (b.date != "").any()]
        for s, b in under:  # what's left of a series under way: before the next series you gave a date
            if not (b.kind == "match").all():
                continue
            lp = pd.to_datetime(g[(g.series == s) & (g.status == "played")].played_date).max()
            soft = b[b.date == ""].sort_values("no", kind="stable")
            later = [h for h in hard if pd.notna(h) and h > lp]
            if soft.empty or not later or t.loc[soft.index, "anchor"].max() < min(later):
                continue
            step = (min(later) - lp) / (len(soft) + 1)
            for k, i in enumerate(soft.index, start=1):
                t.at[i, "anchor"] = lp + step * k
                t.at[i, "estimated"] = True
        # a series still to start that's known only by its month: after the team's last game and what's under way
        ends = [last_of.get(team)] + [t.loc[b.index, "anchor"].max() for _, b in under]
        prev_end = max((e for e in ends if pd.notna(e)), default=pd.NaT)
        for k in sorted(range(len(fresh)), key=lambda k: (t.loc[fresh[k][1].index, "anchor"].min(), k)):
            b = fresh[k][1]
            first, gp = t.loc[b.index, "anchor"].min(), gap_of(b.format.iloc[0])
            if not (b.date != "").any() and pd.notna(prev_end) and first < prev_end + gp:
                t.loc[b.index, "anchor"] = t.loc[b.index, "anchor"] + (prev_end + gp - first)
            end = t.loc[b.index, "anchor"].max()
            prev_end = end if pd.isna(prev_end) else max(prev_end, end)
    t = t.sort_values(["team", "anchor", "no"], kind="stable").reset_index(drop=True)
    for team, g in t.groupby("team"):
        todo = g[g.status == "to come"]
        if len(todo):
            t.loc[todo.index[0], "status"] = "next"
    return t


def track(career, fixtures: list[dict], auto=()) -> pd.DataFrame:
    """One row per fixture (tournaments: one row per match played so far, plus one
    for the games still to come), with: status (played / next / to come), the
    match it was matched to, the result from the team's side and the scores.

    Nothing the team plays is left out: a scheduled series that turns out longer in
    the game gets its extra matches, a tournament gets its next knockout game
    (semi-final, final …) once the team is through to it, and for the teams in
    `auto` every match they've played this year (or since their schedule starts, if
    earlier) that isn't in it is added (series by series, tournament by tournament),
    marked auto-added."""
    cols = COLUMNS + ["kind", "status", "match_id", "played_date", "outcome", "counts", "result", "score", "anchor", "stage",
                      "auto"]
    auto = [t for t in dict.fromkeys(auto or ()) if t]
    if not fixtures and not auto:
        return pd.DataFrame(columns=cols)
    m = career.matches.copy()
    fx = pd.DataFrame(fixtures or [], columns=COLUMNS)
    fx["no"] = pd.to_numeric(fx["no"], errors="coerce").fillna(0).astype(int)
    fx["games"] = pd.to_numeric(fx["games"], errors="coerce").fillna(0).astype(int)
    # the columns with gaps as text first (an empty column comes in as numbers, which pandas won't fill with text)
    gaps = [c for c in fx.columns if fx[c].dtype != object and fx[c].isna().any()]
    fx = fx.astype({c: object for c in gaps}).fillna("")
    claimed: set[str] = set()
    hit: dict[str, str] = {}
    extra: dict[tuple, tuple[list, int]] = {}  # (team, series) -> (matches beyond the fixtures, the series' length)
    short: dict[tuple, int] = {}               # (team, series) -> how many matches the game's series has, fewer than were typed
    out_rows = []

    def anchor_of(r):
        if r["date"]:
            return pd.Timestamp(r["date"])
        return _month_start(r["month"])

    # bilateral series and one-off matches, earliest first (undated last)
    groups = []
    for key, g in fx[fx.opponent != ""].groupby(["team", "series", "opponent", "format"], sort=False):
        g = g.sort_values("no", kind="stable")
        a = anchor_of(g.iloc[0])
        groups.append((a if pd.notna(a) else pd.Timestamp.max, key, g))
    for _, (team, _series, opp, fmt), g in sorted(groups, key=lambda x: x[0]):
        a = anchor_of(g.iloc[0])
        cand = m[(((m.home == team) & (m.away == opp)) | ((m.home == opp) & (m.away == team))) & (m.format == fmt)
                 & ~m.match_id.isin(claimed)].sort_values(["date", "match_id"])
        if cand.empty:
            continue
        window = 4 if g.iloc[0]["date"] else 45
        picked = []
        series_c = cand[cand.series_id != ""]
        if fmt in BILATERAL and len(series_c):
            starts = series_c.groupby("series_id").date.min().sort_values(kind="stable")
            if pd.notna(a):
                near = (starts - a).abs()
                near = near[near <= pd.Timedelta(days=window + (31 if not g.iloc[0]["date"] else 0))]
                sid = near.idxmin() if len(near) else None
            else:
                sid = starts.index[0]
            if sid is not None:
                in_series = series_c[series_c.series_id == sid].sort_values(["series_match_no", "date"])
                picked = list(in_series.match_id)
                length = int(pd.to_numeric(in_series.series_length, errors="coerce").max() or 0) \
                    if in_series.series_length.notna().any() else 0
                if len(picked) > len(g) or length > len(g):  # the game's series is longer than the one scheduled
                    extra[(team, _series)] = (picked[len(g):], length)
                    claimed.update(picked[len(g):])
                elif 0 < length < len(g):       # and shorter: "5 ODIs" typed, "3rd ODI of 3" on the cards. (Till 31 December the two never played stayed "to come", and a series won 3–0 was "under way")
                    short[(team, _series)] = max(length, len(picked))
        if not picked:  # no series id (a league, or a one-off): each fixture takes the next match in its window
            lo = a - pd.Timedelta(days=window) if pd.notna(a) else pd.Timestamp.min
            hi = a + pd.Timedelta(days=window + (31 if not g.iloc[0]["date"] else 0) + 7 * len(g)) if pd.notna(a) \
                else pd.Timestamp.max
            here = cand[(cand.date >= lo) & (cand.date <= hi)]
            venue = g.iloc[0]["venue"]
            if venue in ("home", "away") and pd.notna(a):
                # a league's sides meet at each other's ground: April's home game never stands for May's away one still to come (23 December);
                # with none at that venue, one played in the month itself is the same match with its venue typed the wrong way round
                same = here.neutral.astype(bool) | ((here.home == team) == (venue == "home"))
                here = here[same] if same.any() else here[here.date >= a]
            picked = list(here.match_id)
        for (_, r), mid in zip(g.iterrows(), picked):
            hit[r["id"]] = mid
            claimed.add(mid)
    info = m.set_index("match_id")

    def played(row: dict, mid: str, team: str, opp: str) -> dict:
        mr = info.loc[mid]
        row.update(match_id=mid, status="played", played_date=mr.date, outcome=_outcome(mr, team), counts=_counted(mr, team), result=mr.result,
                   score=f"{team} {_score(career, mid, team)} · {opp} {_score(career, mid, opp)}",
                   stage=mr.stage if mr.knockout else "")
        return row

    def to_come(row: dict) -> dict:
        row.update(match_id="", status="to come", played_date=pd.NaT, outcome="", counts="", result="", score="")
        row.setdefault("stage", "")
        return row

    for (team, series), g in fx[fx.opponent != ""].groupby(["team", "series"], sort=False):
        if (team, series) in short:
            g = g.sort_values("no", kind="stable").iloc[:short[(team, series)]]
        for _, r in g.iterrows():
            mid = hit.get(r["id"], "")
            row = {k: r[k] for k in COLUMNS}
            row.update(kind="match", auto=False)
            out_rows.append(played(row, mid, team, r["opponent"]) if mid else to_come(row))
        if (team, series) in extra:
            more, length = extra[(team, series)]
            latest = g.sort_values("no", kind="stable").iloc[-1]
            base = {k: latest[k] for k in COLUMNS}
            last_no = int(g.no.max() or len(g))
            for k in range(1, max(len(more), length - len(g)) + 1):
                row = dict(base, id=f"{base['id']}+{k}", no=last_no + k, date="", kind="match", auto=True)
                out_rows.append(played(row, more[k - 1], team, base["opponent"]) if k <= len(more) else to_come(row))
    # tournaments: every match the team plays in it (not a bilateral series), in the month's window
    def tournament_rows(r: dict, cand: pd.DataFrame, is_auto: bool) -> None:
        team = r["team"]
        cand = cand.sort_values(["date", "match_id"])
        for i, mid in enumerate(cand.match_id, start=1):
            claimed.add(mid)
            mr = info.loc[mid]
            opp = mr.away if mr.home == team else mr.home
            row = dict(r, id=f"{r['id']}:{i}", opponent=opp, no=i, kind="tournament", auto=is_auto)
            out_rows.append(played(row, mid, team, opp))
        ko = knockout_next(career, cand, team)
        row = dict(r, kind="tournament", no=len(cand) + 1, opponent="", auto=is_auto)
        if ko:  # through to the next knockout game: it's on the schedule, against whoever is known
            row.update(id=f"{r['id']}:{len(cand) + 1}", opponent=ko[1], stage=ko[0], date="",
                       month=f"{cand.date.max():%Y-%m}")
            out_rows.append(to_come(row))
            return
        if cand.knockout.any():  # out, or the final played: nothing more to come
            return
        n_group = len(cand)
        left = max(int(r["games"]) - n_group, 0) if r["games"] else (0 if n_group else 1)
        if left:
            row["games_left"] = left
            out_rows.append(to_come(row))

    played_by_team: dict[str, pd.DataFrame] = {}
    taken_eds: set[tuple] = set()  # (team, event, season) a tournament row already has
    for _, r in fx[fx.opponent == ""].iterrows():
        a = anchor_of(r)
        team = r["team"]
        every = m[((m.home == team) | (m.away == team)) & (m.format == r["format"]) & ~m.competition.isin(BILATERAL)]
        title = r["series"].split("·")[0].strip()
        words = [w for w in re.findall(r"[a-z0-9]+", title.lower()) if w not in ("the", "final", "odi")]
        # a tournament is found by its name: a competition the site knows by exactly that competition ("ODI World
        # Cup" is never its qualifier); another by all the words of its name. A name matching no competition here
        # claims nothing (its row shows "no scorecard" once its month has passed, so a wrong name is noticed).
        hit = np.array([_event_ok(title, words, ev) for ev in every.event], dtype=bool)  # (a list could pick columns)
        named_all = every[hit] if words else every.iloc[0:0]
        named = named_all[~named_all.match_id.isin(claimed)]
        cand = named.iloc[0:0]
        if pd.notna(a):
            # the month says which edition: the one with games around it; then all of that edition's games
            # (the IPL typed as "Mar 2026" keeps its May playoffs)
            near = named_all[(named_all.date >= a - pd.Timedelta(days=15)) & (named_all.date <= a + pd.Timedelta(days=75))]
            eds = set(zip(near.event, near.season))
            if eds and all((team, e, s_) in taken_eds for e, s_ in eds):
                continue  # the same tournament as a row above (e.g. typed twice with different months)
            cand = named[np.array([(e, s_) in eds for e, s_ in zip(named.event, named.season)], dtype=bool)]
        elif words and len(named):
            # no month: only an edition the team is in the middle of: one of its games among the team's last 8
            # played and within 60 days of the last one (a county's Blast runs alongside its Championship games),
            # and not over for them (knocked out, or the final played). Otherwise it's the next edition that's
            # meant, so it waits as to come.
            if team not in played_by_team:
                from .records import by_played
                played_by_team[team] = by_played(career, m[(m.home == team) | (m.away == team)])
            recent = set(played_by_team[team].match_id.tail(8))
            last_day = played_by_team[team].date.tail(8).max() if len(played_by_team[team]) else pd.NaT
            last_ed = named.sort_values(["date", "match_id"]).iloc[-1]
            ed = named[(named.event == last_ed.event) & (named.season == last_ed.season)]
            mine_ed = m[(m.event == last_ed.event) & (m.season == last_ed.season) & ((m.home == team) | (m.away == team))]
            # over for them: its final has been played (whoever was in it: a side out before the knockouts is done
            # too; found on the owner's save, India and the 2040 T20 World Cup), or they're out of the knockouts
            ed_all = m[(m.event == last_ed.event) & (m.season == last_ed.season)]
            over = bool((ed_all.stage == "Final").any()) or (
                mine_ed.knockout.any() and knockout_next(career, mine_ed, team) is None)
            recent_enough = pd.notna(last_day) and ed.date.max() >= last_day - pd.Timedelta(days=60)
            cand = ed if set(ed.match_id) & recent and recent_enough and not over else named.iloc[0:0]
            if not cand.empty and (team, last_ed.event, last_ed.season) in taken_eds:
                continue  # the same tournament as a row above
        taken_eds.update((team, e, s_) for e, s_ in zip(cand.event, cand.season))
        tournament_rows({k: r[k] for k in COLUMNS}, cand, False)
    # whatever the team played from the start of its schedule that isn't in it: added, series by series
    ended = m.groupby("series_id").date.max().to_dict() if auto else {}      # {a series: the day of its last match}
    for team in auto:
        since = _auto_since(career, fx, team, anchor_of)
        if since is None:
            continue
        rest = m[((m.home == team) | (m.away == team)) & ~m.match_id.isin(claimed)]
        bilateral = rest[rest.competition.isin(BILATERAL)]
        for sid in bilateral.series_id.where(bilateral.series_id != "", bilateral.match_id).unique():
            if (ended[sid] if sid in ended else info.date[sid]) < since:
                continue
            # the whole series, so a match already in the schedule elsewhere isn't taken for a missing one
            g = (m[m.series_id == sid] if sid in ended else m[m.match_id == sid]).sort_values(["date", "match_id"])
            first = g.iloc[0]
            opp = first.away if first.home == team else first.home
            venue = "neutral" if first.neutral else ("home" if first.home == team else "away")
            nos = pd.to_numeric(g.series_match_no, errors="coerce")
            numbered = bool(nos.notna().all() and nos.is_unique)
            length = int(max(pd.to_numeric(g.series_length, errors="coerce").max() if g.series_length.notna().any()
                             else 0, nos.max() if numbered else 0, len(g)))
            month = f"{first.date:%Y-%m}"
            label = series_label(opp, first.format, length, venue, month) + AUTO
            base = dict(id=f"auto:{team}:{sid}", team=team, series=label, opponent=opp, format=first.format, no=0,
                        venue=venue, date="", month=month, games=0)
            by_no = {int(n): mid for n, mid in zip(nos, g.match_id)} if numbered else \
                {k: mid for k, mid in enumerate(g.match_id, start=1)}
            top = max(by_no)
            when = {k: info.loc[mid].date for k, mid in by_no.items()}
            for k in range(1, length + 1):
                row = dict(base, id=f"{base['id']}:{k}", no=k, kind="match", auto=True)
                mid = by_no.get(k)
                if mid in claimed:
                    continue  # it's in the schedule already, as another fixture
                if mid:
                    out_rows.append(played(row, mid, team, opp))
                    claimed.add(mid)
                else:
                    row = to_come(row)
                    if k < top:  # a later match of the series is in: this one was played, its file isn't
                        row["status"] = "no scorecard"
                        prev = [j for j in when if j < k]
                        row["_anchor"] = (when[max(prev)] + pd.Timedelta(days=k - max(prev)) if prev else
                                          when[min(when)] - pd.Timedelta(days=min(when) - k))
                    out_rows.append(row)
        others = rest[~rest.competition.isin(BILATERAL)]
        for (event, season), g in others.groupby(["event", "season"], sort=False):
            if g.date.max() < since:
                continue
            first = g.sort_values("date", kind="stable").iloc[0]
            r = dict(id=f"auto:{team}:{event}:{season}", team=team, series=f"{event} {season}{AUTO}", opponent="",
                     format=first.format, no=0, venue="neutral" if first.neutral else "", date="",
                     month=f"{first.date:%Y-%m}", games=0)
            tournament_rows(r, g, True)
    if not out_rows:
        return pd.DataFrame(columns=cols)
    t = pd.DataFrame(out_rows)
    for c in cols:
        if c not in t:
            t[c] = np.nan
    t = place(t, m, series_gaps(career))
    # home and away come from the scorecards (the side named first is at home): a series put at the other venue
    # in the schedule takes the venue its played matches show, for the matches still to come too
    t["venue_fixed"], t["venue_planned"] = False, ""
    is_series = (t.kind == "match") & t.venue.isin(["home", "away"])
    for (team, series), g in t[is_series].groupby(["team", "series"]):
        done = g[(g.status == "played") & g.match_id.isin(info.index)]
        if done.empty:
            continue
        mr = info.loc[done.match_id.iloc[0]]
        if mr.neutral:
            continue
        real = "home" if mr.home == team else "away"
        if (g.venue != real).any():
            t.loc[g.index, "venue_planned"] = g.venue
            t.loc[g.index, "venue"] = real
            t.loc[g.index, "venue_fixed"] = True
    return t[cols + [c for c in t.columns if c not in cols]]


def tracked(career, fixtures: list[dict], auto=()) -> pd.DataFrame:
    """`track`, kept for this career, schedule and teams (My team asks for the same one several times over): a copy
    each time, so a caller changing it never changes the kept one."""
    import json
    from .keep import on_career
    if not hasattr(career, "matches"):
        return track(career, fixtures, auto=auto)
    key = ("track", json.dumps(fixtures, sort_keys=True, default=str), tuple(auto))
    return on_career(career, key, lambda: track(career, fixtures, auto=auto)).copy()


def upcoming(career, fixtures: list[dict], teams) -> pd.DataFrame:
    """Every match still to come for these teams with a known opponent, soonest first: what's in the schedule, and
    the rest of a series under way (its later matches)."""
    teams = [t for t in dict.fromkeys(teams or ()) if t]
    if not teams:
        return pd.DataFrame(columns=COLUMNS + ["status", "anchor"])
    t = tracked(career, fixtures, tuple(teams))
    if t.empty:
        return t
    t = t[t.team.isin(teams) & t.status.isin(["next", "to come"]) & (t.opponent.astype(object).fillna("") != "")]
    return t.sort_values(["anchor", "no"]).reset_index(drop=True)


def summary(tracked: pd.DataFrame, team: str) -> dict:
    g = tracked[tracked.team == team]
    nx = g[g.status == "next"]
    return dict(played=int((g.status == "played").sum()), total=len(g),
                to_come=int(g.status.isin(["to come", "next"]).sum()), missing=int((g.status == "no scorecard").sum()),
                next=nx.iloc[0] if len(nx) else None,
                record={o: int((g.outcome == o).sum()) for o in ("W", "L", "D", "T", "NR")})


def series_groups(tracked: pd.DataFrame, team: str) -> list[dict]:
    """One entry per series in the schedule: its rows, score, and whether it's
    to come, under way or done."""
    out = []
    g = tracked[(tracked.team == team) & (tracked.kind == "match")]
    for (series, opp, fmt), x in g.groupby(["series", "opponent", "format"], sort=False):
        x = x.sort_values("no", kind="stable")
        w, lo = int((x.counts == "W").sum()), int((x.counts == "L").sum())
        d, t, nr = (int((x.counts == k).sum()) for k in ("D", "T", "NR"))
        played = int((x.status == "played").sum())
        left = int(x.status.isin(["to come", "next"]).sum())  # overdue ones with no scorecard aren't still to play
        state = ("under way" if played else "to come") if left else ("done" if played else "missed")
        out.append(dict(series=series, opponent=opp, format=fmt, rows=x, won=w, lost=lo, drawn=d, tied=t, no_result=nr, played=played,
                        total=len(x), left=left, state=state, start=x.anchor.min(), venue=x.venue.iloc[0]))
    return sorted(out, key=lambda s: s["start"])


# --------------------------------------------------------------------------- #
# 154 · home and away from your schedule
# --------------------------------------------------------------------------- #


def with_venues(career, tracked: pd.DataFrame):
    """A copy of the career where the series your schedule marks neutral are played at a neutral ground (a
    scorecard can't say that).  Home and away themselves always come from the scorecards: the side named first is
    at home, so a schedule saying otherwise (a series added with the wrong Where) never swaps them; see
    venue_mismatches.  Returns the same career when nothing changes."""
    if tracked is None or tracked.empty:
        return career
    # series only: a tournament row's venue (older schedules saved "neutral") never overrides its scorecards
    played = tracked[(tracked.match_id != "") & tracked.match_id.notna() & (tracked.venue == "neutral")
                     & (tracked.kind == "match")]
    if played.empty:
        return career
    m = career.matches.copy()
    pos = {mid: i for i, mid in zip(m.index, m.match_id)}
    changed = False
    for r in played.itertuples():
        i = pos.get(r.match_id)
        if i is not None and not m.at[i, "neutral"]:
            m.at[i, "neutral"] = True
            changed = True
    if not changed:
        return career
    inn = career.innings.copy()
    hm = m.set_index("match_id")
    inn["home"] = [(t == hm.home.get(mid)) and not bool(hm.neutral.get(mid, False)) for mid, t in zip(inn.match_id, inn.team)]
    from .keep import copy_with
    c2 = copy_with(career, matches=m, innings=inn)
    c2._venue_base = career
    return c2


# --------------------------------------------------------------------------- #
# 144 / 145 / 146 / 148 · next match, series preview, live series situation
# --------------------------------------------------------------------------- #


def format_ids(career, team: str, fmt: str):
    """The matches a prediction for this team and format should be based on: the
    international section for Tests / ODIs / T20Is, otherwise the team's section
    in that format (e.g. the IPL): the one it plays in now, its latest season's (a county promoted last year was
    judged by the division it had played in most, where its opponents have no record: 25 December). A tour match
    doesn't count while there's anything else."""
    m = career.matches
    x = m[(m.format == fmt) & ((m.home == team) | (m.away == team))]
    if x.empty:
        x = m[m.format == fmt]
    if x.empty:
        return m.iloc[0:0].match_id
    own = x[x.level != "Tour"] if "level" in x and (x.level != "Tour").any() else x
    now = own[own.season == own.season[own.date.idxmax()]]
    sec = now.section.mode().iloc[0]
    return m[m.section == sec].match_id


def scorelines(p_win: float, p_draw: float, n: int, start: tuple[int, int] = (0, 0)) -> dict:
    """Exact chance of every final series score (wins, defeats) after n more games."""
    p_lose = max(0.0, 1 - p_win - p_draw)
    out: dict[tuple[int, int], float] = {}
    for combo in product("WDL", repeat=max(n, 0)):
        pr = 1.0
        a, b = start
        for c in combo:
            pr *= {"W": p_win, "D": p_draw, "L": p_lose}[c]
            a += c == "W"
            b += c == "L"
        out[(a, b)] = out.get((a, b), 0.0) + pr
    return {k: v * 100 for k, v in sorted(out.items(), key=lambda kv: -kv[1]) if v > 1e-9}


def series_outlook(career, team: str, s: dict) -> dict:
    """Chances for a series in the schedule, from now: win / level / lose, the
    likeliest scores, and what's needed ("win 1 of the last 2")."""
    from . import winprob as WP
    ids = format_ids(career, team, s["format"])
    venue = s["venue"] if s["venue"] in ("home", "away") else "neutral"
    pr = WP.predict(career, ids, team, s["opponent"], venue)
    left = s.get("left", s["total"] - s["played"])
    pw, pd_ = pr["win"] / 100, pr["draw"] / 100
    odds = WP.series_odds(pw, pd_, s["won"], s["lost"], left)
    lines = scorelines(pw, pd_, left, (s["won"], s["lost"]))
    a, b = s["won"], s["lost"]
    if left == 0:
        need = ""
    elif a > b + left:
        need = "the series is already won"
    elif b > a + left:
        need = "the series can't be won now"
    else:
        k = next((k for k in range(left + 1) if a + k > b + (left - k)), None)
        k_draw = next((k for k in range(left + 1) if a + k >= b + (left - k)), None)
        if k is not None:
            need = ("win the last match to take the series" if left == 1 and k == 1 else
                    f"win {k} of the last {left} to take the series" if k < left else
                    f"win all {left} left to take the series" if left > 1 else "")
            if k == 0:
                need = "the series is already won"
        else:
            need = "win the last match to share the series" if left == 1 else f"win all {left} left to share the series"        # (it can't be won any more)
        if a + left > b and a <= b and k_draw is not None and k_draw < (k if k is not None else 99):
            need += f" ({_n_word(k_draw)} {'win' if k_draw == 1 else 'wins'} at least shares it)" if k_draw else ""
    return dict(predict=pr, left=left, odds=odds, scorelines=lines, need=need)


def _n_word(n: int) -> str:
    return {0: "no", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}.get(n, str(n))


def key_battle(career, team: str, opp: str, fmt: str) -> list[str]:
    """Who has got whom out most in this format (between the current squads)."""
    from . import preview as PV
    from .realluck import duel_words
    ids = format_ids(career, team, fmt)
    m = career.matches
    pool = m[m.match_id.isin(set(ids)) & (((m.home == team) & (m.away == opp)) | ((m.home == opp) & (m.away == team)))].match_id
    try:
        mu = PV.matchups(career, ids, team, opp, everywhere=False, now=True)
        if all(mu[k].empty for k in mu):
            mu, pool = PV.matchups(career, ids, team, opp, everywhere=True, now=True), m.match_id
    except Exception as e:  # noqa: BLE001 - no meetings yet
        hidden.note(e, f"the next match: who has got whom out ({team} v {opp}, {fmt})")
        return []
    out = []
    for label, side in (("their_bowlers", opp), ("our_bowlers", team)):
        d = mu.get(label)
        if d is not None and len(d) and d.dismissals.iloc[0] >= 2:
            r = d.iloc[0]
            out.append(f"{r.bowler} ({side}) has got {r.player} out {duel_words(career, tuple(pool), r.player, r.bowler)}")
    return out


def form_and_h2h(career, team: str, opp: str, fmt: str) -> dict:
    from . import teamplay as TP
    ids = format_ids(career, team, fmt)
    from .records import by_played
    g = by_played(career, TP.games(career, ids))
    return dict(form={t: list(g[g.team == t].outcome.tail(5)) for t in (team, opp)},
                h2h=TP.record(g[(g.team == team) & (g.opponent == opp)]))


def players_to_watch(career, team: str, fmt: str, last: int = 10) -> dict:
    """The side's leading run-scorers and wicket-takers in their last `last` matches in this format."""
    m = career.matches
    from .records import by_played
    mine = by_played(career, m[(m.format == fmt) & ((m.home == team) | (m.away == team))].sort_values("date", kind="stable")).tail(last).match_id
    from .stillplaying import theirs
    now = theirs(career, format_ids(career, team, fmt), team)          # (nobody who is with another side since)
    b = career.batting[career.batting.match_id.isin(mine) & (career.batting.team == team) & career.batting.did_bat & career.batting.player.isin(now)]
    w = career.bowling[career.bowling.match_id.isin(mine) & (career.bowling.team == team) & career.bowling.player.isin(now)]
    return dict(bat=b.groupby("player").runs.sum().loc[lambda x: x > 0].sort_values(ascending=False, kind="stable").head(2),
                bowl=w.groupby("player").wickets.sum().loc[lambda x: x > 0].sort_values(ascending=False, kind="stable").head(2), matches=len(mine))


# --------------------------------------------------------------------------- #
# 149 · the World Test Championship race with your remaining Tests
# --------------------------------------------------------------------------- #


def wtc_race(career, tracked: pd.DataFrame, team: str) -> dict | None:
    """The table now, your Tests still to come in this cycle, the most you can reach, how many of them you need to win to finish in the top
    two whichever they are, and the chance of doing it: every way your Tests could go, each by its own chance, with the points the other
    side takes from them counted too (beating a rival drags it down). The others' other Tests aren't in your schedule, so apart from
    those against you their percentages stay as they are now."""
    from . import seasonal as SN
    from . import winprob as WP
    if team not in SN.WTC_TEAMS:
        return None
    w = SN.wtc_matches(career)
    if w.empty:
        return None
    cycle = int(w.cycle.max())
    table = SN.wtc_table(career, cycle)
    todo = tracked[(tracked.team == team) & (tracked.format == "Test") & tracked.status.isin(["to come", "next"])
                   & tracked.opponent.isin(SN.WTC_TEAMS)]
    end = pd.Timestamp(year=cycle + 2, month=6, day=1)
    todo = todo[todo.anchor < end]
    me = table[table.team == team]
    pts, n = (int(me.points.iloc[0]), int(me.played.iloc[0])) if len(me) else (0, 0)
    r_ = len(todo)
    others = table[table.team != team]
    second = others.sort_values("pct", ascending=False, kind="stable")
    bar = float(second.pct.iloc[1]) if len(others) >= 2 else 0.0
    ids = format_ids(career, team, "Test")
    probs = []
    for o, v in zip(todo.opponent, todo.venue):
        p = WP.predict(career, ids, team, o, v if v in ("home", "away") else "neutral")
        probs.append((p["win"] / 100, p["draw"] / 100, p["lose"] / 100))
    total = 12 * (n + r_)
    best = (pts + 12 * r_) / total * 100 if total else np.nan
    need, chance, expected = None, np.nan, np.nan
    if r_ and total and r_ <= 12:
        ways = np.stack(np.meshgrid(*[np.arange(3, dtype=np.int8)] * r_, indexing="ij"), axis=-1).reshape(-1, r_)     # 0 won, 1 drawn, 2 lost, Test by Test
        weight = np.prod(np.array(probs)[np.arange(r_), ways], axis=1)
        mine = (pts + np.array([12, 4, 0])[ways].sum(axis=1)) / total * 100
        theirs = []
        for o in dict.fromkeys(list(others.team) + list(todo.opponent)):
            at = np.flatnonzero((todo.opponent == o).to_numpy())
            was = others[others.team == o]
            p0, n0 = (float(was.points.iloc[0]), int(was.played.iloc[0])) if len(was) else (0.0, 0)
            theirs.append((p0 + np.array([0, 4, 12])[ways[:, at]].sum(axis=1)) / max(12 * (n0 + len(at)), 1) * 100 if len(at) else
                          np.full(len(ways), float(was.pct.fillna(0.0).iloc[0])))
        then = np.sort(np.array(theirs), axis=0)[-2] if len(theirs) >= 2 else np.zeros(len(ways))
        above = mine > then
        chance = float(weight[above].sum()) * 100
        expected = (pts + sum(12 * pw + 4 * pdw for pw, pdw, _ in probs)) / total * 100
        won, drawn = (ways == 0).sum(axis=1), (ways == 1).sum(axis=1)
        need = next((k for k in range(r_ + 1) if above[(won == k) & (drawn == 0)].all()), None)     # (whichever k they are, the rest lost)
    elif total:
        need = next((k for k in range(r_ + 1) if (pts + 12 * k) / total * 100 > bar), None)
        if not r_:
            chance, expected = (100.0 if pts / total * 100 > bar else 0.0), pts / total * 100
    return dict(cycle=cycle, table=table, todo=todo, points=pts, played=n, remaining=r_, best=best, bar=bar,
                bar_team=second.team.iloc[1] if len(others) >= 2 else "", need=need, chance=chance, expected=expected)


# --------------------------------------------------------------------------- #
# 150 · milestone countdown by fixture
# --------------------------------------------------------------------------- #


def milestone_countdown(career, tracked: pd.DataFrame, team: str) -> pd.DataFrame:
    """For your players: the next round number in each format they play, how far away it is, what to expect of them in each match of the side
    still to come (ahead.rates: this season's rate with their own usual in it, and how often they're picked), and the match in your schedule
    they'd reach it in (if it's within the matches left). Runs for those in the side to bat, wickets for those in it to bowl."""
    from . import ahead as AH
    from . import whatfor as WF
    from .players import STEPS
    from .records import by_played
    from .stillplaying import theirs
    cols = ["player", "format", "what", "now", "next", "needed", "per_match", "games_left", "when", "within", "games_needed"]
    up = AH.rows(career, tracked, team)
    m = career.matches
    out = []
    for fmt, fx in up.groupby("format", sort=False):
        mine = by_played(career, m[(m.format == fmt) & ((m.home == team) | (m.away == team))].sort_values("date", kind="stable"))
        if mine.empty:
            continue
        recent = set(mine.tail(5).match_id)  # the current squad: played in the last 5 matches
        b = career.batting[career.batting.match_id.isin(mine.match_id) & (career.batting.team == team)]
        squad = sorted(set(b[b.match_id.isin(recent)].player) & theirs(career, mine.match_id, team))        # (nobody who is with another side since)
        w = career.bowling[career.bowling.match_id.isin(mine.match_id) & (career.bowling.team == team)]
        games_p = b.groupby("player").match_id.nunique()
        secs = list(mine.section.unique())
        for what, d, side in (("runs", b[b.did_bat], "bat"), ("wickets", w, "bowl")):
            tot = d.groupby("player")[what].sum()
            for p in [x for x in squad if x in WF.who(career, secs, side)]:
                now = int(tot.get(p, 0))
                nxt = next((s for s in STEPS[what] if s > now), None)
                if nxt is None or int(games_p.get(p, 0)) < 3 or now < min(STEPS[what]) * 0.4:
                    continue
                each = AH.each_match(career, team, p, fx.section.unique(), what)
                r, k = AH.reach(fx, each, nxt - now)
                if k is None:       # (nothing to be expected of them: out of the side)
                    continue
                when = "" if r is None else r.name + (f" ({r.when:%b %Y})" if pd.notna(r.when) else "")
                out.append(dict(player=p, format=fmt, what=what, now=now, next=nxt, needed=nxt - now,
                                per_match=sum(each[s] for s in fx.section) / len(fx), games_left=len(fx), when=when, within=r is not None, games_needed=k))
    d = pd.DataFrame(out, columns=cols)
    return d.sort_values(["within", "games_needed", "needed", "player"], ascending=[False, True, True, True]).reset_index(drop=True)


# --------------------------------------------------------------------------- #
# 151 · season goals
# --------------------------------------------------------------------------- #

GOAL_KINDS = {"series": "Win a series", "wtc": "Reach the World Test Championship final",
              "player": "A player reaches a number", "wins": "Win a number of matches"}


def goal_progress(career, tracked: pd.DataFrame, goal: dict) -> dict:
    """(done 0-1, text, status) for one goal; every text ends as a sentence does (half of them did till 30 December)."""
    got = _goal_progress(career, tracked, goal)
    return dict(got, text=got["text"].rstrip(".") + "." if got["text"] else "")


def _goal_progress(career, tracked: pd.DataFrame, goal: dict) -> dict:
    kind = goal.get("kind")
    team = goal.get("team", "")
    if kind == "series":
        gs = [s for s in series_groups(tracked, team) if s["series"] == goal.get("series")]
        if not gs:
            return dict(done=0.0, text="That series isn't in the schedule any more.", status="unknown")
        s = gs[0]
        if s["state"] == "done":
            ok = s["won"] > s["lost"]
            return dict(done=1.0 if ok else 0.0, text=f"{s['won']}–{s['lost']}" + (", won it" if ok else ", not won"),
                        status="achieved" if ok else "missed")
        if s["state"] == "to come":
            return dict(done=0.0, text=f"Starts {s['start']:%b %Y}" if s["start"].year < 2100 else "To come",
                        status="to come")
        if s["state"] == "missed":
            return dict(done=0.0, text="Its time has gone with no scorecards: check its month and opponent.",
                        status="unknown")
        o, score = series_outlook(career, team, s), f"{s['won']}–{s['lost']}"
        to_go = f"with {counted(s['left'], 'match', 'matches')} to play"
        if s["won"] > s["lost"] + s["left"]:        # (decided already: until 31 December it stayed "under way" till the last dead match was in)
            return dict(done=1.0, text=f"{score}, won it {to_go}", status="achieved")
        if s["won"] + s["left"] <= s["lost"]:
            return dict(done=0.0, text=f"{score} {to_go}: it can't be won any more", status="missed")
        return dict(done=min(s["won"] / (s["total"] // 2 + 1), 0.95), text=f"{score}, {o['need']} (chance {o['odds']['A']:.0f}%)", status="under way")
    if kind == "wtc":
        race = wtc_race(career, tracked, team)
        if race is None:
            return dict(done=0.0, text="Not a World Test Championship side.", status="unknown")
        t = race["table"].reset_index(drop=True)
        pos = int(t.index[t.team == team][0]) + 1 if team in set(t.team) else None
        ch = race["chance"]
        now = f"{ordinal(pos)} now" if pos else "not in the table yet"
        # its final played (the only knockout Test there is), or the cycle over: decided; till then nobody is through, even with no Tests left
        m, end = career.matches, pd.Timestamp(year=race["cycle"] + 2, month=6, day=1)
        final = m[(m.format == "Test") & m.knockout.astype(bool) & (m.date.dt.year == race["cycle"] + 2)]
        name = f"{race['cycle']}–{str(race['cycle'] + 2)[-2:]}"
        if len(final):
            ok = team in (final.home.iloc[-1], final.away.iloc[-1])
            return dict(done=1.0 if ok else 0.0, status="achieved" if ok else "missed",
                        text=f"Played the {name} final." if ok else f"Not in the {name} final: {final.home.iloc[-1]} v {final.away.iloc[-1]}.")
        if m.date.max() >= end:
            ok = pos is not None and pos <= 2
            return dict(done=1.0 if ok else 0.0, status="achieved" if ok else "missed", text=f"Finished {ordinal(pos)} in the {name} table." if pos else f"Not in the {name} table.")
        if not race["remaining"]:
            return dict(done=0.5 if pos and pos <= 2 else 0.25, status="on course" if pos and pos <= 2 else "at risk",
                        text=f"{now}, with none of your Tests left in your schedule for the {name} cycle (to May {race['cycle'] + 2}); the other sides' can still change it")
        need = (f"; needs {race['need']} win{'s' if race['need'] != 1 else ''} from {the_counted(race['remaining'], 'Test')} left in your schedule"
                if race["need"] is not None else "; can't get there with the Tests left in your schedule")
        if not np.isfinite(ch):
            return dict(done=0.0, text=now + need, status="unknown")
        return dict(done=ch / 100, text=f"{now}; chance of finishing in the top two {ch:.0f}%{need}", status="on course" if ch >= 50 else "at risk")
    if kind == "player":
        return _player_goal(career, tracked, goal)
    if kind == "wins":
        return _wins_goal(career, tracked, goal)
    from . import goals as GL   # the kinds added in stage 4 (team and player goals)
    if kind in GL.KINDS:
        return GL.progress(career, goal, tracked)
    return dict(done=0.0, text="", status="unknown")


def _year_over(career, year) -> bool:
    """A match has been played after this calendar year ended."""
    last = career.matches.date.max()
    return bool(pd.notna(last) and last >= pd.Timestamp(year=int(year) + 1, month=1, day=1))


def _player_goal(career, tracked, goal: dict) -> dict:
    """Runs or wickets in a format, in one year or over a career: how many so far, and with the matches still to come in the schedule (that
    year's, for a year's goal) what they're on course for (ahead.py)."""
    from . import ahead as AH
    p, fmt, what, target, year = goal.get("player"), goal.get("format"), goal.get("what", "runs"), int(goal.get("target") or 0), goal.get("year")
    m = career.matches
    ids = m[(m.format == fmt) & ((m.date.dt.year == int(year)) if year else True)].match_id
    t = career.batting if what == "runs" else career.bowling
    now = int(t[t.match_id.isin(ids) & (t.player == p)][what].sum())
    done = min(now / target, 1.0) if target else 0.0
    text = f"{now:,} of {counted(target, what[:-1])}" + (f" in {year}" if year else "")
    if done >= 1:
        return dict(done=done, text=text, status="achieved")
    if year and _year_over(career, year):
        return dict(done=done, text=text, status="missed")
    team = _side_of(career, p, fmt) or goal.get("team", "")
    up = AH.rows(career, tracked, team) if tracked is not None and len(tracked) else pd.DataFrame(columns=AH.COLS)
    up = up[up.format == fmt]
    if year:
        up = up[(up.year == int(year)) | ((up.year == 0) & (int(year) == int(m.date.max().year)))]
    if up.empty:
        return dict(done=done, text=text, status="under way")
    r, k = AH.reach(up, AH.each_match(career, team, p, up.section.unique(), what), target - now)
    more = AH.expected(career, up, team, p, what)
    if more <= 0:
        return dict(done=done, status="at risk", text=f"{text}; not in {poss(team)} {fmt} side this season, so nothing to count on from {the_counted(len(up), 'match')} left in your schedule")
    left = f"with {the_counted(len(up), fmt + ' match' if fmt not in ('Test', 'ODI', 'T20I') else fmt)} left in your schedule{f' in {year}' if year else ''}"
    if r is not None:
        return dict(done=done, status="on course", text=f"{text}; on course to get there {r.said}{f' ({r.when:%b %Y})' if pd.notna(r.when) else ''}")
    if not year:       # (a career's goal has no end: when it's further off than the schedule, how far)
        return dict(done=done, status="under way", text=f"{text}; about {round(now + more):,} {left}" + (f", and there in about {counted(k, 'match')}" if k else ""))
    return dict(done=done, status="at risk", text=f"{text}; on course for about {round(now + more):,} {left}")


def _side_of(career, player: str, fmt: str) -> str:
    """The side a player last played this format for."""
    m = career.matches
    d = of_player(career, "batting", player, m[m.format == fmt].match_id)
    if d.empty:
        return ""
    day = m.set_index("match_id").date
    return str(d.assign(_d=d.match_id.map(day)).sort_values(["_d", "match_id"], kind="stable").team.iloc[-1])


def _wins_goal(career, tracked, goal: dict) -> dict:
    """A number of wins in a format (in one year, or in all): how many so far, and with the matches still to come in the schedule how many
    the side is on course for: the chance of winning each of them added up (planning.chances), and whether it can still be done."""
    from . import planning as PLN
    team, fmt, target, year = goal.get("team", ""), goal.get("format"), int(goal.get("target") or 0), goal.get("year")
    m = career.matches
    g = m[(m.format == fmt) & ((m.home == team) | (m.away == team))]
    if year:
        g = g[g.date.dt.year == int(year)]
    outs = [_counted(r, team) for r in g.itertuples()]
    won = outs.count("W")
    done = min(won / target, 1.0) if target else 0.0
    text = f"{won} of {counted(target, f'{fmt} win')}" + (f" in {year}" if year else "")
    if done >= 1:
        return dict(done=done, text=text, status="achieved")
    if year and _year_over(career, year):
        return dict(done=done, text=text, status="missed")
    to_come = PLN.coming(career, tracked, team, fmt)
    if year:
        to_come = PLN.in_season(to_come, pd.Timestamp(year=int(year), month=1, day=1), pd.Timestamp(year=int(year) + 1, month=1, day=1),
                                now=int(year) == int(m.date.max().year))
    left = len(to_come)
    if not left:
        return dict(done=done, text=text, status="under way")
    more = float(to_come.win.sum()) / 100
    word = the_counted(left, fmt if fmt in ("Test", "ODI", "T20I") else f"{fmt} match")
    here = f"left in your schedule{f' in {year}' if year else ''}"
    if won + left < target:
        return dict(done=done, status="at risk" if year else "under way",
                    text=f"{text}; on course for about {won + more:.0f}: {word} {here} {'is' if left == 1 else 'are'} not enough to get there")
    return dict(done=done, status="on course" if won + more >= target - 0.5 else "at risk",
                text=f"{text}; on course for about {won + more:.0f}: needs {target - won} from {word} {here}")


def goal_label(goal: dict) -> str:
    k = goal.get("kind")
    if k == "series":
        return f"{goal.get('team')}: win the series {goal.get('series')}"
    if k == "wtc":
        return f"{goal.get('team')}: reach the World Test Championship final"
    if k == "player":
        return (f"{goal.get('player')}: {int(goal.get('target') or 0):,} {goal.get('format')} {goal.get('what')}"
                + (f" in {goal['year']}" if goal.get("year") else " in their career"))
    if k == "wins":
        return f"{goal.get('team')}: {counted(int(goal.get('target') or 0), str(goal.get('format')) + ' win')}" + (f" in {goal['year']}" if goal.get("year") else "")
    from . import goals as GL
    if k in GL.KINDS:
        return GL.label(goal)
    return "Goal"


# --------------------------------------------------------------------------- #
# 152 · series report
# --------------------------------------------------------------------------- #


def series_report(career, s: dict, team: str) -> dict:
    """For a finished series: the result, Player of the Series, leading players,
    the best innings and figures, how the ratings moved, and records and
    milestones set during it."""
    from . import players as PL
    from . import records as RC
    from .rankings import team_elo
    mids = [x for x in s["rows"].match_id if x]
    m = career.matches[career.matches.match_id.isin(mids)].sort_values("date", kind="stable")
    if m.empty:
        return {}
    b = career.batting[career.batting.match_id.isin(mids) & career.batting.did_bat]
    w = career.bowling[career.bowling.match_id.isin(mids) & (career.bowling.balls > 0)]
    pos = PL.player_of_series(career, mids)
    top_b = b.groupby(["player", "team"]).runs.sum().sort_values(ascending=False, kind="stable").head(3)
    top_w = w.groupby(["player", "team"]).wickets.sum().sort_values(ascending=False, kind="stable").head(3)
    hs = b.sort_values(["runs", "balls"], ascending=[False, True]).head(1)
    bb = w.assign(k=w.wickets * 1000 - w.runs).sort_values("k", ascending=False, kind="stable").head(1)
    sec = m.section.iloc[0]
    _, hist = team_elo(career, sec)
    elo = {}
    for t in (team, s["opponent"]):
        h = hist[hist.match_id.isin(mids) & (hist.team == t)].sort_values("date", kind="stable")
        if len(h):
            elo[t] = (float(h.before.iloc[0]), float(h.after.iloc[-1]))
    recs = [msg for _, msg in RC.new_record_lines(career, list(m.source))]
    sec_ids = career.matches[career.matches.section == sec].match_id
    miles = [x for mid in m.match_id for x in PL.milestones_reached(career, sec_ids, mid)]
    a, l_ = s["won"], s["lost"]
    result = (f"{team} won the series {a}–{l_}" if a > l_ else f"{s['opponent']} won the series {l_}–{a}" if l_ > a
              else f"Series drawn {a}–{l_}")
    return dict(result=result + (f" ({s['drawn']} drawn)" if s["drawn"] else ""), pos=pos.iloc[0] if len(pos) else None,
                top_bat=top_b, top_bowl=top_w, best_bat=hs.iloc[0] if len(hs) else None,
                best_bowl=bb.iloc[0] if len(bb) else None, elo=elo, records=recs, milestones=miles,
                matches=m, first=m.date.min(), last=m.date.max())


# --------------------------------------------------------------------------- #
# 143 · year calendar
# --------------------------------------------------------------------------- #


def calendar_entries(career, tracked: pd.DataFrame, team: str, year: int) -> tuple[dict, dict]:
    """({date: [entries]} for a year: every match the team played, plus dated
    fixtures to come; {month: [entries]} for fixtures known only by month)."""
    m = career.matches
    days: dict = {}
    g = m[((m.home == team) | (m.away == team)) & (m.date.dt.year == year)]
    for r in g.itertuples():
        opp = r.away if r.home == team else r.home
        venue = "neutral" if r.neutral else ("home" if r.home == team else "away")
        days.setdefault(r.date.normalize(), []).append(dict(kind="played", outcome=_outcome(r, team), opponent=opp,
                                                            format=r.format, venue=venue, match_id=r.match_id,
                                                            result=r.result))
    months: dict = {}
    todo = tracked[(tracked.team == team) & tracked.status.isin(["to come", "next"])]
    for _, r in todo.iterrows():
        label = r["opponent"] or r["series"].split(" · ")[0]
        e = dict(kind="to come", outcome="", opponent=label, format=r["format"], venue=r["venue"], match_id="",
                 result="", series=r["series"], no=int(r["no"] or 0))
        if r["date"] and pd.Timestamp(r["date"]).year == year:
            days.setdefault(pd.Timestamp(r["date"]).normalize(), []).append(e)
        elif r["month"] and int(r["month"][:4]) == year:
            months.setdefault(int(r["month"][5:7]), []).append(e)
    return days, months
