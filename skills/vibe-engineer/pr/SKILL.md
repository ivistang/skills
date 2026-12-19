---
name: pr
description: "Use when writing a PR body."
metadata:
  credits:
    skill: show-me
    author: Dex Horthy
    organisation: Humanlayer
    url: "https://github.com/humanlayer/skills/blob/main/plugins/show-me/skills/show-me/SKILL.md"
---

Use this template for writing the PR body:

```markdown
## Summary

<diagram, diff-sketch, or tree>

## Evidence

- **Scenario probes (when `.scratch` evidence is present):** <integration-worktree path, exact command, result>
- **Durable coverage:** <scenario → authoritative state/adapter/wiring tests>
- **Test delta:** <durable ±N per lane (node / property / story / acceptance) — every added story names its owner component and browser-observable contract — · scratch +S (dies with the worktree) · retired −R with reason>
- **Scratch retention:** <integration worktree, plus any explicit main-worktree copy>
- **Before:** <screenshot/output/failing test run>
  **After:** <screenshot/output/passing test run>

## Merge Danger

**Door:** <one-way or two-way>

<optional: description>

**Blast Radius:** <one-word description>

<optional: potential ramifications of merge>
```

## Sections

Skip all preambles and keep prose brief. Use the project domain glossary vocabulary (via the root glossary map).

### Self-contained references

The PR body must be fully readable by someone with access to nothing but the repository. Never put a finding ID, review code, or numbered item into the body when its definition lives somewhere ephemeral — a session-only review report, a scratch file, chat history. Every such reference MUST be expanded inline into a self-contained description: what the item actually is, what was decided, and why. Keep the bare code only as an optional parenthetical cross-reference, and only when the source document will outlive the PR; if the source is ephemeral, drop the code entirely.

This is a hard rule. A bare code like "S1 dead parameter" is not readable and not auditable: once the ephemeral report is gone, even its author cannot reconstruct the finding. If a finding is worth recording in the body, it is worth the one sentence that makes it standalone.

### Summary

Pick the smallest view that makes the key point clear.

- Show logic or an algorithm as pseudocode:

```text
on(save)
  if content is unchanged
    return cached result
  write new content
  return fresh result
```

- Show runtime control flow as a call tree:

```text
submitForm
  createSession
    persistPrompt
    launchAgent
  navigateToSession
```

- Show UI structure as a component tree, including state and module boundaries that matter:

```text
<SessionPage> (apps/example/src/routes/session.tsx)
  useSessionEvents()
  <SessionToolbar>
    <RunSkillButton> (packages/ui)
```

- Show file responsibility or a broad refactor as a shallow file tree:

```text
src/
├── commands/       # parses user actions
├── sessions/       # owns session state
└── transport/      # sends API requests
```

- Show component interaction, control flow, or data flow with Mermaid:

```mermaid
sequenceDiagram
    participant User
    participant UI
    participant Daemon
    User->>UI: choose command
    UI->>Daemon: send expanded prompt
    Daemon-->>UI: stream result
```

- Use `diff` when the point is what changes and the surrounding shape already exists. Match the diff shape to the topic.

For a component change:

```diff
 <SessionPage>
   useSessionEvents()
   <SessionToolbar>
+    <RunSkillButton />
   <SessionTimeline>
+    <SkillResultCard />
```

For a file-layout change:

```diff
 src/
 ├── commands/
+│   └── show-me.ts       # expands the slash command
 ├── sessions/
-└── transport.ts
+└── transport/
+    ├── client.ts
+    └── stream.ts
```

For a call-tree or call-stack change:

```diff
 submitForm
   createSession
     persistPrompt
+    expandSkillMention
     launchAgent
-  navigateToSession
+  navigateToSession
+    subscribeToEvents
```

For a state or control-flow change:

```diff
 on(save)
-  write content
+  if content is unchanged
+    return cached result
+  write new content
+  invalidate cache
```

- Show the whole block when most of it is new, when omitted context would hide ownership or order, or when the user needs a copyable target shape:

```ts
function expandSkill(command: string): string {
  const skillName = command.slice(1);
  return `use the ${skillName} skill`;
}
```

#### Guidance

Place each visual next to the short text it supports. Keep only the calls, files, props, states, and boundaries needed to answer the user's current question or the options to resolve the current discussion point.

You may use one of these, you may use several, it is unlikely you will use all of them. Use your judgement and don't overwhelm the user.

### Evidence

Concrete evidence that the change works. Show a before and after.

Screenshots are S-tier - when the environment is set up for it and the change is visual.

Execution-based evidence is A-tier. Test results, console output. Show the exact test that now fails and passes, using pseudocode.

When `.scratch` scenario evidence is present, keep its copied probes in the integration worktree through review and list each relevant path, exact command, and result. Separately identify the durable tests that own long-term coverage, so the reviewer can judge both scenario fidelity and the long-term test portfolio. State any explicit main-worktree retention copy; do not imply that scratch is in the Git branch or that archive will remove it.

The test-delta line is the inflation signal: durable additions must trace to the ticket's graduation verdicts, and an added story whose owner component and browser-observable contract cannot be named is a review finding on its own. Keep the counts honest — lane by lane, not a single total.

### Merge Danger

Describe whether it's a one-way or two-way door. You can walk back through two-way doors, but not one-way doors. A PR that is cheap to roll back is lower risk. Changes that involve destructive actions or hard-to-reverse decisions are one-way doors.

The blast radius is the potential impact or scope of the changes introduced by this PR. Consider all possibilities. Examples are layout shift, breakages for consumers, mobile responsiveness, etc.
