# Branching model

| Branch | Purpose | Merges into |
|---|---|---|
| `main` | Stable, released state | — |
| `develop/main` | General planning, docs, ADRs | — |
| `develop/v0.0.1` | Tracking branch for initial development | `main` (at release) |
| `develop/pN/main` | Integration branch for phase N (N = 1–8) | `develop/v0.0.1` via PR when the phase is complete |
| `develop/pN/<feature>` | One feature or to-do within phase N | `develop/pN/main` via PR |

Notes:

- Git can't have a branch named `develop` alongside branches under `develop/`, so the planning and phase branches use a `/main` leaf.
- Feature branch names are short kebab-case, e.g. `develop/p1/midi-adapter`.
- Branches made by Claude are named `claude/project-thread-*`. They follow the same merge targets.
- Phase PRs go into `develop/v0.0.1`, never `main`.
- Every PR title starts with its Notion ID, e.g. `[LUX-11] ADR 0001: Rust core`. Notion uses it to fill in the page's **GitHub PR** field, which can't be set by hand.
- Every PR references its issue (`Closes #N`) and carries the `phase:pN` label. GitHub only closes issues from PRs into `main`, so close the issue by hand after merging.
- The current docs are on `develop/v0.0.1`. `develop/main` still has the first draft from 2026-12-21.
