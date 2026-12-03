"""A full disk while adding a career (the nearly-full-disk check, 3 December): the site keeps running, says plainly
that the disk is full and what to do, leaves nothing half made, and adds the career once there's room."""
import errno
import json
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from serverkit import FIXTURES, Live  # noqa: E402

from ccstats import local as L  # noqa: E402
from server.app import create_app  # noqa: E402


def post(live, body):
    req = urllib.request.Request(live.url("/api/settings"), data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_a_full_disk_is_said_plainly_and_nothing_is_half_made(tmp_path, monkeypatch):
    cards = tmp_path / "cards"
    cards.mkdir()
    for f in FIXTURES[:8]:
        shutil.copy(f, cards / f.name)
    live = Live(create_app(L.CareerStore(tmp_path / "home"), web=tmp_path, watch_every=0))
    try:
        real = L.write_atomic

        def full(path, data):
            raise OSError(errno.ENOSPC, "No space left on device")
        monkeypatch.setattr(L, "write_atomic", full)
        code, out = post(live, {"action": "add_folder", "name": "Mine", "folder": str(cards)})
        assert code == 507 and "no room left on the disk" in out["error"] and "Free some space" in out["error"]
        assert live.json("/api/health")["ok"]
        assert live.json("/api/careers")["careers"] == []          # nothing half made
        monkeypatch.setattr(L, "write_atomic", real)
        code, out = post(live, {"action": "add_folder", "name": "Mine", "folder": str(cards)})
        assert code == 200
        assert live.json("/api/career")["matches"] == 8
    finally:
        live.stop()
