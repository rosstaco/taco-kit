"""Tests for taco_kit.installer - file writing, conflicts, settings merge."""

import json
from pathlib import Path

import pytest

from taco_kit.installer import (
    write_file,
    merge_vscode_settings,
    get_profile_agents_dir,
    reset_conflict_policy,
    find_repo_root,
    create_gitignore,
    inline_conventions,
)


SAMPLE_CONTENT = (
    "---\n"
    "name: 01-Research\n"
    'description: "Execute research"\n'
    "---\n"
    "\n"
    "# Research Agent\n"
)


@pytest.fixture(autouse=True)
def _reset_policy():
    """Reset sticky conflict policy before each test."""
    reset_conflict_policy()
    yield
    reset_conflict_policy()


class TestWriteFile:

    def test_creates_new_file(self, tmp_path):
        target = tmp_path / "agents" / "01-research.agent.md"
        result = write_file(target, SAMPLE_CONTENT)
        assert result == "created"
        assert target.read_text() == SAMPLE_CONTENT

    def test_creates_parent_dirs(self, tmp_path):
        target = tmp_path / "deep" / "nested" / "file.md"
        result = write_file(target, "content")
        assert result == "created"
        assert target.exists()

    def test_force_overwrites_without_prompt(self, tmp_path):
        target = tmp_path / "file.md"
        target.write_text("old content")
        result = write_file(target, SAMPLE_CONTENT, force=True)
        assert result == "overwritten"
        assert target.read_text() == SAMPLE_CONTENT

    def test_prompts_on_conflict_overwrite(self, tmp_path, mocker):
        target = tmp_path / "file.md"
        target.write_text("old content")
        mocker.patch("taco_kit.installer._prompt_conflict", return_value="overwrite")
        result = write_file(target, SAMPLE_CONTENT, force=False)
        assert result == "overwritten"
        assert target.read_text() == SAMPLE_CONTENT

    def test_prompts_on_conflict_skip(self, tmp_path, mocker):
        target = tmp_path / "file.md"
        target.write_text("old content")
        mocker.patch("taco_kit.installer._prompt_conflict", return_value="skip")
        result = write_file(target, SAMPLE_CONTENT, force=False)
        assert result == "skipped"
        assert target.read_text() == "old content"

    def test_prompts_on_conflict_backup(self, tmp_path, mocker):
        target = tmp_path / "file.md"
        target.write_text("old content")
        mocker.patch("taco_kit.installer._prompt_conflict", return_value="backup")
        result = write_file(target, SAMPLE_CONTENT, force=False)
        assert result == "backed-up"
        assert target.read_text() == SAMPLE_CONTENT
        bak = tmp_path / "file.md.bak"
        assert bak.exists()
        assert bak.read_text() == "old content"


class TestOverwriteAll:

    def test_overwrite_all_applies_to_subsequent_files(self, tmp_path, mocker):
        """After selecting 'oa', remaining files are overwritten without prompting."""
        import taco_kit.installer as inst
        inst._conflict_policy = "overwrite"

        f1 = tmp_path / "a.md"
        f2 = tmp_path / "b.md"
        f1.write_text("old a")
        f2.write_text("old b")

        r1 = write_file(f1, "new a")
        r2 = write_file(f2, "new b")

        assert r1 == "overwritten"
        assert r2 == "overwritten"
        assert f1.read_text() == "new a"
        assert f2.read_text() == "new b"

    def test_skip_all_applies_to_subsequent_files(self, tmp_path, mocker):
        """After selecting 'sa', remaining files are skipped without prompting."""
        import taco_kit.installer as inst
        inst._conflict_policy = "skip"

        f1 = tmp_path / "a.md"
        f2 = tmp_path / "b.md"
        f1.write_text("old a")
        f2.write_text("old b")

        r1 = write_file(f1, "new a")
        r2 = write_file(f2, "new b")

        assert r1 == "skipped"
        assert r2 == "skipped"
        assert f1.read_text() == "old a"
        assert f2.read_text() == "old b"


class TestMergeVscodeSettings:

    def test_creates_new_settings(self, tmp_path):
        merge_vscode_settings(tmp_path)
        settings_path = tmp_path / ".vscode" / "settings.json"
        assert settings_path.exists()
        data = json.loads(settings_path.read_text())
        assert data["chat.agentFilesLocations"] == {".taco-kit/agents": True}

    def test_merges_into_existing(self, tmp_path):
        vscode_dir = tmp_path / ".vscode"
        vscode_dir.mkdir()
        existing = {"editor.fontSize": 14}
        (vscode_dir / "settings.json").write_text(json.dumps(existing))

        merge_vscode_settings(tmp_path)

        data = json.loads((vscode_dir / "settings.json").read_text())
        assert data["editor.fontSize"] == 14
        assert data["chat.agentFilesLocations"] == {".taco-kit/agents": True}

    def test_preserves_existing_agent_locations(self, tmp_path):
        vscode_dir = tmp_path / ".vscode"
        vscode_dir.mkdir()
        existing = {
            "chat.agentFilesLocations": {".github/agents": True}
        }
        (vscode_dir / "settings.json").write_text(json.dumps(existing))

        merge_vscode_settings(tmp_path)

        data = json.loads((vscode_dir / "settings.json").read_text())
        locs = data["chat.agentFilesLocations"]
        assert locs[".github/agents"] is True
        assert locs[".taco-kit/agents"] is True

    def test_idempotent(self, tmp_path):
        merge_vscode_settings(tmp_path)
        merge_vscode_settings(tmp_path)
        data = json.loads((tmp_path / ".vscode" / "settings.json").read_text())
        assert data["chat.agentFilesLocations"] == {".taco-kit/agents": True}


class TestGetProfileAgentsDir:

    def test_returns_copilot_agents_path(self):
        result = get_profile_agents_dir()
        expected = Path.home() / ".copilot" / "agents"
        assert result == expected


class TestFindRepoRoot:

    def test_finds_git_root_from_subdir(self, tmp_path):
        (tmp_path / ".git").mkdir()
        subdir = tmp_path / "src" / "subdir"
        subdir.mkdir(parents=True)
        result = find_repo_root(subdir)
        assert result == tmp_path

    def test_finds_git_root_from_root(self, tmp_path):
        (tmp_path / ".git").mkdir()
        result = find_repo_root(tmp_path)
        assert result == tmp_path

    def test_returns_start_when_no_git(self, tmp_path):
        subdir = tmp_path / "no-repo"
        subdir.mkdir()
        result = find_repo_root(subdir)
        assert result == subdir.resolve()

    def test_handles_git_worktree_file(self, tmp_path):
        """Worktrees have .git as a file, not a directory."""
        (tmp_path / ".git").write_text("gitdir: /some/path")
        subdir = tmp_path / "src"
        subdir.mkdir()
        result = find_repo_root(subdir)
        assert result == tmp_path


class TestCreateGitignore:

    def test_creates_gitignore_with_star(self, tmp_path):
        taco_dir = tmp_path / ".taco-kit"
        taco_dir.mkdir()
        result = create_gitignore(taco_dir)
        assert result == "created"
        gitignore = taco_dir / ".gitignore"
        assert gitignore.exists()
        assert gitignore.read_text() == "*\n!.gitignore\n"

    def test_uses_write_file_conflict_handling(self, tmp_path, mocker):
        taco_dir = tmp_path / ".taco-kit"
        taco_dir.mkdir()
        (taco_dir / ".gitignore").write_text("old")
        mocker.patch("taco_kit.installer._prompt_conflict", return_value="overwrite")
        result = create_gitignore(taco_dir)
        assert result == "overwritten"
        assert (taco_dir / ".gitignore").read_text() == "*\n!.gitignore\n"


class TestInlineConventions:

    def test_replaces_reference_line(self):
        agent = (
            "# Research Agent\n"
            "\n"
            "**Before starting, read `.taco-kit/conventions.md` for plan storage and project standards rules.**\n"
            "\n"
            "## Context Gathering\n"
        )
        conventions = "## Plan Storage\n\nAll plans go in project/plans/\n"
        result = inline_conventions(agent, conventions)
        assert "`.taco-kit/conventions.md`" not in result
        assert "## Conventions (inlined)" in result
        assert "## Plan Storage" in result
        assert "## Context Gathering" in result

    def test_returns_unchanged_when_no_reference(self):
        agent = "# Some Agent\n\n## Instructions\n"
        conventions = "## Plan Storage\n"
        result = inline_conventions(agent, conventions)
        assert result == agent

    def test_replaces_secondary_citations(self):
        agent = (
            "# Agent\n"
            "\n"
            "**Before starting, read `.taco-kit/conventions.md` for plan storage and project standards rules.**\n"
            "\n"
            "Create `research-findings.md` in the plan folder (per `.taco-kit/conventions.md`) containing:\n"
            "\n"
            "Look for `plan.md` in the plan folder (per `.taco-kit/conventions.md`) or ask the user\n"
        )
        conventions = "## Rules\n"
        result = inline_conventions(agent, conventions)
        assert "`.taco-kit/conventions.md`" not in result
        assert "(per Conventions section above)" in result
        assert result.count("(per Conventions section above)") == 2

    def test_preserves_surrounding_content(self):
        agent = (
            "---\nname: 01-Research\n---\n"
            "\n"
            "# Research Agent\n"
            "\n"
            "**Before starting, read `.taco-kit/conventions.md` for plan storage and project standards rules.**\n"
            "\n"
            "## Gate Check\n"
        )
        conventions = "## Rules\n\nFollow them.\n"
        result = inline_conventions(agent, conventions)
        assert result.startswith("---\nname: 01-Research\n---\n")
        assert "## Gate Check\n" in result
