"""taco-kit init command - fetch and install agents."""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from taco_kit.github import TacoKitError, fetch_taco_kit_files, load_taco_kit_files_from_path
from taco_kit.installer import (
    write_file,
    merge_vscode_settings,
    get_profile_agents_dir,
    find_repo_root,
    create_gitignore,
    inline_conventions,
)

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
    """Install files to repo .taco-kit/."""
    results: list[tuple[str, str]] = []
    for rel_path, content in files:
        target = repo_root / rel_path
        status = write_file(target, content, force=force)
        results.append((rel_path, status))
    return results


def _install_profile(files: list[tuple[str, str]], force: bool) -> list[tuple[str, str]]:
    """Install agent files to ~/.copilot/agents/ with conventions inlined."""
    profile_dir = get_profile_agents_dir()

    # Extract conventions content for inlining
    conventions_content = ""
    for rel_path, content in files:
        if rel_path.endswith("conventions.md"):
            conventions_content = content
            break

    results: list[tuple[str, str]] = []
    for rel_path, content in files:
        if "/agents/" not in rel_path:
            continue
        if conventions_content:
            content = inline_conventions(content, conventions_content)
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
        ".", "--path", "-p", help="Target repo directory (default: git root)"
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
    both_flag: bool = typer.Option(
        False, "--both", help="Install to repo and profile (skip prompt)"
    ),
    no_source: bool = typer.Option(
        False, "--no-source", help="Don't include .taco-kit in source control"
    ),
) -> None:
    """Fetch and install taco-kit agents into a repo or your Copilot profile."""
    # Step 4: resolve to git root when no --path provided
    if path == ".":
        repo_root = find_repo_root(Path.cwd())
    else:
        repo_root = Path(path).resolve()

    # Determine target: flags override interactive prompt
    if both_flag:
        target = TARGET_BOTH
    elif profile:
        target = TARGET_CLI
    elif vscode:
        target = TARGET_VSCODE
    else:
        target = _ask_target()

    # Step 5: ask about source control for VS Code installs
    include_in_source = True
    if target in (TARGET_VSCODE, TARGET_BOTH):
        if no_source:
            include_in_source = False
        else:
            choice = Prompt.ask(
                "Include .taco-kit in source control?",
                choices=["y", "n"],
                default="y",
            )
            include_in_source = choice == "y"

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
    show_vscode_uri = False

    if target in (TARGET_VSCODE, TARGET_BOTH):
        results.extend(_install_repo(files, repo_root, force))

        # Step 5 + 7: handle source control choice
        if include_in_source:
            merge_vscode_settings(repo_root)
            results.append((".vscode/settings.json", "updated"))
        else:
            taco_kit_dir = repo_root / ".taco-kit"
            status = create_gitignore(taco_kit_dir)
            results.append((".taco-kit/.gitignore", status))
            show_vscode_uri = True

    if target in (TARGET_CLI, TARGET_BOTH):
        profile_results = _install_profile(files, force)
        if target == TARGET_BOTH:
            profile_results = [(f"profile:{p}", s) for p, s in profile_results]
        results.extend(profile_results)

    _print_summary(results, target, repo_root)

    if show_vscode_uri:
        console.print(
            Panel(
                "[bold]Configure VS Code agent discovery:[/]\n\n"
                "Open: [cyan link=vscode://settings/chat.agentFilesLocations]"
                "vscode://settings/chat.agentFilesLocations[/]\n\n"
                'Add: [green]{ "pattern": ".taco-kit/agents" }[/]',
                title="[yellow]Manual step required[/]",
                border_style="yellow",
            )
        )
