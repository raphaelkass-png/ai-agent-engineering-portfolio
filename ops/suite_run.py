"""Nightly full regression run on a scratch copy of a deployed app.

Copies the deployed app to a scratch folder, runs the whole test suite there with a CLEAN environment (no keys, no
alert URL, no bucket settings: a service's secret settings must never reach a test), and writes only counts and
test names to a small status.json. A separate daily audit turns that file into OK / WARN / FAIL, so a deploy that
broke something shows up the next morning.

Design rules, each one earned from a review finding:
- Read-only on everything but its own status folder; never touches data, locks or a running job.
- Skipped when the machine is busy (load above half the CPUs), so it can never starve a service. A skipped night
  carries forward the last REAL result, so an old failure cannot vanish because the next night was busy.
- Only pytest's stdout is parsed (stderr cannot fake a summary); only test names are stored, never failure text.
- Private settings files, data and secrets folders are excluded from the scratch copy.
- A timeout or crash is reported in the status file, never raised.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
STATUS_DIR = Path(os.environ.get("SUITE_STATUS_DIR", "/srv/app/data/audit_suite"))
TMP_DIR = "/var/tmp" if Path("/var/tmp").is_dir() else None
SUITE_TIMEOUT_S = 1200            # plus the 5 min copy limit stays inside the unit's 30 min
_COUNT = {"passed": re.compile(r"(\d+) passed"), "failed": re.compile(r"(\d+) failed"),
          "errors": re.compile(r"(\d+) errors?\b"), "deselected": re.compile(r"(\d+) deselected")}
_FAILED = re.compile(r"^(?:FAILED|ERROR) (\S+)", re.M)


def parse_summary(text: str) -> dict:
    """Counts and the first failing test names from pytest's quiet output. Names only, never the failure text."""
    last = [ln for ln in text.splitlines() if re.search(r"\b(passed|failed|error)", ln) and " in " in ln]
    line = last[-1] if last else ""
    out = {k: int(m.group(1)) if (m := rx.search(line)) else 0 for k, rx in _COUNT.items()}
    out["failed_tests"] = _FAILED.findall(text)[:10]
    return out


def busy(load=getattr(os, "getloadavg", lambda: (0.0, 0.0, 0.0)), cpus=os.cpu_count) -> bool:
    try:
        return load()[0] > 0.5 * (cpus() or 1)
    except (OSError, AttributeError):
        return False


def clean_env(home: str) -> dict:
    """Only what pytest needs. Nothing from the service's environment (keys, alert URL, bucket) is passed on."""
    return {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": home, "PYTHONDONTWRITEBYTECODE": "1"}


def run_suite(app: Path, status_dir: Path, run=subprocess.run, now: datetime | None = None,
              is_busy=busy, clock=time.monotonic) -> dict:
    now = now or datetime.now(timezone.utc)
    prev = {}
    try:
        prev = json.loads((status_dir / "status.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    st: dict = {"run_utc": now.isoformat(timespec="seconds"), "ok": False, "skipped": False}
    t0 = clock()
    if is_busy():
        # A skipped night keeps the last REAL result (a FAIL must not vanish because the next night was busy).
        for k in ("ok", "passed", "failed", "errors", "failed_tests", "note", "seconds"):
            if k in prev:
                st[k] = prev[k]
        st.update(skipped=True, reason="server busy (load above half the CPUs)",
                  skipped_in_a_row=int(prev.get("skipped_in_a_row", 0)) + 1,
                  last_real_run_utc=prev.get("last_real_run_utc") if prev.get("skipped") else prev.get("run_utc"))
        if "ok" not in prev:
            st["ok"] = True                                          # nothing real yet: a skip alone is not a failure
        return _write(status_dir, st)
    td = Path(tempfile.mkdtemp(prefix="suite-run-", dir=TMP_DIR))
    stage = "copy"
    try:
        # Never copy the app's private settings file or any data into the scratch folder: a test that
        # loads settings from the project root would otherwise undo the clean environment.
        run(["rsync", "-a", "--exclude", ".venv", "--exclude", "__pycache__", "--exclude", ".git",
             "--exclude", "/.env", "--exclude", "/data", "--exclude", "/secrets", "--exclude", "*.sqlite",
             f"{app}/", f"{td}/"], check=True, capture_output=True, timeout=300)
        stage = "suite"
        r = run([str(app / ".venv" / "bin" / "python"), "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=str(td),
                capture_output=True, text=True, timeout=SUITE_TIMEOUT_S, env=clean_env(str(td)))
        st.update(parse_summary(r.stdout or ""))                                # stdout only: stderr can't fake a summary
        st["ok"] = r.returncode == 0 and st["failed"] == 0 and st["errors"] == 0 and st["passed"] > 0
        if r.returncode != 0 and st["failed"] == 0 and st["errors"] == 0:
            st["note"] = f"pytest exit code {r.returncode}"                    # e.g. crash or nothing collected
    except subprocess.TimeoutExpired:
        st.update(note=("copy to the scratch folder timed out" if stage == "copy"
                        else f"suite did not finish in {SUITE_TIMEOUT_S // 60} min"), failed=0, errors=0, passed=0)
    except Exception as exc:                                                    # noqa: BLE001  report, never crash
        st.update(note=f"could not run: {type(exc).__name__}", failed=0, errors=0, passed=0)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    st["seconds"] = round(clock() - t0, 1)
    return _write(status_dir, st)


def _write(status_dir: Path, st: dict) -> dict:
    status_dir.mkdir(parents=True, exist_ok=True)
    tmp = status_dir / "status.tmp"
    tmp.write_text(json.dumps(st, indent=1, sort_keys=True), encoding="utf-8")
    tmp.replace(status_dir / "status.json")
    return st


def main(argv: list[str] | None = None) -> int:
    st = run_suite(APP, STATUS_DIR)
    print(json.dumps({k: v for k, v in st.items() if k != "failed_tests"}), f"failed_tests={len(st.get('failed_tests', []))}")
    return 0 if st["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
