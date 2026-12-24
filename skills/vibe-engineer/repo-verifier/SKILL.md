---
name: repo-verifier
description: Route a repository check or lesson to an existing quality gate (lint/stylelint config, tsconfig, package.json recipes, husky hooks, test layers) or in-place standards. Use when encoding a retro lesson, adding or relocating a repository check, or deciding where a rule belongs.
---

# Repository checks: route to existing gates

A **check** is one automated rule; its **gate** is an existing command or hook that runs it automatically. Place checks in the native config or root recipe that owns them, and place non-mechanical rules directly in the owning standards section.

## Steps

1. **Survey existing ownership.** Read `.oxlintrc.jsonc` (rules and `overrides`), `stylelint.config.js`, `tsconfig*.json`, root `package.json` (`scripts` and `lint-staged`), `.husky/`, and `CODING_STANDARDS.md` section headings. Done when you can name the existing config, recipe, or section that will own this rule, or state that none covers it. Reuse or extend an existing rule instead of adding a second checker for the same contract.
2. **Split judgment from deterministic checks.** If judging pass/fail requires human or model judgment (visual quality, contract trade-offs, evidence sufficiency), edit the owning section of `CODING_STANDARDS.md` in place — or the owning domain/development doc for topic-specific facts — and stop: write the rule and its expected observation there, without pointer-only summary docs or scripts. Otherwise go to step 3.
3. **Route to the first matching gate below.** Prefer config over custom code, single-file lint rules over cross-file walks, and automatic file discovery over explicit file lists. Done when the chosen gate runs from a command that already executes at a defined trigger.
4. **Wire and verify.** Register the check in that config or recipe and run the owning command until it passes on the clean repo (for glue scripts, also run the one-time violation check below). Done when every item in the completion bar holds.

## Gate map (first match wins)

How Shoal's gates actually run (see `DEVELOPMENT.md` for the authoritative layering):

- **pre-commit** runs `lint-staged` (staged files only, seconds-fast).
- **pre-push** runs `ci:push` (`fmt:check`, `lint`, `typecheck`) for paths outside `PUSH_PATHS_IGNORE` in `scripts/pre-push/push-gate.ts`; this is the mechanical merge blocker.
- **Merged-tree gates** run `pnpm test` (unit then regression e2e) locally around merges; `pnpm run ci` (typecheck + unit) is the fast full check, and pre-push runs no tests.
- **Server workflow** `.gitea/workflows/ci.yaml` is a daily scheduled health check plus manual dispatch, not a PR-blocking gate. Keep hook and check commands in root `package.json` recipes so hooks and local gates share one entry instead of duplicating command lists in YAML.

| Gate (home of the rule) | Fits which checks | Automatic trigger | Notes |
|---|---|---|---|
| `.oxlintrc.jsonc` (`rules`, `overrides`) | Import direction, banned cross-package relative paths, banned package self-name/alias/virtual imports, banned globals or properties (`.oxlintrc.jsonc` supports `no-restricted-imports`, `no-restricted-exports`, `no-restricted-globals`, `no-restricted-properties`) | `pnpm lint` → pre-commit (staged) and pre-push `ci:push` (whole tree) | `overrides` scope rules per directory (`files`). Do not restate the same import rule in a script. |
| `stylelint.config.js` (+ root CSS lint recipe) | CSS cascade layers, custom-property namespaces, selector/property hygiene | Wire `stylelint` into root `lint` (or `ci:push`) so it runs in pre-push | Prefer standard stylelint rules or a small plugin rule over a wrapper script; if `stylelint` is not yet in a root recipe, adding it there is part of routing the CSS check. |
| `package.json` / pnpm workspace config | Dependency direction and peer version constraints declarable to the package manager | Install/resolution errors, `pnpm typecheck` | Let package resolution reject invalid edges before writing a manifest scanner. |
| `tsconfig*.json` (`include`, `paths`, references) | Module resolution coverage, type-check program inclusion | `pnpm typecheck` → pre-push `ci:push` | Use `include` globs over manual `files` enumerations. |
| Custom AST plugin (oxlint `jsPlugins` or stylelint plugin) | Single-file AST patterns not expressible by the built-in `no-restricted-*` rules | The matching `lint` command | Oxlint `jsPlugins` is marked alpha, though a local plugin works with the object form `{ "name": "shoal", "specifier": "./scripts/lint/<rule>.ts" }` (see `scripts/lint/ticket-reference.ts`); keep plugins small and dependency-free. |
| Existing test layer (`src/**/*.test.{ts,tsx}` Vitest unit/jsdom, `apps/web/tests/e2e/**/*.e2e.ts` regression chains) | Behavior contracts, round-trips, state machines, public export behavior, key user chains | `pnpm run test:unit` and `pnpm run test:e2e` in merged-tree gates | Pick one authoritative owner layer per `CODING_STANDARDS.md` "Testing"; put tests beside their seam. Test behavior, not source text. |
| Glue script in `scripts/verification/` wired into a root recipe | Cross-file graph / whole-repo closure checks that native lint rules cannot express (e.g. transitive React purity of a pure entry) | Add to an existing recipe such as `lint` (`oxlint ... && node scripts/verification/<topic>.ts`) so pre-push `ci:push` runs it | Lives under `scripts/verification/` to keep checks separate from operational tools in `scripts/`; must run in seconds on the whole repo and follow the glue script rules below. |
| `lint-staged` entry in `package.json` | Read-only checks meaningful per staged file that fit the pre-commit budget | `pnpm exec lint-staged` on pre-commit | Pass staged files via arguments; keep pre-commit seconds-fast and free of typecheck/build. |
| `.husky/pre-push` / existing hook script | Rules about git push scope itself (e.g. push-path exemption) | Hook execution on `git push` | Thin wrapper calling root recipes; non-trivial logic moves into tested product modules or delegated tool checks under the glue script rules below. |
| Scratch probe (`.scratch/**/tests/`) | One-off proof of a change's spec scenario, not a permanent repo invariant | Explicitly via `node scripts/scratch-tests.ts` during development | Lifecycle and graduation follow `DEVELOPMENT.md` and `tdd`; probes do not enter permanent gates. |

## Glue script rules

Apply when a check lands as a script in `scripts/verification/`:

- **One wiring point.** Reference it directly in a root `package.json` recipe (or hook). Config and recipes are the registry: no parallel runner script, no separate index or inventory table listing check files.
- **Stay simple glue.** Orchestrate existing tools and parsers (`typescript` compiler API for TS structure, YAML parser for YAML, stylelint API for CSS, filesystem walks). Keep predicates direct and visible (aim for ~150 lines or fewer). Move complex matching or parsing into a real linter/library instead of hand-rolled regex parsers or string-scanners over code.
- **General invariants, never state snapshots.** Assert conditions over shapes ("every public export resolves to a plain-string file under `src`"), not equality against a hardcoded list of current file paths, export subpath keys, or package counts. Discover files with globs, `include`, or directory walks so adding a legitimate file or export keeps the check green without editing it. Prefer shrinking or removing a list in config over writing a check to police that list.
- **Glue scripts hold no persistent test files.** Glue scripts and their helpers must never carry a `.test.ts` filename or otherwise match test-runner discovery globs (`pnpm test` does not own script tests). Verify a glue check once during authoring so it is not a silent no-op: create one temporary violating input, confirm non-zero exit with a diagnostic naming the file and violated rule, then remove it and confirm a clean run passes. If logic grows branching that earns ongoing tests, move that logic into a product module under `src/` with normal `src/**/*.test.ts` tests (or delegate it to an existing tool config) and call it from thin glue; complexity needing tests is a signal to delegate or extract, not to grow glue test files.
- **Keep typecheck and format coverage.** Confirm `pnpm fmt` and `pnpm lint` cover `scripts/verification/` and `pnpm typecheck` type-checks its files (`tsconfig.scripts.json` covers them through its `include` globs).

## Completion bar

- **Automatic trigger**: name the existing command that runs the check without being specially remembered (`pnpm run lint`, `ci:push` on pre-push, `pnpm test`). A mechanical rule that only runs when someone manually invokes its own script belongs either in an existing recipe or in a standards doc.
- **Single source of truth**: the rule lives in exactly one config file, recipe entry, or standards section. Re-running and future maintenance touch only that place plus its behavior — no index tables or file lists to keep in sync.
- **Runtime fits the gate**: additions to `lint` / `ci:push` finish in seconds on a clean repo and spawn no per-package `tsc` subprocess probes; `lint-staged` entries finish within seconds on changed files.
