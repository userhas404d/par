"""Tests for global config loading and integration."""

from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from . import cli, config


# --- Config loading tests ---


def test_load_config_missing_file():
    """Missing config file returns all defaults."""
    with patch.object(config, "_get_config_path", return_value=Path("/nonexistent/.par.yaml")):
        cfg = config.load_config()
    assert cfg.ide == {}
    assert cfg.defaults.pull_default is False
    assert cfg.defaults.open_after_create is False
    assert cfg.defaults.base_branch is None
    assert cfg.data_dir is None
    assert cfg.tmux.default_shell is None


def test_load_config_empty_file(tmp_path):
    """Empty config file returns all defaults."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text("")
    with patch.object(config, "_get_config_path", return_value=config_file):
        cfg = config.load_config()
    assert cfg.ide == {}
    assert cfg.defaults.pull_default is False


def test_load_config_full(tmp_path):
    """Full config file is parsed correctly."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text(
        """\
ide:
  code: code-insiders
  cursor: cursor

defaults:
  pull_default: true
  open_after_create: true
  base_branch: main

data_dir: ~/my-par-data

tmux:
  default_shell: /bin/zsh
"""
    )
    with patch.object(config, "_get_config_path", return_value=config_file):
        cfg = config.load_config()
    assert cfg.ide == {"code": "code-insiders", "cursor": "cursor"}
    assert cfg.defaults.pull_default is True
    assert cfg.defaults.open_after_create is True
    assert cfg.defaults.base_branch == "main"
    assert cfg.data_dir == "~/my-par-data"
    assert cfg.tmux.default_shell == "/bin/zsh"


def test_load_config_partial(tmp_path):
    """Partial config fills in defaults for missing keys."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text(
        """\
ide:
  code: code-insiders
"""
    )
    with patch.object(config, "_get_config_path", return_value=config_file):
        cfg = config.load_config()
    assert cfg.ide == {"code": "code-insiders"}
    assert cfg.defaults.pull_default is False
    assert cfg.defaults.open_after_create is False
    assert cfg.data_dir is None
    assert cfg.tmux.default_shell is None


def test_load_config_invalid_yaml(tmp_path):
    """Invalid YAML returns defaults."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text(": : invalid yaml [[[")
    with patch.object(config, "_get_config_path", return_value=config_file):
        cfg = config.load_config()
    assert cfg.ide == {}


def test_load_config_env_var_override(tmp_path):
    """PAR_CONFIG env var overrides default path."""
    config_file = tmp_path / "custom.yaml"
    config_file.write_text("ide:\n  code: code-insiders\n")
    with patch.dict("os.environ", {"PAR_CONFIG": str(config_file)}):
        path = config._get_config_path()
    assert path == config_file


# --- IDE resolution tests ---


def test_resolve_ide_command_with_mapping(tmp_path):
    """IDE command is resolved via config map."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text("ide:\n  code: code-insiders\n")
    with patch.object(config, "_get_config_path", return_value=config_file):
        assert config.resolve_ide_command("code") == "code-insiders"


def test_resolve_ide_command_no_mapping(tmp_path):
    """Without mapping, IDE command returns as-is."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text("ide: {}\n")
    with patch.object(config, "_get_config_path", return_value=config_file):
        assert config.resolve_ide_command("code") == "code"


def test_resolve_ide_command_unmapped_key(tmp_path):
    """Unmapped IDE key returns as-is."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text("ide:\n  code: code-insiders\n")
    with patch.object(config, "_get_config_path", return_value=config_file):
        assert config.resolve_ide_command("zed") == "zed"


# --- CLI config integration tests ---


@patch("par.cli.core.start_session")
def test_cli_start_uses_config_defaults(mock_start, tmp_path):
    """CLI start uses config defaults when flags not explicitly passed."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text(
        "defaults:\n  pull_default: true\n  open_after_create: true\n  base_branch: main\n"
    )
    with patch.object(config, "_get_config_path", return_value=config_file):
        runner = CliRunner()
        result = runner.invoke(cli.app, ["start", "my-feature", "--path", "/tmp/repo"])

    assert result.exit_code == 0
    mock_start.assert_called_once_with(
        "my-feature",
        repo_path="/tmp/repo",
        open_session=True,
        base_branch="main",
        pull_default=True,
    )


@patch("par.cli.core.start_session")
def test_cli_start_flags_override_config(mock_start, tmp_path):
    """CLI flags override config defaults."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text(
        "defaults:\n  pull_default: true\n  open_after_create: true\n  base_branch: main\n"
    )
    with patch.object(config, "_get_config_path", return_value=config_file):
        runner = CliRunner()
        result = runner.invoke(
            cli.app,
            [
                "start",
                "my-feature",
                "--path",
                "/tmp/repo",
                "--no-pull-default",
                "--no-open",
                "--base",
                "develop",
            ],
        )

    assert result.exit_code == 0
    mock_start.assert_called_once_with(
        "my-feature",
        repo_path="/tmp/repo",
        open_session=False,
        base_branch="develop",
        pull_default=False,
    )


@patch("par.cli.core.start_session")
def test_cli_start_no_config_uses_defaults(mock_start):
    """Without config, CLI uses hardcoded defaults."""
    with patch.object(
        config, "_get_config_path", return_value=Path("/nonexistent/.par.yaml")
    ):
        runner = CliRunner()
        result = runner.invoke(cli.app, ["start", "my-feature", "--path", "/tmp/repo"])

    assert result.exit_code == 0
    mock_start.assert_called_once_with(
        "my-feature",
        repo_path="/tmp/repo",
        open_session=False,
        base_branch=None,
        pull_default=False,
    )


@patch("par.cli.workspace.start_workspace_session")
def test_cli_workspace_start_uses_config_defaults(mock_start, tmp_path):
    """Workspace start uses config defaults when flags not passed."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text(
        "defaults:\n  pull_default: true\n  open_after_create: true\n"
    )
    with patch.object(config, "_get_config_path", return_value=config_file):
        runner = CliRunner()
        result = runner.invoke(cli.app, ["workspace", "start", "my-ws"])

    assert result.exit_code == 0
    mock_start.assert_called_once_with(
        "my-ws",
        workspace_path=None,
        repos=None,
        open_session=True,
        pull_default=True,
    )


@patch("par.cli.workspace.start_workspace_session")
def test_cli_workspace_start_flags_override_config(mock_start, tmp_path):
    """Workspace start CLI flags override config."""
    config_file = tmp_path / ".par.yaml"
    config_file.write_text(
        "defaults:\n  pull_default: true\n  open_after_create: true\n"
    )
    with patch.object(config, "_get_config_path", return_value=config_file):
        runner = CliRunner()
        result = runner.invoke(
            cli.app,
            ["workspace", "start", "my-ws", "--no-pull-default", "--no-open"],
        )

    assert result.exit_code == 0
    mock_start.assert_called_once_with(
        "my-ws",
        workspace_path=None,
        repos=None,
        open_session=False,
        pull_default=False,
    )
