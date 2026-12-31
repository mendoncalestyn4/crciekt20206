"""Opponent preview (stage 2): your team and the team you're about to play, as the old site's Opponent preview
shows them: their record and form, the predicted result, a game plan, then four tabs (head to head with who gets whom
out, about them, side by side, your best XI against them). Every number comes from the same engine functions with the
same words; it opens on your next match (from your schedule, or the rest of a series under way), else your latest."""

from __future__ import annotations

import functools

import numpy as np
import pandas as pd

from ccstats import aim as AIM
from ccstats import form as FM
from ccstats import howtheyplay as HP
from ccstats import moments as MO
from ccstats import analysis as A
from ccstats import catalogue as CAT
from ccstats import extras as E
from ccstats import points as PT
from ccstats import fixtures as FX
from ccstats import preview as PV
from ccstats import seasonal as SN
from ccstats import stillplaying as SP
from ccstats import teamplay as TP
from ccstats import together as TG
from ccstats import whatfor as WF
from ccstats import winprob as WP
from ccstats.competitions import with_stage
from ccstats.stats import averaging, better_way, between, counted, kind_of, made_at, often, only_these, ordinal, poss, signed_num
from ccstats.competitions import ordered as in_order

from . import oppolook as OPL
from . import round9 as R9
from . import styleguide as SG
from .cache import aim_fits, kept
from .teampage import _n, first_of, fmt, pct, table
from ccstats.stats import num, on_usual
from ccstats.stats import on_day

INTL = "Internationals"
FMT_SECTION = {"Test": "Tests", "ODI": "ODIs", "T20I": "T20Is"}
ONE = {"Tests": "a Test", "ODIs": "an ODI", "T20Is": "a T20I"}
TABS = ["Match plan", "Head to head", "About them", "Side by side", "Your best XI v them"]


def _sig(career, ids):
    return tuple(ids)


def page(career, q: dict, mine_all: list[str], mine_order: list[str], sched: list, remembered: dict | None = None,
         hosts: dict | None = None) -> dict:
    """The pickers (with the defaults), the top of the page and one tab, or a plain reason there's nothing. `hosts`:
    the tournaments' hosts picked (CareerSettings.hosts), for a next match in a World Cup and the like."""
    m = career.matches
    if m.empty:   # a career made before any game was played
        return SG.clean(dict(choices=[], section="", formats=[], format="", mine_opts=[], mine="", opp="", opp_opts=[],
                             none=SG.NO_MATCHES, elsewhere=[], tabs=TABS, tab=TABS[0]))
    here = set(m.section.unique())
    intl = [s for s in ("Tests", "ODIs", "T20Is") if s in here]
    counts = m.section.value_counts()
    # (in the agreed order: internationals, then franchise leagues, then domestic, most matches first in each)
    choices = ([INTL] if intl else []) + [s for s in in_order(m, counts.index) if s not in intl]
    up = kept(career, ("upcoming", repr(sched), tuple(mine_order)), lambda: FX.upcoming(career, sched, tuple(mine_order))) \
        if mine_order else None

    def place_of(team, fmt_):
        if fmt_ in FMT_SECTION and FMT_SECTION[fmt_] in intl:
            return INTL, FMT_SECTION[fmt_]
        x = m[(m.format == fmt_) & ((m.home == team) | (m.away == team))].sort_values("date", kind="stable")
        return (x.section.iloc[-1] if len(x) else None), None

    pick, fmt_pick, mine, opp = q.get("section", ""), q.get("format", ""), q.get("mine", ""), q.get("opp", "")
    if pick not in choices:      # a competition, or several, named as the other pages' addresses have them
        named = [x for x in pick.split("|") if x in intl]
        pick, fmt_pick = (INTL, named[0] if len(named) == 1 else "All") if named else (first_of(pick, choices) or pick, fmt_pick)
    if pick not in choices:   # first look: your next match, else your latest game
        start = None
        last_pick = (remembered or {}).get("section", "")
        asked = [mine] if mine in set(m.home) | set(m.away) else []     # (a team named without its competition: that team's next match, or latest game)
        coming = up if up is None or not asked else up[up.team == mine]
        if coming is not None and opp in set(coming.opponent):          # (an opponent picked on My team: the format of the next match against them)
            coming = coming[coming.opponent == opp]
        nxt = coming.iloc[0] if coming is not None and len(coming) else None
        if nxt is not None:
            start = (nxt["team"], nxt["format"], nxt["opponent"])
        elif not asked and (last_pick in intl or last_pick in choices):   # no next match: the competition you last picked anywhere
            pick, fmt_pick = (INTL, last_pick) if last_pick in intl else (last_pick, "")
        elif asked or mine_order:
            last_ = m[m.home.isin(asked or mine_order) | m.away.isin(asked or mine_order)].sort_values("date", kind="stable")
            if len(last_):
                r_ = last_.iloc[-1]
                me_ = r_.home if r_.home in (asked or mine_order) else r_.away
                start = (me_, r_.format, r_.away if r_.home == me_ else r_.home)
        if pick not in choices:
            pick = choices[0]
        if start is not None:
            sec_, fmt_ = place_of(start[0], start[1])
            if sec_ in choices:
                pick, fmt_pick, mine, opp = sec_, fmt_ or fmt_pick, mine or start[0], opp or start[2]
    group = m[m.section.isin(intl)] if pick == INTL else m[m.section == pick]
    formats = []
    if pick == INTL:
        formats = intl + ["All"]
        if fmt_pick not in formats:
            mg = group[group.home.isin(mine_order) | group.away.isin(mine_order)].sort_values("date", kind="stable")
            fmt_pick = mg.section.iloc[-1] if len(mg) else intl[0]
        sections = intl if fmt_pick == "All" else [fmt_pick]
    else:
        fmt_pick = ""
        sections = [pick]
    ids = m[m.section.isin(sections)].match_id
    here = m[m.match_id.isin(ids)]
    fmt_teams = set(here.home) | set(here.away)
    where_note = " + ".join(sections)
    fmt_words = "games here" if len(sections) > 1 or pick != INTL else sections[0]
    group_teams = set(group.home) | set(group.away)
    for s_ in sections:
        group_teams |= CAT.section_teams(m[m.section == s_], s_)[1]
    group_teams = sorted(group_teams)
    yours = [t for t in mine_all if t in group_teams or (pick == INTL and t in FX.NATIONS)]
    mine_opts = ["—"] + yours + [t for t in group_teams if t not in yours]
    if mine not in mine_opts:
        mine = yours[0] if yours else "—"
    group_fmts = set(group.format)
    sched_t = up[(up.team == mine) & up.format.isin(group_fmts)] if up is not None and len(up) and mine != "—" else None
    sched_opps = list(dict.fromkeys(sched_t.opponent)) if sched_t is not None else []
    opp_opts = sorted((set(group_teams) | set(sched_opps)) - {mine})
    out = dict(choices=[dict(section=c, matches=int(counts[intl].sum()) if c == INTL else int(counts[c])) for c in choices],
               section=pick, formats=formats, format=fmt_pick, mine_opts=mine_opts, mine=mine, opp="", opp_opts=[],
               none="", elsewhere=[], tabs=TABS, tab=q.get("tab", "") if q.get("tab", "") in TABS else TABS[0])
    if len(opp_opts) < 1:
        out["none"] = "Not enough teams here yet."
        return SG.clean(out)
    if opp not in opp_opts:
        if sched_opps and sched_opps[0] in opp_opts:
            opp = sched_opps[0]
        else:
            met_ = here[(here.home == mine) | (here.away == mine)].sort_values("date", kind="stable")
            last_opp = (met_.away.iloc[-1] if met_.home.iloc[-1] == mine else met_.home.iloc[-1]) if len(met_) else None
            opp = last_opp if last_opp in opp_opts else opp_opts[0]

    def opp_label(t):
        tags = []
        if sched_opps and t == sched_opps[0]:
            tags.append("next")
        elif t in sched_opps:
            tags.append("scheduled")
        if t not in fmt_teams:
            tags.append(f"no {fmt_words if fmt_words != 'games here' else 'games'} yet")
        return t + (f" ({', '.join(tags)})" if tags else "")
    out.update(opp=opp, opp_opts=[dict(team=t, label=opp_label(t)) for t in opp_opts])
    if opp not in fmt_teams:
        by_sec = group[(group.home == opp) | (group.away == opp)].section.value_counts()
        by_sec = by_sec[in_order(career.matches, by_sec.index)]
        if pick == INTL and len(by_sec) and fmt_pick != "All":
            out["none"] = (f"{opp} haven't played {ONE.get(fmt_pick, fmt_pick)} in this career yet. They have played "
                           + ", ".join(f"{n} {s}" for s, n in by_sec.items()) + ": switch the format to see them.")
            out["elsewhere"] = list(by_sec.index)
        else:
            out["none"] = (f"{opp} haven't played a game here in this career yet. Their preview fills in as soon as they have"
                           + (f" (they're in your schedule: {sched_t[sched_t.opponent == opp].series.iloc[0].replace(FX.AUTO, '')})."
                              if opp in sched_opps else "."))
        return SG.clean(out)
    me = None if mine == "—" else mine
    out["mine_note"] = (f"{me} haven't played {ONE.get(fmt_words, 'here')} yet in this career: your history against {opp}, "
                        "side by side and your best XI fill in after your first. Their side of the preview is below."
                        if me and me not in fmt_teams else "")
    out["where_note"] = where_note
    key = (tuple(sections), me, opp)
    # where your next match against them is, by your schedule: the same however the page was come to (until 31 December it was your very next match's ground, whoever it's against, and
    # neutral as soon as a tab or a format was clicked: the address names the competition then)
    met = up[(up.team == me) & (up.opponent == opp) & up.format.isin(set(here.format))] if up is not None and len(up) and me else None
    nxt = met.iloc[0] if met is not None and len(met) else None
    hs = _next_hosts(nxt, hosts) if nxt is not None else []
    where_default = "Neutral" if nxt is None else nxt["venue"].title() if nxt["venue"] in ("home", "away", "neutral") else "Home" if me in hs else "Away" if opp in hs else "Neutral"
    out["head"] = dict(kept(career, ("preview_head",) + key, lambda: _head(career, ids, me, opp, where_note, where_default)),
                       where_default=where_default)   # (decided now: the kept part is the same wherever it's played)
    if hs:   # your next match against them, in a tournament with hosts
        name = str(nxt["series"]).split(" · ")[0]
        out["hosted"] = kept(career, ("preview_hosted", me, opp, str(nxt["format"]), tuple(hs), name),
                             lambda: _hosted(career, me, opp, str(nxt["format"]), hs, name))
    tab = out["tab"]
    mu = q.get("mu", "") == "every"
    cur = q.get("cur", "") == "1"
    last = tab == "About them" and q.get("htp", "") == "last"
    out["body"] = kept(career, ("preview_tab", tab, mu, cur, last) + key,
                       lambda: (functools.partial(about_them, last=last) if tab == "About them" else TAB_FN[tab])(
                           career, ids, me, opp, where_note, mu, cur))
    out["mu"], out["cur"], out["htp"] = mu, cur, "last" if last else ""
    return SG.clean(out)


def _next_hosts(nxt, hosts: dict | None) -> list[str]:
    """The hosts picked for the tournament of a schedule row (its name and the year it starts), or none."""
    from ccstats import hosts as HO
    if not hosts or nxt is None or str(nxt.get("opponent", "")) == "":
        return []
    name = FX.canonical_tournament(str(nxt.get("series", "")).split(" · ")[0])
    month = str(nxt.get("month", "") or "")[:4]
    anchor = nxt.get("anchor")
    year = int(month) if month.isdigit() else (int(anchor.year) if anchor is not None and pd.notna(anchor) else None)
    return HO.clean(hosts.get(HO.key(name, year), [])) if name and year else []


def _hosted(career, me: str, opp: str, fmt_: str, hosts: list[str], name: str) -> dict:
    """Your next match is in a tournament with its hosts picked (ccstats/hosts.py): where it's played, what the
    conditions are like there (the hosts' home games and every game of tournaments played there), who of yours
    travels well there, and the hosts' record at their own tournaments."""
    from ccstats import hosts as HO
    from ccstats import planning as PLN
    label = " & ".join(hosts)
    where = ("at home" if me in hosts else f"away, in {opp}" if opp in hosts else f"on neutral ground in {label}")
    lines = [f"{me} v {opp} in the {name} is {where}: "
             + ("your home record counts." if me in hosts else f"{poss(opp)} home record counts." if opp in hosts
                else f"neither side is at home, so the conditions in {label} count.")]
    cd = PLN.conditions(career, label, fmt_)
    if cd:
        th, ev = cd["there"], cd["everywhere"]
        lines.append(f"Conditions in {label} ({counted(th['games'], f'{fmt_} game')} there): first innings {fmt(th['first'], 0)} "
                     f"(everywhere {fmt(ev['first'], 0)}), batting first wins {fmt(th['bat_first_win'], 0)}% "
                     f"({fmt(ev['bat_first_win'], 0)}%), {fmt(th['runs_per_wicket'], 1)} runs a wicket "
                     f"({fmt(ev['runs_per_wicket'], 1)}).")
    else:
        lines.append(f"Not enough {fmt_} games in {label} yet to say what conditions are like there.")
    if me not in hosts:
        tv = PLN.travellers(career, me, fmt_, host=label)
        good = [f"{r.player} averages {fmt(r.avg_away, 1)} {tv['label']} ({fmt(r.avg_home, 1)} elsewhere)"
                for r in tv["bat"].head(2).itertuples() if np.isfinite(r.diff) and r.diff >= 5]
        good += [f"{r.player} takes wickets at {fmt(r.avg_away, 1)} {tv['label']} ({fmt(r.avg_home, 1)} elsewhere)"
                 for r in tv["bowl"].head(2).itertuples() if np.isfinite(r.diff) and r.diff >= 3]
        if good:
            lines.append("Who travels well there: " + "; ".join(good) + ".")
    rec = HO.host_record(career)
    if len(rec):
        lines.append(HO.said(rec))
    return dict(title=f"🏟️ {name} · hosted in {label}", lines=[x for x in lines if x])


def _parts():
    out = {"missing": {}}

    def part(name, fn):
        try:
            out[name] = SG.clean(fn())
        except Exception as e:  # noqa: BLE001 - one part that can't be worked out never stops the others
            out[name] = None
            out["missing"][name] = f"Couldn't be worked out ({type(e).__name__}: {e})"
    return out, part


def _pv(career, ids, opp):
    return kept(career, ("opponent_preview", tuple(ids), opp), lambda: E.opponent_preview(career, ids, opp))


def _head(career, ids, me, opp, where_note, where_default) -> dict:
    out, part = _parts()
    pv = _pv(career, ids, opp)
    rec = A.team_record(pv["matches"])
    out.update(kpis=[dict(k="Played", v=f"{rec['played']}"), dict(k="Won–Lost", v=f"{rec['won']}–{rec['lost']}"),
                     dict(k="Win %", v=pct(rec["win_pct"])),
                     dict(k="Collapses", v=f"{pv['collapses']}")],
               last5=list(pv["recent"].outcome),
               caption=f"{opp} in {where_note}. Last 5: W won, L lost, D drawn, T tied, oldest first. Collapses: innings "
                       f"where they lost 4 or more wickets for 30 runs or fewer, out of {pv['innings']} innings.",
               where_default=where_default)
    if me:
        def predicted():
            res = {}
            from ccstats import rankings as R
            secs = list(career.matches[career.matches.match_id.isin(ids)].section.unique())
            honest = (" " + R.chance_line(career, secs[0])) if len(secs) == 1 else ""
            for where in ("Home", "Away", "Neutral"):
                pr = WP.predict(career, ids, me, opp, where.lower())
                parts = [f"{me} {pr['win']:.0f}%"] + ([f"draw {pr['draw']:.0f}%"] if pr["multi"] else []) + [f"{opp} {pr['lose']:.0f}%"]
                rows = [[name, why, (f"{val:.1f}%" if i == 0 else signed_num(val, 1))]          # (one decimal like the steps: "84%", −0.2 and +1.6 stood over 86%)
                        for i, (name, why, val) in enumerate(pr["steps"])]
                res[where] = dict(line=" · ".join(parts), steps=table(["Step", "Why", f"{me} chance (start, then change)"], rows, num={2}),
                                  # (round 9: the players who move it most, both sides, by what it would be without them)
                                  movers=[dict(player=x["player"], team=me if x["mine"] else opp, points=x["points"]) for x in pr.get("movers", [])],
                                  note="Built in steps: the Elo chance first, then recent form, head to head and home ground, each only as far as "
                                       "it has added something to the ratings in your career's own results"
                                       + ("; then the two elevens, each side's last one against the ones that earned its rating, weighed by what a stronger or weaker eleven than usual has "
                                          "really been worth here" if pr.get("elevens") else "") + "."
                                       + (" In multi-day cricket the draw share comes from how often games here are drawn."
                                          if pr["multi"] else "") + honest)
            return res
        if career.matches[career.matches.match_id.isin(ids)].section.nunique() > 1:
            # (every format ticked: it went by "Elo 1500 v 1500", both sides level, until 25 December)
            out["predicted"], out["missing"]["predicted"] = None, "Pick one format for a predicted result: a match is played in one, and each format has ratings of its own."
        else:
            part("predicted", predicted)
        part("plan", lambda: list(PV.game_plan(career, ids, me, opp)))

        def plan_lucks():      # (round 9, B3: the marks beside the plan's two duels)
            duels = PV.key_duels(career, ids, me, opp)
            marks = dict(zip([x["line"] for x in duels], R9.duel_marks(career, ids, [(x["batter"], x["bowler"]) for x in duels])))
            return [marks.get(x) for x in out["plan"] or []]
        part("plan_lucks", plan_lucks)
        part("aim", lambda: _aim(career, ids, me, opp))
    part("form", lambda: [dict(team=t, rows=_in_form(career, ids, t)) for t in ([me] if me else []) + [opp]])
    part("reach", lambda: _reach(career, ids, [t for t in (me, opp) if t]))
    return out


def _in_form(career, ids, team: str, n: int = 3) -> list[dict]:
    """The side's 3 most in-form players (stage 5): their last 5 innings (or bowling innings) against their own usual,
    batters and bowlers on the same footing (form.py: in the best tenth of what their own innings give), each at what they're in the side for,
    current players only."""
    fb, fw = TG.form_guide(career, ids, last=5, min_innings=5 + FM.EARLIER)
    now = set(_current(career, ids, team))
    rows = []
    for r in fb[fb.team == team].itertuples():
        if r.player in now and r.career_avg > 0 and FM.arrow(r.z) == FM.UP:
            went = f"averaging {r.recent_avg:.1f}" if r.recent_avg == r.recent_avg else f"{counted(r.recent_runs, 'run')} without being out"
            rows.append((r.z, r.recent_avg / r.career_avg - 1, dict(player=r.player, what="batting", last=r.last, line=f"{went} in the last 5 (usually {'averages ' if r.recent_avg != r.recent_avg else ''}{r.career_avg:.1f})")))
    for r in fw[fw.team == team].itertuples():
        if r.player in now and r.career_wpi > 0 and FM.arrow(r.z) == FM.UP:
            rows.append((r.z, r.recent_wpi / r.career_wpi - 1, dict(player=r.player, what="bowling", last=r.last,
                         line=f"{r.recent_wpi:.1f} wickets an innings in the last 5 (usually {r.career_wpi:.1f})")))
    rows.sort(key=lambda x: -x[0])
    seen, out = set(), []
    for _, lift, d in rows:
        if d["player"] in seen:
            continue
        seen.add(d["player"])
        out.append(dict(d, lift="not out" if lift != lift else on_usual(lift * 100)))
        if len(out) == n:
            break
    return out


def _reach(career, ids, teams: list[str]) -> list[dict]:
    """Every record within one good match for either side in this match's competitions (stage 5)."""
    from ccstats import reach as R
    secs = career.matches[career.matches.match_id.isin(ids)].section.unique()
    out = []
    for sec in secs:
        w = kept(career, ("reach", sec, tuple(teams)), lambda s=sec: R.within(career, s, teams))
        out += [dict(player=r.player, team=r.team, text=R.sentence(r)) for r in w.itertuples()]
    return out


def _aim(career, ids, me, opp) -> dict:
    """The score to aim for batting first, at home, away and on a neutral ground (ccstats.aim); in multi-day cricket the
    first-innings totals that won, drew and lost against them instead."""
    a = kept(career, ("score_to_aim", tuple(ids), me, opp), lambda: AIM.score_to_aim(career, ids, me, opp, aim_fits(career)))
    out = dict(none=a["none"], kind=a.get("kind", ""), venues={})
    if a["none"]:
        return out
    if a["kind"] == "multi":
        said = {"won": "won", "drawn": "drew", "lost": "lost"}
        for where, v in a["venues"].items():
            t, g = v["typical"], v["games"]
            got = [f"when they {said[r]}, usually {t[r]['typical']:,} ({_n(t[r]['n'], 'game')})"
                   for r in ("won", "drawn", "lost") if t[r]["n"]]
            out["venues"][where.capitalize()] = dict(
                line=(f"{poss(me)} first-innings total against {opp}: " + "; ".join(got) + ".") if got else "",
                none="" if g else f"{me} haven't played {opp} {_ground(where, me)} yet.",
                games=table(["Date", f"{poss(me)} first innings", "Result"],
                            [[x["date"], f"{x['total']:,}" + ("" if x["all_out"] else f"/{x['wickets']}"
                                                            + (" dec" if x["declared"] else "")), x["text"]] for x in g],
                            links=[x["id"] for x in g]) if g else None)
        out["note"] = ("In multi-day cricket the first-innings total doesn't decide the match on its own (declarations, the "
                       "follow-on and draws do), so instead of one target this shows the first-innings totals that won, "
                       "drew and lost against them, at home, away and on neutral grounds: the typical (middle) one of each, "
                       "and every game under it.")
        return out
    for where, v in a["venues"].items():
        line = AIM.to_make(v["even"], v["seventy"], " · ")
        warn = []
        if v["beyond"]:
            warn.append("the 70% total is more than any side has made batting first here, so it's a guess beyond what "
                        "has been seen")
        if v["below"]:
            warn.append("even a total lower than any made here would make it an even game, so it's a guess below what "
                        "has been seen")
        if v["they_set"] is not None:
            they = (f"{opp} set {v['they_set'] or 'nothing'} batting first against {me} {_ground(where, me)}, all out for 0 in their one game." if v["they_set_n"] == 1 and not v["they_set"] else
                    f"{opp} set {v['they_set']:,} batting first against {me} {_ground(where, me)}, in their one game."
                    if v["they_set_n"] == 1 else
                    f"{opp} usually set {v['they_set']:,} batting first against {me} {_ground(where, me)} ({counted(v['they_set_n'], 'game')}).")
        elif v.get("they_usual") is not None:
            they = (f"{opp} have never batted first against {me} {_ground(where, me)}{' in a game that counts here' if v.get('they_did') else ''}. Against everyone, {_ground(where, opp, True)}, "
                    + (f"they set {v['they_usual']:,} in their one game." if v["they_usual_n"] == 1 else
                       f"they usually set {v['they_usual']:,} ({counted(v['they_usual_n'], 'game')})."))
        else:
            they = f"{opp} haven't batted first {_ground(where, opp, True)} in a game that counts here yet."
        meet = v["meetings"]
        out["venues"][where.capitalize()] = dict(
            line=line, warn=("Careful: " + "; ".join(warn) + ".") if warn else "", they=they,
            meetings=table(["Date", "First innings", "Result"], [[x["date"], x["first"], x["result"]] for x in meet],
                           links=[x["id"] for x in meet]) if meet else None)
    home = a["home"]
    v = next(iter(a["venues"].values()))      # their batting and your bowling are the same wherever it is
    out["rests"] = (f"Rests on {counted(a['games'], 'finished game')} in {a['section']}. "
                    + (f"{opp} batting first make {_runs(v['their_batting'])} the usual ({_n(v['their_batting_n'], 'game')}); " if v["their_batting_n"] else f"{opp} haven't batted first here yet; ")
                    + (f"sides batting first against {me} make {_runs(v['my_bowling'])} the usual ({_n(v['my_bowling_n'], 'game')})." if v["my_bowling_n"] else f"nobody has batted first against {me} here yet."))
    out["few"] = "Few games, treat with care: fewer than 10 games behind part of this." if v["few"] else ""
    out["sure"] = AIM.right_so_far(a, a["section"])
    out["note"] = ("Worked out from every finished game where a side batted first (rain games, ties and no-results left "
                   "out), every team, not just these two: how the chance of winning rises with the total is learned from all "
                   "cricket of this length, and this competition keeps its own level of totals; playing at home is worth "
                   + (f"about {_n(round(home), 'run')} here" if round(home) >= 1 else
                      f"about {_n(round(-home), 'run')} less than playing away here" if round(home) <= -1 else
                      "almost nothing here")
                   + " (it starts near nothing and grows only as the games show it); and how well they bat and you bowl, in "
                   "runs against the usual, counts more the more games there are (5 games count half). Even game: the total "
                   "that wins half the time; 70%: the one that wins seven times in ten.")
    return out


def _runs(x: float) -> str:
    """'+12 runs on' / '8 runs under' / 'level with' the usual."""
    r = int(round(x))
    return "level with" if r == 0 else f"{abs(r)} run{'s' if abs(r) != 1 else ''} {'above' if r > 0 else 'below'}"


def _ground(where: str, team: str, own: bool = False) -> str:
    """Where a game was, said plainly: from `team`'s side ('when India are at home'), or with `own` for the opponent
    on their own ('at home', since our away is their home)."""
    if where == "neutral":
        return "on neutral grounds"
    if own:
        return "at home" if where == "away" else "away from home"
    return f"when {team} are {'at home' if where == 'home' else 'away'}"


def _their_record(career, ids, opp, where_note, part) -> None:
    """Under the head-to-head record: the opponent's own record batting first and chasing, and at home, away and on
    neutral grounds then country by country, in this competition against every side (the style guide's charts)."""
    m = career.matches
    one = m[m.match_id.isin(ids)].section.nunique() == 1
    mixed = "Pick one format to see this: formats are never mixed."

    def bat_first():
        """Their own record batting first and chasing in this competition, against everyone (the style guide's chart)."""
        if not one:
            return dict(none=mixed)
        rs = SG.results(career, opp, ids)
        if not rs:
            return dict(none=f"{opp} haven't played here yet.")
        x = SG.bat_first(career, opp, ids)
        second = "batting second" if x["multi"] else "chasing"
        x.update(who=opp, shows=f"{poss(opp)} own record batting first and {second} in {where_note}, against every side "
                                f"(not only you), with the totals they defended, lost with, chased down and failed to chase.",
                 for_="Whether they would rather set a total or chase one, and the totals that have been enough against "
                      "them: think about it at the toss.")
        count = lambda r: (r["won"], r["won"] + r["lost"] + r["drawn"])   # noqa: E731  (one rule for every win percentage: stats.win_pct)
        x.update(is_=f"{poss(opp)} wins and defeats batting first and {second} in {where_note}, with the totals that decided them.",
                 best_label="Better at",
                 best=better_way([("batting first", *count(x["first"])), (second, *count(x["chase"]))]))
        return x
    part("bat_first", bat_first)

    def where():
        """Their own record at home, away and on neutral grounds, then country by country (or ground by ground)."""
        if not one:
            return dict(none=mixed)
        rs = SG.results(career, opp, ids)
        if not rs:
            return dict(none=f"{opp} haven't played here yet.")
        v = SG.venues(rs, opp)
        v.update(who=opp, shows=f"{poss(opp)} own record in {where_note}, against every side: at home, away and on neutral "
                                f"grounds, then {'country' if v['nation'] else 'ground'} by {'country' if v['nation'] else 'ground'} "
                                f"(each bar every match there in order, green won, red lost).",
                 for_="How much they rely on home, and how they travel: where your match is decides which record counts.")
        v.update(is_=v["lines"]["is_"], best=v["lines"]["best"], best_label=v["lines"]["best_label"])
        return v
    part("where", where)


def head_to_head(career, ids, me, opp, where_note, mu, cur) -> dict:
    out, part = _parts()
    m = career.matches
    _their_record(career, ids, opp, where_note, part)   # theirs alone, so it shows with no team of yours picked
    if not me:
        out["h2h"] = dict(never="Pick your team above to see your history against them.", other="")
        return out

    def h2h():
        mt = PV.meetings(career, ids, me, opp)
        r = mt["record"]
        if not r["played"]:
            other = m[((m.home == me) & (m.away == opp)) | ((m.home == opp) & (m.away == me))]
            return dict(never=f"{me} and {opp} have never met in {where_note}. Here is what to expect from them instead: see "
                              "the other tabs for their form, key players and weak spots.",
                        other=(f"They have met {often(len(other))} in other competitions: " + ", ".join(in_order(m, other.section.unique()))
                               + ".") if len(other) else "")
        h, ty = mt["how"], mt["typical"]
        multi = TP.is_multi(TP.games(career, mt["games"].match_id))
        second = "batting second" if multi else "chasing"
        keys = []
        for team in (me, opp):
            k = mt["key"][team]
            rows, dim = [], []
            for x in k["runs"].itertuples():
                rows.append([x.player, counted(x.runs, "run"), f"{x.innings} inns, best {x.best}"])
                dim.append(x.player not in k["current"])
            for x in k["wickets"].itertuples():
                rows.append([x.player, _n(x.wickets, "wkt"), f"economy {fmt(x.economy, 2)}"])
                dim.append(x.player not in k["current"])
            for p, n in k["potm"].items():
                rows.append([p, f"{n} × Player of the Match", ""])
                dim.append(p not in k["current"])
            keys.append(dict(title=f"{poss(team)} key players in these games", rows=rows, dim=dim))
        cards = [dict(id=cd["match_id"], date=cd["date"], event=with_stage(cd["event"], cd["stage"]),
                      sides=[dict(team=t, score=s["score"], top_bat=s["top_bat"], top_bowl=s["top_bowl"]) for t, s in cd["sides"].items()],
                      potm=cd["potm"] or "", story=cd["story"]) for cd in mt["cards"]]
        return dict(never="", kpis=[dict(k="Meetings", v=f"{r['played']}"), dict(k=f"{me} record", v=TP.wdl(r)),
                                    dict(k="Win %", v=pct(r["win_pct"]))], last5=list(mt["last5"]),
                    how="How the games were won: " + "; ".join(f"{t} " + (only_these((h["bat_first_wins"][t], "batting first"), (h["chasing_wins"][t], second)) or "none yet") for t in (me, opp)) + ".",
                    typical="Typical first-innings score: " + "; ".join((f"{sec}, " if len(ty) > 1 else "") + f"{me} {fmt(a, 0)}, {opp} {fmt(b, 0)}" for sec, a, b in ty) + ".",
                    keys=keys, cards=cards)
    part("h2h", h2h)
    def matchups():
        mm = PV.matchups(career, ids, me, opp, everywhere=mu, current_only=cur)
        m = career.matches
        met = m[m.match_id.isin(set(ids)) & (((m.home == me) & (m.away == opp)) | ((m.home == opp) & (m.away == me)))]
        pool = tuple(m.match_id if mu else met.match_id)
        here, there = SP.theirs(career, ids, me), SP.theirs(career, ids, opp)
        sides = []
        for key_, title, tag in (("their_bowlers", f"{poss(opp)} bowlers v your batters", "⚠️ Watch out for"),
                                 ("our_bowlers", f"Your bowlers v {poss(opp)} batters", "🎯 Best weapon")):
            d = mm[key_].head(10)
            if d.empty:
                sides.append(dict(title=title, none="No dismissals between these players yet."))
                continue
            # (round 9: how often it would usually have been, and which ones are more than luck)
            these, batters = tuple(ids), list(d.player)
            lucks = [R9.duel_mark(career, pool, x.player, x.bowler, these, batters, among=tuple(m.match_id)) for x in d.itertuples()]
            t = table(["Bowler", "Batter", "Out", "Usual", "Innings met", "Runs (balls) in those innings"],
                      [[x.bowler, x.player, int(x.dismissals), f"{k['expected']:.1f}", int(x.innings_met), f"{num(x.runs_when_out)} ({num(x.balls_when_out)})"]
                       for x, k in zip(d.itertuples(), lucks)], num={2, 3, 4}, hi=[k["state"] == "real" for k in lucks])
            t["luck"] = [dict(state=k["state"], tip=k["tip"]) for k in lucks]
            bow, bat = (there, here) if key_ == "their_bowlers" else (here, there)
            t["dim"] = [not (x.bowler in bow and x.player in bat) for x in d.itertuples()]
            now = mm[key_][mm[key_].bowler.isin(bow) & mm[key_].player.isin(bat)]        # (a warning is about somebody you can still meet: "Danger man" was nine years gone, 30 December)
            # (one wicket makes nobody a danger man: "⚠️ Danger man: S de Kock, once v M Gayle", from one meeting, until 30 December)
            t.update(title=title, note=(f"{tag}: {now.bowler.iloc[0]}, {often(now.dismissals.iloc[0])} v {now.player.iloc[0]}." if len(now) and now.dismissals.iloc[0] > 1 else
                                        "Nobody has got the same batter out more than once yet." if d.dismissals.iloc[0] < 2 else
                                        "Nobody the two sides have now has got the same batter out more than once yet.") + (" Greyed out: one of the two hasn't played for the side here for two years." if any(t["dim"]) else ""))
            sides.append(t)
        return sides
    part("matchups", matchups)
    return out


def _how_they_play(career, ids, opp, where_note, last: bool) -> dict:
    """How they play, at the top of About them: their bowling and batting this season, read in plain words (their own
    figures only); last season instead when asked, offered when this season has fewer than 5 matches."""
    m = career.matches[career.matches.match_id.isin(ids)]
    if m.section.nunique() != 1:
        return dict(none="Pick one format to see how they play: formats are never mixed.")
    this, before, n = HP.seasons(career, ids, opp)
    season = before if last and before else this
    few = n.get(this, 0) < HP.MIN_MATCHES
    sids = m[m.season == season].match_id
    out = dict(season=season, this=this, last=before if (few or last) and before else "", showing_last=season != this,
               matches=n.get(season, 0), none="")
    if few and season == this:
        other = (f"See last season ({before}, {_n(n[before], 'match', 'matches')}) instead." if before else
                 "There's no earlier season of theirs here.")
        out["note"] = (other if not n.get(this, 0) else
                       f"{opp} have played {'only ' if n[this] == 1 else ''}{_n(n[this], 'match', 'matches')} in {where_note} this season ({this}): too few to "
                       f"read much from. " + other)
    if not n.get(season, 0):
        out["none"] = f"{opp} haven't played in {where_note} in {season} yet."
        return out
    h = HP.how_they_play(career, sids, opp)
    bw, bt = h["bowling"], h["batting"]
    one = lambda x: f"{x:.0f}"  # noqa: E731
    # ---- bowling, in words
    at = bw["at"]
    falls = [f"{'their ' if w == 1 else 'the '}{ordinal(w)}{' wicket' if w == 1 else ''} at {a['usual']:,}"
             for w, a in at.items() if a["usual"] is not None]
    bowl = []
    if falls:
        bowl.append("Opponents usually lose " + (", ".join(falls[:-1]) + " and " + falls[-1] if len(falls) > 1 else falls[0]) + ".")
    if bw["innings"]:
        bowl.append(f"They had sides 3 down for {bw['cheap_line']} or fewer in {bw['cheap']:,} of {bw['innings']:,} innings, and "
                    f"bowled them out in {bw['bowled_out']}.")
    if bw["wickets"]:
        bowl.append(f"The new-ball pair (the first two bowlers on) took {one(bw['new_ball_share'])}% of the wickets "
                    f"({bw['new_ball']:,} of {bw['wickets']:,}); {one(bw['top_order_share'])}% of the batters they got out "
                    f"were top-order (1–3).")
    style = ("attack and squeeze" if bw["attack"] and bw["squeeze"] else "attack" if bw["attack"] else
             "squeeze" if bw["squeeze"] else "neither attack nor squeeze")
    if bw["balls_per_wicket"]:
        bowl.append(f"They {style}: a wicket every {counted(bw['balls_per_wicket'], 'ball')}, {bw['economy']:.2f} runs an over"
                    + (f", {bw['dot_pct']:.0f}% dot balls" if bw["dot_pct"] is not None else "") + ".")
    # ---- batting, in words
    shape = {"blast": "blast from the start: the openers score fastest", "build": "build, then blast: the middle order "
             "scores faster than the openers", "steady": "keep much the same pace through the order"}.get(bt["shape"], "")
    bat = []
    if shape:
        bat.append(f"They {shape}.")
    if bt["runs"]:
        bat.append(f"{one(bt['four_share'])}% of their runs come in fours and {one(bt['six_share'])}% in sixes"
                   + (f"; the {bt['most_sixes'].split(' (')[0].lower()} hit the most sixes ({bt['most_sixes_n']})."
                      if bt["most_sixes"] else "."))
    if bt["usual"]:
        u = bt["usual"]
        first, next_ = (u[3], u[6] - u[3]) if 3 in u and 6 in u else (None, None)
        pace = {"fade": f" The big stands come early: the first three wickets usually put on {first}, the next three {next_}.",
                "finish": f" The big stands come later: the first three wickets usually put on {first}, the next three {next_}.",
                "even": f" The stands are much the same: the first three wickets usually put on {first}, the next three "
                        f"{next_}."}.get(bt["pace"], "")
        bat.append("Their usual score at each wicket: " + ", ".join(f"{v}/{w}" for w, v in bt["usual"].items()) + "." + pace)
    parts = table(["Part of the order", "Runs", "BF", "SR", "In fours and sixes", "4s", "6s"],
                  [[p["part"], p["runs"], p["balls"], fmt(p["strike_rate"], 1), pct(p["boundary_share"], 0), p["fours"], p["sixes"]]
                   for p in bt["parts"] if p["balls"]], num={1, 2, 3, 4, 5, 6})
    lead = []
    if style and bw["balls_per_wicket"]:
        times = often(bw["cheap"])
        lead.append(f"With the ball they {style}" + ((f", and have had sides 3 down cheaply {times} in {bw['innings']} innings"
                                                       if bw["cheap"] else f", and haven't had a side 3 down cheaply in "
                                                       f"{bw['innings']} innings") if bw["innings"] else "") + ".")
    if shape:
        lead.append(f"With the bat they {shape.split(':')[0]}.")
    out.update(summary=" ".join(lead), bowling=bowl, batting=bat, parts=parts, matches=h["matches"],
               rules=(f"Read by fixed rules, the same for every team (no overs on a scorecard): 3 down cheaply is the 3rd "
                      f"wicket by {bw['cheap_line']}; attacking is a wicket every {counted(bw['attack_line'], 'ball')} or fewer; "
                      f"squeezing is under {bw['squeeze_line']} an over; the new-ball pair is the first two bowlers on the "
                      f"card; blasting from the start is openers scoring 10% faster than the middle order (5–7), and the "
                      f"other way round is building, then blasting."))
    return out


def _current(career, ids, team: str, last: int = 10) -> list[str]:
    """The team's players in its last `last` matches here, most matches first: the side as it is now."""
    from ccstats.stillplaying import gone
    m = career.matches[career.matches.match_id.isin(ids) & ((career.matches.home == team) | (career.matches.away == team))]
    recent = set(m.sort_values(["date", "match_id"]).match_id.tail(last))
    xi = career.batting[career.batting.match_id.isin(recent) & (career.batting.team == team)]
    n = xi.player.value_counts()
    n = n[~n.index.isin(gone(career, team, ids))]            # (with another side since: not theirs any more)
    return sorted(n.index, key=lambda p: (-n[p], p))       # (equal matches: by name, the same on every machine)


def _one_section(career, ids) -> bool:
    return career.matches[career.matches.match_id.isin(ids)].section.nunique() == 1


def _danger_men(career, ids, opp, where_note) -> dict:
    """Their three most dangerous players right now: the most impact points this season (last season when this one
    has fewer than 5 matches), each with their last five innings or spells."""
    if not _one_section(career, ids):
        return dict(none="Pick one format to see their most dangerous players: here formats are never mixed.", men=[])
    section = career.matches[career.matches.match_id.isin(ids)].section.iloc[0]
    this, before, n = HP.seasons(career, ids, opp)
    season, note = this, ""
    if n.get(this, 0) < HP.MIN_MATCHES and before:
        season = before
        note = (f"{opp} " + (f"have played {_n(n[this], 'match', 'matches')} here this season" if n.get(this, 0) else "haven't played here this season") + f" ({this}), so these are last "
                f"season's ({before}, {_n(n[before], 'match', 'matches')}).")
    men = MO.danger_men(career, section, season, opp)
    if not men:
        return dict(none=f"{opp} haven't played in {where_note} in {season} yet.", men=[])
    for x in men:
        x["innings"] = [dict(i, date=on_day(i['date'], '%b %y'), text=f"{i['runs']}{'' if i['out'] else '*'} ({i['balls']})")
                        for i in x["innings"]]
        x["spells"] = [dict(w, date=on_day(w['date'], '%b %y'), text=f"{w['wickets']}/{w['runs']}") for w in x["spells"]]
        both = round(x["batting"]) and round(x["bowling"])          # ("232 impact points (232 batting, 0 bowling)", 30 December)
        x["line"] = (f"{num(round(x['points']))} impact points in {_n(x['matches'], 'match', 'matches')}"
                     + (f" ({num(round(x['batting']))} batting, {num(round(x['bowling']))} bowling)" if both else ", all with the ball" if round(x["bowling"]) else ", all with the bat"))
    return dict(none="", season=season, note=note, men=men,
                shows=f"{poss(opp)} three players with the most impact points in {where_note} in {season} (the points "
                      f"of Season review's MVPs: {PT.rule(kind_of(career.matches[career.matches.section == section]))}), each with their "
                      f"last five innings and spells here.",
                for_="The players to plan for: who is hurting sides right now, and how they've gone lately.")


def _section(career, ids) -> str:
    """The one competition these matches are of."""
    return career.matches[career.matches.match_id.isin(set(ids))].section.iloc[0]


def _big_players(career, ids, opp, where_note) -> dict | None:
    """Their players in big games (every knockout and series decider) against their ordinary games, from 3 big
    games."""
    if not _one_section(career, ids):
        return dict(none="Pick one format to see this: formats are never mixed.")
    now = _current(career, ids, opp)
    big = kept(career, ("big_games", tuple(sorted(ids))), lambda: MO.big_match_ids(career, ids))
    bm = MO.big_match(career, ids, players=now, team=opp, big=big)
    if bm.empty:
        return dict(none=f"None of {poss(opp)} current players has played {MO.BIG_MIN} or more big games (knockouts and "
                         f"series deciders) in {where_note} yet.")
    rows, job = [], WF.jobs(career, _section(career, ids))
    for r in bm.itertuples():
        bb, ob, bw, ow = r.big_bat, r.ord_bat, r.big_bowl, r.ord_bowl
        rows.append([r.player, r.big] + WF.halves(job.get(r.player),
                                                  [made_at(x["runs"], x["average"], word=False) if x["innings"] else "–" for x in (bb, ob)],
                                                  [made_at(x["wickets"], x["average"], bat=False, word=False) if x["spells"] else "–" for x in (bw, ow)]))
    t = table(["Player", "Big games", "Runs in big games", "Runs otherwise", "Wickets in big games", "Wickets otherwise"],
              rows, num={1})
    t.update(none="", shows=f"{poss(opp)} current players with {MO.BIG_MIN} or more big games in {where_note}: runs and "
                            f"wickets (with their average) in knockouts and series deciders, next to every other game; a bowler's bowling, a batter's batting.",
             for_="Who rises to the big occasion and who shrinks: the ones to fear in a final or a decider.")
    return t


def _by_country(career, ids, me, opp, where_note) -> dict:
    """Their current players' record where the match is: with you at home (in your country), away (in theirs) or on
    neutral grounds."""
    if not _one_section(career, ids):
        return dict(none="Pick one format to see this: formats are never mixed.", venues={})
    now = _current(career, ids, opp)
    bh = MO.by_host(career, ids, players=now, team=opp)
    nation = opp in FX.NATIONS
    hosts = {"Home": me, "Away": opp, "Neutral": ""} if me else {"Away": opp, "Neutral": ""}
    out, job = dict(none="", venues={}), WF.jobs(career, _section(career, ids))
    for where, host in hosts.items():
        x = bh[bh.host == host] if host is not None else bh.iloc[0:0]
        place = ("on neutral grounds" if not host else (f"in {host}" if nation else f"at {poss(host)} ground"))
        if x.empty:
            out["venues"][where] = dict(none=f"None of {poss(opp)} current players has played {place} in {where_note} yet.",
                                        place=place)
            continue
        x = x.assign(order=x.player.map({p: i for i, p in enumerate(now)})).sort_values(["matches", "order"],
                                                                                         ascending=[False, True])
        t = table(["Player", "Mat", "Runs", "Avg", "SR", "Wkts", "Avg", "Econ"],
                  [[r.player, int(r.matches)] + WF.halves(job.get(r.player), [r.bat["runs"], fmt(r.bat["average"], 1), fmt(r.bat["strike_rate"], 1)],
                                                          [r.bowl["wickets"], fmt(r.bowl["average"], 1), fmt(r.bowl["economy"], 2)]) for r in x.itertuples()],
                  num={1, 2, 3, 4, 5, 6, 7},
                  parts=[dict(runs=r.bat["runs"], outs=r.bat["outs"], bf=r.bat["balls"], inns=r.bat["innings"],
                              bruns=r.bowl["runs"], bballs=r.bowl["balls"], wkts=r.bowl["wickets"], binns=r.bowl["spells"])
                         for r in x.itertuples()])
        t.update(none="", place=place)
        out["venues"][where] = t
    out.update(shows=f"{poss(opp)} current players (those in their last 10 games here) {'in each country' if nation else 'at each ground'} "
                     f"in {where_note}: with you at home it's your {'country' if nation else 'ground'}, away theirs.",
               for_="Who is at home in the conditions of your match, and who has never played there.")
    return out



QUOTA = {"t20": "four overs", "one": "ten overs"}
DOWN = {1: "One", 2: "Two", 3: "Three", 4: "Four", 5: "Five"}


def _team_talk(career, ids, opp: str, pv: dict) -> dict | None:
    """The team talk (41D, the owner's pick of 23 December): their batters in form (runs in their last 10 games here, the last five scores),
    their bowlers in form (wickets, economy), and their average stand for each of the 1st to 6th wickets against every team's; then what
    to do about it, in three short lines."""
    bat, bowl = pv["batters"], pv["bowlers"]
    kind = kind_of(career.matches[career.matches.match_id.isin(set(ids))])
    ws = PV.weak_spot(career, ids, opp)
    ws = ws[ws.stands >= 2]
    if bat.empty and bowl.empty and ws.empty:
        return None
    tot, totw = float(bat.runs.sum()), float(bowl.wickets.sum())
    now = SP.theirs(career, ids, opp)                       # (in form for them two seasons ago and another side's since: nobody to get early)
    bat, bowl = bat[bat.player.isin(now)], bowl[bowl.player.isin(now)]
    when = career.matches.set_index("match_id").date
    b = career.batting[career.batting.match_id.isin(set(ids)) & (career.batting.team == opp) & career.batting.did_bat & career.batting.player.isin(set(bat.head(6).player))]
    b = b.assign(when=b.match_id.map(when)).sort_values(["when", "match_id", "innings_no"], kind="stable")
    last = {p: " ".join(f"{int(r.runs)}{'' if r.out else '*'}" for r in g.tail(5).itertuples()) for p, g in b.groupby("player")}
    batters = [dict(player=r.player, runs=int(r.runs), said=last.get(r.player, ""), note=f"{counted(r.innings, 'innings', 'innings')} · {averaging(r.average)} · strike rate {fmt(r.strike_rate, 1)} · best {r.best}")
               for r in bat.head(6).itertuples()]
    bowlers = [dict(player=r.player, wickets=int(r.wickets), said=f"{fmt(r.economy, 1)} an over, {counted(r.innings, 'innings', 'innings')}", note=f"economy {fmt(r.economy, 2)} · {averaging(r.average, bat=False)}")
               for r in bowl[bowl.wickets > 0].head(6).itertuples()]
    stands = [dict(wicket=int(r.wicket), value=float(r.vs), said=f"{counted(r.average, 'run')}, others {r.all:.0f}", note=counted(r.stands, "stand")) for r in ws.itertuples()]
    worst = min(stands, key=lambda x: x["value"]) if stands else None
    short = lambda p: p.split(" ", 1)[-1]   # noqa: E731 - "Sarkar", as a captain says it
    so = []
    if batters:
        top = batters[:2] if len(batters) > 1 and batters[1]["runs"] >= 0.6 * batters[0]["runs"] else batters[:1]
        so.append(dict(k="bat", text=f"{SG.listed([short(x['player']) for x in top])} early"))
    if bowlers:
        who = poss(short(bowlers[0]["player"]))
        so.append(dict(k="bowl", text=f"See off {who} {QUOTA[kind]}" if kind in QUOTA and len(set(TG.kinds(career, ids).values())) == 1 else f"Be patient with {short(bowlers[0]['player'])}"))
    if worst:
        w = worst["wicket"]
        so.append(dict(k="stand", text="The new ball at the stumps: go for the first wicket" if w == 1 else f"{DOWN[w - 1]} down: best bowler back, field in"))
    best = []
    if batters:
        r = batters[0]
        best.append(f"{r['player']}, {counted(r['runs'], 'run')}" + (f" ({r['runs'] / tot * 100:.0f}% of theirs)" if tot else ""))
    if bowlers:
        r = bowlers[0]
        best.append(f"{r['player']}, {counted(r['wickets'], 'wicket')}" + (f" ({r['wickets'] / totw * 100:.0f}%)" if totw else ""))
    # ("their softest stand is the 2nd wicket, 0% on every team's here", 30 December: level is no soft spot)
    tell = "" if not worst else (f"Their softest stand is the {ordinal(worst['wicket'])} wicket, {on_usual(worst['value'])} on every team's here." if round(worst["value"]) < 0 else
                                 f"No soft spot: the least strong stand is the {ordinal(worst['wicket'])} wicket, level with every team's here." if round(worst["value"]) == 0 else
                                 f"No soft spot: every stand is better than other sides', and the least strong is the {ordinal(worst['wicket'])} wicket, {on_usual(worst['value'])}.")
    return dict(batters=batters, bowlers=bowlers, stands=stands, worst=None if worst is None else worst["wicket"], so=so, tell=tell, **SG.lines(
        f"The dressing-room board for {opp}: their batters in form (runs in their last 10 games here, the last five scores beside them), their bowlers in form, and how their stands for the first six wickets compare with every team's; the ring is the weakest.",
        "; ".join(best), "Who to get early, who to see off, and which wicket to push hardest for.", best_label="In form"))


def about_them(career, ids, me, opp, where_note, mu, cur, last=False) -> dict:
    out, part = _parts()
    pv = _pv(career, ids, opp)
    part("how", lambda: _how_they_play(career, ids, opp, where_note, last))
    part("danger", lambda: _danger_men(career, ids, opp, where_note))
    part("big_players", lambda: _big_players(career, ids, opp, where_note))
    part("by_country", lambda: _by_country(career, ids, me, opp, where_note))

    part("talk", lambda: _team_talk(career, ids, opp, pv))        # 41D: the batters and bowlers in form and the weak spot, on one board

    def key_wicket():
        kw = PV.key_wicket(career, ids, opp)
        if kw.empty:
            return None
        h = kw.head(5)
        bar = kw.attrs["bar"]
        t = table(["Batter", "Mat", bar[:1].upper() + bar[1:], f"Win % when {bar}" if bar.endswith("+") else "Win % with one", "Win % when not" if bar.endswith("+") else "Win % without", "Gap"],
                  [[x.player, int(x.innings), int(x.good), pct(x.win_good), pct(x.win_bad), signed_num(between(x.win_good, x.win_bad))] for x in h.itertuples()],
                  num={1, 2, 3, 4, 5}, hi=[bool(h.edge.iloc[0] > 0)] + [False] * (len(h) - 1))
        if not bar.endswith("+"):
            t["note"] = f"A decent score: {kw.attrs['bars']}."
        return t
    part("key_wicket", key_wicket)

    def attack():
        at = PV.attack_to_target(career, ids, opp)
        if at.empty:
            return None
        key = at.attrs.get("key", "economy")
        base = at.attrs[key]
        h, several = at.head(6), at.attrs["several"]
        t = table(["Bowler", "Inns", "Wkts", "Econ", "Avg"] + (["On the usual"] if several else []),
                  [[x.player, int(x.innings), int(x.wickets), fmt(x.economy, 2), fmt(x.average, 1)] + ([on_usual(x.on_usual)] if several else []) for x in h.itertuples()],
                  num={1, 2, 3, 4, 5} if several else {1, 2, 3, 4}, hi=[x.on_usual > 0 if several else (getattr(x, key) or 0) > base for x in h.itertuples()],
                  parts=[dict(bruns=int(x.runs), bballs=int(x.balls), wkts=int(x.wickets), binns=int(x.innings))
                         for x in h.itertuples()])
        t["note"] = (f"On the usual: their {key} beside the average bowler's in the same formats, as much as they bowled in each. Highlighted: worse than that." if several else
                     f"Highlighted: worse than the average bowler here ({'economy' if key == 'economy' else 'average'} "
                     f"{fmt(base, 2 if key == 'economy' else 1)}).")
        return t
    part("attack", attack)

    def styles():
        bs = PV.batting_strip(career, ids, opp)
        if not len(bs):
            return None
        def paced(x) -> str:
            """Their style in words; within a twentieth of the usual pace they're neither fast nor slow (144.9 was "slow" and 146.3 "fast", 30 December)."""
            if abs(x.usual_sr - 100) <= 5:
                return "Scores lots, at the usual pace" if str(x.style).startswith("Scores lots") else "Out often, at the usual pace"
            return x.style
        return table(["Batter", "Runs", "Avg", "SR", "Style"],
                     [[x.player, int(x.runs), fmt(x.average, 1), fmt(x.strike_rate, 1), paced(x)] for x in bs.itertuples()],
                     num={1, 2, 3}, parts=[dict(runs=int(x.runs), outs=int(x.outs), bf=int(x.balls), inns=int(x.innings))
                                           for x in bs.itertuples()])
    part("styles", styles)

    def chase():
        ce = PV.chase_extremes(career, ids, opp)
        second = "Batting second" if ce["multi"] else "Chasing"
        one, two = TP.records([ce["first"], ce["second"]])
        t = table(["", "Record", "Win %"], [["Batting first", one, pct(ce["first"]["win_pct"])],
                                           [second, two, pct(ce["second"]["win_pct"])]], num={2})
        links = []
        if ce["best_chase"]:
            r_, w_, mid, o_ = ce["best_chase"]
            links.append(dict(label="Highest winning chase (their score)", text=f"{r_}/{w_} v {o_}", id=mid))
        if ce["low_defend"]:
            r_, w_, mid, o_, allout = ce["low_defend"]
            links.append(dict(label="Lowest total defended", text=(f"{r_}" if allout else f"{r_}/{w_}") + f" v {o_}", id=mid))
        t.update(title=f"Batting first or {second.lower()}", extremes=links)
        return t
    part("chase", chase)

    def venues():
        vr = PV.venue_record(career, ids, opp)
        res = {}
        for where in ("Home", "Away", "Neutral"):
            theirs = {"Home": "away", "Away": "home", "Neutral": "neutral"}[where]
            r_ = vr[theirs]
            shown = [v for v in ("home", "away", "neutral") if vr[v]["played"]]
            t = table(["", "Record", "Win %"], [[f"{v.title()} games", rec, pct(vr[v]["win_pct"])] for v, rec in zip(shown, TP.records([vr[v] for v in shown]))],
                      num={2}, hi=[v == theirs for v in shown])
            you = {"Home": "With you at home, they're away", "Away": "With you away, they're at home",
                   "Neutral": "On a neutral ground"}[where]
            t["note"] = (f"{you}: "
                         + (f"{TP.wdl(r_)} there ({pct(r_['win_pct'])})." if r_["played"] else "no games like that yet."))
            res[where] = t
        return res
    part("venues", venues)

    def big():
        bm = PV.big_matches(career, ids, opp)
        met = [(label, r_) for label, r_ in (("Knockouts", bm["knockouts"]), ("Finals", bm["finals"]), ("Series deciders", bm["deciders"])) if r_["played"]]
        rows = [[label, rec, pct(r_["win_pct"])] for (label, r_), rec in zip(met, TP.records([r_ for _, r_ in met]))]
        return table(["", "Record", "Win %"], rows, num={2}) if rows else None
    part("big", big)

    def trend():
        tr = PV.trend(career, ids, opp)
        # (their first games: nothing before them, and "(before that –)" until 30 December)
        line = f"Win % last 5: {pct(tr['recent']['win_pct'])}" + (f" (before that {pct(tr['before']['win_pct'])})" if np.isfinite(tr["before"]["win_pct"]) else "") + "."
        if np.isfinite(tr["elo_now"]):
            d = tr["elo_now"] - tr["elo_then"]
            line += f" Elo rating {tr['elo_now']:.0f} ({signed_num(d)} over the last 5), {ordinal(tr['elo_rank'])} of {tr['teams']} here."
        return dict(last=list(tr["last"]), line=line)
    part("trend", trend)

    parts_ = OPL.parts_in(career, ids)
    part("ways", lambda: OPL.ways(career, parts_, opp))                 # 65A and 65B, and 66K below: the owner's picks of 30 December
    part("aims", lambda: OPL.aims(career, parts_, opp))
    part("rings", lambda: OPL.rings(career, parts_, opp))
    return out


def side_by_side(career, ids, me, opp, where_note, mu, cur) -> dict:
    out, part = _parts()
    if not me:
        out["none"] = "Pick your team above to compare the two sides."
        return out

    def sbs():
        sb = PV.side_by_side(career, ids, me, opp)
        rows = []
        for x in sb.itertuples():
            show = (lambda v: "–" if pd.isna(v) else on_usual(v)) if x.dec < 0 else (lambda v: "–" if pd.isna(v) else fmt(v, x.dec))
            a, b = show(x.mine), show(x.theirs)
            if "Win %" in x.measure and pd.notna(x.mine):
                a += "%"
            if "Win %" in x.measure and pd.notna(x.theirs):
                b += "%"
            if x.measure == "Elo rating":              # (a rating is written 1590 everywhere, never 1,590)
                a, b = a.replace(",", ""), b.replace(",", "")
            rows.append([x.measure, ("✓ " if x.better == "mine" else "") + a, ("✓ " if x.better == "theirs" else "") + b])
        t = table(["", me, opp], rows, num={1, 2})
        n1, n2 = int((sb.better == "mine").sum()), int((sb.better == "theirs").sum())
        t.update(title=f"{me} v {opp}", right=f"in {where_note} · ✓ marks the better side on each",
                 note=f"{me} ahead on {n1}, {opp} on {n2}. Lower is better for runs per wicket conceded and economy.")
        return t
    part("sbs", sbs)
    return out


def best_xi(career, ids, me, opp, where_note, mu, cur) -> dict:
    out, part = _parts()
    if not me:
        out["none"] = "Pick your team above to see how your players do against them."
        return out

    def xi():
        pb, pw = R9.picks(career, ids, me, opp)
        multi_x = pb.attrs.get("kind") == "multi"
        res = dict(title=" ".join(f"Your {pb.attrs.get('season', '')} squad against {opp}".split()),
                   right="each player's record v them against their own record here", none="", bat=None, bowl=None, lines=[])
        if pb.empty and pw.empty:
            res["none"] = f"None of your current squad has played {opp} here yet."
            return res

        if multi_x:
            res["bat"] = table(["Player", "Inns v them", "Runs", "Avg v them", "Avg overall", "Change", "Verdict"],
                               [[r.player, int(r.inns_vs), int(r.runs_vs), fmt(r.avg_vs, 1), fmt(r.avg, 1), on_usual(r.change), r.verdict]
                                for r in pb.itertuples()], num={1, 2, 3, 4, 5}, hi=[r.mark == "pick" for r in pb.itertuples()])
        else:
            res["bat"] = table(["Player", "Inns v them", "Runs", "Avg v them", "SR v them", "Avg overall", "SR overall", "Change",
                                "Verdict"],
                               [[r.player, int(r.inns_vs), int(r.runs_vs), fmt(r.avg_vs, 1), fmt(r.sr_vs, 0), fmt(r.avg, 1),
                                 fmt(r.sr, 0), on_usual(r.change), r.verdict] for r in pb.itertuples()],
                               num={1, 2, 3, 4, 5, 6, 7}, hi=[r.mark == "pick" for r in pb.itertuples()])
        res["bat"]["dim"] = [r.mark == "think" for r in pb.itertuples()]
        cols_ = (["Player", "Inns v them", "Wkts", "Avg v them"] + ([] if multi_x else ["Econ v them"]) + ["Avg overall"]
                 + ([] if multi_x else ["Econ overall"]) + ["Change", "Verdict"])
        res["bowl"] = table(cols_, [[r.player, int(r.spells_vs), int(r.wkts_vs), fmt(r.avg_vs, 1)] + ([] if multi_x else [fmt(r.econ_vs, 2)])
                                    + [fmt(r.avg, 1)] + ([] if multi_x else [fmt(r.econ, 2)]) + [on_usual(r.change), r.verdict]
                                    for r in pw.itertuples()],
                            num=set(range(1, len(cols_) - 1)), hi=[r.mark == "pick" for r in pw.itertuples()])
        res["bowl"]["dim"] = [r.mark == "think" for r in pw.itertuples()]
        for side, d_ in (("bat", pb), ("bowl", pw)):            # round 9: is it more than luck?
            res[side]["luck"] = list(d_.luck)
        for what_, d_ in (("batting", pb), ("bowling", pw)):
            good_, bad_ = list(d_[d_.mark == "pick"].player), list(d_[d_.mark == "think"].player)
            if good_ or bad_:
                res["lines"].append(f"{what_.capitalize()}: " + (f"pick {', '.join(good_)}" if good_ else "")
                                    + ("; " if good_ and bad_ else "") + (f"think again about {', '.join(bad_)}" if bad_ else "") + ".")
        res["note"] = (("Measured on average, as in multi-day cricket." if multi_x else
                        "Batting measured on average × strike rate; bowling on average × economy (lower is better).")
                       + f" Change: their figure v this opponent against their own figure here; Pick = 25% or more better v them, Think again = 25% or more worse, from {SN.FEW_AGAINST} innings on and "
                       "only when it's more than luck. Squad = everyone who played for you in your latest season here; batting lists those in the side to bat (usually in the top 7), bowling those in it to bowl; an all-rounder is in both.")
        return res
    part("xi", xi)
    part("suggested", lambda: suggested(career, ids, me, opp))       # round 9: the eleven to pick, with your chance, and a way into the XI lab
    return out


from .matchplanpage import match_plan, suggested  # noqa: E402

TAB_FN = {"Match plan": match_plan, "Head to head": head_to_head, "About them": about_them, "Side by side": side_by_side, "Your best XI v them": best_xi}
