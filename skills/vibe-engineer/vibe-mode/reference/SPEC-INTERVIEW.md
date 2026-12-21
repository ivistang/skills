# Spec interview (change stage)

Use this reference when `state.md` has `stage: change`.

This stage runs one continuous change process from an idea or revision request to a formalized change: interview consensus, evidence-grade exploration, design consensus, proposal planning, and baseline/target reconciliation. Two internal gates keep its phases distinct: gate 1 is the exploration evidence commit, gate 2 is the formalization commit.

## Entry and exit

- Entry: a new idea or request, or a tracked change re-entering revision.
- Exit: a formalized change is committed — no `draft: true`, numbered tasks, target specs validated and reconciled — ready for `ticket-tracker` planning.
- Pre-change rule: there is no effort state before the exploration commit. Run steps 1–8 without tracking, then initialize tracking with `init --stage change` only after gate 1 and explicit user authorization. A tracked change revision stays in `change`: keep the same effort and append to history instead of creating another state.

At entry, load `interview`, `spec-change`, and `domain-modeling`. Load `research` for external primary-source questions, `prototype` for unresolved UI or state behavior, `grilling` only when the user opts in, and `wayfinder` if one question cannot be fixed for one session. The steps below use their operations directly.

Run commands inside the project home or any descendant; scripts discover `.vibe/config.toml` upward. All change artifact operations go through `spec-change` and its instructions; steps below name the command to run.

## Operating principles

- **Exhaust the design space.** When more than one viable design exists, compare two or three concrete options or prototypes before settling; do not default to the first idea.
- **Foundational thinking.** Settle terms, data shapes, and boundaries before detailing modules or code; module maps and task decomposition wait for proposal planning.
- **Experience first.** For product and interaction trade-offs, choose the user's experience over implementation convenience.
- **Laziness protocol.** Make the smallest change that solves the problem; add abstractions, capabilities, or requirements only when they earn their place.
- **Subtract before you add.** Before adding a requirement or capability, remove or retire the obsolete one it replaces; use target index omission and retirement declarations instead of leaving dead spec text.

## 1. Interview and preliminary exploration

1. **Get the inventory and open the interview.** Run `status`. Pass its output, the idea or committed change pointer, and user decisions to `interview` as context.
2. **Fix the question, name the change, and confirm the restatement.** Use `interview`: frame the problem, derive a kebab-case change name, and confirm the drafted restatement (the behavior the system should have, the decisions and why, the boundaries that remain, and open questions). When a requirement needs UI clarification, include an ASCII-art sketch in the restatement to show the intended layout or interaction. Ask the user only when ambiguity changes the question or its scope. If the requirements or scope are too foggy to fix one question for one session, recommend `wayfinder` and stop; it runs outside Vibe Mode with no effort state. End when the user confirms the question, name, and restatement with no objection.
3. **Scaffold the change and write the initial `design.md`.** Once confirmed, run `scaffold --change <change>`. When `design.md` already exists for a refresh, skip `scaffold` and edit it in place. Fill `design.md`'s scaffolded sections from the restatement and keep `draft: true`. End when `changes/<change>/design.md` holds the initial design.

## 2. Deep exploration and design consensus

4. **Deep-explore the codebase.** Locate the relevant behavior in source and take `file:line` evidence. Read the current `specs/` capabilities, active `changes/`, and the governing domain docs under `domains/` (glossary, architecture, ADRs) through `domain-modeling`. When a question needs primary-source investigation outside the current repository — library or API docs, upstream source, specifications — use `research` with the focused question and a target note path such as `notes/research/<question-slug>.md`, then merge its cited findings into the exploration record; local code facts still come from source inspection. Separate **facts** (cited to `file:line` or the primary source), **intent** (the outcome the user wants and why), and **assumptions** (unverified; name what would settle each). When exploration establishes a term, current architecture fact, or hard-to-reverse technical decision, update the owning domain doc through `domain-modeling`; keep technical architecture decisions in ADRs and change-scoped product and behavior decisions in `design.md`. When the user knows the intent but prose is not settling a UI look/interaction or state behavior, use `prototype` in its own throwaway worktree and branch instead of continuing to guess; record its branch/asset pointer and verdict in the exploration record or `design.md`. End when you can state the current behavior in your own words and every factual claim has a citation or is labeled an assumption.
5. **Write the exploration records.** One question gets one record. Scaffold records with `spec-change` (its template pins the inspected checkout's code `commit` and date) and fill them from the exploration evidence; write artifact prose in the project's documentation language while keeping the scaffolded English headings. `research` skill findings may populate the evidence, constraints, unknowns, and conclusions; validate and commit through `spec-change` as below. End when every record answers one question, every factual claim has a citation, and each record's unknown and conclusion sections state the actual result.
6. **Grill only if the user wants it.** Ask whether to refine the design with `grilling`, passing the restatement and codebase exploration results as input. When the answer is yes, invoke it: finding facts is your job, while the decisions are the user's. Keep the design tree conversational and do not write decisions into files during rounds. End when the frontier is empty or the user stops the round.
7. **Present the final design and confirm it through `interview`.** Build the final design from the grilling decisions when grilling happened, otherwise from the deep exploration and its record. Update `design.md`, then give the user its path (`changes/<change>/design.md`) and a summary of changes since the initial restatement, not the full text, and use `interview` to restate the design for explicit confirmation. Silence, or an answer to a design question, is not consensus. After revisions, update `design.md` again and repeat the path, summary, and `interview` confirmation. End when the user explicitly confirms the final design and `design.md` holds it.
8. **Validate and commit once, at the end (gate 1).** Use `spec-change` to validate the change and fix every error. Confirm the domain doc edits produced during exploration with the user; commit authorized domain docs as a separate documentation change in the project home repo. Then run `commit` with a message. End when the commit exists and the working tree state is reported. A change that is not tracked yet is initialized now, after this commit and explicit user authorization, at stage `change`.

## 3. Proposal planning and baseline/target reconciliation

9. **Check baselines and read delivered specs.** Run `status --change <change>`. Follow the status output. If an exploration baseline differs from code HEAD, refresh the affected evidence and record the new baseline, and update the design restatement if needed; return to deep exploration (step 4) only when the question or design direction itself needs re-exploring. Name the change after its primary capability. If the scope materially changes, rename it before writing planning artifacts with `spec-change rename --old <old> --new <new>`; it validates the change, moves the directory, updates `blocked_by` in active proposals, and commits. Then run `vibe_state.py rename --old <old> --new <new>` when the change is tracked, and update remaining prose or note references to the old name. Rename is refused once tickets exist, so it is allowed only before implementation starts. Read the delivered state with Git rather than a side file:

   ```bash
   git show HEAD:specs/<capability>/spec.md
   git show HEAD:specs/<capability>/<requirement-slug>.md
   git log --oneline -- specs/<capability>
   ```

   End when you can name the change, its capabilities, and every exploration baseline or target drift status reports.
10. **Scaffold missing artifacts.** Run `scaffold` for every capability the change will touch, unless `design.md` sets `skip_specs: true`. Before creating or modifying a capability, check the current `specs/` and active `changes/` so the same behavior is not claimed twice. End when every intended capability is scaffolded or `design.md` sets `skip_specs: true`.
11. **Write the planning artifacts.** Before writing them, evaluate the split signals and keep-together rules in [SPLITTING.md](SPLITTING.md) and settle the decision. If a split is warranted, complete its steps 1–3 before formalizing the original change; each change then proceeds independently under step 4. Fill `design.md`'s change-level sections (decisions, optional module map, risks/tradeoffs), and write the proposal, target requirement files, and tasks using the `spec-change` templates. Keep each fact in one home: proposal explains why, design records decisions, tasks list work; target requirement files and design describe the delivered end state, not a migration diary or temporary compatibility shape. Any design change after confirmation goes through `interview` again for restatement confirmation. End when the split decision is settled, `proposal.md` covers why, what changes, capabilities, and impact, `design.md` has the required sections, every intended requirement change appears in a target requirement file, an omission from an updated index, or a retirement declaration (or `skip_specs: true`), and tasks are numbered or absent only while `draft: true`.
12. **Offer grilling and settle the design.** Ask whether to use `grilling` to refine the conversational design tree. When the answer is yes, after each round update the artifacts and show the changed sections. Repeat until the user explicitly confirms the design is stable. That confirmation comes before validation and the commit.
13. **Validate, reconcile stale targets, and commit (gate 2).** Use `spec-change` to validate, reconcile stale targets, and commit; follow its instructions for validation errors and conflicts. Summarize revisions with `git show` and `git diff`; Git history is the only revision log. End when the commit exists, the readback is reported, and no owned change files remain uncommitted.
14. **Hand off.** A committed change can stay untouched across sessions. When the codebase evolves, return to this stage to refresh exploration and design understanding and revise. When no draft marker remains, recommend `ticket-tracker` planning; a normal completed result moves next to `implement`, and Vibe Mode must still obtain explicit transition approval before recording it. Planning stops here; implementation never starts from this workflow.

## Guardrails

- Product code in the code repository (and its worktrees) is read-only. The only writes are in the project home repo: change files under `changes/<change>/`, user-authorized `domains/` doc paths (glossary, architecture, ADR, related root maps) updated through `domain-modeling`, and optional `research` destination notes under `notes/research/` (non-authoritative and not staged by the exploration commit). `research` writes only the destination note it is given; validate and commit through `spec-change`. A `prototype` runs only in its own throwaway worktree/branch and is never merged; record its pointer and verdict, not its code.
- A later exploration refresh commits its own delta. Leave unrelated staged and unstaged work alone.
- Domain doc edits under `domains/` go through `domain-modeling` and are committed as a separate documentation change in the project home repo; they do not enter the change task list and do not wait for archive.
- Never push; change-stage commits stay local.
- Preserve uncommitted user work.
- Archiving is a separate post-delivery operation.
