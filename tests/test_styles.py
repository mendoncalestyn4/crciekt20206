"""The style sheet itself (web/src/styles.css): a new piece's style never lands on another piece that uses the same short
name. Found on 23 December: the TV graphic's ".tv" (a grid) also took every table of class "tv", whose columns then slid
out from under their headings on most pages."""
import re
from pathlib import Path

SRC = Path(__file__).parent.parent / "web" / "src"
TABLE_TAGS = {"table", "thead", "tbody", "tr", "td", "th"}


def _rules():
    """(selector, declarations) of every rule, inside @media and @container too."""
    css = re.sub(r"/\*.*?\*/", "", (SRC / "styles.css").read_text(encoding="utf-8"), flags=re.S)
    return [(sel.strip().split("{")[-1].strip(), body) for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def _worn_by():
    """{class name: the tags that wear it} over every page and piece."""
    out: dict[str, set[str]] = {}
    for f in SRC.rglob("*.tsx"):
        text = f.read_text(encoding="utf-8")
        for tag, said in re.findall(r"<([a-z][\w]*)\b[^<>]*?className=(?:\"([^\"]*)\")", text):
            for name in said.split():
                out.setdefault(name, set()).add(tag)
        for tag, said in re.findall(r"<([a-z][\w]*)\b[^<>]*?className=\{`([^`]*)`", text):
            for name in re.sub(r"\$\{[^}]*\}", " ", said).split():
                out.setdefault(name, set()).add(tag)
    return out


def test_no_layout_style_is_worn_by_a_table_and_by_something_else():
    worn, wrong = _worn_by(), []
    assert "table" in worn["tv"] and len(worn) > 300
    for sel, body in _rules():
        for one in sel.split(","):
            name = re.fullmatch(r"\.([\w-]+)", one.strip())
            if name and re.search(r"(?<![\w-])display\s*:\s*(grid|flex|block|inline-\w+)", body):
                tags = worn.get(name[1], set())
                if tags & TABLE_TAGS and tags - TABLE_TAGS:
                    wrong.append((name[1], sorted(tags)))
    assert not wrong, wrong
