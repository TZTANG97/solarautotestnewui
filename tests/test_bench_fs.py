# -*- coding: utf-8 -*-
from pathlib import Path

from agent.bench_fs import handle_fs_action, list_dirs, make_dir


def test_list_and_mkdir(tmp_path: Path):
    child = tmp_path / "alpha"
    child.mkdir()
    listed = list_dirs(str(tmp_path))
    names = [item["name"] for item in listed["dirs"]]
    assert "alpha" in names
    created = make_dir(str(tmp_path), "vEff_run")
    assert Path(created["path"]).name == "vEff_run"
    assert Path(created["path"]).is_dir()


def test_mkdir_rejects_bad_name(tmp_path: Path):
    try:
        make_dir(str(tmp_path), "..\\escape")
        assert False, "should reject"
    except ValueError as exc:
        assert "文件夹名" in str(exc)


def test_handle_fs_action_reports_missing_dir(tmp_path: Path):
    missing = tmp_path / "no-such"
    got = handle_fs_action({"type": "list_bench_dirs", "path": str(missing), "requestId": "r1"})
    assert got["ok"] is False
    assert got["requestId"] == "r1"
    assert "不存在" in got["message"]
