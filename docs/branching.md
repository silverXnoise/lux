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
- Every PR references its issue (`Closes #N`) and carries the `phase:pN` label.
- Link PRs in the matching Notion page's **GitHub Pull Requests** field.
