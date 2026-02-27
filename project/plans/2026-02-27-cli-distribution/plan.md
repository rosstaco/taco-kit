# Implementation Plan: taco-kit CLI Distribution

## Architecture Diagram

```mermaid
graph TD
    A[User runs: taco-kit init] --> B{--profile flag?}
    B -->|No| C[Repo Install]
    B -->|Yes| D[Profile Install]
    
    C --> E[Fetch files from GitHub API]
    D --> E
    
    E --> F[GitHub Contents API<br/>rosstaco/taco-kit/main]
    F --> G[List .taco-kit/ contents]
    G --> H[Download each file via download_url]
    
    C --> I[Write .taco-kit/agents/*.agent.md<br/>Write .taco-kit/conventions.md]
    I --> J[Merge .vscode/settings.json<br/>add chat.agentFilesLocations]
    
    D --> K[Write ~/.copilot/agents/*.agent.md]
    
    H --> L{File exists at target?}
    L -->|Yes| M[Prompt: overwrite / skip / backup]
    L -->|No| N[Write file]
    M --> N
    
    N --> O[Rich summary panel]
```

## File List (Creation Order)

| # | File | Purpose |
|---|------|---------|
| 1 | `pyproject.toml` | Package metadata, dependencies, `[project.scripts]` entry point, hatchling build |
| 2 | `src/taco_kit/__init__.py` | Package init with `__version__` |
| 3 | `src/taco_kit/cli.py` | Typer app, thin wrapper, registers commands |
| 4 | `src/taco_kit/commands/init.py` | `taco-kit init` command — orchestrates fetch + install |
| 5 | `src/taco_kit/github.py` | GitHub API client — list repo contents, download files |
| 6 | `src/taco_kit/installer.py` | File writer — handles conflicts, merges settings.json, creates dirs |
| 7 | `tests/test_github.py` | Tests for GitHub fetching |
| 8 | `tests/test_installer.py` | Tests for file writing, conflict handling, settings merge |
| 9 | `tests/test_cli.py` | Integration tests for CLI commands |

**Total: 9 files** (6 source, 3 test). This exceeds the simplicity rule's 3-file guideline, but a CLI with fetch + install + conflict handling legitimately needs this structure. The git-personas reference uses similar decomposition.

---

## Component Details

### 1. `pyproject.toml`

```toml
[project]
name = "taco-kit"
version = "0.1.0"
description = "Install the RPI+V agent framework for VS Code Copilot and Copilot CLI"
readme = "README.md"
requires-python = ">=3.11"
dependencies = [
    "httpx>=0.27",
    "rich>=13.0",
    "typer>=0.9",
]

[project.scripts]
taco-kit = "taco_kit.cli:app"

[dependency-groups]
dev = [
    "pytest>=8.0",
    "pytest-cov>=4.0",
    "pytest-mock>=3.12",
    "ruff>=0.8",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/taco_kit"]
```

### 2. `src/taco_kit/__init__.py`

```python
__version__ = "0.1.0"
```

### 3. `src/taco_kit/cli.py`

Thin wrapper following git-personas pattern:

```python
import typer
from rich.console import Console

app = typer.Typer(
    name="taco-kit",
    help="Install the RPI+V agent framework for VS Code Copilot and Copilot CLI.",
    no_args_is_help=True,
)
console = Console()

# Register commands
from .commands.init import init_cmd
app.command("init", rich_help_panel="Setup")(init_cmd)
```

### 4. `src/taco_kit/commands/init.py`

The main command. Orchestrates the flow:

```python
def init_cmd(
    profile: bool = typer.Option(False, "--profile", help="Install to ~/.copilot/agents/ for global CLI use"),
    path: str = typer.Option(".", "--path", "-p", help="Target repo directory (default: current)"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing files without prompting"),
):
    """Fetch and install taco-kit agents into a repo or your Copilot profile."""
```

**Flow:**
1. Determine target directory (repo `.taco-kit/` or `~/.copilot/agents/`)
2. Show Rich panel: "Installing taco-kit agents to {target}"
3. Call `github.fetch_taco_kit_files()` — returns list of `(relative_path, content)` tuples
4. For each file, call `installer.write_file()` with conflict handling
5. If repo mode: call `installer.merge_vscode_settings()` 
6. Show Rich summary: files installed, skipped, backed up

### 5. `src/taco_kit/github.py`

GitHub API client:

```python
REPO = "rosstaco/taco-kit"
BRANCH = "main"
BASE_API = f"https://api.github.com/repos/{REPO}/contents"
BASE_RAW = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}"

# Files to fetch (hardcoded list — simpler than recursive API traversal)
TACO_KIT_FILES = [
    ".taco-kit/conventions.md",
    ".taco-kit/agents/01-research.agent.md",
    ".taco-kit/agents/02-plan.agent.md",
    ".taco-kit/agents/03-implement.agent.md",
    ".taco-kit/agents/04-verify.agent.md",
    ".taco-kit/agents/pr-review.agent.md",
]

def fetch_taco_kit_files() -> list[tuple[str, str]]:
    """Fetch all taco-kit files from GitHub. Returns [(relative_path, content)]."""
    # Use raw.githubusercontent.com for each known file
    # Raises clear error on network failure / 404
```

**Why hardcoded list over Contents API:**
- Simpler (1 HTTP call per file vs 2 API calls to list directories + N downloads)
- No rate limit concerns (raw.githubusercontent.com)
- Files are known and stable — new agents added rarely
- Can always add a `--discover` flag later to use the Contents API

### 6. `src/taco_kit/installer.py`

File writing and conflict handling:

```python
def write_file(target_path: Path, content: str, force: bool = False) -> str:
    """Write content to target_path. Returns 'created' | 'overwritten' | 'skipped' | 'backed-up'."""
    # If file exists and not force: prompt user (overwrite / skip / backup)
    # Backup = rename to {filename}.bak

def merge_vscode_settings(repo_root: Path) -> None:
    """Ensure .vscode/settings.json has chat.agentFilesLocations pointing to .taco-kit/agents."""
    # If .vscode/settings.json exists: read JSON, merge key, write back
    # If not: create with just the agent files location setting

def get_profile_agents_dir() -> Path:
    """Return ~/.copilot/agents/ (create if needed)."""
```

### Interface boundaries

```
cli.py → commands/init.py → github.py (fetch)
                          → installer.py (write)
```

- `github.py` returns `list[tuple[str, str]]` — pure data, no file I/O
- `installer.py` does all file I/O — testable with tmp directories
- `commands/init.py` orchestrates and handles Rich output

---

## Test Cases

### `test_github.py`

```
Test: fetch_taco_kit_files returns all 6 files
Given: GitHub repo is accessible (mocked httpx response with real file content)
When:  fetch_taco_kit_files() is called
Then:  Returns 6 tuples, each with correct relative path and non-empty content
Data:  Mocked responses using first 100 chars of each real agent file

Test: fetch_taco_kit_files handles network error
Given: httpx raises ConnectError
When:  fetch_taco_kit_files() is called
Then:  Raises TacoKitError with message containing "network" or "connect"
Data:  N/A

Test: fetch_taco_kit_files handles 404
Given: GitHub returns HTTP 404 for a file
When:  fetch_taco_kit_files() is called
Then:  Raises TacoKitError with message about repo not being available
Data:  N/A
```

### `test_installer.py`

```
Test: write_file creates new file
Given: Target path does not exist, tmp directory available
When:  write_file(path, "# Test content") is called
Then:  File created with correct content, returns "created"
Data:  "---\nname: 01-Research\ndescription: \"Execute research\"\n---\n# Research Agent"

Test: write_file prompts on conflict (overwrite)
Given: Target path already exists with different content
When:  write_file(path, new_content, force=False) and user selects "overwrite"
Then:  File overwritten with new content, returns "overwritten"
Data:  Existing="old content", New="---\nname: 01-Research..."

Test: write_file skips on conflict (skip)
Given: Target path already exists
When:  write_file(path, new_content, force=False) and user selects "skip"
Then:  File unchanged, returns "skipped"
Data:  Same as above

Test: write_file backs up on conflict (backup)
Given: Target path already exists
When:  write_file(path, new_content, force=False) and user selects "backup"
Then:  Original renamed to .bak, new file written, returns "backed-up"
Data:  Same as above

Test: write_file force mode skips prompt
Given: Target path exists, force=True
When:  write_file(path, new_content, force=True)
Then:  File overwritten without prompting, returns "overwritten"
Data:  Same as above

Test: merge_vscode_settings creates new settings file
Given: .vscode/ directory does not exist
When:  merge_vscode_settings(repo_root) is called
Then:  .vscode/settings.json created with {"chat.agentFilesLocations": {".taco-kit/agents": true}}
Data:  N/A

Test: merge_vscode_settings merges into existing settings
Given: .vscode/settings.json exists with {"editor.fontSize": 14}
When:  merge_vscode_settings(repo_root) is called
Then:  File now has both editor.fontSize AND chat.agentFilesLocations
Data:  Existing: {"editor.fontSize": 14}

Test: merge_vscode_settings preserves existing agentFilesLocations
Given: .vscode/settings.json has chat.agentFilesLocations with other paths
When:  merge_vscode_settings(repo_root) is called
Then:  .taco-kit/agents added without removing existing paths
Data:  Existing: {"chat.agentFilesLocations": {".github/agents": true}}

Test: get_profile_agents_dir returns correct path
Given: Running on macOS
When:  get_profile_agents_dir() is called
Then:  Returns Path("~/.copilot/agents/").expanduser()
Data:  N/A
```

### `test_cli.py`

```
Test: taco-kit init runs end-to-end (repo mode)
Given: Mocked GitHub responses, tmp directory as cwd
When:  CLI invoked with "init"
Then:  .taco-kit/agents/ populated with 5 agent files + conventions.md, .vscode/settings.json created
Data:  Mocked agent file content

Test: taco-kit init --profile writes to ~/.copilot/agents/
Given: Mocked GitHub responses, mocked home directory
When:  CLI invoked with "init --profile"
Then:  5 agent files written to ~/.copilot/agents/
Data:  Mocked agent file content

Test: taco-kit --help shows Rich formatted help
Given: No args
When:  CLI invoked with no arguments
Then:  Help output includes "Setup" panel and "init" command
Data:  N/A

Test: taco-kit init handles network failure gracefully
Given: GitHub fetch raises network error
When:  CLI invoked with "init"
Then:  Rich error panel displayed with clear message, exit code 1
Data:  N/A
```

---

## Acceptance Criteria

- [ ] `uv sync` succeeds — project builds with hatchling
- [ ] `uv run taco-kit --help` shows Rich CLI help with `init` command
- [ ] `uv run taco-kit init` fetches 6 files from GitHub and writes to `.taco-kit/` in current directory
- [ ] `.vscode/settings.json` is created/merged with `chat.agentFilesLocations` pointing to `.taco-kit/agents`
- [ ] `uv run taco-kit init --profile` writes 5 agent files to `~/.copilot/agents/`
- [ ] Running `init` when files exist prompts: overwrite / skip / backup (unless `--force`)
- [ ] Network failure shows Rich error panel with actionable message (not a stack trace)
- [ ] `uvx --from . taco-kit init` works locally during development
- [ ] After repo install: VS Code sees agents in Chat (via `chat.agentFilesLocations`)
- [ ] After profile install: `copilot --agent=01-Research` (or `/agent` in interactive CLI) discovers the agents
- [ ] All tests pass: `uv run pytest`

---

## Risks / Assumptions

| Risk | Mitigation |
|------|-----------|
| GitHub rate limit (60/hr unauthenticated) | Using raw.githubusercontent.com (hardcoded file list) avoids the API rate limit entirely |
| Repo not published yet | CLI will show a clear error: "taco-kit repo not found — is it published yet?" with a URL. Development can use `uv sync` + local files |
| `~/.copilot/agents/` naming conflicts | Prompt user — the `01-research.agent.md` naming is distinctive enough to avoid accidental collisions |
| `.vscode/settings.json` contains comments (JSONC) | Use `json` module which can't parse comments. Mitigation: strip `//` comments before parsing, or use a JSONC parser. Start simple with `json` — most settings files don't have comments |
| VS Code `chat.agentFilesLocations` may not exist yet | We create it — VS Code picks it up on next reload |
| `--profile` mode doesn't install conventions | The agents reference `.taco-kit/conventions.md` by path. For profile install, the agents work without conventions (they just won't find it). Could add conventions to `~/.copilot/copilot-instructions.md` as a future enhancement |

---

## Implementation Order Summary

```
1. pyproject.toml                    — project scaffold
2. src/taco_kit/__init__.py          — version
3. src/taco_kit/github.py            — fetch logic (no deps on other modules)
4. tests/test_github.py              — test fetch
5. src/taco_kit/installer.py         — file writing (no deps on github.py)
6. tests/test_installer.py           — test installer
7. src/taco_kit/commands/__init__.py  — empty init
8. src/taco_kit/commands/init.py     — orchestration (depends on github + installer)
9. src/taco_kit/cli.py               — register commands
10. tests/test_cli.py                — integration tests
```

---

## Implementation Addendum

### Added: `--source` / `-s` flag for local filesystem loading

**Rationale:** The repo isn't published to GitHub yet, and even after publishing, tests shouldn't depend on network access. A `--source` flag lets the CLI read files from a local directory instead of fetching from GitHub.

**Changes:**

- **`src/taco_kit/github.py`** — Added `load_taco_kit_files_from_path(source: str)` function. Same return signature as `fetch_taco_kit_files()` (`list[tuple[str, str]]`) but reads from a local `.taco-kit/` directory.
- **`src/taco_kit/commands/init.py`** — Added `--source` / `-s` option. When provided, bypasses GitHub fetch and calls `load_taco_kit_files_from_path()` instead. Status spinner label updates to show "Loading from {path}" vs "Fetching from GitHub".
- **`tests/test_github.py`** — Added `TestLoadFromPath` class (4 tests): loads all files, verifies content, raises on missing dir, raises on missing file.
- **`tests/test_cli.py`** — Added `TestSourceFlag` class (3 tests): repo mode with source, profile mode with source, and a real E2E test using the actual repo as `--source` (no HTTP mocking needed).

**Usage:**
```bash
# Load from local checkout instead of GitHub
taco-kit init --source /path/to/taco-kit-repo

# Use current directory as source
taco-kit init --source . --path /target/repo

# Profile mode with local source
taco-kit init --profile --source .
```

**Test count:** 25 → 32 (7 new tests added).
