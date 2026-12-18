---
name: hypothesis-screen
description: Screen a new idea, method or outside tool before it enters the research queue or gets a plan. Use when proposing ideas, running an idea round, or judging whether something could survive realistic costs and honest testing.
---

# Hypothesis screen

Source of truth: `WORKING_RULES.md` sections 3 and 4. The core question is whether an effect **survives realistic
costs and honest testing**. Most ideas die on costs, so check costs first.

## Step 1: Is it new?
Search the trial register and the idea queue (retired ideas included). A re-run needs genuinely new data or a
new regime. Re-testing the same thing until it passes is how false discoveries are made.

## Step 2: The five-part bar. All must pass
1. **Mechanism:** who is on the other side, and why would the effect persist (a constraint, a behaviour, a paid-for
   risk)? One or two sentences a sceptic would accept.
2. **Usable by us:** can we actually do it, with our tools, venue, delay and fees?
3. **Worth the costs:** the plausible effect is larger than realistic round-trip costs, with margin. Say the numbers.
4. **Testable:** point-in-time data exists or can be collected, and a power check shows the test can give a clear
   answer in reasonable time.
5. **New:** see step 1.

There is no quota. Rejecting every idea is a fine outcome: each weak test makes a lucky false pass more likely.

## Step 3: Output, one block per idea
```
<ID> <name>: ENTERS / REJECTED
Mechanism: ...
Usable: ...
Costs: effect ~X% vs costs ~Y% per round trip
Data and power: ...
New: yes/no (closest past trial: ...)
If it enters: cheapest next rung (screen on data in hand -> pre-registered test -> forward test)
```
Record rejections with their reason in the idea queue.

## Outside tools and repositories
A library or framework is not an idea and creates no edge. Accept one only when a current milestone needs it: check
upstream identity, maintenance, licence, security, pinned version, and whether it adds a framework we would have to
maintain. Never install third-party agent-skill packs or prompt collections (prompt-injection and supply-chain
risk); write your own skills from the working rules instead.
