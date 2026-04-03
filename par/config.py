"""Global configuration for par."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional

import yaml


@dataclass
class DefaultsConfig:
    pull_default: bool = False
    open_after_create: bool = False
    base_branch: Optional[str] = None


@dataclass
class TmuxConfig:
    default_shell: Optional[str] = None


@dataclass
class ParConfig:
    ide: Dict[str, str] = field(default_factory=dict)
    defaults: DefaultsConfig = field(default_factory=DefaultsConfig)
    data_dir: Optional[str] = None
    tmux: TmuxConfig = field(default_factory=TmuxConfig)


def _get_config_path() -> Path:
    """Get the config file path, respecting PAR_CONFIG env var."""
    env_path = os.getenv("PAR_CONFIG")
    if env_path:
        return Path(env_path).expanduser()
    return Path.home() / ".par.yaml"


def load_config() -> ParConfig:
    """Load global config from ~/.par.yaml (or PAR_CONFIG env var).

    Returns a ParConfig with defaults for any missing keys.
    Missing file is not an error — returns all defaults.
    """
    config_path = _get_config_path()
    if not config_path.exists():
        return ParConfig()

    try:
        with open(config_path) as f:
            raw = yaml.safe_load(f)
    except Exception:
        return ParConfig()

    if not isinstance(raw, dict):
        return ParConfig()

    # Parse IDE map
    ide = raw.get("ide", {})
    if not isinstance(ide, dict):
        ide = {}

    # Parse defaults
    defaults_raw = raw.get("defaults", {})
    if not isinstance(defaults_raw, dict):
        defaults_raw = {}
    defaults = DefaultsConfig(
        pull_default=bool(defaults_raw.get("pull_default", False)),
        open_after_create=bool(defaults_raw.get("open_after_create", False)),
        base_branch=defaults_raw.get("base_branch"),
    )

    # Parse data_dir
    data_dir = raw.get("data_dir")
    if data_dir is not None:
        data_dir = str(data_dir)

    # Parse tmux
    tmux_raw = raw.get("tmux", {})
    if not isinstance(tmux_raw, dict):
        tmux_raw = {}
    tmux = TmuxConfig(
        default_shell=tmux_raw.get("default_shell"),
    )

    return ParConfig(
        ide=ide,
        defaults=defaults,
        data_dir=data_dir,
        tmux=tmux,
    )


def resolve_ide_command(ide: str) -> str:
    """Resolve IDE command name using config's ide map.

    Looks up the ide key in the config's ide map. If no mapping exists,
    returns the original command name unchanged.
    """
    config = load_config()
    return config.ide.get(ide, ide)
