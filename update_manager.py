"""Read-only application update status and verified pre-update checkpoints."""
from __future__ import annotations

import os
from pathlib import Path

from backup_manager import create_backup, list_backups
from migration_manager import migration_status


def read_release_notes(path: Path | None = None) -> str:
    source = Path(path) if path is not None else Path(__file__).parent / "CHANGELOG.md"
    try:
        return source.read_text(encoding="utf-8")[:12000]
    except OSError:
        return "Release notes are not available in this installed build."


def update_status(data_dir: Path) -> dict:
    version = os.environ.get("APP_VERSION", "").strip()
    if not version:
        try:
            version = (Path(__file__).parent / "VERSION").read_text(encoding="utf-8").strip()
        except OSError:
            version = "unknown"
    backup_dir = Path(data_dir) / "backups"
    backups = list_backups(data_dir) if backup_dir.exists() else []
    migrations = migration_status(data_dir)
    return {
        "version": version,
        "branch": os.environ.get("APP_BRANCH", "unknown"),
        "commit": os.environ.get("APP_COMMIT", "unknown"),
        "configuration_schema": migrations["current_version"],
        "migrations": migrations,
        "last_backup": backups[0] if backups else None,
        "release_check": "not_configured",
        "update_available": None,
        "release_source_note": "Remote version checks are disabled. The host deployment script displays CHANGELOG.md from the fetched origin/main branch before building or replacing the backend.",
        "release_notes": read_release_notes(),
        "release_notes_source": "Installed build CHANGELOG.md; candidate notes are read from fetched origin/main by the host deployment script.",
        "update_method": "operator_initiated",
        "automatic_deployment": False,
        "github_actions_used": False,
        "deployment_boundary": "The backend has no Docker socket. Updating/rebuilding services remains an explicit host-side operation.",
        "recovery_method": "If the host deployment is interrupted, run ./docker-deploy.sh --recover from the stable main checkout and repository root; the script retains the previous backend image and a private local recovery-state file.",
    }


def create_pre_update_checkpoint(data_dir: Path) -> dict:
    created = create_backup(data_dir)
    verified = {item["filename"]: item for item in list_backups(data_dir)}
    if created["filename"] not in verified:
        raise ValueError("Pre-update checkpoint could not be verified after creation.")
    return verified[created["filename"]]
