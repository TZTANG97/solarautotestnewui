# -*- coding: utf-8 -*-
import json
import zipfile

from utils.ops_log_bundle import build_zip, normalize_log_text, redact_text, upload_ops_zip


def test_normalize_log_text_drops_blank_lines_from_crlf():
    assert normalize_log_text("a\r\nb\r\n") == "a\nb\n"


def test_redact_drops_token_line():
    text = redact_text("ok\nagent_token=abc\nnext")
    assert "abc" not in text
    assert "已省略敏感字段" in text
    assert "next" in text


def test_build_zip_for_range_keeps_that_day_only(tmp_path):
    from utils.ops_log_bundle import build_zip_for_range

    logs = tmp_path / "data_logs"
    logs.mkdir()
    (logs / "auto_test_2026-12-10.log").write_text("keep-day\n", encoding="utf-8")
    (logs / "auto_test_2026-12-01.log").write_text("other-day\n", encoding="utf-8")
    (tmp_path / ".solar_agent.log").write_text(
        "2026-12-09 23:00:00 old\n2026-12-10 08:00:00 fresh\n",
        encoding="utf-8",
    )
    (logs / "error_journal.jsonl").write_text(
        '{"at":"2026-12-10T08:00:00","message":"today"}\n'
        '{"at":"2026-12-01T08:00:00","message":"old"}\n',
        encoding="utf-8",
    )
    dest = tmp_path / "out.zip"
    build_zip_for_range(dest, tmp_path, "2026-12-10", "2026-12-10")
    with zipfile.ZipFile(dest) as zf:
        names = set(zf.namelist())
        agent = zf.read(".solar_agent.log").decode("utf-8")
        journal = zf.read("data_logs/error_journal.jsonl").decode("utf-8")
        daily = zf.read("data_logs/auto_test_2026-12-10.log").decode("utf-8")
    assert "data_logs/auto_test_2026-12-01.log" not in names
    assert "keep-day" in daily
    assert "fresh" in agent
    assert "old" not in agent
    assert "today" in journal
    assert "2026-12-01" not in journal


def test_build_zip_for_empty_range_still_packs_note(tmp_path):
    from utils.ops_log_bundle import build_zip_for_range

    dest = tmp_path / "empty.zip"
    build_zip_for_range(dest, tmp_path, "2026-12-10", "2026-12-11")
    with zipfile.ZipFile(dest) as zf:
        text = zf.read("README.txt").decode("utf-8")
    assert "2026-12-10" in text
    assert "没有日志" in text


def test_build_zip_packs_update_log_without_config(tmp_path):
    (tmp_path / "update.log").write_text("password=secret\nhello\n", encoding="utf-8")
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "solar_agent.json").write_text("{}", encoding="utf-8")
    dest = tmp_path / "out" / "logs.zip"
    build_zip(dest, tmp_path)
    with zipfile.ZipFile(dest) as zf:
        names = zf.namelist()
        body = zf.read("update.log").decode("utf-8")
    assert names == ["update.log"]
    assert "secret" not in body
    assert "hello" in body


def test_upload_ops_zip_reads_url(monkeypatch, tmp_path):
    zip_path = tmp_path / "SolarAutoTest-logs.zip"
    zip_path.write_bytes(b"PK\x03\x04demo")

    def fake_endpoint():
        return "https://www.example.com/nss", "token-value"

    def fake_http(method, url, data=None, headers=None, timeout=30):
        assert method == "POST"
        assert url.endswith("/api/solar-autotest/agent/ops-log")
        assert headers["X-Solar-Agent-Token"] == "token-value"
        assert b"token-value" not in data
        body = json.dumps({"code": 0, "data": {"url": "https://oss.example/logs.zip"}}).encode()
        return 200, body

    monkeypatch.setattr("utils.ops_log_bundle.agent_endpoint", fake_endpoint)
    monkeypatch.setattr("agent.http_tls.http_exchange", fake_http)
    assert upload_ops_zip(zip_path) == "https://oss.example/logs.zip"
