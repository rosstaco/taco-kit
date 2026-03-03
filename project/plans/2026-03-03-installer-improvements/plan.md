# Plan: Installer Improvements

## Date: 2026-03-03

## Architecture

```mermaid
flowchart TD
    A[taco-kit init] --> B{--path provided?}
    B -->|No| C[find_repo_root: walk up to .git]
    B -->|Yes| D[Resolve provided path]
    C --> E{Found .git?}
    E -->|No| F[Use cwd + warn]
    E -->|Yes| G[repo_root = git root]
    D --> G
    G --> H{Target?}
    H -->|VS Code| I[_install_repo]
    H -->|CLI| J[_install_profile]
    H -->|Both| I & J

    I --> K{Include in source?}
    K -->|Yes, default| L[Patch .vscode/settings.json]
    K -->|No| M[Create .taco-kit/.gitignore]
    M --> N[Print vscode://settings/chat.agentFilesLocations link]

    J --> P[Find conventions.md in fetched files]
    P --> Q[inline_conventions into each agent]
    Q --> R[Write to ~/.copilot/agents/]
```

## File List (modification order)

```
1. src/taco_kit/installer.py    — add find_repo_root(), create_gitignore(), inline_conventions()
2. src/taco_kit/commands/init.py — integrate new functions, add source-in-repo prompt, fix flow
3. tests/test_installer.py      — add tests for new installer functions
4. tests/test_init.py           — add tests for new init flow (may need to create this file)
```

## Implementation Steps

### Step 1: `installer.py` — Add `find_repo_root()`

Add function that walks up from a start path looking for `.git` directory. Returns the git root or the start path with a Rich warning if not in a repo.

```python
def find_repo_root(start: Path) -> Path:
    """Walk up from start looking for .git. Returns git root or start with warning."""
```

- Walks `start.resolve().parents` checking for `.git` dir
- Returns parent containing `.git` if found
- Returns `start.resolve()` and prints warning via Rich if not found

### Step 2: `installer.py` — Add `create_gitignore()`

Add function that creates `.taco-kit/.gitignore` with `*` and `!.gitignore`.

```python
def create_gitignore(taco_kit_dir: Path) -> None:
    """Create .gitignore inside .taco-kit/ to exclude from source control."""
```

- Writes `*\n!.gitignore\n` to `taco_kit_dir / ".gitignore"`
- Uses `write_file()` for consistency (conflict handling)

### Step 3: `installer.py` — Add `inline_conventions()`

Add function that replaces the conventions reference line in agent content with the actual conventions content.

```python
def inline_conventions(agent_content: str, conventions_content: str) -> str:
    """Replace the conventions.md reference line with inlined content."""
```

- Finds line matching `**Before starting, read \`.taco-kit/conventions.md\`*`
- Replaces it with a section like:
  ```
  ## Conventions (inlined)

  {conventions_content}
  ```
- Returns modified agent content
- If the reference line isn't found, returns content unchanged

### Step 4: `init.py` — Use `find_repo_root()` for default path

In `init_cmd()`, replace `repo_root = Path(path).resolve()` with:
- If `path == "."` (default, no `--path` provided): call `find_repo_root(Path.cwd())`
- If `--path` explicitly provided: resolve it directly (user chose the target)

### Step 5: `init.py` — Add "Include in source?" prompt

For VS Code/Both targets, after target selection, ask:

```
Include .taco-kit in source control? (Y/n)
```

- **Yes (default):** patch `.vscode/settings.json` with `chat.agentFilesLocations` as today
- **No:** call `create_gitignore()`, then print a Rich panel with:
  - A clickable `vscode://settings/chat.agentFilesLocations` link so the user can configure agent discovery in VS Code workspace settings themselves
  - The value they need to add: `{ "pattern": ".taco-kit/agents" }`
  - This avoids the installer creating tracked files the user explicitly didn't want

Add `--no-source` flag to skip the prompt (for scripted installs).

### Step 6: `init.py` — Inline conventions for CLI profile installs

Modify `_install_profile()`:
1. Extract `conventions.md` content from the fetched files list
2. For each agent file, call `inline_conventions(content, conventions_content)` before writing
3. Don't skip `conventions.md` for profile installs — it's now embedded

### Step 7: `init.py` — Only patch settings for VS Code installs

Move `merge_vscode_settings()` out of `_install_repo()` and into the caller in `init_cmd()`, guarded by target being VS Code or Both. CLI-only installs should never touch `.vscode/`.

## Test Cases

```
Test: find_repo_root walks up to .git
Given: start path is /repo/src/subdir, .git exists at /repo/.git
When:  find_repo_root(Path("/repo/src/subdir"))
Then:  returns Path("/repo")

Test: find_repo_root handles no .git
Given: start path is /tmp/no-repo with no .git anywhere above
When:  find_repo_root(Path("/tmp/no-repo"))
Then:  returns Path("/tmp/no-repo")

Test: create_gitignore writes correct content
Given: .taco-kit/ directory exists at repo_root
When:  create_gitignore(repo_root / ".taco-kit")
Then:  .taco-kit/.gitignore contains "*\n!.gitignore\n"

Test: inline_conventions replaces reference line
Given: agent content contains "Before starting, read `.taco-kit/conventions.md`"
       conventions content is "## Plan Storage\n..."
When:  inline_conventions(agent_content, conventions_content)
Then:  reference line replaced with "## Conventions (inlined)\n\n## Plan Storage\n..."

Test: inline_conventions handles missing reference
Given: agent content does NOT contain the conventions reference
When:  inline_conventions(agent_content, conventions_content)
Then:  returns content unchanged

Test: CLI install inlines conventions into agents
Given: fetched files include conventions.md and 01-research.agent.md
When:  _install_profile(files, force=False)
Then:  written agent file contains conventions content, not the reference line

Test: VS Code install does not inline conventions
Given: fetched files include conventions.md and 01-research.agent.md
When:  _install_repo(files, repo_root, force=False)
Then:  conventions.md written as separate file, agents keep reference line

Test: settings.json not created for CLI-only install
Given: target is CLI, no .vscode/ exists
When:  init_cmd runs with --profile flag
Then:  .vscode/ directory does not exist after install

Test: source-in-repo No creates gitignore and prints vscode URI
Given: target is VS Code, user answers "n" to include in source
When:  init_cmd runs
Then:  .taco-kit/.gitignore exists with "*"
       console output contains "vscode://settings/chat.agentFilesLocations"
       .vscode/settings.json is NOT created/modified
```

## Acceptance Criteria

- [ ] `taco-kit init` with no `--path` resolves to git root, not cwd
- [ ] Warning displayed if not in a git repo
- [ ] "Include in source?" prompt appears for VS Code/Both installs (default Y)
- [ ] Answering N creates `.taco-kit/.gitignore` with `*\n!.gitignore\n` and prints `vscode://settings/chat.agentFilesLocations` link
- [ ] Answering N does NOT create or modify `.vscode/settings.json`
- [ ] CLI profile installs inline `conventions.md` content into each agent file
- [ ] CLI profile installs no longer have a dangling `conventions.md` reference
- [ ] `.vscode/settings.json` only created/patched for VS Code target installs
- [ ] `--no-source` flag skips the include-in-source prompt
- [ ] All existing tests still pass
- [ ] New tests cover: `find_repo_root`, `create_gitignore`, `inline_conventions`, CLI inlining, settings guard

## Risks / Assumptions

- **Conventions content size**: Inlining the full conventions into each agent adds ~45 lines per file. This is acceptable given the CLI context window, but worth noting.
- **Git root edge case**: Worktrees have `.git` as a file, not a directory. `find_repo_root()` should check for both `.git` as dir or file.
