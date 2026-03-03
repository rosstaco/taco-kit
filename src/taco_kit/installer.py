"""File writing, conflict handling, and VS Code settings merging."""

from __future__ import annotations

import json
import re
from pathlib import Path

from rich.console import Console
from rich.prompt import Prompt

_console = Console(stderr=True)

# Sticky "all" choice — once set, applies to remaining files
_conflict_policy: str | None = None


def reset_conflict_policy() -> None:
    """Reset the sticky conflict policy (for use between runs / in tests)."""
    global _conflict_policy
    _conflict_policy = None


def _prompt_conflict(path: Path) -> str:
    """Ask user what to do with an existing file.

    Returns: 'overwrite' | 'skip' | 'backup'
    Sets sticky policy on 'oa' (overwrite all) or 'sa' (skip all).
    """
    global _conflict_policy

    if _conflict_policy is not None:
        return _conflict_policy

    choice = Prompt.ask(
        f"[yellow]File exists:[/] {path.name}\n"
        "[dim]o[/]=overwrite  [dim]s[/]=skip  [dim]b[/]=backup  "
        "[dim]oa[/]=overwrite all  [dim]sa[/]=skip all",
        choices=["o", "s", "b", "oa", "sa"],
        default="s",
    )

    mapping = {
        "o": "overwrite",
        "s": "skip",
        "b": "backup",
        "oa": "overwrite",
        "sa": "skip",
    }

    if choice == "oa":
        _conflict_policy = "overwrite"
    elif choice == "sa":
        _conflict_policy = "skip"

    return mapping[choice]


def write_file(target_path: Path, content: str, force: bool = False) -> str:
    """Write content to target_path with conflict handling.

    Returns:
        'created' | 'overwritten' | 'skipped' | 'backed-up'
    """
    target_path.parent.mkdir(parents=True, exist_ok=True)

    if target_path.exists():
        if force:
            target_path.write_text(content)
            return "overwritten"

        choice = _prompt_conflict(target_path)

        if choice == "skip":
            return "skipped"
        elif choice == "backup":
            bak_path = target_path.with_suffix(target_path.suffix + ".bak")
            bak_path.write_text(target_path.read_text())
            target_path.write_text(content)
            return "backed-up"
        else:  # overwrite
            target_path.write_text(content)
            return "overwritten"

    target_path.write_text(content)
    return "created"


def _parse_jsonc(text: str) -> dict:
    """Parse JSONC (JSON with comments and trailing commas) as used by VS Code."""
    text = re.sub(r"//.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.DOTALL)
    text = re.sub(r",\s*([\]\}])", r"\1", text)
    return json.loads(text)


def merge_vscode_settings(repo_root: Path) -> None:
    """Ensure .vscode/settings.json has chat.agentFilesLocations pointing to .taco-kit/agents."""
    vscode_dir = repo_root / ".vscode"
    settings_path = vscode_dir / "settings.json"

    vscode_dir.mkdir(parents=True, exist_ok=True)

    if settings_path.exists():
        data = _parse_jsonc(settings_path.read_text())
    else:
        data = {}

    locations = data.get("chat.agentFilesLocations", {})
    locations[".taco-kit/agents"] = True
    data["chat.agentFilesLocations"] = locations

    settings_path.write_text(json.dumps(data, indent=2) + "\n")


def get_profile_agents_dir() -> Path:
    """Return ~/.copilot/agents/ path."""
    return Path.home() / ".copilot" / "agents"


def find_repo_root(start: Path) -> Path:
    """Walk up from start looking for .git. Returns git root or start with warning."""
    resolved = start.resolve()
    # Check start itself first
    if (resolved / ".git").exists():
        return resolved
    for parent in resolved.parents:
        if (parent / ".git").exists():
            return parent
    _console.print("[yellow]Warning:[/] No git repository found. Using current directory.")
    return resolved


def create_gitignore(taco_kit_dir: Path) -> str:
    """Create .gitignore inside .taco-kit/ to exclude from source control."""
    return write_file(taco_kit_dir / ".gitignore", "*\n!.gitignore\n")


_CONVENTIONS_REF_PATTERN = re.compile(
    r"^\*\*Before starting, read `.taco-kit/conventions\.md`.*\*\*$",
    re.MULTILINE,
)

_CONVENTIONS_CITE_PATTERN = re.compile(
    r"\(per `\.taco-kit/conventions\.md`\)",
)


def inline_conventions(agent_content: str, conventions_content: str) -> str:
    """Replace the conventions.md reference line with inlined content."""
    replacement = f"## Conventions (inlined)\n\n{conventions_content}"
    result, count = _CONVENTIONS_REF_PATTERN.subn(replacement, agent_content, count=1)
    if count > 0:
        result = _CONVENTIONS_CITE_PATTERN.sub("(per Conventions section above)", result)
    return result if count > 0 else agent_content
