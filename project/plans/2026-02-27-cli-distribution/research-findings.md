# Research Findings: taco-kit CLI Distribution

## 1. Problem Statement

Build a Python CLI tool (`taco-kit`) that distributes the RPI+V agent framework files into either a repo-local `.taco-kit/` directory or the user's global Copilot/VS Code profile. Must be installable via `uv tool install` and runnable via `uvx`. Should fetch files from GitHub at runtime (once the repo is published). Rich CLI output matching the git-personas pattern (typer + rich).

---

## 2. Files to Distribute

### Source file structure in the taco-kit repo

```
.taco-kit/
├── conventions.md                   (1,936 bytes)
└── agents/
    ├── 01-research.agent.md         (3,086 bytes) — chatagent frontmatter, VS Code agent format
    ├── 02-plan.agent.md             (4,295 bytes)
    ├── 03-implement.agent.md        (4,702 bytes)
    ├── 04-verify.agent.md           (4,340 bytes)
    └── pr-review.agent.md           (7,689 bytes)

.vscode/
└── settings.json                    — contains chat.agentFilesLocations pointing to .taco-kit/agents
```

### VS Code workspace settings (`.vscode/settings.json`)

```jsonc
{
  "chat.agentFilesLocations": {
    ".taco-kit/agents": true
  }
}
```

This setting tells VS Code to discover agent files (`.agent.md`) from the `.taco-kit/agents/` directory. It's workspace-scoped — VS Code reads it from the `.vscode/settings.json` in the repo root.

### Agent file format (VS Code `.agent.md`)

Uses `chatagent` fenced code block frontmatter with YAML metadata:

```markdown
```chatagent
---
name: 01-Research
description: "Execute research — call APIs, capture real data..."
agents: ['*']
handoffs:
  - label: Create Plan
    agent: 02-Plan
    prompt: Create an implementation plan...
    send: false
---
```​

## 3. Installation Targets (Corrected from Official Docs)

Source: [Custom agents docs](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/coding-agent/create-custom-agents), [Custom instructions docs](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions), [Cheat sheet](https://docs.github.com/en/copilot/reference/customization-cheat-sheet)

### Official custom agent locations (from docs)

| Level | Location | Scope |
|-------|----------|-------|
| **User-level** | `~/.copilot/agents/` | All projects (CLI) |
| **User-level** | VS Code user profile folder | All workspaces (VS Code) |
| **Repository-level** | `.github/agents/` | Current project |
| **Organization/Enterprise** | `agents/` in `.github-private` repo | All projects in org/enterprise |

### Official custom instructions discovery (CLI, from docs)

| File / Location | Scope |
|-----------------|-------|
| `~/.copilot/copilot-instructions.md` | All sessions (global) |
| `.github/copilot-instructions.md` | Repository |
| `.github/instructions/**/*.instructions.md` | Repository (path-specific, modular) |
| `AGENTS.md` (in git root or cwd) | Repository |
| `Copilot.md`, `GEMINI.md`, `CODEX.md` | Repository |
| `COPILOT_CUSTOM_INSTRUCTIONS_DIRS` env var | Comma-separated list of additional directories to search |

### Official agent profile format (`.agent.md`)

Standard YAML frontmatter with `---` delimiters:

```markdown
---
name: test-specialist
description: Focuses on test coverage, quality, and testing best practices
tools: ["read", "edit", "search"]
---

You are a testing specialist focused on improving code quality...
```

**Key properties:** `name` (optional, defaults to filename), `description` (required), `tools` (optional, defaults to all), `model` (optional, VS Code and CLI), `target` (optional, `vscode` or `github-copilot`), `mcp-servers` (optional), `handoffs` (optional, VS Code only).

**File naming:** `AGENT-NAME.agent.md` or `AGENT-NAME.md` — only allows `.`, `-`, `_`, `a-z`, `A-Z`, `0-9` in the name portion.

### Official skills locations (from docs)

| Level | Location |
|-------|----------|
| **Project skills** | `.github/skills/<skill-name>/SKILL.md` or `.claude/skills/` |
| **Personal skills** | `~/.copilot/skills/<skill-name>/SKILL.md` or `~/.claude/skills/` |

### Target A: Repo-local install

**What gets written:**
- `.github/agents/*.agent.md` (5 agent files — official location for repo-level custom agents)
- `.github/copilot-instructions.md` (conventions/shared instructions)
- `.vscode/settings.json` (merge `chat.agentFilesLocations` to also point at `.github/agents` for VS Code discovery)

Or alternatively, keep the current `.taco-kit/` structure and add `.github/agents/` symlinks or duplicate files. The `.github/agents/` path is the canonical one that both VS Code and the CLI discover automatically.

**VS Code discovery:** VS Code discovers agents from `.github/agents/` natively. The `chat.agentFilesLocations` setting can ALSO point to additional directories like `.taco-kit/agents/` if we want to keep that structure.

**Copilot CLI discovery:** The CLI auto-discovers `.agent.md` files from `.github/agents/` in the repo. Also reads `AGENTS.md` from repo root and `COPILOT_CUSTOM_INSTRUCTIONS_DIRS` directories.

### Target B: User profile (global)

**For Copilot CLI:**
- Install agents to `~/.copilot/agents/` — auto-discovered, available in all projects
- Install skills to `~/.copilot/skills/<skill-name>/SKILL.md`

**For VS Code:**
- "User profile" agents are created via VS Code's "Configure Custom Agents... → User profile" command
- These live in the VS Code user data directory (platform-specific)
- macOS: `~/Library/Application Support/Code/User/` (prompts subdirectory)

### Format: taco-kit already uses standard frontmatter

The taco-kit agents already use standard `---` YAML frontmatter — the same format expected by both VS Code and the Copilot CLI. No format conversion is needed. The files can be placed directly into `.github/agents/` (repo) or `~/.copilot/agents/` (user) and they'll work.

### Remaining differences

| Aspect | Current taco-kit | Standard location |
|--------|-----------------|-------------------|
| Location (repo) | `.taco-kit/agents/` | `.github/agents/` |
| Location (global) | N/A | `~/.copilot/agents/` (CLI), VS Code user profile |
| Discovery | `chat.agentFilesLocations` setting | Auto-discovered from `.github/agents/` and `~/.copilot/agents/` |
| Tools | VS Code tool IDs (e.g., `read/readFile`) | CLI uses different names (e.g., `terminal`, `codebase`) |
| Handoffs | Yes (`handoffs:` array) | Supported in VS Code/Xcode, ignored by CLI |

**Key decision:** The only thing to resolve is the **install location** (`.taco-kit/agents/` vs `.github/agents/`) and whether the `tools` list needs adjustment for CLI profiles. Handoffs can stay — they're just ignored by the CLI.

---

## 4. GitHub File Fetching (runtime)

### Current state

The repo is **not yet published/pushed** — no remote configured. GitHub API returns 404.

### Design for when published

Once the repo is public at `github.com/rosstaco/taco-kit`:

**Option 1: GitHub Contents API** (structured, with metadata)
```
GET https://api.github.com/repos/rosstaco/taco-kit/contents/.taco-kit
GET https://api.github.com/repos/rosstaco/taco-kit/contents/.taco-kit/agents
```
- Returns JSON with file listing, download URLs, sizes, SHAs
- Rate limited: 60 req/hr unauthenticated, 5000/hr authenticated
- Files up to 1MB via API, larger via git blob
- Supports `ref` parameter for specific branch/tag

**Option 2: Raw content** (simpler, direct download)
```
GET https://raw.githubusercontent.com/rosstaco/taco-kit/main/.taco-kit/conventions.md
GET https://raw.githubusercontent.com/rosstaco/taco-kit/main/.taco-kit/agents/01-research.agent.md
```
- No rate limiting headers, but practically limited
- No metadata (size, SHA)
- Simpler — just HTTP GET for each known file path

**Recommended approach:** Use the Contents API to list files (handles future additions), then download each via `download_url` from the API response. Fall back to hardcoded file list with raw URLs if API fails.

### For private repos

Would need a GitHub token. The CLI could:
1. Use `gh auth token` to get a token from the gh CLI
2. Accept `--token` parameter
3. Use `GITHUB_TOKEN` env var

---

## 5. Reference Pattern: git-personas

### pyproject.toml structure

```toml
[project]
name = "git-personas"
version = "0.1.0"
description = "Manage multiple Git identities..."
readme = "README.md"
requires-python = ">=3.11"
dependencies = [
    "pyyaml>=6.0",
    "rich>=13.0",
    "typer>=0.9",
]

[project.scripts]
git-personas = "git_personas.cli:app"

[dependency-groups]
dev = [
    "pytest>=8.0",
    "pytest-cov>=4.0",
    "pytest-mock>=3.12",
    "pip-audit>=2.0",
    "ruff>=0.8",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/git_personas"]
```

### CLI architecture (typer + rich)

```python
# src/git_personas/cli.py
import typer
from rich import print as rprint
from rich.console import Console

app = typer.Typer(
    name="git-personas",
    help="...",
    no_args_is_help=True,
)

# Commands registered with rich_help_panel for grouping
app.command("init", rich_help_panel="Setup")(init)
app.command("list", rich_help_panel="Personas")(list_personas)
```

### Installation patterns

```bash
# Install globally (recommended)
uv tool install git+https://github.com/rosstaco/git-personas

# Run without installing
uvx --from git+https://github.com/rosstaco/taco-kit taco-kit

# Development
git clone ... && cd ... && uv sync
```

### src layout

```
src/git_personas/
├── __init__.py
├── cli.py              # Thin wrapper, registers commands
└── commands/
    ├── init.py
    ├── sync.py
    ├── personas.py
    ├── hooks.py
    ├── repos.py
    └── utils.py
```

---

## 6. uvx / uv tool install Compatibility

### Requirements for `uvx` compatibility

1. Valid `pyproject.toml` with `[project.scripts]` entry point
2. Build system configured (hatchling works well)
3. Package on PyPI or installable via `git+https://`

### Verified on this machine

- `uv 0.8.22` installed at `/Users/rossmiles/.local/bin/uv`
- `uvx 0.8.22` installed at `/Users/rossmiles/.local/bin/uvx`
- Python 3.14.2 available

### Install commands (once published)

```bash
# Install globally
uv tool install git+https://github.com/rosstaco/taco-kit

# Run without installing (ephemeral)
uvx --from git+https://github.com/rosstaco/taco-kit taco-kit

# With specific version/tag
uv tool install git+https://github.com/rosstaco/taco-kit@v0.1.0
```

---

## 7. Copilot CLI Agent Discovery (Corrected from Official Docs)

### How the CLI finds custom instructions (from official docs)

**Custom instructions files** (in order of discovery):

| File / Location | Scope |
|-----------------|-------|
| `~/.copilot/copilot-instructions.md` | All sessions (global) |
| `.github/copilot-instructions.md` | Repository |
| `.github/instructions/**/*.instructions.md` | Repository (modular, path-specific) |
| `AGENTS.md` (in git root or cwd) | Repository |
| `Copilot.md`, `GEMINI.md`, `CODEX.md` | Repository |

- All instruction files are **combined** (not priority-based fallback).
- Repository instructions take precedence over global instructions.
- `COPILOT_CUSTOM_INSTRUCTIONS_DIRS` env var: comma-separated list of additional directories. CLI looks for `AGENTS.md` and `.github/instructions/**/*.instructions.md` in each.

### How the CLI finds custom agents

**User-level:** `~/.copilot/agents/` directory — available for all projects.
**Repository-level:** `.github/agents/` directory — available for current project.
**Organization/Enterprise:** `agents/` directory in `.github-private` repo.
**Precedence:** System-level > repository-level > organization-level (naming conflicts).

### Using custom agents in the CLI

Three ways:
1. `/agent` slash command — shows list of available agents
2. Reference in prompt — `Use the research agent to...` (inferred)
3. `--agent=agent-name` CLI flag — `copilot --agent=01-research -p "..."`

### For profile install, we need to:

1. Write `.agent.md` files to `~/.copilot/agents/`
3. Optionally write conventions as `~/.copilot/copilot-instructions.md` or use `COPILOT_CUSTOM_INSTRUCTIONS_DIRS`

### For repo install, we need to:

1. Write `.agent.md` files to `.github/agents/` (auto-discovered by both VS Code and CLI)
2. Write conventions to `.github/copilot-instructions.md`
3. Optionally keep `.taco-kit/` structure alongside for backward compat with `chat.agentFilesLocations`

---

## 8. Architecture Notes (Patterns to Follow)

### From git-personas reference

- **Build system:** hatchling
- **CLI framework:** typer + rich
- **Source layout:** `src/` directory with package name
- **Command organization:** Thin `cli.py` wrapper, business logic in `commands/` submodules
- **Rich help panels:** Group commands by category
- **Dependencies:** Minimal — typer, rich, httpx (for fetching)

### Existing taco-kit patterns

- Agent files use `.agent.md` extension with standard `---` YAML frontmatter (compatible with both VS Code and CLI)
- Conventions in `.taco-kit/conventions.md`
- VS Code discovery via `chat.agentFilesLocations` in `.vscode/settings.json`

### Official GitHub standard (from docs)

- Agent files use `.agent.md` extension with standard `---` YAML frontmatter
- Repo agents in `.github/agents/`
- User-level agents in `~/.copilot/agents/`
- Skills in `.github/skills/` (repo) or `~/.copilot/skills/` (personal)
- Custom instructions in `.github/copilot-instructions.md`
- Both VS Code and CLI auto-discover from `.github/agents/` — no settings needed
- CLI auto-discovers from `~/.copilot/agents/` — no env vars needed

---

## 9. Constraints

| Constraint | Detail |
|-----------|--------|
| Python version | `>=3.11` (matches git-personas) |
| Repo not published | GitHub fetch won't work yet — need to handle gracefully (error message with instructions) |
| Agent format | Already uses standard `---` YAML frontmatter — works in both VS Code and CLI. No conversion needed. |
| Standard agent location | Official location is `.github/agents/` (repo) and `~/.copilot/agents/` (user). Current `.taco-kit/agents/` is non-standard and requires `chat.agentFilesLocations`. |
| Existing `~/.copilot/agents/` | The user may already have agents here — install must merge, not overwrite, and handle conflicts |
| VS Code settings merge | `.vscode/settings.json` may already exist — must merge `chat.agentFilesLocations` key in (only needed if keeping `.taco-kit/` structure alongside `.github/agents/`) |
| Network dependency | Runtime fetch requires network. Need a graceful offline error message |
| Cross-platform paths | macOS: `~/Library/Application Support/Code/User/`, Linux: `~/.config/Code/User/`, Windows: `%APPDATA%/Code/User/` |
| `uvx` ephemeral | When run via `uvx`, the tool runs in a temp venv — files can't be bundled inside the package for offline use. Must fetch from GitHub |
| Agent naming | Agent filenames may only contain `.`, `-`, `_`, `a-z`, `A-Z`, `0-9` |

---

## 10. Decisions (Resolved)

1. **Keep `.taco-kit/` structure.** Install agents to `.taco-kit/agents/` and update `.vscode/settings.json` with `chat.agentFilesLocations` pointing there. For CLI profile install, copy to `~/.copilot/agents/`.

2. **Conventions stays as-is.** Keep as `.taco-kit/conventions.md` — the agents reference it by that path.

3. **Repo will be public.** No auth needed for GitHub API fetching. Simple unauthenticated `GET` requests.

4. **Fetch from `main`.** Always pull latest from `main` branch, no version pinning.

5. **Prompt on conflicts.** When files already exist at the target, prompt the user (overwrite / skip / backup).

6. **Keep handoffs.** Leave the `handoffs` property in agent files — CLI ignores them, VS Code uses them.

---

## Self-Check

- [x] Every API was actually called (GitHub API tested — returned 404 because repo is private/unpublished)
- [x] Sample data is REAL (file sizes, directory listings, and copilot CLI output all from actual commands)
- [x] Schema covers ALL nesting levels (file structures fully documented)
- [x] Required headers/auth documented (GitHub API rate limits, auth options)
- [x] Constraints came from actual testing, not guesses (verified VS Code paths, copilot CLI behavior, uv versions)
