"""The site checks its own numbers whenever it has nothing to do (asked for on 24 December: "a number check which checks the numbers and if incase they don't match
it finds the error and fixes it … when the site doesn't have any work like no scorecards and no calculation let it check the site nicely … and make it write
what's the error so u can fix it").

Every scorecard is read again by a small reader that shares nothing with the site's (ccstats/secondcount.py) and everybody's figures are added up from it. Then they are
set beside what the site shows, one small piece at a time:

1. every figure on every card against what the site has for that match;
2. every player's batting and bowling tables on their page, each competition and the seasons shown;
3. every side's played, won, lost and drawn in each competition;
4. every competition's record books.

It steps aside at once for any work, carries on where it was (after the site was closed too), rests once everything agrees, and starts over when a new match, a Data
check choice or an update changes anything. A number that's wrong is worked out again from nothing (quickcheck.py): if that puts it right, everything the site had
saved is thrown away and worked out afresh; what is still wrong is listed in Settings → Problems, short enough for one picture: the page, who, the
competition, which number, what the site says, what the scorecards say, and the scorecard that differs."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from ccstats import keep as KEEP
from ccstats.absent import Absent
from ccstats import secondcount as SC
from ccstats.bygroup import of_match
from ccstats.stats import BALL_QUOTA as BALLS, KIND, counted
from ccstats.stats import on_day

STAGES = ("cards", "players", "teams", "records")
WORDS = {"cards": ("scorecard", "scorecards"), "players": ("player's page", "players' pages"), "teams": ("side's record", "sides' records"),
         "records": ("competition's record book", "competitions' record books")}      # (one, several)
MOST = 400          # differences kept in one round: more than that is one fault many times over
NAMED = 2           # of each kind, how many are said in full
EVERY = 250         # pieces between two savings of the place it's at


def on() -> bool:
    """Whether the check runs by itself (not in the tests, but for its own)."""
    return os.environ.get("STATS_PACK_NUMBER_CHECK", "1") != "0"


def _rows(career, table: str, mid: str) -> list[dict]:
    return of_match(career, table, mid).to_dict("records")


class Check:
    """One round over one state of a career. `page(player)`: their page as the site shows it; `books(what, competition)`: {side: its record there} for "teams", the record
    books as the site shows them for "records"; `mine`: the sides you play as; `place`: where its place is kept; `only`: {stage: the names to look at} (what a
    round found, looked at again)."""

    def __init__(self, career, stamp: str, page, books, mine: list[str], place: Path | None = None, only: dict | None = None):
        self.c, self.stamp, self.page, self.books, self.mine, self.place, self.only = career, stamp, page, books, list(mine), place, only
        self.at = dict.fromkeys(STAGES, 0)            # how many of each are behind it
        self.of = dict.fromkeys(STAGES, 0)
        self.figures = 0                              # how many numbers have been compared
        self.found: list[dict] = []
        self.finished: float | None = None
        self.redone = False                           # everything saved was thrown away once already for this state
        self.told = False                             # what differed is in Settings → Problems
        self.count: SC.Count | None = None
        self._read_place()

    def _wanted(self, stage: str, name) -> bool:
        return self.only is None or name in self.only.get(stage, ())

    # ------------------------------------------------------------ its place, kept on disk
    def _read_place(self) -> None:
        try:
            was = json.loads(self.place.read_text(encoding="utf-8")) if self.place else {}
        except (OSError, ValueError):
            was = {}
        if was.get("stamp") == self.stamp:
            self.at.update({k: int(v) for k, v in was["at"].items() if k in self.at})
            self.of.update({k: int(v) for k, v in was["of"].items() if k in self.of})
            self.figures, self.found, self.finished, self.redone, self.told = int(was["figures"]), list(was["found"]), was["finished"], bool(was["redone"]), bool(was["told"])

    def save(self) -> None:
        if self.place is None:
            return
        try:
            tmp = self.place.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(stamp=self.stamp, at=self.at, of=self.of, figures=self.figures, found=self.found, finished=self.finished, redone=self.redone, told=self.told), default=str), encoding="utf-8")
            os.replace(tmp, self.place)
        except OSError:
            pass            # (a full disk: it starts over next time)

    # ------------------------------------------------------------ the round
    def steps(self):
        """The whole round, a small piece at a time: whoever runs it can stop, or wait, after each."""
        if self.finished:
            return
        n = 0
        try:
            for stage in STAGES:
                for _ in getattr(self, f"_{stage}")():
                    n += 1
                    if n % EVERY == 0:
                        self.save()
                    yield
            self.finished = time.time()
        finally:
            self.save()               # (stopped half way too)

    def is_told(self) -> None:
        self.told = True
        self.save()

    def let_go(self) -> None:
        """The round is over, or stopped: only how far it got stays in memory."""
        self.c = self.page = self.books = self.count = self.about = None

    def over_again(self) -> None:
        """Everything saved was thrown away and is worked out afresh: every number is looked at once more."""
        self.at, self.found, self.figures, self.finished, self.redone = dict.fromkeys(STAGES, 0), [], 0, None, True
        self.save()

    def _differ(self, page: str, who: str, section: str, what: str, site, cards, season: str = "", team: str = "", where: str = "", file: str = "") -> None:
        if len(self.found) < MOST:
            self.found.append(dict(page=page, who=who, team=team, section=section, season=season, what=what, site=_said(site), cards=_said(cards), where=where, file=file))

    def _cards(self):
        c, m = self.c, self.c.matches
        ids = m.match_id.tolist()
        cols = {k: dict(zip(ids, m[k].tolist())) for k in ("section", "season", "date", "home", "away", "source", "result_type", "winner", "format", "margin_runs", "margin_wickets", "innings_win")}
        self.about = cols
        rename, right, lone = SC.renamer(c), SC.put_right(c), SC.lone_seconds(c)
        self.count = SC.Count(cols["section"], {k: str(v) for k, v in cols["season"].items()}, cols["date"], rename, {i: BALLS[f] for i, f in cols["format"].items() if f in BALLS})
        order = sorted(ids, key=lambda i: (cols["date"][i], i))
        self.of["cards"] = len(order)
        for k, mid in enumerate(order):
            text = c.texts.get(cols["source"][mid])
            card = SC.parse(text) if text is not None else None
            if card is not None:
                SC.with_seconds(card, lone.get(str(mid)))
                card["several"] = KIND.get(cols["format"][mid]) == "multi"
            if card is None or str(mid) in right:           # (put right by the site, and listed in Data check: counted as it stands there)
                self.count.add(mid, self._as_a_card(mid))
            else:
                self.count.add(mid, card)
                if k >= self.at["cards"] and self._wanted("cards", cols["source"][mid]):
                    by = lambda t, col: _by(_rows(c, t, mid), col)   # noqa: E731
                    bat = {i: sorted(g, key=lambda x: x["position"]) for i, g in by("batting", "innings_no").items()}
                    fow = {i: [(x["wicket"], x["score"]) for x in sorted(g, key=lambda x: x["wicket"])] for i, g in by("fow", "innings_no").items()}
                    wrong = SC.against(card, {x: cols[x][mid] for x in ("home", "away", "result_type", "winner")}, _rows(c, "innings", mid), bat, by("bowling", "innings_no"), fow, rename)
                    self.figures += sum(9 + 6 * len(x["bat"]) + 4 * len(x["bowl"]) + len(x["fall"]) for x in card["innings"])
                    for no, who, what, theirs, ours in wrong:
                        self._differ("Scorecard", who, cols["section"][mid], (f"innings {no}: " if no else "") + what, ours, theirs, where=self._said_match(mid), file=cols["source"][mid])
            self.at["cards"] = max(self.at["cards"], k + 1)
            yield

    def _as_a_card(self, mid: str) -> dict:
        """A match as the site has it, in the shape the second reader gives a card: for the few the site put right."""
        a, c = self.about, self.c
        bat, bowl, fall = (_by(_rows(c, t, mid), "innings_no") for t in ("batting", "bowling", "fow"))
        kind, winner = a["result_type"][mid], a["winner"][mid]
        inns = []
        for x in _rows(c, "innings", mid):
            second = [y for y in bowl.get(x["innings_no"], [])]
            has = lambda v: v is not None and v == v and str(v) != "<NA>"   # noqa: E731
            inns.append(dict(team=x["team"], label=f"{x['team_innings']}th Innings", total=x["runs"], wkts=x["wickets"], balls=x["balls"], all_out=bool(x["all_out"]), declared=bool(x["declared"]),
                             parts={}, extras=x["extras"], fall=sorted((y["wicket"], y["score"]) for y in fall.get(x["innings_no"], [])),
                             second="M" if any(has(y["maidens"]) for y in second) else "D",
                             bat=[dict(name=y["player"], batted=bool(y["did_bat"]), runs=y["runs"], balls=y["balls"], out=bool(y["out"]), fours=y["fours"], sixes=y["sixes"], how="") for y in bat.get(x["innings_no"], [])],
                             bowl=[dict(name=y["player"], balls=y["balls"], second=y["maidens"] if has(y["maidens"]) else y["dots"], runs=y["runs"], wkts=y["wickets"]) for y in second]))
        return dict(home=a["home"][mid], away=a["away"][mid], innings=inns,
                    result={"win": f"{winner} won by {self._margin(mid)}", "draw": "Match drawn", "tie": "Match tied"}.get(kind, "No result"))

    def _margin(self, mid: str) -> str:
        a = self.about
        runs, wkts = a["margin_runs"][mid], a["margin_wickets"][mid]
        if a["innings_win"][mid]:
            return f"an innings and {int(runs) if runs == runs else 0} runs"
        return f"{int(runs)} runs" if runs == runs else f"{int(wkts) if wkts == wkts else 1} wickets"

    def _players(self):
        n, first = self.count, set()
        for p, secs in n.bat.items():
            if any(x[7] in self.mine for g in secs.values() for x in g):
                first.add(p)
        order = sorted(n.bat, key=lambda p: (p not in first, p))            # (whoever has played for your sides first)
        self.of["players"] = len(order)
        for k, p in enumerate(order):
            if k < self.at["players"] or not self._wanted("players", p):
                continue
            self._player(p)
            self.at["players"] = k + 1
            yield

    def _player(self, p: str) -> None:
        n = self.count
        try:
            d = self.page(p)
        except Absent:
            return self._differ("Player page", p, "", "the page itself", "no such player", counted(len(n.bat[p]), "competition"))
        bat, bowl = n.bat[p], n.bowl.get(p, {})
        played = {s: len({x[0] for x in g}) for s, g in bat.items()}
        self._table(p, d.get("bat_table"), "batting", {s: SC.batting(g) for s, g in bat.items()})
        self._table(p, d.get("bowl_table"), "bowling", {s: SC.bowling(g, played.get(s, 0)) for s, g in bowl.items()})
        secs = d.get("ticked") or []
        if len(secs) == 1 and str(d.get("season", "")) == "All seasons":        # (the seasons shown: those of the one competition the page opens on)
            s, year = secs[0], n.seasons
            for side, lines in (("batting", bat.get(s, [])), ("bowling", bowl.get(s, []))):
                t = (d.get(side) or {}).get("season_table")
                if t:
                    each, of = _by_season(lines, year), _by_season(bat.get(s, []), year)
                    self._table(p, t, side, {y: SC.batting(g) if side == "batting" else SC.bowling(g, len({x[0] for x in of.get(y, [])})) for y, g in each.items() if side == "batting" or g}, s)

    def _table(self, p: str, t: dict | None, side: str, mine: dict, section: str = "") -> None:
        """One of a page's tables, every figure of every row (`mine`: {competition or season: the figures from the scorecards})."""
        rows = {str(r[t["first"]]): r for r in t["rows"]} if t else {}
        for key in dict.fromkeys([*rows, *mine]):
            sec, season = (section, key) if section else (key, "")
            if key not in rows or key not in mine:
                self._differ("Player page", p, sec, f"the {side} table's row", "there" if key in rows else "missing", "there" if key in mine else "none", season)
                continue
            for col, v in mine[key].items():
                if col in rows[key]:
                    self.figures += 1
                    if not SC.same(rows[key][col], v):
                        self._differ("Player page", p, sec, f"{side}: {col}", rows[key][col], v if v is not None else "–", season, where=self._which_card(p, sec, season, side))

    def _teams(self):
        by: dict = {}
        for (sec, team), x in self.count.team.items():
            by.setdefault(sec, {})[team] = x
        order = sorted(by)
        self.of["teams"] = len(order)
        for k, sec in enumerate(order):
            if k < self.at["teams"] or not self._wanted("teams", sec):
                continue
            shown = self.books("teams", sec)
            for team, x in sorted(by[sec].items()):
                r = shown.get(team)
                if r is None:
                    self._differ("Team page", team, sec, "their record", "missing", f"{x['played']} played", team=team)
                    continue
                for what, v in SC.side(self.count, sec, team).items():
                    self.figures += 1
                    now = r[what]
                    none = now is None or now != now
                    if none != (v is None) or not none and abs(float(now) - v) > 1e-6 * max(1.0, abs(v)):
                        self._differ("Team page", team, sec, SC.SAID.get(what, what), "–" if none else int(now) if isinstance(v, int) else float(now), "–" if v is None else v, team=team)
            for team in sorted(set(shown) - set(by[sec])):
                self._differ("Team page", team, sec, "their record", f"{shown[team]['played']} played", "none", team=team)
            self.at["teams"] = k + 1
            yield

    # ------------------------------------------------------------ the record books
    def _records(self):
        n, innings, spells = self.count, {}, {}
        for who, secs in n.bat.items():
            for s, g in secs.items():
                innings.setdefault(s, []).extend((x, who) for x in g if x[1])
        for who, secs in n.bowl.items():
            for s, g in secs.items():
                spells.setdefault(s, []).extend((x, who) for x in g)
        order = sorted(n.totals)
        several = {sec for mid, sec in n.sections.items() if KIND.get(self.about["format"][mid]) == "multi"}
        self.of["records"] = len(order)
        for k, sec in enumerate(order):
            if k < self.at["records"] or not self._wanted("records", sec):
                continue
            tables = {t["title"]: t for g in self.books("records", sec)["groups"] for t in g["tables"]}
            for title, mine in _records_of(n, sec, innings.get(sec, []), spells.get(sec, []), sec in several).items():
                self._record(sec, title, tables.get(title), mine)
            self.at["records"] = k + 1
            yield

    def _record(self, sec: str, title: str, t: dict | None, mine: list[tuple]) -> None:
        """One record list: the numbers in order, and each holder's own (`mine`: [(the number it goes by, holder, match, the text's start)], the best first; a holder with no match is a
        season's; one without a name is a pair, who they were being the site's own finding)."""
        rows = t["rows"] if t else []
        top = mine[:len(rows)] if rows else mine[:1]
        self.figures += len(rows)
        numbers: dict = {}
        for x in mine:
            numbers.setdefault((x[1], x[2], x[3]), set()).add(x[0])
        for at in range(max(len(rows), len(top))):
            if at >= len(rows) or at >= len(top):
                site = f"no. {at + 1}: {rows[at][1]} {rows[at][2]}" if at < len(rows) else "none"
                cards = " ".join(filter(None, (f"no. {at + 1}:", top[at][1], top[at][3]))) if at < len(top) else "none"
                return self._differ("Records", title, sec, title, site, cards, where=self._said_match(top[at][2]) if at < len(top) and top[at][2] else "")
            r, x = rows[at], top[at]
            holder, value, mid = str(r[1]).replace(" 🆕", ""), str(r[2]).split(" (")[0].replace(",", ""), (t.get("links") or [None] * len(rows))[at]
            is_ = numbers.get((None if x[1] is None else holder, mid if x[2] is not None else None, value), set())
            if x[0] in is_:                   # (theirs, and as good as the one that belongs here: level ones may stand either way round)
                continue
            # the number itself is wrong, or it isn't in its place, or it's somebody else's
            if is_ or value != x[3]:
                return self._differ("Records", title, sec, title, f"no. {at + 1}: {holder} {r[2]}", " ".join(filter(None, (f"no. {at + 1}:", x[1], x[3]))), where=self._said_match(x[2]) if x[2] else "")
            self._differ("Records", holder, sec, title, f"{holder} {value}", "not on that scorecard" if mid is not None else "not theirs", where=self._said_match(mid) if mid is not None else "")

    # ------------------------------------------------------------ which scorecard it is
    def again(self) -> dict:
        """What to look at again: {stage: the names} of everything that differed."""
        out: dict = {}
        for x in self.found:
            stage, name = {"Scorecard": ("cards", x["file"]), "Player page": ("players", x["who"]), "Team page": ("teams", x["section"]), "Records": ("records", x["section"])}[x["page"]]
            out.setdefault(stage, []).append(name)
        return {k: sorted(set(v)) for k, v in out.items()}

    def _said_match(self, mid: str) -> str:
        a = self.about
        return f"{a['home'][mid]} v {a['away'][mid]}, {on_day(a['date'][mid])} ({a['source'][mid]})"

    def _which_card(self, p: str, sec: str, season: str, side: str) -> str:
        """The first match where the site's own line for this player isn't the card's ("" when every line agrees: then it's the adding up)."""
        n, table = self.count, "batting" if side == "batting" else "bowling"
        lines = [x for x in getattr(n, "bat" if side == "batting" else "bowl").get(p, {}).get(sec, []) if not season or n.seasons[x[0]] == season]
        mine: dict = {}
        for x in lines:
            mine.setdefault(x[0], []).append(x[2:7] if side == "batting" else (x[1], x[4], x[5]))
        d = getattr(self.c, table)
        d = d[(d.player == p) & (d.did_bat if side == "batting" else d.balls > 0)]
        site: dict = {}
        cols = ("runs", "balls", "out", "fours", "sixes") if side == "batting" else ("balls", "runs", "wickets")
        for mid, *v in zip(d.match_id.tolist(), *(d[k].tolist() for k in cols)):
            if n.sections[mid] == sec and (not season or n.seasons[mid] == season):
                site.setdefault(mid, []).append(tuple(v))
        if side == "batting":
            mine = {mid: [v for x, v in zip([y for y in lines if y[0] == mid], g) if x[1]] for mid, g in mine.items()}
            mine = {mid: g for mid, g in mine.items() if g}
        for mid in dict.fromkeys([*mine, *site]):
            if sorted(map(tuple, mine.get(mid, []))) != sorted(site.get(mid, [])):
                return self._said_match(mid)
        return ""

    # ------------------------------------------------------------ said
    def progress(self) -> dict:
        """For Settings → Problems: {finished (when, or None), figures, stages: [{what, at, of}], wrong}."""
        return dict(finished=self.finished, figures=self.figures, wrong=len(self.found), stages=[dict(what=WORDS[k][self.of[k] != 1], at=self.at[k], of=self.of[k]) for k in STAGES])


def _by(rows: list[dict], col: str) -> dict:
    out: dict = {}
    for r in rows:
        out.setdefault(r[col], []).append(r)
    return out


def _by_season(lines: list[tuple], year: dict) -> dict:
    out: dict = {}
    for x in lines:
        out.setdefault(year[x[0]], []).append(x)
    return out


def _said(v) -> str:
    return f"{v:.2f}" if isinstance(v, float) else f"{v:,}" if isinstance(v, int) and not isinstance(v, bool) else str(v)


def _records_of(n: SC.Count, sec: str, innings: list, spells: list, several: bool = False) -> dict[str, list[tuple]]:
    """The record lists that can be told from the cards alone: {title: [(number, holder, match, the text's start)], the best first}. Level ones: the earlier first."""
    day = n.days
    best = lambda rows, low=False: sorted(rows, key=lambda x: ((x[0] if low else -x[0]), day[x[2]] if x[2] else 0))   # noqa: E731
    season: dict = {}
    out = {"Highest individual scores": best([(x[2] * 2 + (not x[4]), who, x[0], f"{x[2]}{'' if x[4] else '*'}") for x, who in innings]),
           "Most sixes in an innings": best([(x[6], who, x[0], str(x[6])) for x, who in innings if x[6]]),
           "Best bowling in an innings": best([(x[5] * 1000 - x[4], who, x[0], f"{x[5]}/{x[4]}") for x, who in spells])}
    for x, who in innings:
        a = season.setdefault(("runs", who, n.seasons[x[0]]), [0, 0])
        a[0] += x[2]
    for x, who in spells:
        a = season.setdefault(("wickets", who, n.seasons[x[0]]), [0, 0])
        a[0] += x[5]
        a[1] += x[4]
    total = lambda x: str(x[0]) if x[1] else f"{x[0]}/{x[5]}{'d' if x[6] else ''}"      # noqa: E731
    made = n.totals.get(sec, [])
    out["Highest team totals"] = best([(x[0], x[2], x[4], total(x)) for x in made])
    if low := [(x[0], x[2], x[4], total(x)) for x in made if x[1]]:
        out["Lowest completed totals"] = best(low, True)
    if n.wins.get(sec):
        out["Biggest wins by runs"] = best([(x[0], x[1], x[2], counted(x[0], "run").replace(",", "")) for x in n.wins[sec]])
    if n.by_innings.get(sec):
        out["Innings wins"] = best([(x[0], x[1], x[2], f"inns & {counted(x[0], 'run')}".replace(",", "")) for x in n.by_innings[sec]])
    if n.stands.get(sec):
        out["Highest partnerships"] = best([(x[0], None, x[3], f"{x[0]}{'*' if x[1] else ''}") for x in n.stands[sec]])
    if n.chases.get(sec):
        out["Most chases finished"] = sorted(((k, who, None, str(k)) for who, k in n.chases[sec].items()), key=lambda x: -x[0])
    if several:
        each: dict = {}
        for x, who in spells:
            a = each.setdefault((x[0], who), [0, 0])
            a[0] += x[5]
            a[1] += x[4]
        out["Best bowling in a match"] = best([(w * 1000 - r, who, mid, f"{w}/{r}") for (mid, who), (w, r) in each.items()])
    out["Most runs in a season"] = sorted(((v[0], who, None, str(v[0])) for (k, who, _), v in season.items() if k == "runs"), key=lambda x: -x[0])
    out["Most wickets in a season"] = [(k, who, None, str(w)) for k, who, w in sorted(((v[0] * 100000 - v[1], who, v[0]) for (k, who, _), v in season.items() if k == "wickets"), key=lambda x: -x[0])]
    # (nothing is nobody's record, as on the page: no "0", no "0/24"; but for the lowest totals, and an innings and 0 runs is a win all the same)
    return {t: rows if t in ("Lowest completed totals", "Innings wins") else [x for x in rows if x[3][:1] != "0"] for t, rows in out.items()}


# --------------------------------------------------------------------------- what goes into Settings → Problems
def apart(found: list[dict], again: list[dict]) -> tuple[list[dict], list[dict]]:
    """(what still differs when it's worked out from nothing, as it is then; what doesn't any more)."""
    key = lambda x: (x["page"], x["who"], x["section"], x["season"], x["what"], x["file"])   # noqa: E731
    now = {key(x) for x in again}
    return again, [x for x in found if key(x) not in now]


def told(found: list[dict]) -> list[dict]:
    """The differences, one line for each kind of number on each kind of page and competition: [{where, what, detail}], `what` with the first NAMED in full."""
    groups: dict = {}
    for x in found:
        groups.setdefault((x["page"], x["section"], x["what"]), []).append(x)
    out = []
    for (page, sec, what), g in sorted(groups.items(), key=lambda q: -len(q[1])):
        said = [_line(x) for x in g]
        more = f" And {len(g) - NAMED} more like it." if len(g) > NAMED else ""
        out.append(dict(where=" · ".join(filter(None, (page, sec))), what=f"{what[:1].upper()}{what[1:]}: {counted(len(g), 'number')} wrong. " + " ".join(said[:NAMED]) + more,
                        detail="\n".join(said[:40]) if len(g) > NAMED else ""))
    return out


def _line(x: dict) -> str:
    who = ", ".join(filter(None, (x["who"], x["season"])))
    card = f" Scorecard: {x['where']}." if x["where"] else " Every scorecard line of theirs agrees, so it's the adding up." if x["page"] == "Player page" else ""
    return f"{who + ': ' if who else ''}the site says {x['site']}, the scorecards say {x['cards']}.{card}"


# --------------------------------------------------------------------------- the pages as the site shows them
def site_books(career, mine: list[str], kept):
    """`books` for a Check, from the very answers the pages are sent."""
    from ccstats import analysis as A
    from . import leaderspage, teampage

    def books(what: str, sec: str):
        if what == "records":
            return leaderspage.record_books(career, sec)
        ids = teampage.where(career, sec, "All seasons", "", "all")[0]
        t = kept(career, ("team_table", tuple(ids), "all"), lambda: A.team_table(career, ids, "all"))
        return {r["team"]: r for r in t.to_dict("records")}
    return books


def fresh(home: str, name: str, only: dict, mine: list[str], picked: tuple[str, str]) -> list[dict]:
    """In a helper of its own: what differed (`only`: Check.again), looked at again on the career read afresh from its scorecards, with nothing saved used: the
    differences that are still there. Those are the site's own mistakes; the others were in what it had saved."""
    from ccstats import local
    from ccstats.loader import Career, from_scratch
    from . import playerpage
    from .cache import kept
    from .site import Site
    KEEP.DIR = None                                     # nothing kept on disk is read
    local._ready_copy = lambda d, raw: Career.from_pack(raw)   # no ready-to-read copy either
    with from_scratch():
        site = Site(local.CareerStore(Path(home)))
        site.current_name = name
        c = site.career(name)
        check = Check(c, "", lambda p: playerpage.page(c, p, *playerpage.picks(c, p, *picked)), site_books(c, mine, kept), mine, only=only)
        for _ in check.steps():
            pass
        return check.found
