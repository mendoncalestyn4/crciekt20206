"""Two that are level stand in the order they came (deep checks, 25 December): pandas' usual sort shuffles level rows, and shuffles them differently on another processor, so the same
list could stand in another order on the PC than in these tests, and change its order when a match that has nothing to do with it comes in. Every sort in the site's code keeps them as
they were ("stable"), or says what comes next (several columns)."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FILES = sorted([*(ROOT / "ccstats").glob("*.py"), *(ROOT / "server").glob("*.py")])


def shuffles(tree) -> list[str]:
    out = []
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call) or not isinstance(n.func, ast.Attribute):
            continue
        said = {k.arg: k.value for k in n.keywords}
        kind = said.get("kind")
        sure = isinstance(kind, ast.Constant) and kind.value in ("stable", "mergesort")
        if n.func.attr == "sort_values":
            by = n.args[0] if n.args else said.get("by")
            if not sure and not (isinstance(by, (ast.List, ast.Tuple)) and len(by.elts) > 1):        # (several columns: pandas sorts them one after another, each stable)
                out.append(f"line {n.lineno}: {ast.unparse(n)[-90:]}")
        elif n.func.attr == "argsort" and not sure:
            out.append(f"line {n.lineno}: {ast.unparse(n)[-90:]}")
        elif n.func.attr == "sort_index" and not sure and "kind" in said:
            out.append(f"line {n.lineno}: {ast.unparse(n)[-90:]}")
    return out


@pytest.mark.parametrize("f", FILES, ids=lambda f: f"{f.parent.name}/{f.stem}")
def test_no_sort_shuffles_level_rows(f):
    assert not shuffles(ast.parse(f.read_text(encoding="utf-8")))


def test_the_check_itself_sees_them():
    assert len(shuffles(ast.parse("d.sort_values('x')\nd.sort_values('x', kind='quicksort')\nnp.argsort(v)\ns.sort_values()"))) == 4
    assert not shuffles(ast.parse("d.sort_values('x', kind='stable')\nd.sort_values(['x', 'y'])\nnp.argsort(v, kind='stable')"))


def test_level_sides_stand_the_same_way_today_and_at_the_end_of_a_season():
    from ccstats.rankings import in_order
    assert in_order({"Titans": 1500.0, "Lions": 1500.0000000001, "Cobras": 1510.0, "Dolphins": 1490.0}) == ["Cobras", "Lions", "Titans", "Dolphins"]
    assert in_order({"Lions": 1500.0, "Titans": 1500.0000000001}) == ["Lions", "Titans"]
