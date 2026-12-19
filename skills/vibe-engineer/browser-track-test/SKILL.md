---
name: browser-track-test
description: Browser-track and process-track test engineering. Use when authoring storybook play functions, browser-lane tests, or acceptance scenarios that drive a real browser or a resident service process; when a test fails only under load, on CI, or on a fresh checkout while passing locally; or when triaging a red CI test leg (timeouts, silent no-op interactions, initialization failures, port collisions, cache-staleness reds).
---

# Browser-track test engineering

Patterns for tests that drive real browsers or resident processes, where
every interaction races the environment and every failure is a timing
story until proven otherwise. Repo-specific authorities (story design,
testing strategy, acceptance contracts) remain authoritative — this skill
carries the portable patterns and points back.

## Signature first

Capture the failure signature before attributing a cause: the exact
assertion, the surrounding state (focus, class list, DOM snapshot, server
log), a reproduction command, and a run count. An attribution written
before the signature exists is a guess wearing evidence clothes. Keep
every red run's log archived with its run id — a rerun must never erase
the evidence it explains.

Deterministic means order or state, not timing: a failure that reproduces
every run the same way is a state leak or an ordering bug, not a race.
Timing and load explanations are the last resort and need their own
evidence (a load-correlated failure rate). Enumerate mechanism classes —
state leakage, ordering dependence, calibration, event routing, cache
staleness — and give each a discriminating check before picking one.

## Render race

An interaction that outruns the DOM it targets lands on a half-built
page: clicks die silently on detached nodes, enumerations count a
partial list, assertions read a placeholder. The failure signature is
 distinctive — zero assertion failures, "0 tests ran", or a count that
is wrong without an error.

Gate every interaction on the render it depends on:

- Enumerate or count only after the target is visibly rendered
  (`toBeVisible` on the first match), never `count()` straight after a
  click that opens a menu, popover, or panel.
- After each write step, a settle gate: wait for that step's observable
  effect before the next step, with the framework's default timeout —
  never a fixed sleep, never a raised budget.
- Before a test's first interaction, an awaited gate flushes the mount
  window: an unlanded commit from setup can insert itself into the click
  chain's event segments and silently strand it.
- Click targets are stable identity anchors re-queried each step — never
  content-derived nodes, never cached element references, never
  renderer-internal wrappers that a transaction rebuilds.

## Ports and resident processes

Probe-then-use port selection (`listen(0)`, close, then bind) is a
time-of-check-to-time-of-use window: on a shared or loaded host the port
is gone before the bind. Prefer `--port 0` where the service supports it
and read the actually bound value back from the state file the service
writes after listen. Cleanup ordering matters as much: restore pointers
to surviving state before deleting the state a reload restores from —
a reload into deleted storage never composes and burns a timeout that
reads like a product bug.

## Cold caches

A merge that changes the import graph stales per-package Vite/browser
caches; the first run then re-optimizes mid-suite and the reload kills
files mid-initialization — again with zero assertion failures, and the
red moves between legs as caches settle. Never rely on a human
remembering this: wire the warmup (or cache clear) as a hard
precondition of the lane itself, so a cold or stale cache is rebuilt
before the first test starts, deterministically.

## Red runs and reruns

One bounded rerun, only with the signature archived and read: it
separates intermittent (same input, different outcome) from
deterministic (same signature twice — a real defect or a real
environment constraint). Re-run-until-green without an archived
signature is quarantine wearing a retry costume; it also erases the
evidence the diagnosis needs.
