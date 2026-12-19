# Rework stage

Use this reference when `state.md` has `stage: rework`.

1. Start from the first pushed PR and the durable implementation handoff, including the exact inherited triage issue IDs or explicit empty handoff. Read `workflow/vibe/REWORK.md` when it exists and pass its pointer through Rework orchestration for repository-specific ticket and PR operations.

2. **Register candidates without creating a barrier.** Batch-register new requirement summaries and inherited triage issues whenever they arrive. Each receives a stable candidate ID and starts as `pending`; raw requirements may have no issue, while existing tickets keep their number:

   ```bash
   python3 -I <skill-base-dir>/scripts/vibe_state.py triage-intake \
     --change <change> \
     [--requirement "<one-sentence requirement>" ...] \
     [--issue <existing-triage-issue-number> ...]
   ```

   Intake is only registration. It never requires other candidates to finish triage or implementation.

3. **Triage one candidate while other loops continue.** Choose one `pending` candidate and call `triage` once. Record its first outcome with `triage-record`; use `--blocked-by` only for current work and name other candidate IDs whose implementation must merge first:

   ```bash
   python3 -I <skill-base-dir>/scripts/vibe_state.py triage-record \
     --change <change> --id <candidate-id> \
     --disposition <current|deferred|wontfix> \
     [--issue <number>] [--blocked-by <c2,c3|none>] \
     [--summary "<refined one-sentence summary>"]
   ```

   Deferred and wontfix close their small loops without implementation. Existing issue links are preserved automatically. The script rejects unknown blockers, self-dependencies, cycles, and dependencies on deferred/wontfix candidates. `triage-record` refuses an already decided candidate; revise one afterwards only through `triage-update`.

4. **Make each current candidate executable, then start its small implement loop without waiting for unrelated candidates.** For an unfiled current requirement, file its implementation ticket after the decision and link the issue with `triage-update`. Then export the ledger with `triage-export` and hand it to the repository blocker-sync operation in `gitea-cli` (see `workflow/vibe/REWORK.md`). That script judges by candidate type: only filed current candidates receive a ticket `## Blocked by` section, and only once every blocker is filed. Unfiled requirements and deferred/wontfix candidates keep their dependencies in the ledger alone. The sync is idempotent; re-run it after any `triage-update` that changes issues or blockers.

   ```bash
   python3 -I <skill-base-dir>/scripts/vibe_state.py triage-update \
     --change <change> --id <candidate-id> \
     [--disposition <current|deferred|wontfix>] [--issue <number>] \
     [--blocked-by <c2,c3|none>] [--summary "<refined one-sentence summary>"]
   python3 -I <skill-base-dir>/scripts/vibe_state.py triage-export \
     --change <change> [--id <candidate-id>]
   ```

   Hand every filed current candidate to `rework-spec` as soon as its own contract, issue, and blockers are known. It runs TDD → fresh review → serial merge → merged-tree verification for that candidate. Its implementation must not pause triage of the next pending candidate. Independent small loops may run in parallel within the user-selected cap; shared writers serialize and mergers remain strictly serial. A candidate starts only after its blockers have green Merge verification.

5. **Close the integrated round only after all active small loops finish.** When no candidate remains `pending`, every current candidate has a filed issue and green proof, and the user confirms there are no new issues, let `rework-spec` run incremental final review and ready/push. New input creates another candidate and small loop rather than reopening a global batch phase.

6. Keep `state.md` limited to effort state, pointers, and history. Keep the candidate ledger in `progress/vibe/<effort-id>/triage-record.md` and implementation proof in ticket records plus `progress/vibe/<effort-id>/orchestration/rework/`. Use `triage-list --change <change> [--disposition pending|current|deferred|wontfix]` to inspect candidates; record updates are locked and atomic across parallel loops.

The stage remains active through candidate intake, sequential per-candidate triage, parallel implementation loops, server-check failures, and fix PRs. It completes only when every small loop is closed, all current proof passes, and the user confirms the merge. Record the merge commit and request approval for `integrating`; archive, post-merge monitoring, retention, and cleanup are not Rework work.
