# Implement stage

Use this reference when `state.md` has `stage: implement`.

At entry, load `ticket-tracker`, `disposition`, and `implement-spec`; load `interview` for ambiguous feedback and `spec-change` for contract revisions.

Implement is one loop: determine approved scope, plan and publish its ticket graph, execute that graph with `implement-spec`, and handle the result. The first and later iterations differ only in how their scope is obtained.

When a failure class recurs or before repeating a known failure, follow [LESSONS.md](LESSONS.md): consult the current effort's lessons (`lesson-list`) and runbook lessons (`lessons` QMD collection via `project-docs`, or `rg runbook/lessons/`), and record recurring failure classes with `vibe_state.py lesson-add`. Recording and consulting never edit product code, specs, check gates, standards sections, or runbook lessons. Pending lessons carry to `retro`, which alone resolves and persists them.

## Rounds

- **Round 0** takes its scope from the change contract.
- **Round N ≥ 1** takes its scope from feedback that has been collected and disposed into current candidates.

Each iteration publishes one coordination ticket `spec--implement-<N>` under `changes/<change>/tickets/`.

A round is not a stage transition. Only publishing a new coordination ticket and recording it with `set --round` advances the round; execution results and monitoring never increment it. Entry, transition conditions, and the implement lock are in [TRANSITIONS.md](TRANSITIONS.md).

## Iteration

1. **Determine approved scope.** For round 0, use the formalized change contract. For a later round, register each new request or feedback item with `candidate-intake`:

   ```bash
   python3 -B <skill-base-dir>/scripts/vibe_state.py candidate-intake --change <change> \
     --requirement "<one-line request or feedback>" [--issue <number> ...]
   ```

   Use `interview` for ambiguous feedback before registering its confirmed restatement. Collection ends only after the agent restates all registered items and the user confirms the collection is complete. Evaluate every pending candidate with `disposition` and record its outcome, category, evidence, reason, impact, and exit with `candidate-record` or `candidate-update`. A current candidate keeps `exit: none` until its ticket is published; deferred/refused exits use `--exit-issue`, `--exit-idea`, or `--exit-out-of-scope`. End when round 0's contract scope is named, or every pending candidate has a user-confirmed disposition and the candidates selected for this iteration are named.

2. **Plan the ticket graph.** Use `ticket-tracker` planning on the approved scope. Every graph has one coordination ticket `spec--implement-<N>` plus its implementation tickets; the skill owns vertical slicing, blocking edges, the plan, and user approval of the breakdown. For a later round, every candidate selected for this iteration must be covered and no deferred or wontfix candidate may enter the graph. End when the user approves a graph that accounts for every in-scope item.

3. **Publish and record the graph.** Run `ticket-tracker apply-plan --change <change> --round <N> --plan <plan.toml>`. For a later round, record each selected current candidate's published ticket exit with `candidate-update --exit-ticket`, then present all candidates before dispatch: one line per candidate via `candidate-list`, appending each current candidate's published ticket status from `ticket-tracker show` without copying it into the registry. Record the round with `set --change <change> --round <N> --pointer orchestration_record=progress/vibe/<effort-id>/orchestration-round-<NN>/progress.md` (`show` prints the effort id; round N is zero-padded to two digits). End when the graph is published, the round is recorded, and every selected current candidate has a `ticket:` exit and has had its status presented.

4. **Execute the published graph.** Record the generic execution action before handoff:

   ```bash
   python3 -B <skill-base-dir>/scripts/vibe_state.py set --change <change> \
     --next "execute round <N> through implement-spec; evidence on spec--implement-<N>"
   ```

   Hand the coordination ticket, readable change contract, approved graph, and user decisions to `implement-spec`. It handles ticket proof, reviews, integration, branch push, and local execution evidence. End when it returns `completed`, `attention-required`, or `blocked` with ticket outcomes, last/final SHA, pushed branch state, and durable evidence pointers.

5. **Map the result to Vibe state.** Report ticket outcomes and the pushed branch state to the user, then record the scheduling outcome:
   - For `completed`, wait for user review:

     ```bash
     python3 -B <skill-base-dir>/scripts/vibe_state.py set --change <change> \
       --next "round <N> <full-sha>: await user review" \
       --waiting-event round-ready-for-review --waiting-reason "round <N> completed on <full-sha>; await user review"
     ```

     New feedback starts the next iteration; if the user confirms no further round is needed, ask for approval to move to `integrating` (PR body finalization, ready conversion, and merge belong there; the WIP placeholder PR and per-round PR comments already exist from the implement stage).
   - For `attention-required`, stop for the user decision carried by the result:

     ```bash
     python3 -B <skill-base-dir>/scripts/vibe_state.py set --change <change> \
       --next "round <N> <last-sha>: attention required; evidence on spec--implement-<N>" \
       --waiting-event user-decision-required --waiting-reason "<attention-reason>; evidence on spec--implement-<N>"
     ```
   - For `blocked`, record `status: blocked` and a concrete resume action in `next` using the result's blocker and evidence.

   End when `state.md` `next`, status, waiting state, and any approved transition match the chosen outcome.

## Rules

- **New scope unconfirmed opens no ticket and dispatches no work.** Defects in already approved work are not new scope: fix them inside the current graph under `implement-spec`.
- **Mid-round new feedback enters the next iteration's collection** without interrupting tickets confirmed for the current graph.
- **Candidates and tickets are not 1:1.** One ticket may cover several candidates, and one candidate may require several tickets.
- **Contract drift stays inside `implement`.** If a `current` candidate changes a requirement or design, keep the effort in `implement`, obtain user approval, and revise the change contract with `spec-change` before `ticket-tracker` planning. Otherwise the iteration does not modify the change; the delta lives in the round coordination ticket and its tickets.

## Gates

- **Round close:** every encountered finding that was not executed during the round is registered as a candidate before the round closes.
- **Leaving implement:** meets the `implement → integrating` gate in [TRANSITIONS.md](TRANSITIONS.md#stage-gates).
