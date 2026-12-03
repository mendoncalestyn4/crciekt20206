"""Where careers are kept (the Windows set-ups check, 3 December): the user's own Documents folder, wherever Windows
keeps it (inside OneDrive, or moved), and careers already kept in the user folder's Documents never left behind."""
from pathlib import Path

from ccstats import local as L


def setup(monkeypatch, tmp_path, real_docs: Path):
    monkeypatch.delenv("STATS_PACK_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(L, "documents_dir", lambda: real_docs)


def test_careers_go_in_the_real_documents_folder(monkeypatch, tmp_path):
    onedrive = tmp_path / "OneDrive" / "Documents"
    setup(monkeypatch, tmp_path, onedrive)
    assert L.home_dir() == onedrive / "Cricket Captain Stats Pack"
    assert L.CareerStore().root == onedrive / "Cricket Captain Stats Pack"


def test_careers_already_in_the_user_folders_documents_stay_there(monkeypatch, tmp_path):
    onedrive = tmp_path / "OneDrive" / "Documents"
    setup(monkeypatch, tmp_path, onedrive)
    old = tmp_path / "Documents" / "Cricket Captain Stats Pack"
    (old / "careers").mkdir(parents=True)
    assert L.home_dir() == old                      # an earlier version's careers: never left behind
    (onedrive / "Cricket Captain Stats Pack").mkdir(parents=True)
    assert L.home_dir() == onedrive / "Cricket Captain Stats Pack"   # both there: the real Documents folder's


def test_documents_where_it_usually_is_and_the_override(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, tmp_path / "Documents")
    assert L.home_dir() == tmp_path / "Documents" / "Cricket Captain Stats Pack"
    monkeypatch.setenv("STATS_PACK_HOME", str(tmp_path / "elsewhere"))
    assert L.home_dir() == tmp_path / "elsewhere"


def test_off_windows_documents_is_the_user_folders(monkeypatch, tmp_path):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    if L.os.name != "nt":
        assert L.documents_dir() == tmp_path / "Documents"
