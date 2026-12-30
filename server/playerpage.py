"""The Players pages: your squads and everyone to search, then one player in full. The old site's Players page
(views/player.py) as data for the new one, every chart with what it shows and what it's for. New here: the player's
share of the team's runs and wickets, the matches they won for their side, and their marks out of 10 in every series.

Everything below the competition and season picker is for that competition only (Tests with Tests, the Ranji Trophy
with itself), as on the old site.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

from ccstats.absent import Absent, BadAsk
from ccstats.bygroup import of_matches, of_player, rows_of
from ccstats.few import Few
from ccstats import playerfilter as PF
from ccstats import analysis as A
from ccstats import attributes as AT
from ccstats import byinnings as BI
from ccstats import extras as E
from ccstats import fixtures as FX
from ccstats import marks as MK
from ccstats import keep as KEEP
from ccstats import moments as MO
from ccstats import players as PL
from ccstats import playerdeep as PD
from ccstats import points as PTS
from ccstats import seasonal as SN
from ccstats import teamdeep as TD
from ccstats import trouble as TR
from ccstats import whatfor as WF
from ccstats.matchstory import pom_headline
from ccstats.records import by_played
from ccstats import dryspells as DS
from ccstats import stats as ST
from ccstats.stats import average, beside_usual, counted, high_text, many_times, Scope, player_tables, poss, plain, signed_num
from ccstats.competitions import ordered as in_order
from ccstats.walkin import QUARTERS

from . import myteam
from . import playerlook as LOOK
from . import styleguide as SG
from .cache import RESTS, kept
from ccstats.stats import on_usual, signed_pct
from ccstats.stats import averaging, made_at, often

BAT_HELP = {"Mat": "Matches played", "Inns": "Innings batted", "NO": "Not outs", "Runs": "Runs", "HS": "Highest score (* = not out)",
            "Avg": "Runs per dismissal", "BF": "Balls faced", "SR": "Runs per 100 balls", "100": "Hundreds",
            "50": "Fifties (50–99)", "0": "Ducks", "4s": "Fours", "6s": "Sixes",
            "Bdry balls %": "Share of balls faced that went for four or six (the cards don't print dot balls)",
            "Balls/bdry": "Balls faced for each four or six", "Balls/out": "Balls faced for each time out"}
BOWL_HELP = {"Mat": "Matches played", "Inns": "Innings bowled in", "Overs": "Six-ball overs (The Hundred's balls are converted)",
             "Mdns": "Maidens (only printed on longer-format cards)", "Dots": "Dot balls (only printed on T20 and Hundred cards)",
             "Runs": "Runs conceded", "Wkts": "Wickets", "BBI": "Best bowling in an innings", "BBM": "Best bowling in a match",
             "Avg": "Runs per wicket", "Econ": "Runs per over", "SR": "Balls per wicket", "4w": "Four wickets in an innings",
             "5w": "Five or more wickets in an innings", "10m": "Ten or more wickets in a match"}
DECIMALS = {"Avg": 2, "Econ": 2, "SR": 1, "Bdry balls %": 1, "Balls/bdry": 1, "Balls/out": 1}


def say(word: str) -> str:
    """A label as it's written in cricket: "Run out", "LBW"."""
    return "LBW" if word.lower() == "lbw" else word[:1].upper() + word[1:]


def fmt(v, d: int = 1) -> str:
    return plain(v, d)


def ordinal(n) -> str:
    """1st, 2nd, 3rd, 4th, 11th, 22nd."""
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


count = counted    # ("1 match", "2 matches")


# ------------------------------------------------------------------ the list of everyone, and your squads
def everyone(career) -> list[dict]:
    """Every player who has batted or bowled: their latest team, every team (latest last), matches, competitions."""
    def make():
        rows = pd.concat([career.batting[["match_id", "team", "player"]], career.bowling[["match_id", "team", "player"]]]).drop_duplicates()
        m = career.matches.set_index("match_id")
        pos = {mid: i for i, mid in enumerate(by_played(career, career.matches).match_id)}
        rows = rows.assign(at=rows.match_id.map(pos), section=rows.match_id.map(m.section)).sort_values(["at", "player"], kind="stable")
        out = []
        for p, g in rows.groupby("player", sort=False):
            teams = list(dict.fromkeys(g.team[::-1]))[::-1]
            out.append(dict(player=p, team=teams[-1], teams=teams, matches=int(g.match_id.nunique()),
                            sections=in_order(career.matches, g.section.unique())))   # the agreed order
        return out
    return kept(career, ("everyone",), make)


def names(career) -> list[str]:
    """Every player who has batted or bowled, by name (everyone()'s names, straight from the scorecards' lines: the
    name links in sentences and charts need only the names)."""
    rows = pd.concat([career.batting.player, career.bowling.player]).dropna()
    return sorted(set(rows))


def landing(career, mine: list[str]) -> dict:
    """The Players home: everyone to search, and each of your teams' squads in their latest competition and season."""
    squads = []
    for team in myteam.teams_by_latest(career, mine):
        m = career.matches[(career.matches.home == team) | (career.matches.away == team)]
        last = by_played(career, m).iloc[-1]
        ids = m[(m.section == last.section) & (m.season == last.season)].match_id
        b = career.batting[career.batting.match_id.isin(ids) & (career.batting.team == team)]
        w = career.bowling[career.bowling.match_id.isin(ids) & (career.bowling.team == team) & (career.bowling.balls > 0)]
        bt = b.groupby("player").agg(games=("match_id", "nunique"), runs=("runs", "sum"), outs=("out", "sum"),
                                     inns=("did_bat", "sum"))
        wt = w.groupby("player").agg(wickets=("wickets", "sum"), conceded=("runs", "sum"), balls=("balls", "sum"),
                                     binns=("wickets", "size"))
        d = bt.join(wt, how="outer").fillna(0)
        d["average"] = d.runs / d.outs.replace(0, np.nan)
        d["economy"] = d.conceded / d.balls.replace(0, np.nan) * 6
        d["bowled"] = d.balls > 0          # no wickets is 0 for a bowler, "–" for someone who never bowled
        # what the average and economy are made from, for "how it's worked out" (web/src/howto.ts)
        d["parts"] = [dict(runs=int(r.runs), outs=int(r.outs), inns=int(r.inns), bruns=int(r.conceded),
                           bballs=int(r.balls), wkts=int(r.wickets), binns=int(r.binns)) for r in d.itertuples()]
        d = d.sort_values(["games", "runs", "wickets"], ascending=False).reset_index()
        job = WF.jobs(career, last.section)
        d["job"] = [job.get(p, "both") for p in d.player]       # (a bowler's row says their bowling alone)
        squads.append(dict(team=team, section=last.section, season=last.season,
                           players=SG.rows(d, ["player", "job", "games", "runs", "average", "wickets", "economy", "bowled",
                                               "parts"])))
    return SG.clean(dict(players=everyone(career), squads=squads))


# ------------------------------------------------------------------ pieces
def fair_parts(t: pd.DataFrame, value: str, count: str = "innings") -> pd.DataFrame:
    """The parts of a split a best and a worst are picked from: those with ten innings behind them where two or more have as many, else five, three, two; bowlers go by overs, forty of them (ten
    spells in a T20), else twenty, ten, five. None when no two have that much and there's more than one. (Until 25 December any would do: "Best drawn: 294.0 (+546% on their 45.5 overall)", from
    two innings; until 29 December "Best Kent: 6.30 in 3 overs".)"""
    t = t[t[value].notna()]
    enough = (40, 20, 10, 5) if count == "overs" else (10, 5, 3, 2)
    return next((t[t[count] >= n] for n in enough if (t[count] >= n).sum() >= 2), t[:0] if len(t) > 1 else t)


def split_shows(t: pd.DataFrame, col: str, value: str, overall: float, what: str, low_better: bool = False,
                dec: int = 1) -> str:
    """'Best X: 45.2 in 12 innings (+31% on their 34.5 overall); worst Y: 20.1 in 31 (−42%).' for one split chart; `what`: what its parts are counted in ("innings", "overs")."""
    parts, all_, t = len(t), t[t[value].notna()], fair_parts(t, value, what)
    if value == "average" and what == "innings" and len(all_) > 1 and overall == 0:
        return NO_RUNS
    if t.empty or overall is None or not np.isfinite(overall) or not overall:
        return f"Too few {what} in each to say yet." if len(all_) > 1 else f"Not enough {what} to compare yet."
    t = t.sort_values(value, ascending=low_better, kind="stable")
    hi, lo = t.iloc[0], t.iloc[-1]
    word = (lambda x: "against " + say(str(x))) if col == "opposition" else in_words          # (a side's name as it's written, one the game invented too: "Best auckland"; "Best West Indies: 3.20 in 15 overs" was the best West Indies, not the best against them: 30 December)
    if len(t) == 1 and parts > 1:          # (never out in the others)
        return f"An average only {word(hi[col])} so far ({fmt(hi[value], dec)}): nothing to compare it with yet."
    if len(t) == 1:     # one group only: nothing to be best or worst against (the read-through of 3 December)
        return f"Only {word(hi[col])} so far ({fmt(hi[value], dec)}): nothing to compare it with yet."
    many = lambda r: f"{fmt(r[value], dec)} in {r[what]:.0f}"  # noqa: E731
    out = f"Best {word(hi[col])}: {many(hi)} {what} ({beside_usual(hi[value], overall, f'their {fmt(overall, dec)}')} overall)"
    out += f"; worst {word(lo[col])}: {many(lo)} ({beside_usual(lo[value], overall)})" if not many_times((lo[value] / overall - 1) * 100) else f"; worst {word(lo[col])}: {many(lo)}"
    return out + "."


def in_words(label) -> str:
    """A split's label inside a sentence: "home", "batting first", "big platform (150+ on the board)", but a team's name
    as it's written ("Ireland", "West Indies", "Delhi Capitals"), never "ireland" (the read-through of 3 December)."""
    from ccstats import catalogue as CAT
    word = say(str(label))
    if word in SAID:                           # ("Best at home", "in defeats": never "Best lost", 30 December)
        return SAID[word]
    if word in _teams(CAT) or any(ch.isupper() for ch in word[1:]):
        return word
    if word.startswith("Their side "):         # ("Best when their side batted first", never "Best their side batted first")
        return "when t" + word[1:]
    return word[:1].lower() + word[1:]


def _teams(CAT) -> set:
    got = getattr(_teams, "_got", None)
    if got is None:
        got = _teams._got = set(CAT.every_team())
    return got


def split_best(t: pd.DataFrame, col: str, value: str, low_better: bool = False, dec: int = 1, count: str = "innings") -> str:
    """The "Who's best" line of a split chart (design/CHART_LINES.md): its best part with the number, from the same parts as its sentence (fair_parts); lower is better for economy."""
    ok = t[t[value].notna()]
    if len(ok) == 1:          # (nothing to be best of: "Best: Chasing, 0.0", after one innings, 30 December)
        return f"{'Only' if len(t) == 1 else 'An average only'} {'against ' + say(str(ok[col].iloc[0])) if col == 'opposition' else in_words(ok[col].iloc[0])} so far, {fmt(ok[value].iloc[0], dec)}"
    none, t = t[value].isna().all(), fair_parts(t, value, count)
    if value == "average" and count == "innings" and len(t) and not t[value].astype(float).max():          # (0 in every one of seven innings: "Best: Batting first and Chasing, 0.0 each", 30 December)
        return NO_RUNS
    return (SG.best_line([(say(SAID.get(say(str(r[col])), str(r[col]))), r[value]) for _, r in t.iterrows()], fmt=lambda v: fmt(v, dec), lower=low_better)
            or (NOT_YET if none else f"Not enough yet to name one (too few {count} in each)."))      # (why, not "never out" for a bowler or somebody out every time: 30 December)


def split_top(t: pd.DataFrame, col: str, value: str, low_better: bool = False, count: str = "innings"):
    """The part `split_best` names first, as it stands in the column (None when it names none)."""
    t = fair_parts(t, value, count)
    if len(t) < 2:
        return None
    return t.assign(_v=t[value].astype(float) * (1 if low_better else -1), _s=[say(str(x)) for x in t[col]]).sort_values(["_v", "_s"], kind="stable")[col].iloc[0]


def _luck(career, secs, player: str, side: str, by: str, d: pd.DataFrame, col: str, which, measure: str = "") -> dict | None:
    """Real or luck (round 9): the mark beside a split's best line. `d`: their innings as the split has them, the parts in
    the column `col`; `by`: which split it is (ccstats/luckgroups.py)."""
    if which is None:
        return None
    from . import round9 as R9
    return R9.split_mark(career, tuple(secs), player, side, by, which, True, None, measure, d.assign(**{by: d[col]}))


NO_RUNS = "No runs yet."
NOT_YET = "Not enough yet to name one (no average: never out in these innings)."


def bars(t: pd.DataFrame, label: str, value: str, notes) -> list[dict]:
    return [dict(label=str(r[label]), value=SG.clean(r[value]), note=n) for (_, r), n in zip(t.iterrows(), notes)]


def table(df: pd.DataFrame, first: str, bowling: bool, fifties_first: bool = False) -> dict:
    """The standard batting or bowling table as text, the same columns everywhere (Balls dropped: Overs says it)."""
    helps = BOWL_HELP if bowling else BAT_HELP
    df = df.drop(columns=["Balls"], errors="ignore")
    if not bowling and {"BF", "4s", "6s", "Inns", "NO"} <= set(df.columns):
        # (your request of 1 December, in place of a dot-ball % the cards can't give: how often they find the boundary,
        # and how long they stay in; after the sixes)
        df = df.copy()
        bdry, outs = df["4s"] + df["6s"], df["Inns"] - df["NO"]
        at = list(df.columns).index("6s") + 1
        df.insert(at, "Bdry balls %", np.where(df.BF > 0, bdry / df.BF.where(df.BF > 0) * 100, np.nan))
        df.insert(at + 1, "Balls/bdry", np.where(bdry > 0, df.BF / bdry.where(bdry > 0), np.nan))
        df.insert(at + 2, "Balls/out", np.where(outs > 0, df.BF / outs.where(outs > 0), np.nan))
    cols = list(df.columns)
    if fifties_first and "50" in cols and "100" in cols:
        i, j = cols.index("100"), cols.index("50")
        cols[i], cols[j] = cols[j], cols[i]
    rows = []
    for r in zip(*(df[c].tolist() for c in cols)):
        row = {}
        for c, v in zip(cols, r):
            if c == first:
                row[c] = str(v)
            elif c in DECIMALS:
                row[c] = fmt(v, DECIMALS[c])
            elif c in ("Mdns", "Dots"):
                row[c] = "–" if pd.isna(v) else str(int(v))
            elif isinstance(v, str):
                row[c] = v
            else:
                row[c] = "–" if pd.isna(v) else str(int(v))
        rows.append(row)
    return dict(cols=cols, first=first, help={c: helps.get(c, "") for c in cols}, rows=rows)


def tables(career, section: str, season: str):
    """The batting and bowling tables for a competition (and season), kept with the career (the engine's fielding
    table comes with them; the new site shows none of it)."""
    return kept(career, ("player_tables", section, season),
                lambda: player_tables(career, Scope(sections=[section], seasons=[season] if season else [])))


def _form(values, outs=None, labels=(), ids=()) -> dict:
    """Every innings oldest first, the rolling line over the last 10 (5 for a career under 20 innings), as the
    old site draws it: nothing until a full window; for batting runs over dismissals, for bowling the mean."""
    v = [int(x) for x in values]
    n = len(v)
    w = 10 if n >= 20 else 5
    roll: list = []
    for i in range(n):
        if i + 1 < w:
            roll.append(None)
            continue
        part = v[i + 1 - w:i + 1]
        if outs is None:
            roll.append(round(float(np.mean(part)), 2))
        else:
            o = sum(outs[i + 1 - w:i + 1])
            roll.append(round(sum(part) / o, 1) if o else None)       # (never out in them: no average)
    if outs is None:
        overall = round(float(np.mean(v)), 2) if n else None
    else:
        overall = round(sum(v) / sum(outs), 1) if sum(outs) else None
    return dict(values=v, rolling=roll, labels=list(labels), window=w, overall=overall, ids=[str(x) for x in ids])


# ------------------------------------------------------------------ the page
def _played(career) -> dict[str, list[int]]:
    """{player: the rows of career.matches they batted or bowled in, in order}, worked out once."""
    def make():
        at = dict(zip(career.matches.match_id.tolist(), range(len(career.matches))))
        played: dict[str, set] = {}
        for t in (career.batting, career.bowling):
            for p, i in zip(t.player.tolist(), t.match_id.tolist()):
                if i in at:
                    played.setdefault(p, set()).add(at[i])
        return {p: sorted(rows) for p, rows in played.items()}
    return KEEP.on_career(career, ("who_played_where",), make)


def _agreed(career) -> list[str]:
    """Every competition of the career, in the agreed order."""
    return KEEP.on_career(career, ("sections_in_order",), lambda: in_order(career.matches, career.matches.section.unique()))


def _years(career, secs: tuple) -> dict[str, set]:
    """{player: the April to March seasons they played these competitions in}, for the pages that show several formats together."""
    def make():
        m = career.matches
        here = m[m.section.isin(secs)]
        year = dict(zip(here.match_id.tolist(), SN.april_of(career, secs).map(year_label).tolist()))
        of = [year.get(i) for i in m.match_id.tolist()]
        return {p: got for p, rows in _played(career).items() if (got := {of[k] for k in rows} - {None})}
    return KEEP.on_career(career, ("years_played", secs), make)


def _where(career) -> dict[str, tuple[dict, dict]]:
    """{player: ({competition: how many matches there, in the order they first come}, {competition: its seasons they played})}, worked out once: which page a
    player opens on is asked for every one of them at each start (24 December: from the whole career's tables each time, 21 seconds before the first page)."""
    def make():
        m = career.matches
        secs, seasons = m.section.tolist(), m.season.tolist()
        out = {}
        for p, rows in _played(career).items():
            n: dict = {}
            when: dict = {}
            for k in rows:
                n[secs[k]] = n.get(secs[k], 0) + 1
                when.setdefault(secs[k], set()).add(seasons[k])
            out[p] = (n, when)
        return out
    return KEEP.on_career(career, ("who_where",), make)


def picks(career, player: str, section: str = "", season: str = "") -> tuple[str, str]:
    """The formats and season the page will show for what was asked: the formats ticked that the player played (else
    the one played most), "|"-joined in the agreed order, and the season if it's one of theirs (else ""). The page is
    kept under these, so a junk or unknown name in the address is the normal page straight away. Absent for a player
    who hasn't played."""
    here = _where(career)
    if player not in here:
        raise Absent(player)
    n, when = here[player]
    asked = set(section.split("|")) & set(n) if section else set()
    secs = [max(n, key=n.get)] if not asked else list(asked) if len(asked) == 1 else [s for s in _agreed(career) if s in asked]
    if season:
        season = season if season in (when[secs[0]] if len(secs) == 1 else _years(career, tuple(secs)).get(player, ())) else ""
    return "|".join(secs), season


_section_prints = MK.section_prints          # {competition: a fingerprint of everything a page takes from it}


def rest_print(career) -> str:
    """The fingerprint of what every page rests on, whatever it's about: what the win chances have learnt from the whole career (keep.learnt), your Data check choices, the
    names as they were read and the tables' columns."""
    from ccstats import local as L

    def make():
        import hashlib
        return hashlib.sha1(repr((KEEP.learnt(career), career.fixes.choices(), sorted(L._names_read.items()), KEEP._schema(career))).encode()).hexdigest()
    return KEEP.on_career(career, ("rests_on",), make)


def rests_on(career, key: tuple) -> str:
    """The fingerprint of all that a player's page rests on (server/cache.py: a page is carried over from the career's last state when it's the same): the
    competitions they have played in, in their agreed order, and what every page rests on. (Worked out once for all who have played in the same ones: 24 December, asked for
    every one of 4,200 players at each new match it took two seconds.)"""
    known, place = KEEP.on_career(career, ("rests_of",), lambda: ({}, {s: i for i, s in enumerate(_agreed(career))}))
    secs = tuple(sorted(_where(career)[key[1]][0], key=place.__getitem__))
    if secs not in known:
        import hashlib
        prints = _section_prints(career)
        known[secs] = hashlib.sha1(repr((rest_print(career), [(s, prints[s]) for s in secs])).encode()).hexdigest()
    return known[secs]


RESTS["player"] = rests_on


# every part of the page (a page sent before it's whole marks the ones still to come "working": progress.py); with
# several formats ticked, the blocks for each format too ("each.bat_innings", "each.bowl_innings", "each.profile")
PIECES = ["card", "bat_table", "bowl_table", "formats", "share", "won", "winners", "marks", "journey", "arc", "filters",
          "patterns", "batting", "bat_innings", "bowling", "bowl_innings", "story", "profile", "big", "countries", "bounce"]


def _role(career, ids, player: str, kind: str, role) -> dict | None:
    """The card's role and tags: where they bat and how much they bowl (analysis.role_labels), and what kind of batter
    and bowler they are, each with the line that earned it (ccstats.tags: the owner's request of 15 December). Who
    keeps wicket is worked out quietly and never shown."""
    from ccstats import tags as TG
    job = WF.jobs(career, KEEP.sections_of(career, ids)).get(player, "both")
    more = kept(career, ("tags", player, KEEP.ids_key(ids)), lambda: TG.player_tags(career, ids, player, kind, job))
    if role is None and not more:
        return None
    return SG.clean(dict(role=role.role if role is not None else "",
                         tags=[t for t in role.tags if t != "Wicketkeeper"] if role is not None else [],
                         usual_position=role.usual_position if role is not None else None, more=more))


def pending(into: dict, done: bool = False) -> list[str]:
    """The parts of a player page still to come (progress.py): every part not in it yet, and with several formats
    ticked the blocks for each format not in yet. (batting, bowling and their innings are set to None
    with the frame, and stay None for a player who didn't bat or bowl here: they're to come until the story is.)"""
    late = "story" not in into
    out = [p for p in PIECES if p not in into or (late and p in ("batting", "bat_innings", "bowling", "bowl_innings")
                                                 and into.get(p) is None)]
    if "each" in into and not done and "bounce" not in into:     # (every block for each format is in before bounce)
        out += [f"each.{k}" for k in ("bat_innings", "bowl_innings", "profile") if k not in into["each"]]
    return out


def kept_ids(career, key: tuple, ids, make, module: str):
    """A sum shared by every player's page in a competition (or season), worked out from those matches only: kept
    with the career, and under the exact contents of its matches (keep.by_matches), so new matches elsewhere leave it
    as it is."""
    return kept(career, key, lambda: KEEP.by_matches(career, key[0], ids, make, (module,), extra=key[1:]))


def page(career, player: str, section: str = "", season: str = "", into: dict | None = None, shown=None) -> dict:
    """Everything on one player's page; Absent when they haven't batted or bowled. `into`: filled as the page is
    worked out, and `shown()` called once its frame is in (progress.py)."""
    bat_all = of_player(career, "batting", player)
    bowl_all = of_player(career, "bowling", player)
    if bat_all.empty and bowl_all.empty:
        raise Absent(player)
    m = career.matches
    my_matches = m.iloc[_played(career)[player]]
    played = by_played(career, my_matches)
    team_of: dict = {}               # {a match of theirs: their side in it}
    for t in (bat_all, bowl_all):
        for mid, side in zip(t.match_id.tolist(), t.team.tolist()):
            team_of.setdefault(mid, side)
    teams = list(dict.fromkeys(team_of[i] for i in reversed(played.match_id.tolist())))[::-1]
    # the competitions in the agreed order (Tests, ODIs, T20Is, franchise, domestic); the page opens on the one played most
    here = set(my_matches.section.tolist())
    order = [s for s in _agreed(career) if s in here]
    # the formats ticked (your answer of 17 November: tick any, counted together), in the agreed order; the page opens
    # on the one played most, and ticks carried over from another page keep only the formats this player played
    asked = set(section.split("|")) if section else set()
    secs = [s for s in order if s in asked] or [my_matches.section.value_counts().index[0]]
    several = len(secs) > 1
    if several:   # seasons are April-to-March years, a league or tournament whole in the year most of it is played in
        season_of = SN.april_of(career, secs).map(year_label)
        seasons = sorted({season_of[i] for i in my_matches[my_matches.section.isin(secs)].match_id}, reverse=True)
    else:
        season_of = None
        seasons = sorted(my_matches[my_matches.section == secs[0]].season.unique(), reverse=True)
    season = season if season in seasons else ""
    section = " + ".join(secs)
    out: dict = into if into is not None else {}
    out.update(player=player, teams=teams, matches=len(my_matches), missing={}, ticked=secs,
               section=section, season=season or "All seasons", sections=order, seasons=["All seasons"] + seasons)

    def piece(name, fn):
        try:
            out[name] = SG.clean(fn())
        except Exception as e:  # noqa: BLE001 - one part that can't be worked out never stops the others
            out[name] = None
            out["missing"][name] = f"Couldn't be worked out ({type(e).__name__}: {e})"

    # the page's frame first (its tabs and the role they open on), so a page sent before it's whole (progress.py)
    # has its tabs; then its parts
    if several:
        ctx = _several_frame(career, player, out, secs, season, season_of, bat_all, bowl_all)
    else:
        ids = KEEP.ids_in(career, section, season)
        bat_t, bowl_t, _, base = tables(career, section, season)
        kind = base.kind
        inns = A.batting_innings(career, ids, player)
        spells = A.bowling_spells(career, ids, player)
        roles = kept(career, ("roles", section, season), lambda: A.role_labels(career, ids, kind).set_index("player"))
        role = roles.loc[player] if player in roles.index else None
        # (who keeps wicket is worked out quietly and never shown: no "Wicketkeeper" tag)
        out["role"] = _role(career, ids, player, kind, role)
        _tabs(out, role, inns, bat_all, bowl_all)
        out["batting"] = out["bowling"] = out["bat_innings"] = out["bowl_innings"] = None
    if shown:
        shown()
    by_order = lambda df: df.assign(_o=df.section.map(order.index)).sort_values("_o", kind="stable").drop(columns="_o")  # noqa: E731
    piece("card", lambda: _card(career, player, my_matches, bat_all, bowl_all))
    # no fielding anywhere on the new site (14 November): the record's catches and stumpings columns go
    bat_rec = by_order(A.batting_record(career, my_matches.match_id, player)).drop(columns=["Ct", "St"])
    bowl_rec = by_order(A.bowling_record(career, my_matches.match_id, player))
    piece("bat_table", lambda: table(bat_rec, "section", False) if len(bat_rec) else None)
    piece("bowl_table", lambda: table(bowl_rec, "section", True) if len(bowl_rec) else None)
    piece("formats", lambda: _formats(career, player) if len(bat_rec) > 1 else None)
    piece("share", lambda: SG.rows(PL.team_share(career, player), ["section", "season", "team", "matches", "team_matches", "runs",
                                                                   "team_runs", "run_share", "wickets", "team_wickets", "wicket_share"]))
    piece("won", lambda: _won(career, player, my_matches, team_of))
    piece("winners", lambda: _winners(career, player, my_matches, team_of, out["won"]))
    piece("marks", lambda: _marks(career, player))
    piece("journey", lambda: SG.rows(E.journey(career, player), ["first", "last", "team", "section", "season", "matches", "runs", "wickets"]))

    def last_parts():
        # the Story tab's parts come last, so the tab the page opens on (Overview, Batting or Bowling) is in first
        piece("arc", lambda: _arc(career, player, secs))
        # what you can narrow his record to (your request of 1 December): any of his series and opponents, ticked
        # together
        piece("filters", lambda: PF.options(career, player))
        piece("patterns", lambda: _patterns(career, player, secs, season, season_of, my_matches))
    if several:
        _several(career, player, out, piece, secs, season, season_of, my_matches, ctx)
        last_parts()
        return out
    if len(inns):
        piece("batting", lambda: dict(_batting(career, player, section, season, ids, inns, bat_t, kind), stretch=_stretch(career, player, [section], "bat")))
        piece("bat_innings", lambda: _by_innings(career, player, section, season, ids, kind, bowling=False))
    if len(spells):
        piece("bowling", lambda: dict(_bowling(career, player, section, season, ids, spells, bowl_t, kind), stretch=_stretch(career, player, [section], "bowl")))
        piece("bowl_innings", lambda: _by_innings(career, player, section, season, ids, kind, bowling=True))
    # attributes and the scout report: for the competition (every season of it), not one season
    piece("profile", lambda: _profile(kept(career, ("profile", section, player), lambda: AT.profile(career, section, player))))
    # the moments that matter, in the competition (every season of it): big games, each country, after a poor game
    sec_ids = KEEP.set_in(career, section)
    piece("big", lambda: _big(career, player, section, sec_ids))
    piece("countries", lambda: _countries(career, player, section, sec_ids))
    piece("bounce", lambda: _bounce(career, player, section, sec_ids))
    piece("story", lambda: _story(career, player, section, season, ids, kind, my_matches))
    last_parts()
    return out


def filtered(career, player: str, section: str = "", season: str = "", series: list[str] | None = None,
             opponents: list[str] | None = None) -> dict:
    """Their record in the matches you pick (your request of 1 December): the series ticked (else the page's competitions
    and season), against the opponents ticked (else anyone). Absent for a player who hasn't played."""
    section, season = picks(career, player, section, season)
    secs = section.split("|")
    season_of = SN.april_of(career, secs).map(year_label) if len(secs) > 1 else None
    opts = PF.options(career, player)
    series = [x for x in (series or []) if x in {o["key"] for o in opts["series"]}]
    opponents = [x for x in (opponents or []) if x in set(opts["opponents"])]
    ids = PF.match_ids(career, player, series, opponents, secs, season, season_of)
    r = PF.record(career, player, ids)
    labels = {o["key"]: o["label"] for o in opts["series"]}
    where = (", ".join(labels[k] for k in series) if series else
             " + ".join(secs) + (f", {season}" if season else ", every season"))
    out = dict(player=player, series=series, opponents=opponents, matches=r["matches"],
               said=f"{player} in {where}" + (f", against {', '.join(opponents)}" if opponents else ""))
    if not r["matches"]:
        out["none"] = "They didn't play in any match those picks leave. Tick fewer, or clear the filters."
        return SG.clean(out)

    def line(x, bowling: bool) -> list:
        if x is None:
            return ["–"] * (7 if bowling else 9)
        if bowling:
            return [x["innings"], f"{x['balls'] // 6}.{x['balls'] % 6}" if x["balls"] % 6 else f"{x['balls'] // 6}",
                    x["runs"], x["wickets"], x["best"], fmt(x["average"], 2), fmt(x["economy"], 2)]
        return [x["innings"], x["not_outs"], x["runs"], x["high"], fmt(x["average"], 2), fmt(x["strike_rate"], 1),
                x["fifties"], x["hundreds"], fmt(x["bdry_balls_pct"], 1)]
    BAT = ["Inns", "NO", "Runs", "HS", "Avg", "SR", "50", "100", "Bdry balls %"]
    BOWL = ["Inns", "Overs", "Runs", "Wkts", "Best", "Avg", "Econ"]
    # (each stat by its one name; what every average, strike rate and economy is made from goes with its row, for the
    # sum on hover)
    def parts(bat, bowl) -> dict:
        return dict(**(dict(runs=bat["runs"], outs=bat["innings"] - bat["not_outs"], bf=bat["balls"], inns=bat["innings"]) if bat else {}),
                    **(dict(bruns=bowl["runs"], wkts=bowl["wickets"], bballs=bowl["balls"], binns=bowl["innings"]) if bowl else {}))
    out["batting"] = r["batting"] and _table(["Mat"] + BAT, [[r["matches"]] + line(r["batting"], False)], set(range(10)),
                                             parts=[parts(r["batting"], None)])
    out["bowling"] = r["bowling"] and _table(["Mat"] + BOWL, [[r["matches"]] + line(r["bowling"], True)], set(range(8)) - {5},
                                             parts=[parts(None, r["bowling"])])
    # (batting columns only when he batted in these matches, bowling only when he bowled)
    has_bat, has_bowl = r["batting"] is not None, r["bowling"] is not None
    for name, what in (("by_series", "Series"), ("by_opponent", "Opponent")):
        rows = r["series"] if name == "by_series" else r["opponents"]
        # (one name, "Avg", for both: the one after "Wkts" is the bowling average, as in every table of both)
        cols = [what, "Mat"] + (["Runs", "HS", "Avg"] if has_bat else []) + (["Wkts", "Best", "Avg"] if has_bowl else [])
        out[name] = _table(cols, [[x["what"], x["matches"]]
                                  + (([x["batting"]["runs"], x["batting"]["high"], fmt(x["batting"]["average"], 2)]
                                      if x["batting"] else ["–"] * 3) if has_bat else [])
                                  + (([x["bowling"]["wickets"], x["bowling"]["best"], fmt(x["bowling"]["average"], 2)]
                                      if x["bowling"] else ["–"] * 3) if has_bowl else []) for x in rows],
                           set(range(1, len(cols))), parts=[parts(x["batting"], x["bowling"]) for x in rows])
    out["games"] = _table(["Date", "Opponent", "Series", "Batting", "Bowling", "Result"],
                          [[f"{g['date']:%d %b %Y}", g["opponent"], g["series"], g["batting"], g["bowling"], g["result"]]
                           for g in r["games"]], set(), links=[g["id"] for g in r["games"]])
    return SG.clean(out)


PATTERN_ROWS = (   # (situation, the row for it, the row it's compared with)
    ("bounce", "After a failure", "Every innings"),
    ("starters", "First match of a series", "Later matches of those series"),
    ("settling", "First season here", "The seasons after"),
    ("halves", "First half of a season", "Second half of a season"))


def _patterns(career, player: str, secs: list[str], season: str, season_of, my_matches) -> list[dict]:
    """How they do in four situations (your requests of 1 December; ccstats/patterns.py), each ticked competition on
    its own: after a failure, the first match of a series, their first season in the competition, and the first half of
    a season, each against the rest. The season picked counts for all but the first season, which needs them all."""
    from ccstats import patterns as PT
    out = []
    for sec in secs:
        if not my_matches.section.eq(sec).any():
            continue
        every = KEEP.ids_in(career, sec)
        here = every if not season else KEEP.ids_in(career, sec, season) if season_of is None else every[every.map(season_of) == season]
        if not len(here):
            continue
        alone = len(secs) > 1
        whole = kept(career, ("patterns", sec, "", player), lambda: PT.player(career, every, player, alone))
        p = whole if not season else kept(career, ("patterns", sec, season, player), lambda: PT.player(career, here, player, alone))
        tables, job = {}, WF.jobs(career, sec).get(player, "both")
        for side in ("bat", "bowl") if job == "both" else (job,):       # (a bowler's bowling, a batter's batting)
            if not p.get(side) and not whole.get(side):
                continue
            rows, parts, lucks = [], [], []
            for key, this, rest in PATTERN_ROWS:
                pair = (whole if key == "settling" else p).get(side) or {}
                pair = pair.get(key)
                if not pair:
                    continue
                from . import round9 as R9
                lucks += [R9.split_mark(career, (sec,), player, side, key, "after" if key == "bounce" else "first", None,
                                        None if key == "settling" else here), None]
                for label, x in ((this, pair["this"]), (rest, pair["rest"])):
                    if side == "bat":
                        rows.append([label, x["innings"], x["runs"], fmt(x["average"], 2), fmt(x["strike_rate"], 1)])
                        parts.append(dict(runs=x["runs"], outs=x["outs"], bf=x["balls"], inns=x["innings"]))
                    else:
                        rows.append([label, x["matches"], x["wickets"], x["runs"], fmt(x["average"], 2), fmt(x["economy"], 2)])
                        parts.append(dict(bruns=x["runs"], wkts=x["wickets"], bballs=x["balls"], binns=x["matches"]))
            if rows:
                cols = ["", "Inns", "Runs", "Avg", "SR"] if side == "bat" else ["", "Mat", "Wkts", "Runs", "Avg", "Econ"]
                tables[side] = _table(cols, rows, set(range(1, len(cols))), parts=parts)
                tables[side]["luck"] = lucks
        if tables:
            out.append(dict(section=sec, **tables,
                            note=(("A failure: a match without a wicket; the next match is counted. " if job == "bowl" else
                                   f"A failure: out for under {PT.FAIL_UNDER}; the next innings is counted. " if job == "bat" else
                                   f"A failure: out for under {PT.FAIL_UNDER} (bowling: a match without a wicket); the next innings (or match) is counted. ") +
                                  f"A series: a bilateral series, or a tournament or "
                                  f"league season, where they played at least twice. Their first season in {sec} counts "
                                  f"only when the career saw {sec} before it, and a later season follows. The halves "
                                  f"split their team's league games each season by date, knockouts left out.")))
    return out


def _table(cols, rows, num, links=None, parts=None) -> dict:
    from .teampage import table as tt
    return tt(cols, rows, num=num, links=links, parts=parts)


def _arc(career, player: str, secs: list[str]) -> dict:
    """Career arc (stage 5): in each ticked competition, the player against the usual curve of players' careers there
    (ahead of it, on it or behind it), from Insights · Career arc."""
    from ccstats import arc as ARC
    from .insightspage import arc_verdicts
    lines = []
    for sec in secs:
        v = arc_verdicts(career, sec)
        does = WF.jobs(career, sec).get(player, "both")
        v = rows_of(career, v, "player", player)
        for r in v[v.job.isin(["bat", "bowl"] if does == "both" else [does])].sort_values("job", kind="stable").itertuples():
            lines.append(dict(section=sec, verdict=r.verdict, text=ARC.sentence(r, sec)))
    out = dict(lines=lines, for_="Shows whether they are getting better faster or slower than players usually do over "
                                 "a career here, so you can tell a normal dip from a real decline.")
    if not lines:
        out["none"] = (f"Needs two seasons here with {ARC.LEAST}+ innings (and enough other players to draw the usual "
                       "curve) before their arc can be compared.")
    return out


def year_label(y) -> str:
    """The April-to-March year 2026 as "2026–27"."""
    return f"{int(y)}–{str(int(y) + 1)[2:]}"


def _tabs(out, role, inns, bat_all, bowl_all) -> None:
    """The tabs (your answer of 14 November): an Overview, then each kind of stats on its own tab with everything of that
    kind, then the Story; the page opens on the player's main job (a batter on Batting, a bowler on Bowling, an
    all-rounder on the Overview)."""
    batted = bool(bat_all.did_bat.any())
    bowled = bool((bowl_all.balls > 0).any())
    out["tabs"] = ["Overview"] + (["Batting"] if batted else []) + (["Bowling"] if bowled else []) + ["Story"]
    job = role.role if role is not None else ("Bowler" if inns.empty or inns.position.median() >= 8 else "")
    out["open"] = ("Bowling" if job == "Bowler" and bowled else "Overview" if job == "All-rounder" or not batted
                   else "Batting")


def _sum_bat(tabs: list[pd.DataFrame]) -> pd.DataFrame:
    """Batting tables of several formats added up, player by player: the counts added, the rates worked out again from
    them, runs above average added (each format's against its own average)."""
    t = pd.concat([x for x in tabs if len(x)], ignore_index=True)
    if t.empty:
        return t
    cnt = ["matches", "innings", "runs", "balls", "outs", "not_outs", "fours", "sixes", "fifties", "hundreds", "ducks",
           "boundary_runs", "runs_above_average"]
    b = t.groupby("player", sort=False)[cnt].sum()
    hs = t.dropna(subset=["high_score"])
    hs = hs.assign(_r=hs.high_score * 2 + ~hs.high_score_out.astype(bool)).sort_values("_r", kind="stable").groupby("player").tail(1)
    b = b.join(hs.set_index("player")[["high_score", "high_score_out"]])
    b["average"] = np.where(b.outs > 0, b.runs / b.outs.replace(0, np.nan), np.nan)
    b["strike_rate"] = np.where(b.balls > 0, b.runs / b.balls.replace(0, np.nan) * 100, np.nan)
    b["fifty_plus"] = b.fifties + b.hundreds
    b["boundary_pct"] = np.where(b.runs > 0, b.boundary_runs / b.runs.replace(0, np.nan) * 100, np.nan)
    b["high_score_text"] = ["" if pd.isna(h) else f"{int(h)}{'' if o else '*'}" for h, o in zip(b.high_score, b.high_score_out)]
    return b.reset_index()


def _sum_bowl(tabs: list[pd.DataFrame]) -> pd.DataFrame:
    """Bowling tables of several formats added up, player by player (best figures: the best of each format's)."""
    t = pd.concat([x for x in tabs if len(x)], ignore_index=True)
    if t.empty:
        return t
    cnt = ["innings", "balls", "runs", "wickets", "hauls", "five_fors", "runs_saved"]
    w = t.groupby("player", sort=False)[cnt].sum()
    fig = t.best.str.split("/", expand=True).astype(int)
    w["best"] = t.assign(_k=fig[0] * 1000 - fig[1]).sort_values("_k", kind="stable").groupby("player").tail(1).set_index("player").best
    w["economy"] = w.runs / w.balls * 6
    w["strike_rate"] = np.where(w.wickets > 0, w.balls / w.wickets.replace(0, np.nan), np.nan)
    w["average"] = np.where(w.wickets > 0, w.runs / w.wickets.replace(0, np.nan), np.nan)
    return w.reset_index()


def _weighted_compare(parts: list[tuple[dict | None, float]]) -> dict | None:
    """Where they rank among everyone, formats ticked together (your answer of 17 November): each format's own rank
    (among its batters with 3 or more innings), weighted by their innings in it."""
    parts = [(c, w) for c, w in parts if c and c.get("values") and w]
    if not parts:
        return None
    keys = list(dict.fromkeys(k for c, _ in parts for k in c["values"]))
    vals = {}
    for k in keys:
        got = [(c["values"][k], w) for c, w in parts if k in c["values"]]
        vals[k] = round(sum(v * w for v, w in got) / sum(w for _, w in got))
    top_k = max(vals, key=lambda k: vals[k])
    return dict(pool=int(sum(c["pool"] for c, _ in parts)), values=vals,
                is_="Where they rank among the batters with 3 or more innings, measure by measure (100 is the best): each "
                    "format against its own batters, weighted by their innings in it.",
                best_label="Their strongest", best=f"{top_k}: better than or level with {vals[top_k]}% of them",
                for_="Shows what kind of batter they are against everyone else in these formats.")


def _merge_danger(frames: list[pd.DataFrame]) -> pd.DataFrame | None:
    """The danger bands of several formats of one length, put together: their own share from their dismissals in
    every format; every batter's share is each format's own, weighted by their dismissals in it."""
    frames = [d for d in frames if d.attrs.get("dismissals", 0)]
    if not frames:
        return None
    n = sum(d.attrs["dismissals"] for d in frames)
    out = frames[0][["zone"]].copy()
    out["outs"] = sum(d.outs.values for d in frames)
    out["pct"] = out.outs / n * 100
    out["all_pct"] = sum(d.all_pct.fillna(0).values * d.attrs["dismissals"] for d in frames) / n
    out.attrs.update(dismissals=n, kind=frames[0].attrs["kind"])
    return out


def _merge_funnel(frames: list[pd.DataFrame]) -> pd.DataFrame | None:
    """The funnel of several formats of one length, put together: their own share from their innings in every format;
    every batter's is each format's own, weighted by their innings in it."""
    frames = [d for d in frames if d.attrs.get("innings", 0)]
    if not frames:
        return None
    n = sum(d.attrs["innings"] for d in frames)
    wt = [d.attrs["innings"] / n for d in frames]

    def weigh(col):
        num = sum(d[col].fillna(0).values * w * d[col].notna().values for d, w in zip(frames, wt))
        den = sum(w * d[col].notna().values for d, w in zip(frames, wt))
        return np.where(den > 0, num / np.where(den > 0, den, 1), np.nan)
    f0 = frames[0]
    out = f0[["mark", "highlight", "key_from"]].copy()
    out["innings"] = sum(d.innings.values for d in frames)
    out["pct"] = out.innings / n * 100
    out["all_pct"] = weigh("all_pct")
    out["all_from_prev"] = weigh("all_from_prev")
    out["all_from_key"] = weigh("all_from_key")
    reached = dict(zip(out.mark, out.innings))
    prev = [None] + list(out.innings[:-1])
    out["from_prev"] = [r / p * 100 if p else np.nan for r, p in zip(out.innings, prev)]
    out["from_key"] = [reached[mk] / reached[int(k)] * 100 if k and reached.get(int(k)) else np.nan
                       for mk, k in zip(out.mark, out.key_from)]
    out.attrs.update(innings=n, kind=f0.attrs["kind"], keys=f0.attrs["keys"])
    if f0.attrs["kind"] == "t20":
        h, fi = sum(d.attrs["hundreds"] for d in frames), sum(d.attrs["fifties"] for d in frames)
        a = [(d.attrs["all_fifty_to_100"], w) for d, w in zip(frames, wt) if np.isfinite(d.attrs["all_fifty_to_100"])]
        out.attrs.update(hundreds=h, fifties=fi, fifty_to_100=h / fi * 100 if fi else np.nan,
                         all_fifty_to_100=sum(v * w for v, w in a) / sum(w for _, w in a) if a else np.nan)
    return out


# the parts that follow one format's rules, or set them against everyone with that format's own measures: with several
# formats ticked, one block per format (always for these; the rest only when the formats differ in length)
# (the places in the order, conversion and the walk in count any competitions together since 23 December, each against its own usual)
EACH_LENGTH_BAT = ("danger", "funnel", "consistency", "streaks")
EACH_LENGTH_BOWL = ("match_pattern", "with_without", "streaks")


def _several_frame(career, player, out, secs, season, season_of, bat_all, bowl_all) -> dict:
    """The page for several formats ticked together (your answers of 17 November): every number, chart and table counts
    them together; where they rank among everyone and runs above average go by each format's own average, weighted by
    their innings in it; the parts that only mean one format (rank over time, attributes and the scout report, innings
    by innings, comparing seasons, batting positions, and the parts that follow one length of game when the formats
    differ in length) show each ticked format on its own."""
    m = career.matches
    label = out["section"]
    sel = m[m.section.isin(secs)]
    if season:
        sel = sel[sel.match_id.map(season_of) == season]
    ids = sel.match_id
    per: dict = {}
    for s in secs:
        ids_s = sel[sel.section == s].match_id
        if not (bat_all.match_id.isin(set(ids_s)).any() or bowl_all.match_id.isin(set(ids_s)).any()):
            continue   # not in this format in that year
        only = tuple(sorted(ids_s)) if season else ()
        bt, wt, _, base = kept(career, ("player_tables", s, season),
                               lambda: player_tables(career, Scope(sections=[s], only=only)))
        per[s] = dict(ids=ids_s, bat_t=bt, bowl_t=wt, kind=base.kind,
                      inns=A.batting_innings(career, ids_s, player), spells=A.bowling_spells(career, ids_s, player))
    out["batting"] = out["bowling"] = out["bat_innings"] = out["bowl_innings"] = out["profile"] = None
    out["each"] = {}
    inns = A.batting_innings(career, ids, player)
    inns = inns.assign(season=inns.match_id.map(season_of))
    spells = A.bowling_spells(career, ids, player)
    spells = spells.assign(season=spells.match_id.map(season_of))
    one_length = len({p["kind"] for p in per.values()}) == 1
    out["one_length"] = one_length
    main = max(per, key=lambda s: len(per[s]["inns"]) + len(per[s]["spells"])) if per else secs[0]
    kind = per[main]["kind"] if per else "t20"
    role = None
    if per:
        roles = kept(career, ("roles", main, season), lambda: A.role_labels(career, per[main]["ids"], kind).set_index("player"))
        role = roles.loc[player] if player in roles.index else None
    out["role"] = _role(career, per[main]["ids"] if per else ids, player, kind, role)
    _tabs(out, role, inns, bat_all, bowl_all)
    return dict(label=label, ids=ids, per=per, inns=inns, spells=spells, one_length=one_length, main=main, kind=kind)


def _several(career, player, out, piece, secs, season, season_of, my_matches, ctx: dict) -> None:
    """The rest of the page for several formats ticked together, after its frame (_several_frame)."""
    label, ids, per, inns, spells = ctx["label"], ctx["ids"], ctx["per"], ctx["inns"], ctx["spells"]
    one_length, kind = ctx["one_length"], ctx["kind"]
    m = career.matches

    def each(fn, which: list[str]) -> list[dict]:
        """One block per format; one that can't be worked out says so and never stops the others."""
        got = []
        for s in which:
            try:
                got.append(dict(section=s, data=SG.clean(fn(s, per[s]))))
            except Exception as e:  # noqa: BLE001
                got.append(dict(section=s, data=None, missing=f"Couldn't be worked out ({type(e).__name__}: {e})"))
        return got

    if len(inns):
        bat_t = _sum_bat([p["bat_t"] for p in per.values()])

        def batting():
            b = _batting(career, player, label, season, ids, inns, bat_t, kind, season_of, secs)
            part = {s: kept(career, ("bat_rules", player, s, season),
                            lambda: _own_rules(career, p["ids"], player, p["inns"], p["bat_t"], p["kind"]))
                    for s, p in per.items() if len(p["inns"])}
            b["compare"] = _weighted_compare([(part[s].get("compare"), len(per[s]["inns"])) for s in part])
            if one_length:
                b["danger"] = _danger(career, ids, player, dz=_merge_danger([PD.danger_zones(career, per[s]["ids"], player) for s in part]))
                b["funnel"] = _funnel(career, ids, player, fn=_merge_funnel([PD.funnel(career, per[s]["ids"], player) for s in part]))
            b["each"] = {k: [dict(section=s, data=part[s][k]) for s in part if part[s][k] is not None]
                         for k in (() if one_length else EACH_LENGTH_BAT)}
            for k in b["each"]:
                b[k] = None
            b["stretch"] = _stretch(career, player, [s for s, p in per.items() if len(p["inns"])], "bat")
            return b
        piece("batting", batting)
        out["each"]["bat_innings"] = each(lambda s, p: _by_innings(career, player, s, season, p["ids"], p["kind"], bowling=False),
                                          [s for s, p in per.items() if len(p["inns"])])
    if len(spells):
        bowl_t = _sum_bowl([p["bowl_t"] for p in per.values()])

        def bowling():
            w = _bowling(career, player, label, season, ids, spells, bowl_t, kind, season_of, secs, one_length)
            w["each"] = {}
            if not one_length:
                part = {s: kept(career, ("bowl_part", player, s, season), lambda: _bowl_rules(career, player, s, season, p["ids"], p["spells"], p["kind"]))
                        for s, p in per.items() if len(p["spells"])}
                w["each"] = {k: [dict(section=s, data=part[s][k]) for s in part if part[s][k] is not None]
                             for k in EACH_LENGTH_BOWL}
                for k in EACH_LENGTH_BOWL:
                    w[k] = None
            w["stretch"] = _stretch(career, player, [s for s, p in per.items() if len(p["spells"])], "bowl")
            return w
        piece("bowling", bowling)
        out["each"]["bowl_innings"] = each(lambda s, p: _by_innings(career, player, s, season, p["ids"], p["kind"], bowling=True),
                                           [s for s, p in per.items() if len(p["spells"])])

    def story():
        mis = [_impacts(career, s, season, p["ids"]) for s, p in per.items()]
        mi = pd.concat(mis, ignore_index=True) if mis else None
        st = _story(career, player, label, season, ids, kind, my_matches, mi=mi, secs=secs, label=season_of, one_length=one_length)
        st["compare"] = None
        st["each"] = dict(compare=[dict(section=s, data=_compare(career, player, s, my_matches, WF.jobs(career, s).get(player, "both"))) for s in per])
        if not one_length:   # the milestones and the big days follow each format's own marks
            st["each"].update(milestones=[dict(section=s, data=_milestones(career, s, season, p["ids"], player)) for s, p in per.items()],
                              fires=[dict(section=s, data=_fires(career, s, season, p["ids"], player)) for s, p in per.items()])
        return st
    out["each"]["profile"] = each(lambda s, p: _profile(kept(career, ("profile", s, player), lambda: AT.profile(career, s, player))), list(per))
    sec_ids = set(m[m.section.isin(secs)].match_id)
    piece("big", lambda: _big(career, player, label, sec_ids))
    piece("countries", lambda: _countries(career, player, label, sec_ids))
    piece("bounce", lambda: _bounce(career, player, label, sec_ids))
    piece("story", story)       # (the Story tab's parts last: the tab the page opens on is in first)


def _profile(p: dict) -> dict:
    """The attributes chart with its three lines (design/CHART_LINES.md): the player's top attribute of those shown."""
    a = p.get("attributes") or {}
    shown = [x for k in (p.get("show") or ["bat", "bowl"]) for x in (a.get(k) or []) if x.get("score") is not None]
    top = max(shown, key=lambda x: x["score"]) if shown else None
    return dict(p, is_="Their attributes here out of 20, each measured against everyone in the competition (10 is the middle).",
                best_label="Their best", best=f"{top['name']}: {top['score']:.0f} out of 20" if top else "too little cricket here to mark them yet",
                for_="Their strengths and weaknesses at a glance, the way the game's own player screens show them.")


def _bat_text(x: dict) -> str:
    return made_at(x["runs"], x["average"]) if x["innings"] else "–"


def _bowl_text(x: dict) -> str:
    return made_at(x["wickets"], x["average"], bat=False) if x["spells"] else "–"


def _big(career, player, section, ids) -> dict | None:
    """Big-match player: their finals, semi-finals, qualifiers, eliminators and other knockouts and their series
    deciders here, against every other game (from 3 big games)."""
    big: set = set()                # (each competition's own: a page of several puts them together)
    for sec in KEEP.sections_of(career, ids):
        big |= kept_ids(career, ("big_games", sec), KEEP.set_in(career, sec), lambda sec=sec: MO.big_match_ids(career, KEEP.set_in(career, sec)), "ccstats.moments")
    bm = MO.big_match(career, ids, players=[player], big=big)
    if bm.empty:
        n = len(big & set(of_player(career, "batting", player, ids).match_id))
        return dict(none=f"{count(n, 'big game') if n else 'No big games'} in {section} so far (knockouts and series deciders): the comparison shows "
                         f"from {MO.BIG_MIN}.")
    rows = []
    for r in bm.itertuples():
        rows.append(dict(team=r.team, big=int(r.big), ordinary=int(r.ordinary), big_bat=_bat_text(r.big_bat),
                         ord_bat=_bat_text(r.ord_bat), big_bowl=_bowl_text(r.big_bowl), ord_bowl=_bowl_text(r.ord_bowl),
                         big_sr=fmt(r.big_bat["strike_rate"]), ord_sr=fmt(r.ord_bat["strike_rate"]),
                         big_econ=fmt(r.big_bowl["economy"], 2), ord_econ=fmt(r.ord_bowl["economy"], 2)))
    return dict(none="", rows=rows, section=section)


def _countries(career, player, section, ids) -> dict | None:
    """Their record in each country (a national side's) or at each ground (a franchise's or county's): neutral
    grounds a row of their own."""
    bh = MO.by_host(career, ids, players=[player])
    if bh.empty:
        return None
    nation = bool(len(bh)) and all(t in FX.NATIONS for t in bh.team)
    rows, hosts = [], list(bh.sort_values(["matches", "host"], ascending=[False, True]).itertuples())
    for r in hosts:
        place = "Neutral grounds" if not r.host else (r.host if nation else f"{poss(r.host)} ground")
        home = bool(r.host) and r.host == r.team
        rows.append([place + (" (home)" if home else ""), int(r.matches), r.bat["runs"], fmt(r.bat["average"]),
                     fmt(r.bat["strike_rate"]), r.bowl["wickets"], fmt(r.bowl["average"]), fmt(r.bowl["economy"], 2)])
    parts = [dict(runs=r.bat["runs"], outs=r.bat["outs"], bf=r.bat["balls"], inns=r.bat["innings"], bruns=r.bowl["runs"],
                  bballs=r.bowl["balls"], wkts=r.bowl["wickets"], binns=r.bowl["spells"]) for r in hosts]
    from . import round9 as R9
    secs = KEEP.sections_of(career, ids)
    lucks = {side: [R9.split_mark(career, secs, player, side, "host", r.host, None, ids) if n(r) else None for r in hosts]
             for side, n in (("bat", lambda r: r.bat["innings"]), ("bowl", lambda r: r.bowl["spells"]))}
    return dict(cols=["Where", "Mat", "Runs", "Avg", "SR", "Wkts", "Avg", "Econ"], rows=rows,
                num=[1, 2, 3, 4, 5, 6, 7], hi=[], links=[], nation=nation, parts=parts, lucks=lucks)


def _bounce(career, player, section, ids) -> dict:
    """Bounce-back: the game after a poor one (out for a duck or under 10; no wicket for 30 or more), against their
    usual, from 3 poor games."""
    bb = MO.bounce_back(career, ids, player)
    out = {}
    b = bb["bat"]
    if b["poor"]:
        out["bat"] = dict(shown=b["shown"], poor=b["poor"], followed=b["followed"],
                          after=_bat_text(b["after"]), usual=_bat_text(b["usual"]),
                          after_avg=b["after"]["average"], usual_avg=b["usual"]["average"],
                          line=(f"After their {count(b['poor'], 'innings', 'innings')} out for under {MO.LOW} in {section}, their "
                                f"next game brought {_bat_text(b['after'])} (their usual: {_bat_text(b['usual'])})."
                                if b["shown"] else f"{count(b['poor'], 'poor innings', 'poor innings')} so far (out for under "
                                f"{MO.LOW}): this shows from {MO.BOUNCE_MIN}."))
    w = bb["bowl"]
    if w["poor"]:
        out["bowl"] = dict(shown=w["shown"], poor=w["poor"], followed=w["followed"],
                           after=_bowl_text(w["after"]), usual=_bowl_text(w["usual"]),
                           after_avg=w["after"]["average"], usual_avg=w["usual"]["average"],
                           line=(f"After their {count(w['poor'], 'spell')} without a wicket for {MO.DEAR} or more in {section}, "
                                 f"their next game brought {_bowl_text(w['after'])} (their usual: {_bowl_text(w['usual'])})."
                                 if w["shown"] else f"{count(w['poor'], 'expensive spell')} so far (no wicket for {MO.DEAR} "
                                 f"or more): this shows from {MO.BOUNCE_MIN}."))
    return out


def _card(career, player, my_matches, bat_all, bowl_all) -> dict:
    date = of_matches(career, "date")
    # their innings, the earliest first: (date, innings, runs, out)
    bats = sorted(((date[i], n, k, r, bool(o)) for k, (i, n, r, o, did) in enumerate(zip(*(bat_all[c].tolist() for c in ("match_id", "innings_no", "runs", "out", "did_bat")))) if did))
    bats = [(r, o) for *_, r, o in bats]
    spells = [(w, r) for w, r, b in zip(*(bowl_all[c].tolist() for c in ("wickets", "runs", "balls"))) if b > 0]
    last_best = lambda xs, key: max(reversed(xs), key=key)   # noqa: E731 - (the last of several as good)
    said = lambda x: f"{int(x[0])}{'' if x[1] else '*'}"   # noqa: E731
    ach = kept(career, ("achievements",), lambda: PD.achievements(career))
    mine = rows_of(career, ach, "player", player)
    badges: dict = {}
    for b, d in zip(mine.badge.tolist(), mine.detail.tolist()):
        badges.setdefault(b, []).append(str(d))
    return dict(job=WF.jobs(career).get(player, "both"), matches=len(my_matches), sections=int(my_matches.section.nunique()), runs=int(sum(r for r, _ in bats)),
                best_score=said(last_best(bats, lambda x: x[0] * 2 + (not x[1]))) if bats else "–",
                wickets=int(sum(w for w, _ in spells)),
                best_bowling=(lambda x: f"{int(x[0])}/{int(x[1])}")(last_best(spells, lambda x: x[0] * 1000 - x[1])) if spells else "–",
                badges=len(mine), last10=[int(r) for r, _ in bats[-10:]], last10_said=[said(x) for x in bats[-10:]],
                last10_is="Their last innings in any competition, oldest first (green: 50 or more).",
                last10_best=said(max(bats[-10:], key=lambda x: x[0] * 2 + (not x[1]))) if bats else "",
                last10_for="Shows their form right now, wherever they played.",
                badge_list=[dict(badge=b, times=len(d), detail=" · ".join(x for x in d if x)) for b, d in list(badges.items())[:6]])


def _formats(career, player) -> dict | None:
    af = all_formats(career, player)
    if af.empty:
        return None
    best = af[af.best]
    return dict(rows=SG.rows(af, ["section", "matches", "runs", "average", "bat_vs", "strike_rate", "sr_vs", "wickets",
                                  "bowl_average", "bowl_vs", "best", "parts"]),
                shows=_best_format_line(best.iloc[0]) if len(best) else "Not enough games in any format yet to compare.",
                for_="Compares formats fairly: a 35 average is great in T20 but ordinary in Tests, so each format is measured "
                     "against its own average (bowling: lower average is better, so + means better). The best format "
                     "goes by what they're picked for there: a batter's batting, a bowler's bowling, an all-rounder's "
                     "better of the two; a lead from a few matches counts for less.")


def _best_format_line(b) -> str:
    """'Best format: IPL, where they are 112% better than the average batter (judged on what they're picked for).';
    below average everywhere it says worse, not '-46% better'."""
    s, who = round(float(b.score)), "bowler" if b.judged == "bowl" else "batter"
    if b.matches < PD.BEST_FROM:
        return (f"Best format so far: {b.section}, where they are {'above' if s > 0 else 'below' if s < 0 else 'level with'} the average {who}, but {counted(int(b.matches), 'match')} there "
                f"{'is' if b.matches == 1 else 'are'} too few to say by how much (judged on what they're picked for).")
    how = f"{1 + s / 100:.1f} times as good as" if many_times(s) else f"{s}% better than" if s > 0 else f"{-s}% worse than" if s < 0 else "level with"
    return f"Best format: {b.section}, where they are {how} the average {who} (judged on what they're picked for)."


def all_formats(career, player) -> pd.DataFrame:
    """PD.all_formats (every format against its own average), from the competition tables kept with the career rather
    than working each one out again (tests/test_playerpage.py checks the two agree)."""
    of = of_matches(career, "section")
    here = {of.get(i) for i in of_player(career, "batting", player).match_id.tolist()}
    secs = [s for s in _agreed(career) if s in here]
    rows = []
    for sec in secs:
        bat, bowl, _, base = tables(career, sec, "")
        b, w = rows_of(career, bat, "player", player), rows_of(career, bowl, "player", player)
        r = dict(section=sec, matches=int(b.matches.iloc[0]) if len(b) else 0, runs=int(b.runs.iloc[0]) if len(b) else 0,
                 average=b.average.iloc[0] if len(b) else np.nan, strike_rate=b.strike_rate.iloc[0] if len(b) else np.nan,
                 hundreds=int(b.hundreds.iloc[0]) if len(b) else 0, wickets=int(w.wickets.iloc[0]) if len(w) else 0,
                 bowl_average=w.average.iloc[0] if len(w) else np.nan, economy=w.economy.iloc[0] if len(w) else np.nan)
        # what the averages and strike rate are made from, for "how it's worked out" (web/src/howto.ts)
        one = lambda t, c: int(t[c].iloc[0]) if len(t) else 0   # noqa: E731
        r["parts"] = dict(runs=one(b, "runs"), outs=one(b, "outs"), bf=one(b, "balls"), inns=one(b, "innings"),
                          bruns=one(w, "runs"), bballs=one(w, "balls"), wkts=one(w, "wickets"), binns=one(w, "innings"))
        r["bat_vs"] = (r["average"] / base.average - 1) * 100 if np.isfinite(r["average"]) and base.average else np.nan
        r["sr_vs"] = (r["strike_rate"] / base.strike_rate - 1) * 100 if np.isfinite(r["strike_rate"]) and base.strike_rate else np.nan
        r["bowl_vs"] = ((base.bowl_average / r["bowl_average"] - 1) * 100
                        if np.isfinite(r["bowl_average"]) and r["bowl_average"] and np.isfinite(base.bowl_average) else np.nan)
        r["job"] = PD.judged_on(PD.roles_in(career, sec).get(player))
        r["score"], r["judged"] = PD.format_score(r["job"], r["bat_vs"], r["matches"], r["bowl_vs"], r["wickets"])
        rows.append(r)
    return PD.pick_best(pd.DataFrame(rows))


def _won(career, player, my_matches, team_of) -> list[dict]:
    """The matches they were player of the match in a win for their side, newest first."""
    w = rows_of(career, career.matches, "player_of_match", player)
    w = w[[mid in team_of and team_of[mid] == win for mid, win in zip(w.match_id.tolist(), w.winner.tolist())]] if len(w) else w
    w = by_played(career, w)[::-1]
    return [dict(id=mid, section=sec, opp=away if team_of.get(mid) == home else home, date=SG.clean(date), headline=pom_headline(career, mid))
            for mid, sec, home, away, date in zip(*(w[c].tolist() for c in ("match_id", "section", "home", "away", "date")))]


def _winners(career, player, my_matches, team_of, won: list[dict] | None = None) -> dict:
    """The match-winners chart for one player (in place of the "Matches they won" list): the wins they were player of
    the match in, what they did each time, out of all their team's wins in the games they played."""
    won = _won(career, player, my_matches, team_of) if won is None else won
    wins = int(sum(team_of.get(mid) == w for mid, w in zip(my_matches.match_id.tolist(), my_matches.winner.tolist()) if w))
    return dict(players=[dict(player=player, matches=won)] if won else [], wins=wins, others=0,
                line=("Their side hasn't won a game they played yet." if not wins else (
                          "Player of the match in the only win their side had in the games they played." if won else
                          "Their side won once in the games they played: somebody else was the player of the match.") if wins == 1 else
                      f"Player of the match in {f'{len(won):,}' if won else 'none'} of the {wins:,} wins their side had in the games they played" + (f" ({len(won) / wins * 100:.0f}%)." if won else ".")),
                is_="The wins they were player of the match in, and what they did each time.",
                best_label="Their share",
                best=("no win in a game they played yet" if not wins else f"{'the' if won else 'not the'} only win their side had" if wins == 1 else
                      f"{f'{len(won):,}' if won else 'none'} of the {wins:,} wins their side had" + (f" ({len(won) / wins * 100:.0f}%)" if won else "")),
                for_="How often they win games on their own: the matches their side won with them as player of the match.")


def _marks(career, player) -> list[dict]:
    s = rows_of(career, MK.series_marks(career), "player", player).sort_values("end", ascending=False, kind="stable")
    return SG.rows(s, ["series", "team", "label", "mark", "rank", "of", "line", "best", "best_match"])


# ------------------------------------------------------------------ batting
RAW = {"venue": {say(x): x for x in ("home", "away", "neutral")}, "outcome": {say(x): x for x in ("won", "lost", "drawn", "tied", "no result")},
       "bowled": {"Their side batted first": "Batting first", "Their side bowled first": "Chasing"}}
# the two halves each match-up on the Batting tab sets against each other (26D); a neutral ground, a draw, a tie or no result is
# said beside them
SAID = {"Batting first": "batting first", "Chasing": "chasing", "Home": "at home", "Away": "away", "Stronger half": "against stronger sides", "Weaker half": "against weaker sides",
        "Won": "in wins", "Lost": "in defeats", "Drawn": "in draws", "Tied": "in ties", "No result": "in games without a result", "Neutral": "on neutral grounds"}
PAIRS = {"first": ("Batting first", "Chasing"), "venue": ("Home", "Away"), "strength": ("Stronger half", "Weaker half"), "outcome": ("Won", "Lost")}


def _strengths(career, secs, season, ids) -> dict[str, dict]:
    """How strong each side is in each of these competitions (analysis.team_strength), each on its own: a side can be strong in
    T20Is and weak in Tests."""
    sec = career.matches.set_index("match_id").section
    here = pd.Series(list(ids), dtype=object)
    return {s: kept(career, ("strength", s, season, len(here)), lambda s=s: A.team_strength(career, here[here.map(sec) == s])) for s in secs}


def _halves(inns: pd.DataFrame, strengths: dict[str, dict]) -> pd.Series:
    """"Stronger half" or "Weaker half" for each innings' opponents, by the strengths in its own competition."""
    out = pd.Series(None, index=inns.index, dtype=object)
    for s, d in strengths.items():
        at = inns.section == s
        if at.any() and d:
            out[at] = A.opposition_strength(inns[at], d)
    return out


def _stronger(strengths: dict[str, dict]) -> str:
    """The stronger half of each competition's sides, by name."""
    top = {s: ", ".join(sorted(t for mid in (np.median(list(d.values())),) for t, v in d.items() if v > mid)) or "–" for s, d in strengths.items() if d}
    return "–" if not top else next(iter(top.values())) if len(top) == 1 else "; ".join(f"{s}: {v}" for s, v in top.items())


def _duels(career, secs, ids, pairs: list[tuple[str, str]]) -> dict:
    """How often each of these (batter, bowler) pairs would usually have gone this way, beside how often it did, and the
    mark of the first (round 9, B3): {luck, usual: [times to expect...], lucks}."""
    from . import round9 as R9
    m = career.matches
    whole = KEEP.on_career(career, ("matches_in", tuple(secs)), lambda: tuple(m[m.section.isin(secs)].match_id))
    here = tuple(ids)
    got = [R9.duel_mark(career, here, a, b, whole, [x for x, _ in pairs]) for a, b in pairs]
    return dict(luck=dict(state=got[0]["state"], tip=got[0]["tip"]) if got else None, usual=[x["expected"] for x in got],
                lucks=[dict(state=x["state"], tip=x["tip"]) for x in got])


def _stretch(career, player, secs: list[str], side: str) -> list[dict]:
    """The player's own best stretch of innings in each of these competitions, and where it stands (round 9, N10)."""
    from . import round9 as R9
    got = [R9.own_stretch(career, s, player, side) for s in secs]
    return [x for x in got if x]


def _own_rules(career, ids, player: str, inns, bat_t, kind) -> dict:
    """The batting parts that go by one kind of cricket's own rules: where they rank among everyone, the danger zones, the
    share reaching every mark, consistency and streaks (several competitions of different lengths: once for each)."""
    out: dict = {}
    pool = bat_t[bat_t.innings >= 3]
    me = pool[pool.player == player]
    stats = {"Runs": "runs", "Average": "average", "Strike rate": "strike_rate", "Boundary runs %": "boundary_pct",
             "Runs added": "runs_above_average"}
    out["compare"] = (dict(pool=int(len(pool)), values={k: round(float((pool[v] <= me[v].iloc[0]).mean() * 100))
                                                         for k, v in stats.items() if v in pool and pd.notna(me[v].iloc[0])})
                      if len(pool) >= 8 and len(me) else None)
    if out["compare"] and out["compare"]["values"]:
        top_k = max(out["compare"]["values"], key=lambda k: out["compare"]["values"][k])
        out["compare"].update(is_="Where they rank among the batters here with 3 or more innings, measure by measure (100 is the best).",
                              best_label="Their strongest", best=f"{top_k}: better than or level with {out['compare']['values'][top_k]}% of them",
                              for_="Shows what kind of batter they are against everyone else here.")
    out["danger"] = _danger(career, ids, player)
    out["funnel"] = _funnel(career, ids, player)
    return dict(out, **_steady(inns, kind))


def _steady(inns, kind) -> dict:
    """How steady they are, and their streaks: from their own innings alone."""
    cs = A.consistency(inns, kind)
    return dict(consistency=dict(bar=cs["bar"], past_bar_pct=cs["past_bar_pct"], single_figures_pct=cs["single_figures_pct"],
                                 golden_ducks=cs["golden_ducks"], conversion_pct=SG.clean(cs["conversion_pct"])), streaks=E.batting_streaks(inns, kind))


def _batting(career, player, section, season, ids, inns, bat_t, kind, season_of=None, secs=None) -> dict:
    several = secs is not None        # (what goes by one kind of cricket's own rules comes from each competition ticked, in _several: not worked out here)
    secs = secs or [section]
    b = rows_of(career, bat_t, "player", player).iloc[0]
    avg = float(b.average) if pd.notna(b.average) else None
    labels = [f"{runs}{'' if out else '*'} off {balls:,} v {opp} · {date:%d %b %Y}" for runs, out, balls, opp, date in zip(*(inns[c].tolist() for c in ("runs", "out", "balls", "opposition", "date")))]
    form = _form(inns.runs, list(inns.out.astype(int)), labels, inns.match_id)
    n = min(form["window"], len(inns))
    last = inns.tail(n)
    recent = average(last.runs.sum(), last.out.sum())
    form["shows"] = (f"{len(inns)} innings, never dismissed." if avg is None else f"{len(inns)} innings, average {fmt(avg)}." if len(inns) <= n else f"{len(inns)} innings. Not out in any of their last {n} ({counted(int(last.runs.sum()), 'run')}); they average {fmt(avg)} overall."
                     if recent != recent else f"{len(inns)} innings. Their last {n} average {recent:.1f} against {fmt(avg)} overall"
                     + (f" ({beside_usual(recent, avg)})." if avg else "."))
    form["for_"] = "Shows whether they are in form right now, not just how good they are over the whole career."
    form["is_"] = "Every innings here as a building, oldest first, as tall as the runs made; the lit gold ones are fifties or more."
    form["seasons"] = [str(x) for x in inns.season]            # (the skyline is cut into seasons underneath)
    n50, n100 = int((inns.runs >= 50).sum()), int((inns.runs >= 100).sum())
    big = [f"{n50 - n100} {'fifty' if n50 - n100 == 1 else 'fifties'}"] * (n50 > n100) + [f"{n100} hundred{'' if n100 == 1 else 's'}"] * (n100 > 0)
    form["tell"] = (f"{SG.listed(big) if big else 'No fifties yet'} in {len(inns)} innings"
                    + (f", a score of 50 or more about every {len(inns) / n50:.1f}" if n50 > 1 else "") + "."
                    + ("" if avg is None or len(inns) <= n else f" Not out in any of the last {n}, against an average of {fmt(avg)} over every innings here." if recent != recent
                       else f" The last {n} average {recent:.1f}, against {fmt(avg)} over every innings here."))
    top_i = inns.assign(_k=inns.runs * 2 + ~inns.out).sort_values("_k", kind="stable").iloc[-1]
    form["best_label"] = "Best innings"
    form["best"] = f"{top_i.runs}{'' if top_i.out else '*'} off {top_i.balls:,} v {top_i.opposition}, {top_i.date:%d %b %Y}"
    form["best_id"] = str(top_i.match_id)   # (the match named opens when clicked)
    out: dict = dict(kpis=dict(innings=int(b.innings), runs=int(b.runs), average=SG.clean(b.average), strike_rate=SG.clean(b.strike_rate),
                               high_score=b.high_score_text, hundreds=int(b.hundreds), fifties=int(b.fifties),
                               outs=int(b.outs), balls=int(b.balls)), form=form)   # what the rates are worked out from
    out.update(dict(compare=None, danger=None, funnel=None, **_steady(inns, kind)) if several else _own_rules(career, ids, player, inns, bat_t, kind))
    # the owner's picks of 23 December (server/playerlook.py): the ground, five ways to go, the seasons, conversion
    label_of = dict(zip(inns.match_id, inns.season))
    out["runs_from"] = LOOK.ground(career, secs, player, ids)
    out["seasons"] = LOOK.seasons(career, secs, player, ids, label_of)
    out["how_out"] = LOOK.ways(career, secs, player, ids)
    out["convert"] = LOOK.convert(career, secs, player, ids)
    out["season_table"] = table(A.batting_record(career, ids, player, by="season", season_of=season_of).drop(columns=["Ct", "St"])   # no fielding
                                .sort_values("season", ascending=False, kind="stable"),
                                "season", False, fifties_first=kind == "t20")
    strength = _strengths(career, secs, season, ids)
    splits = []
    for by, title, d, why in (
            ("first", "Batting first or chasing", inns.assign(s=np.where(inns.batting_first, "Batting first", "Chasing")),
             "Shows whether they are better at setting a total or chasing one."),
            ("outcome", "In wins, defeats and draws", inns.assign(s=inns.outcome.map(say)),
             "Shows whether their runs come when the team wins, or when the game is already lost."),
            ("venue", "Home or away", inns.assign(s=inns.venue.map(say)), "Shows how much home conditions help them."),
            ("strength", "Against stronger or weaker teams", inns.assign(s=_halves(inns, strength)),
             "Shows whether they score against the good sides too, or fill their boots against the weak ones.")):
        t = A.split_batting(d, "s")
        a_, b_ = PAIRS[by]
        two = t[t.s.isin([a_, b_]) & t.average.notna()]
        ahead = two.sort_values("average", ascending=False, kind="stable").s.iloc[0] if len(two) == 2 else None
        splits.append(dict(by=by, pair=[a_, b_], ahead=ahead, title=title, rows=[dict(r, n=int(n), runs=int(k)) for r, n, k in zip(
                               bars(t, "s", "average", [f"{n} innings, {counted(r, 'run')}, " + (f"strike rate {fmt(s)}" if np.isfinite(s) else "no ball faced") for n, r, s in zip(t.innings, t.runs, t.strike_rate)]), t.innings, t.runs)],
                           shows=split_shows(t, "s", "average", avg, "innings"), for_=why,
                           is_=f"Their batting average {title[0].lower() + title[1:]}; the dashed line is their average overall.",
                           best_label="Best", best=split_best(t, "s", "average"),
                           luck=_luck(career, secs, player, "bat", by, d.assign(s=[RAW.get(by, {}).get(x, x) for x in d.s]), "s",
                                      None if ahead is None else RAW.get(by, {}).get(ahead, ahead))))
    gaps = [(r["value"], q["value"], x, r["label"], q["label"]) for x in splits if x["ahead"]
            for r in x["rows"] if r["label"] == x["ahead"] for q in x["rows"] if q["label"] in x["pair"] and q["label"] != x["ahead"]]
    wide = max(gaps, key=lambda g: g[0] - g[1]) if gaps else None
    out["splits"] = dict(overall=avg, rows=splits, stronger=_stronger(strength),
                         is_="Four match-ups, each between two halves of the same innings: the half with the better average has the bigger share of the bar, and the mark "
                             "says whether it's more than luck.",
                         best_label="Widest", best="not enough innings on both sides of any of them yet" if wide is None else f"{SAID[wide[3]]} {fmt(wide[0])}, {SAID[wide[4]]} {fmt(wide[1])}",
                         for_="Shows when to count on them: setting a total or chasing, at home or away, against good sides or weak ones, and whether their runs come when the side wins.")
    out["positions"] = _positions(career, ids, inns, secs, label_of)
    out["came_in"] = _came_in(career, secs, player, ids, inns)
    nm = A.nemesis(career, ids, player).head(6)
    outs = int(inns.out.sum())
    out["nemesis"] = None if nm.empty else dict(
        rows=[dict(label=r.bowler, value=int(r.dismissals)) for r in nm.itertuples()],
        shows=(f"{nm.bowler.iloc[0]} has got them out, their one dismissal here." if outs == 1 else
               f"{nm.bowler.iloc[0]} has got them out {often(nm.dismissals.iloc[0])}, "
               f"{nm.dismissals.iloc[0] / max(outs, 1) * 100:.0f}% of their {outs} dismissals."),
        is_="The bowlers who have got them out most here.", best_label="Their nemesis",
        best=SG.best_line([(r.bowler, r.dismissals) for r in nm.itertuples()], fmt=often),
        **_duels(career, secs, ids, [(player, r.bowler) for r in nm.itertuples()]),
        for_="The bowlers who have their number: keep them away from these bowlers, or bring these bowlers on when this batter comes in.")
    # (everybody's, once for a competition; only their own when several are ticked together, which nobody else's page has the same of)
    ch = E.chasing(career, ids, 1, player) if several else rows_of(career, kept_ids(
        career, ("chasing", section, season), ids, lambda: E.chasing(career, ids, min_innings=1), "ccstats.extras"), "player", player)
    out["chasing"] = None if ch.empty else SG.rows(ch, ["won_innings", "won_average", "lost_innings", "lost_average", "not_out_in_wins"])[0]
    if out["chasing"] is not None and kind in ST.FINISH_RUNS:   # chases seen home with real runs (round 8, idea 13)
        out["chasing"].update(finished=int(b.get("chases_finished", 0) or 0), finish_runs=ST.FINISH_RUNS[kind])
    out["rotation"] = _rotation(career, section, season, ids, inns, b)
    out["dry"] = _dry(DS.batting(career, ids, player))
    ag = LOOK.against(career, secs, player, ids)
    out["against"] = dict(ag, luck=_luck(career, secs, player, "bat", "opposition", inns, "opposition", ag["best_team"]))
    return out


def _dry(rows: list[dict]) -> list[dict] | None:
    """Dry spells (round 8, idea 22: ccstats/dryspells.py) in words, for the Form part."""
    return [dict(r, text=DS.line(r)) for r in rows] or None


def _rotation(career, section, season, ids, inns, b) -> dict | None:
    """Strike rotation (round 8, idea 4): their runs off the balls that weren't fours or sixes, per 100 such balls,
    against the usual at their batting position here; shown from ST.ROTATION_MIN such balls."""
    balls = int(b.get("other_balls", 0) or 0)
    if not balls:
        return None
    value = float(b.rotation) if pd.notna(b.get("rotation")) else None
    by_pos = kept_ids(career, ("rotation_by_position", section, season), ids,
                      lambda: ST.rotation_by_position(career, ids), "ccstats.stats")
    pos = int(inns.position.mode().iloc[0]) if "position" in inns and len(inns) else None
    usual = by_pos.get(pos) if pos else None
    out = dict(value=SG.clean(value), balls=balls, runs=int(b.get("other_runs", 0) or 0), enough=balls >= ST.ROTATION_MIN,
               min=ST.ROTATION_MIN, position=pos, usual=SG.clean(usual))
    if not out["enough"]:
        out["shows"] = f"Only {counted(balls, 'ball')} that {'wasn' if balls == 1 else 'weren'}'t {'a four or a six' if balls == 1 else 'fours or sixes'} so far: shown from {ST.ROTATION_MIN}."
    elif usual:
        diff = value - usual
        out["shows"] = (f"{value:.1f} runs per 100 balls that weren't fours or sixes, against {usual:.1f} for a no. {pos} "
                        f"here ({signed_num(diff, 1)}): "
                        + ("keeps the score moving between boundaries." if diff >= 5 else
                           "gets stuck between boundaries." if diff <= -5 else "about the usual."))
    else:
        out["shows"] = f"{value:.1f} runs per 100 balls that weren't fours or sixes."
    return out


def _level(best: dict) -> bool:
    """Both averages are written alike: level, not one under the other ("at 6.0, against 6.0: counted as −1%", 30 December)."""
    return best["average"] is not None and best["all_average"] is not None and abs(best["edge"]) < 1.5 and fmt(best["average"]) == fmt(best["all_average"])


def _over(best: dict) -> bool:
    return round(best["edge"]) >= 0 or _level(best)


def best_words(best: dict, others: list[dict]) -> str:
    """Their best place in the order, said: how they did there against the usual batter in it, and what the other places come to."""
    return (("Best at" if _over(best) else "Under the average batter wherever they've batted so far; closest at")
            + f" no. {best['position']}: {counted(best['runs'], 'run')} in {best['innings']} innings"
            + (f" at {fmt(best['average'])}" if best["average"] is not None else ", never out")
            + f", against {fmt(best['all_average'])} for the average no. {best['position']} here: " + ("level with it" if _level(best) else f"counted as {on_usual(best['edge'])}")
            + (" (only a few innings there, so it may change)" if best["small"] else "")
            + (f"; over a longer run, no. {best['proven']['position']} ({on_usual(best['proven']['edge'])} in "
               f"{best['proven']['innings']} innings)" if best.get("proven") else "") + ". "
            + " · ".join(f"no. {x['position']}: {on_usual(x['edge'])}" for x in others) + ("." if others else ""))


def _positions(career, ids, inns, secs=(), label_of=None) -> dict | None:
    """Every place in the order they have batted at (27B): season by season, each place's innings and average against the
    usual batter there; and, in the table, each place on its own: innings, runs, not outs, best score, average, strike rate,
    50s and 100s, the average batter there, and their edge on that batter (attributes.position_table; several
    competitions each against its own: positions_together). Their best is the biggest edge, from 2 innings there (as
    the scout report says it); somebody under the average batter everywhere has a closest, never a "best"."""
    if inns.empty:
        return None
    player = inns.player.iloc[0]
    if len(secs) > 1:
        sec = career.matches.set_index("match_id").section
        here = pd.Series(list(ids)).map(sec)
        full = AT.positions_together(career, [[i for i, x in zip(ids, here) if x == s] for s in secs], player)
    else:
        full = AT.position_table(career, ids, player)
    t, best = full.set_index("position"), AT.best_of(full)
    rows = []
    for pos, g in inns.groupby("position"):
        r = t.loc[pos]
        rows.append(dict(position=int(pos), innings=len(g), runs=int(g.runs.sum()), not_outs=int((~g.out).sum()),
                         average=SG.clean(r.average), strike_rate=SG.clean(g.runs.sum() / g.balls.sum() * 100 if g.balls.sum() else None),
                         fifties=int(((g.runs >= 50) & (g.runs < 100)).sum()), hundreds=int((g.runs >= 100).sum()),
                         high=high_text(g.runs, g.out),
                         all_average=SG.clean(r.all_average), edge=SG.clean(r.edge),
                         small=bool(len(g) < AT.SMALL), best=best is not None and best["position"] == int(pos),
                         parts=dict(runs=int(g.runs.sum()), outs=int(g.out.sum()), bf=int(g.balls.sum()), inns=len(g))))
    if best:
        over = _over(best)
        made = f"{counted(best['runs'], 'run')}" + (f" at {fmt(best['average'])}" if best["average"] is not None else ", never out")
        shows = best_words(best, [x for x in rows if x["position"] != best["position"] and x["innings"] >= AT.BEST_FROM and x["edge"] is not None])
    elif len([x for x in rows if x["innings"] >= AT.BEST_FROM]) == 1:
        x = next(x for x in rows if x["innings"] >= AT.BEST_FROM)
        shows = f"Has batted twice or more only at no. {x['position']}, so there's no other position to compare it with."
    else:
        shows = "No position with 2 innings yet, so no best one to name."
    # where they batted, season by season, and how it went there: the usual place is the one with most innings
    years: list[dict] = []
    for r in LOOK.places(career, secs, player, ids, label_of or dict(zip(inns.match_id, inns.season))):
        if not years or years[-1]["season"] != r["season"]:
            years.append(dict(season=r["season"], usual=0, dots=[]))
        years[-1]["dots"].append({k: v for k, v in r.items() if k != "season"})
    for y in years:
        y["usual"] = max(y["dots"], key=lambda x: (x["innings"], -x["position"]))["position"]
    return dict(table=rows, best_position=best["position"] if best else None, shows=shows, years=years, few=LOOK.FEW_PLACE,
                is_="A row for each place in the order, a column for each season: the number is their average there and the small one the innings, the bigger the disc the more of them. Green is "
                    f"above the usual batter in that place, red below, grey under {LOOK.FEW_PLACE} innings; the line follows their usual place.",
                best_label="Best position", luck=_luck(career, secs, player, "bat", "position", inns, "position", best["position"]) if best and secs else None,
                best=(f"no. {best['position']}: {made}, usual {fmt(best['all_average'])}" + ("" if over else " (under it everywhere so far)")) if best else shows,
                for_="Tells you where to bat them. In the table, 'They are' above the average batter is counted with a few innings at the usual level for that position added, "
                     "so two big scores count for a lot but can't decide it alone; below, it's as it is. ★ is their best, from 2 innings there.")


def _danger(career, ids, player, dz: pd.DataFrame | None = None) -> dict | None:
    """`dz`: the bands worked out already (several formats of one length: each format's own, put together)."""
    dz = PD.danger_zones(career, ids, player) if dz is None else dz
    if dz.attrs.get("dismissals", 0) == 0:
        return None
    key_zone = PD.KEY_ZONE.get(dz.attrs.get("kind"))
    key_label = PD.zone_label(*key_zone) if key_zone else None
    n = dz.attrs["dismissals"]
    state = _band_states(dz, n)
    key = ""
    if key_label in set(dz.zone):
        at = list(dz.zone).index(key_label)
        kz = dz.iloc[at]
        key = (f"Got in, out before 50 ({key_label}): {kz.pct:.0f}% of their dismissals ({int(kz.outs)} of {n}), "
               f"every batter here {kz.all_pct:.0f}%" + (" · a weak spot" if state[at] in ("hot", "more") else
                                                         " · better than most" if state[at] == "safer" else ""))
    hot = dz[[x == "hot" for x in state]]
    worst = hot.iloc[0] if len(hot) else None
    return dict(key=key, dismissals=n,
                rows=[dict(label=r.zone, me=SG.clean(r.pct), all=SG.clean(r.all_pct), note=f"{int(r.outs)} dismissal{'' if int(r.outs) == 1 else 's'}",
                           key=r.zone == key_label, state=x) for r, x in zip(dz.itertuples(), state)],
                shows=(f"Their one dismissal came {'before 10' if dz.pct.iloc[0] else 'at 10 or more'}" if n == 1 else
                       f"{dz.pct.iloc[0]:.0f}% of their {n} dismissals come before 10") + (
                      f" (every batter here: {dz.all_pct.iloc[0]:.0f}%{' before 10' if n == 1 else ''}).") + (f" The danger zone is {worst.zone}: {worst.pct:.0f}% against {worst.all_pct:.0f}%."
                                                        if worst is not None else ""),
                is_="The share of their dismissals at each score, against every batter here.",
                best_label="The danger zone",
                best=f"{worst.zone}: {worst.pct:.0f}% of their dismissals, every batter here {worst.all_pct:.0f}%" if worst is not None else
                     ("none: nowhere under 50 do they get out clearly more often than every batter here" if n >= 10 else
                      f"too early to say after {n} dismissal{'' if n == 1 else 's'}"),
                for_="Shows when to attack this batter (or when to protect your own): a big share early means they're vulnerable "
                     "before they're set. The bands follow the format.")


def _band_states(dz: pd.DataFrame, n: int) -> list[str]:
    """How each band of scores compares with every batter's (22 December: the danger meter): "hot" the danger zone, the
    band under 50 where they get out most above the usual share; "more", "safer", "same" for the others under 50;
    "big", "small", "same" from 50 on, where being out there is a good innings. Only a gap bigger than chance alone would
    give for that many dismissals (one standard error, and at least 3 points) counts as a difference."""
    out = []
    for r in dz.itertuples():
        high = int(re.match(r"\d+", r.zone).group()) >= 50
        p = 0.0 if pd.isna(r.all_pct) else r.all_pct / 100
        need = max(3.0, 100 * (max(p * (1 - p), 0.01) / n) ** 0.5)
        gap = r.pct - 100 * p
        out.append(("big" if high else "more") if gap >= need else ("small" if high else "safer") if gap <= -need else "same")
    more = [(r.pct - (0 if pd.isna(r.all_pct) else r.all_pct), i) for i, (r, x) in enumerate(zip(dz.itertuples(), out)) if x == "more"]
    if more and n >= 10:      # (a handful of dismissals names no danger zone)
        out[max(more, key=lambda q: (q[0], -q[1]))[1]] = "hot"
    return out


def _funnel(career, ids, player, fn: pd.DataFrame | None = None) -> dict | None:
    fn = PD.funnel(career, ids, player) if fn is None else fn
    if not fn.attrs.get("innings"):
        return None
    keys = fn.attrs.get("keys", [])
    conv = fn[fn.highlight & fn.key_from.astype(bool)]
    parts = [f"{r.from_key:.0f}% of their {r.key_from}s became {r.mark}s (everyone: {fmt(r.all_from_key, 0)}%)"
             for r in conv.itertuples() if np.isfinite(r.from_key)]
    first = fn[fn.mark == keys[0]].iloc[0] if keys else None
    lead = f"They reach {keys[0]} in {first.pct:.0f}% of innings (everyone: {first.all_pct:.0f}%). " if first is not None else ""
    extra = ""
    if fn.attrs.get("kind") == "t20":
        h, f = fn.attrs.get("hundreds", 0), fn.attrs.get("fifties", 0)
        extra = (f"Hundreds, on their own: {h} in {fn.attrs['innings']} innings"
                 + (f" · their only fifty {'went' if fn.attrs['fifty_to_100'] else 'did not go'} on to 100 (everyone: {fmt(fn.attrs['all_fifty_to_100'], 0)}%)" if f == 1 else
                    f" · {fn.attrs['fifty_to_100']:.0f}% of their {counted(f, 'fifty')} went on to 100 (everyone: {fmt(fn.attrs['all_fifty_to_100'], 0)}%)" if f else "")
                 + ". In T20 the fifty is the big score, so the chart stops there.")
    return dict(rows=[dict(mark=int(r.mark), pct=SG.clean(r.pct), all_pct=SG.clean(r.all_pct), highlight=bool(r.highlight))
                      for r in fn.itertuples()], extra=extra,
                shows=lead + ("; ".join(parts) + "." if parts else ""),
                is_="The share of their innings that reach each score, against every batter here (grey dots).",
                best_label="Biggest edge",
                best=(lambda e: f"{int(e.mark)}+ in {e.pct:.0f}% of their innings (everyone here {e.all_pct:.0f}%)")(
                    fn.assign(_g=fn.pct - fn.all_pct).sort_values(["_g", "mark"], ascending=[False, True]).iloc[0]),
                for_="Shows whether they turn starts into big scores. Key marks: " + ", ".join(str(k) for k in keys)
                     + " in this format; the grey dots are every batter here.")


def _came_in(career, secs, player: str, ids, inns) -> dict:
    """The four scoreboards (28E: ccstats/walkin.py says what's a good and a bad position in each competition), whether the best
    of them is more than luck, and the best innings begun in trouble, from no. 4 to 8 (as Player stories → Under pressure has them: ccstats/trouble.py)."""
    out = LOOK.walked_into(career, secs, player, ids)
    d = LOOK.mine_of(career, secs, player, ids)
    if out["best_name"]:
        out["luck"] = _luck(career, secs, player, "bat", "quarter", d, "quarter", out["best_name"])
    r = d[d.position.between(*TR.PLACES) & (d.quarter == QUARTERS[0])]
    r = r.assign(_r=r.runs * 2 + ~r.out.astype(bool)).sort_values(["_r", "balls", "date"], ascending=[False, True, True], kind="stable").head(5)
    return dict(out, rescue=[dict(at=f"{int(x.came_in_score)}/{int(x.came_in_wickets)}", score=f"{x.runs}{'' if x.out else '*'}", balls=int(x.balls),
                             against=x.opposition, date=SG.clean(x.date), id=str(x.match_id), section=x.section) for x in r.itertuples()])


# ------------------------------------------------------------------ bowling
FEW_WKTS = 5        # wickets each way before two bowling averages are set against each other in words
FEW_SPELLS = 5      # spells with a wicket, and without, before a bowler is called a strike bowler or a container


def _bowl_rules(career, player, section, season, ids, spells, kind) -> dict:
    """The bowling parts that go by one kind of cricket's own rules (EACH_LENGTH_BOWL): the two innings of a match, the spells with and without a wicket, streaks."""
    out: dict = dict(match_pattern=None)
    if kind == "multi":
        mp = kept(career, ("pattern", section, season), lambda: TD.bowler_match_pattern(career, ids, 1))
        me = mp[mp.player == player]
        if me.empty:
            out["match_pattern"] = dict(none="Hasn't bowled in both innings of a match yet.", first="", second="", both="", best="")
        else:
            r = me.iloc[0]
            out["match_pattern"] = dict(first=fmt(r.first_avg), second=fmt(r.second_avg), both=f"{r.both_pct:.0f}% of {counted(r.matches, 'match')}",
                                        best=r.best_match,
                                        shows=("" if not np.isfinite(r.change) else f"They average {fmt(r.second_avg)} in the second innings, against {fmt(r.first_avg)} in the first"
                                               + (f" ({beside_usual(r.second_avg, r.first_avg)})." if min(r.first_wkts, r.second_wkts) >= FEW_WKTS else ": only a few wickets so far.")),
                                        for_="Shows whether they get better as the pitch wears (lower is better) and how often they strike in "
                                             "both innings: the ones to bowl on a final day.")
    ww = PD.with_without(career, ids, player)
    a, b = ww["with"], ww["without"]
    test = ww["kind"] == "multi"
    shows = for_ = ""
    if min(a["spells"], b["spells"]) < FEW_SPELLS:
        shows = f"Too few spells yet to say which kind they are: {FEW_SPELLS} with a wicket and {FEW_SPELLS} without are needed." if a["spells"] + b["spells"] else ""
    elif np.isfinite(a["economy"]) and np.isfinite(b["economy"]) and a["economy"]:
        d = (b["economy"] - a["economy"]) / a["economy"] * 100
        word = ("a strike bowler: when the wickets don't come, the runs do" if d > 15 else
                "a container: tight whether or not the wickets come" if d < 5 else "in between")
        shows = f"Economy {fmt(a['economy'], 2)} in spells with a wicket, {fmt(b['economy'], 2)} without ({signed_pct(d)}): {word}."
        for_ = ("Tells a strike bowler from a containing one, so you know who to bowl when you must stop the runs."
                + (" In Tests, maidens show the control too." if test else ""))
    out["with_without"] = dict(rows=[dict(label="Took a wicket", spells=a["spells"], wickets=a["wickets"], economy=fmt(a["economy"], 2),
                                          maidens=fmt(a["maidens_per_10"], 1) if test else "–",
                                          parts=dict(bruns=a["runs"], bballs=a["balls"], wkts=a["wickets"], binns=a["spells"])),
                                     dict(label="Wicketless", spells=b["spells"], wickets=0, economy=fmt(b["economy"], 2),
                                          maidens=fmt(b["maidens_per_10"], 1) if test else "–",
                                          parts=dict(bruns=b["runs"], bballs=b["balls"], wkts=0, binns=b["spells"]))],
                               shows=shows, for_=for_)
    out["streaks"] = E.bowling_streaks(spells, kind)
    return out


def _bowling(career, player, section, season, ids, spells, bowl_t, kind, season_of=None, secs=None, one_length: bool = True) -> dict:
    """`one_length`: False when the formats ticked together differ in length (then the parts by a kind of cricket's own rules come from each)."""
    secs = secs or [section]
    rules = _bowl_rules(career, player, section, season, ids, spells, kind) if one_length else dict.fromkeys(EACH_LENGTH_BOWL)
    w = rows_of(career, bowl_t, "player", player).iloc[0]
    labels = [f"{w_}/{runs} v {opp} · {date:%d %b %Y}" for w_, runs, opp, date in zip(*(spells[c].tolist() for c in ("wickets", "runs", "opposition", "date")))]
    form = _form(spells.wickets, None, labels, spells.match_id)
    n = min(form["window"], len(spells))
    rw, aw = spells.tail(n).wickets.mean(), spells.wickets.mean()
    form["shows"] = (f"{len(spells)} innings bowled, {aw:.2f} wickets an innings." if len(spells) <= n else f"{len(spells)} innings bowled. Their last {n} average {rw:.2f} wickets an innings against {aw:.2f} overall"
                     + (f" ({beside_usual(rw, aw)})." if aw else "."))
    form["for_"] = "Shows whether they are taking wickets right now, not just over the whole career."
    form["is_"] = f"Their wickets in every innings they bowled here, oldest first; the line is their wickets an innings over the last {form['window']}."
    top_s = spells.assign(_k=spells.wickets * 1000 - spells.runs).sort_values("_k", kind="stable").iloc[-1]
    form["best_label"] = "Best spell"
    form["best"] = f"{int(top_s.wickets)}/{int(top_s.runs)} v {top_s.opposition}, {top_s.date:%d %b %Y}"
    form["best_id"] = str(top_s.match_id)
    econ = float(w.economy) if pd.notna(w.economy) else None
    out: dict = dict(kpis=dict(wickets=int(w.wickets), average=SG.clean(w.average), economy=SG.clean(w.economy),
                               strike_rate=SG.clean(w.strike_rate), best=w.best, hauls=int(w.hauls),
                               runs=int(w.runs), balls=int(w.balls), innings=int(w.innings)), form=form)
    ss = A.split_bowling(spells, "season").sort_values("season", ascending=False, kind="stable")
    top = ss.sort_values("wickets", ascending=False, kind="stable").iloc[0]
    out["seasons"] = dict(rows=bars(ss, "season", "wickets", [f"{averaging(a, bat=False)} · economy {fmt(e, 2)}" for a, e in zip(ss.average, ss.economy)]),
                          shows=(f"Their only wicket here in {top.season}, economy {fmt(top.economy, 2)}." if ss.wickets.sum() == 1 else
                                 f"Most wickets in {top.season}: {int(top.wickets)} ({top.wickets / max(ss.wickets.sum(), 1) * 100:.0f}% of "
                                 f"their {int(ss.wickets.sum())} here), economy {fmt(top.economy, 2)}." if ss.wickets.sum() else
                                 f"No wickets here yet (economy {fmt(econ, 2)})."),
                          is_="Their wickets in each season here, the latest first.", best_label="Best season",
                          best=f"{top.season}: {counted(top.wickets, 'wicket')}, economy {fmt(top.economy, 2)}" if top.wickets else "no wickets yet",
                          for_="Shows whether they are getting better or fading, season by season.")
    wt = A.wicket_types(career, ids, player)
    out["how_wickets"] = None if wt.empty else dict(
        rows=[dict(label=say(h), value=int(v)) for h, v in wt.items()],
        shows=(f"One wicket here: {say(wt.index[0]).lower()}." if wt.sum() == 1 else
               f"{wt.iloc[0] / wt.sum() * 100:.0f}% of their {counted(wt.sum(), 'wicket')} are {say(wt.index[0]).lower()}."),
        is_="How they get their wickets, by kind of dismissal.", best_label="Most often",
        best=f"{say(wt.index[0]).lower()}: {int(wt.iloc[0])} of {int(wt.sum())} ({wt.iloc[0] / wt.sum() * 100:.0f}%)",
        for_="How they get batters out: bowled and lbw mean they hit the stumps; caught means they need the fielders, so set the field for them.")
    out["match_pattern"], out["with_without"] = rules["match_pattern"], rules["with_without"]
    from ccstats import breakers as BR          # partnership breaker (stage 5): big stands they ended here
    pb = BR.of_player(career, ids, player)
    out["breakers"] = dict(text=(f"Broke {pb['broken']} stand{'s' if pb['broken'] != 1 else ''} of {BR.MIN_STAND}+ here, "
                                 f"the biggest {pb['biggest']} (getting {pb['biggest_batter']}); the stands they broke "
                                 f"averaged {pb['average']:.1f}.") if pb["broken"] else
                           f"Hasn't broken a stand of {BR.MIN_STAND} or more here yet.",
                           for_="Shows who ends big partnerships, not just who takes the tail: the bowler to bring on "
                                "when a pair gets set. A run out counts for no one.")
    out["season_table"] = table(A.bowling_record(career, ids, player, by="season", season_of=season_of)
                                .sort_values("season", ascending=False, kind="stable"), "season", True)
    q = A.wicket_quality(career, ids, player)
    tw = int(spells.wickets.sum())
    # (a wicket the card can't give to one bowler, "b Smith" with C Smith and W Smith both taking wickets, goes to
    # neither: then these are fewer than their wickets, and the sentence says so)
    of_theirs = (f"of their {counted(q['total'], 'wicket')}" if q and q["total"] == tw else
                 f"of the {q['total']} of their {counted(tw, 'wicket')} the cards give to them alone (the rest are printed with a "
                 "name another bowler in the match shares)" if q else "")
    out["quality"] = None if not q else dict(
        rows=[dict(label="Top order (1–3)", value=q["top_order"]), dict(label="Middle order (4–7)", value=q["middle_order"]),
              dict(label="Tail (8–11)", value=q["tail"])],
        shows=("Their one wicket here: a " + ("top-order batter (1–3)." if q["top_order"] else "middle-order batter (4–7)." if q["middle_order"]
                                              else "tail-ender (8–11).") if q["total"] == tw == 1 else
               f"{q['top_seven_pct']:.0f}% {of_theirs} are specialist batters (positions 1–7): {q['top_order']} top "
               f"order, {q['middle_order']} middle order, {q['tail']} tail."),
        is_="Where the batters they got out bat: top order, middle order or tail.", best_label="Most wickets",
        best=SG.best_line([("Top order (1–3)", q["top_order"]), ("Middle order (4–7)", q["middle_order"]), ("Tail (8–11)", q["tail"])],
                          fmt=lambda v: f"{v:.0f} of {q['total']}"),
        for_="Shows whether their wickets are the ones that matter or mostly tail-enders.")
    bn = A.bunnies(career, ids, player).head(6)
    out["bunnies"] = None if bn.empty else dict(
        rows=[dict(label=r.player, value=int(r.dismissals)) for r in bn.itertuples()],
        shows=(f"They have got {bn.player.iloc[0]} out, their one wicket here." if tw == 1 else
               f"They have got {bn.player.iloc[0]} out {often(bn.dismissals.iloc[0])}, "
               f"{bn.dismissals.iloc[0] / max(tw, 1) * 100:.0f}% of their {counted(tw, 'wicket')}."),
        is_="The batters they have got out most here.", best_label="Their bunny",
        best=SG.best_line([(r.player, r.dismissals) for r in bn.itertuples()], fmt=often),
        **_duels(career, secs, ids, [(r.player, player) for r in bn.itertuples()]),
        for_="The batters they have the wood on: bring them on when these batters come in.")
    out["streaks"] = rules["streaks"]
    splits = []
    for i, (by, title, d, col) in enumerate([
            ("first", "Bowling first or second", spells.assign(s=np.where(spells.batting_first, "Their side batted first", "Their side bowled first")), "s"),
            ("opposition", "Against each team", spells, "opposition")]):
        t = A.split_bowling(d, col).sort_values("wickets", ascending=False, kind="stable")
        splits.append(dict(title=title, rows=bars(t, col, "economy", [f"{counted(wk, 'wicket')}, {averaging(a)}" if wk else "no wickets" for wk, a in zip(t.wickets, t.average)]),
                           shows=split_shows(t.assign(overs=t.balls / 6), col, "economy",
                                             econ if econ is not None else np.nan,
                                             "overs", low_better=True, dec=2) + " Lower is better.",
                           for_="Shows whether they bowl better defending a total or chasing one." if i == 0 else
                                "Shows which teams they keep quiet and which ones get after them.",
                           is_=f"Their economy {'by whether their side batted or bowled first' if i == 0 else 'against each team'}; "
                               "the dashed line is their economy overall (lower is better).",
                           best_label="Cheapest",
                           best=split_best(t.assign(overs=t.balls / 6), col, "economy", low_better=True, dec=2, count="overs"),
                           luck=_luck(career, secs, player, "bowl", by, d.assign(**{col: d[col].map(RAW["bowled"]).fillna(d[col])}), col,
                                      (lambda x: RAW["bowled"].get(x, x))(split_top(t.assign(overs=t.balls / 6), col, "economy", low_better=True, count="overs")), "economy")))
    out["splits"] = dict(overall=econ, rows=splits)
    out["dry"] = _dry(DS.bowling(career, ids, player))
    return out


# ------------------------------------------------------------------ innings by innings
def _col(k: str, label: str, t: str = "m", dec: int = 0, help: str = "", unit: str = "") -> dict:
    """A column of an innings-by-innings table: t is "n" (a figure, bright), "m" (a figure, dim), "d" (a difference,
    + always better, said in words) or "x" (text)."""
    return dict(k=k, label=label, t=t, dec=dec, help=help, unit=unit)


def _by_innings(career, player, section, season, ids, kind, bowling: bool, secs=None) -> dict | None:
    """Their figures innings by innings (ccstats/byinnings.py), in sections the page switches between: Normal, their
    own figures with every innings together at the bottom and a line naming the best and the weakest; then each
    comparison on its own (their other innings, the usual; for bowlers also the same pitches, over the match, the new
    ball, dot balls in T20). Every section has its own table and its own line saying what it shows."""
    sl = kept(career, ("slots", section, season), lambda: BI.slots(career, ids, kind))
    w = kept(career, ("spells", section, season), lambda: BI.spells(career, ids, sl)) if bowling else None
    t = BI.bowling(career, ids, player, kind, sl, w) if bowling else BI.batting(career, ids, player, kind, sl)
    if t.empty:
        return None
    multi, t20 = kind == "multi", kind == "t20"
    other_head = "Other three" if multi else "Other side"

    def where(r) -> str:          # "in the 4th innings, chasing" / "chasing"
        return f"in the {r['label']}" if multi else r["label"].lower()

    def named(r, lead: str) -> str:   # "Best in the 1st innings", "Better chasing"; with no lead, "Batting first"
        return f"{lead} {where(r)}" if lead else r["label"]

    def other(r) -> str:          # "in the other three innings" / "bowling second"
        return "in the other three innings" if multi else BI.label(kind, BI.others(kind, r["slot"])[0], bowling).lower()

    def words(v, dec: int = 1, unit: str = "") -> str:   # "4.9 better", "0.20 worse", "the same"
        if v is None or not np.isfinite(v):
            return ""
        if unit == "%" and many_times(-v):       # ("705% worse" says nothing to anybody)
            return f"{1 - v / 100:.1f} times as many"
        return "the same" if round(abs(v), dec) == 0 else f"{abs(v):.{dec}f}{unit} {'better' if v > 0 else 'worse'}"

    def verdicts(d: pd.DataFrame, say) -> str:
        """In Tests the innings furthest above and furthest below (from 5 innings or more); in one-day cricket both sides.
        An innings with nothing to compare (no wickets, never out) says so."""
        ok = d[~d["small"].astype(bool)]
        if ok.empty:
            return (f"Not enough innings yet to say: a verdict needs {BI.SMALL} innings or more in an innings (the numbers so "
                    "far are in the table).")
        fin = ok[ok["key"].notna()]
        if multi and len(fin) > 2:
            # (said as they are: when every innings is below the usual the top one is the nearest, not "furthest
            # above"; the same the other way; the read-through of 3 December)
            hi, lo = fin["key"].max(), fin["key"].min()
            return (f"{'Furthest above' if hi > 0 else 'Nearest'}, the {say(fin.loc[fin['key'].idxmax()])} "
                    f"{'Furthest below' if lo < 0 else 'Nearest'}, the {say(fin.loc[fin['key'].idxmin()])}")
        return " ".join(say(r) if pd.notna(r["key"]) else nothing(r) for _, r in ok.iterrows())

    def nothing(r) -> str:
        if bowling and not r["wickets"]:
            return f"{r['label']}: no wickets yet in {count(r['innings'], 'innings', 'innings')}."
        return f"{r['label']}: nothing to compare with yet."

    best, weak = t[t["best"]], t[t["weakest"]]
    enough = f"only {BI.SMALL} innings or more count" if multi else f"both sides need {BI.SMALL} innings or more"
    rule = ""
    if multi:
        rule = (f"4th innings: chasing to win, unless they needed {BI.SAVE_RATE:.0f} runs an over or more in the time left "
                f"(worked out from the overs, in a match of about {counted(BI.match_length(career, section), 'over')}, this "
                "competition's longest games); a side that got there was chasing, whatever the rate.")
    views = []
    if bowling:
        t["avg_vs_other"] = t.other_average - t.average
        t["avg_vs_usual"] = t.usual_average - t.average
        t["econ_vs_other"] = t.other_economy - t.economy
        t["econ_vs_usual"] = t.usual_economy - t.economy
        haul = "five-wicket haul" if multi else "four-wicket haul"
        balls, runs, wkts = int(t.balls.sum()), int(t.runs.sum()), int(t.wickets.sum())
        total = dict(label="All", innings=int(t.innings.sum()), overs=BI.balls_to_overs(balls), runs=runs, wickets=wkts,
                     bbi=max(t.bbi, key=lambda x: int(x.split("/")[0]) * 1000 - int(x.split("/")[1])),
                     average=runs / wkts if wkts else None, economy=runs / balls * 6 if balls else None,
                     strike_rate=balls / wkts if wkts else None, hauls=int(t.hauls.sum()))

        def against(r, theirs, usual, dec) -> str:
            bits = ([f"{fmt(theirs, dec)} {other(r)}"] if r["other_innings"] and pd.notna(theirs) else []) + \
                   ([f"the usual {fmt(usual, dec)} here"] if pd.notna(usual) else [])
            return (" against " + " and ".join(bits)) if bits else ""

        def line(r, lead: str) -> str:
            n = count(r["innings"], "innings", "innings")
            if t20:
                head = (f"{fmt(r['economy'], 2)} an over ({n}, " + (f"{count(r['wickets'], 'wicket')} at {fmt(r['average'])})"
                                                                     if r["wickets"] else "no wickets)"))
                return f"{named(r, lead)}: {head}" + against(r, r["other_economy"], r["usual_economy"], 2) + "."
            if lead in ("Weakest", ""):
                head = f"{fmt(r['average'])} ({n})" if r["wickets"] else f"no wickets in {n}, economy {fmt(r['economy'], 2)}"
            else:
                head = (f"{count(r['wickets'], 'wicket')} at {fmt(r['average'])} ({n}"
                        + (f", {count(r['hauls'], haul)}" if r["hauls"] else "") + f"), economy {fmt(r['economy'], 2)}")
            tail = against(r, r["other_average"], r["usual_average"], 1)
            return f"{named(r, lead)}: {head}" + ("," if tail and not head.endswith(")") else "") + tail + "."
        normal_cols = [_col("innings", "Inns"), _col("overs", "Overs", "x"), _col("runs", "Runs"), _col("wickets", "Wkts", "n"),
                       _col("bbi", "BBI", "x", help="Best bowling in an innings"), _col("average", "Avg", "n", 1),
                       _col("economy", "Econ", "n", 2), _col("strike_rate", "SR", "m", 1, "Balls a wicket"),
                       _col("hauls", "5w" if multi else "4w+", help=f"{'Five' if multi else 'Four'} or more wickets in an innings")]
        judged = "economy (runs saved matter most in T20 cricket)" if t20 else "bowling average"
        normal_for = (("Shows in which innings of the match they take their wickets. " if multi else
                       "Shows whether they bowl better first or second. ")
                      + f"{'The best and weakest are' if multi else 'The better side is'} judged on {judged} against the usual "
                      "for main bowlers there, settled: a few innings at the usual level are added before comparing, and "
                      f"{enough}. The buttons above compare them in other ways.")
        avg_econ = lambda pre, head, help_: [   # noqa: E731
            _col("average", "Avg", "n", 1), _col(f"{pre}_average", head, "m", 1, help_), _col(f"avg_vs_{pre}", "", "d", 1),
            _col("economy", "Econ", "n", 2), _col(f"{pre}_economy", head, "m", 2, help_), _col(f"econ_vs_{pre}", "", "d", 2)]
        swap = lambda cols: cols[3:] + cols[:3] if t20 else cols   # noqa: E731  (in T20 cricket economy comes first)
        lead_val, lead_dec = ("economy", 2) if t20 else ("average", 1)
        views.append(dict(key="other", label="Other innings" if multi else "Other side",
                          cols=swap(avg_econ("other", other_head, "Their figures in their other innings")),
                          rows=None, shows=verdicts(t.assign(key=t[f"{'econ' if t20 else 'avg'}_vs_other"]), lambda r: (
                              f"{r['label']}: {lead_val} {fmt(r[lead_val], lead_dec)} against {fmt(r['other_' + lead_val], lead_dec)} "
                              f"{other(r)} ({words(r[('econ' if t20 else 'avg') + '_vs_other'], lead_dec)}).")),
                          for_="Each innings against their own figures in their other innings: where they're at their best, "
                               "measured only against themselves. Lower is better for a bowler, so + means better."))
        views.append(dict(key="usual", label="The usual", cols=swap(avg_econ("usual", "The usual",
                                                                            "Main bowlers in that innings here")),
                          rows=None, shows=verdicts(t.assign(key=t[f"{'econ' if t20 else 'avg'}_vs_usual"]), lambda r: (
                              f"{r['label']}: {lead_val} {fmt(r[lead_val], lead_dec)} against the usual {fmt(r['usual_' + lead_val], lead_dec)} "
                              f"({words(r[('econ' if t20 else 'avg') + '_vs_usual'], lead_dec)}).")),
                          for_="Each innings against the usual for the main bowlers in that innings here. Part-timers (who bowl "
                               "under a tenth of the overs on average) are left out so they don't drag the usual about. Lower is "
                               "better for a bowler, so + means better."))
        pt = BI.pitches(career, ids, player, kind, sl, w)
        if len(pt):
            pt["mates_vs"], pt["opp_vs"] = pt.mates_average - pt.average, pt.opp_average - pt.average
            pt["mates_econ_vs"], pt["opp_econ_vs"] = pt.mates_economy - pt.economy, pt.opp_economy - pt.economy
            a = pt.iloc[-1]
            one = a.innings == 1          # ("In the 1 innings they bowled in … in those innings", 29 December)
            lead, them, day = ("In the only innings they bowled in", "in it", "in that match") if one else (
                f"In the {count(a.innings, 'innings', 'innings')} they bowled in", "in those innings", "in those matches")
            views.append(dict(
                key="pitches", label="Same pitches",
                cols=[_col("average", "Avg", "n", 1), _col("mates_average", "Team-mates", "m", 1, "Their side's other bowlers in those innings"),
                      _col("mates_vs", "", "d", 1), _col("opp_average", "Other side", "m", 1, "The other side's bowlers in those matches"),
                      _col("opp_vs", "", "d", 1), _col("economy", "Econ", "n", 2), _col("mates_economy", "Team-mates", "m", 2),
                      _col("mates_econ_vs", "", "d", 2), _col("opp_economy", "Other side", "m", 2), _col("opp_econ_vs", "", "d", 2)],
                rows=SG.rows(pt, ["slot", "label", "innings", "average", "mates_average", "mates_vs", "opp_average", "opp_vs",
                                  "economy", "mates_economy", "mates_econ_vs", "opp_economy", "opp_econ_vs", "small"]),
                shows=((f"{lead}: average {fmt(a.average)} against "
                        f"{fmt(a.mates_average)} for their team-mates {them} ({words(a.mates_vs)}) and "
                        f"{fmt(a.opp_average)} for the other side's bowlers {day} ({words(a.opp_vs)}); economy "
                        f"{fmt(a.economy, 2)} against {fmt(a.mates_economy, 2)} and {fmt(a.opp_economy, 2)}."
                        if a.wickets and pd.notna(a.mates_average) and pd.notna(a.opp_average) else
                        f"{lead}: "
                        + ("no wickets yet; " if not a.wickets else "") + f"economy {fmt(a.economy, 2)}"
                        # (whoever didn't bowl isn't in it: one bowler sent down a whole innings, or the other side never bowled)
                        + "".join(f"{j}{fmt(e, 2)} for {who} ({words(v, 2)})" for j, (e, v, who) in zip((" against ", " and "), [
                            x for x in ((a.mates_economy, a.mates_econ_vs, f"their team-mates {them}"),
                                        (a.opp_economy, a.opp_econ_vs, f"the other side's bowlers {day}")) if pd.notna(x[0])])) + ".")
                       + (" Only a few innings so far." if a.small and not one else "")),
                for_="The fairest test there is: the same pitch, the same day and the same batters. Team-mates are their side's "
                     "other bowlers in the very innings they bowled in; the other side is the opposition's bowlers in those "
                     "matches. + is better."))
        if multi:
            om = BI.over_match(career, ids, player, sl, w)
            if len(om["rows"]):
                if om["enough"]:
                    shows = (f"Late in the match (3rd and 4th innings) they average {fmt(om['late'])}, against {fmt(om['early'])} "
                             f"early (1st and 2nd): {words(om['gain'], 0, '%')}. Main bowlers here are "
                             f"{words(om['usual_gain'], 0, '%')} late. "
                             + {"later": "They get better as the pitch wears, more than most: ones for the last day.",
                                "earlier": "They do their best work early in the match, on a fresh pitch.",
                                "same": "They change about as much as everyone does."}[om["verdict"]])
                else:
                    shows = (f"Not enough yet to say: that needs {BI.SMALL} innings and {BI.SMALL} wickets or more early (1st and 2nd innings), and as "
                             "many late (3rd and 4th).")
                views.append(dict(
                    key="match", label="Over the match",
                    cols=[_col("innings", "Inns"), _col("wickets", "Wkts"), _col("average", "Avg", "n", 1),
                          _col("vs_first", "On their 1st innings", "d", 0, "How much better (+) or worse than their own 1st innings", "%"),
                          _col("usual_average", "The usual", "m", 1, "Main bowlers in that innings here"),
                          _col("usual_vs_first", "Usual on its 1st", "d", 0, "How much better the usual is than the usual 1st innings", "%")],
                    rows=SG.rows(om["rows"], ["slot", "label", "innings", "wickets", "average", "vs_first", "usual_average",
                                              "usual_vs_first", "small"]),
                    shows=shows,
                    for_="Shows whether they get better as the pitch wears. Each innings is set against their own 1st innings, "
                         "and the usual against the usual 1st innings, so a bowler who improves more than everyone stands out "
                         "(+ is better; the 4th innings counts both kinds together)."))
        nb = BI.new_ball(career, ids, player, kind, sl, w)
        if len(nb):
            nb["avg_vs_usual"], nb["econ_vs_usual"] = nb.usual_average - nb.average, nb.usual_economy - nb.economy
            views.append(dict(
                key="newball", label="New ball",
                cols=[_col("innings", "Inns"), _col("overs", "Overs", "x"), _col("wickets", "Wkts"),
                      _col("per_innings", "Wkts an inns", "n", 2), _col("strike_rate", "SR", "n", 1, "Balls a wicket"),
                      _col("top_pct", "Top 3", "n", 0, "Share of their wickets that were nos. 1 to 3", "%"),
                      *swap(avg_econ("usual", "The usual", "Main bowlers doing that job here"))],
                rows=SG.rows(nb, ["slot", "label", "innings", "overs", "wickets", "per_innings", "strike_rate", "top_pct",
                                  "average", "usual_average", "avg_vs_usual", "economy", "usual_economy", "econ_vs_usual", "small"]),
                verdict=BI.new_ball_verdict(nb, t20),
                shows=(("Never opened the bowling here. " if "new" not in set(nb.slot) else "")
                       + " ".join((f"{r['label']}: {lead_val} {fmt(r[lead_val], lead_dec)} in {count(r['innings'], 'innings', 'innings')} "
                                   f"against the usual {fmt(r['usual_' + lead_val], lead_dec)} ({words(r[('econ' if t20 else 'avg') + '_vs_usual'], lead_dec)})."
                                   if pd.notna(r[lead_val]) and pd.notna(r["usual_" + lead_val]) else
                                   f"{r['label']}: no wickets yet in {count(r['innings'], 'innings', 'innings')}, economy "
                                   f"{fmt(r['economy'], 2)} against the usual {fmt(r['usual_economy'], 2)} ({words(r['econ_vs_usual'], 2)}).")
                                  for _, r in nb.iterrows())
                       + (" Only a few innings so far, so this may change." if nb.small.any() else "")),
                for_="The scorecard lists bowlers in the order they came on, so the first two in an innings opened the bowling. "
                     "Shows whether they're a new-ball bowler or better later on, each against the main bowlers doing that job "
                     "here (+ is better)."))
        if t20:
            dt = BI.dots(career, ids, player, kind, sl, w)
            if len(dt) and dt.pct.notna().any():
                dt["vs_other"], dt["vs_usual"] = dt.pct - dt.other_pct, dt.pct - dt.usual_pct
                views.append(dict(
                    key="dots", label="Dot balls",
                    cols=[_col("innings", "Inns"), _col("dots", "Dots"), _col("pct", "Dot %", "n", 1, unit="%"),
                          _col("other_pct", "Other side", "m", 1, "Their dot % on the other side", "%"), _col("vs_other", "", "d", 1),
                          _col("usual_pct", "The usual", "m", 1, "Main bowlers bowling first or second here", "%"),
                          _col("vs_usual", "", "d", 1)],
                    rows=SG.rows(dt, ["slot", "label", "innings", "dots", "pct", "other_pct", "vs_other", "usual_pct", "vs_usual", "small"]),
                    shows=" ".join(f"{r['label']}: {fmt(r['pct'])}% dot balls in {count(r['innings'], 'innings', 'innings')}, "
                                   f"against the usual {fmt(r['usual_pct'])}% ({words(r['vs_usual'])})." for _, r in dt.iterrows())
                          + (" Only a few innings so far, so this may change." if dt.small.any() else ""),
                    for_="T20 cards print dot balls instead of maidens. Every dot is pressure on the batters, so + means more "
                         "dots than on the other side or than the usual."))
        cols = ["slot", "label", "innings", "overs", "runs", "wickets", "bbi", "average", "economy", "strike_rate", "hauls",
                "other_innings", "other_average", "other_economy", "usual_average", "usual_economy", "avg_vs_other",
                "avg_vs_usual", "econ_vs_other", "econ_vs_usual", "small", "best", "weakest", "same"]
    else:
        t["vs_other"] = t.average - t.other_average
        t["vs_usual"] = t.average - t.usual_average
        t["sr_vs_other"] = t.strike_rate - t.other_sr
        t["sr_vs_usual"] = t.strike_rate - t.usual_sr
        outs, runs, balls = int((t.innings - t.not_outs).sum()), int(t.runs.sum()), int(t.balls.sum())
        total = dict(label="All", innings=int(t.innings.sum()), not_outs=int(t.not_outs.sum()), runs=runs,
                     high=max(t.high, key=lambda h: int(h.rstrip("*")) * 2 + h.endswith("*")),
                     average=runs / outs if outs else None, strike_rate=runs / balls * 100 if balls else None,
                     fifties=int(t.fifties.sum()), hundreds=int(t.hundreds.sum()))

        def line(r, lead: str) -> str:
            n = count(r["innings"], "innings", "innings")
            if lead in ("Weakest", ""):
                head = f"{fmt(r['average'])} ({n})" if pd.notna(r["average"]) else f"never out in {n}"
            else:
                head = (f"averages {fmt(r['average'])}" if pd.notna(r["average"]) else "never out") + \
                       f" ({n}, {count(r['not_outs'], 'not out', 'not out')})"
            bits = ([f"{fmt(r['other_average'])} {other(r)}"] if r["other_innings"] and pd.notna(r["other_average"]) else []) + \
                   ([f"the usual {fmt(r['usual_average'])} for their batting positions"] if pd.notna(r["usual_average"]) else [])
            return f"{named(r, lead)}: {head}" + ((" against " + " and ".join(bits)) if bits else "") + "."
        normal_cols = [_col("innings", "Inns"), _col("not_outs", "NO"), _col("runs", "Runs", "n"), _col("high", "HS", "x"),
                       _col("average", "Avg", "n", 1), _col("strike_rate", "SR", "m", 1), _col("fifties", "50"),
                       _col("hundreds", "100")]
        normal_for = (("Shows in which innings of the match they make their runs. " if multi else
                       "Shows whether they're better setting a total or chasing one. ")
                      + f"{'The best and weakest are' if multi else 'The better side is'} judged against the usual for their "
                      "batting positions, settled: a few innings at the usual level are added before comparing, and "
                      f"{enough}, so one big score can't decide it. The buttons above compare them in other ways.")
        bat = lambda pre, head, help_: [   # noqa: E731
            _col("average", "Avg", "n", 1), _col(f"{pre}_average", head, "m", 1, help_), _col(f"vs_{pre}", "", "d", 1),
            _col("strike_rate", "SR", "n", 1), _col(f"{pre}_sr", head, "m", 1, help_), _col(f"sr_vs_{pre}", "", "d", 1)]
        views.append(dict(key="other", label="Other innings" if multi else "Other side",
                          cols=bat("other", other_head, "Their figures in their other innings"), rows=None,
                          shows=verdicts(t.assign(key=t.vs_other), lambda r: (
                              f"{r['label']}: average {fmt(r['average'])} against {fmt(r['other_average'])} {other(r)} "
                              f"({words(r['vs_other'])}).")),
                          for_="Each innings against their own average in their other innings: where they're at their best, "
                               "measured only against themselves (+ is better)."))
        views.append(dict(key="usual", label="The usual",
                          cols=bat("usual", "The usual", "A batter at the positions they batted at, in that innings here"),
                          rows=None, shows=verdicts(t.assign(key=t.vs_usual), lambda r: (
                              f"{r['label']}: average {fmt(r['average'])} against the usual {fmt(r['usual_average'])} "
                              f"({words(r['vs_usual'])}).")),
                          for_="Each innings against the usual for a batter at the positions they batted at, in that innings "
                               "here, so an opener is measured against openers and a no. 7 against no. 7s (+ is better)."))
        cols = ["slot", "label", "innings", "not_outs", "runs", "high", "average", "strike_rate", "fifties", "hundreds",
                "other_innings", "other_average", "other_sr", "usual_average", "usual_sr", "vs_other", "vs_usual",
                "sr_vs_other", "sr_vs_usual", "small", "best", "weakest", "same"]
    if len(best):
        # two sides in one-day cricket: "Better batting first: ... Chasing: ..."; four innings: best and weakest
        shows = line(best.iloc[0], "Best" if multi else "Better") + " " + line(weak.iloc[0], "Weakest" if multi else "")
    elif t.same.any():
        shows = ("About the same in every innings with 5 or more" if multi else
                 f"About the same {t.label.iloc[0].lower()} and {t.label.iloc[-1].lower()}") + \
                f": once settled, within {BI.SAME}% of each other."
    elif (~t.small.astype(bool) & t.edge.notna()).sum() >= 2:
        shows = "Too close to call yet: which one is ahead still hangs on how few innings there are in one of them."
    else:
        shows = (f"Not enough innings yet to name a best or a weakest: that needs {BI.SMALL} or more in at least two of them."
                 if multi else f"Not enough innings yet to say which is better: that needs {BI.SMALL} or more on both sides.")
    # what each row's average, strike rate and economy are made from, for "how it's worked out" on every view
    if "wickets" in cols:
        t["parts"] = [dict(bruns=int(r.runs), bballs=int(r.balls), wkts=int(r.wickets), binns=int(r.innings)) for r in t.itertuples()]
        total["parts"] = dict(bruns=runs, bballs=balls, wkts=wkts, binns=total["innings"])
    else:
        t["parts"] = [dict(runs=int(r.runs), outs=int(r.innings - r.not_outs), bf=int(r.balls), inns=int(r.innings))
                      for r in t.itertuples()]
        total["parts"] = dict(runs=runs, outs=outs, bf=balls, inns=total["innings"])
    rows = SG.rows(t, cols)
    parts, total_parts = SG.clean(list(t["parts"])), SG.clean(total.pop("parts"))
    # real or luck (round 9): beside the best and the weakest innings the line names, on the measure they're judged on
    lucks = []
    if len(best):
        from . import round9 as R9
        for d, lead, up in ((best, "Best" if multi else "Better", True), (weak, "Weakest", False)):
            if len(d) and (up or multi):
                r = d.iloc[0]
                lucks.append(dict(what=named(r, lead), **R9.split_mark(career, tuple(secs or [section]), player, "bowl" if bowling else "bat", "slot", r["slot"], up,
                                                                       ids, ("economy" if t20 else "average") if bowling else "")))
    views.insert(0, dict(key="normal", label="Normal", cols=normal_cols, rows=rows, total=SG.clean(total), shows=shows,
                         for_=normal_for, lucks=lucks))
    for v in views:
        if v["rows"] is None:   # other innings and the usual: the same rows as Normal
            v["rows"] = rows
        if v["rows"] is rows:   # the parts of each row (and of the total), in the same order
            v.update(parts=parts, total_parts=total_parts)
    right = ("1st, 2nd, 3rd and 4th innings of the match" if multi else "bowling first or second" if bowling
             else "batting first or chasing")
    return dict(kind=kind, title="Innings by innings", right=right, views=views, rule=rule,
                note="For bowlers lower is better, so \"better\" means a lower average or economy (and more dot balls)."
                if bowling else "")


# ------------------------------------------------------------------ story
_IMPACTS = Few(40)


def _impacts(career, section: str, season: str, ids) -> pd.DataFrame:
    """Everybody's match impact in one competition, or one season of it: kept under those matches and the competition's usual pace, which every match there moves a little. (24
    December: a past season's was kept under its own matches only, so after new ones came in it was still by the old pace: 144 where it should have said 145.)"""
    pace = PTS.usual(career).loc[section]
    return kept_ids(career, ("impact", section, season, pace.kind, float(pace.bat), float(pace.ball)), ids, lambda: PD.match_impact(career, ids), "ccstats.playerdeep")


def _everybodys_impact(mi: pd.DataFrame) -> tuple:
    """({player: their rows}, everybody's average by name, how many matches each average is of), once for a table (the last few kept, and the table with them: every
    player's page there is set beside the same)."""
    got = _IMPACTS.get(id(mi))
    if got is None or got[0] is not mi:
        g = mi.groupby("player").impact
        got = _IMPACTS.put(id(mi), (mi, (dict(g.indices), g.mean().round(7), g.size())))
    return got[1]


def _impact(mi: pd.DataFrame, player: str, kind: str, job: str = "both") -> dict | None:
    """Match impact in every match (`mi`: every player's impact in these matches, each worked out in its own format). `job`: what
    they're in a side for, so what they did is said in their own terms (ccstats/whatfor.py)."""
    did = lambda r: WF.did(job, r.runs, r.wickets, kind if kind in WF.BIG else "one", wkts="wkt")   # noqa: E731
    at, mean, size = _everybodys_impact(mi)
    mine = mi.iloc[at.get(player, [])].sort_values("date", kind="stable")
    if mine.empty:
        return None
    best = mine.sort_values("impact", ascending=False, kind="stable").iloc[0]
    need = min(3, len(mine))   # rank among players with as many games (up to 3), so one-off games don't count
    per, own = mean[size >= need], float(mean[player])        # (their own as it is among everybody's: added up another way it was a hair less than itself)
    rank = int((per > own).sum()) + 1
    return dict(
        rows=[dict(label=f"v {r.opponent} · {r.date:%d %b %Y}", value=round(float(r.impact)), won=bool(r.won), id=r.match_id,
                   note=did(r)) for r in mine.itertuples()],
        shows=f"Average {plain(own, 0)} a match, number {rank} of the {counted(len(per), 'player')} here with {need}+ matches. "
              f"Best: {plain(best.impact, 0)} v {best.opponent} ({did(best)}).",
        is_="Their match impact in every match here, oldest first (green: a win).", best_label="Best match",
        best=f"{plain(best.impact, 0)} v {best.opponent}, {best.date:%d %b %Y} ({did(best)})",
        best_id=str(best.match_id),
        for_=f"Puts batting and bowling on one scale: {PTS.rule(kind)}.")


def _milestones(career, section, season, ids, player) -> dict:
    fa = kept_ids(career, ("fastest", section, season), ids, lambda: PD.fastest(career, ids), "ccstats.playerdeep")
    unit = fa.attrs.get("unit", "innings")
    mf = rows_of(career, fa, "player", player)
    return dict(unit=unit, rows=[dict(milestone=f"{r.milestone:,} {r.what}", took=f"{r.taken} {unit}",
                                      fastest=f"{r.rank} of {int(((fa.what == r.what) & (fa.milestone == r.milestone)).sum())}",
                                      date=SG.clean(r.date)) for r in mf.itertuples()])


def _fires(career, section, season, ids, player) -> dict:
    wb, ww = kept_ids(career, ("win_when", section, season), ids, lambda: PL.win_when(career, ids, 1), "ccstats.players")
    rows, job = [], WF.jobs(career, section).get(player, "both")
    for d, label in ((wb, f"{wb.attrs.get('big', 50)}+ with the bat"),) * (job != "bowl") + ((ww, f"{ww.attrs.get('haul', 3)}+ wickets"),) * (job != "bat"):
        r = rows_of(career, d, "player", player)
        if len(r):
            r = r.iloc[0]
            rows.append(dict(label=label, times=int(r.times), when=fmt(r.pct_when, 0) + "%", other=fmt(r.pct_other, 0) + "%"))
    no = {"bat": f"No {wb.attrs.get('big', 50)}+ scores", "bowl": f"No {ww.attrs.get('haul', 3)}-wicket hauls"}.get(job, f"No {wb.attrs.get('big', 50)}+ scores or {ww.attrs.get('haul', 3)}-wicket hauls")
    return dict(rows=rows, none=f"{no} here yet.")


def _story(career, player, section, season, ids, kind, my_matches, mi: pd.DataFrame | None = None, secs: list[str] | None = None, label=None, one_length: bool = True) -> dict:
    """`mi`: every player's match impact here, given when several formats are counted together (each its own); then also the competitions (`secs`)
    and every match's April-to-March year (`label`). `one_length`: False when they differ in length (the milestones and the big days then follow each
    format's own marks, and come from each)."""
    several = mi is not None
    out: dict = {}
    # (what they're in a side for: a bowler's story is told in wickets, a batter's in runs, an all-rounder's in both)
    job = WF.jobs(career, section if mi is None else None).get(player, "both")
    if mi is None:
        mi = _impacts(career, section, season, ids)
        out["impact"] = _impact(mi, player, mi.attrs["kind"], job)
    else:
        out["impact"] = _impact(mi, player, "several", job)
    # 30E, 30F, 30G: what each match was worth, told three ways
    one = KEEP.on_career(career, ("season_of_each", section), lambda: career.matches[career.matches.section == section].set_index("match_id").season.astype(str)) if not secs else None
    out["look"] = LOOK.story(career, secs or [section], player, ids, label if one is None else one, season in ("", "All seasons"))
    out["milestones"] = _milestones(career, section, season, ids, player) if one_length else None
    ach = kept(career, ("achievements",), lambda: PD.achievements(career))
    ma = rows_of(career, ach, "player", player, ids)
    out["badges"] = [dict(badge=r.badge, detail=r.detail, id=r.match_id, date=SG.clean(r.date)) for r in ma.itertuples() if job != "bowl" or r.badge != "Pair"]
    fi = kept(career, ("firsts", player), lambda: PL.firsts(career, player))
    fi = fi[~fi.what.isin({"bowl": ["First run"], "bat": ["First wicket"]}.get(job, []))]
    out["firsts"] = [dict(date=SG.clean(r.date), what=r.what, detail=r.detail, id=r.match_id, against=r.against) for r in fi.itertuples()]
    out["fires"] = _fires(career, section, season, ids, player) if one_length else None
    if several:         # (only their own: nobody else's page has the same competitions ticked)
        q, cp, ah = PL.quirks(career, ids, player), PL.carried(career, ids, 1, player)[1], PL.after_hundred(career, ids, 1, player)
    else:
        q = kept_ids(career, ("quirks", section, season), ids, lambda: PL.quirks(career, ids), "ccstats.players")
        _, cp = kept_ids(career, ("carried", section, season), ids, lambda: PL.carried(career, ids, 1), "ccstats.players")
        ah = kept_ids(career, ("after_hundred", section, season), ids, lambda: PL.after_hundred(career, ids), "ccstats.players")
    nine, pairs, nots, share, ah = (rows_of(career, x, "player", player) for x in (q["nineties"], q["pairs"], q["not_outs"], cp, ah))
    lines = []
    if job == "bowl":           # (the odd ones are all about batting: not a bowler's story)
        nine, pairs, nots, share, ah = (d[:0] for d in (nine, pairs, nots, share, ah))
    if len(nine):
        lines.append(f"😬 Out in the nineties {often(nine.times.iloc[0])}: {nine.scores.iloc[0]}.")
    if len(pairs):
        lines.append(f"🥚🥚 {count(pairs.pairs.iloc[0], 'pair')}: out for 0 in both innings.")
    if len(nots):
        lines.append(f"🛡️ Not out in {nots.not_outs.iloc[0]} of {nots.innings.iloc[0]} innings ({nots.pct.iloc[0]:.0f}%).")
    if len(share):
        lines.append(f"🏋️ Makes {share.share.iloc[0]:.1f}% of their team's runs in the innings they bat.")
    if len(ah):
        then = ah.next_avg.iloc[0]
        lines.append(f"💯➡️ After a hundred: {ah.next_scores.iloc[0]} ({'not out in any of them' + (f'; averages {fmt(ah.average.iloc[0])} overall' if ah.average.iloc[0] == ah.average.iloc[0] else '') if then != then else f'average {fmt(then)} against {fmt(ah.average.iloc[0])} overall'}).")
    out["quirks"] = lines
    out["compare"] = _compare(career, player, section, my_matches, job)
    return out


def _compare(career, player, section, my_matches, job: str = "both") -> dict | None:
    """Two seasons side by side, at what they're in a side for (`job`)."""
    seasons = sorted(my_matches[my_matches.section == section].season.unique(), reverse=True)
    if len(seasons) < 2:
        return None
    sec_ids = KEEP.ids_in(career, section)
    br = A.batting_record(career, sec_ids, player, by="season").set_index("season")
    wr = A.bowling_record(career, sec_ids, player, by="season").set_index("season")
    per: dict = {s: {} for s in seasons}
    for s in seasons:
        for col, dec, better in (("Mat", 0, None), ("Inns", 0, None), ("Runs", 0, "high"), ("Avg", 2, "high"),
                                 ("SR", 1, "high"), ("100", 0, "high"), ("50", 0, "high")) if job != "bowl" else (("Mat", 0, None),):
            v = br[col].get(s, np.nan) if col in br else np.nan
            v = float(v) if pd.notna(v) else None
            per[s][f"Batting {col}" if job != "bowl" else "Matches"] = dict(v=v, text=fmt(v, dec) if v is not None else "–", better=better)
        if len(wr) and job != "bat":
            for col, dec, better in (("Wkts", 0, "high"), ("Avg", 2, "low"), ("Econ", 2, "low"), ("SR", 1, "low")):
                v = wr[col].get(s, np.nan) if col in wr else np.nan
                v = float(v) if pd.notna(v) else None
                per[s][f"Bowling {col}"] = dict(v=v, text=fmt(v, dec) if v is not None else "–", better=better)
    return dict(seasons=seasons, per=per)



# ------------------------------------------------------------------ one tile, for the formats ticked on it
PARTS = ("countries", "big", "bounce")


def part(career, player: str, which: str, sections: list[str]) -> dict:
    """Country by country, Big-match player or Bounce-back for the formats ticked on that tile (your request of 14
    November: buttons on the tile itself, any formats ticked together; it opens on the page's competition). Several
    formats are counted together, each game as it was. Absent for a player who hasn't played, BadAsk for a part
    or formats that can't be."""
    if which not in PARTS:
        raise BadAsk(f"No such part: {which}")
    mine = set(of_player(career, "batting", player).match_id) | set(
        of_player(career, "bowling", player).match_id)
    if not mine:
        raise Absent(player)
    m = career.matches
    played = in_order(m, m[m.match_id.isin(mine)].section.unique())
    sections = [s for s in played if s in set(sections)] or played[:1]
    label = " + ".join(sections)
    ids = set(m[m.section.isin(sections)].match_id)
    fn = {"countries": _countries, "big": _big, "bounce": _bounce}[which]
    return SG.clean(dict(part=which, sections=sections, played=played, label=label,
                         data=kept(career, ("part", which, player, tuple(sections)), lambda: fn(career, player, label, ids))))
