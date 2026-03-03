# Verification Report: Installer Improvements

## Date: 2026-03-03

## Summary
- Acceptance Criteria: **10/11 passed** (1 minor gap)
- Test Quality: Good — 46 tests, no anti-patterns found
- E2E Status: **Working**

## Acceptance Criteria Audit

| # | Criterion | Code Location | Test | Evidence | Status |
|---|-----------|--------------|------|----------|--------|
| 1 | `taco-kit init` with no `--path` resolves to git root | `init.py:163-164` | `test_installer.py:178-183` | E2E: from `/tmp/verify-test/src/subdir` → target `/private/tmp/verify-test` | ✅ |
| 2 | Warning displayed if not in a git repo | `installer.py:130` | `test_installer.py:190-194` | `find_repo_root` prints warning and returns start path | ✅ |
| 3 | "Include in source?" prompt for VS Code/Both (default Y) | `init.py:180-189` | `test_cli.py:50,71,120,142` (all provide `input="y\n"`) | E2E: prompt appears, defaults to Y | ✅ |
| 4 | N creates `.gitignore` + prints vscode:// link | `init.py:239-263` | Verified via E2E | `.gitignore` has `*\n!.gitignore\n`, vscode URI in output | ✅ |
| 5 | N does NOT create `.vscode/settings.json` | `init.py:230,253` | E2E: `.vscode/` does not exist after `--no-source` install | ✅ |
| 6 | CLI profile installs inline conventions | `init.py:63-84` | E2E: `grep "Conventions (inlined)" agent.md` = 1 match | ✅ |
| 7 | CLI profile installs no dangling reference | `installer.py:139-149` | E2E: "Before starting, read conventions.md" line replaced | ⚠️ |
| 8 | `.vscode/settings.json` only for VS Code targets | `init.py:236-237` | `test_cli.py:88-97` (profile mode, no `.vscode/`) | ✅ |
| 9 | `--no-source` flag skips prompt | `init.py:157-158,181` | E2E: `--no-source` bypasses prompt | ✅ |
| 10 | All existing tests pass | — | `pytest -v` | 46 passed in 0.21s | ✅ |
| 11 | New tests cover new functions | `test_installer.py:176-262` | 9 new tests: find_repo_root(4), create_gitignore(2), inline_conventions(3) | ✅ |

## Gaps

### ⚠️ Criterion 7: Secondary conventions.md references remain in agent body

The "Before starting, read `.taco-kit/conventions.md`" line is correctly replaced with inlined content. However, there are secondary references in agent body text like:

```
Create `research-findings.md` in the plan folder (per `.taco-kit/conventions.md`) containing:
```

These appear in 01-research, 02-plan, and 03-implement agents. They reference a file that won't exist in profile installs. However, since conventions are inlined at the top of the agent, the information is available — these are just citation markers, not instructions to read the file.

**Severity:** Minor — doesn't affect functionality. The agent has the conventions content inlined above the reference.

**Recommendation:** Either:
- A) Leave as-is (citations are informational, not actionable)
- B) Update `inline_conventions()` to also replace `(per \`.taco-kit/conventions.md\`)` with `(per Conventions section above)`

## Test Quality Audit

| Test File | Count | Issues |
|-----------|-------|--------|
| test_installer.py | 22 | None — assertions are specific and meaningful |
| test_cli.py | 14 | None — E2E integration tests with real assertions |
| test_github.py | 10 | None |

No anti-patterns found:
- ✅ No assertion-free tests
- ✅ No mock-returns-what-you-assert patterns
- ✅ No tests for dead code
- ✅ Fakes match expected structure

## Implementation Notes Review

| Item | Status |
|------|--------|
| `both` → `both_flag` parameter rename | ✅ Verified — Typer CLI flag is still `--both` |
| `_console = Console(stderr=True)` for warnings | ✅ Sound — separates warnings from main output |
| Regex pattern with `re.MULTILINE` | ✅ Verified — anchored correctly, tested with 3 cases |
| Worktree support via `Path.exists()` | ✅ Tested — `test_handles_git_worktree_file` passes |

## Completeness Check

- [x] All planned files modified: `installer.py`, `init.py`, `test_installer.py`, `test_cli.py`
- [x] No dangling imports or unused functions
- [x] No TODO/FIXME/HACK comments
- [x] No hardcoded values that should be configurable
- [ ] Plan item 4 in file list said "tests/test_init.py (may need to create)" — not created; tests added to existing `test_cli.py` instead. This is the better choice (matches existing patterns).

## Recommendations

1. **Consider updating secondary conventions references** (option B above) for cleaner CLI profile agent output
2. **Missing test: `--no-source` flag E2E test** — verified manually but no automated test in the suite
3. **Missing test: vscode URI output assertion** — the plan specified checking console output contains the URI, but no test asserts this
