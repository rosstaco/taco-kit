# Implementation Notes: Installer Improvements

## Date: 2026-03-03

### Plan followed as-is
The 7 steps in the plan were implemented in order with no major deviations.

### Discoveries

- **`both` parameter name conflict**: Typer doesn't allow a parameter named `both` when it shadows Python builtins in some contexts. Renamed to `both_flag` in the function signature with `--both` as the CLI flag name.

- **Console for warnings**: Added `_console = Console(stderr=True)` to `installer.py` so `find_repo_root()` can print warnings without interfering with Rich's main console output. Existing functions don't need this since they use `Prompt` which handles its own console.

- **Regex pattern for conventions reference**: Used `re.compile` with `re.MULTILINE` flag to match the exact conventions reference line. The pattern `^\*\*Before starting, read \`.taco-kit/conventions\.md\`.*\*\*$` is anchored to line boundaries to avoid partial matches.

- **Worktree support**: `find_repo_root()` checks for `.git` existence with `Path.exists()` which returns True for both files and directories, so git worktrees (where `.git` is a file) are handled automatically.

### [Verify] Items to check
- The `--no-source` flag correctly bypasses the "Include in source?" prompt
- CLI profile installs actually inline the conventions content (the test uses mock data without the conventions reference line — test with real repo source)
- The `vscode://settings/chat.agentFilesLocations` link renders as clickable in terminals that support Rich links
