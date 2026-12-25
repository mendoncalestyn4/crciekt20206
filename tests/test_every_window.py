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
                for one in at[-1].split(","):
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
