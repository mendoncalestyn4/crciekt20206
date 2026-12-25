"""Deep check 23 (25 December): names that look like file paths, code or a device never run, open or write anything outside the site's own folder, whatever they come in with: a career's
name, an uploaded file, a file inside a .zip or a career file, a logo asked for, a player or a side printed on a card."""

from __future__ import annotations

import base64
import io
import json
import zipfile
from pathlib import Path

import pytest
from serverkit import FIXTURES, Live, make_pc

EVIL = ["../../evil", "..\\..\\evil", "/etc/evil", "C:\\evil", "a/../../b", "..", ".", "con", "NUL", "aux.txt", "x" * 300, "<img src=x onerror=alert(1)>", "कप्तान 🏏", "a:b*c?", " spaced. ", "\x00zero"]


def everything(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*")}


@pytest.fixture()
def pc(tmp_path):
    from server.app import create_app
    inner = tmp_path / "pc" / "user"
    inner.mkdir(parents=True)
    (tmp_path / "secret.png").write_bytes(b"\x89PNG secret")
    (inner / "secret.txt").write_text("secret", encoding="utf-8")
    store, folder, _ = make_pc(inner, n=3)
    live = Live(create_app(store, watch_every=0))
    yield tmp_path, inner, store, live
    live.stop()


def outside(root: Path, home: Path) -> set[str]:
    return {x for x in everything(root) if not (root / x).is_relative_to(home)}


def post(live, path, body):
    st, _, got = live.request(path, json.dumps(body).encode(), "application/json")
    return st, json.loads(got or b"{}")


def upload(live, files, mode="new", name="X"):
    return post(live, "/api/upload", dict(files=[dict(name=n, data=base64.b64encode(d).decode()) for n, d in files], finish=mode, name=name))


def test_no_address_reads_a_file_outside(pc):
    root, inner, store, live = pc
    for kind in ("team", "comp", "../secret"):
        for name in EVIL + ["../../secret", "..%2F..%2Fsecret", "%2e%2e/%2e%2e/secret", "....//....//secret", str(root / "secret")]:
            st, _, got = live.get(f"/api/logo/{kind}/{name}.png?size=48")
            assert b"secret" not in got and st in (200, 304, 400, 404), (kind, name, st)
    for p in ("/../../secret.txt", "/assets/../../../secret.txt", "/assets/%2e%2e/%2e%2e/secret.txt", "/assets/..%5c..%5csecret.txt", "//etc/passwd", "/api/careers/..%2F..%2Fsecret/file", "/api/careers/../file"):
        st, _, got = live.get(p)
        assert not got.startswith(b"secret") and b"root:" not in got, p


def test_a_career_by_any_name_stays_in_its_folder(pc):
    root, inner, store, live = pc
    before = outside(root, store.root)
    card = (FIXTURES[0].name, FIXTURES[0].read_bytes())
    made = 0
    for name in EVIL:
        st, got = upload(live, [card], name=name)
        assert st in (200, 400, 409, 422) and "Traceback" not in json.dumps(got), (name, st, got)
        made += st == 200
        assert outside(root, store.root) == before, name
    assert made >= 10
    names = store.names()
    assert len(names) == len(set(names)) and len({str(store._dir(n)).lower() for n in names}) == len(names), "two careers share a folder"
    for n in names:                       # (each opens, and is saved, backed up, renamed and removed like any other)
        assert store._dir(n).parent == store.root / "careers"
        c, s = store.load(n)
        store.save(c, s)
        assert store.backup(n).is_relative_to(store.root)
    for n in names[1:]:
        store.rename(n, f"{n[:40]} again")
        store.delete(f"{n[:40]} again")
    assert outside(root, store.root) == before


def test_two_names_that_make_one_folder_are_two_careers(pc):
    root, inner, store, live = pc
    a, b = (FIXTURES[0].name, FIXTURES[0].read_bytes()), (FIXTURES[1].name, FIXTURES[1].read_bytes())
    assert upload(live, [a], name="My/career two")[0] == 200
    st, got = upload(live, [a, b], name="My_career two")
    first = store.load("My/career two")[0]
    assert len(first.matches) == 1, (st, got)                  # (the one that was there is never written over)
    assert st == 200 and len(store.load("My_career two")[0].matches) == 2 and store.names().count("My_career two") == 1
    assert upload(live, [a, b, (FIXTURES[2].name, FIXTURES[2].read_bytes())], name="my_career Two")[0] == 200          # (Windows reads both as one folder's name)
    want = {"My/career two": 1, "My_career two": 2, "my_career Two": 3}
    assert {n: len(store.load(n)[0].matches) for n in want} == want
    store.backup("My_career two")
    store.remove("My/career two")                               # the first one gone: the others are still there, each with its own backups
    assert {n: len(store.load(n)[0].matches) for n in ("My_career two", "my_career Two")} == {"My_career two": 2, "my_career Two": 3}
    n = len(store.backups("My_career two"))
    store.rename("My_career two", "My/career two")
    assert len(store.load("My/career two")[0].matches) == 2 and len(store.load("my_career Two")[0].matches) == 3 and len(store.backups("My/career two")) >= n >= 1


def test_files_by_any_name_are_only_read(pc):
    root, inner, store, live = pc
    before = outside(root, store.root)
    card = FIXTURES[1].read_bytes()
    st, got = upload(live, [(f"{n}.txt", card.replace(b"\r\n", b"\r\n") + b"\n" * k) for k, n in enumerate(EVIL)], name="Names")
    assert st == 200, got
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as f:
        for n in ("../../evil.txt", "/abs.txt", "C:\\evil.txt", "a/b/../../../evil.txt"):
            f.writestr(n, card)
    st, got = upload(live, [("cards.zip", z.getvalue())], name="Zip")
    assert st in (200, 400)
    # a career file whose own list says its cards came from elsewhere
    pack = store.load("Names")[0].to_pack()
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(pack)) as old, zipfile.ZipFile(out, "w") as new:
        for n in old.namelist():
            d = old.read(n)
            if n.endswith("sources.json"):
                d = json.dumps({k: "../../../evil.txt" for k in json.loads(d)}).encode()
            new.writestr(n, d)
    st, got = upload(live, [("career.stats-pack.zip", out.getvalue())], name="Pack")
    assert st in (200, 400)
    assert outside(root, store.root) == before and not list(root.rglob("evil*")) and not list(root.rglob("abs*"))


def test_nobody_else_can_ask(pc):
    root, inner, store, live = pc
    assert live.request("/api/career", host="evil.example")[0] == 400                    # (a page elsewhere on the web that points its own name at this computer)
    st, _, _ = live.request("/api/settings", b"action=reset", "application/x-www-form-urlencoded")      # (a form on another page can only send these)
    assert st in (400, 415)
    assert store.names() == ["My career"]
