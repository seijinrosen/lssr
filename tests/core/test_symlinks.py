import os
from pathlib import Path

import pytest
from rich.console import Console

from lssr import core


def make_link(link: Path, target: str, *, directory: bool = False):
    try:
        link.symlink_to(target, target_is_directory=directory)
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            pytest.skip("Creating symlinks requires a Windows privilege")
        raise


@pytest.fixture(autouse=True)
def mock_console(monkeypatch):
    monkeypatch.setattr(core, "console", Console(color_system=None, width=120))


@pytest.mark.parametrize("args", [[], ["-S"], ["-t"], ["-r"]])
def test_list_symlinks(tmp_path, capsys, args):
    (tmp_path / "file").write_text("content")
    (tmp_path / "dir").mkdir()
    make_link(tmp_path / "latest", "file")
    make_link(tmp_path / "alias", "dir", directory=True)
    make_link(tmp_path / "broken", "[red]missing")
    make_link(tmp_path / "loop", "loop")

    core.main([str(tmp_path), *args])

    out = capsys.readouterr().out
    assert "6 items (1 dirs, 1 files, 4 symlinks)" in out
    assert "latest -> file" in out
    assert "alias -> dir" in out
    assert "broken -> [red]missing" in out
    assert "loop -> loop" in out


def test_dangling_symlink_argument(tmp_path, capsys):
    link = tmp_path / "shortcut"
    make_link(link, "missing")

    core.main([str(link)])

    assert "shortcut -> missing" in capsys.readouterr().out


def test_directory_symlink_argument(tmp_path, capsys):
    (tmp_path / "dir").mkdir()
    (tmp_path / "dir" / "child").touch()
    link = tmp_path / "shortcut"
    make_link(link, "dir", directory=True)

    core.main([str(link)])

    out = capsys.readouterr().out
    assert "shortcut -> dir" in out
    assert "child" not in out


def test_size_uses_link_metadata(tmp_path, capsys):
    target = tmp_path / "large"
    target.write_bytes(b"x" * 4096)
    link = tmp_path / "shortcut"
    make_link(link, "large")
    middle = tmp_path / "middle"
    middle.write_bytes(b"x" * (link.lstat().st_size + 1))

    assert core.get_sorted_items(tmp_path, sort_mode=core.SortMode.SIZE) == [
        target,
        middle,
        link,
    ]
    core.main([str(link)])
    row = next(line for line in capsys.readouterr().out.splitlines() if " -> " in line)
    assert row.rstrip().endswith(f"{link.lstat().st_size:,}")


def test_mtime_uses_link_metadata(tmp_path):
    target = tmp_path / "a"
    target.touch()
    os.utime(target, (1000000000, 1000000000))
    link = tmp_path / "z"
    make_link(link, "a")

    assert core.get_sorted_items(tmp_path, sort_mode=core.SortMode.MTIME) == [
        link,
        target,
    ]
