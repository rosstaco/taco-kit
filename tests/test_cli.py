"""Integration tests for taco-kit CLI."""

import json
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from taco_kit.cli import app
from taco_kit.github import TACO_KIT_FILES


runner = CliRunner()

SAMPLE_AGENT = (
    "---\n"
    "name: 01-Research\n"
    'description: "Execute research"\n'
    "---\n"
    "\n"
    "# Research Agent\n"
)

SAMPLE_CONVENTIONS = (
    "# Conventions\n"
    "\n"
    "Shared conventions that all agents follow.\n"
)


def _mock_fetch(mocker):
    """Set up mock for GitHub fetching."""
    def mock_get(url, **kw):
        if "conventions" in url:
            text = SAMPLE_CONVENTIONS
        else:
            text = SAMPLE_AGENT
        return httpx.Response(
            status_code=200, text=text,
            request=httpx.Request("GET", url),
        )
    mocker.patch("httpx.get", side_effect=mock_get)


class TestInitRepoMode:

    def test_init_creates_taco_kit_files(self, tmp_path, mocker):
        _mock_fetch(mocker)
        result = runner.invoke(app, ["init", "--vscode", "--path", str(tmp_path), "--force"], input="y\n")

        assert result.exit_code == 0

        # Check agent files
        agents_dir = tmp_path / ".taco-kit" / "agents"
        assert (agents_dir / "01-research.agent.md").exists()
        assert (agents_dir / "02-plan.agent.md").exists()
        assert (agents_dir / "03-implement.agent.md").exists()
        assert (agents_dir / "04-verify.agent.md").exists()
        assert (agents_dir / "pr-review.agent.md").exists()

        # Check conventions
        assert (tmp_path / ".taco-kit" / "conventions.md").exists()

        # Check .vscode/settings.json
        settings = json.loads((tmp_path / ".vscode" / "settings.json").read_text())
        assert settings["chat.agentFilesLocations"][".taco-kit/agents"] is True

    def test_init_output_contains_summary(self, tmp_path, mocker):
        _mock_fetch(mocker)
        result = runner.invoke(app, ["init", "--vscode", "--path", str(tmp_path), "--force"], input="y\n")

        assert result.exit_code == 0
        assert "Installation Summary" in result.output
        assert "created" in result.output
        assert "Done" in result.output


class TestInitProfileMode:

    def test_init_profile_writes_to_copilot_agents(self, tmp_path, mocker):
        _mock_fetch(mocker)
        mocker.patch(
            "taco_kit.commands.init.get_profile_agents_dir",
            return_value=tmp_path / ".copilot" / "agents",
        )

        result = runner.invoke(app, ["init", "--profile", "--force"])

        assert result.exit_code == 0

        agents_dir = tmp_path / ".copilot" / "agents"
        assert (agents_dir / "01-research.agent.md").exists()
        assert (agents_dir / "pr-review.agent.md").exists()

        # Conventions should NOT be in profile mode
        assert not (agents_dir / "conventions.md").exists()

    def test_profile_output_mentions_copilot_cli(self, tmp_path, mocker):
        _mock_fetch(mocker)
        mocker.patch(
            "taco_kit.commands.init.get_profile_agents_dir",
            return_value=tmp_path / ".copilot" / "agents",
        )

        result = runner.invoke(app, ["init", "--profile", "--force"])
        assert "copilot" in result.output.lower()


class TestInitBothMode:

    def test_both_installs_repo_and_profile(self, tmp_path, mocker):
        _mock_fetch(mocker)
        profile_dir = tmp_path / "profile" / ".copilot" / "agents"
        mocker.patch(
            "taco_kit.commands.init.get_profile_agents_dir",
            return_value=profile_dir,
        )

        result = runner.invoke(app, ["init", "--both", "--path", str(tmp_path), "--force"], input="y\n")

        assert result.exit_code == 0

        # Repo files
        assert (tmp_path / ".taco-kit" / "agents" / "01-research.agent.md").exists()
        assert (tmp_path / ".taco-kit" / "conventions.md").exists()
        settings = json.loads((tmp_path / ".vscode" / "settings.json").read_text())
        assert settings["chat.agentFilesLocations"][".taco-kit/agents"] is True

        # Profile files
        assert (profile_dir / "01-research.agent.md").exists()
        assert (profile_dir / "pr-review.agent.md").exists()


class TestInteractivePrompt:

    def test_interactive_selects_vscode(self, tmp_path, mocker):
        _mock_fetch(mocker)
        result = runner.invoke(
            app,
            ["init", "--path", str(tmp_path), "--force"],
            input="1\ny\n",
        )
        assert result.exit_code == 0
        assert (tmp_path / ".taco-kit" / "agents" / "01-research.agent.md").exists()

    def test_interactive_selects_cli(self, tmp_path, mocker):
        _mock_fetch(mocker)
        profile_dir = tmp_path / "profile" / ".copilot" / "agents"
        mocker.patch(
            "taco_kit.commands.init.get_profile_agents_dir",
            return_value=profile_dir,
        )
        result = runner.invoke(
            app,
            ["init", "--force"],
            input="2\n",
        )
        assert result.exit_code == 0
        assert (profile_dir / "01-research.agent.md").exists()


class TestCliHelp:

    def test_no_args_shows_help(self):
        result = runner.invoke(app, [])
        assert result.exit_code in (0, 2)
        assert "init" in result.output

    def test_help_flag(self):
        result = runner.invoke(app, ["--help"])
        assert result.exit_code == 0
        assert "Setup" in result.output
        assert "init" in result.output

    def test_version_flag(self):
        result = runner.invoke(app, ["--version"])
        assert result.exit_code == 0
        assert "0.2.0" in result.output


class TestErrorHandling:

    def test_network_error_shows_panel(self, mocker):
        mocker.patch("httpx.get", side_effect=httpx.ConnectError("refused"))
        result = runner.invoke(app, ["init", "--vscode"], input="y\n")

        assert result.exit_code == 1
        assert "Error" in result.output or "reach" in result.output.lower()


class TestSourceFlag:
    """Tests using --source to load from local filesystem."""

    @staticmethod
    def _create_source(tmp_path):
        for file_path in TACO_KIT_FILES:
            p = tmp_path / "source" / file_path
            p.parent.mkdir(parents=True, exist_ok=True)
            if "conventions" in file_path:
                p.write_text("# Conventions\n\nShared conventions.\n")
            else:
                p.write_text('---\nname: test\ndescription: "test"\n---\n\n# Agent\n')

    def test_init_with_source_repo_mode(self, tmp_path):
        self._create_source(tmp_path)
        target = tmp_path / "target"
        target.mkdir()

        result = runner.invoke(app, [
            "init",
            "--vscode",
            "--source", str(tmp_path / "source"),
            "--path", str(target),
            "--force",
        ], input="y\n")

        assert result.exit_code == 0
        assert (target / ".taco-kit" / "agents" / "01-research.agent.md").exists()
        assert (target / ".taco-kit" / "conventions.md").exists()
        settings = json.loads((target / ".vscode" / "settings.json").read_text())
        assert settings["chat.agentFilesLocations"][".taco-kit/agents"] is True

    def test_init_with_source_profile_mode(self, tmp_path, mocker):
        self._create_source(tmp_path)
        profile_dir = tmp_path / "profile" / ".copilot" / "agents"
        mocker.patch(
            "taco_kit.commands.init.get_profile_agents_dir",
            return_value=profile_dir,
        )

        result = runner.invoke(app, [
            "init",
            "--profile",
            "--source", str(tmp_path / "source"),
            "--force",
        ])

        assert result.exit_code == 0
        assert (profile_dir / "01-research.agent.md").exists()
        assert not (profile_dir / "conventions.md").exists()


class TestNoSourceFlag:
    """Tests for --no-source flag and gitignore creation."""

    def test_no_source_creates_gitignore(self, tmp_path, mocker):
        _mock_fetch(mocker)
        result = runner.invoke(app, [
            "init", "--vscode", "--path", str(tmp_path), "--force", "--no-source",
        ])
        assert result.exit_code == 0
        gitignore = tmp_path / ".taco-kit" / ".gitignore"
        assert gitignore.exists()
        assert "*" in gitignore.read_text()
        assert not (tmp_path / ".vscode" / "settings.json").exists()

    def test_no_source_prints_vscode_uri(self, tmp_path, mocker):
        _mock_fetch(mocker)
        result = runner.invoke(app, [
            "init", "--vscode", "--path", str(tmp_path), "--force", "--no-source",
        ])
        assert result.exit_code == 0
        assert "vscode://settings/chat.agentFilesLocations" in result.output
        assert "Manual step required" in result.output

    def test_init_with_real_repo_source(self, tmp_path):
        """Use the actual taco-kit repo as --source (the real test)."""
        repo_root = Path(__file__).parent.parent
        target = tmp_path / "target"
        target.mkdir()

        result = runner.invoke(app, [
            "init",
            "--vscode",
            "--source", str(repo_root),
            "--path", str(target),
            "--force",
        ], input="y\n")

        assert result.exit_code == 0
        assert (target / ".taco-kit" / "agents" / "01-research.agent.md").exists()
        assert (target / ".taco-kit" / "agents" / "pr-review.agent.md").exists()
        assert (target / ".taco-kit" / "conventions.md").exists()

        content = (target / ".taco-kit" / "agents" / "01-research.agent.md").read_text()
        assert "Research Agent" in content
