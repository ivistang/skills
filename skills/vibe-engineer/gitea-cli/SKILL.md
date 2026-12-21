---
name: gitea-cli
description: Gitea issues, pull requests, and Actions via the tea CLI. Use for Gitea issue and PR operations, resolving shared issue/PR numbers, debugging tea output, or checking CI run status.
---

# Gitea CLI

Gitea issues are external issue reports, change sources, deferred bugs, and trivial-fix references; pull requests and Actions also live on Gitea.

Use the configured `tea` login for every operation. `tea` infers the repository from the current Git remote, so run it from inside a code clone/worktree; from project home pass `--repo repos/<pair-name>` (or the Gitea slug) to scripts or `tea` subcommands.

Resolve `<skill-dir>` as the absolute directory containing this `SKILL.md`; run the scripts with `python3 -B`. Every script accepts `--repo <path-or-slug>` and forwards it to `tea`. Scripts print English diagnostics to stderr and exit nonzero on failure.

## Scripts

**Create an issue** — validates arguments, extracts the number, and reads back body, title, labels, and milestone:

```bash
python3 -B <skill-dir>/scripts/create_issue.py -t "<title>" (-d "<body>" | --body-file <path>) [-L "label-a,label-b"] [--milestone "<name>"] [--repo <path-or-slug>]
```

The script attaches the milestone through a follow-up `edit` and reads it back. Missing labels are retried once with `--add-labels`, then the script exits nonzero listing them.

**Close an issue** — the issue close discipline as one ordered operation:

```bash
python3 -B <skill-dir>/scripts/close_issue.py <number> (-c "<closing note>" | --comment-file <path>) [--repo <path-or-slug>]
```

In order: flip every `- [ ]` in the raw body to `- [x]` and verify none remain, post the closing note, close the issue, and read back `state: closed`. If any `- [ ]` remains after the body update, the script stops before closing. An already-closed issue is an error.

**Read comments in full** — untruncated bodies, unlike list previews:

```bash
python3 -B <skill-dir>/scripts/read_comments.py <number> [--id <comment-id>] [--body-only] [--repo <path-or-slug>]
```

`--id` selects one comment; a missing id exits nonzero. `--body-only` prints just bodies for piping. An issue with no comments exits 0 with a note on stderr.

**Create or update a pull request** — posts via `tea api` with `-F body=@file`, then reads back and byte-verifies title, base/head, and body (tolerating Gitea's trailing-newline storage normalization). On read-back mismatch it exits nonzero with the divergence point; the mutation is already applied, so re-run the corrected command to repair:

```bash
python3 -B <skill-dir>/scripts/create_pull_request.py --base <branch> --head <branch> -t "<title>" (--body "<text>" | --body-file <path>) [--repo <path-or-slug>]
python3 -B <skill-dir>/scripts/create_pull_request.py --update <pr-number> -t "<title>" (--body "<text>" | --body-file <path>) [--repo <path-or-slug>]
```

PR body/title live on the issue endpoint; base/head only exist at create time.

**Watch an Actions run** — discover a run by exact full Head SHA (or validate an explicit run ID), poll within bounds, and print the final simple view including jobs:

```bash
python3 -B <skill-dir>/scripts/actions_run_watch.py <commit-sha> [run-id] \
  [--branch <branch>] [--event <event>] [--since 24h] [--limit 30] \
  [--attempts 30] [--poll-seconds 60] [--repo <path-or-slug>]
```

SHA mismatch, no discovered run, failed conclusion, or timeout all exit nonzero. The script reads only root-level capitalized YAML `Status:` / `Conclusion:` fields, so it does not misread nested job fields or non-JSON-prefixed `runs view -o json` output.

## Gitea body and identity conventions

- **Cross-reference issues by number** — always `#<n>`; position is not identity.
- **PRs as a request surface: no.** Gitea shares one number space across issues and PRs, so resolve a bare `#<n>` with `tea pulls <n>` first and fall back to `tea issues <n>`.

## References

- [reference/TEA-CLI.md](reference/TEA-CLI.md) — everyday commands, raw-body round-trip, tea traps, the `tea api` fallback, and direct CI run listing. Load it before improvising a `tea` invocation.
