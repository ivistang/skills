# tea CLI reference

Load this before improvising a `tea` invocation: repository inference, output formats, and the traps below are load-bearing.

`tea` infers the repository from the current Git remote. When the working directory is not inside a clone of the target repository — e.g. a project home whose remote points at a docs repository — inference fails, so pass `--repo <local-repo-path-or-slug>` to the subcommand (`tea issues <n> --repo <owner>/<repo> -o json`, `tea api ... --repo <owner>/<repo>`).

## Everyday operations

- **Read an issue**: `tea issues <number> --comments -o yaml`. Drop `-o yaml` for the human view.
- **Read a raw body for round-trip editing**: `tea issues <n> -o json`, take `.body`, edit, write back with `tea issues edit <n> -d "<new body>"`. Never rebuild a body from `-o yaml`: the single-issue view degrades to a rendered view with fixed-width wraps and OSC 8 hyperlink escapes.
- **List issues**: `tea issues list --state open -o yaml`, `-L "label-a,label-b"` to filter by labels, `-k` for a keyword search.
- **Comment**: `tea comment <number> "<body>"`. Edit or delete a comment with `tea comments edit <comment-id> [<new body>]` / `tea comments rm <comment-id>`; comment ids come from `tea comments list <issue>` or `tea issues <n> --comments -o json`.
- **Apply / remove labels**: `tea issues edit <n> --add-labels "a,b"` / `--remove-labels "a,b"`; `--add-labels` wins when both are given. Flags differ per subcommand: `create` and `list` use `-L`, `edit` uses `--add-labels`.
- **Reopen**: `tea issues reopen <n>`.

## Traps

1. **Create success = exit code + stderr.** The new number is on the stdout line `# #<n> <title> (open)`; extract it with `grep -oE '# #[0-9]+'` or let `create_issue.py` do it. Never confirm a new issue with `list -k`: the search index lags, and a miss does not mean the create failed — read the issue by number.
2. **`create --milestone` can silently no-op.** Attach it with `tea issues edit <n> --milestone "<name>"` and read the milestone back.
3. **Quote titles containing backticks or `---` with single quotes**, or shell expansion eats them.
4. **`create`, `edit`, `comment`, and `close` render the whole issue on stdout.** Redirect to `/dev/null` when scripting; errors still go to stderr.
5. **Comment previews truncate.** `tea comments list` (including `-o json`) and `-o yaml` renderings cut bodies to roughly 64 characters, so a short or missing preview is not a failed comment. Read full bodies from `tea issues <n> --comments -o json` `.comments`; `tea api repos/{owner}/{repo}/issues/<n>/comments` is the fallback.
6. **JSON field shapes.** In list output the primary key is `.index`, not `.number` (`.number` is null there); `head` and `base` are plain strings; an issue read without `--comments` carries an empty comment array.
7. **`-f body=@path` sends the literal path string.** Only `-F` makes `@file` read the file — pass an issue or PR body through `-F body=@<path>`. Prefer `scripts/create_pull_request.py`, which always uses `-F` and byte-verifies the stored body against the source.

## tea api fallback

When the CLI and the server API disagree, `tea api` carries the configured authentication and expands the `{owner}`/`{repo}` placeholders. Use it instead of bare `curl` or hand-reading tokens:

```bash
tea api -X POST repos/{owner}/{repo}/issues -F title="..." -F body=@body.md
tea api -X PUT repos/{owner}/{repo}/issues/<n>/labels -F 'labels=["a","b"]'
```

Field rules are in `tea api --help`: `-f` sends strings, `-F` typed values, values starting with `[` or `{` parse as JSON, and `@file` / `@-` read the value from a file or stdin.

## CI runs

List recent runs with an explicit window — `tea actions runs list --since 1h -o simple`; a default window can be stale. Inspect one with `tea actions runs view <id>` for status, conclusion, and jobs. To discover and poll a run automatically, use `scripts/actions_run_watch.py` as documented in `SKILL.md`.
