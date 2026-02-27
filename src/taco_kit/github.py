"""Fetch taco-kit agent files from GitHub."""

from __future__ import annotations

import httpx


class TacoKitError(Exception):
    """Raised when taco-kit encounters an error."""


REPO = "rosstaco/taco-kit"
BRANCH = "main"
BASE_RAW = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}"

# Hardcoded file list — simpler than recursive API traversal, no rate limits.
TACO_KIT_FILES = [
    ".taco-kit/conventions.md",
    ".taco-kit/agents/01-research.agent.md",
    ".taco-kit/agents/02-plan.agent.md",
    ".taco-kit/agents/03-implement.agent.md",
    ".taco-kit/agents/04-verify.agent.md",
    ".taco-kit/agents/pr-review.agent.md",
]


def load_taco_kit_files_from_path(source: str) -> list[tuple[str, str]]:
    """Load taco-kit files from a local filesystem path.

    Args:
        source: Path to a directory containing .taco-kit/ (e.g. a repo checkout).

    Returns:
        List of (relative_path, content) tuples.

    Raises:
        TacoKitError: If the source directory or expected files don't exist.
    """
    from pathlib import Path

    source_dir = Path(source).resolve()
    if not source_dir.is_dir():
        raise TacoKitError(f"Source directory not found: {source_dir}")

    results: list[tuple[str, str]] = []
    for file_path in TACO_KIT_FILES:
        full_path = source_dir / file_path
        if not full_path.is_file():
            raise TacoKitError(
                f"Expected file not found: {full_path}\n"
                f"Make sure {source_dir} contains a .taco-kit/ directory."
            )
        results.append((file_path, full_path.read_text()))

    return results


def fetch_taco_kit_files() -> list[tuple[str, str]]:
    """Fetch all taco-kit files from GitHub.

    Returns:
        List of (relative_path, content) tuples.

    Raises:
        TacoKitError: On network failure or missing files.
    """
    results: list[tuple[str, str]] = []

    for file_path in TACO_KIT_FILES:
        url = f"{BASE_RAW}/{file_path}"
        try:
            response = httpx.get(url, timeout=30, follow_redirects=True)
        except httpx.ConnectError as e:
            raise TacoKitError(
                f"Could not reach GitHub. Check your network connection.\n"
                f"URL: {url}\n"
                f"Error: {e}"
            ) from e
        except httpx.HTTPError as e:
            raise TacoKitError(
                f"Network error fetching {file_path}: {e}"
            ) from e

        if response.status_code == 404:
            raise TacoKitError(
                f"File not found (404): {file_path}\n"
                f"The taco-kit repo may not be published yet.\n"
                f"URL: https://github.com/{REPO}"
            )

        if response.status_code != 200:
            raise TacoKitError(
                f"Unexpected HTTP {response.status_code} fetching {file_path}"
            )

        results.append((file_path, response.text))

    return results
