# AI agent engineering: rules, guardrails, agents and tests

A small, runnable extract of how I build software with AI agents. It is taken from a larger private project that I
built over several weeks with Claude Code, acting as the owner while the agent was the technical lead. The private
project is a research and paper-testing system; **none of its code, data or results is in this repository, and this
repository does not trade or give financial advice.** What is here is the engineering around the agent.

## What's in it

| Folder | What it shows | Tests |
|---|---|---|
| [`WORKING_RULES.md`](WORKING_RULES.md) | The rulebook I run the agent under: approval gates, hard limits, an evidence ladder, quality gates, efficiency rules. Each rule came from a real incident | n/a |
| [`skills/`](skills) | Two reusable agent skills (`SKILL.md`): a five-point idea screen and a pre-run checklist | n/a |
| [`guardrails/`](guardrails) | A Claude Code `PreToolUse` hook that stops an agent opening secrets, so a rule is enforced by code instead of good behaviour | 4 |
| [`agents/`](agents) | Role-based agents as data, plus a chat layer that is safe by construction: blinded status, no tools, spend caps checked before every call | 10 |
| [`stats/`](stats) | Overfitting checks for any search over many variants: Minimum Backtest Length and Probability of Backtest Overfitting | 7 |
| [`ops/`](ops) | A nightly test-suite runner: clean environment, scratch copy, sandboxed systemd unit, honest status file | 8 |

## Skills this shows

- **Directing AI agents**: written rules, plans with self-critique, approval gates, a separate reviewer agent, and
  handover documents so a fresh session starts cold. See `WORKING_RULES.md` sections 5 to 7.
- **Making rules mechanical**: the secrets hook, budget caps and clean-environment test runs exist because a rule
  that depends on good behaviour eventually fails.
- **Testing discipline**: every module has tests on made-up data; the rules require that the test count never drops
  silently, that surprising results are treated as bugs, and that code re-implementing a calculation is checked
  against the original.
- **Statistical honesty**: pre-registration, power checks, multiple-testing and overfitting corrections, and "no effect
  found" as a valid result.
- **Operations and security**: least-privilege keys, sandboxed units, alerts that are themselves tested.

## Run the tests

```
pip install -r requirements.txt
python -m pytest -q
```

## Honest limits

This is an extract, not the whole system. It was written with an AI agent under my direction; the value I claim is
the direction, the rules, the review and the verification, not typing speed. The model names and prices in
`agents/guarded_chat.py` are illustrative: check the provider's current list. The systemd units are examples for a
generic `/srv/app` layout and were not installed from this repository.

## Licence

MIT. See [`LICENSE`](LICENSE).
