"""What a page says, as a person reads it: the spaces and joiners that hold a date, a season or a score on one line (web/src/whole/jsx-runtime.ts, tried by tests/test_words_held.py) are a plain
space and nothing. `patch()`: every text this program takes from a page from now on is read like that (31 December: "2027–28 season" held together was "many with one" to the reader's rules)."""
import functools

NAMES = {"Page": ("inner_text", "text_content", "evaluate", "eval_on_selector_all"), "Frame": ("evaluate",), "ElementHandle": ("inner_text", "text_content"),
         "Locator": ("inner_text", "text_content", "all_inner_texts", "all_text_contents", "evaluate", "evaluate_all")}
_on: list = []


def as_read(x):
    if isinstance(x, str):
        return x.replace("\u00a0", " ").replace("\u2060", "")
    if isinstance(x, list):
        return [as_read(y) for y in x]
    return {k: as_read(v) for k, v in x.items()} if isinstance(x, dict) else x


def patch():
    """Once for the whole program; what undoes it is returned."""
    if _on:
        return lambda: None
    try:
        from playwright import sync_api
    except ImportError:
        return lambda: None
    for kind, names in NAMES.items():
        for name in names:
            cls = getattr(sync_api, kind)
            real = getattr(cls, name)
            _on.append((cls, name, real))
            setattr(cls, name, functools.wraps(real)(lambda self, *a, _real=real, **k: as_read(_real(self, *a, **k))))

    def undo():
        while _on:
            cls, name, real = _on.pop()
            setattr(cls, name, real)
    return undo
