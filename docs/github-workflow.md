# GitHub Issues & Workflow

## Issue lifecycle

FPL.bot uses GitHub issues to track bugs, features, and cleanup tasks across the
21-day build. The workflow is:

1. **Open** — issue created with a title, labels, and description
2. **In progress** — assigned to a build day; code changes made on
   `feature/agentic-web-challenge`
3. **Closed** — fix merged; regression test added; documentation updated

## Labels

| Label | Meaning |
|---|---|
| `bug` | Something doesn't work as intended |
| `engine` | Core MILP/transfer/chip/captain logic |
| `auth` | Session capture, /my-team/, publishing |
| `ux` | Dashboard / agent page presentation |
| `cleanup` | Remove dead or duplicated code |
| `polish` | Docs, tests, submission package |
| `P0` | Blocks submission if unfixed |

## Branch policy

All code goes on `feature/agentic-web-challenge` (the submission branch).
`main` is protected. External PRs are held off the submission branch until after
the Devpost freeze (January 11, 2027) because the challenge rules require
solely-owned original work.

## Commits

Commits follow conventional format: `type: description (#issue)`.

Types: `feat`, `fix`, `refactor`, `docs`, `test`, `style`, `chore`.

## Release

A release tag (e.g. `v1.0-agent`) is created after the final green build,
before the Devpost submission deadline.
