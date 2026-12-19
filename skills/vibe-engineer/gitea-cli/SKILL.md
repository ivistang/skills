---
name: gitea-cli
description: Gitea issue, pull request, and Actions operations via the tea CLI for this repository. Use when creating, reading, commenting on, labeling, closing, or reopening issues, publishing a generic issue-tracker ticket plan, resolving shared issue/PR numbers, creating or updating PRs, debugging tea output, or checking CI run status.
---

# Gitea CLI

Issues and execution records live as Gitea issues on this repository's tracker. Use the configured `tea` login for every operation, run it from inside the clone (it infers the repository from the current Git remote), and keep ticket-body files at absolute paths.

Read the `issue-tracker` skill for provider-neutral label semantics, the generic ticket plan and graph, and comment/evidence/close conventions. This skill owns Gitea transport, native label mapping, body encoding, issue/PR number resolution, PR operations, and Actions access.

Resolve `<skill-dir>` as the absolute directory containing this `SKILL.md`; run the scripts with `python3 -I`. They print English diagnostics to stderr and exit nonzero on failure.

## Scripts

**Create an issue** — argument validation, number extraction, and read-back of body, title, labels, and milestone:

```bash
python3 -I <skill-dir>/scripts/create_issue.py -t "<title>" (-d "<body>" | --body-file <path>) [-L "label-a,label-b"] [--milestone "<name>"]
```

The milestone is attached through a follow-up `edit` because a create-time milestone can silently no-op. Missing labels are retried once with `--add-labels`, then the script exits nonzero listing them. Success prints the number, title, labels, and URL.

**Close an issue** — the issue-tracker close discipline as one ordered operation:

```bash
python3 -I <skill-dir>/scripts/close_issue.py <number> (-c "<closing note>" | --comment-file <path>)
```

In order: flip every `- [ ]` in the raw body to `- [x]` and verify none remain, post the closing note, close the issue, read back `state: closed`, and print the flipped count and final state. If any `- [ ]` remains after the body update, the script stops before closing. An already-closed issue is an error.

**Read comments in full** — untruncated bodies, unlike list previews:

```bash
python3 -I <skill-dir>/scripts/read_comments.py <number> [--id <comment-id>] [--body-only]
```

`--id` selects one comment; a missing id exits nonzero. `--body-only` prints just bodies for piping. An issue with no comments exits 0 with a note on stderr.

**Publish or verify a generic ticket plan** — adapt the issue-tracker coordination/implementation graph to Gitea issues in dependency order, resolve real `#<n>` references, and check the published graph:

```bash
python3 -I <skill-dir>/scripts/publish_spec_tickets.py --plan <plan.toml|plan.json> [--dry-run]
python3 -I <skill-dir>/scripts/publish_spec_tickets.py --verify <spec-number>
```

The input is the generic TOML plan owned by `issue-tracker`; a `.json` file with the same fields is accepted too, and the file type follows the extension. Keys, labels, graph rules, and optional overrides keep their generic meanings. This adapter maps logical types, categories, and states to same-named native labels and plan keys to Gitea numbers. Ticket bodies omit `Parent`, `Blocked by`, and `Implementation tickets`; the script generates those Gitea sections from the graph.

The script validates keys, cycles, blockers, labels, and reserved headings before creating anything. `--dry-run` prints the dependency order without calling `tea`. Publishing creates the spec ticket first, children in dependency order, fills the checklist with real numbers, and verifies labels, parent, blockers, titles, and checklist order. On failure after creation it prints the created numbers and remaining keys and does not close or delete anything. `--verify` checks an existing spec-rooted graph without mutating it. Success prints the spec number, the key-to-number mapping, and the verification line.

**Sync implementation blockers from a Vibe triage export** — consume `vibe_state.py triage-export` output and decide by candidate type: only filed current candidates get their `## Blocked by` section rewritten with the blockers' real issue numbers, and only once every blocker is filed (`waiting`); pending, deferred, wontfix, and unfiled candidates are skipped and keep their dependencies in the ledger. An unchanged section is not re-edited, the rest of the raw body is preserved, blocker issues are verified to exist, and the stored body is read back modulo Gitea's trailing-newline stripping:

```bash
python3 -I <skill-dir>/scripts/update_issue_blockers.py --export <export.json|-> [--dry-run]
```

**Create or update a pull request** — posts via `tea api` with `-F body=@file` (the only field mode that reads files; `-f body=@path` sends the literal path string — this exact failure once shipped a PR whose body was a file path), then reads back and byte-verifies title, base/head, and body (tolerating Gitea's trailing-newline storage normalization) before reporting success. On read-back mismatch it exits nonzero with the divergence point; the mutation is already applied, so re-run the corrected command to repair:

```bash
python3 -I <skill-dir>/scripts/create_pull_request.py --base <branch> --head <branch> -t "<title>" (--body "<text>" | --body-file <abs/path>)
python3 -I <skill-dir>/scripts/create_pull_request.py --update <pr-number> -t "<title>" (--body "<text>" | --body-file <abs/path>)
```

Success prints number, state, url, base<-head, and the verified body length. PR body/title live on the issue endpoint; base/head only exist at create time.

**Watch an Actions run** — discover a run by exact full Head SHA (or validate an explicit run ID), poll within bounds, and print the final simple view including jobs:

```bash
python3 -I <skill-dir>/scripts/actions_run_watch.py <commit-sha> [run-id] \
  [--branch <branch>] [--event <event>] [--since 24h] [--limit 30] \
  [--attempts 30] [--poll-seconds 60]
```

SHA mismatch, no discovered run, failed conclusion, or timeout all exit nonzero. The script reads only root-level capitalized YAML `Status:` / `Conclusion:` fields, so it does not misread nested job fields or non-JSON-prefixed `runs view -o json` output. Do not copy shell polling templates; list and inspect runs directly with the `tea` commands in [reference/TEA-CLI.md](reference/TEA-CLI.md).

## Native labels

Generic type, category, and triage-state strings map unchanged to native Gitea labels. Pass comma-separated labels through `-L`; use `--add-labels` for the create-script retry when a label is missing. The graph publisher applies `spec` or `impl` plus the plan's category and state to each created issue.

## Gitea body and identity conventions

- **Parent** — a child body opens with `## Parent` and one `- #<parent>` line; Gitea has no sub-issues.
- **Blocked by** — a body ends with `## Blocked by`, one `- #<n>` per blocker (`- <why> #<n>` when the reason matters). Use `- None (can start immediately)` when there are no blockers. Create blockers first and write their real numbers; dependency numbers are never pre-written or positional. For a generic plan, use keys and let `publish_spec_tickets.py` resolve the numbers.
- **Implementation tickets** — the coordination body ends with an ordered checklist of `- [ ] #<n> <title> — <ready immediately|blocked by ...>` entries. `publish_spec_tickets.py` generates and verifies this checklist in dependency order.
- **Cross-reference by number** — always `#<n>`, never "ticket N". Creation order and checklist order drift, and position is not identity.
- **PRs as a request surface: no.** The `triage` skill reads this flag. Gitea shares one number space across issues and PRs, so resolve a bare `#<n>` with `tea pulls <n>` first and fall back to `tea issues <n>`.

The `issue-tracker` skill owns coordination/implementation graph semantics and the generic plan; `to-tickets` owns slicing and body templates; `implement-spec` owns pre-PR implementation entry and execution records; `rework-spec` owns open-PR rework records.

## References

- [reference/TEA-CLI.md](reference/TEA-CLI.md) — everyday commands, raw-body round-trip, tea traps, the `tea api` fallback, and direct CI run listing. Load it before improvising a `tea` invocation.
- [issue-tracker label vocabulary](../issue-tracker/reference/ISSUE-LABEL.md) — the generic type and triage label pool whose strings map to native labels. Load it whenever labels are involved.

## When a skill says "publish to the issue tracker"

Create a single issue with `create_issue.py` above. For a generic coordination/implementation ticket plan, use `publish_spec_tickets.py --plan` and then its `--verify` operation as needed.

## When a skill says "fetch the relevant ticket"

Read the issue by number and take full comment text with `read_comments.py`. The read recipe is in [reference/TEA-CLI.md](reference/TEA-CLI.md).
