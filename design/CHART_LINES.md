# The three lines under every chart (the owner's decision, 14 November)

Every chart on every page (bars, rings, lines, calendars, ladders, strips, dot charts; **charts only**: tables keep
their own notes) has three short lines under it, small and dim like notes, **always shown**:

1. **What it is**: one short sentence on what the chart draws ("Their runs in every innings here, oldest first.").
2. **Who's best**: the leader with their number. On a chart with no player or team at the top, the top thing,
   labelled for it ("Best month", "Most often", "On top", "Best season", "Their nemesis"...). The old "What it shows"
   line becomes this one.
3. **What it's for**: as now.

All three are written by the server, as fields on the chart's own part of the page: `is_`, `best` (and `best_label`
when it isn't "Who's best"), `for_`. The page passes them to `Explain` (`web/src/kit/base.tsx`):
`<Explain is_={x.is_} best={x.best} best_label={x.best_label} for_={x.for_} />`.

Rules (owner's answers and the decisions told to him):
- "Who's best" names **the top of all**; on a chart of your team against everyone, **the top of all, then where your
  team is** ("Australia, 1,412 · India 3rd, 1,288"). `server/styleguide.py` `best_line` does this.
- Lower-is-better charts (economy, bowling average) name the lowest.
- Ties name up to three, then "and N others".
- The chart's own minimum to qualify applies.
- A one-player chart names that player's top thing (their best season, their most common way out...), labelled.
- Names open the player menu (the page's `<T>` does this for every known name in a sentence).
- One short sentence a line, plain words, no code words.
- A saved picture includes the lines (they are inside the tile).
- An empty chart shows its "not enough yet" message instead of the lines; a chart that is drawn has all three.
- No fielding anywhere; competitions in the agreed order; formats never mixed in an average.
- Every number in "Who's best" is checked in a test against the data counted another way.

Where the lines live (how it was built, 17 November):
- The Player page and most page parts keep the three lines beside their other fields (`is_`, `best`, `best_label`,
  `for_`); the page passes them with `three(x)` (`web/src/kit/base.tsx`).
- The shared pieces in `server/styleguide.py` (form, the season calendar, home and away, our score v theirs,
  match-winners, the series score) keep theirs under their own `lines` key (`record_lines` and `runs_lines` for the
  season ring and the runs of results), because `best` already means something else there; the page passes
  `{...x.lines}`.
- The 15 picked charts (22 December): the form battery's lines are `form_lines` on My team's answer (`server/myteam.py`);
  the end-of-series graphic's are under the series' `tv` key (`series_of` in `server/styleguide.py`); the match page's
  partnerships, race and how-they-got-out ones are `two_sides` (`server/matchpage.py`); the rank race's sit on `race`,
  the podium's on `bars` (`server/leaderspage.py`), and the two new Insights tabs' on the tab's own answer.
- Round 9's pieces (23 December) are made in `server/round9.py`, their lines beside their other fields, passed with `three(x)`: since the last World Cup,
  the X-ray, the map, the great race, the best stretches (one set for batting, one for bowling), what usually happens after a slump, the chase with the
  overs left, the pairs to expect, the bowling plan, Knocking on the door, when the side is in trouble (`trouble_lines`), what carries over from
  domestic cricket (`carry_lines`) and how new players start (`starts`). The XI lab's are in `server/xilab.py`. The handbook is sentences, each with
  how sure it is, so it has no lines of its own.
- The owner's 70 picked charts (24 December; what and where: `design/chart-ideas/README.md`) have a file of words each beside their page, and their lines beside their
  other fields: a side's in `server/teamlook.py`, two sides' in `server/versuslook.py`, a player's in `server/playerlook.py`, two players' in `server/comparelook.py`, Leaders'
  and Records' in `server/leaderlook.py`, Insights', Analytics' and Stories' in `server/insightlook.py`, the two up-close tabs' in `server/upclose.py`, the poster's in
  `server/seasonlook.py`. Many have a sentence of their own over the lines (`tell`): what the picture says this time, in words.
- No line is ever blank: with nothing to name yet the second one says that ("nobody has got them out yet"). `tests/test_small_careers.py` reads every chart of a career of one
  match, and `tests/test_frozen.py` every kept answer, for a blank one.
- With several competitions ticked, the lines say so ("in Tests, ODIs and T20Is together") and "Who's best" is by each competition's own usual.
- A sentence that counts goes through `counted` (server) or `plural` (pages): "1 match", "2 matches"; a format in front
  of another word through `as_word`: "T20I games".
- Tests: `tests/test_chart_lines_players.py`, `tests/test_chart_lines_pages.py`, `tests/test_picked_charts.py`, and
  `tests/test_small_careers.py` for the wording on a career's first matches.
