"""Guarded agent chat: blinding, budget caps reserved before the call, no tools, proposals, refusals."""
from types import SimpleNamespace as NS

import pytest

from agents import guarded_chat as gc
from agents.roles import TEAM, by_key


class FakeClient:
    """Records every call; returns a canned reply. Stands in for anthropic.Anthropic."""

    def __init__(self, text="Fine.", stop="end_turn", tin=1000, tout=500):
        self.calls, self.reply = [], (text, stop, tin, tout)
        self.messages = self

    def create(self, **kw):
        self.calls.append(kw)
        text, stop, tin, tout = self.reply
        return NS(content=[NS(type="text", text=text)], stop_reason=stop, model=kw["model"],
                  usage=NS(input_tokens=tin, output_tokens=tout))


def budget(tmp_path, cap=1.0, per_hour=5):
    return gc.Budget(tmp_path / "usage.json", cap, per_hour)


def test_status_is_whitelisted_so_hidden_results_never_reach_the_prompt():
    dirty = {"generated_ms": 0, "tests_running": 3, "paper_pnl": 1234.5, "accuracy": 0.61}
    assert gc.clean_status(dirty) == {"generated_ms": 0, "tests_running": 3}
    prompt = gc.system_prompt(by_key("manager"), dirty)
    assert "tests_running" in prompt and "1234.5" not in prompt and "accuracy" not in prompt


def test_system_prompt_lists_the_team_and_the_improvement_rule():
    p = gc.system_prompt(by_key("reviewer"), {})
    assert all(r.name in p for r in TEAM) and "Nobody rewrites itself" in p and "You cannot do anything" in p


def test_no_tools_are_passed_so_a_role_can_only_write_text(tmp_path):
    c = FakeClient()
    gc.ask(c, key="manager", message="hi", status={}, budget=budget(tmp_path))
    assert "tools" not in c.calls[0] and c.calls[0]["max_tokens"] == gc.MAX_TOKENS


def test_answer_is_split_from_a_last_line_proposal(tmp_path):
    c = FakeClient("All quiet.\nPROPOSAL: Add a disk-space alert.")
    out = gc.ask(c, key="ops", message="status?", status={}, budget=budget(tmp_path))
    assert out["answer"] == "All quiet." and out["proposal"] == "Add a disk-space alert."
    assert gc.split_proposal("no proposal here") == ("no proposal here", None)


def test_cost_uses_the_highest_price_for_unknown_models():
    assert gc.cost_usd("claude-sonnet-5-5", 1_000_000, 0) == 2.0
    assert gc.cost_usd("some-new-model", 1_000_000, 0) == gc.FALLBACK_PRICE[0]


def test_monthly_cap_is_checked_before_the_call_is_made(tmp_path):
    b = budget(tmp_path, cap=0.15)
    c = FakeClient(tin=0, tout=0)
    b.record(0.10)                                     # 0.10 spent + 0.10 worst case reserved > 0.15 cap
    with pytest.raises(gc.ChatRefused, match="budget"):
        gc.ask(c, key="manager", message="hi", status={}, budget=b)
    assert c.calls == []                               # refused without ever calling the API


def test_hourly_limit_and_recording(tmp_path):
    b = budget(tmp_path, per_hour=2)
    c = FakeClient()
    for _ in range(2):
        gc.ask(c, key="manager", message="hi", status={}, budget=b)
    with pytest.raises(gc.ChatRefused, match="an hour"):
        gc.ask(c, key="manager", message="hi", status={}, budget=b)
    assert b.state()["messages"] == 2 and b.state()["usd"] > 0


def test_bad_input_is_refused_before_any_spend(tmp_path):
    b, c = budget(tmp_path), FakeClient()
    for bad in ("", "   ", "x" * (gc.MAX_MESSAGE_CHARS + 1)):
        with pytest.raises(gc.ChatRefused):
            gc.ask(c, key="manager", message=bad, status={}, budget=b)
    with pytest.raises(gc.ChatRefused, match="Unknown role"):
        gc.ask(c, key="nobody", message="hi", status={}, budget=b)
    assert c.calls == [] and b.state()["messages"] == 0


def test_refusal_and_cut_short_replies_are_handled(tmp_path):
    out = gc.ask(FakeClient("", stop="refusal"), key="manager", message="hi", status={}, budget=budget(tmp_path))
    assert "can't answer" in out["answer"]
    out = gc.ask(FakeClient("Long", stop="max_tokens"), key="manager", message="hi", status={},
                 budget=budget(tmp_path / "b"))
    assert out["answer"].endswith("(cut short)")


def test_history_is_bounded_and_starts_with_the_user(tmp_path):
    thread = [{"role": "assistant", "content": "stale"}] + [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"} for i in range(60)]
    h = gc._history(thread)
    assert len(h) <= gc.MAX_HISTORY_TURNS * 2 and h[0]["role"] == "user"
