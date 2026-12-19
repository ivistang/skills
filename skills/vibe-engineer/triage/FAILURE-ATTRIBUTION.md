# Failure Attribution

How to verify a failing-test claim before writing any attribution into a
ticket or brief. Born from real churn: two tickets were filed as
"load-sensitive races", and both turned out to be deterministic state
leaks — one leaked modifier key, one persisted UI preference.

## Signature before attribution

Capture the failure signature first: the exact assertion that fails, the
state around it (focus, class list, network log), and a reproduction
command with a run count. An attribution written before the signature
exists is a guess wearing evidence clothes. A shorthand name ("the
shell-compose one") is not a signature — resolve it to a criterion/test
id and quote the error line.

## Deterministic means order or state, not timing

A failure that reproduces on every run with the same signature is not a
race. Races scatter. When the same test fails the same way repeatedly,
hypothesize in this order:

1. **Cross-file state leakage**: what did the tests that run before it
   leave behind — a held modifier key, a persisted preference, a storage
   entry, a changed fixture? Shared browser contexts and serial workers
   carry state across files by design.
2. **Ordering dependence**: which file/test order triggers it, and what
   does the runner's scheduler (duration caching, worker assignment)
   do to that order between cold and warm runs?
3. **Environment drift** last: binding, viewport, clock.

Timing and load explanations are the last resort, and they need their
own evidence (a load-correlated failure rate, a measured budget breach).

## Enumerate mechanism classes, pin each with a probe

"Race" is a pattern, not a cause. Candidate causes live in different
classes; enumerate across classes and give each one a discriminating
check — an observation whose result refutes or confirms that class alone:

- state leakage → log the leaked state at the failure site
- calibration → compare the gate budget against measured quiet/load runs
- event routing → check browser-level vs frame-local focus
- occlusion → distinguish "hidden by display:none" from "intercepted"
- latency → read the network log timings, not the timeout alone

## Unresolved attribution stays out of the brief

The brief is the contract an agent executes. If the mechanism is not
confirmed, the brief says: capture the signature first, fix per the
confirmed mechanism, and lists candidate classes without picking one.
A brief that names the wrong mechanism sends the agent to rebuild the
harness when the fix is one missing `{/Control}`.
