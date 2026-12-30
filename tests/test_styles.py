"""The style sheets themselves (web/src/styles.css, and picks.css for the owner's picked charts): a new piece's style never lands on another piece that uses the same short
name. Found on 23 December: the TV graphic's ".tv" (a grid) also took every table of class "tv", whose columns then slid
out from under their headings on most pages."""
import re
from pathlib import Path

SRC = Path(__file__).parent.parent / "web" / "src"
TABLE_TAGS = {"table", "thead", "tbody", "tr", "td", "th"}


def _each(sel: str) -> list[str]:
    """The selectors of a rule, cut at its commas but not at those inside brackets (".bgm :is(img, .lgx)" is one)."""
    return re.split(r",(?![^()]*\))", sel)


def _rules(files=("styles.css", "picks.css")):
    """(selector, declarations) of every rule, inside @media and @container too."""
    css = re.sub(r"/\*.*?\*/", "", "\n".join((SRC / f).read_text(encoding="utf-8") for f in files), flags=re.S)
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
        for one in _each(sel):
            name = re.fullmatch(r"\.([\w-]+)", one.strip())
            if name and re.search(r"(?<![\w-])display\s*:\s*(grid|flex|block|inline-\w+)", body):
                tags = worn.get(name[1], set())
                if tags & TABLE_TAGS and tags - TABLE_TAGS:
                    wrong.append((name[1], sorted(tags)))
    assert not wrong, wrong


def test_the_two_style_sheets_never_style_the_same_name():
    """24 December: 70 new charts with a sheet of their own. A short name styled on its own in one of them is never styled on its own in the other: the later one
    would quietly move the older piece."""
    alone = [{m[1] for sel, _ in _rules((f,)) for one in _each(sel) if (m := re.fullmatch(r"\.([\w-]+)", one.strip()))} for f in ("styles.css", "picks.css")]
    assert min(len(x) for x in alone) > 300 and not alone[0] & alone[1], alone[0] & alone[1]


def _top_level(picks: bool = True):
    """[(selector, {property: value})] of every rule outside @media and @container, up to the block at the foot that only sets the smallest sizes."""
    css = re.sub(r"/\*.*?\*/", "", (SRC / "styles.css").read_text(encoding="utf-8"), flags=re.S)
    css = css[:css.index(":root { --fmin")] + (re.sub(r"/\*.*?\*/", "", (SRC / "picks.css").read_text(encoding="utf-8"), flags=re.S) if picks else "")
    out, depth, start = [], 0, 0
    for i, c in enumerate(css):
        if c == "{":
            depth += 1
            if depth == 1:
                sel, body = css[start:i].strip(), i + 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                if not sel.startswith("@"):
                    props = dict((a.strip(), b.strip()) for a, _, b in (x.partition(":") for x in css[body:i].split(";")) if a.strip())
                    out += [(one.strip(), props) for one in _each(sel)]
                start = i + 1
    return out


def test_no_name_is_given_to_two_different_things():
    """Found in the pictures of 23 December: the chart "How they get out" (22 December) and Squad depth's last three marks both wore "dm", so the marks
    stood in a tall capsule and the box was twice as long; the initials beside a top scorer and a player's rating both wore "av", so the round
    initials turned square. No name's style is written twice with different things in it, and none is laid out one way on its own and
    another way inside something else."""
    rules, seen, twice = _top_level(), {}, []
    for sel, props in rules:
        if re.fullmatch(r"\.[\w-]+", sel):
            was = seen.setdefault(sel, {})
            clash = {k: (was[k], v) for k, v in props.items() if k in was and was[k] != v}
            if clash:
                twice.append((sel, clash))
            was.update(props)
    assert len(seen) > 250 and not twice, twice
    kind = lambda v: "flex" if "flex" in v else "grid" if "grid" in v else v   # noqa: E731
    inside = []
    for sel, props in rules:
        name = re.fullmatch(r"\.[\w-]+ (\.[\w-]+)", sel)
        alone = seen.get(name[1], {}) if name else {}
        if "display" in props and "display" in alone and props["display"] != "none" and len(alone) > 3 \
                and (kind(props["display"]) != kind(alone["display"]) or ("flex-direction" in alone and "flex-direction" not in props)):
            inside.append((sel, props["display"], alone["display"]))
    assert not inside, inside


def test_a_state_never_borrows_the_name_of_a_layout():
    """Found on 23 December: "a name in a column takes the room of the widest" and a match's chance ("51% · even") were both "even", so the words of
    an even match broke onto two lines. A name written after another one (".lv.even": a state of it) is never one that has a layout of its own. In the picked charts' sheet too since 30 December: the scoreboard's "On top" (".wk-m.m3") sat 12px lower than the three beside it, for ".m3" was
    another chart's three columns."""
    meant = {(".meets", ".two")}                                       # (meetings in two columns)
    rules = _top_level()
    layouts = {sel for sel, props in rules if re.fullmatch(r"\.[\w-]+", sel) and re.search("grid|flex", props.get("display", ""))}
    assert len(layouts) > 100
    wrong = {pair for sel, _ in rules for pair in re.findall(r"(\.[\w-]+)(?=(\.[\w-]+))", sel) if pair[1] in layouts and pair not in meant}
    assert not wrong, wrong


def test_every_name_that_opens_the_menu_can_be_reached_with_the_keyboard():
    """25 December (check 51): the names on a match's two boards and inside its charts opened the player menu with the mouse only. What makes a name one is written in one place,
    opens.ts, with Tab and Enter in it."""
    assert "tabIndex: 0" in (SRC / "opens.ts").read_text(encoding="utf-8")
    alone = [str(f.relative_to(SRC)) for f in SRC.rglob("*.tsx") if re.search(r"<\w+[^<>]*\bdata-player=", f.read_text(encoding="utf-8"))]
    assert not alone, f"these write data-player themselves (use opens(name)): {alone}"


def test_no_badge_on_a_disc_is_too_small_to_tell():
    """A side's badge is three quarters of the disc it sits on (kit/teamlook.tsx, Disc): under 38px it's under the 28px every logo has at least (seen on six new charts, 30 December)."""
    small = []
    for f in sorted(SRC.rglob("*.tsx")):
        for tag in re.findall(r"<Disc\b[^>]*?px=\{([^}]*)\}", f.read_text(encoding="utf-8")):
            small += [(f.name, tag) for n in re.findall(r"(?<![\w.])\d{2,3}(?![\w.])", tag) if int(n) < 38]
    assert not small, small
