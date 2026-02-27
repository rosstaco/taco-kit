"""taco-kit init command - fetch and install agents."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from taco_kit.github import TacoKitError, fetch_taco_kit_files, load_taco_kit_files_from_path
from taco_kit.installer import write_file, merge_vscode_settings, get_profile_agents_dir

console = Console()

TARGET_VSCODE = "vscode"
TARGET_CLI = "cli"
TARGET_BOTH = "both"


def _ask_target() -> str:
    """Ask the user where to install agents."""
    console.print()
    console.print("[bold]Where would you like to install the agents?[/]")
    console.print()
    console.print("  [cyan]1[/] → [bold]VS Code[/] (repo)        Install to .taco-kit/ in the current repo")
    console.print("  [cyan]2[/] → [bold]Copilot CLI[/] (profile)  Install to ~/.copilot/agents/ for all projects")
    console.print("  [cyan]3[/] → [bold]Both[/]                   Install to repo and profile")
    console.print()

    choice = Prompt.ask(
        "Select",
        choices=["1", "2", "3"],
        default="1",
    )

    return {
        "1": TARGET_VSCODE,
        "2": TARGET_CLI,
        "3": TARGET_BOTH,
    }[choice]


def _install_repo(files: list[tuple[str, str]], repo_root: Path, force: bool) -> list[tuple[str, str]]:
    """Install files to repo .taco-kit/ and merge .vscode/settings.json."""
    results: list[tuple[str, str]] = []
    for rel_path, content in files:
        target = repo_root / rel_path
        status = write_file(target, content, force=force)
        results.append((rel_path, status))
    merge_vscode_settings(repo_root)
    results.append((".vscode/settings.json", "updated"))
    return results


def _install_profile(files: list[tuple[str, str]], force: bool) -> list[tuple[str, str]]:
    """Install agent files to ~/.copilot/agents/."""
    profile_dir = get_profile_agents_dir()
    results: list[tuple[str, str]] = []
    for rel_path, content in files:
        if "/agents/" not in rel_path:
            continue
        filename = Path(rel_path).name
        target = profile_dir / filename
        status = write_file(target, content, force=force)
        results.append((rel_path, status))
    return results


def _print_summary(results: list[tuple[str, str]], target: str, repo_root: Path) -> None:
    """Print the installation summary table and done panel."""
    table = Table(title="Installation Summary", show_header=True)
    table.add_column("File", style="cyan")
    table.add_column("Target", style="dim")
    table.add_column("Status", style="green")

    status_styles = {
        "created": "[green]created[/]",
        "overwritten": "[yellow]overwritten[/]",
        "skipped": "[dim]skipped[/]",
        "backed-up": "[blue]backed up[/]",
        "updated": "[green]updated[/]",
    }

    for file_path, status in results:
        display_path = Path(file_path).name
        if ".vscode" in file_path:
            loc = "repo"
        elif target == TARGET_BOTH:
            loc = "profile" if file_path.startswith("profile:") else "repo"
            file_path = file_path.removeprefix("profile:")
            display_path = Path(file_path).name
        elif target == TARGET_CLI:
            loc = "profile"
        else:
            loc = "repo"
            display_path = file_path
        table.add_row(display_path, loc, status_styles.get(status, status))

    console.print()
    console.print(table)

    created_count = sum(1 for _, s in results if s in ("created", "overwritten", "updated"))
    console.print()

    tips: list[str] = []
    if target in (TARGET_VSCODE, TARGET_BOTH):
        tips.append(f"VS Code: Agents appear in Chat automatically (in {repo_root}).")
    if target in (TARGET_CLI, TARGET_BOTH):
        tips.append("Copilot CLI: Use [cyan]copilot --agent=01-Research[/] or [cyan]/agent[/] in interactive mode.")

    console.print(
        Panel(
            f"[green]{created_count} files installed[/]\n\n" + "\n".join(tips),
            title="[green]Done[/]",
            border_style="green",
        )
    )


def init_cmd(
    path: str = typer.Option(
        ".", "--path", "-p", help="Target repo directory (default: current)"
    ),
    force: bool = typer.Option(
        False, "--force", "-f", help="Overwrite existing files without prompting"
    ),
    source: str = typer.Option(
        "", "--source", "-s", help="Load files from a local path instead of GitHub"
    ),
    vscode: bool = typer.Option(
        False, "--vscode", help="Install to repo only (skip prompt)"
    ),
    profile: bool = typer.Option(
        False, "--profile", help="Install to ~/.copilot/agents/ only (skip prompt)"
    ),
    both: bool = typer.Option(
        False, "--both", help="Install to repo and profile (skip prompt)"
    ),
) -> None:
    """Fetch and install taco-kit agents into a repo or your Copilot profile."""
    repo_root = Path(path).resolve()

    # Determine target: flags override interactive prompt
    if both:
        target = TARGET_BOTH
    elif profile:
        target = TARGET_CLI
    elif vscode:
        target = TARGET_VSCODE
    else:
        target = _ask_target()

    # Header
    target_labels = {
        TARGET_VSCODE: str(repo_root),
        TARGET_CLI: "~/.copilot/agents/",
        TARGET_BOTH: f"{repo_root} + ~/.copilot/agents/",
    }
    console.print(
        Panel(
            f"[bold]Installing taco-kit agents[/]\n"
            f"Target: [cyan]{target_labels[target]}[/]",
            title="[green]taco-kit[/]",
            border_style="green",
        )
    )

    # Fetch files
    if source:
        source_label = f"Loading from [cyan]{source}[/]"
    else:
        source_label = "Fetching from [cyan]GitHub[/]"

    with console.status(f"[bold green]{source_label}..."):
        try:
            if source:
                files = load_taco_kit_files_from_path(source)
            else:
                files = fetch_taco_kit_files()
        except TacoKitError as e:
            console.print(
                Panel(
                    str(e),
                    title="[red]Error[/]",
                    border_style="red",
                )
            )
            raise typer.Exit(code=1)

    # Install based on target
    results: list[tuple[str, str]] = []

    if target in (TARGET_VSCODE, TARGET_BOTH):
        results.extend(_install_repo(files, repo_root, force))

    if target in (TARGET_CLI, TARGET_BOTH):
        profile_results = _install_profile(files, force)
        if target == TARGET_BOTH:
            # Prefix to distinguish in summary
            profile_results = [(f"profile:{p}", s) for p, s in profile_results]
        results.extend(profile_results)

    _print_summary(results, target, repo_root)
