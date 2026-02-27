"""Tests for taco_kit.github - GitHub file fetching."""

import httpx
import pytest

from taco_kit.github import TacoKitError, fetch_taco_kit_files, load_taco_kit_files_from_path, TACO_KIT_FILES


SAMPLE_AGENT = (
    "---\n"
    "name: 01-Research\n"
    'description: "Execute research"\n'
    "agents: ['*']\n"
    "---\n"
    "\n"
    "# Research Agent\n"
)

SAMPLE_CONVENTIONS = (
    "# Conventions\n"
    "\n"
    "Shared conventions that all agents follow.\n"
)


def _resp(status_code=200, text=""):
    return httpx.Response(
        status_code=status_code,
        text=text,
        request=httpx.Request("GET", "https://example.com"),
    )


class TestFetchTacoKitFiles:

    def test_returns_all_6_files(self, mocker):
        def mock_get(url, **kw):
            if "conventions" in url:
                return _resp(text=SAMPLE_CONVENTIONS)
            return _resp(text=SAMPLE_AGENT)

        mocker.patch("httpx.get", side_effect=mock_get)
        result = fetch_taco_kit_files()

        assert len(result) == 6
        paths = [r[0] for r in result]
        assert ".taco-kit/conventions.md" in paths
        assert ".taco-kit/agents/01-research.agent.md" in paths
        assert ".taco-kit/agents/pr-review.agent.md" in paths
        for _, content in result:
            assert len(content) > 0

    def test_handles_network_error(self, mocker):
        mocker.patch("httpx.get", side_effect=httpx.ConnectError("refused"))
        with pytest.raises(TacoKitError, match="(?i)reach|network|connect"):
            fetch_taco_kit_files()

    def test_handles_404(self, mocker):
        mocker.patch("httpx.get", return_value=_resp(status_code=404))
        with pytest.raises(TacoKitError, match="(?i)not found|404"):
            fetch_taco_kit_files()


class TestTacoKitFilesConstant:

    def test_contains_conventions(self):
        assert ".taco-kit/conventions.md" in TACO_KIT_FILES

    def test_contains_5_agents(self):
        agents = [f for f in TACO_KIT_FILES if "agents/" in f]
        assert len(agents) == 5

    def test_all_agents_end_with_agent_md(self):
        for f in TACO_KIT_FILES:
            if "agents/" in f:
                assert f.endswith(".agent.md")


class TestLoadFromPath:

    def _create_source(self, tmp_path):
        """Create a minimal taco-kit source directory."""
        for file_path in TACO_KIT_FILES:
            p = tmp_path / file_path
            p.parent.mkdir(parents=True, exist_ok=True)
            if "conventions" in file_path:
                p.write_text(SAMPLE_CONVENTIONS)
            else:
                p.write_text(SAMPLE_AGENT)

    def test_loads_all_6_files(self, tmp_path):
        self._create_source(tmp_path)
        result = load_taco_kit_files_from_path(str(tmp_path))
        assert len(result) == 6
        paths = [r[0] for r in result]
        assert ".taco-kit/conventions.md" in paths
        assert ".taco-kit/agents/01-research.agent.md" in paths

    def test_content_matches_source(self, tmp_path):
        self._create_source(tmp_path)
        result = load_taco_kit_files_from_path(str(tmp_path))
        conventions = [c for p, c in result if "conventions" in p][0]
        assert "Shared conventions" in conventions

    def test_raises_on_missing_dir(self):
        with pytest.raises(TacoKitError, match="not found"):
            load_taco_kit_files_from_path("/nonexistent/path")

    def test_raises_on_missing_file(self, tmp_path):
        # Create only some files
        (tmp_path / ".taco-kit").mkdir()
        (tmp_path / ".taco-kit" / "conventions.md").write_text("x")
        with pytest.raises(TacoKitError, match="not found"):
            load_taco_kit_files_from_path(str(tmp_path))
