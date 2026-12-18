"""PreToolUse hook for Claude Code: stop an AI session from opening secrets (exit code 2 = block the call).

Blocks a tool call whose target names a .env file (not .env.example), a secrets folder or secrets env file, an SSH
private key, or a process environment dump. Shell tools are checked on the whole command text; file-writing tools on
their path only, so a script that merely mentions these names can still be written. It is the reading that is blocked.

What this is and is not: a guardrail against *accidents* (an agent listing key names "just to check"). It is not a
wall against deliberate misuse; that is covered by keys that cannot move money, least-privilege logins and an
independent review before every deploy. See WORKING_RULES.md, section 2.

Wire it up in .claude/settings.json:
  {"hooks": {"PreToolUse": [{"matcher": "*", "hooks": [{"type": "command",
     "command": "python guardrails/block_secrets.py"}]}]}}
"""
import json
import re
import sys

PATTERNS = [
    (re.compile(r"(^|[\\/\s'\"=:(<])\.env($|[\s'\"\\/;|)&>,*])"), ".env file"),
    (re.compile(r"[\\/]secrets[\\/]|secrets\.env|app\.env\b", re.I), "secrets folder"),
    (re.compile(r"(id_ed25519|id_rsa|_private\.pem)(?!\.pub)"), "private key file"),
    (re.compile(r"/proc/[^\s]*/environ|systemctl\s+show[^|]*-p\s*Environment", re.I), "process environment"),
]


def targets(tool: str, inp: dict) -> list[str]:
    """The text of a tool call that decides what it touches."""
    if tool in ("Bash", "PowerShell"):
        return [inp.get("command", "")]
    if tool in ("Read", "Edit", "Write", "NotebookEdit"):
        return [inp.get("file_path", "") or inp.get("notebook_path", "")]
    if tool in ("Grep", "Glob"):
        return [inp.get("path", "") or "", inp.get("glob", "") or "", inp.get("pattern", "") if tool == "Glob" else ""]
    return []


def check(data: dict) -> str | None:
    """Return what was targeted if the call must be blocked, else None."""
    tool = data.get("tool_name", "")
    for text in targets(tool, data.get("tool_input") or {}):
        for rx, what in PATTERNS:
            if text and rx.search(text):
                return what
    return None


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    what = check(data)
    if what:
        sys.stderr.write(f"Blocked: this {data.get('tool_name')} call targets a {what}. The agent never opens "
                         "secrets. Check that a secret is present with a counts-only script, or ask the owner.\n")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
