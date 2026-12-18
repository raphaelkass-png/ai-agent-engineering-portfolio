---
name: locked-run-checklist
description: Quality gates before, during and after any pre-registered ("locked") run, such as a study's single run, a forward-test lock or a verdict. Use when about to lock a test, run a locked study, record a verdict, or change code that a running test imports.
---

# Locked-run checklist

The rules live in `WORKING_RULES.md` (sections 3 and 5). This skill is the working checklist; if the two differ, the
rules win. **Never tick an item that was not actually done.**

## Before locking a test
1. Pre-registration written: question, data, periods, costs plus a double-cost check, pass rule, number of
   variants, and a power check (expected number of trades, smallest detectable effect). Written before any result.
2. Power is enough. If it is not, the idea goes to a forward test on new data, not to sealed history.
3. The test is added to the register of locked tests, so every verdict can state how many tests ran at once and how
   many lucky first passes to expect.
4. A fresh reviewer (a separate agent, not the one that wrote the code) reads the code line by line against the
   locked rules. Findings and fixes are recorded.

## Pre-run checklist: all of these
- [ ] rules and implementation notes committed
- [ ] tests on made-up data pass
- [ ] the full suite passes in a clean environment, and **the test count has not dropped without an explanation**
- [ ] a mechanics run on data outside the sample
- [ ] the holdout guard is verified; data windows are printed; future or out-of-lock windows are refused
- [ ] a reference (parity) test if the code re-implements an existing calculation: it must reproduce the original's
      answer on realistic data
- [ ] a data acceptance check for any new feed
- [ ] the trial register is updated
- [ ] independent review done and recorded

## While a test runs
- Counts only, never outcomes. Do not restart its recorder or study, except to stop data loss, and record the time.
- Do not edit any file a running test imports. Check the lock fingerprints are unchanged before and after any
  deploy. Reporting-only changes need all three conditions: identical decision fields before/after, an independent
  review, and a dated record before the verdict.

## After the run
- A surprising result is a bug until explained in writing: a zero, an all-identical output, a result far better or
  worse than expected, a number that "suits us".
- Commit the report straight after the run. Add the lucky-pass sentence.
- A pass needs its second check on new data before it moves up a level. "No edge found" is a valid result.
- Final proofread: every number checked against the report file; every record updated.
