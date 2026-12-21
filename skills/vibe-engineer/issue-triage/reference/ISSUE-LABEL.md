# Issue labels

Triage uses flat labels. The `issue-triage` skill owns this vocabulary; apply labels through the tracker CLI.

## Classification labels

Every triaged issue carries exactly one:

| Label | Meaning |
|---|---|
| `bug` | Confirmed defect in current behavior |
| `enhancement` | Feature or improvement request |
| `wontfix` | Will not be actioned; state the reason in the triage comment |

`wontfix` replaces the type label; never apply it together with `bug` or `enhancement`.

## Additional labels

- `duplicate`: the issue duplicates another; apply alongside the classification and name the original issue in the triage comment.
- `needs-info`: waiting on the reporter; add while specific questions are outstanding and remove once the reporter answers.

Workflow-owned labels from other skills (for example `wayfinder:*`) never enter this vocabulary.

## Label rules

- Every triaged issue carries one classification label.
- `duplicate` and `needs-info` may be applied alongside the classification.
- Flag conflicting or unusual label combinations to the maintainer before applying them.
