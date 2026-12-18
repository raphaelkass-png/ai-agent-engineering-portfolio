"""Tests for the nightly suite runner: parsing, clean environment, skipped nights, timeouts, unit sandbox."""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from ops import suite_run as SR

OUT_PASS = "..........\n1693 passed, 2 deselected in 300.1s (0:05:00)\n"
OUT_FAIL = ("FAILED tests/test_a.py::test_x - assert 1 == 2\nFAILED tests/test_b.py::test_y - boom\n"
            "2 failed, 1690 passed, 2 deselected in 300.1s (0:05:00)\n")


def test_parse_summary():
    p = SR.parse_summary(OUT_PASS)
    assert (p["passed"], p["failed"], p["errors"], p["deselected"]) == (1693, 0, 0, 2) and p["failed_tests"] == []
    f = SR.parse_summary(OUT_FAIL)
    assert (f["passed"], f["failed"]) == (1690, 2)
    assert f["failed_tests"] == ["tests/test_a.py::test_x", "tests/test_b.py::test_y"]          # names only
    assert "assert 1 == 2" not in json.dumps(f)
    assert SR.parse_summary("2 passed, 1 error in 1.0s")["errors"] == 1


def fake_run(out, code=0, seen=None):
    def run(cmd, **kw):
        if seen is not None:
            seen.append((cmd, kw))
        if cmd[0] == "rsync":
            return subprocess.CompletedProcess(cmd, 0, b"", b"")
        return subprocess.CompletedProcess(cmd, code, out, "")
    return run


NOW = datetime(2026, 12, 19, 3, 40, tzinfo=timezone.utc)


def suite(tmp_path, out, code=0, busy=False, seen=None):
    return SR.run_suite(tmp_path / "app", tmp_path / "st", run=fake_run(out, code, seen), now=NOW, is_busy=lambda: busy)


def test_suite_pass_and_fail_status(tmp_path):
    ok = suite(tmp_path, OUT_PASS, 0)
    assert ok["ok"] and ok["passed"] == 1693
    assert json.loads((tmp_path / "st" / "status.json").read_text())["ok"] is True
    bad = suite(tmp_path, OUT_FAIL, 1)
    assert not bad["ok"] and bad["failed"] == 2
    odd = suite(tmp_path, "no tests ran in 0.01s\n", 5)                    # collected nothing / crashed
    assert not odd["ok"] and "exit code 5" in odd["note"]


def test_suite_gets_a_clean_environment_and_scratch_cwd(tmp_path, monkeypatch):
    monkeypatch.setenv("API_KEY", "should-not-pass")
    monkeypatch.setenv("ALERT_URL", "https://example.invalid/x")
    seen = []
    suite(tmp_path, OUT_PASS, 0, seen=seen)
    cmd, kw = [x for x in seen if x[0][0] != "rsync"][0]
    assert set(kw["env"]) == {"PATH", "LANG", "HOME", "PYTHONDONTWRITEBYTECODE"}
    assert kw["cwd"] != str(tmp_path / "app") and "suite-run-" in kw["cwd"]
    assert not Path(kw["cwd"]).exists()                                     # scratch copy removed afterwards


def test_suite_skipped_when_busy_counts_in_a_row(tmp_path):
    a = suite(tmp_path, OUT_PASS, busy=True)
    assert a["skipped"] and a["ok"] and a["skipped_in_a_row"] == 1
    b = suite(tmp_path, OUT_PASS, busy=True)
    assert b["skipped_in_a_row"] == 2


def test_a_skipped_night_keeps_yesterdays_failure(tmp_path):
    suite(tmp_path, OUT_FAIL, 1)                                            # a real failing run
    skipped = suite(tmp_path, OUT_PASS, busy=True)                          # next night: busy
    assert skipped["skipped"] and skipped["ok"] is False and skipped["failed"] == 2
    assert skipped["last_real_run_utc"] == NOW.isoformat(timespec="seconds")
    again = suite(tmp_path, OUT_PASS, busy=True)
    assert again["ok"] is False and again["skipped_in_a_row"] == 2 and again["failed_tests"]
    assert again["last_real_run_utc"] == NOW.isoformat(timespec="seconds")  # still the real run, not the skip


def test_scratch_copy_leaves_out_private_files(tmp_path):
    seen = []
    suite(tmp_path, OUT_PASS, 0, seen=seen)
    rsync = [c for c, _ in seen if c[0] == "rsync"][0]
    for ex in ("/.env", "/data", "/secrets", "*.sqlite", ".venv", ".git"):
        assert ex in rsync and rsync[rsync.index(ex) - 1] == "--exclude"
    assert SR.parse_summary("x error in y\n2 passed in 1.0s")["errors"] == 0


def test_suite_timeout_and_crash_are_reported_not_raised(tmp_path):
    def boom(cmd, **kw):
        if cmd[0] == "rsync":
            return subprocess.CompletedProcess(cmd, 0, b"", b"")
        raise subprocess.TimeoutExpired(cmd, 1)
    st = SR.run_suite(tmp_path / "app", tmp_path / "st", run=boom, now=NOW, is_busy=lambda: False)
    assert not st["ok"] and "did not finish" in st["note"]

    def nope(cmd, **kw):
        raise FileNotFoundError("rsync")
    st = SR.run_suite(tmp_path / "app", tmp_path / "st", run=nope, now=NOW, is_busy=lambda: False)
    assert not st["ok"] and "could not run" in st["note"]


def test_suite_unit_files_are_sandboxed():
    root = Path(__file__).resolve().parent.parent / "ops" / "systemd"
    svc = (root / "suite-run.service").read_text()
    assert "-m ops.suite_run" in svc and "User=svc" in svc
    assert "ReadOnlyPaths=/srv/app\n" in svc and "ReadWritePaths=/srv/app/data/audit_suite\n" in svc
    assert "ReadWritePaths=/srv/app\n" not in svc and "CPUQuota=50%" in svc and "PrivateTmp=true" in svc
    assert "OnCalendar=*-*-* 03:40:00 UTC" in (root / "suite-run.timer").read_text()
