"""The search box (Ctrl K), 25 December (check 71): what it finds, from the site's own code (web/src/kit/smart.ts) run by Node, and once in the browser (tests/test_web.py)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")


def _node_reads_typescript() -> bool:
    if not NODE:
        return False
    v = re.match(r"v(\d+)\.(\d+)", subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout)
    return bool(v) and (int(v[1]), int(v[2])) >= (22, 6)


needs_node = pytest.mark.skipif(not _node_reads_typescript(), reason="needs Node 22.6 or later, which reads TypeScript itself")


def _items(players, teams=(), sections=(), matches=()):
    return [dict(kind="player", value=p, label=p, sub="player") for p in sorted(players)] + [dict(kind="team", value=t, label=t, sub="team") for t in teams] + \
        [dict(kind="section", value=s, label=s, sub="competition") for s in sections] + [dict(kind="match", value=m, label=m, sub="ODIs") for m in matches]


def _found(tmp_path, items, asks: list[str], most: int = 40) -> dict:
    (tmp_path / "items.json").write_text(json.dumps(items), encoding="utf-8")
    (tmp_path / "ask.mjs").write_text(f"""
import {{ readFileSync }} from "node:fs";
import {{ direct, index, saidAs, search }} from {json.dumps((ROOT / "web" / "src" / "kit" / "smart.ts").as_uri())};
const items = JSON.parse(readFileSync({json.dumps(str(tmp_path / "items.json"))}, "utf8"));
const said = saidAs(items, (i) => i.label, (i) => i.sub), names = index(items, (i) => i.label, (i) => i.sub);
const out = {{}};
for (const q of {json.dumps(asks)}) {{ const d = direct(said, q, {most}); out[q] = [d.hits.map((i) => i.label), d.more, search(names, q, 12).hits.map((h) => h.item.label)]; }}
console.log(JSON.stringify(out));
""", encoding="utf-8")
    r = subprocess.run([NODE, "--experimental-strip-types", "--no-warnings", str(tmp_path / "ask.mjs")], capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@needs_node
def test_who_is_named_comes_before_who_only_has_the_letters(tmp_path):
    """"ali" listed forty players from A Khalid to J Palin before M Ali, by the alphabet, and stopped: Ali was never there. "kent" began with S Kentridge, not the county."""
    letters = [f"{chr(65 + k % 26)} {x}" for k in range(60) for x in (f"Khalid{k}",)]
    got = _found(tmp_path, _items([*letters, "M Ali", "Z Ali", "S Kentridge", "A Alikhil"], ["Kent", "Essex"], ["Tests"], ["12 Mar 2026 · Kent v Essex"]), ["ali", "kent", "Kent", "kent essex", "z ali", "test", ""])
    assert got["ali"][0][:3] == ["M Ali", "Z Ali", "A Alikhil"] and got["ali"][1] == 63 - 40
    assert got["kent"][0] == got["Kent"][0] == ["Kent", "12 Mar 2026 · Kent v Essex", "S Kentridge"]
    assert got["kent essex"][0] == ["12 Mar 2026 · Kent v Essex"] and got["z ali"][0][0] == "Z Ali" and got["test"][0] == ["Tests"] and len(got[""][0]) == 40


@needs_node
def test_a_name_is_found_without_its_apostrophe_and_with_a_slip(tmp_path):
    got = _found(tmp_path, _items(["R D'Souza", "A Alexis", "B Fielding", "C Jayasuriya", "D Smith"]), ["dsouza", "r dsouza", "d’souza", "A Aleis", "B Fieding", "Jaysauriya"])
    assert got["dsouza"][0] == got["r dsouza"][0] == got["d’souza"][0] == ["R D'Souza"]
    assert got["A Aleis"][2][:1] == ["A Alexis"] and got["B Fieding"][2][:1] == ["B Fielding"] and got["Jaysauriya"][2][:1] == ["C Jayasuriya"]


@needs_node
def test_every_player_team_and_competition_of_a_career_is_found(tmp_path):
    """The whole of check 71's search on a career's worth of names (tools/deepcheck/found.mjs): by the whole name, the surname, an initial and the start of it, and with slips."""
    from ccstats import search as SR
    from fakecareer import Book
    b = Book()
    names = ["A Khan", "B Khan", "J D'Souza", "Q de Kock", "R van der Merwe", "S Ali", "K Khalid", "P Jayasuriya", "T O'Brien", "L Alexis", "M Fielding"]
    b.match("m", "2026-01-01", "Kent", "Essex", section="T20 Blast", fmt="T20", level="Domestic", country="England", winner="Kent")
    b.inns("m", 1, "Kent", "Essex", [(p, 10, 10, True) for p in names]).inns("m", 2, "Essex", "Kent", [("Z Ali", 10, 10, True)])
    f = tmp_path / "all.json"
    f.write_text(json.dumps(dict(items=SR.items(b.career()))), encoding="utf-8")
    r = subprocess.run([NODE, "--experimental-strip-types", "--no-warnings", str(ROOT / "tools" / "deepcheck" / "found.mjs"), str(f)], capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-800:]
