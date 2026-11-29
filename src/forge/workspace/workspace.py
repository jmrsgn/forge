"""Filesystem operations for the initial .forge workspace."""

from pathlib import Path

import yaml
from pydantic import ValidationError

from forge.configuration import ConfigurationError, ProjectConfig, load_project_config
from forge.error.workspace_errors import WorkspaceError

REQUIRED_DIRECTORIES = ("agents", "skills", "rules", "knowledge")


def create_workspace_path(project_dir: str | Path, config: ProjectConfig) -> Path:
    """Create a new .forge workspace in an existing project directory."""

    target_path = Path(project_dir)

    if not target_path.is_dir():
        raise WorkspaceError(
            f"Project directory does not exist or is not a directory: {target_path}"
        )

    try:
        validated_config = ProjectConfig.model_validate(config.model_dump())
    except ValidationError as exc:
        raise WorkspaceError("Project configuration is invalid") from exc

    workspace_path = target_path / ".forge"

    try:
        workspace_path.mkdir()
    except FileExistsError as exc:
        raise WorkspaceError(f"Forge workspace already exists: {workspace_path}") from exc
    except OSError as exc:
        raise WorkspaceError(f"Cannot create Forge workspace {workspace_path}: {exc}") from exc

    try:
        for name in REQUIRED_DIRECTORIES:
            (workspace_path / name).mkdir()

        with (workspace_path / "project.yaml").open("x", encoding="utf-8") as file:
            yaml.safe_dump(validated_config.model_dump(), file, sort_keys=False, allow_unicode=True)
    except OSError as exc:
        raise WorkspaceError(f"Cannot complete Forge workspace {workspace_path}: {exc}") from exc

    return workspace_path


def validate_workspace_path(project_dir: str | Path) -> ProjectConfig:
    """Check the required workspace structure and return its validated configuration."""

    workspace_path = Path(project_dir) / ".forge"

    if workspace_path.is_symlink() or not workspace_path.is_dir():
        raise WorkspaceError(f"Forge workspace is missing or not a directory: {workspace_path}")

    config_path = workspace_path / "project.yaml"

    if config_path.is_symlink() or not config_path.is_file():
        raise WorkspaceError(f"Forge configuration is missing or not a file: {config_path}")

    for name in REQUIRED_DIRECTORIES:
        directory = workspace_path / name

        if directory.is_symlink() or not directory.is_dir():
            raise WorkspaceError(f"Required workspace directory is missing or invalid: {directory}")

    try:
        return load_project_config(config_path)
    except ConfigurationError as exc:
        raise WorkspaceError(f"Invalid Forge workspace configuration: {exc}") from exc
