# Vibe Mode transitions

```text
change → implement → integrating → retro → done
```

Stage references define the current stage's internal steps and completion conditions. This document defines stage changes, their gates, and the implement lock.

Every stage change requires explicit user approval. Present the outcome and ask for approval first; only after approval run `set --change <change> --stage <next> --confirm-transition` (`--confirm-done` for `retro → done`). Re-entering the same stage iterates on the existing change.

## Stage transitions

Stage changes follow the forward edges of the graph, except `implement → change` under the round-0 rule. Change-stage loops and gates live in [SPEC-INTERVIEW.md](SPEC-INTERVIEW.md).

- `change → implement`: only after the formalized change exit in [SPEC-INTERVIEW.md](SPEC-INTERVIEW.md) is met and the user explicitly approves starting. Entry sets `round` to `0`.
- `implement → change`: allowed only in round 0, before any round coordination ticket `spec--implement-<K>` is published, and only when the breakdown exposes a missing, contradictory, or changed requirement or design contract. Publishing `spec--implement-0` starts the implement lock: the change stays in `implement` until it moves forward to `integrating`, and contract drift stays inside `implement` under [IMPLEMENT.md](IMPLEMENT.md#rules).

## Stage gates

- `implement → integrating`: the user confirms no new round is needed and the change is ready; durable local final-review and final-freshness evidence exists on the exact delivered HEAD, and that HEAD is pushed; no candidate is `pending`, every `deferred` candidate has an exit, and every `current` candidate has a ticket exit. The script enforces the candidate gates.
- `integrating → retro`: the PR is merged; actual-main verification, archive commit, source issue disposition, retention, and cleanup are reported.
- `retro → done`: no retro candidate and no lesson are pending, the runbook lesson check passes, and the user confirms with `--confirm-done`. The script enforces all three.

## Interruptions

A session may stop in any active stage. Record an interruption with:

```bash
vibe_state.py set --change <change> --status interrupted --interrupt "<reason>"
```

A stop for a user decision runs `vibe_state.py set --change <change> --waiting-event <event> --waiting-reason "<text>"`, where `<event>` is `user-decision-required`, `round-ready-for-review`, or `post-merge-attention-required`. Waiting-event semantics and webhook rules are in [STATE.md](STATE.md).
