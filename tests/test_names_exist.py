"""Every name the code uses exists (25 December: taking a piece out of one file took an import with it that another function of the file still needed; the page that uses it, "Win when they
fire", would have stopped with a NameError, and only the frozen answers saw it). Python says so only when the line is reached: this reads every function of the program."""

from __future__ import annotations

import builtins
import dis
import importlib
import pkgutil
import types

import pytest

import ccstats
import server

MODULES = [f"{p.__name__}.{m.name}" for p in (ccstats, server) for m in pkgutil.iter_modules(p.__path__)]
# names a module's own block gives while it runs
ALWAYS = {"__file__", "__name__", "__doc__", "__spec__", "__loader__", "__package__", "__path__", "__annotations__", "__builtins__"}


def _missing(code: types.CodeType, have: set[str]) -> set[tuple[str, str, int]]:
    """(the name, the function, its line) for every name this code looks for in its file and that isn't there."""
    out, line = set(), code.co_firstlineno
    for i in dis.get_instructions(code):
        line = i.starts_line if isinstance(i.starts_line, int) and not isinstance(i.starts_line, bool) else line
        if i.opname in ("LOAD_GLOBAL", "LOAD_NAME") and i.argval not in have:
            out.add((i.argval, code.co_name, line))
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            # (a class's own block may use what it has just made itself)
            own = {i.argval for i in dis.get_instructions(c) if i.opname == "STORE_NAME"}
            out |= _missing(c, have | own)
    return out


@pytest.mark.parametrize("name", MODULES)
def test_every_name_a_function_uses_is_there(name):
    if name.rsplit(".", 1)[1].startswith("__main__"):
        return
    m = importlib.import_module(name)
    if not getattr(m, "__file__", "").endswith(".py"):
        return
    with open(m.__file__, encoding="utf-8") as f:
        code = compile(f.read(), m.__file__, "exec")
    have = set(vars(m)) | set(dir(builtins)) | ALWAYS
    inside = {x for c in code.co_consts if isinstance(c, types.CodeType) for x in _missing(c, have | {i.argval for i in dis.get_instructions(c) if i.opname == "STORE_NAME"})}
    assert not inside, inside


def test_it_sees_a_missing_name():
    code = compile("import os\ndef f(x):\n    return [bars(y) for y in x] + [os.sep]\n", "x.py", "exec")
    assert {n for c in code.co_consts if isinstance(c, types.CodeType) for n, *_ in _missing(c, {"os"} | set(dir(builtins)))} == {"bars"}
