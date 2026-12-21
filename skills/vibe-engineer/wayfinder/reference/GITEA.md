# Wayfinding on Gitea

This repository's tracker is Gitea; `gitea-cli` owns the tea CLI and Gitea body conventions; `issue-triage` owns the Gitea issue and label vocabulary, and `ticket-tracker` owns local ticket semantics. This file holds the Gitea expression of the map, its tickets, and the frontier.

- **Map**: one issue labelled `wayfinder:map` and nothing else. Its body carries Destination, Notes, Decisions so far, Not yet specified, and Out of scope. Create it through the `gitea-cli` create script so the read-back verifies the label.
- **Child ticket**: an issue whose body opens with `## Parent` and one `- #<map>` line, listed in the map body's ticket task list as `- [ ] #<n>`, and labelled `wayfinder:<type>` (`research` / `prototype` / `grilling` / `task`). Gitea has no sub-issues; that task list is the map's ticket graph.
- **Blocking**: Gitea has no native issue dependencies. A child body ends with `## Blocked by` and one `- #<n>` per blocker; the ticket is unblocked when every issue listed there is closed.
- **Frontier query**: `tea issues list --state open -o yaml`, restricted to the map's task-list children; drop any child with an open issue in its `## Blocked by` section or an assignee. The first in map order wins.
- **Claim**: `tea issues edit <n> --add-assignees <your-username>` as the session's first write. The assignee is the claim; an open, unassigned child is unclaimed.
- **Resolve**: post the answer with `tea comment <n> "<answer>"`, close the issue, then append a Decisions-so-far pointer to the map body. Name the ticket by its title and wrap the link inside the name.

Cross-reference with `#<n>` everywhere. Gitea shares one number space across issues and PRs, so resolve a bare number with `tea pulls <n>` before falling back to `tea issues <n>`.
