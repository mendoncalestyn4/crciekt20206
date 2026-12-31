"""The deep check's random careers (design/DEEP_CHECK_PLAN.md, check 30): whole made-up careers, written as the game
writes its scorecards, line for line (the same columns, the same words, the same file names), played ball by ball so
every card adds up. Each seed gives a different career: its own countries, leagues and domestic competitions in every
format (Tests, ODIs, T20Is, first-class, one-day, T20, the Hundred), series and tournaments with knockouts, and the
rare things on purpose: ties and super overs (a tied super over too), rain cutting a chase short or ending a game,
games abandoned without a ball, follow-ons won, lost and drawn, declarations, innings wins, a batter retiring hurt
(a side all out at nine down), one-wicket and one-run finishes, two players printed alike in one side, a name in two
sides of one competition, players moving sides, long and odd team names (an apostrophe, an ampersand, more than 40
letters), a drawn final settled on run rate.

Only what the game itself prints is made (it never prints byes, leg-byes, hit wicket and the like; --beyond adds them,
for the parser's sake). The cards are the deep check's own: no code is shared with the site.

    python -I tools/deepcheck/makecareer.py --seed 7 --out <dir> [--years 3] [--scale 1.0] [--beyond]

Writes the cards into <dir> (saved times in the order the games were played, as the game saves them) and
<dir>/../<name>.json: the career's own facts (matches, my teams) for the checks that follow."""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
STARS = "*" * 60
DASH = "-" * 60

#: seeds with a third of the innings gone wild (deep checks 8 and 45): what happens once in thousands of games, on every page of a small career
WILD_SEEDS = range(68000, 69000)
EDGE_SEEDS = range(67000, 68000)         # (careers whose series and seasons lie across the year's edges: 31 December and 1 January, 31 March and 1 April, 28 and 29 February)
EDGE = False
LONG_SEEDS = range(66900, 67000)         # (careers where nearly everybody has the longest name a card has room for, some of the widest letters, a few the shortest: deep check 48)
LONG = False
HALF_SEEDS = range(69000, 70000)         # (careers where every seventh match is given up after its first innings, so one side never bats: 31 December)


def edge(rnd: random.Random, y: int, d: date, back: int) -> date:
    """For one of those careers: a start a few days before one of the edges instead of `d`."""
    if not EDGE:
        return d
    at = rnd.choice([date(y, 4, 1), date(y, 4, 1), date(y, 12, 31) + timedelta(days=1), date(y, 12, 31) + timedelta(days=1), date(y, 3, 1), date(y, 1, 1)])
    return max(date(y, 1, 1), at - timedelta(days=rnd.randint(0, back)))
WILD = False
#: mood -> (wickets, boundaries, dot balls) against the usual; "nothing": not a run is made; "star": one bowler takes them all; "ro": every one of them run out; "tail": nine down for next to nothing, then a last stand
MOODS = {"nothing": (14, 0, 1), "collapse": (9, .4, 1.4), "carnage": (.3, 3.4, .4), "stuck": (.45, .1, 6), "star": (2.2, 1, 1), "ro": (1.6, 1, 1), "tail": (12, .6, 1.2)}

# ------------------------------------------------------------------ formats


@dataclass(frozen=True)
class Fmt:
    name: str
    multi: bool = False
    days: int = 0
    balls: int = 0          # a side's balls in a limited-overs game
    per_bowler: int = 0     # most balls one bowler may bowl
    second: str = "M"       # maidens or dots in the bowling figures
    unit: str = "O"         # overs, or balls (the Hundred)
    follow: int = 0         # the lead that lets a side make the other follow on
    p_out: float = 0.0      # chance of a wicket each ball (an even contest)
    runs: tuple = ()        # chances of 0, 1, 2, 3, 4, 6 off a ball


FORMATS = {
    "Test": Fmt("Test", multi=True, days=5, follow=200, p_out=1 / 64, runs=(.69, .17, .04, .007, .085, .008)),
    "FC": Fmt("FC", multi=True, days=4, follow=150, p_out=1 / 58, runs=(.68, .18, .04, .007, .085, .008)),
    "FC3": Fmt("FC3", multi=True, days=3, follow=150, p_out=1 / 55, runs=(.67, .18, .045, .007, .09, .008)),
    "ODI": Fmt("ODI", balls=300, per_bowler=60, p_out=1 / 33, runs=(.50, .32, .06, .006, .09, .024)),
    "T20": Fmt("T20", balls=120, per_bowler=24, second="D", p_out=1 / 19, runs=(.36, .36, .08, .005, .13, .065)),
    "Hundred": Fmt("Hundred", balls=100, per_bowler=20, second="D", unit="B", p_out=1 / 18,
                   runs=(.36, .35, .08, .005, .135, .07)),
}

# ------------------------------------------------------------------ names

INITIALS = "AABBCDDEFGHHIJJKKLMMNOPRRSSSTTUVWYZ"
SURNAMES = """Smith Jones Taylor Brown Williams Wilson Johnson Davies Robinson Wright Thompson Evans Walker White Roberts
Green Hall Wood Jackson Clarke Patel Sharma Singh Kumar Gupta Iyer Rao Reddy Nair Menon Pillai Desai Mehta Joshi
Kulkarni Chauhan Yadav Pandey Mishra Tiwari Khan Ahmed Ali Hussain Shah Malik Iqbal Raza Akhtar Butt Qureshi Afridi
Babar Rizwan Fernando Perera Silva Mendis Jayasuriya Dissanayake Bandara Herath Rahman Islam Hossain Chowdhury
Uddin Sarkar Mohammad Zadran Rashid Nabi Shinwari Stirling Tector Campher Dockrell Mire Raza Masakadza Ervine Burl
Taylor Holder Pooran Hope Joseph Roach Chase Lewis Gayle Russell Narine Bravo Pollard Hetmyer King McCoy Boult
Southee Williamson Latham Conway Mitchell Santner Henry Ferguson Neesham Phillips Rabada Ngidi Nortje Markram Bavuma
Elgar Maharaj Jansen Klaasen Miller Pretorius Steyn Cummins Starc Hazlewood Lyon Smith Warner Labuschagne Head Khawaja
Carey Marsh Green Zampa Agar Maxwell Finch Root Stokes Broad Anderson Wood Archer Bairstow Buttler Moeen Rashid Leach
Pope Crawley Duckett Brook Foakes Robinson Potts Tongue Atkinson Bashir Hartley Jacks Salt Livingstone Curran Topley
Ahuja Bose Chakraborty Dutta Ghosh Mukherjee Sen Banerjee Das Saha Paul Roy Thakur Patil Jadhav Pawar Shinde Gaikwad
Bhatt Vyas Trivedi Dave Parikh Shukla Dubey Saxena Agarwal Bansal Goyal Jain Kapoor Khanna Malhotra Arora Chopra Bedi
Gill Sidhu Dhillon Sandhu Grewal Bajwa Randhawa Cheema Virk Toor Brar Mann Sohal Bhullar Atwal""".split()
ODD_SURNAMES = ["O'Brien", "O'Rourke", "de Villiers", "van Wyk", "van der Merwe", "du Plessis", "Smith-Jones",
                "McDonald", "D'Souza", "Ul-Haq", "de Kock", "ten Doeschate", "MacLeod", "D'Arcy", "le Roux"]
LONG_SURNAMES = ["van der Merwe", "ten Doeschate", "de Grandhomme", "O'Shaughnessy", "Smith-Wallace", "McMahon-Woods", "Wommamowmmwow", "Krishnamurthy", "Karunathilaka", "Wickramaratne",
                 "Chattopadhyay", "Bhattacharjee", "Satyanarayana", "Venkataraman", "Vaidyanathan", "Gopalakrishna", "Abeywickreme", "Wijewickreme", "Siriwardhana", "Mukhopadhyay", "Higginbottom",
                 "Throckmorton", "Shuttleworth", "Wolstenholme", "Featherstone", "Cholmondeley", "Fitzwilliams", "Brathwaite-Jo", "Labuschagne", "Ramakrishnan", "Weerasinghege", "Mwamwenda-Mom",
                 "Papanastasiou", "Oluwasegunfun", "Radhakrishnan", "Subramaniam", "Thiruvengadam", "Jayawardenage", "Samaraweerage", "Kumarasiriwan", "Hettiarachchi", "Liyanaarachch", "Wanigamuniage",
                 "McCullough-Bo", "MacGillivray", "Featherstonh", "Butterworthe", "Hollingsworth", "Knatchbull-Wo", "Van Bouwmeest", "Swammerdammer", "Mwalimwangwe", "Mommsen-Wommm", "Wimmeramommaw"]
SHORT_SURNAMES = ["Vo", "Li", "Oz", "Ng", "Jo", "Il", "Fi"]


def make_name(rnd: random.Random, taken: set) -> str:
    for _ in range(2000 if LONG else 200):
        sur = rnd.choice(ODD_SURNAMES) if rnd.random() < .06 else rnd.choice(SURNAMES)
        if LONG:
            sur = rnd.choice(SHORT_SURNAMES if rnd.random() < .08 else LONG_SURNAMES)
        n = f"{rnd.choice(INITIALS)} {sur}"
        if len(n) <= 15 and n not in taken:
            taken.add(n)
            return n
    if LONG:                                                    # (every pair of an initial and a long surname is taken: an ordinary one)
        left = [n for n in (f"{i} {x}" for x in SURNAMES + ODD_SURNAMES for i in sorted(set(INITIALS))) if len(n) <= 15 and n not in taken]
        if left:
            n = rnd.choice(left)
            taken.add(n)
            return n
    raise RuntimeError("no names left")


def surname(name: str) -> str:
    return name.split(" ", 1)[1] if " " in name else name


@dataclass
class Player:
    name: str
    bat: float
    bowl: float          # 0: doesn't bowl
    keeps: bool = False


def squad(rnd: random.Random, taken: set, n: int = 16, strength: float = 1.0) -> list[Player]:
    """Six batters, a keeper, an all-rounder or two, five bowlers, and a few more of each."""
    out = []
    kinds = ["bat"] * 6 + ["keep"] + ["all"] * 2 + ["bowl"] * 5 + ["bat", "bowl", "all", "keep"]
    for k in kinds[:n]:
        bat = {"bat": rnd.gauss(1.12, .1), "keep": rnd.gauss(.95, .1), "all": rnd.gauss(.92, .1),
               "bowl": rnd.gauss(.45, .12)}[k] * strength
        bowl = {"bat": 0.0 if rnd.random() < .7 else rnd.gauss(.8, .08), "keep": 0.0, "all": rnd.gauss(.95, .08),
                "bowl": rnd.gauss(1.05, .08)}[k] * (strength ** .5)
        out.append(Player(make_name(rnd, taken), max(.25, bat), max(0.0, bowl), keeps=(k == "keep")))
    return out


def pick_xi(rnd: random.Random, sq: list[Player]) -> list[Player]:
    """Eleven in batting order: the best six batters, a keeper, the all-rounders, the best bowlers."""
    keepers = [p for p in sq if p.keeps]
    keeper = max(keepers, key=lambda p: p.bat + rnd.random() * .2) if keepers else None
    rest = [p for p in sq if p is not keeper]
    bowlers = sorted([p for p in rest if p.bowl >= .85], key=lambda p: -(p.bowl + rnd.random() * .15))[:5]
    batters = sorted([p for p in rest if p not in bowlers], key=lambda p: -(p.bat + rnd.random() * .25))
    need = 11 - len(bowlers) - (1 if keeper else 0)
    xi_bat = batters[:need]
    order = sorted(xi_bat, key=lambda p: -(p.bat + rnd.random() * .3))
    tail = sorted(bowlers, key=lambda p: -(p.bat + rnd.random() * .2))
    xi = order[:5] + ([keeper] if keeper else []) + order[5:] + tail
    return xi[:11]

# ------------------------------------------------------------------ playing


@dataclass
class Bat:
    p: Player
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    how: str = ""        # "" did not bat; "not out"; the dismissal
    batted: bool = False


@dataclass
class Bowl:
    p: Player
    balls: int = 0
    runs: int = 0
    wkts: int = 0
    maidens: int = 0
    dots: int = 0


@dataclass
class Inn:
    team: str
    label: str
    bat: list
    bowl: list
    total: int = 0
    wkts: int = 0
    balls: int = 0
    nb: int = 0
    w: int = 0
    b: int = 0
    lb: int = 0
    p: int = 0
    fow: list = field(default_factory=list)
    all_out: bool = False      # printed "all out" (ten down)
    ended: str = ""            # how it ended: "out", "target", "balls", "declared", "time", "rain"


def bowler_order(rnd: random.Random, xi: list[Player]) -> list[Player]:
    b = sorted([p for p in xi if p.bowl > 0], key=lambda p: -(p.bowl + rnd.random() * .1))
    return b[:6] if len(b) >= 5 else (b + sorted([p for p in xi if p.bowl == 0 and not p.keeps],
                                                  key=lambda p: rnd.random()))[:5]


def play(rnd: random.Random, f: Fmt, team: str, label: str, xi: list[Player], field_xi: list[Player], *,
         target: int | None = None, max_balls: int | None = None, time_left: int | None = None,
         declare_at: int | None = None, beyond: bool = False, hurt: bool = False, tie_on: bool = False,
         super_over: bool = False) -> Inn:
    """One innings, ball by ball. `target`: stop when reached; `max_balls`: the side's balls (limited overs, or the
    six of a super over); `time_left`: balls left in the game (first-class); `declare_at`: declare once past it."""
    bat = [Bat(p) for p in xi]
    bowlers = [Bowl(p) for p in bowler_order(rnd, field_xi)]
    inn = Inn(team, label, bat, bowlers)
    keeper = next((p for p in field_xi if p.keeps), field_xi[0])
    on, off, nxt = 0, 1, 2
    bat[0].batted = bat[1].batted = True
    hurt_at = rnd.randrange(30, 400) if hurt else -1
    gone = 0                      # batters out or retired
    limit = max_balls if max_balls is not None else (f.balls or None)
    wkt_limit = 2 if super_over else 10
    per = f.per_bowler if not super_over else 6
    set_size = 5 if f.name == "Hundred" else 6
    last = None
    legal_total = 0
    mood = rnd.choice(sorted(MOODS)) if WILD and not super_over and rnd.random() < .35 else ""
    star = max(bowlers, key=lambda b: b.p.bowl)
    while True:
        # a new over (or a set of five or ten in the Hundred)
        options = [b for b in bowlers if b is not last and (not per or b.balls + set_size <= per or super_over)]
        if not options:
            options = [b for b in bowlers if not per or b.balls < per] or bowlers
        weights = [b.p.bowl ** 3 + .05 for b in options]
        bw = rnd.choices(options, weights)[0]
        if mood == "star" and star in options:
            bw = star
        spell = set_size * (2 if f.name == "Hundred" and rnd.random() < .5 and (not per or bw.balls + 10 <= per)
                            else 1)
        last = bw
        given_this_over = 0
        legal = 0
        while legal < spell:
            if limit is not None and inn.balls >= limit:
                break
            if time_left is not None and legal_total >= time_left:
                break
            b = bat[on]
            # extras that aren't balls (never the winning run off somebody who hasn't bowled a ball yet: the game prints nobody with 0 balls, 0 of the owner's 69,159 lines)
            r = rnd.random() if bw.balls or target is None or inn.total + 1 < target else 1.0
            if r < (.02 if not f.multi else .007):
                inn.w += 1
                inn.total += 1
                bw.runs += 1
                given_this_over += 1
                if target is not None and inn.total >= target:
                    inn.ended = "target"
                    return finish(inn, bw, given_this_over, legal, set_size)
                continue
            if r < (.026 if not f.multi else .011):
                inn.nb += 1
                inn.total += 1
                bw.runs += 1
                given_this_over += 1
                if target is not None and inn.total >= target:
                    inn.ended = "target"
                    return finish(inn, bw, given_this_over, legal, set_size)
                continue
            legal += 1
            legal_total += 1
            inn.balls += 1
            bw.balls += 1
            b.balls += 1
            if inn.balls == hurt_at and nxt <= 10 and gone < 9:
                b.how = "rtrd ht"                  # retired hurt: not out, never back
                gone += 1
                bat[nxt].batted = True
                on, nxt = nxt, nxt + 1
                continue
            if beyond and rnd.random() < .006:     # a bye or leg-bye (the game never prints them)
                k = rnd.choice(["b", "lb"])
                setattr(inn, k, getattr(inn, k) + 1)
                inn.total += 1
                if target is not None and inn.total >= target:
                    inn.ended = "target"
                    return finish(inn, bw, given_this_over, legal, set_size)
                continue
            m = b.p.bat / max(bw.p.bowl, .5)
            death = 1.25 if (limit and inn.balls > limit * .8) else 1.0
            p_out = f.p_out / m ** 1.1 * (1.15 if death > 1 else 1)
            if super_over:
                p_out *= 2.2
            p0, p1, p2, p3, p4, p6 = f.runs
            p4, p6 = p4 * m * death, p6 * m ** 1.5 * death
            p0 = p0 / m ** .5
            if mood in ("carnage", "stuck", "tail") and inn.total > (900 if f.multi else 420 if f.balls == 300 else 320):
                mood = ""                      # (as far as anybody ever went)
            if mood:
                w_, b_, d_ = MOODS[mood] if mood != "tail" or gone < 9 else (.12, 1.6, 1)
                p_out, p4, p6, p0 = min(.6, p_out * (w_ if mood != "star" or bw is star else 0)), p4 * b_, p6 * b_, p0 * d_
                if mood == "nothing":
                    p1 = p2 = p3 = 0
            need = None if target is None else target - inn.total
            last_ball = limit is not None and inn.balls == limit
            if tie_on and last_ball and need is not None and need - 1 in (0, 1, 2, 3, 4, 6):
                out_ = False
                runs = need - 1
            else:
                out_ = rnd.random() < p_out
                runs = rnd.choices([0, 1, 2, 3, 4, 6], [p0, p1, p2, p3, p4, p6])[0]
            if out_:
                bw.dots += 1
                kind = rnd.choices(["c", "b", "lbw", "ro", "st", "cb"], [.58, .16, .15, .05, .03, .03])[0] if mood != "ro" else "ro"
                bs = surname(bw.p.name)
                if kind == "ro":
                    b.how = "run out"
                else:
                    bw.wkts += 1
                    if kind == "c":
                        f_ = rnd.choices(field_xi, [2.2 if p.keeps else (0 if p is bw.p else 1) for p in field_xi])[0]
                        b.how = f"c {surname(f_.name)} b {bs}"
                    elif kind == "cb":
                        b.how = f"c & b {bs}"
                    elif kind == "st":
                        b.how = f"st {surname(keeper.name)} b {bs}"
                    elif kind == "lbw":
                        b.how = f"lbw b {bs}"
                    else:
                        b.how = f"b {bs}"
                    if len(b.how) > 26:
                        b.how = f"b {bs}"
                inn.wkts += 1
                gone += 1
                inn.fow.append((inn.wkts, inn.total))
                if inn.wkts >= wkt_limit or nxt > 10 or gone >= 10:
                    inn.ended = "out"
                    inn.all_out = inn.wkts >= 10           # (a super over ends at two down: "2 wkts")
                    return finish(inn, bw, given_this_over, legal, set_size)
                bat[nxt].batted = True
                on, nxt = nxt, nxt + 1
            else:
                b.runs += runs
                inn.total += runs
                bw.runs += runs
                given_this_over += runs
                if runs == 0:
                    bw.dots += 1
                b.fours += runs == 4
                b.sixes += runs == 6
                if runs % 2:
                    on, off = off, on
            if target is not None and inn.total >= target:
                inn.ended = "target"
                return finish(inn, bw, given_this_over, legal, set_size)
        # end of the over
        if legal == spell and given_this_over == 0 and spell % 6 == 0:
            bw.maidens += spell // 6
        if limit is not None and inn.balls >= limit:
            inn.ended = "balls"
            return finish(inn, None, 0, 0, set_size)
        if time_left is not None and legal_total >= time_left:
            inn.ended = "time"
            return finish(inn, None, 0, 0, set_size)
        if declare_at is not None and inn.total >= declare_at and inn.wkts <= 8 and rnd.random() < .45:
            inn.ended = "declared"
            return finish(inn, None, 0, 0, set_size)
        on, off = off, on


def finish(inn: Inn, bw, given: int, legal: int, set_size: int) -> Inn:
    for b in inn.bat:
        if b.batted and not b.how:
            b.how = "not out"
    return inn

# ------------------------------------------------------------------ writing


def cell(v: int) -> str:
    return str(v) if v else "-"


def overs(balls: int) -> str:
    return f"{balls // 6}" if balls % 6 == 0 else f"{balls // 6}.{balls % 6}"


def write_innings(inn: Inn, f: Fmt) -> list[str]:
    out = [f"{inn.team + ' - ' + inn.label:<42}R    B    4s  6s", DASH]
    for b in inn.bat:
        if b.batted:
            out.append(f"{b.p.name:<16}{b.how:<26}{b.runs:<5}{b.balls:<5}{cell(b.fours):<4}{cell(b.sixes)}")
        else:
            out.append(f"{b.p.name:<16}")
    out.append(DASH)
    parts = [f"{k}{v}" for k, v in (("b", inn.b), ("lb", inn.lb), ("nb", inn.nb), ("w", inn.w), ("p", inn.p)) if v]
    extras = inn.b + inn.lb + inn.nb + inn.w + inn.p
    out.append(f"{'Extras: ' + ('(' + ','.join(parts) + ')' if parts else ''):<42}{extras}")
    wk = "all out" if inn.all_out else f"{inn.wkts} wkts"
    amount = f"{inn.balls} balls" if f.unit == "B" else f"{overs(inn.balls)} overs"
    out.append(f"{f'TOTAL: ({wk}, {amount})':<42}{inn.total}")
    out += ["", STARS, "", f"                {f.unit}      {f.second}     R      W     Econ", DASH]
    if inn.label != "Super over":
        for bw in inn.bowl:
            if bw.balls or bw.runs:
                econ = bw.runs / bw.balls * (5 if f.unit == "B" else 6) if bw.balls else 0.0       # (The Hundred: runs every five balls, as the game prints it)
                second = bw.maidens if f.second == "M" else bw.dots
                shown = str(bw.balls) if f.unit == "B" else overs(bw.balls)
                out.append(f"{bw.p.name:<16}{shown:<7}{second:<6}{bw.runs:<7}{bw.wkts:<6}{econ:.2f}")
    out += [DASH, "Fall of Wickets:"]
    if inn.label != "Super over" and inn.fow:
        cells = [f"{w}-{s}" for w, s in inn.fow]
        for i in range(0, len(cells), 5):
            line = "  ".join(cells[i:i + 5]) + "  "
            out.append(line.rstrip() if inn.fow[-1][0] == 10 and i + 5 >= len(cells) else line)
    else:
        out += ["", ""]
    out.append("")
    return out


def write_card(home: str, away: str, title: str, when: date, innings: list, f: Fmt, result: str, motm: str) -> str:
    lines = [STARS, f"{home} v {away}", f"{title} - {when.day} {MONTHS[when.month - 1]} {when.year}", STARS, ""]
    for i, inn in enumerate(innings):
        if i:
            lines += [STARS, STARS, ""]
        lines += write_innings(inn, f)
    lines += [STARS, result] + ([f"Man of the match: {motm}"] if motm else []) + [STARS]
    return "\r\n".join(lines) + "\r\n"


def abandoned_card(home: str, away: str, title: str, when: date, f: Fmt, xi: list[Player], team: str) -> str:
    """No ball bowled: the game prints one side's XI as "did not bat", nothing else."""
    inn = Inn(team, "1st Innings", [Bat(p) for p in xi], [])
    lines = [STARS, f"{home} v {away}", f"{title} - {when.day} {MONTHS[when.month - 1]} {when.year}", STARS, ""]
    lines += write_innings(inn, f)
    lines += [STARS, "Match abandoned", STARS]
    return "\r\n".join(lines) + "\r\n"

# ------------------------------------------------------------------ a match


def plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def best_of(innings: list, winner_team: str | None) -> str:
    score: dict = {}
    for inn in innings:
        for b in inn.bat:
            score[(inn.team, b.p.name)] = score.get((inn.team, b.p.name), 0) + b.runs
    for inn in innings:
        other = next((x.team for x in innings if x.team != inn.team), "")
        for bw in inn.bowl:
            score[(other, bw.p.name)] = score.get((other, bw.p.name), 0) + 22 * bw.wkts
    pool = [(v, k) for k, v in score.items() if not winner_team or k[0] == winner_team] or \
        [(v, k) for k, v in score.items()]
    return max(pool)[1][1] if pool else ""


@dataclass
class Played:
    text: str
    winner: str
    kind: str           # "win", "draw", "tie", "abandoned", "no result"
    notes: list


def limited(rnd: random.Random, f: Fmt, home: str, away: str, xis: dict, title: str, when: date, beyond: bool,
            super_overs: bool, knockout: bool) -> Played:
    """A limited-overs game: rain, ties and super overs on purpose now and then."""
    notes = []
    first, second = (home, away) if rnd.random() < .5 else (away, home)
    if rnd.random() < .008:
        return Played(abandoned_card(home, away, title, when, f, xis[first], first), "", "abandoned",
                      ["abandoned without a ball"])
    balls = f.balls
    if f.name != "Hundred" and rnd.random() < .02:          # a shortened game from the start
        balls = max(30, int(balls * rnd.uniform(.5, .85)) // 6 * 6)
        notes.append(f"shortened to {balls} balls a side")
    hurt = rnd.random() < .03
    one = play(rnd, f, first, "1st Innings", xis[first], xis[second], max_balls=balls, beyond=beyond, hurt=hurt)
    rain = rnd.random() < .05 and f.name != "Hundred"
    tie_on = rnd.random() < .03
    if rain:
        cut = max(30, int(balls * rnd.uniform(.45, .8)) // 6 * 6)
        par = round(one.total * (cut / max(one.balls, 1)) ** .85)
        two = play(rnd, f, second, "1st Innings", xis[second], xis[first], target=par + 1, max_balls=cut,
                   beyond=beyond, hurt=rnd.random() < .02)
        notes.append(f"rain: chase cut to {cut} balls, target {par + 1}")
        if two.total >= par + 1:
            res, winner = f"{second} won by {plural(10 - two.wkts, 'wicket')}", second
        elif two.total == par:
            res, winner = "Match tied", ""
        else:
            res, winner = f"{first} won by {plural(par - two.total, 'run')}", first
        inns = [one, two]
        return Played(write_card(home, away, title, when, inns, f, res, best_of(inns, winner or None)),
                      winner, "win" if winner else "tie", notes)
    if rnd.random() < .01:                                   # rain ends it during the chase: no result
        stop = rnd.randrange(6, max(7, balls // 3))
        two = play(rnd, f, second, "1st Innings", xis[second], xis[first], target=one.total + 1, max_balls=stop,
                   beyond=beyond)
        if two.total <= one.total:
            inns = [one, two]
            return Played(write_card(home, away, title, when, inns, f, "Match abandoned", ""), "", "no result",
                          ["rain ended the chase"])
    two = play(rnd, f, second, "1st Innings", xis[second], xis[first], target=one.total + 1, max_balls=balls,
               beyond=beyond, hurt=rnd.random() < .03, tie_on=tie_on)
    inns = [one, two]
    if two.total > one.total:
        res, winner = f"{second} won by {plural(10 - two.wkts, 'wicket')}", second
    elif one.total > two.total:
        res, winner = f"{first} won by {plural(one.total - two.total, 'run')}", first
    else:
        res, winner = "Match tied", ""
        notes.append("tied")
        if super_overs or knockout:
            so = []
            for round_ in range(10):                # (another super over while they're tied)
                a = play(rnd, f, second, "Super over", xis[second], xis[first], max_balls=6, super_over=True)
                b = play(rnd, f, first, "Super over", xis[first], xis[second], target=a.total + 1, max_balls=6,
                         super_over=True)
                so += [a, b]
                if a.total != b.total:
                    winner = second if a.total > b.total else first
                    break
                notes.append("super over tied")
            if winner:
                notes.append("super over")
                res = f"{winner} won  (super over)"
                inns = inns + so
    return Played(write_card(home, away, title, when, inns, f, res, best_of(inns, winner or None)),
                  winner, "win" if winner else "tie", notes)


def first_class(rnd: random.Random, f: Fmt, home: str, away: str, xis: dict, title: str, when: date, beyond: bool,
                final: bool) -> Played:
    """A first-class game: declarations, follow-ons, innings wins, draws; printed in team order (A, B, A, B) even
    when B followed on, as the game does."""
    notes = []
    a, b = (home, away) if rnd.random() < .5 else (away, home)
    budget = f.days * 90 * 6
    if rnd.random() < .25:
        budget -= int(budget * rnd.uniform(.1, .45))            # weather
        notes.append("time lost")
    used = 0
    hurt = lambda: rnd.random() < .02                           # noqa: E731
    a1 = play(rnd, f, a, "1st Innings", xis[a], xis[b], time_left=budget - used,
              declare_at=rnd.choice([None, rnd.randrange(380, 650)]), beyond=beyond, hurt=hurt())
    used += a1.balls + a1.nb + a1.w
    b1 = play(rnd, f, b, "1st Innings", xis[b], xis[a], time_left=max(0, budget - used),
              declare_at=rnd.choice([None, None, rnd.randrange(420, 650)]), beyond=beyond, hurt=hurt())
    used += b1.balls + b1.nb + b1.w
    order = [a1, b1]
    lead = a1.total - b1.total
    follow = (lead >= f.follow and rnd.random() < .8 and b1.ended in ("out",) and budget - used > 90)
    if follow:
        notes.append("follow-on")
        b2 = play(rnd, f, b, "2nd Innings", xis[b], xis[a], time_left=max(0, budget - used),
                  declare_at=rnd.choice([None, None, None, lead + rnd.randrange(150, 320)]), beyond=beyond,
                  hurt=hurt())
        used += b2.balls + b2.nb + b2.w
        order.append(b2)
        need = b1.total + b2.total - a1.total + 1
        if need <= 0 and b2.ended == "out":
            res = f"{a} won by an innings and {plural(-need + 1, 'run')}"
            return Played(write_card(home, away, title, when, [a1, b1, b2], f, res, best_of(order, a)), a, "win",
                          notes + ["innings win"])
        if b2.ended == "time" or budget - used <= 0 or need <= 0:
            return drawn(rnd, home, away, title, when, f, [a1, b1, b2], [a1, b1, b2], final, notes)
        a2 = play(rnd, f, a, "2nd Innings", xis[a], xis[b], target=need, time_left=max(0, budget - used),
                  beyond=beyond, hurt=hurt())
        order.append(a2)
        printed = [a1, b1, a2, b2]                              # the game prints team by team
        if a2.total >= need:
            res = f"{a} won by {plural(10 - a2.wkts, 'wicket')}"
            return Played(write_card(home, away, title, when, printed, f, res, best_of(order, a)), a, "win",
                          notes + ["won after enforcing"])
        if a2.ended == "out" and a2.total == need - 1:
            return Played(write_card(home, away, title, when, printed, f, "Match tied", best_of(order, None)), "",
                          "tie", notes + ["tied"])
        if a2.ended == "out":
            res = f"{b} won by {plural(need - 1 - a2.total, 'run')}"
            return Played(write_card(home, away, title, when, printed, f, res, best_of(order, b)), b, "win",
                          notes + ["won after following on"])
        return drawn(rnd, home, away, title, when, f, printed, order, final, notes)
    if budget - used <= 0:
        return drawn(rnd, home, away, title, when, f, [a1, b1], order, final, notes)
    a2 = play(rnd, f, a, "2nd Innings", xis[a], xis[b], time_left=max(0, budget - used),
              declare_at=max(1, -lead + rnd.randrange(200, 420)), beyond=beyond, hurt=hurt())
    used += a2.balls + a2.nb + a2.w
    order.append(a2)
    need = a1.total + a2.total - b1.total + 1
    if need <= 0 and a2.ended == "out":
        res = f"{b} won by an innings and {plural(-need + 1, 'run')}"
        return Played(write_card(home, away, title, when, [a1, b1, a2], f, res, best_of(order, b)), b, "win",
                      notes + ["innings win"])
    if budget - used <= 0 or need <= 0:
        return drawn(rnd, home, away, title, when, f, [a1, b1, a2], order, final, notes)
    b2 = play(rnd, f, b, "2nd Innings", xis[b], xis[a], target=need, time_left=max(0, budget - used), beyond=beyond,
              hurt=hurt())
    order.append(b2)
    if b2.total >= need:
        res = f"{b} won by {plural(10 - b2.wkts, 'wicket')}"
        return Played(write_card(home, away, title, when, order, f, res, best_of(order, b)), b, "win", notes)
    if b2.ended == "out" and b2.total == need - 1:
        return Played(write_card(home, away, title, when, order, f, "Match tied", best_of(order, None)), "", "tie",
                      notes + ["tied"])
    if b2.ended == "out":
        res = f"{a} won by {plural(need - 1 - b2.total, 'run')}"
        return Played(write_card(home, away, title, when, order, f, res, best_of(order, a)), a, "win", notes)
    return drawn(rnd, home, away, title, when, f, order, order, final, notes)


def drawn(rnd, home, away, title, when, f, printed, order, final, notes) -> Played:
    if final and rnd.random() < .6:
        # a drawn final settled on run rate (the first innings' runs a ball)
        firsts = [x for x in order if x.label == "1st Innings"]
        top = max(firsts, key=lambda x: x.total / max(x.balls, 1))
        res = f"{top.team} won on higher run-rate"
        return Played(write_card(home, away, title, when, printed, f, res, best_of(order, top.team)), top.team,
                      "draw", notes + ["final on run rate"])
    return Played(write_card(home, away, title, when, printed, f, "Match drawn", best_of(order, None)), "", "draw",
                  notes + ["drawn"])

# ------------------------------------------------------------------ the career


COUNTRY_CODES = {"England": "eng", "Australia": "aus", "India": "ind", "Pakistan": "pak", "South Africa": "rsa",
                 "New Zealand": "nz", "Sri Lanka": "sl", "West Indies": "wi", "Bangladesh": "ban", "Zimbabwe": "zim",
                 "Afghanistan": "afg", "Ireland": "ire", "Scotland": "sco", "Netherlands": "ned", "Nepal": "nep",
                 "Namibia": "nam", "Oman": "oma", "USA": "usa"}
NTH = {1: "1st", 2: "2nd", 3: "3rd"}


def nth(n: int) -> str:
    return NTH.get(n, f"{n}th")


def code_of(team: str, used: dict) -> str:
    if team in COUNTRY_CODES:
        return COUNTRY_CODES[team]
    if team in used:
        return used[team]
    letters = "".join(w[0] for w in team.replace("&", " ").replace("'", "").split() if w[0].isalpha()).lower()
    c = (letters + team.replace(" ", "").lower())[:3] if len(letters) < 3 else letters[:3]
    while c in used.values():
        c = c[:2] + chr(ord("a") + (ord(c[2]) - ord("a") + 1) % 26)
    used[team] = c
    return c


@dataclass
class Comp:
    title: str            # the title the game prints ("Ranji Trophy", "Indian Premier League")
    fmt: str
    code: str             # in the file names ("ranji", "ipl")
    teams: list
    group_stage: str = ""  # "Group Match" printed after the title, or ""
    rounds: int = 1        # each side plays each other side this many times
    playoffs: str = ""     # "ipl" (Q1, the Eliminator titled Q1 too, Q2, Final), "sf" (semis and final), "final", ""
    month: int = 4
    super_overs: bool = True
    country: str = ""


LONG_NAME = "Trinidad and Tobago Red Force Cricket Club"     # more than 40 letters: the heading runs on


def build_world(rnd: random.Random) -> tuple[list, list, dict]:
    """Countries for the internationals, then leagues and domestic competitions with their sides."""
    countries = ["England", "Australia", "India", "Pakistan", "South Africa", "New Zealand", "Sri Lanka",
                 "West Indies", "Bangladesh", "Afghanistan", "Ireland", "Zimbabwe"]
    countries = countries[:8] + rnd.sample(countries[8:], 2)
    franchise_names = [
        ["Mumbai Mariners", "Chennai Chargers", "Delhi Dynamos", "Kolkata Kings", "Punjab Panthers",
         "Rajasthan Royals XI", "Bengaluru Blasters", "Hyderabad Hawks"],
        ["Sydney Swans CC", "Melbourne Meteors", "Perth Pelicans", "Brisbane Bolts", "Adelaide Anchors",
         "Hobart Hurricanes XI"],
        ["Durban's Super Giants", "Cape Town Comets", "Joburg Jaguars", "Pretoria Pumas", "Paarl Panthers",
         LONG_NAME],
        ["Trinidad & Tobago Stars", "Barbados Buccaneers", "Jamaica Jaguars", "Guyana Gladiators",
         "St Lucia Sailors", "Antigua Admirals"],
    ]
    comps = [
        Comp("Indian Premier League", "T20", "ipl", franchise_names[0], rounds=2, playoffs="ipl", month=4),
        Comp("Big Bash League", "T20", "bbl", franchise_names[1], rounds=1, playoffs="ipl", month=12),
        Comp("SA20", "T20", "sa20", franchise_names[2], rounds=2, playoffs="ipl", month=1),
        Comp("Caribbean Premier League", "T20", "cpl", franchise_names[3], rounds=1, playoffs="ipl", month=8),
        Comp("The Hundred", "Hundred", "hundred", ["London Lions", "Northern Owls", "Welsh Wolves", "Southern Stags",
                                                   "Oval Otters", "Birmingham Bears XI"], rounds=1, playoffs="final",
             month=7),
        Comp("Ranji Trophy", "FC", "ranji", ["Mumbai", "Karnataka", "Delhi", "Bengal", "Saurashtra", "Vidarbha",
                                             "Kerala", "Punjab"], group_stage="Group Match", playoffs="sf", month=10,
             country="India"),
        Comp("Vijay Hazare Trophy", "ODI", "vijay hazare", ["Mumbai", "Karnataka", "Delhi", "Bengal", "Saurashtra",
                                                            "Vidarbha", "Kerala", "Punjab"],
             group_stage="Group Match", playoffs="sf", month=12, country="India"),
        Comp("Syed Mushtaq Ali Trophy", "T20", "smat", ["Mumbai", "Karnataka", "Delhi", "Bengal", "Saurashtra",
                                                        "Vidarbha", "Kerala", "Punjab"],
             group_stage="Group Match", playoffs="sf", month=11, country="India"),
        Comp("County Championship", "FC", "county", ["Surrey", "Essex", "Somerset", "Kent", "Lancashire",
                                                     "Yorkshire"], group_stage="D1", rounds=2, month=4,
             super_overs=False, country="England"),
        Comp("Metro Bank One Day Cup", "ODI", "one day", ["Surrey", "Essex", "Somerset", "Kent", "Lancashire",
                                                          "Yorkshire"], group_stage="Group Match", playoffs="final",
             month=7, super_overs=False, country="England"),
        Comp("T20 Blast", "T20", "blast", ["Surrey", "Essex", "Somerset", "Kent", "Lancashire", "Yorkshire"],
             group_stage="North", playoffs="final", month=6, country="England"),
        Comp("Sheffield Shield", "FC", "shield", ["New South Wales", "Queensland", "Victoria", "Tasmania",
                                                  "South Australia", "Western Australia"], rounds=1,
             playoffs="final", month=10, super_overs=False, country="Australia"),
        Comp("Plunket Shield", "FC", "plunket", ["Auckland", "Canterbury", "Otago", "Wellington",
                                                 "Central Districts", "Northern Districts"], rounds=1, month=11,
             super_overs=False, country="New Zealand"),
    ]
    rnd.shuffle(comps)
    # every format each time: two first-class, one or two one-day, two or three T20 leagues, and the Hundred
    keep = [c for c in comps if c.fmt == "FC"][:2] + [c for c in comps if c.fmt == "ODI"][:rnd.choice([1, 2])] + \
        [c for c in comps if c.fmt == "T20"][:rnd.choice([2, 3])] + [c for c in comps if c.fmt == "Hundred"]
    return countries, keep, {}


# the game's own tournaments, stage by stage (from the seeds 64000 on; the older seeds keep the plain World Cup of eight they were made with): the title, the format, the file's
# code, groups, sides a group, how many go through, the second stage with its code, the month
CUPS = {"World Cup": ("ODI", "wc", 2, 7, 3, "Super Six", "s6", 10), "World Cup 20": ("T20", "wc20", 4, 5, 2, "Super Eight", "s8", 10),
        "Asia Trophy": ("ODI", "asia odi", 2, 3, 2, "Super Four", "s4", 8), "Asia Trophy 20": ("T20", "asia 20", 2, 3, 2, "Super Four", "s4", 8)}
OTHERS = ["Scotland", "Netherlands", "Nepal", "Namibia", "Oman", "USA", "Uganda", "Canada", "UAE", "Papua New Guinea"]
REAL_CUPS = 64000


def real_cup(rnd: random.Random, name: str, year: int, countries: list) -> list[dict]:
    """A tournament's group games, and the entry that makes its second stage once they've been played."""
    fmt, code, groups, size, through, second, short, month = CUPS[name]
    teams = rnd.sample(countries, groups * size) if groups * size <= len(countries) else countries + rnd.sample(OTHERS, groups * size - len(countries))
    rnd.shuffle(teams)
    sets, d, games = [teams[i::groups] for i in range(groups)], date(year, month, 1), []
    table = {t: 0 for t in teams}
    rounds = [[(g[i], g[j]) for i in range(size) for j in range(i + 1, size)] for g in sets]
    for r in rounds:
        rnd.shuffle(r)
    for k in range(len(rounds[0])):
        for r in rounds:
            games.append(dict(date=d, home=r[k][0], away=r[k][1], title=f"{name} - Group Match", fmt=fmt, comp=name, code=f"{code} - group", knockout=False, final=False, so=True,
                              table=table))
        d += timedelta(days=1)
    return [*games, dict(date=d + timedelta(days=2), stage="super", comp=name, fmt=fmt, code=code, sets=sets, table=table, through=through, second=second, short=short)]


def supers(rnd: random.Random, g: dict) -> list[list[str]]:
    """The second stage's tables: (in a Super Six the three of one group against the other's; in a Super Eight two winners and two runners-up each)."""
    on = [sorted(s, key=lambda t: (-g["table"][t], rnd.random()))[: g["through"]] for s in g["sets"]]
    if g["second"] != "Super Eight":
        return [[t for s in on for t in s]]
    return [[on[0][0], on[1][1], on[2][0], on[3][1]], [on[0][1], on[1][0], on[2][1], on[3][0]]]


def super_games(rnd: random.Random, g: dict, tables: list) -> list[dict]:
    """Its games, each table's own points in g["table2"] (a Super Six's sides start with what they took from each other)."""
    met = {frozenset((a, b)) for s in g["sets"] for a in s for b in s} if g["second"] == "Super Six" else set()
    pairs = [[(x[i], x[j]) for i in range(len(x)) for j in range(i + 1, len(x)) if frozenset((x[i], x[j])) not in met] for x in tables]
    for p in pairs:
        rnd.shuffle(p)
    out, d = [], g["date"]
    for k in range(max(map(len, pairs))):
        for p in pairs:
            if k < len(p):
                out.append(dict(date=d, home=p[k][0], away=p[k][1], title=f"{g['comp']} - {g['second']}", fmt=g["fmt"], comp=g["comp"], code=f"{g['code']} - {g['short']}", knockout=False,
                                final=False, so=True, table=g["table2"]))
        d += timedelta(days=1)
    g["then"] = d + timedelta(days=2)
    return out


def super_ends(rnd: random.Random, g: dict, tables: list) -> list[dict]:
    """The semi-finals and the final, or the final alone, from the second stage's tables."""
    order = [sorted(x, key=lambda t: (-g["table2"][t], rnd.random())) for x in tables]
    base = dict(fmt=g["fmt"], comp=g["comp"], knockout=True, so=True)
    final = dict(base, title=f"{g['comp']} - Final", code=f"{g['code']} - f", final=True)
    if g["second"] == "Super Four":
        return [dict(final, date=g["then"], home=order[0][0], away=order[0][1])]
    a, b = ((order[0][0], order[0][3]), (order[0][1], order[0][2])) if len(order) == 1 else ((order[0][0], order[1][1]), (order[1][0], order[0][1]))
    semi = dict(base, title=f"{g['comp']} - Semi-Final", code=f"{g['code']} - sf", final=False)
    return [dict(semi, date=g["then"], home=a[0], away=a[1], then="f1"), dict(semi, date=g["then"] + timedelta(days=1), home=b[0], away=b[1], then="f2"),
            dict(final, date=g["then"] + timedelta(days=4), home="?f1", away="?f2")]


def schedule(rnd: random.Random, years: int, scale: float, countries: list, comps: list, real: bool = False) -> list[dict]:
    """Every game: (date, home, away, title, format, competition, code, knockout, final)."""
    games = []
    start = 2027
    for y in range(start, start + years):
        # bilateral series
        n_series = max(2, int(6 * scale))
        for _ in range(n_series):
            h, a = rnd.sample(countries, 2)
            kind = rnd.choice(["Test", "Test", "ODI", "T20"])
            k = {"Test": rnd.choice([1, 2, 3, 3, 5]), "ODI": rnd.choice([1, 3, 3, 5]), "T20": rnd.choice([1, 3, 3, 5])}[kind]
            d = edge(rnd, y, date(y, rnd.randrange(1, 13), rnd.randrange(1, 25)), 9)
            word = {"Test": "Test Match", "ODI": "One Day International", "T20": "20 Over International"}[kind]
            fcode = {"Test": "tst", "ODI": "odi", "T20": "20 over int"}[kind]
            for i in range(1, k + 1):
                title = f"Only {word}" if k == 1 else f"{nth(i)} {word} (of {k})"
                code = f"only {fcode}" if k == 1 else f"{nth(i)} {fcode}"
                games.append(dict(date=d, home=h, away=a, title=title, fmt=kind, comp=word, code=code,
                                  knockout=False, final=False, so=True))
                d += timedelta(days=6 if kind == "Test" else 3)
        # a world cup every other year (ODI then T20)
        if real:
            k = (y - start) % 4
            games += real_cup(rnd, ("World Cup", "Asia Trophy 20", "World Cup 20", "Asia Trophy")[k], y, countries)
        elif (y - start) % 2 == 0:
            wc, fmt_, code = ("World Cup", "ODI", "wc") if (y - start) % 4 == 0 else ("World Cup 20", "T20", "wc20")
            teams = rnd.sample(countries, 8)
            d = date(y, 10, 1)
            groups = [teams[:4], teams[4:]]
            table = {t: 0 for t in teams}
            for g in groups:
                for i in range(4):
                    for j in range(i + 1, 4):
                        games.append(dict(date=d, home=g[i], away=g[j], title=f"{wc} - Group Match", fmt=fmt_,
                                          comp=wc, code=f"{code} - group", knockout=False, final=False, so=True,
                                          table=table))
                        d += timedelta(days=1)
            games.append(dict(date=d + timedelta(days=2), stage="sf", comp=wc, fmt=fmt_, code=code, groups=groups,
                              table=table, wc=wc))
        # a Test Championship final now and then
        if rnd.random() < .5:
            h, a = rnd.sample(countries, 2)
            games.append(dict(date=date(y, 6, 16), home=h, away=a, title="Test Championship Final", fmt="Test",
                              comp="Test Championship Final", code="tst chmp - f", knockout=True, final=True,
                              so=False))
        # leagues and domestic competitions
        for c in comps:
            teams = list(c.teams)
            d = edge(rnd, y, date(y, c.month, 1), 20)
            pairs = [(t1, t2) for i, t1 in enumerate(teams) for t2 in teams[i + 1:]]
            fixtures = []
            for r in range(c.rounds):
                fixtures += [(t1, t2) if (r + rnd.random() < .5 + r) else (t2, t1) for t1, t2 in pairs]
            rnd.shuffle(fixtures)
            if scale < 1:
                fixtures = fixtures[:max(3, int(len(fixtures) * scale))]
            step = 4 if FORMATS[c.fmt].multi else 1
            table = {t: 0 for t in teams}
            for h, a in fixtures:
                title = c.title + (f" - {c.group_stage}" if c.group_stage else "")
                code = c.code + (f" - {GROUP_CODE.get(c.group_stage, c.group_stage.lower())}" if c.group_stage else "")
                games.append(dict(date=d, home=h, away=a, title=title, fmt=c.fmt, comp=c.title, code=code,
                                  knockout=False, final=False, so=c.super_overs, table=table))
                d += timedelta(days=step)
            if c.playoffs:
                games.append(dict(date=d + timedelta(days=2), stage=c.playoffs, comp=c.title, fmt=c.fmt, code=c.code,
                                  table=table, teams=teams, so=c.super_overs))
    return sorted(games, key=lambda g: g["date"])


GROUP_CODE = {"Group Match": "group", "D1": "d1", "North": "n"}


def make(seed: int, out: Path, years: int = 3, scale: float = 1.0, beyond: bool = False) -> dict:
    global WILD, EDGE, LONG
    WILD, EDGE, LONG = seed in WILD_SEEDS, seed in EDGE_SEEDS, seed in LONG_SEEDS
    rnd = random.Random(seed)
    WINNERS.clear()
    BUSY.clear()
    countries, comps, _ = build_world(rnd)
    real = seed >= REAL_CUPS
    taken: set = set()
    squads: dict = {}
    for t in countries:
        squads[t] = squad(rnd, taken, strength=rnd.uniform(.9, 1.1))
    for t in OTHERS if real else ():
        squads[t] = squad(rnd, taken, strength=rnd.uniform(.75, .95))
    for c in comps:
        for t in c.teams:
            if t not in squads:
                squads[t] = squad(rnd, taken, strength=rnd.uniform(.9, 1.1))
    # two players printed alike in one side, a name in two sides of one competition, a player who moves
    t = rnd.choice(list(squads))
    squads[t][-1].name = squads[t][2].name
    league = rnd.choice(comps)
    t1, t2 = rnd.sample(league.teams, 2)
    squads[t2][3].name = squads[t1][3].name
    mover_from, mover_to = rnd.sample([x for c in comps for x in c.teams], 2)
    games = schedule(rnd, years, scale, countries, comps, real)
    # never two games of the same sides on one day (the game would save the second as "(2)", a copy)
    seen_day: set = set()
    for g in games:
        if "stage" in g:
            continue
        while (g["date"], frozenset((g["home"], g["away"]))) in seen_day:
            g["date"] += timedelta(days=1)
        seen_day.add((g["date"], frozenset((g["home"], g["away"]))))
    games.sort(key=lambda g: g["date"])
    out.mkdir(parents=True, exist_ok=True)
    codes: dict = {}
    made, facts = [], []
    when_saved = datetime(2026, 12, 1).timestamp()
    moved = False
    for g in games:
        if g.get("stage") == "super":
            tables = supers(rnd, g)
            g["table2"] = {t: 0 for x in tables for t in x}
            if g["second"] == "Super Six":
                for t in g["table2"]:
                    g["table2"][t] = 2 * sum(f.get("winner") == t and {f["home"], f["away"]} <= set(tables[0]) and f["title"] == f"{g['comp']} - Group Match" and f["when"].year == g["date"].year
                                             for f in facts if not f.get("skipped"))
            for k in super_games(rnd, g, tables):
                facts.append(play_and_write(rnd, k, squads, codes, out, beyond, made))
            for k in super_ends(rnd, g, tables):
                facts.append(play_and_write(rnd, k, squads, codes, out, beyond, made))
            continue
        if "stage" in g:
            games_ko = knockouts(rnd, g)
            for k in games_ko:
                facts.append(play_and_write(rnd, k, squads, codes, out, beyond, made))
            continue
        if not moved and g["date"].year > games[0]["date"].year:
            # a player moves sides between seasons
            p = squads[mover_from].pop(0)
            squads[mover_to].insert(0, p)
            moved = True
        facts.append(play_and_write(rnd, g, squads, codes, out, beyond, made))
    for i, f in enumerate(sorted(made, key=lambda x: x[0])):
        when_saved += 3600 + rnd.randrange(600)
        os.utime(f[1], (when_saved, when_saved))
    mine = [rnd.choice(countries), rnd.choice([c for c in comps if FORMATS[c.fmt].multi is False]).teams[0],
            rnd.choice([c for c in comps if FORMATS[c.fmt].multi]).teams[0]]
    if seed in HALF_SEEDS:
        given_up(out, 7)
    info = dict(seed=seed, games=len(facts), my_teams=mine, facts=facts, countries=countries,
                comps=[c.title for c in comps])
    return info


def given_up(folder: Path, every: int) -> int:
    """Every `every`-th match of a folder ended after its first innings: the other side's never began. Two in three times the card lists it all the same, 0/0 in 0 overs with its two openers
    "not out" (the way the game prints it); else it isn't on the card at all, and only that side's bowlers are known. How many."""
    n = 0
    for k, f in enumerate(sorted(folder.glob("*.txt")), start=1):
        s = f.read_text(encoding="utf-8", errors="replace")
        heads = [m.start() for m in re.finditer(r"^.+ (?:- )?(?:1st |2nd )?Innings +R +B", s, re.M)]
        if k % every or len(heads) < 2 or "Super" in s:
            continue
        one, two, multi = s[:heads[1]], s[heads[1]:heads[2] if len(heads) > 2 else len(s)], len(heads) > 2
        names = []
        for line in two.splitlines()[2:]:
            if line.startswith("-----"):
                break
            if name := line[:16].strip():             # (the name's own column: "C ten Doeschate run out" has one space between the two)
                names.append(name)
        if len(names) < 11:
            continue
        n += 1
        body = ""
        if n % 3:
            rows = [f"{x:<16}{'not out':<26}0    0    -   -" if i < 2 else f"{x:<16}" for i, x in enumerate(names[:11])]
            body = "\n".join([two.splitlines()[0], DASH, *rows, DASH, "Extras:                                   0", "TOTAL: (0 wkts, 0 overs)                  0", "", STARS, "",
                              "                O      M     R      W     Econ", DASH, DASH, "Fall of Wickets:", "", "", "", ""])
        when = f.stat().st_mtime
        f.write_text(one + body + "\n".join([STARS, "Match drawn" if multi else "Match abandoned", STARS, ""]), encoding="utf-8")
        os.utime(f, (when, when))
    return n


def knockouts(rnd: random.Random, g: dict) -> list[dict]:
    """The knockout games of a competition, from its table so far (the games are played in order, so the table is
    filled by the time they come)."""
    table = g["table"]
    ranked = sorted(table, key=lambda t: (-table[t], rnd.random()))
    d = g["date"]
    out = []
    comp, fmt, code = g["comp"], g["fmt"], g["code"]
    if g["stage"] == "sf" and "groups" in g:          # a world cup: two from each group
        a = sorted(g["groups"][0], key=lambda t: (-table[t], rnd.random()))
        b = sorted(g["groups"][1], key=lambda t: (-table[t], rnd.random()))
        out.append(dict(date=d, home=a[0], away=b[1], title=f"{comp} - Semi-Final", fmt=fmt, comp=comp,
                        code=f"{code} - sf", knockout=True, final=False, so=True, then="f1"))
        out.append(dict(date=d + timedelta(days=1), home=b[0], away=a[1], title=f"{comp} - Semi-Final", fmt=fmt,
                        comp=comp, code=f"{code} - sf", knockout=True, final=False, so=True, then="f2"))
        out.append(dict(date=d + timedelta(days=4), home="?f1", away="?f2", title=f"{comp} - Final", fmt=fmt,
                        comp=comp, code=f"{code} - f", knockout=True, final=True, so=True))
        return out
    if g["stage"] == "ipl":
        out.append(dict(date=d, home=ranked[0], away=ranked[1], title=f"{comp} - Qualifier 1", fmt=fmt, comp=comp,
                        code=f"{code} - q1", knockout=True, final=False, so=True, then="w1", lose="l1"))
        # the game titles the Eliminator "Qualifier 1" as well
        out.append(dict(date=d + timedelta(days=1), home=ranked[2], away=ranked[3], title=f"{comp} - Qualifier 1",
                        fmt=fmt, comp=comp, code=f"{code} - q1", knockout=True, final=False, so=True, then="e1"))
        out.append(dict(date=d + timedelta(days=3), home="?l1", away="?e1", title=f"{comp} - Qualifier 2", fmt=fmt,
                        comp=comp, code=f"{code} - q2", knockout=True, final=False, so=True, then="w2"))
        out.append(dict(date=d + timedelta(days=5), home="?w1", away="?w2", title=f"{comp} - Final", fmt=fmt,
                        comp=comp, code=f"{code} - f", knockout=True, final=True, so=True))
        return out
    if g["stage"] == "sf":
        out.append(dict(date=d, home=ranked[0], away=ranked[3], title=f"{comp} - Semi-Final", fmt=fmt, comp=comp,
                        code=f"{code} - sf", knockout=True, final=False, so=g.get("so", True), then="f1"))
        out.append(dict(date=d + timedelta(days=1), home=ranked[1], away=ranked[2], title=f"{comp} - Semi-Final",
                        fmt=fmt, comp=comp, code=f"{code} - sf", knockout=True, final=False, so=g.get("so", True),
                        then="f2"))
        out.append(dict(date=d + timedelta(days=6), home="?f1", away="?f2", title=f"{comp} - Final", fmt=fmt,
                        comp=comp, code=f"{code} - f", knockout=True, final=True, so=g.get("so", True)))
        return out
    out.append(dict(date=d, home=ranked[0], away=ranked[1], title=f"{comp} - Final", fmt=fmt, comp=comp,
                    code=f"{code} - f", knockout=True, final=True, so=g.get("so", True)))
    return out


WINNERS: dict = {}
BUSY: set = set()          # (side, day) somebody has started a match on


def play_and_write(rnd, g, squads, codes, out: Path, beyond: bool, made: list) -> dict:
    home, away = g["home"], g["away"]
    if home.startswith("?"):
        home = WINNERS.get(home[1:], home[1:])
    if away.startswith("?"):
        away = WINNERS.get(away[1:], away[1:])
    if home == away or home not in squads or away not in squads:
        return dict(skipped=True, title=g["title"])
    # (a side never starts two matches on one day in the game: nought times in the owner's 5,365)
    while (home, g["date"]) in BUSY or (away, g["date"]) in BUSY:
        g["date"] += timedelta(days=1)
    BUSY.update({(home, g["date"]), (away, g["date"])})
    f = FORMATS[g["fmt"]]
    xis = {home: pick_xi(rnd, squads[home]), away: pick_xi(rnd, squads[away])}
    if f.multi:
        fmt_ = FORMATS["FC3"] if "Friendly" in g["title"] else f
        # (a drawn domestic final settled on run rate, as the game does; never a Test)
        p = first_class(rnd, fmt_, home, away, xis, g["title"], g["date"], beyond,
                        g.get("final", False) and g["fmt"] != "Test")
    else:
        p = limited(rnd, f, home, away, xis, g["title"], g["date"], beyond, g.get("so", True), g["knockout"])
    winner = p.winner or (home if rnd.random() < .5 else away)
    loser = away if winner == home else home
    if g.get("then"):
        WINNERS[g["then"]] = winner
    if g.get("lose"):
        WINNERS[g["lose"]] = loser
    if "table" in g and p.winner:
        g["table"][p.winner] = g["table"].get(p.winner, 0) + 2
    d = g["date"]
    name = f"{d.day} {MONTHS[d.month - 1].lower()} {d.year}-{code_of(home, codes)} v {code_of(away, codes)} ({g['code']}).txt"
    path = out / name
    k = 2
    while path.exists():
        path = out / name.replace(".txt", f" ({k}).txt")
        k += 1
    path.write_bytes(p.text.encode("utf-8"))
    made.append((d, path))
    return dict(file=path.name, home=home, away=away, title=g["title"], kind=p.kind, winner=p.winner, notes=p.notes, when=d)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", required=True)
    ap.add_argument("--years", type=int, default=3)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--beyond", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    t = time.time()
    info = make(a.seed, out, a.years, a.scale, a.beyond)
    (out.parent / f"{out.name}.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
    notes: dict = {}
    for f in info["facts"]:
        for n in f.get("notes", []):
            notes[n.split(":")[0]] = notes.get(n.split(":")[0], 0) + 1
    print(f"{info['games']} games in {time.time() - t:.0f} s; rare things: {notes}")


if __name__ == "__main__":
    main()
