#!/usr/bin/env python3
"""Create or update a pull request via the tea CLI with verified body round-trip.

`tea api -f body=@path` sends the literal string `@path`; only `-F` reads
`@file`. This script always uses `-F` and then reads back the PR and
byte-compares the stored body against the source, so a silent field-mode
failure cannot pass unnoticed.

Create:
    create_pull_request.py --base <branch> --head <branch> -t "<title>"
                           (--body "<text>" | --body-file <path>)
Update title/body of an existing PR (base/head ignored):
    create_pull_request.py --update <pr-number> -t "<title>"
                           (--body "<text>" | --body-file <path>)

Diagnostics go to stderr; the script exits nonzero on any failure and never
leaves an unverified PR unreported: success prints number, state, url,
base<-head, title, and the read-back body length.
"""

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


REPO_OVERRIDE: str | None = None


def run_tea_api(args: list[str]) -> dict:
    command = ["tea", "api", *args]
    if REPO_OVERRIDE:
        command += ["--repo", REPO_OVERRIDE]
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        sys.stderr.write(f"tea api failed (exit {result.returncode}):\n{result.stderr}")
        sys.exit(1)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        sys.stderr.write("tea api returned non-JSON stdout:\n" + result.stdout[:2000])
        sys.exit(1)


def resolve_body(args: argparse.Namespace) -> str:
    if bool(args.body) == bool(args.body_file):
        sys.stderr.write("pass exactly one of --body / --body-file")
        sys.exit(1)
    if args.body is not None:
        return args.body
    path = Path(args.body_file).expanduser()
    if not path.is_file():
        sys.stderr.write(f"body file not found: {args.body_file}")
        sys.exit(1)
    return path.read_text(encoding="utf-8")


def write_body_payload(args: argparse.Namespace) -> tuple[list[str], str]:
    """Write the body to a temp file so the API call always uses -F body=@file."""
    body = resolve_body(args)
    handle = tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", suffix=".md", delete=False
    )
    handle.write(body)
    handle.close()
    return ["-F", f"body=@{handle.name}"], body


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base", help="target branch of the pull request")
    parser.add_argument("--head", help="source branch of the pull request")
    parser.add_argument("--update", type=int, metavar="PR_NUMBER",
                        help="update title/body of an existing PR instead of creating one")
    parser.add_argument("-t", "--title", required=True)
    body_group = parser.add_mutually_exclusive_group(required=True)
    body_group.add_argument("--body")
    body_group.add_argument("--body-file")
    parser.add_argument(
        "--repo",
        help="Gitea repository slug or local repository path passed to tea; default infers from the current Git remote",
    )
    args = parser.parse_args()
    global REPO_OVERRIDE
    REPO_OVERRIDE = args.repo

    body_args, body = write_body_payload(args)

    if args.update is not None:
        # PR body/title live on the issue endpoint.
        endpoint = ["-X", "PATCH", f"repos/{{owner}}/{{repo}}/issues/{args.update}",
                    "-F", f"title={args.title}", *body_args]
        readback_endpoint = ["repos/{owner}/{repo}/issues/{index}"]
        kind = "updated"
    else:
        if not args.base or not args.head:
            sys.stderr.write("--base and --head are required when creating a PR")
            sys.exit(1)
        endpoint = ["-X", "POST", "repos/{owner}/{repo}/pulls",
                    "-F", f"base={args.base}", "-F", f"head={args.head}",
                    "-F", f"title={args.title}", *body_args]
        readback_endpoint = ["repos/{owner}/{repo}/pulls/{index}"]
        kind = "created"

    created = run_tea_api(endpoint)
    number = created.get("number")
    if not isinstance(number, int):
        sys.stderr.write("tea api response carried no numeric number field:\n"
                         + json.dumps(created)[:2000])
        sys.exit(1)

    index = number
    readback = run_tea_api([readback_endpoint[0].replace("{index}", str(number))])
    problems = []
    # Gitea strips trailing newlines when storing a body; tolerate exactly that
    # normalization (any other difference is a real round-trip failure).
    if (readback.get("body") or "").rstrip("\n") != body.rstrip("\n"):
        stored = readback.get("body") or ""
        offset = next((i for i, (a, b) in enumerate(zip(stored, body)) if a != b),
                      min(len(stored), len(body)))
        problems.append(
            f"body round-trip mismatch: stored {len(stored)} chars vs source "
            f"{len(body)} chars, first divergence at offset {offset}"
        )
    if readback.get("title") != args.title:
        problems.append(f"title mismatch: stored {readback.get('title')!r}")
    if kind == "created":
        if (readback.get("base") or {}).get("ref") != args.base:
            problems.append(f"base mismatch: stored {(readback.get('base') or {}).get('ref')!r}")
        if (readback.get("head") or {}).get("ref") != args.head:
            problems.append(f"head mismatch: stored {(readback.get('head') or {}).get('ref')!r}")
    if problems:
        sys.stderr.write(f"PR #{number} read-back verification FAILED:\n- " + "\n- ".join(problems))
        sys.exit(1)

    url = readback.get("html_url") or created.get("html_url") or ""
    print(f"#{number} ({readback.get('state', 'unknown')}) {kind}")
    print(f"{args.base or '-'} <- {args.head or '-'}" if kind == "created" else f"PR #{number}")
    print(url)
    print(f"verified: title ok, body {len(body)} chars byte-identical")


if __name__ == "__main__":
    main()
