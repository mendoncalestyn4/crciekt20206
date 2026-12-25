"""Parser for Cricket Captain text scorecards.

Cricket Captain 2026 writes one plain-text file per match, e.g.::

    ************************************************************
    India v West Indies
    1st One Day International (of 3) - 1 Oct 2026
    ************************************************************

    West Indies - 1st Innings                 R    B    4s  6s
    ------------------------------------------------------------
    J Greaves       lbw b Yadav               16   21   2   -
    ...
    R Gaikwad                                   <- did not bat
    ------------------------------------------------------------
    Extras: (nb2)                             2
    TOTAL: (all out, 49.2 overs)              255

                    O      M     R      W     Econ    <- "D" (dots) in T20s; "B" (balls) in The Hundred
    ------------------------------------------------------------
    A Singh         10     0     52     1     5.20
    ------------------------------------------------------------
    Fall of Wickets:
    1-37  2-57  3-110 ...

    ************************************************************
    India won by 7 wickets
    Man of the match: S Gill
    ************************************************************

The parser keys off these landmarks rather than exact column positions so
that small layout differences between game editions still parse.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date

# --------------------------------------------------------------------------- #
# Data classes
# --------------------------------------------------------------------------- #


@dataclass
class BattingEntry:
    player: str
    position: int
    dismissal: str = ""
    how_out: str = "dnb"  # caught, bowled, lbw, stumped, run out, not out, dnb, ...
    bowler: str = ""  # full name from the bowling card once resolved
    fielder: str = ""  # full name from the fielding side's XI once resolved
    fielder_resolved: bool = False  # False: printed name matches 0 or 2+ players
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    not_out: bool = False
    did_bat: bool = False


@dataclass
class BowlingEntry:
    player: str
    balls: int
    runs: int
    wickets: int
    maidens: int | None = None  # shown in ODI / multi-day cards
    dots: int | None = None  # shown instead of maidens in T20 cards


@dataclass
class Innings:
    team: str
    number: int  # batting order in the match, 1..4 (see _fix_follow_on)
    team_innings: int  # 1st or 2nd innings for this team
    listed: int = 0  # position in the file (the game lists innings in team order)
    bowling_team: str = ""
    batting: list[BattingEntry] = field(default_factory=list)
    bowling: list[BowlingEntry] = field(default_factory=list)
    fow: list[tuple[int, int]] = field(default_factory=list)  # (wicket, score)
    extras: int = 0
    byes: int = 0
    leg_byes: int = 0
    wides: int = 0
    no_balls: int = 0
    penalties: int = 0
    itemised: bool = False  # the card says what the extras were ("(lb2, w4)")
    total: int = 0
    wickets: int = 0
    balls: int = 0
    all_out: bool = False
    counted_in_balls: bool = False  # The Hundred: "(6 wkts, 100 balls)"
    declared: bool = False
    follow_on: bool = False
    # runs the game left off every bowler's figures though they're bowlers' runs (no-balls or wides), recorded as
    # "not charged to any bowler" so the card adds up (see _correct)
    uncharged: int = 0
    uncharged_kind: str = ""


@dataclass
class Match:
    match_id: str
    source: str
    team1: str = ""
    team2: str = ""
    title: str = ""  # "1st One Day International (of 3)" / "Indian Premier League"
    series_match_no: int | None = None
    series_length: int | None = None
    date: date | None = None
    result: str = ""
    winner: str = ""
    result_type: str = ""  # win, draw, tie, no result
    margin_runs: int | None = None
    margin_wickets: int | None = None
    innings_win: bool = False
    margin_note: str = ""  # set when the game's printed margin disagrees with the scores
    player_of_match: str = ""
    innings: list[Innings] = field(default_factory=list)
    # A tie settled by a super over: the game adds "<Team> - Super over" innings after
    # the real ones.  They decide the match but, as in real cricket, don't count in
    # anyone's figures, so they are kept apart from `innings`.
    super_overs: list[Innings] = field(default_factory=list)
    # lines inside an innings or after it that weren't understood (your pick of 14 November: an alarm for any
    # unfamiliar line), each flagged by the self-check
    unread: list[str] = field(default_factory=list)
    # differences between the card as printed and the card written out again from what was read (ccstats/readback.py),
    # set when the file is read; each one is flagged by the self-check
    read_back: list[str] = field(default_factory=list)
    # what was put right in a scorecard that didn't add up, each proven by the card itself (see _correct)
    corrections: list[str] = field(default_factory=list)
    guesses: list[str] = field(default_factory=list)      # put right by the fair guess (fair_fix)
    missing: list[str] = field(default_factory=list)      # lines every card has that this one hasn't (the two sides, the competition and the date)
    result_line: str = ""          # the result as printed, when the side's name in it was put right (see _one_spelling)
    either: tuple = ()             # (the spelling used, the other one) when the card alone can't say which is right: its other cards do (loader.settled)
    # the card as read, before the fair guess put it right: what the read-back compares with the printed card (the
    # guess itself is listed on its own; dropped once read back)
    before_guess: "Match | None" = field(default=None, repr=False, compare=False)


class ScorecardError(ValueError):
    """Raised when a file does not look like a Cricket Captain scorecard."""


# --------------------------------------------------------------------------- #
# Patterns
# --------------------------------------------------------------------------- #

MONTHS = {m: i + 1 for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}

RULE_RE = re.compile(r"^[\s*=\-_~]+$")
TEAMS_RE = re.compile(r"^(?P<a>.+?)\s+(?:v|vs\.?|versus)\s+(?P<b>.+?)$")
# The game pads "Team - 1st Innings" to 42 characters before the batting columns; a longer name ("Trinidad and Tobago
# Red Force - 1st Innings") gets no gap at all, so the first column runs on: "1st InningsR    B    4s  6s".
_RUN_ON = r"(?:\b|(?=(?:r|runs|m|mins|b|balls)\b))"
INNINGS_RE = re.compile(
    rf"^(?P<team>.+?)\s*[-–:]\s*(?P<ord>1st|2nd|first|second)?\s*innings{_RUN_ON}(?P<rest>.*)$", re.I)
SUPER_OVER_RE = re.compile(rf"^(?P<team>.+?)\s*[-–:]\s*super\s*over{_RUN_ON}(?P<rest>.*)$", re.I)
EXTRAS_RE = re.compile(r"^extras\b", re.I)
TOTAL_RE = re.compile(r"^total\b", re.I)
FOW_RE = re.compile(r"^fall of wickets?\b", re.I)
FOW_PAIR_RE = re.compile(r"(\d+)\s*-\s*(\d+)")
POTM_RE = re.compile(r"^(?:man|player) of the match\s*[:\-]\s*(?P<name>.+)$", re.I)
RESULT_RE = re.compile(
    r"\bwon\b|\bbeat\b|\bdrawn\b|\bdraw\b|\btied\b|\bno result\b|\babandoned\b", re.I)
SERIES_RE = re.compile(r"^(?P<no>\d+)(?:st|nd|rd|th)\s+(?P<name>.+?)\s*\(of\s+(?P<of>\d+)\)", re.I)
# Internationals without "(of N)": "2nd Test Match", and "Only Test Match".  The game also
# calls the first match of some tours "Only …" and the next one "2nd …", so "Only" is
# match 1 of a series whose length isn't printed.
INTL_NO_RE = re.compile(r"^(?:(?P<no>\d+)(?:st|nd|rd|th)|(?P<only>only))\s+(?:test match|test|one day international|odi|"
                        r"20 over international|t20 international|t20i)\b", re.I)
NUM = r"(?:\d+(?:\.\d+)?|-)"
TRAILING_NUMS_RE = re.compile(rf"^(?P<body>.*?\S)\s+(?P<nums>{NUM}(?:\s+{NUM})*)\s*$")

# A dismissal starts with one of these lowercase tokens.  Names are written
# "Initial Surname" with capitals, so a lone lowercase "c"/"b"/"st" is safe.
DISMISSAL_START_RE = re.compile(
    r"(?<=\s)(?:c\s*&\s*b\b|c\s+and\s+b\b|c\s|b\s|lbw\b|st\s|run\s+out\b|not\s+out\b|"
    r"retired\b|rtrd\b|retd\b|ret'd\b|hit\s+wi?c?ke?t\b|handled\b|obstruct\w*|timed\s+out\b|absent\b|"
    r"hit\s+the\s+ball\s+twice\b)"
)

BAT_COLS = {"r": "r", "runs": "r", "b": "b", "balls": "b", "4s": "4s", "6s": "6s",
            "m": "m", "mins": "m", "sr": "sr"}
BOWL_COLS = {"o": "o", "overs": "o", "b": "balls", "balls": "balls", "m": "m", "md": "m", "mdns": "m", "d": "d", "dots": "d",
             "r": "r", "runs": "r", "w": "w", "wkts": "w", "econ": "econ", "er": "econ",
             "wd": "wd", "nb": "nb"}


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


def overs_to_balls(overs: str | float | int | None) -> int:
    if overs in (None, "", "-"):
        return 0
    s = str(overs).strip()
    if "." in s:
        whole, part = s.split(".", 1)
        return int(whole or 0) * 6 + int(part[:1] or 0)
    return int(float(s)) * 6


def balls_to_overs(balls: int | float | None) -> str:
    if balls is None or balls != balls:  # None / NaN
        return ""
    balls = int(balls)
    return f"{balls // 6}" if balls % 6 == 0 else f"{balls // 6}.{balls % 6}"


def parse_date(text: str) -> date | None:
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})", text)
    if m and m.group(2)[:3].lower() in MONTHS:
        try:
            return date(int(m.group(3)), MONTHS[m.group(2)[:3].lower()], int(m.group(1)))
        except ValueError:
            return None
    # file names: 1_oct_2026-ind_v_wi_1st_odi.txt
    m = re.search(r"(\d{1,2})_([a-z]{3})_(\d{4})", text.lower())
    if m and m.group(2) in MONTHS:
        try:
            return date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
        except ValueError:
            return None
    return None


def _to_int(tok: str) -> int:
    return 0 if tok in ("-", "") else int(float(tok))


def _header_cols(text: str, vocab: dict[str, str]) -> list[str]:
    # split at brackets too: a note before the columns can run on into them the same way ("(following on)R")
    toks = re.split(r"[\s()]+", text.lower())
    return [vocab[t] for t in toks if t in vocab]


def parse_dismissal(text: str) -> dict:
    t = re.sub(r"\s+", " ", text.strip())
    low = t.lower()
    out = {"how_out": "other", "bowler": "", "fielder": "", "not_out": False, "did_bat": True}
    if not low:
        out.update(how_out="dnb", did_bat=False)
    elif low.startswith("absent"):
        out.update(how_out="absent", did_bat=False)
    elif low.startswith("not out"):
        out.update(how_out="not out", not_out=True)
    elif low.startswith(("retired", "rtrd", "retd", "ret'd")):
        hurt = bool(re.search(r"hurt|\bht\b|\bill\b|not out", low))
        out.update(how_out="retired hurt" if hurt else "retired out", not_out=hurt)
    elif m := re.match(r"c\s*(?:&|and)\s*b\s+(.+)", t, re.I):
        out.update(how_out="caught", bowler=m.group(1), fielder=m.group(1))
    elif m := re.match(r"c\s+(.+?)\s+b\s+(.+)", t):
        out.update(how_out="caught", fielder=m.group(1), bowler=m.group(2))
    elif m := re.match(r"st\s+(.+?)\s+b\s+(.+)", t):
        out.update(how_out="stumped", fielder=m.group(1), bowler=m.group(2))
    elif m := re.match(r"lbw(?:\s+b\s+(.+))?", t, re.I):
        out.update(how_out="lbw", bowler=m.group(1) or "")
    elif m := re.match(r"hit\s+wi?c?ke?t(?:\s+b\s+(.+))?", t, re.I):
        out.update(how_out="hit wicket", bowler=m.group(1) or "")
    elif m := re.match(r"run\s+out\s*\(?([^)]*)\)?", t, re.I):
        out.update(how_out="run out", fielder=m.group(1).split("/")[0].strip())
    elif m := re.match(r"b\s+(.+)", t):
        out.update(how_out="bowled", bowler=m.group(1))
    elif low.startswith("timed out"):
        out["how_out"] = "timed out"
    elif low.startswith(("obstruct", "handled", "hit the ball")):
        out["how_out"] = "obstructing"
    for k in ("bowler", "fielder"):
        out[k] = out[k].replace("†", "").replace("*", "").strip()
    return out


def _surname_matches(short: str, full: str) -> bool:
    """'Khan' ~ 'S Khan';  "K'r Reddy" ~ 'N Kumar Reddy';  "G'sworthy" ~ 'L Goldsworthy';  "L'-Cachet" ~ 'Z Lion-Cachet'."""
    s = short.lower().strip()
    parts = full.lower().split()
    surname = " ".join(parts[1:]) if len(parts) > 1 else parts[0]
    if s in (surname, full.lower()) or parts[-1] == s.split()[-1] and "'" not in s:
        return True
    if "'" in s:
        head, tail = s.split("'", 1)
        target = surname.replace(" ", "").replace("-", "")
        tail = tail.replace(" ", "").replace("-", "")   # "L'-Cachet": the hyphen of "Lion-Cachet" kept in the short form
        return bool(tail) and target.startswith(head.replace(" ", "")) and target.endswith(tail)
    return False


def _whole_surname(short: str, full: str) -> bool:
    """'Hasan' is all of A Hasan's surname, and only the end of H Al Hasan's ('Al Hasan')."""
    parts = full.lower().split()
    return short.lower().strip() in (" ".join(parts[1:]), full.lower())


def resolve_candidates(short: str, candidates: list[str]) -> list[str]:
    """Who a printed name can be: the game prints a surname whole ("b Al Hasan" for H Al Hasan every one of the 1,003 times nobody else fitted), so with A Hasan in the
    side as well "b Hasan" is A Hasan (25 December: 41 wickets had been left as "H Al Hasan or A Hasan"); a part of a surname only when nobody's whole one fits."""
    s = short.strip()
    if not s:
        return []
    exact = [c for c in candidates if c.lower() == s.lower()]
    return exact or [c for c in candidates if _whole_surname(s, c)] or [c for c in candidates if _surname_matches(s, c)]


def resolve_name(short: str, candidates: list[str]) -> str:
    """Map a dismissal name ('Khan', "K'r Reddy") to a full name from the card.

    Returns '' when there is no unique match (e.g. 'Khan' with S Khan and
    U Khan in the same XI)."""
    hits = resolve_candidates(short, candidates)
    return hits[0] if len(hits) == 1 else ""


def _assign_bowlers(inn: "Innings") -> None:
    """Credit each dismissal to a bowler on the card.  Where a surname is
    shared ('b Joseph' with S Joseph and A Joseph bowling) use the bowlers'
    wicket counts to work out who must have taken it."""
    # wickets left to credit, name by name; two bowlers with the very same printed name (two "A Singh" in one attack)
    # share theirs (the loader tells them apart afterwards)
    remaining: dict[str, int] = {}
    for b in inn.bowling:
        remaining[b.player] = remaining.get(b.player, 0) + b.wickets
    pending = []
    for e in inn.batting:
        if not e.bowler:
            continue
        hits = resolve_candidates(e.bowler, list(remaining))
        if len(hits) == 1 and remaining[hits[0]] <= 0:          # (his own line has no wicket left for it: anybody the name can stand for)
            hits = [c for c in remaining if _surname_matches(e.bowler, c)]
        if len(hits) == 1:
            e.bowler = hits[0]
            remaining[hits[0]] -= 1
        else:
            pending.append((e, hits))
    for e, hits in pending:
        able = [h for h in hits if remaining.get(h, 0) > 0]
        if len(able) == 1:
            e.bowler = able[0]
            remaining[able[0]] -= 1
        elif len(able) > 1:
            # the card doesn't say which of them ('b Jansen' with D Jansen and M Jansen both taking wickets): both named,
            # never a made-up 'Jansen'; each bowler's own figures are right either way (they're on his own line)
            e.bowler = " or ".join(able)


def _assign_fielders(match: "Match") -> None:
    """Credit catches and stumpings to the same full name the fielder bats and
    bowls under.  The dismissal only prints a surname ("st de Kock", "c DKock",
    "c van Beek", "c H' Shanto"); the fielding side's XI comes from its own
    batting card (every player is listed there, including those who did not
    bat), so resolving against it keeps a keeper's stumpings, catches, runs and
    wickets on one player."""
    squads: dict[str, list[str]] = {}
    for inn in match.innings:
        squad = squads.setdefault(inn.team, [])
        squad.extend(b.player for b in inn.batting if b.player not in squad)
    for inn in match.innings:  # a side that never batted: fall back to its bowlers
        squad = squads.setdefault(inn.bowling_team, [])
        squad.extend(b.player for b in inn.bowling if b.player not in squad)
    for inn in match.innings:
        xi = squads.get(inn.bowling_team, [])
        for e in inn.batting:
            if not e.fielder:
                continue
            if re.match(r"c\s*(?:&|and)\s*b\b", e.dismissal, re.I):
                hits = [e.bowler] if e.bowler in xi else []
            else:
                hits = resolve_candidates(e.fielder, xi)
                # "c Taylor b Taylor": a caught-and-bowled is written "c & b",
                # so the catcher is the other Taylor
                if len(hits) > 1 and e.bowler in hits:
                    hits = [h for h in hits if h != e.bowler]
                # "st Singh" with two Singhs: only the wicketkeeper stumps, and the
                # keeper can't have bowled in this innings
                if len(hits) > 1 and e.how_out == "stumped":
                    bowled = {b.player for b in inn.bowling}
                    keepers = [h for h in hits if h not in bowled]
                    if keepers:
                        hits = keepers
            if len(hits) == 1:
                e.fielder, e.fielder_resolved = hits[0], True


def validate_match(match: "Match", quota: int | None = None) -> list[str]:
    """Self-check a parsed scorecard.  Every number on a Cricket Captain card
    is tied to others (runs to the total, 4s and 6s to runs, bowling figures
    to the total, wickets to the fall of wickets), so a column read wrongly
    shows up as a broken sum.  Returns a list of problems; empty means clean.

    Also the impossible values (your pick of 14 November): a figure below 0, more than 6 runs a ball off the bat,
    more than 10 wickets in an innings, more maidens or dot balls than the balls bowled, and, given the format's balls
    an innings (`quota`), a bowler past the limit of a fifth of them (4 overs in a T20, 10 in a one-day game, 20 balls in
    The Hundred).

    And what every card of the game holds to (measured on the owner's 13,591 innings, 25 December, none of them ever otherwise): a side's
    batters face no more balls than were bowled with the no-balls, and at most 13 fewer (over 20 is a mistake); what a batter made without
    boundaries is at most 3 a ball; one or two are left not out (one when they're all out); whoever didn't bat is listed below everyone who
    did; a maiden is six dot balls, and every other ball costs a run or more (the bowler's, a bye or a leg-bye); an innings of more than an over has bowlers. A changed
    digit or a lost block used to be counted without a word.

    And who played: eleven names in every innings (those who didn't bat are named too), the same eleven when the side
    bats again, and every bowler one of the other side's eleven. A line lost while the card was copied or saved used to
    leave a player without the match, without a word."""
    from .stats import poss      # (here, not at the top: the statistics read the competitions, which read this)
    problems = []
    for inn in match.innings:
        where = f"{inn.team} innings {inn.team_innings}"
        batted = [b for b in inn.batting if b.did_bat]
        problems += _impossible(inn, where, quota)
        problems += [f"{where}: \"{p}\" isn't how the game prints a name, so the file is damaged: save the scorecard again"
                     for p in dict.fromkeys([b.player for b in inn.batting] + [w.player for w in inn.bowling]) if not a_name(p)]
        for b in batted:
            if 4 * b.fours + 6 * b.sixes > b.runs:
                problems.append(f"{where}: {b.player} has more boundary runs than runs")
            if b.fours + b.sixes > b.balls:
                problems.append(f"{where}: {b.player} has more boundaries than balls faced")
        if sum(b.runs for b in batted) + inn.extras != inn.total:
            problems.append(f"{where}: batting runs + extras do not add up to the total")
        extras = inn.byes + inn.leg_byes + inn.wides + inn.no_balls + inn.penalties
        if (extras or inn.itemised) and extras != inn.extras:            # ("Extras: (#2) 2" is a card with a letter wrong, not one without a breakdown: 25 December)
            problems.append(f"{where}: extras breakdown does not match the extras total")
        if inn.bowling:
            if sum(b.runs for b in inn.bowling) + inn.byes + inn.leg_byes + inn.penalties + inn.uncharged != inn.total:
                problems.append(f"{where}: bowling runs do not add up to the total")
            if sum(b.balls for b in inn.bowling) != inn.balls:
                problems.append(f"{where}: bowlers' overs do not add up to the innings overs")
            run_outs = sum(b.how_out in RUN_OUTS for b in batted)
            if sum(b.wickets for b in inn.bowling) + run_outs != inn.wickets:
                problems.append(f"{where}: bowlers' wickets do not match the wickets that fell")
        if sum(1 for b in batted if not b.not_out) != inn.wickets:
            problems.append(f"{where}: dismissals do not match the wickets in the total")
        if len(inn.fow) != inn.wickets:
            problems.append(f"{where}: fall of wickets does not match the wickets in the total")
        # the fall of wickets itself: wickets 1, 2, 3... in order, each score at least the last one, none above the total
        if [w for w, _ in inn.fow] != list(range(1, len(inn.fow) + 1)):
            problems.append(f"{where}: fall of wickets is not numbered 1, 2, 3... in order")
        if any(b < a for (_, a), (_, b) in zip(inn.fow, inn.fow[1:])):
            problems.append(f"{where}: fall of wickets goes down (a later wicket at a lower score)")
        if inn.fow and inn.fow[-1][1] > inn.total:
            problems.append(f"{where}: a wicket fell at a score above the innings total")
        problems += _never_so(inn, where, batted)
    sides = (match.team1, match.team2)
    problems += match.missing
    problems += _result_cut(match)
    problems += [f"an innings is headed {x}, but the match is {match.team1} v {match.team2}" for x in dict.fromkeys(i.team for i in match.innings) if x not in sides]
    if (won := WINNER_RE.match(match.result)) and match.innings and not match.winner and won["who"].strip() not in sides:
        problems.append(f"the result \"{match.result[:80]}\" names neither side")
    problems += _result_problems(match)
    problems += _who_played(match)
    # shortened names (your pick of 14 November): the bowler a dismissal names ("b Khan") must be a bowler on that
    # innings' card. Two bowlers who share the name ("b Jansen", both Jansens taking wickets) can't be told apart from
    # the card: that's named on the match (see bowler_unclear), not a problem with its numbers
    for inn in match.innings:
        names = {w.player for w in inn.bowling}
        for b in inn.batting:
            if b.how_out in CREDITED and b.bowler and inn.bowling and b.bowler not in names and " or " not in b.bowler:
                problems.append(f"{inn.team} innings {inn.team_innings}: the bowler in \"{b.dismissal}\" matches no "
                                "bowler on the card")
            if b.did_bat and b.how_out in CREDITED and not b.bowler:
                problems.append(f"{inn.team} innings {inn.team_innings}: {poss(b.player)} dismissal \"{b.dismissal}\" names no bowler")
    # whoever took a catch or a stumping is one of the other eleven, or a substitute ("c Sub b Khan"), on all of the owner's 59,500
    elevens = {i.team: [b.player for b in i.batting] for i in match.innings if len(i.batting) == 11}
    for inn in match.innings:
        them = elevens.get(inn.bowling_team)
        for b in inn.batting if them else ():
            if b.fielder and not b.fielder_resolved and b.fielder.lower() != "sub" and not resolve_candidates(b.fielder, them):
                problems.append(f"{inn.team} innings {inn.team_innings}: \"{b.fielder}\" in \"{b.dismissal}\" is nobody in {inn.bowling_team}'s eleven")
    # every card read back (your pick of 14 November): any line that doesn't read back as printed
    problems += [f"read back: {d}" for d in match.read_back]
    # an alarm for anything unfamiliar (your pick of 14 November): a line not understood, a dismissal not known
    for line in match.unread:
        problems.append(f"a line not understood: \"{line[:80]}\"")
    for inn in match.innings:
        for b in inn.batting:
            if b.how_out == "other":
                problems.append(f"{inn.team} innings {inn.team_innings}: {poss(b.player)} dismissal "
                                f"\"{b.dismissal}\" is not one the site knows")
    return problems


def _never_so(inn: "Innings", where: str, batted: list) -> list[str]:
    """What no card of the game shows (see validate_match, "what every card holds to")."""
    out = []
    if inn.balls:
        faced, bowled = sum(b.balls for b in batted), inn.balls + inn.no_balls
        if faced > bowled:
            out.append(f"{where}: the batters faced {faced} balls, more than the {bowled} bowled")
        elif bowled - faced > 20:
            out.append(f"{where}: the batters faced only {faced} of the {bowled} balls bowled")
        left = sum(b.not_out and b.how_out != "retired hurt" for b in batted)
        if not 1 <= left <= (1 if inn.wickets >= 10 else 2):
            out.append(f"{where}: {left} batters are not out at the end")
        if not inn.bowling and inn.balls > 6:
            out.append(f"{where}: no bowler is named, though {inn.balls} balls were bowled")
    for b in batted:
        rest, balls = b.runs - 4 * b.fours - 6 * b.sixes, b.balls - b.fours - b.sixes
        if rest > 3 * balls >= 0:
            out.append(f"{where}: {b.player} made {rest} runs without boundaries off {balls} ball{'s' if balls != 1 else ''} (more than 3 a ball)")
    played = [b.did_bat for b in inn.batting]
    if played != sorted(played, reverse=True):
        out.append(f"{where}: a batter who didn't bat is listed above one who did")
    for w in inn.bowling:
        if w.dots is not None:
            if w.maidens and w.dots < 6 * w.maidens:
                out.append(f"{where}: {w.player} has {w.maidens} maiden{'s' if w.maidens != 1 else ''} but only {w.dots} dot balls")
            # (a ball run for a bye isn't a dot, and costs the bowler nothing; nor, once in the owner's 21,392 bowling lines, was a ball that took a wicket)
            if w.runs + inn.byes + inn.leg_byes + w.wickets < w.balls - w.dots:
                out.append(f"{where}: {w.player} went for {w.runs} run{'s' if w.runs != 1 else ''}, though {w.balls - w.dots} balls weren't dots")
    return out


def _impossible(inn: "Innings", where: str, quota: int | None) -> list[str]:
    out = []
    nums = [inn.total, inn.wickets, inn.balls, inn.extras, inn.byes, inn.leg_byes, inn.wides, inn.no_balls, inn.penalties]
    nums += [x for b in inn.batting for x in (b.runs, b.balls, b.fours, b.sixes)]
    nums += [x for w in inn.bowling for x in (w.balls, w.runs, w.wickets, w.maidens or 0, w.dots or 0)]
    if any(x < 0 for x in nums):
        out.append(f"{where}: a figure below 0")
    if inn.wickets > 10:
        out.append(f"{where}: {inn.wickets} wickets in one innings")
    for b in inn.batting:
        if b.did_bat and b.runs > 6 * b.balls:
            out.append(f"{where}: {b.player} made {b.runs} off {b.balls} balls (more than 6 a ball)")
    if quota and inn.balls > quota:
        out.append(f"{where}: {inn.balls} balls bowled, more than the {quota} an innings has")
    limit = quota // 5 if quota else None
    for w in inn.bowling:
        if w.wickets > 10:
            out.append(f"{where}: {w.player} took {w.wickets} wickets in one innings")
        if w.maidens is not None and w.maidens * 6 > w.balls:
            out.append(f"{where}: {w.player} has more maidens than overs bowled")
        if w.dots is not None and w.dots > w.balls:
            out.append(f"{where}: {w.player} has more dot balls than balls bowled")
        if limit and w.balls > limit:
            out.append(f"{where}: {w.player} bowled {w.balls} balls, past the limit of {limit}")
    return out


def _who_played(match: "Match") -> list[str]:
    """The elevens (see validate_match). A side that never batted has no eleven on the card, so its bowlers can't be
    checked this way."""
    out, elevens = [], {}
    for inn in match.innings:
        where, names = f"{inn.team} innings {inn.team_innings}", [b.player for b in inn.batting]
        if len(names) != 11:
            out.append(f"{where}: {len(names)} players are named, not 11")
        first = elevens.setdefault(inn.team, names)
        changed = sorted(set(names) ^ set(first))
        if changed and len(names) == len(first):
            out.append(f"{where}: not the same eleven as in the first innings ({' and '.join(changed[:2])})")
    for inn in match.innings:
        them = elevens.get(inn.bowling_team)
        for w in inn.bowling if them and len(them) == 11 else ():
            if w.player not in them:
                out.append(f"{inn.team} innings {inn.team_innings}: {w.player} bowled but isn't in {inn.bowling_team}'s "
                           "eleven")
    return out


WHOLE_WIN_RE = re.compile(r"\bw(?:o|i)n (?:by (?:(?:an? )?innings and )?(?:1 (?:run|wicket)|(?!1 )\d+ (?:runs|wickets))\b|on \w+ \w+|.*(?:run[\s-]?rate|super over|eliminator|bowl[\s-]?out|toss|forfeit|walkover|default|count-?back|lead)\b)", re.I)


def _result_cut(match: "Match") -> list[str]:
    """A win that isn't told to the end ("Lancashire won by 9 wick"): the file was cut short there (25 December: the match was counted as won, with no margin or half of it, without a word)."""
    said = (match.result_line or match.result).strip()
    if match.result_type != "win" or WHOLE_WIN_RE.search(said):
        return []
    return [f"the result line \"{said}\" isn't whole, so the file was cut short there: save the scorecard again"]


def _result_problems(match: "Match") -> list[str]:
    """The result against the scores: a win by wickets is the side batting last passing the other's runs with that
    many wickets left; an innings win is the side that batted once ahead by the margin; a tie is level scores. A
    result by the rain rule (said in the result, a runs margin the totals don't give, or a one-innings chase won below
    the other side's total: a revised target, as the loader's rain flag reads it) can't be checked this way."""
    if not match.innings or re.search(r"d/?l|dls|revised|target|super over|bowl[\s-]?out", match.result, re.I):
        return []
    agg: dict[str, int] = {}
    times: dict[str, int] = {}
    for inn in match.innings:
        agg[inn.team] = agg.get(inn.team, 0) + inn.total
        times[inn.team] = times.get(inn.team, 0) + 1
    if len(agg) != 2:
        return []
    out = []
    last = match.innings[-1]
    if match.result_type == "tie":
        if len(set(agg.values())) != 1:
            out.append(f"the result is a tie but the scores are {' and '.join(f'{t} {r}' for t, r in agg.items())}")
        return out
    if match.result_type != "win" or match.winner not in agg:
        return out
    loser = next(t for t in agg if t != match.winner)
    if match.margin_wickets is not None:
        if last.team != match.winner:
            out.append(f"{match.winner} won by wickets but {last.team} batted last")
        elif agg[match.winner] <= agg[loser] and len(match.innings) > 2:   # one innings each: a target the rain revised
            out.append(f"{match.winner} won by wickets but their {agg[match.winner]} runs don't pass the {agg[loser]} of {loser}")
        elif match.margin_wickets != 10 - last.wickets:
            out.append(f"{match.winner} won by {match.margin_wickets} wickets but lost {last.wickets} in the chase")
    elif match.innings_win and match.margin_runs is not None and not match.margin_note:
        if times[match.winner] != 1:
            out.append(f"{match.winner} won by an innings but batted {times[match.winner]} times")
        elif agg[match.winner] - agg[loser] != match.margin_runs:
            out.append(f"{match.winner} won by an innings and {match.margin_runs} runs but {_apart(agg, match.winner, loser)}")
    elif match.margin_runs is not None and len(match.innings) > 2 and agg[match.winner] - agg[loser] != match.margin_runs:
        # a two-innings match has no rain rule: its margin by runs is the totals' difference, or the card is wrong
        out.append(f"{match.winner} won by {match.margin_runs} runs but {_apart(agg, match.winner, loser)}")
    return out


def _apart(agg: dict, winner: str, loser: str) -> str:
    """How far apart the totals are, in words that are never "differ by -22" (25 December)."""
    d = agg[winner] - agg[loser]
    return f"the totals differ by {d}" if d > 0 else "the totals are level" if not d else f"{loser} made {-d} more in all"


def parse_result(result: str, teams: list[str]) -> dict:
    low = result.lower()
    out = {"winner": "", "result_type": "", "margin_runs": None, "margin_wickets": None,
           "innings_win": False}
    if not low:
        return out
    if "no result" in low or "abandon" in low:
        out["result_type"] = "no result"
        return out
    winner = ""
    for t in sorted((t for t in teams if t), key=len, reverse=True):
        if re.search(rf"^{re.escape(t.lower())}\s+(?:won|win|beat)", low):
            winner = t
            break
    if "tied" in low or re.search(r"\btie\b", low) or "super over" in low or re.search(r"bowl[\s-]?out", low):
        out["result_type"] = "tie"
        out["winner"] = winner  # super over / bowl-out winner, if stated
        return out
    if "drawn" in low or re.search(r"\bdraw\b", low):
        out["result_type"] = "draw"
        return out
    out["winner"] = winner
    out["result_type"] = "win" if winner else ""
    # "won by 102 runs", or "won by an innings and 102 runs"
    if m := re.search(r"(?:by|innings and)\s+(\d+)\s+runs?", low):
        out["margin_runs"] = int(m.group(1))
    if m := re.search(r"by\s+(\d+)\s+wick", low):
        out["margin_wickets"] = int(m.group(1))
    out["innings_win"] = "innings" in low
    return out


# --------------------------------------------------------------------------- #
# Section parsers
# --------------------------------------------------------------------------- #


def _batting_row(line: str, cols: list[str], position: int) -> BattingEntry | None:
    s = line.strip()
    m = TRAILING_NUMS_RE.match(s)
    body, nums = (m.group("body"), m.group("nums").split()) if m else (s, [])
    # a long dismissal fills its column and the card prints the runs straight after it, with no space
    # ("st Rathnayake b Viyaskanth38   53   6   -": 38 runs off 53 balls, found on the owner's 2039 save): a name never
    # ends in a figure, so the figure glued to it is the runs, when a column is short
    if (glued := re.search(r"(?<=[A-Za-z'.)])(\d+)$", body)) and len(nums) < len(cols or ["r", "b", "4s", "6s"]):
        body, nums = body[:glued.start()], [glued.group(1)] + nums
    dm = DISMISSAL_START_RE.search(body)
    name = (body[: dm.start()] if dm else body).strip()
    dismissal = body[dm.start():].strip() if dm else ""
    if not dm and (gap := re.search(r"\s{2,}", body.strip())):
        # the card prints the name and the dismissal in columns with a wide gap between: no dismissal the site knows,
        # but something in the dismissal column, is a dismissal it doesn't know (flagged by the self-check), never part
        # of the name
        name, dismissal = body.strip()[:gap.start()], body.strip()[gap.end():]
    elif gap := re.search(r"\S\s{2,}(?=\S)", name):
        # (a letter wrong in the dismissal, "S Bavuma        lbX b Pandey": what stands after the gap was taken for the end of the name, and there was a player called S Bavuma lbX)
        name, dismissal = name[:gap.start() + 1], body.strip()[gap.end():]
    if not re.search(r"[A-Za-z]", name) or len(name.split()) > 5:
        return None   # not a player (no player's name is more than five words): a line not understood
    info = parse_dismissal(dismissal)
    e = BattingEntry(player=re.sub(r"\s+", " ", name), position=position, dismissal=dismissal,
                     how_out=info["how_out"], bowler=info["bowler"], fielder=info["fielder"],
                     not_out=info["not_out"], did_bat=info["did_bat"])
    if nums:
        vals = dict(zip(cols or ["r", "b", "4s", "6s"], nums))
        e.runs = _to_int(vals.get("r", "0"))
        e.balls = _to_int(vals.get("b", "0"))
        e.fours = _to_int(vals.get("4s", "0"))
        e.sixes = _to_int(vals.get("6s", "0"))
        if not e.did_bat and (e.runs or e.balls):
            e.did_bat = True
    elif e.did_bat and not dismissal:
        e.did_bat, e.how_out = False, "dnb"
    return e


def _bowling_row(line: str, cols: list[str]) -> BowlingEntry | None:
    m = TRAILING_NUMS_RE.match(line.strip())
    if not m or not re.search(r"[A-Za-z]", m.group("body")):
        return None
    nums = m.group("nums").split()
    cols = cols or ["o", "m", "r", "w", "econ"]
    if len(nums) < 4:
        return None
    vals = dict(zip(cols, nums))
    return BowlingEntry(
        player=re.sub(r"\s+", " ", m.group("body").strip()),
        balls=_to_int(vals["balls"]) if "balls" in vals else overs_to_balls(vals.get("o")),
        runs=_to_int(vals.get("r", "0")),
        wickets=_to_int(vals.get("w", "0")),
        maidens=_to_int(vals["m"]) if "m" in vals else None,
        dots=_to_int(vals["d"]) if "d" in vals else None,
    )


def _extras(line: str, inn: Innings) -> None:
    body = re.sub(r"^extras\s*:?", "", line.strip(), flags=re.I)
    inner = " ".join(re.findall(r"\(([^)]*)\)", body))
    inn.itemised = bool(inner.strip())
    for key, attr in (("lb", "leg_byes"), ("nb", "no_balls"), ("b", "byes"), ("w", "wides"),
                      ("p", "penalties")):
        if mm := re.search(rf"(?<![a-z]){key}\s*(\d+)", inner, re.I):
            setattr(inn, attr, int(mm.group(1)))
    nums = re.findall(r"\d+", re.sub(r"\(.*?\)", " ", body))
    inn.extras = int(nums[-1]) if nums else (
        inn.byes + inn.leg_byes + inn.wides + inn.no_balls + inn.penalties)


def _total(line: str, inn: Innings) -> None:
    body = re.sub(r"^total\s*:?", "", line.strip(), flags=re.I)
    low = body.lower()
    inn.declared = bool(re.search(r"\bdec", low))
    inn.all_out = "all out" in low
    inside = " ".join(re.findall(r"\(([^)]*)\)", body))
    if mm := re.search(r"(\d+(?:\.\d)?)\s*(?:overs?|ov)\b", inside, re.I):
        inn.balls = overs_to_balls(mm.group(1))
    elif mm := re.search(r"(\d+)\s*balls?\b", inside, re.I):
        inn.balls = int(mm.group(1))
        inn.counted_in_balls = True
    if inn.all_out:
        inn.wickets = 10
    elif mm := re.search(r"(\d+)\s*(?:wkts?|wickets?)", inside, re.I):
        inn.wickets = int(mm.group(1))
    nums = re.findall(r"\d+", re.sub(r"\(.*?\)", " ", body))
    if nums:
        inn.total = int(nums[-1])


# --------------------------------------------------------------------------- #
# Main entry point
# --------------------------------------------------------------------------- #


# letters nobody can see: control characters, a zero-width space, a soft hyphen, the marks that turn the writing round
UNSEEN_RE = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f\xad\u200b-\u200f\u2028-\u202e\u2060-\u206f\ufeff]")


def plain_text(text: str) -> str:
    """A card's text without what nobody can see in it: "Ben\x00gal" would otherwise be a side of its own beside "Bengal", with eleven new
    players. The game never writes any; a copy through a mail, a chat or a failing disk may."""
    if "\r" in text:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    if "\t" in text:
        text = text.expandtabs(8)
    return UNSEEN_RE.sub("", text.replace("\xa0", " "))


_LETTER = "A-Za-z\u00c0-\u00d6\u00d8-\u00f6\u00f8-\u024f\u1e00-\u1eff"
NAME_RE = re.compile(rf"^[{_LETTER}]+(?:[ \-'’.]+[{_LETTER}]+)*[.'’]?(?: \(.+\))?$")


def a_name(name: str) -> bool:
    """Whether this can be a player's name as the game prints one: letters, a space, an apostrophe, a hyphen or a stop, and a capital at the front and in the last word ("R van der Merwe", "H ur-Rehman"; every one of the
    owner's 3,502 names is). "I Broa#", "e Topley", "T S arkar" and "M Broad X McDonald" are what a damaged file makes of a name."""
    words = [w.strip(".") for w in re.sub(r" \(.+\)$", "", name).split()]
    if any(len(w) == 1 and any(len(x) > 1 for x in words[:i]) for i, w in enumerate(words)):              # (an initial after a surname)
        return False
    last = re.sub(r" \(.+\)$", "", name).split()[-1:]
    return bool(NAME_RE.match(name)) and name[:1].isupper() and (last != [last[0].lower()] or bool(re.search(r"['’\-]", last[0])))        # ("S v'ensburg")


def alike(a: str, b: str) -> bool:
    """The same name but for one letter (changed, lost or added), or for anything that isn't a letter."""
    a, b = (re.sub(r"[^a-z]", "", x.lower()) for x in (a, b))
    if a == b:
        return bool(a)
    if min(len(a), len(b)) < 3 or abs(len(a) - len(b)) > 1:
        return False
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return a[i + 1:] == b[i + 1:] or a[i + 1:] == b[i:] or a[i:] == b[i + 1:]


WINNER_RE = re.compile(r"^(?P<who>.+?)(?P<rest>\s+(?:won|win|beat)\b.*)$", re.I)


def respell(match: Match, was: str, now: str) -> None:
    """The side printed `was` called `now` everywhere on the card."""
    match.team1, match.team2 = (now if t == was else t for t in (match.team1, match.team2))
    for inn in match.innings + match.super_overs:
        inn.team, inn.bowling_team = (now if t == was else t for t in (inn.team, inn.bowling_team))
    match.winner = now if match.winner == was else match.winner
    if (m := WINNER_RE.match(match.result)) and m["who"].strip() == was:
        match.result_line = match.result_line or match.result
        match.result = now + m["rest"]


def _one_spelling(match: Match) -> None:
    """A side is named at the top of the card, over each of its innings and, if it won, in the result. Where one of them is a letter out (a
    damaged file), the side gets the spelling most of them have: "Welsh aolves" over an innings was a side of its own, with eleven players who then
    split every real Welsh Wolves player in two on every other card. Level (one each): the top's, and `either` keeps the other, for the career's
    other cards to settle (loader.settled)."""
    if not match.team1 or not match.team2 or alike(match.team1, match.team2):
        return
    won = WINNER_RE.match(match.result)
    for name, other in ((match.team1, match.team2), (match.team2, match.team1)):
        said = [name] + [i.team for i in match.innings + match.super_overs] + ([won["who"].strip()] if won else [])
        votes: dict[str, int] = {}
        for x in said:
            if x == name or (x != other and alike(x, name) and not alike(x, other)):
                votes[x] = votes.get(x, 0) + 1
        if len(votes) < 2:
            continue
        best = max(votes, key=lambda x: votes[x])         # (level: the first said, the top of the card)
        for x in votes:
            if x != best:
                respell(match, x, best)
                match.corrections.append(f"{best} is printed \"{x}\" in one place on this card and \"{best}\" in {'another' if votes[best] == 1 else f'{votes[best]} others'}: "
                                         f"one side, counted as {best}")
        level = [x for x in votes if x != best and votes[x] == votes[best]]
        if level:
            match.either = (best, level[0])
        count: dict[str, int] = {}
        for inn in match.innings:                          # (its 1st and 2nd innings counted again, now that they're one side's)
            count[inn.team] = inn.team_innings = count.get(inn.team, 0) + 1


def parse_scorecard(text: str, source: str = "") -> Match:
    text = plain_text(text)
    norm = re.sub(r"\s+", " ", text).strip().lower()
    if not norm:
        raise ScorecardError("empty file")
    match = Match(match_id=hashlib.sha1(norm.encode()).hexdigest()[:12], source=source)
    lines = text.split("\n")

    header: list[str] = []
    cur: Innings | None = None
    section = "header"  # header | batting | bowling | fow | footer
    bat_cols: list[str] = []
    bowl_cols: list[str] = []
    pos = rules = 0

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if RULE_RE.match(line):
            # a row of *** after the innings closes it; the batting "----"
            # rules are ignored.
            if line.startswith("*") and section in ("bowling", "fow"):
                section = "footer"
            rules += section == "batting"          # (one under the column names, one after the last batter)
            continue

        so = SUPER_OVER_RE.match(line)
        if so and not TOTAL_RE.match(line):
            cur = Innings(team=so.group("team").strip(), number=0, team_innings=0)
            match.super_overs.append(cur)
            bat_cols = _header_cols(so.group("rest"), BAT_COLS)
            section, pos, rules = "batting", 0, 0
            continue

        im = INNINGS_RE.match(line)
        if im and not TOTAL_RE.match(line):
            team = im.group("team").strip()
            prior = sum(1 for x in match.innings if x.team == team)
            cur = Innings(team=team, number=len(match.innings) + 1, team_innings=prior + 1,
                          listed=len(match.innings) + 1)
            cur.follow_on = "follow" in im.group("rest").lower()
            match.innings.append(cur)
            bat_cols = _header_cols(im.group("rest"), BAT_COLS)
            section, pos, rules = "batting", 0, 0
            continue

        if section == "header":
            header.append(line)
            continue

        if cur is not None and section in ("batting", "bowling", "fow", "footer"):
            if EXTRAS_RE.match(line):
                _extras(line, cur)
                continue
            if TOTAL_RE.match(line):
                _total(line, cur)
                section = "after_total"
                continue
            if FOW_RE.match(line):
                section = "fow"
                cur.fow.extend((int(a), int(b)) for a, b in FOW_PAIR_RE.findall(line))
                continue

        hdr = _header_cols(line, BOWL_COLS)
        if ("o" in hdr or "balls" in hdr) and "w" in hdr and not re.search(r"\d", line):
            section, bowl_cols = "bowling", hdr
            continue

        if section == "batting" and cur is not None:
            pos += 1
            if (e := _batting_row(line, bat_cols, pos)) is not None:
                cur.batting.append(e)
                if rules > 1:
                    match.unread.append(f"{line} (below the line that closes the batting)")
            else:
                pos -= 1
                match.unread.append(line)
        elif section == "bowling" and cur is not None:
            if (b := _bowling_row(line, bowl_cols)) is not None:
                cur.bowling.append(b)
            else:
                match.unread.append(line)
        elif section == "fow" and cur is not None and FOW_PAIR_RE.match(line):
            cur.fow.extend((int(a), int(b)) for a, b in FOW_PAIR_RE.findall(line))
        elif section in ("footer", "after_total", "fow"):
            if pm := POTM_RE.match(line):
                match.player_of_match = pm.group("name").strip()
            elif RESULT_RE.search(line) and not match.result:
                match.result = line
            else:
                match.unread.append(line)

    if not match.innings:
        raise ScorecardError("no innings found - is this a Cricket Captain scorecard?")

    # ---- header: "A v B" then "<title> - <date>" ----
    for h in header:
        if not match.team1 and (tm := TEAMS_RE.match(h)):
            match.team1, match.team2 = tm.group("a").strip(), tm.group("b").strip()
        elif match.team1 and not match.title:
            title, _, when = h.rpartition(" - ")
            if title and parse_date(when):
                match.title, match.date = title.strip(), parse_date(when)
            else:
                match.title, match.date = h, parse_date(h)
        else:              # (more than the two lines a card opens with: most likely an innings whose heading was lost, all its batters with it)
            match.unread.append(h)
    if not match.team1:
        match.missing.append("the line naming the two sides is missing: they're taken from the innings, and nothing says who was at home")
        seen = list(dict.fromkeys(i.team for i in match.innings))
        match.team1, match.team2 = seen[0], (seen[1] if len(seen) > 1 else "")
    if not match.title or match.date is None:
        match.missing.append("the line with the competition and the date is missing or can't be read")
    if match.date is None:
        match.date = parse_date(source)
    if sm := SERIES_RE.match(match.title):
        match.series_match_no, match.series_length = int(sm.group("no")), int(sm.group("of"))
    elif sm := INTL_NO_RE.match(match.title):
        match.series_match_no = 1 if sm.group("only") else int(sm.group("no"))

    _one_spelling(match)
    teams = [match.team1, match.team2]
    for inn in match.innings + match.super_overs:
        inn.bowling_team = next((t for t in teams if t and t != inn.team), "")
    for inn in match.innings:
        _assign_bowlers(inn)
    _assign_fielders(match)

    match.__dict__.update(parse_result(match.result, teams))
    _fix_follow_on(match)
    _check_margin(match)
    _correct(match)
    if validate_match(match):   # still doesn't add up: the site's best fair guess, noted (your answers, 26 November)
        import copy
        match.before_guess = copy.deepcopy(match)
        match.guesses = fair_fix(match)
    return match


CREDITED = ("caught", "bowled", "lbw", "stumped", "hit wicket")   # dismissals the bowler gets the wicket for
NOT_PRINTED = "out, how not printed"
RUN_OUTS = ("run out", "timed out", "obstructing", "retired out")


def _correct(match: Match) -> None:
    """Put right two mistakes the game makes in its own scorecards, only where the card itself proves the answer;
    each is noted in match.corrections (listed on the data check page) and the card then adds up.

    1. **A batter reprinted "retired hurt".** A batter who retired hurt in his 1st innings is sometimes printed
       "retired hurt" again in the 2nd, while the total, the fall of wickets and the bowlers' figures all count him
       out. When exactly one batter in the innings is printed retired hurt, the total, the fall of wickets and the
       bowlers' wickets (with the run-outs) all count one wicket more than the batting card's dismissals, and exactly
       one bowler has one wicket more than the batting card credits them with (every other bowler matching), the
       batter counts as out to that bowler, how not printed.
    2. **No-balls or wides left off the bowlers.** When the bowlers' runs (with the byes, leg-byes and penalties) fall
       short of the total by exactly the innings' no-balls, or exactly its wides, those runs are recorded as not
       charged to any bowler; no bowler is given runs he may not have conceded."""
    from .stats import poss      # (here, not at the top: the statistics read the competitions, which read this)
    for inn in match.innings:
        where = f"{inn.team} innings {inn.team_innings}"
        batted = [b for b in inn.batting if b.did_bat]
        hurt = [b for b in batted if b.how_out == "retired hurt" and b.not_out]
        outs = sum(1 for b in batted if not b.not_out)
        run_outs = sum(b.how_out in RUN_OUTS for b in batted)
        if (len(hurt) == 1 and inn.bowling and outs + 1 == inn.wickets and len(inn.fow) == inn.wickets
                and sum(w.wickets for w in inn.bowling) + run_outs == inn.wickets):
            credited: dict[str, int] = {}
            for b in batted:
                if not b.not_out and b.how_out in CREDITED and b.bowler:
                    credited[b.bowler] = credited.get(b.bowler, 0) + 1
            gap = {w.player: w.wickets - credited.get(w.player, 0) for w in inn.bowling}
            ones = [p for p, v in gap.items() if v == 1]
            if len(ones) == 1 and all(v == 0 for p, v in gap.items() if p != ones[0]) and set(credited) <= set(gap):
                who = ones[0]
                b = hurt[0]
                b.not_out, b.how_out, b.bowler = False, NOT_PRINTED, who
                match.corrections.append(
                    f"{where}: {b.player} is printed retired hurt, but the total, the fall of wickets and the bowlers' "
                    f"figures all count them out, and {who} has one wicket more than the batting card credits them "
                    f"with: counted out to {who}, how not printed")
        if inn.bowling:
            short = inn.total - (sum(w.runs for w in inn.bowling) + inn.byes + inn.leg_byes + inn.penalties)
            if short > 0:
                nb, wd = short == inn.no_balls, short == inn.wides
                kind = "no-ball or wide" if nb and wd else "no-ball" if nb else "wide" if wd else ""
                if kind:
                    inn.uncharged, inn.uncharged_kind = short, kind
                    match.corrections.append(
                        f"{where}: {poss(inn.bowling_team)} bowlers' runs add up to "
                        f"{inn.total - short - inn.byes - inn.leg_byes - inn.penalties}, {short} short of what they "
                        f"conceded: exactly the innings' {kind} runs, which the game "
                        f"left off every bowler's figures. Recorded as {short} {kind} run{'s' if short != 1 else ''} "
                        f"not charged to any bowler; every bowler's figures stay as printed")


def _share(gap: int, weights: list[int], floor: list[int] | None = None) -> list[int]:
    """`gap` (more or fewer) shared out in proportion to `weights` (equal shares when they're all 0), whole numbers that
    add up exactly (the largest remainders get the odd ones); with `floor`, no share takes a value below 0."""
    n = len(weights)
    if not n or not gap:
        return [0] * n
    w = [max(x, 0) for x in weights]
    tot = sum(w) or n
    w = w if sum(w) else [1] * n
    raw = [gap * x / tot for x in w]
    out = [int(r) for r in raw]                                  # toward 0
    left = gap - sum(out)
    step = 1 if left > 0 else -1
    order = sorted(range(n), key=lambda i: -abs(raw[i] - out[i]))
    for i in order[:abs(left)]:
        out[i] += step
    if floor is not None:                                        # never below 0: move what's left onto the others
        for _ in range(n * 4):
            under = [i for i in range(n) if floor[i] + out[i] < 0]
            if not under:
                break
            for i in under:
                extra = floor[i] + out[i]
                out[i] -= extra
                room = [j for j in range(n) if j != i and floor[j] + out[j] > 0]
                if not room:
                    break
                out[max(room, key=lambda j: floor[j] + out[j])] += extra
    return out


def fair_fix(match: Match) -> list[str]:
    """The site's best fair guess for a scorecard whose numbers don't add up and which the card itself can't settle
    (your answers of 26 November: "if it can't be fixed just fix it somehow"). Each gap is closed the closest fair
    way the card allows, so the totals always add up; each is noted (shown quietly on that match's page):

    1. **Batting runs and extras short of (or over) the total:** the printed total stands (the fall of wickets and the
       bowlers back it); the difference is put in the extras (never below 0).
    2. **Bowlers' runs short of (or over) the total:** the runs no bowler is charged with are shared between that
       innings' bowlers by the balls each bowled (an over-charge taken back the same way, never below 0).
    3. **Bowlers' balls not making the innings' balls:** the difference shared the same way.
    4. **Bowlers' wickets not matching the wickets that fell:** when the batting card's dismissals (with the run-outs)
       make the wickets that fell, each bowler is given the wickets the batting card credits him with."""
    from .stats import signed_num         # (not at the top: stats reads competitions, which reads this file)
    notes: list[str] = []
    for inn in match.innings:
        where = f"{inn.team} innings {inn.team_innings}"
        batted = [b for b in inn.batting if b.did_bat]
        bat = sum(b.runs for b in batted)
        parts = inn.byes + inn.leg_byes + inn.wides + inn.no_balls + inn.penalties
        if bat + inn.extras != inn.total and inn.total - bat >= 0 and (not parts or parts == inn.total - bat):
            was = inn.extras        # (an itemised breakdown that says otherwise: left as it is, and still noted)
            inn.extras = inn.total - bat
            notes.append(f"{where}: the batters' runs and the extras made {bat + was}, not the total of {inn.total}; "
                         f"the extras put at {inn.extras} (were {was}) so they do")
        if not inn.bowling:
            continue
        balls = [w.balls for w in inn.bowling]
        gap = inn.total - (sum(w.runs for w in inn.bowling) + inn.byes + inn.leg_byes + inn.penalties + inn.uncharged)
        if gap:
            add = _share(gap, balls, [w.runs for w in inn.bowling])
            for w, a in zip(inn.bowling, add):
                w.runs += a
            what = ", ".join(f"{w.player} {signed_num(a)}" for w, a in zip(inn.bowling, add) if a)
            notes.append(f"{where}: {abs(gap)} run{'s' if abs(gap) != 1 else ''} "
                         f"{'no bowler was charged with' if gap > 0 else 'too many charged to the bowlers'}, shared "
                         f"between the bowlers by balls bowled ({what})")
        bgap = inn.balls - sum(balls)
        if bgap and inn.balls:
            add = _share(bgap, balls, balls)
            for w, a in zip(inn.bowling, add):
                w.balls += a
            what = ", ".join(f"{w.player} {signed_num(a)}" for w, a in zip(inn.bowling, add) if a)
            notes.append(f"{where}: the bowlers' balls made {sum(balls)}, not the innings' {inn.balls}; the "
                         f"difference shared by balls bowled ({what} ball{'s' if abs(bgap) != 1 else ''})")
        run_outs = sum(b.how_out in RUN_OUTS for b in batted)
        if sum(w.wickets for w in inn.bowling) + run_outs != inn.wickets:
            credited: dict[str, int] = {}
            for b in batted:
                if not b.not_out and b.how_out in CREDITED and b.bowler:
                    credited[b.bowler] = credited.get(b.bowler, 0) + 1
            names = {w.player for w in inn.bowling}
            if sum(credited.values()) + run_outs == inn.wickets and set(credited) <= names:
                changed = [f"{w.player} {w.wickets}→{credited.get(w.player, 0)}" for w in inn.bowling
                           if w.wickets != credited.get(w.player, 0)]
                for w in inn.bowling:
                    w.wickets = credited.get(w.player, 0)
                notes.append(f"{where}: the bowlers' wickets didn't match the wickets that fell; each bowler given the "
                             f"wickets the batting card credits them with ({', '.join(changed)})")
    return notes


def _check_margin(match: Match) -> None:
    """A margin the scores don't give is a rain-affected result: the game prints the official margin by the rain
    rule (DLS) without saying so.  "India won by 127 runs" for 377 v 200 all out is one: England's chase was cut
    to 40 overs (no bowler had more than 8), so their target was revised.  The printed margin is the result in the
    record books, so it's kept; the note says why it differs from the totals."""
    if match.result_type != "win" or not match.innings or re.search(r"d/?l|dls|revised|target", match.result, re.I):
        return
    # only a game of one innings each can be decided by the rain rule: a two-innings (first-class) match has none, so
    # a margin its totals don't give is a mistake on the card, listed as a problem (found by the deep test's planted
    # mistakes on the owner's cards, 2 December: a wrong Test margin was read as a rain-rule one)
    if len(match.innings) > 2 or match.innings_win:
        return
    agg: dict[str, int] = {}
    for inn in match.innings:
        agg[inn.team] = agg.get(inn.team, 0) + inn.total
    loser = next((t for t in (match.team1, match.team2) if t != match.winner), "")
    if match.margin_runs is not None and match.winner in agg and loser in agg:
        diff = agg[match.winner] - agg[loser]
        if diff != match.margin_runs:
            match.margin_note = (f"Rain-affected: won by {match.margin_runs} run{'s' * (match.margin_runs != 1)} by the "
                                 f"rain rule (DLS); {_apart(agg, match.winner, loser)}.")


def bowled_out(inn: Innings) -> bool:
    """Bowled out: ten wickets down, or nobody left to come in.  The game prints "(9 wkts, …)" when a batter retired
    hurt and couldn't come back, but with one batter not out and nobody else to bat the innings is over: that's all
    out, not a declaration (a side declaring at 9 down has two batters not out)."""
    if inn.all_out or inn.wickets >= 10:
        return True
    left = sum(1 for b in inn.batting if b.how_out in ("not out", "dnb"))  # still able to bat
    return bool(inn.batting) and left < 2


def _fix_follow_on(match: Match) -> None:
    """Put the innings in the order they were batted.

    The game lists a four-innings match in team order (A, B, A, B) even when
    B followed on, so the order in the file is then A, B, A, B although the
    batting order was A, B, B, A.  The result settles it: a side that wins
    "by N wickets" batted last, a side that loses "by N runs" batted last.
    In a draw the side batting last wasn't bowled out and didn't pass the
    other side's runs (it would have won), and in a tie it was bowled out
    level; when only A could have batted last, B followed on.  (Found by the
    deep check, 19 December: eight drawn games on the owner's save where the
    side following on declared its second innings were kept in the printed
    order, so the declaration, the fourth innings and the chase went to the
    wrong side.)"""
    inns = match.innings
    if len(inns) != 4 or inns[0].team != inns[2].team or inns[1].team == inns[0].team:
        return
    a1, b1, a2, b2 = inns
    if a1.total - b1.total < 150:  # too small a lead to enforce the follow-on
        return
    last = None
    if match.result_type == "win" and match.margin_wickets is not None:
        last = match.winner
    elif match.result_type == "win" and match.margin_runs is not None:
        last = b1.team if match.winner == a1.team else a1.team
    else:       # a draw, a tie, or a drawn final somebody "won on higher run-rate" (no margin: read as a win, it had kept the printed order until 25 December)
        a_runs, b_runs = a1.total + a2.total, b1.total + b2.total
        tied = match.result_type == "tie" or match.result_type == "win" and a_runs == b_runs and (bowled_out(a2) or bowled_out(b2))

        def could_bat_last(runs: int, other: int, inn: Innings) -> bool:
            if tied:
                return runs == other and bowled_out(inn)
            return runs <= other and not bowled_out(inn)
        if could_bat_last(a_runs, b_runs, a2) and not could_bat_last(b_runs, a_runs, b2):
            last = a1.team
    if last == a1.team:
        b2.follow_on = True
        match.innings = [a1, b1, b2, a2]
        for i, inn in enumerate(match.innings, 1):
            inn.number = i
