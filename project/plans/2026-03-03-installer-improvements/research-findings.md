# Research Findings: Installer Improvements

## Date: 2026-03-03

## Problem Statement

The taco-kit installer needs improvements for real-world usage across VS Code and Copilot CLI targets. Key gaps: no gitignore for local-only installs, installs to subfolders instead of repo root, conventions.md not available in CLI profile installs, and VS Code settings created unnecessarily for CLI-only installs.

## Real API Responses

N/A — no external APIs involved. This is a local tooling change.

## Schema Table

N/A — no data structures from external sources. Relevant internal structures documented in Architecture Notes.

## Infrastructure State

### Copilot CLI Custom Instruction Locations (from official docs)
- `AGENTS.md` (git root & cwd) — auto-loaded
- `.github/copilot-instructions.md` — auto-loaded  
- `.github/instructions/**/*.instructions.md` — auto-loaded with `applyTo` glob
- `$HOME/.copilot/copilot-instructions.md` — auto-loaded
- **`.taco-kit/conventions.md` is NOT auto-loaded by the CLI**

Source: https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-custom-instructions

### Copilot CLI Agent Locations
- `.github/agents/*.agent.md` — project-level
- `~/.copilot/agents/*.agent.md` — user-level (profile)

### Copilot CLI Skill Locations
- `.github/skills/*/SKILL.md` — project-level
- `~/.copilot/skills/*/SKILL.md` — user-level

Source: https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/create-skills

### VS Code Agent Discovery
- `.github/agents/` — default
- Custom paths via `chat.agentFilesLocations` in `.vscode/settings.json`
- `.code-workspace` file can also hold settings

Source: https://code.visualstudio.com/docs/copilot/customization/custom-agents

## Constraints List

- All agents reference `conventions.md` with: `**Before starting, read \`.taco-kit/conventions.md\` for plan storage and project standards rules.**`
- For CLI profile installs (`~/.copilot/agents/`), `.taco-kit/conventions.md` does not exist — the conventions must be inlined into each agent file
- Workspace settings (`.code-workspace`) are an alternative to `.vscode/settings.json` for agent discovery
- The `chat.agentFilesLocations` VS Code setting accepts an array of `{ "pattern": "path" }` objects
- Git root detection: Python's `pathlib` can walk up parents looking for `.git` directory
- The `.gitignore` inside `.taco-kit/` needs `!.gitignore` to not ignore itself

## Architecture Notes

### Current File Structure
```
src/taco_kit/
├── __init__.py
├── cli.py              ← Typer app entry point
├── commands/
│   └── init.py         ← init_cmd(), _install_repo(), _install_profile()
├── github.py           ← fetch_taco_kit_files(), load_taco_kit_files_from_path()
└── installer.py        ← write_file(), merge_vscode_settings()
```

### Existing Patterns
- **CLI framework:** Typer with Rich console output
- **File operations:** `write_file()` in `installer.py` handles all file creation with conflict resolution
- **Settings merging:** `merge_vscode_settings()` parses JSONC and patches settings
- **Test framework:** pytest with tests in `tests/` mirroring `src/` structure
- **Package management:** `pyproject.toml` with `uv`

### Current Installer Flow
1. Determine target (VS Code / CLI / Both) via prompt or flags
2. Fetch files from GitHub or local path
3. For VS Code: write all files to `{path}/.taco-kit/`, patch `.vscode/settings.json`
4. For CLI: write agent files only to `~/.copilot/agents/` (skips conventions.md)

### Key Function Signatures
- `write_file(target_path: Path, content: str, force: bool) -> str`
- `merge_vscode_settings(repo_root: Path) -> None`
- `fetch_taco_kit_files() -> list[tuple[str, str]]` — returns `(relative_path, content)` pairs
- `_install_repo(files, repo_root, force) -> list[tuple[str, str]]`
- `_install_profile(files, force) -> list[tuple[str, str]]`

## Open Questions

None — all resolved with user during context gathering.
