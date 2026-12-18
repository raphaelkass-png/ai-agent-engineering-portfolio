"""The secrets-blocking hook: what it blocks, what it must let through, and the exit codes."""
import io
import json

from guardrails import block_secrets as bs


def call(tool, **inp):
    return {"tool_name": tool, "tool_input": inp}


def test_blocks_reading_env_files_and_keys():
    assert bs.check(call("Bash", command="cat .env")) == ".env file"
    assert bs.check(call("Read", file_path="C:\\proj\\.env")) == ".env file"
    assert bs.check(call("Bash", command="cat /srv/app/secrets/app.env")) == "secrets folder"
    assert bs.check(call("Bash", command="ssh-add ~/.ssh/id_ed25519")) == "private key file"
    assert bs.check(call("Bash", command="cat /proc/123/environ")) == "process environment"
    assert bs.check(call("Glob", pattern="*", path="/etc/app/secrets/")) == "secrets folder"


def test_lets_ordinary_calls_and_examples_through():
    assert bs.check(call("Bash", command="pytest -q")) is None
    assert bs.check(call("Read", file_path="README.md")) is None
    assert bs.check(call("Bash", command="cat ~/.ssh/id_ed25519.pub")) is None
    assert bs.check(call("WebSearch", query=".env")) is None          # not a tool that can open a file


def test_writing_a_script_that_mentions_secrets_is_allowed_but_reading_is_not():
    assert bs.check(call("Write", file_path="scripts/check.py", content="open('.env')")) is None
    assert bs.check(call("Read", file_path="/srv/app/secrets/app.env")) == "secrets folder"


def test_main_exit_codes(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(call("Bash", command="cat .env"))))
    assert bs.main() == 2 and "Blocked" in capsys.readouterr().err
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(call("Bash", command="ls"))))
    assert bs.main() == 0
    monkeypatch.setattr("sys.stdin", io.StringIO("not json"))
    assert bs.main() == 0                                           # a broken hook must never block the session
