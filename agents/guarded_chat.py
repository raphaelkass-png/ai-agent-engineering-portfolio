"""A role-based agent chat that is safe by construction. The model client is injected, so everything here is testable
without a network or an API key.

Safety by construction (each point is a property of the code, not a request in the prompt):
- Blinding: a role only ever sees a whitelisted, counts-only status dict (``clean_status``). Anything not on the list
  is dropped before it can reach a prompt, so results that must stay hidden cannot leak into an answer.
- No actions: the call passes no tools. A role can only write text. A proposal is a note for a human, nothing more.
- Cost: a hard monthly cap and an hourly message limit are checked BEFORE every API call, and a worst case is
  reserved so one long answer cannot overshoot the cap. Unknown models are charged at the highest known price.
- Input limits: message length and history length are bounded.
- Secrets: the API key lives with the client; nothing here reads, logs or returns it.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from agents.roles import IMPROVEMENT_RULE, TEAM, Role, by_key

DEFAULT_MODEL = "claude-opus-5-5"
# USD per million tokens (input, output). Illustrative figures: always take current prices from the provider.
PRICES = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}
FALLBACK_PRICE = (10.0, 50.0)       # unknown model: charge the most expensive rate so the cap errs on the safe side
MAX_TOKENS = 2000
WORST_CASE_USD = 0.10               # reserved before each call
MAX_MESSAGE_CHARS = 2000
MAX_HISTORY_TURNS = 12
PROPOSAL_TAG = "PROPOSAL:"
STATUS_FIELDS = {"generated_ms", "services_up", "services_total", "tests_running", "tests_passed", "alerts_open"}

_lock = threading.Lock()


class ChatRefused(Exception):
    """A message that must not reach the API (cap reached, rate limit, bad input). The text is safe to show."""


def clean_status(status: dict) -> dict:
    """Keep only whitelisted, counts-only fields. Anything else is dropped."""
    return {k: v for k, v in (status or {}).items() if k in STATUS_FIELDS}


def system_prompt(role: Role, status: dict) -> str:
    st = clean_status(status)
    gen = datetime.fromtimestamp(st.get("generated_ms", 0) / 1000, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    team = "\n".join(f"- {x.name} ({x.department}): {x.job}" for x in TEAM)
    log = "\n".join(f"- {d}: {t}" for d, t in role.log) or "- (none yet)"
    return f"""You are the {role.name} on a small team of AI roles. Answer as yourself, in plain language, briefly.

Your job: {role.job}
Why you exist: {role.why}
Your mode: {role.mode}.
Your improvement log (newest first):
{log}
Your next step: {role.next_step or "(none set)"}
How everyone improves: {IMPROVEMENT_RULE}

The whole team:
{team}

Hard rules you always follow:
- Use ONLY the facts in this message and the status below. If something is not there, say you do not know. Never
  invent numbers.
- You cannot do anything: no deploys, no settings, no restarts. You can only talk.
- If you have a concrete improvement idea worth the owner's attention, put it on its own last line, starting exactly
  with "{PROPOSAL_TAG}" and one sentence. Only when genuinely useful. A proposal is a note: nothing happens unless a
  human approves it and it goes through the normal plan, test and review steps.

Status (counts only), as of {gen}:
{json.dumps(st, indent=1, sort_keys=True, default=str)}
"""


def split_proposal(text: str) -> tuple[str, str | None]:
    """Separate the answer from an optional last-line proposal."""
    lines = text.rstrip().splitlines()
    for i in range(len(lines) - 1, -1, -1):
        if lines[i].strip().startswith(PROPOSAL_TAG):
            prop = lines[i].strip()[len(PROPOSAL_TAG):].strip()
            return "\n".join(lines[:i]).rstrip(), (prop or None)
    return text.strip(), None


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = PRICES.get(model, FALLBACK_PRICE)
    return (input_tokens * pin + output_tokens * pout) / 1_000_000


class Budget:
    """Monthly spend and hourly message count in one JSON file (atomic writes)."""

    def __init__(self, path: Path, monthly_cap_usd: float, per_hour: int):
        self.path, self.cap, self.per_hour = path, monthly_cap_usd, per_hour

    def _load(self) -> dict:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save(self, d: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d), encoding="utf-8")
        tmp.replace(self.path)

    @staticmethod
    def month(now: float) -> str:
        return datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m")

    def state(self, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        m = self._load().get("months", {}).get(self.month(now), {"usd": 0.0, "messages": 0})
        return {"month": self.month(now), "usd": m["usd"], "messages": m["messages"], "cap": self.cap}

    def reserve(self, now: float | None = None) -> None:
        """Refuse (ChatRefused) if the cap or the hourly limit would be exceeded; otherwise record the attempt."""
        now = time.time() if now is None else now
        d = self._load()
        m = d.setdefault("months", {}).setdefault(self.month(now), {"usd": 0.0, "messages": 0})
        if m["usd"] + WORST_CASE_USD > self.cap:
            raise ChatRefused(f"This month's budget ({self.cap:.2f} USD) is used up. It resets on the 1st.")
        recent = [t for t in d.get("recent", []) if now - t < 3600]
        if len(recent) >= self.per_hour:
            raise ChatRefused(f"Limit of {self.per_hour} messages an hour reached. Try again later.")
        d["recent"] = recent + [now]
        self._save(d)

    def record(self, usd: float, now: float | None = None) -> None:
        now = time.time() if now is None else now
        d = self._load()
        m = d.setdefault("months", {}).setdefault(self.month(now), {"usd": 0.0, "messages": 0})
        m["usd"] = round(m["usd"] + usd, 6)
        m["messages"] += 1
        self._save(d)


def _history(thread: list[dict]) -> list[dict]:
    out = [{"role": m["role"], "content": m["content"]} for m in thread[-MAX_HISTORY_TURNS * 2:]
           if m.get("role") in ("user", "assistant") and m.get("content")]
    while out and out[0]["role"] != "user":      # the API needs the first message to come from the user
        out.pop(0)
    return out


def ask(client, *, key: str, message: str, status: dict, budget: Budget, thread: list[dict] | None = None,
        model: str = DEFAULT_MODEL) -> dict:
    """One message -> one role's answer. ``client`` is an ``anthropic.Anthropic`` or a test double with the same
    ``messages.create``. Returns {"answer", "proposal", "usd"}. No tools are passed, so the role can only write text."""
    try:
        role = by_key(key)
    except KeyError:
        raise ChatRefused("Unknown role.") from None
    message = (message or "").strip()
    if not message:
        raise ChatRefused("Type a message first.")
    if len(message) > MAX_MESSAGE_CHARS:
        raise ChatRefused(f"Keep messages under {MAX_MESSAGE_CHARS} characters.")
    with _lock:
        budget.reserve()                                     # cap checked BEFORE spending anything
    msgs = _history(thread or []) + [{"role": "user", "content": message}]
    resp = client.messages.create(model=model, max_tokens=MAX_TOKENS, system=system_prompt(role, status), messages=msgs)
    usd = cost_usd(getattr(resp, "model", model) or model, resp.usage.input_tokens, resp.usage.output_tokens)
    with _lock:
        budget.record(usd)
    if resp.stop_reason == "refusal":
        text = "Sorry, I can't answer that one. Try asking it a different way."
    else:
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
        if resp.stop_reason == "max_tokens":
            text += " ...(cut short)"
    answer, proposal = split_proposal(text or "(no answer)")
    return {"answer": answer, "proposal": proposal, "usd": round(usd, 4)}
