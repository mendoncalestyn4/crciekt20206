"""Every page in every window (deep checks 37, 42, 45, 52, 53 and 74): what one visit of every page found on 25 December (design/deepcheck/finds.md, 91 to 118), each kind held to from here on."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "web" / "src"
WEEKLY = os.environ.get("WEEKLY") == "1"
# (names two places style on purpose: a family of small labels given their size together, a card and its lit-up state)
SHARED = {"chip", "cm", "cm-tag", "dsub", "ko-date", "lgslot", "lgx", "msg", "mt-note", "mt-x", "star", "wl", "rail", "sub", "bgm"}


def _rules(css: str):
    """(selector, line) of every rule outside a condition (@media, @container)."""
    css = re.sub(r"/\*.*?\*/", lambda m: "\n" * m[0].count("\n"), css, flags=re.S)
    buf, line, at = "", 1, []
    for ch in css:
        line += ch == "\n"
        if ch == "{":
            at.append(buf.strip())
            buf = ""
            if not any(a.startswith("@") for a in at):
                for one in re.split(r",(?![^()]*\))", at[-1]):          # (not the commas inside ":is(.pn, .nm)")
                    yield " ".join(one.split()), line
        elif ch in "};":
            if ch == "}" and at:
                at.pop()
            buf = ""
        else:
            buf += ch


def test_no_two_charts_share_a_style_name():
    """Favourites and nightmares lost its colours (white names on white) when a newer chart styled the same names: one name, one chart."""
    where = defaultdict(list)
    for f in ("styles.css", "picks.css"):
        for sel, line in _rules((SRC / f).read_text(encoding="utf-8")):
            if m := re.fullmatch(r"\.([\w-]+)", sel):
                where[m[1]].append((f, line))
    twice = {k: v for k, v in where.items() if k not in SHARED and (len({f for f, _ in v}) > 1 or max(n for _, n in v) - min(n for _, n in v) > 6)}
    assert not twice, twice


def test_a_sign_is_never_put_together_by_hand():
    """"-11%" and "+0%" in tables: a change against the usual goes through sgn (format.ts), with a real minus and no sign on nought."""
    found = [f"{f.relative_to(SRC)}: {m[0]}" for f in SRC.rglob("*.ts*") for m in re.finditer(r""">=? 0 \? "\+" : ""[^\n]{0,40}""", f.read_text(encoding="utf-8"))]
    assert not found, found


def test_a_win_percentage_is_worked_out_in_one_place():
    """My team's own season left the draws out of "won %" and batting first or chasing counted the washed-out games as not won, while every other page did neither
    (30 December): the browser has one rule (format.ts, wonPct), the server's own (ccstats/stats.py, win_pct). A bar's width is no percentage said."""
    found = [f"{f.relative_to(SRC)}: {m[0]}" for f in SRC.rglob("*.ts*") if f.name != "format.ts"
             for m in re.finditer(r"[^\n]{0,60}\bwon\)? / (?!lost)[^\n]{0,40}", f.read_text(encoding="utf-8")) if "width" not in m[0]]
    assert not found, found


def test_the_browser_counts_a_win_percentage_as_the_server_does():
    """The browser's own rule run beside the server's, for every small record there can be."""
    from ccstats.stats import win_pct
    src = (SRC / "format.ts").read_text(encoding="utf-8")
    js = re.sub(r": number\b", "", re.search(r"export const wonPct = [^\n]+", src)[0].replace("export ", ""))
    said = json.loads(subprocess.run(["node", "-e", js + "\nconst o=[];for(let w=0;w<6;w++)for(let l=0;l<6;l++)for(let d=0;d<4;d++)o.push([w,l,d,wonPct(w,l,d)]);console.log(JSON.stringify(o))"],
                                     capture_output=True, text=True, check=True).stdout)
    assert len(said) == 144
    for w, lo, d, v in said:
        want = win_pct(w, lo, d)
        assert (v is None) if want != want else abs(v - want) < 1e-9, (w, lo, d, v, want)


@pytest.mark.parametrize("args, pages", [(("--made=71-71", "--years=1", "--scale=0.3"), 10), (("--made=85-85", "--few=2"), 10)])
def test_every_page_looked_at_as_a_reader_would(tmp_path, args, pages):
    """The visitor (tools/deepcheck/eye.py) on some pages of two made-up careers, in windows of every shape: nothing cut, over another, broken, crooked, unreadable or badly written. Weekly on all of them."""
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "FIXED_REPO", "FIXED_PRINTS", "STATS_PACK_HOME")}
    got = subprocess.run([sys.executable, str(ROOT / "tools" / "deepcheck" / "eye.py"), str(tmp_path / "out"), f"--work={tmp_path / 'work'}", "--procs=1", "--picks=2", *(() if WEEKLY else (f"--pages={pages}",)), *args],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", env={**env, "PYTHONIOENCODING": "utf-8"}, cwd=ROOT)
    found = [json.loads(x) for f in (tmp_path / "out").glob("eye-*.jsonl") for x in f.read_text(encoding="utf-8").splitlines()]
    found = [f"{r['kind']}: {r['what']} · {r['url']} · {r['window']} · {r['clicked']}" for r in found if r["kind"] != "not sent"]
    assert " looks, " in got.stdout, got.stdout[-800:] + got.stderr[-800:]
    assert not found, "\n".join(found[:12])


def test_every_rule_for_a_named_box_has_its_box():
    """"@container tile" stood on seven charts and no box was called "tile": their rules for narrow windows never worked, and figures hung over the sides of the seven ladders (30 December). And a
    rule for a class nobody draws any more is a rule that never works either."""
    css = {f: re.sub(r"/\*.*?\*/", "", (SRC / f).read_text(encoding="utf-8"), flags=re.S) for f in ("styles.css", "picks.css")}
    every = "\n".join(css.values())
    asked = set(re.findall(r"@container\s+(?!\()([\w-]+)", every))
    assert asked and asked <= set(re.findall(r"container:\s*([\w-]+)\s*/", every)), asked
    drawn = "\n".join(p.read_text(encoding="utf-8") for p in SRC.rglob("*.ts*"))
    made = set(re.findall(r"([\w-]+)\$\{", drawn))                                                      # (put together as it's drawn: `b-${kind}`, `s${i}`)
    ends = set(re.findall(r"\}(_[\w-]*)", drawn))
    dead = sorted({c for one in css.values() for c in re.findall(r"\.(-?[a-zA-Z][\w-]*)", re.sub(r"\{[^{}]*\}", "{}", one)) if not re.search(rf"(?<![\w-]){re.escape(c)}(?![\w-])", drawn)
                   and not any(c.startswith(m) and (len(m) > 1 or re.fullmatch(r"[0-9A-Z]+", c[1:])) for m in made) and not any(c.endswith(e) for e in ends)})
    assert not dead, dead
