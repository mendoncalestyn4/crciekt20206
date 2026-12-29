"""Season review and Honours (stage 2), as the old site's pages show them.

Season review: each competition's season in one place (the champions, Team of the Season, the leading players, the
breakout players, the best matches, the biggest upset, the records broken, your teams' report cards, the most
valuable players); international cricket gets a calendar-year review, awards style. Honours: every competition's
winners season by season, and each team's trophy cabinet. Every number comes from the same engine functions."""

from __future__ import annotations

from ccstats import competitions as CO

from ccstats import extras as E
from ccstats import mvp as MV
from ccstats import points as PT
from ccstats import seasonal as SN
from ccstats import whatfor as WF
from ccstats import wrapped as WR
from ccstats.stats import counted, games_of, kind_of, made_at, num, on_top, ordinal, plain, poss, signed_num
from ccstats.competitions import section_rank

from . import matchpage
from . import seasonlook as SNL
from . import styleguide as SG
from .cache import kept
from .teampage import XI_HOW, called, fmt, pct, table

INTL = "International cricket"
HONOURS_TABS = ["Honours board", "Trophy cabinets"]
WRAP_VIEWS = {"": "This season", "whole": "The whole April to March season", "career": "The whole career"}
IMPACT_NOTE = f"Impact: {PT.rule('several')}. No fielding is counted. International seasons are calendar years."


def choices(career) -> list[dict]:
    """Every competition's season and every international year: international cricket first, then the competitions
    in the agreed order (franchise, then domestic, the most matches first), each one's latest season first."""
    m = career.matches
    intl = SN.international_sections(career)
    secs = set(intl.values())
    rank = section_rank(m)
    opts = [((1, *rank[sec]), -g.date.max().value, sec, str(se))
            for (sec, se), g in m[~m.section.isin(secs)].groupby(["section", "season"])]
    if intl:
        opts += [((0,), -g.date.max().value, INTL, str(se)) for se, g in m[m.section.isin(secs)].groupby("season")]
    return [dict(key=f"{sec}|{se}", section=sec, season=se, label=f"{sec} {se}") for *_, sec, se in sorted(opts)]


def _xi(xi, title) -> dict:
    if xi is None or xi.empty:
        return dict(title=title, none="Not enough games yet to pick an XI.")
    out = table(["", "Role", "Player", "Team", "Why"],
                [[i + 1, r.slot, r.player, r.team, r.why] for i, r in enumerate(xi.itertuples())], num={0})
    out.update(title=title, note=f"Picked by role: 2 openers, the middle order, a wicketkeeper, an all-rounder "
               f"(bats in the top 8; runs per innings × bowling) and 4 bowlers. {XI_HOW[xi.attrs.get('kind', 't20')]} "
               f"Needs {xi.attrs.get('need', 2)}+ games here. 'Best available': not enough players in that role, so the "
               "best of the rest.")
    return out


def _parts():
    out = {"missing": {}}

    def part(name, fn):
        try:
            out[name] = SG.clean(fn())
        except Exception as e:  # noqa: BLE001 - one part that can't be worked out never stops the others
            out[name] = None
            out["missing"][name] = f"Couldn't be worked out ({type(e).__name__}: {e})"
    return out, part


def review(career, q: dict, mine: list[str]) -> dict:
    ch = choices(career)
    out: dict = dict(choices=ch, pick="", section="", season="", none="")
    if not ch:
        out["none"] = SG.NO_MATCHES
        return out
    keys = [c["key"] for c in ch]
    pick = q.get("pick", "")
    if pick not in keys:   # your team's latest competition season, else the latest of all
        m = career.matches
        mm = m[m.home.isin(mine) | m.away.isin(mine)].sort_values("date", kind="stable") if mine else m.iloc[0:0]
        intl = set(SN.international_sections(career).values())
        if len(mm):
            r = mm.iloc[-1]
            want = f"{INTL if r.section in intl else r.section}|{r.season}"
            pick = want if want in keys else keys[0]
        else:
            pick = keys[0]
    section, season = pick.split("|", 1)
    out.update(pick=pick, section=section, season=season)
    wview, wcomp = q.get("wview", ""), q.get("wcomp", "")
    wview, wcomp = ("career", "all") if wview == "careerall" else (wview if wview in WRAP_VIEWS else "", wcomp)
    out["wrapped"] = kept(career, ("wrapped", section, season, q.get("wteam", ""), wcomp, tuple(mine), wview),
                          lambda: _wrapped(career, section, season, q.get("wteam", ""), wcomp, mine, wview))
    if section == INTL:
        out["year"] = kept(career, ("year-review", season), lambda: _year(career, season))
    else:
        how = "ipl" if q.get("points") == "ipl" else "impact"
        out["season_review"] = kept(career, ("season-review", section, season, tuple(mine)),
                                    lambda: _season(career, section, season, mine))
        out["mvp"] = kept(career, ("season-mvp", section, season, how), lambda: _mvp(career, section, season, how))
        out["winners"] = kept(career, ("season-winners", section, season, tuple(mine)),
                              lambda: _winners(career, section, season, mine))
    return SG.clean(out)


def _winners(career, section, season, mine) -> dict:
    """The match-winners chart under the MVPs: who won the team's matches this season (its players of the match in
    its wins, and what they did each time); the team yours when you played here, else the side with the most wins."""
    out, part = _parts()

    def winners():
        m = career.matches
        here = m[(m.section == section) & (m.season == _sval(career, season))]
        teams = set(here.home) | set(here.away)
        if not teams:
            return None
        wins = here.winner.value_counts()
        team = next((t for t in mine if t in teams), None) or sorted(teams, key=lambda t: (-int(wins.get(t, 0)), t))[0]
        w = SG.match_winners(SG.results(career, team, here.match_id), team)
        return dict(w, team=team, yours=team in mine)
    part("winners", winners)
    return out


def _sval(career, season):
    s = career.matches.season
    return next((v for v in s.unique() if str(v) == season), season)


def _year(career, season) -> dict:
    out, part = _parts()

    def year():
        yr = SN.year_review(career, _sval(career, season))
        res = dict(title=f"International cricket {season}", counts=[dict(label=games_of(f), value=d["matches"]) for f, d in yr["formats"].items()],
                   cricketer=None, formats=[], note=IMPACT_NOTE)
        # (each in their own terms: a bowler's wickets, a batter's runs)
        intl = SN.international_sections(career)
        job = WF.jobs(career, set(intl.values()))
        jobs_in = lambda f: WF.jobs(career, intl.get(f, f))   # noqa: E731
        if len(yr["cricketer"]):
            res["cricketer"] = table(["", "Player", "Team", "Impact", "Runs", "Wkts", "Mat", "Formats"],
                                     [[i + 1, r.player, r.team, f"{plain(r.impact, 0)}", *WF.two(job.get(r.player), r.runs, r.wickets, "year"), int(r.matches), r.formats]
                                      for i, r in enumerate(yr["cricketer"].itertuples())], num={0, 3, 4, 5, 6})
        for f, d in yr["formats"].items():
            p0, tb, tw = d["player"], d["top_bat"], d["top_bowl"]
            res["formats"].append(dict(
                format=f, matches=int(d["matches"]),
                player=table(["", "Player", "Team", "Impact", "Runs", "Wkts"],
                             [[i + 1, r.player, r.team, f"{plain(r.impact, 0)}", *WF.two(jobs_in(f).get(r.player), r.runs, r.wickets, "year")]
                              for i, r in enumerate(p0.itertuples())], num={0, 3, 4, 5}) if len(p0) else None,
                most=" · ".join(([f"Most runs: {on_top(tb.player)} {int(tb.runs.iloc[0]):,}"] if len(tb) else [])
                                + ([f"Most wickets: {on_top(tw.player)} {int(tw.wickets.iloc[0])}"] if len(tw) else [])),
                xi=_xi(d["xi"], f"{f} Team of the Year {season}")))
        return res
    part("year", year)
    return out


def _season(career, section, season, mine) -> dict:
    out, part = _parts()

    def rv_():
        rv = SN.season_review(career, section, _sval(career, season), mine)
        ch = rv["champions"]
        res = dict(title=f"{section} {season}" + (" · so far" if rv["status"] != "complete" else ""),
                   complete=rv["status"] == "complete", matches=int(rv["matches"]),
                   champion=", ".join(ch.champions) if len(ch) else "–",
                   champions=[dict(team=r.champions, how=r.how, runners_up=r.runners_up or "",
                                   section="" if r.section == section else r.section) for r in ch.itertuples()],
                   final=None, leaders=None, xi=_xi(rv["xi"], f"Team of the Season · {section} {season}"),
                   best=None, upset="", records=None, records_none="", report_cards=[])
        f = rv["final"]
        if f is not None:
            res["final"] = dict(id=f.match_id, teams=f"{f.home} v {f.away}", result=f.result, pom=f.player_of_match or "")
        rows = [["Runs", r.player, made_at(r.runs, r.average, word=False)] for r in rv["top_bat"].itertuples()]
        rows += [["Wickets", r.player, made_at(r.wickets, r.average, bat=False, word=False)] for r in rv["top_bowl"].itertuples()]
        bb, bw = rv["breakout_bat"], rv["breakout_bowl"]
        if len(bb):
            r = bb.iloc[0]
            rows.append(["Breakout batter", r.player, f"{signed_num(r.now, 1)} runs added an innings (was {signed_num(r.before, 1)})"])
        if len(bw):
            r = bw.iloc[0]
            rows.append(["Breakout bowler", r.player, f"{signed_num(r.now, 1)} runs saved an innings (was {signed_num(r.before, 1)})"])
        res["leaders"] = table(["", "Player", ""], rows) if rows else None
        # the season's best matches on the match excitement rating (the one the Matches pages use)
        rt = matchpage.ratings(career, section)
        sids = set(career.matches[(career.matches.section == section) & (career.matches.season == _sval(career, season))].match_id)
        bm = rt[rt.match_id.isin(sids)].sort_values(["rating", "date"], ascending=[False, False]).head(3)
        if len(bm):
            res["best"] = table(["Match", "Rating", "Date", "Why"],
                                [[f"{r.home} v {r.away}", f"{r.rating:.1f}", f"{r.date:%d %b}",
                                  f"{r.why} ({ordinal(int(r['rank']))} of {int(r['of'])} here)"] for _, r in bm.iterrows()],
                                num={1}, links=list(bm.match_id))
        up = rv["upset"]
        if len(up):
            u = up.iloc[0]
            res["upset"] = dict(id=u.match_id, text=f"{u.winner} beat {u.loser}",
                                why=f"{u.date:%d %b} ({u.chance:.0f}% chance going in by Elo, {u.winner_elo:.0f} v {u.loser_elo:.0f})")
        rec = rv["records"]
        if len(rec):
            res["records"] = table(["Record", "Holder", "New record", "Date", "Old record"],
                                   [[r.record, r.holder, r.value, f"{r.date:%d %b}", f"{r.old_value} ({r.old_holder})"]
                                    for r in rec.itertuples()])
            res["records"]["note"] = ("Records that stood at the start of the season and were beaten during it (the latest "
                                      "new mark if it fell more than once).")
        else:
            res["records_none"] = ("The first season here sets every record, so nothing could be broken yet." if rv["first_season"]
                                   else "No records broken: every record from earlier seasons survived.")
        res["report_cards"] = [dict(team=t, card=[dict(subject=s, grade=g, why=w) for s, g, w in rc])
                               for t, rc in rv["report_cards"].items()]
        return res
    part("review", rv_)
    return out


def _mvp(career, section, season, how) -> dict:
    out, part = _parts()

    def mvp_():
        dots = bool(MV.counts_dots(career, section))
        how_ = how if dots else "impact"
        mvp = MV.season_mvp(career, section, _sval(career, season), how_)
        res = dict(points=how_, choose=dots, table=None, bars=[], shows="", for_="", note="")
        if mvp.empty:
            res["none"] = "No players yet."
            return res
        top = mvp.head(15)
        res["table"] = table(["#", "Player", "Team", "Mat", "Batting", "Bowling", "Points", "Per match"],
                             [[i, r.player, r.team, int(r.matches), fmt(r.batting, 0), fmt(r.bowling, 0),
                               fmt(r.points, 0), fmt(r.per_match, 1)] for i, r in enumerate(top.itertuples(), start=1)],
                             num={0, 3, 4, 5, 6, 7})
        res["bars"] = [dict(player=r.player, team=r.team, value=round(float(r.points)),
                            note=f"{counted(r.matches, 'match')} · batting {plain(r.batting, 0)}, bowling {plain(r.bowling, 0)}")
                       for r in mvp.head(10).itertuples()]
        a, b = mvp.iloc[0], mvp.iloc[1] if len(mvp) > 1 else None
        best_pm = mvp[mvp.matches >= max(3, int(mvp.matches.max() * 0.5))].sort_values("per_match", ascending=False, kind="stable")
        res["shows"] = (f"{SG.with_team(a.player, a.team)} leads on {counted(a.points, 'point')} from {counted(a.matches, 'match')}"
                        + (f", {a.points - b.points:.0f} ahead of {b.player}" if b is not None else "")
                        + (f". Best per match among regulars: {best_pm.iloc[0].player} on {best_pm.iloc[0].per_match:.1f}"
                           if len(best_pm) else "") + ".")
        res["for_"] = "One number for who mattered most this season, with bat and ball together."
        res.update(is_="The top ten players by " + ("IPL MVP points" if how_ == "ipl" else "impact points") + " this season, "
                       "bat and ball together.",
                   best=SG.best_line(zip(mvp.player, mvp.points), fmt=lambda v: counted(v, "point")))
        res["note"] = ("IPL MVP points, as the IPL counts them, without fielding: 3.5 a wicket, 1 a dot ball, 2.5 a four "
                       "and 3.5 a six (the IPL also gives 2.5 a catch and a stumping; no fielding is counted here)."
                       if how_ == "ipl" else
                       f"Impact points (the match impact on the Player stories page): {PT.rule(kind_of(career.matches[career.matches.section == section]))}. No fielding is counted. A name that plays for two "
                       "teams in one season is two players, so each team's is listed on its own.")
        return res
    part("mvp", mvp_)
    return out


def honours(career, q: dict, mine: list[str]) -> dict:
    tab = q.get("tab") if q.get("tab") in HONOURS_TABS else HONOURS_TABS[0]
    out: dict = dict(tabs=HONOURS_TABS, tab=tab, none="")
    h = kept(career, ("honours",), lambda: E.honours(career))
    if h.empty:
        out["none"] = ("No competition has been decided yet. Champions appear once a final is played (or, for a league with "
                       "no final like the County Championship, once the season is over).")
        return out
    # whose titles (your answer of 12 December): every team, national sides, franchise leagues or domestic
    # competitions (only the groups this career has), opening on national sides.
    # In the agreed order: Tests, ODIs, T20Is, then franchise, then domestic, most matches first within each
    m = career.matches
    level = {**m.groupby("section")["level"].first().to_dict(), **m.groupby("event")["level"].first().to_dict()}
    h = h.assign(group=h.section.map(level).fillna(""))
    groups = set(h.group)
    there = [g for g in (CO.INTERNATIONAL, CO.FRANCHISE, CO.DOMESTIC) if g in groups]
    groups = ["All"] + there
    group = q.get("group") if q.get("group") in groups else (there[0] if there else "All")
    h = h if group == "All" else h[h.group == group]
    rank = CO.event_rank(m)
    comps = sorted(h.section.unique(), key=lambda x: rank.get(x, (9, 0, 0, 0, str(x))))
    # one competition of the group, any ticked together, or every one of them ("Overall", the owner's rule of 23 December)
    ticked = [c for c in comps if c in (q.get("comp") or "").split("|")] or comps
    h = h[h.section.isin(ticked)]
    out.update(groups=groups if len(there) > 1 else [], group=group, comps=comps, ticked=ticked)
    if tab == "Honours board":
        boards = []
        for section in ticked:
            g = h[h.section == section]
            hosted = "hosts" in g and (g.hosts.fillna("") != "").any()   # a tournament whose hosts you picked
            t = table(["Season", "Champions", "How", "Runners-up", "Most runs", "Most wickets", "Player of the final"]
                      + (["Hosted in"] if hosted else []),
                      [[str(s), c, w, ru or "", tr or "", tw or "", fp or ""]
                       + ([ho or "not picked"] if hosted else [])
                       for s, c, w, ru, tr, tw, fp, ho in zip(g.season, g.champions, g.how, g.runners_up, g.top_runs,
                                                              g.top_wickets, g.final_potm,
                                                              g.hosts.fillna("") if "hosts" in g else [""] * len(g))],
                      hi=[bool(set(ct) & set(mine)) for ct in g.champion_teams])
            if hosted:
                t["badges"].append(7)
            # (the trophy after the champion's name, not before it: a name with something in front of it lost its logo, found on 23 December)
            t.update(marks=["" if "so far" in w else "🏆" for w in g.how], mark_col=1)
            t["title"] = section
            boards.append(t)
        out["boards"] = boards
        out["note"] = ("Champions come from the final. A league with no final (like the County Championship) is won by the "
                       "team top of the table once the season is over; until then it shows who is leading. Bilateral "
                       "series are on the Competitions page.")
    else:
        won = h[~h.how.str.contains("so far")].explode("champion_teams")
        counts = won.champion_teams.value_counts()
        if counts.empty:
            out["cabinet"] = None
            out["cabinet_none"] = "No titles decided yet."
        else:
            out["cabinet"] = table(["Team", "Titles", "Won"],
                                   [[t, int(n), ", ".join(f"{s} {y}" + (" (shared)" if "shared" in w else "")
                                                          for s, y, w in zip(won[won.champion_teams == t].section,
                                                                             won[won.champion_teams == t].season,
                                                                             won[won.champion_teams == t].how))]
                                    for t, n in counts.items()], num={1}, hi=[t in mine for t in counts.index])
    return SG.clean(out)


def _cap(s: str) -> str:
    """The first letter a capital, the rest as it is (str.capitalize would lower every team's name after it)."""
    return s[:1].upper() + s[1:]


def _ord(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _wrapped(career, section, season, asked, comps, mine, view="") -> dict:
    """Your season, wrapped: one team's season as ten slides (ccstats.wrapped): the picked season, the whole April-to-March
    season or the whole career (`view`), in one of the competitions the team played there or in any ticked together (`comps`,
    "A|B" or "all"; the owner's rule of 23 December). The team is yours when you played here, else the side with the most
    matches. It opens on one competition (an international year on the first format your team played); the whole
    April-to-March season on all of them."""
    out, part = _parts()

    def wrapped():
        m = career.matches
        sv = _sval(career, season)
        own = [s_ for s_ in (SN.international_sections(career).values() if section == INTL else [section])
               if ((m.section == s_) & (m.season == sv)).any()]     # (an international year has its formats)
        here = m[m.section.isin(own) & (m.season == sv)]
        views = [dict(v=v, label=label) for v, label in WRAP_VIEWS.items()]
        empty = dict(comps=[], ticked=[], teams=[], team="", views=views, view=view)
        if here.empty:
            return dict(none="No international matches this year." if section == INTL else "No matches here yet.", **empty)
        played = here.home.value_counts().add(here.away.value_counts(), fill_value=0)
        teams = sorted(played.index)
        yours = [t for t in mine if t in teams]
        team = asked if asked in teams else yours[0] if yours else sorted(teams, key=lambda t: (-played[t], t))[0]
        # the competitions the team played there: what the picker offers
        theirs, span = (x[(x.home == team) | (x.away == team)] for x in (m, here))
        year_of = theirs.match_id.map(SN.april_of(career))
        year = int(year_of[span.index].mode().max())      # (the April-to-March season most of the team's games here are in)
        span = theirs if view == "career" else theirs[year_of == year] if view == "whole" else span
        pool = CO.ordered(m, span.section.unique())
        first = [s_ for s_ in own if s_ in pool][:1] or pool[:1]
        ticked = [s_ for s_ in pool if s_ in comps.split("|")] or (pool if comps == "all" or view == "whole" else first)
        rate = lambda s_: matchpage.ratings(career, s_)     # noqa: E731
        together = called(career, ticked, pool)
        if view == "career":
            w = WR.career_wrapped(career, team, ticked, ratings_for=rate)
            label = f"the whole career{', ' if len(ticked) > 1 else ' in '}{together}"
        elif view == "whole":
            w = WR.whole_season_wrapped(career, year, team, ratings_for=rate, only=ticked)
            label = f"the whole {w['season']} season{', ' if len(ticked) > 1 else ' in '}{together}"
        elif len(ticked) == 1:
            w = WR.season_wrapped(career, ticked[0], sv, team, ratings=rate(ticked[0]))
            label = f"{ticked[0]} {season}"
        else:
            w = WR.matches_wrapped(career, span[span.section.isin(ticked)], team, str(season), ratings_for=rate)
            label = f"{season}, {together}"
        slides = []

        def add(key, kicker, head, big="", unit="", lines=(), mid=None):
            slides.append(dict(key=key, kicker=kicker, head=head, big=big, unit=unit, lines=[x for x in lines if x], id=mid))

        r = w.get("record")
        if r:
            bits = [f"won {r['won']}", f"lost {r['lost']}"] + ([f"drawn {r['drawn']}"] if r["drawn"] else []) \
                + ([f"tied {r['tied']}"] if r["tied"] else []) + ([f"no result {r['no_result']}"] if r["no_result"] else [])
            add("record", "The career" if view == "career" else "The season", f"{team} · {label}", str(r["played"]),
                "matches" if r["played"] != 1 else "match",
                [_cap(", ".join(bits)), f"Win rate {pct(r['win_pct'])}" if r["won"] + r["lost"] + r["drawn"] else ""])
        x = w.get("runs")
        if x:
            add("runs", "Top run-scorer", x["player"], str(x["runs"]), "runs",
                [f"{x['innings']} innings" + (f" · average {x['average']:.1f}" if x["average"] is not None else " · never out"),
                 f"Best: {x['best']}"])
        x = w.get("wickets")
        if x:
            add("wickets", "Top wicket-taker", x["player"], str(x["wickets"]), "wickets",
                [f"Average {x['average']:.1f}" + (f" · economy {x['economy']:.2f}" if x["economy"] is not None else "")])
        x = w.get("score")
        if x:
            add("score", "Highest score", x["player"], f"{x['runs']}{'*' if x['notout'] else ''}", "runs",
                [f"off {counted(x['balls'], 'ball')}" + (" · not out" if x["notout"] else ""), f"v {x['against']} · {x['date']}"], x["id"])
        x = w.get("bowling")
        if x:
            add("bowling", "Best bowling", x["player"], f"{x['wickets']}/{x['runs']}", "",
                [f"v {x['against']} · {x['date']}"], x["id"])
        x = w.get("stand")
        if x:
            add("stand", "Biggest stand", x["pair"] or f"{_ord(x['wicket'])} wicket", f"{x['runs']}{'*' if x['unbroken'] else ''}", "runs",
                [f"for the {_ord(x['wicket'])} wicket" + (" · unbroken" if x["unbroken"] else ""), f"v {x['against']} · {x['date']}"], x["id"])
        x = w.get("streak")
        if x:
            add("streak", "Longest winning run", f"{x['wins']} in a row" if x["wins"] > 1 else "One win at a time",
                str(x["wins"]), "wins" if x["wins"] != 1 else "win",
                [f"{x['start']} to {x['end']}" if x["wins"] > 1 else f"No two wins in a row yet · {x['end']}"])
        x = w.get("win")
        if x:
            also = x.get("also")
            add("win", "Biggest win", f"v {x['against']}", "", "",
                [x["result"], x["date"]] + ([f"Biggest chasing win: {also['result'].split(' won ', 1)[-1]} v {also['against']}"] if also else []),
                x["id"])
        x = w.get("game")
        if x:
            add("game", "Best game", x["teams"], f"{x['rating']:.1f}", "out of 10",
                [x["result"], _cap(x["why"]), f"{x['date']} · the {'' if x['rank'] == 1 else ordinal(x['rank']) + ' '}best of {x['of']:,} "
                 + ("here" if len(ticked) == 1 else f"in {x['section']}") if x.get("rank") else x["date"]], x["id"])
        x = w.get("player")
        if x:
            add("player", "Player of the career" if view == "career" else "Player of the season", x["player"],
                f"{plain(x['points'], 0)}", "impact points",
                [f"{counted(x['matches'], 'match')} · batting {num(round(x['batting']))}, bowling {num(round(x['bowling']))}"])
        if view == "career":   # the career's own slides: titles, the best season, the best series
            x = w.get("titles")
            if x:
                add("titles", "Titles", f"{x['count']} title{'s' if x['count'] != 1 else ''}", str(x["count"]),
                    "won", [", ".join(x["list"]) + (" and more" if x["count"] > len(x["list"]) else "")])
            x = w.get("records")
            if x:
                add("records", "Records held", f"{x['count']} record{'s' if x['count'] != 1 else ''}", str(x["count"]),
                    "held now", x["list"][:3] + ([f"and {x['count'] - 3} more"] if x["count"] > 3 else []))
            x = w.get("best_season")
            if x:
                add("best_season", "The best season", f"{x['section']} {x['season']}",
                    f"{x['won'] / x['played'] * 100:.0f}%", "won", [f"Won {x['won']} of {x['played']}"])
            x = w.get("best_series")
            if x:
                add("best_series", "The best series", f"v {x['against']}", x["score"], "",
                    [f"{x['format']} series · {x['date']}"], x["id"])
        note = _wrapped_note(team, ticked, view)
        # 44D, 44E: the same figures on one poster, with a panel for each competition when several are ticked
        there = span[span.section.isin(ticked)]
        span_name = {"career": "The career", "whole": str(w.get("season", season))}.get(view, str(season))

        def each(s_):
            own = there[there.section == s_]
            return WR.matches_wrapped(career, own, team, str(season), ratings_for=rate), own.match_id
        poster = SNL.poster(career, w, team, ticked, view, f"{ticked[0]} {span_name}" if len(ticked) == 1 and view != "career" else f"{ticked[0]}: the career" if len(ticked) == 1 else f"{team} {span_name}" if view != "career" else f"{team}: the career",
                            there.match_id, each)
        return dict(none="" if slides else f"{team} haven't played here yet.", comps=pool, ticked=ticked, teams=teams, team=team,
                    section=ticked[0] if len(ticked) == 1 else together,
                    season={"career": "the whole career", "whole": f"the whole {w['season']} season"}.get(view, season),
                    slides=slides, poster=poster, view=view, views=views, note=note)
    part("wrapped", wrapped)
    return out


def _wrapped_note(team: str, ticked: list[str], view: str) -> str:
    """How the slides are worked out, for what is picked."""
    several = len(ticked) > 1
    what = {"career": f"Every match {team} have played in the career", "whole": f"{poss(team)} whole April-to-March season"}.get(view, f"{poss(team)} season")
    game = "each match on its own competition's excitement rating" if several else "the excitement rating out of 10 (Matches page)"
    points = "impact points added up, each competition against its own averages" if several else "the most impact points"
    more = (", plus the titles, the records held now (the record books' top places, each competition's own), the best season (the "
            "highest win % from 5 games, each competition and season on its own) and the best series (won by the widest margin)"
            if view == "career" else "")
    return (f"{what} in {SG.listed(ticked)}{', added up' if several else ''}, from the scorecards as printed{more}. Best game: {game}. "
            f"Player of the {'career' if view == 'career' else 'season'}: {points}. * not out or unbroken.")
