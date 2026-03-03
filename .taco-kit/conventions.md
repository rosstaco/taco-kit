# Conventions

Shared conventions that all agents follow. Each agent must read this file before starting work.

## Plan Storage

All plan artifacts are stored under `project/plans/` in a date-prefixed folder per feature:

```
project/plans/YYYY-MM-DD-feature-name/
├── research-findings.md     ← Research agent output
├── plan.md                  ← Plan agent output
├── implementation-notes.md  ← Implement agent output (progressive)
└── verify-report.md         ← Verify agent output
```

### Naming

- **Folder:** `YYYY-MM-DD-short-feature-name` — use the date work started, kebab-case name
- **Files:** Use the standard names above so agents can find them automatically

### Rules

- Agents must **create** the `project/plans/YYYY-MM-DD-feature-name/` folder when producing their first artifact
- Agents must **read** from the same folder when a downstream phase needs an upstream artifact (e.g., Plan reads `research-findings.md` from the plan folder)
- When starting a new phase, ask the user which plan folder to use if multiple exist, or create a new one if starting fresh

### Gate Checks

| Agent | Reads | Writes |
|-------|-------|--------|
| Research | — | `research-findings.md` |
| Plan | `research-findings.md` | `plan.md` |
| Implement | `research-findings.md`, `plan.md` | `implementation-notes.md` |
| Verify | `research-findings.md`, `plan.md`, `implementation-notes.md` | `verify-report.md`, `implementation-notes.md` (appends) |
| PR Review | `plan.md`, `implementation-notes.md` (if available) | — |

## Project Standards

Look for any coding standards, conventions, or architecture docs in the repo (e.g. AGENTS.md, ADRs, decision records, language standards). If none exist, review the existing code and match its patterns.

## Simplicity Rule

Start with the simplest approach that solves the problem. If you find yourself creating more than 3 new files or adding abstractions the user didn't ask for, **STOP and confirm** before proceeding. The most common correction is "too complex, simplify" — not missing features.
