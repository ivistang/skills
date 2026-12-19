# Lesson hooks and guard actions

Lessons are captured through a lightweight hook and encoded later through an explicit guard action. Recording a lesson never edits product code, `verifier/`, or spec artifacts, and never blocks a stage transition.

## Hook: record only

Trigger a hook when a failure class emerges, such as review rejection, rework, CI/acceptance red, an interruption caused by drift, an archive conflict, or a repeated user correction. Do not run a hook for routine task progress, one-off implementation bugs, preferences, or speculative improvements.

A lesson is recordable only when all of these hold:

1. **At least two independent occurrences**, each with its own evidence pointer (different ticket comments, CI outputs, commits, review findings). Repeated descriptions of one event do not count.
2. **A failure class stated independently of the current change** — one sentence that would still make sense on another change.
3. **Worth encoding as a rule**: it has a clear expected observation and a plausible home as a current-repository-state guard or rule document, with a cost justified by recurrence and impact.
4. **Not already covered** by an existing verifier/rule document. If covered, handle it as a defect or maintain that verifier instead.

A first occurrence stays a normal ticket/defect record; there is no first-occurrence candidate pool. At the second occurrence, record both evidence pointers together with:

```bash
vibe_state.py lesson-add --change <change> \
  --title "<failure class>" \
  --candidate guard|rule \
  --occurrence "<evidence pointer 1>" \
  --occurrence "<evidence pointer 2>"
```

Lessons arise from implementation onward (review, CI, interruption, archive, and retro evidence) and are stored per effort; a split successor effort does not inherit the parent's lessons. The hook merges into an existing pending lesson with the same failure class instead of creating a duplicate, and appends new evidence. Caps are enforced by the script:

- at most 3 pending lessons per effort;
- at most 5 pending lessons across all tracked efforts.

The caps are tunable local policy budgets, not measured recurrence rates. When the cap is reached, no new lesson is recorded until one pending lesson is resolved. Commands resolve the effort from `--change <change>`; lesson data lives in `progress/vibe/<effort-id>/lessons.json`.

## Guard action: encode or dismiss

A guard action is explicit, not an automatic consequence of a hook. Trigger it when the user selects a pending lesson or when the implement-close/archive check reviews pending lessons. Invoke `repo-verifier` as the owner:

1. Decide the structural form: a current-repository-state guard script or a rule document, following `repo-verifier`'s adding/maintaining references.
2. Add or update the verifier, wire it into the surface entrypoint and scan surfaces, and update every affected index.
3. Prove it goes red on a deliberate violation and restore the baseline; record the evidence.
4. Resolve the lesson with one terminal outcome:

```bash
vibe_state.py lesson-resolve --change <change> --id <id> \
  --status encoded|dismissed|handed-off \
  --resolution "<verifier path+commit | reason | ticket number>"
```

A guard action that changes repository files must follow the normal review and merge flow: while `implement` is active, route it through the current ticket/rework/PR; when out of scope, create a new ticket/change. Never edit verifier code directly after archive close. Before `implement → archive`, every pending lesson for the change must be resolved or the user must explicitly defer it as `handed-off` with a ticket/change pointer.

## Retro

`retro` is the top-level final workflow stage after `archive`; `repo-verifier` is a guard-action destination it may invoke, not a stage. Retro itself only reports candidates; Vibe Mode records them, applies authorized modifications, and resolves them. A lesson-worthy retro candidate is recorded through this same `lesson-add` ledger by the workflow and follows the caps and admission rules above; there is no parallel retro lesson store.
