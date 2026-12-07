---
name: research
description: Run one research question through the whole desk - scout, backtest, verdict, sweep, skeptic, ledger. Use as /research <question>.
argument-hint: <question, e.g. "200-day moving average on the S&P 500 since 1999 vs buy and hold">
---
Run this question through the desk: **$ARGUMENTS**

If no question was given, ask for one and stop.

Follow the steps in order. Stop early wherever a step says to.

1. **Read first.** Read `research.md` and everything in `MEMORY/`. If this question
   (or a near-duplicate) is already `dead`, report the existing entry and stop unless
   the user supplied a new reason. If it is `open`, resume that entry instead of
   creating a new one.
2. **Open the entry.** Append a new `## Q-NNN` entry (next free number) with
   `status: open`, `verdict: pending`, and `pending` for sweep, skeptic and next.
3. **Plan.** State the rule, the universe, the date range, the benchmark and the
   out-of-sample split in a few lines. Use a time split only, never a random split.
4. **Scout.** Send the `scout` to check the data. On NO-GO nothing was tested, so
   there is no verdict: keep `status: open` and `verdict: pending`, write the data
   gap in `next`, and stop.
5. **Backtest.** Run the rule once with `run_backtest`. Read the verdict before the
   curve. Write the verdict to the ledger immediately.
   - `NO EDGE`: `status: dead`, `next: do not retest without a new reason`. Stop.
   - `TRADE-OFF`: log it, show the user both sides, and stop for their decision.
   - `DATA VALIDATED`: continue.
6. **Sweep.** Send the `sweeper` a grid around the rule's settings. Log the grid size
   and whether the validated cells are a plateau or a single peak. A single isolated
   peak is not robust: say so plainly and treat the finding as unproven.
7. **Skeptic.** Send the `skeptic` every `DATA VALIDATED` cell. Log its final line.
   - `BROKEN`: `status: dead`, record why.
   - `NOT BROKEN`: `status: accepted`, `next: paper trade and compare with backtest`.
8. **Remember.** Write any durable fact learned along the way to `MEMORY/`.
9. **Summarise last.** Only after the ledger is updated: the question, the verdict,
   the sweep shape, the skeptic's weakest point, and the reminder that results are
   gross of costs. Every number must come from a tool result in this run.

If any tool call fails or the daily call cap is hit, log where the pipeline stopped
in `next`, leave the entry `open`, and tell the user. Never fill in a missing result.
This skill never deploys anything and never touches a broker.
