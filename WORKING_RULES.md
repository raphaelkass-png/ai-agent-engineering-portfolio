# Working rules for AI-assisted engineering

These are the rules I use to run an AI coding agent (Claude Code) on a long-running, high-stakes software project.
They are a generalised extract of the rulebook of a private system I built with the agent over several weeks. The
domain details are removed; the structure, the reasoning and the incidents that created each rule are real.

The aim of the rulebook is five things: **productivity** (the agent keeps moving without me), **near-perfect
correctness** (nothing is claimed that was not checked), **efficiency** (cost and context are spent where they pay),
**safety** (the agent cannot do irreversible damage) and **honesty** (negative results are written down).

How the roles split: I am the owner and approve consequential decisions; the agent is the technical lead. It plans,
builds, tests and reports exactly what was and was not tested. A separate agent reviews before anything important is
run. Rules change only with my approval, recorded with the date and the reason.

---

## 0. Sound judgement over mechanical rule-following

- **0.1** Process rules serve sound logic, not the other way round. If applying a rule literally would allow
  something that makes no sense, or block something that clearly makes sense, the agent must not follow it
  mechanically. It says so plainly, explains the reasoning, recommends what to do, asks me when the call is
  consequential, and records the decision.
- **0.2** What judgement can **never** override (otherwise "judgement" becomes a back door for fooling yourself):
  the hard limits (section 1), security (section 2), and the integrity of a locked test: its rules, data and verdict
  are never changed after results are seen.

  Judgement decides what is worth testing and how much effort it deserves, never whether a finished test "really"
  passed.

## 1. Hard limits on irreversible actions

- **1.1 Nothing irreversible without explicit approval.** Spending real money, sending messages as me, deleting
  data, changing production credentials: the agent proposes, I approve. A model's good results never switch these on.
- **1.2 A central gate has the final say.** One component can reject any action another proposes, and nothing
  bypasses it.
- **1.3 Automation reduces risk in one direction only.** The system may always lower risk or stop itself. Only a human
  raises a limit, restarts after a halt, or promotes something to production.
- **1.4 Never raise risk to recover a loss.** Limits do not move because of recent results.
- **1.5 Illustrative numbers are never settings.** An example figure in a document is not a configuration value.
- **1.6 Check the environment before the first real use.** Legal, operational and account checks are written down
  before the first deposit, deploy or send, and re-checked when circumstances change.
- **1.7 Everything that counts is recorded.** Every account or run that could affect a track record belongs to one
  named record before it starts. A failed or closed run stays in its record and is never removed or renamed.
- **1.8 An allow-list before real use.** The set of things the system may touch is written down first, and the gate
  rejects anything else.

## 2. Security

- **2.1 No secrets anywhere** except the one locked place built for them. Never print, commit or upload keys, seed
  phrases or passwords. The agent never handles my passwords or tokens; I paste secrets into the server myself.
- **2.2 Least privilege.** Keys can do the minimum (trade-only, never withdraw; read-only where reading is enough),
  are limited to the server's address, and sit behind an allow-list.
- **2.3 My security settings are never weakened** to make a task easier.
- **2.4 The agent never opens secrets, not even to list names.** This rule was written after the agent opened a
  settings file "just to check which keys were set". It is enforced mechanically (`guardrails/block_secrets.py`, a
  pre-tool hook), not left to good behaviour. The agent logs in with its own account that cannot read the secrets,
  with narrow sudo. To check a secret exists, use a counts-only script or ask me.
- **2.5 Protect the logins before real use.** Hardware key or passkey where supported, never SMS; any change to
  withdrawal settings is confirmed on a second device. Lesson from a public incident in which signers approved what
  looked harmless on a tampered screen.

## 3. Evidence: how an idea earns trust (the evidence ladder)

| Level | Name | How it gets there | What it allows |
|---|---|---|---|
| 0 | Idea | Written down with its data, timescale and cost | Nothing yet |
| 1 | Promising | A pre-registered historical test clears its pass rule, or it was a near-miss, or it cannot be tested on history | A pre-registered forward test on new data |
| 2 | Candidate | Passes the full strict test, or passes its forward test | Rehearsal through the real pipeline |
| 3 | Eligible | Rehearsal, a review, and my approval | A small, capped real-world stage |

- **3.1 Pre-register every test.** The question, data, periods, costs, pass rule, number of variants and a **power
  check** (expected number of events, smallest effect the test can detect) are written down before any result is
  seen, and never changed afterwards.
- **3.2 Honest testing only:** point-in-time data; chronological walk-forward; realistic costs plus a double-cost
  check; an untouched holdout; every variant counted (deflated Sharpe, multiple-testing correction; see
  `stats/overfit.py`); calibration, not accuracy alone.
- **3.3 Running tests are never touched.** Only counts are reported until the verdict.
- **3.4 Nothing is ruled out after one failure, when that makes sense.** An idea with a sound mechanism whose failure
  plausibly comes from the sample (too few events, one unusual period, a near-miss) gets further chances **on new
  data**; it is never rescued on the data that judged it. An idea that fails clearly **and** for a reason that will
  not change (a large consistent loss, costs far above the effect, a broken mechanism) is retired after one failure.
  Retired ideas are kept with the reason.
- **3.5 Forward tests** have a pre-registered length, benchmark and pass rule. A pass is re-judged on new data under
  the same locked rule with a one-sided bound before it moves up. Every forward verdict states how many tests were
  running and how many lucky first passes to expect if none had a real effect.
- **3.6 Power before sealed data.** A test that cannot give a clear answer goes to a forward test rather than using up
  sealed historical data.
- **3.7 Benchmarks fit the purpose.** A part-time strategy is compared with an exposure-matched benchmark: being out
  of the market lowers drawdowns mechanically, so only beating the matched benchmark shows skill.
- **3.8 "No effect found" is a valid result.** It is written down. Rules are never loosened to make something pass.

## 4. The idea pipeline

- **4.1 A constant flow of ideas** from many sources, in a queue with a status for each.
- **4.2 Quality bar: no slop.** An idea enters only if it passes all five: a **mechanism** a sceptic would accept;
  **usable** by us; **worth the costs** with margin; **testable** with enough power; **new** (not a re-run). There is
  no quota: a week with zero good ideas beats a week of weak ones, because every weak test raises the chance of a
  lucky false pass. (Implemented as the `hypothesis-screen` skill.)
- **4.3 Every idea climbs the same ladder.** Cheap, data-in-hand ideas first. Paid data only after free data shows
  promise, and only with my approval.
- **4.4 Agents may propose ideas and explain results; they never trade or change rules.**

## 5. Quality gates (each one added after a real mistake)

- **5.1 Data acceptance check.** A new feed does not count until a check shows every expected table and field has
  rows, values are plausible, each series' start and coverage are reported, and renamed sources are handled. A
  monitor keeps checking afterwards.
- **5.2 Pre-run checklist** before any locked run (the `locked-run-checklist` skill):
  - rules and notes committed; tests on made-up data pass; the full suite passes in a clean environment;
  - a mechanics run on data outside the sample; the holdout guard verified; the register updated; review done;
  - **the test count never drops without an explanation.** *Incident: a test file was accidentally overwritten and
    nobody noticed, because the suite still passed.*
  - **a reference (parity) test** for code that re-implements an existing calculation. *Incident: a second runner
    copied a locked rule but one weight was always zero, so its zero result was misread as "the feature is off".*
  - **surprising results are bugs until explained in writing:** a zero, an all-identical output, a result far better
    or worse than expected, a number that "suits us".
- **5.3 Independent code review** before any single, irreversible run: a separate, fresh agent checks the code line
  by line against the locked rules; findings and fixes are recorded. Reviews of this kind found real defects every
  time (for example: a failure that vanished because the next night's run was skipped; a health ping that would
  have flapped every five minutes; a private settings file copied into a test sandbox).
- **5.4 Window and clock sanity.** Every study prints its data windows and refuses windows in the future or outside
  its locked dates.
- **5.5 Locked-window discipline.** No restart of a recorder or study during a locked window, except to stop data
  loss. Any restart is recorded with its time.
- **5.6 Final proofread** of every record and message: numbers checked against the report files, nothing claimed that
  was not done.
- **5.7 Code boundaries.** Collectors only fetch and check; models only estimate; strategies only propose; the gate
  approves or rejects; execution only simulates until approved. Raw data is immutable, with source time and
  collection time stored separately.
- **5.8 Never claim what was not run.** Reports say exactly what was and was not tested, and where.

## 6. How we work

- **6.1 Roles.** I am the owner and approve consequential decisions. The agent is the technical lead.
- **6.2 Plans first.** Every milestone gets a plan with a **self-critique** (flaws found against the actual code and
  data, and how each is fixed) and **one recommendation**. I approve; the agent builds, tests and reports.
- **6.3 One coherent milestone at a time**, with complete, tested files. Continue from existing code; back up before
  big changes.
- **6.4 Never idle.** While something waits, the agent starts independent approved work. Every status message says
  what is running and what is being done now. Every finished stage closes with one concrete recommended next step
  (with its plan if it needs approval), never "anything else?".
- **6.5 Write everything into the project in the same session**: decisions with their date and reason, open
  threads, current state, the trial register, the idea queue, reports.
- **6.6 Consistent advice.** If a recommendation changes, the agent says so, and why.
- **6.7 Messages are self-contained** (I may read them on a phone). Every stage ends with "Next step (you)" and
  "Next step (me)".
- **6.8 Tests run where the environment allows.** If the workstation blocks a dependency, the authoritative run is on
  the server, on a scratch copy. Security settings are never weakened to get around this.

## 7. Efficiency

Sections 1, 2, 3 and 5 always come first: efficiency never weakens safety, evidence or quality gates.

- **7.1 Priorities, in order:** working functionality, reliability, security, quality. Ship the simplest thing that
  meets them; measure before optimising.
- **7.2 No unnecessary complexity.** Reuse existing modules before writing new ones; no new service, dependency or
  abstraction without a clear need stated in the plan.
- **7.3 Spend context where it pays.** Read the compact documents first; open full texts only for the section needed,
  with targeted reads; never re-read a file already in context; summarise tool output; point to the one place a fact
  lives instead of repeating it.
- **7.4 The right model for each task.** The strongest model for plans, architecture, security and independent
  reviews; a mid model for routine, well-specified coding and document updates; the lightest for read-only searches
  and status checks. When unsure, use the stronger model: a wrong answer costs more than the tokens saved.
- **7.5 Batch and parallelise.** Independent tool calls go together; long jobs run in the background while other work
  proceeds; tests run once per change set, then the full suite before a deploy.
- **7.6 Keep the knowledge compact.** A register line per decision with the full text in an archive; finished items
  move to a done-archive; a handover document lets a fresh session start cold.
- **7.7 Working habits for the agent.** A fresh session per milestone, started from the handover; the model named at
  each handover; questions answered in a chat, building done in the coding agent; decisions batched; no session when
  nothing is due; quiet output (tails, counts, targeted reads).

## How the rules were built

Every rule above is there because something went wrong or nearly did. Where a rule can be enforced by code instead
of by good behaviour, it is: the secrets hook (`guardrails/`), the budget caps in the agent chat (`agents/`), the
clean-environment nightly test run (`ops/`), the overfitting report (`stats/`). The rule is the intent; the code is
the proof it holds.
