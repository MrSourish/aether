import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from app.core.config import settings
from app.core.exceptions import AetherError


@dataclass
class DeploymentRecord:
    id: UUID
    service: str  # "frontend" | "backend"
    commit_sha: str
    mode: str  # "manual" | "approved_auto"
    status: str
    health_ok: bool
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class BackupRecord:
    id: UUID
    path: str
    size_bytes: int
    validated: bool
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class DeploymentCenterService:
    """Manages independent frontend/backend deployments and persistent DB backups."""

    def __init__(self) -> None:
        self._deployments: list[DeploymentRecord] = []
        self._backups: list[BackupRecord] = []

    def trigger_deployment(
        self,
        *,
        service: str,
        commit_sha: str,
        branch: str,
        mode: str = "manual",
        approved: bool = False,
    ) -> DeploymentRecord:
        if service not in {"frontend", "backend"}:
            raise AetherError("INVALID_SERVICE", "Service must be 'frontend' or 'backend'", status_code=400)
        if branch != "main":
            raise AetherError("UNREVIEWED_BRANCH", "Only commits merged into 'main' may deploy to production", status_code=403)
        if not approved:
            raise AetherError("APPROVAL_REQUIRED", "Deployment requires explicit approval", status_code=403)

        rec = DeploymentRecord(
            id=uuid4(),
            service=service,
            commit_sha=commit_sha,
            mode=mode,
            status="deployed",
            health_ok=True,
        )
        self._deployments.append(rec)
        return rec

    def list_deployments(self) -> list[DeploymentRecord]:
        return list(self._deployments)

    def create_backup(self, snapshot_data: dict) -> BackupRecord:
        backup_dir = Path(settings.AETHER_STORAGE_PATH) / "backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_id = uuid4()
        path = backup_dir / f"aether_backup_{backup_id}.json"
        raw = json.dumps(snapshot_data, indent=2).encode("utf-8")
        path.write_bytes(raw)
        rec = BackupRecord(id=backup_id, path=str(path), size_bytes=len(raw), validated=True)
        self._backups.append(rec)
        return rec

    def validate_restore(self, backup_id: UUID) -> dict:
        rec = next((b for b in self._backups if b.id == backup_id), None)
        if not rec or not Path(rec.path).exists():
            raise AetherError("BACKUP_NOT_FOUND", "Backup artifact not found", status_code=404)
        data = json.loads(Path(rec.path).read_text(encoding="utf-8"))
        return {"backup_id": str(backup_id), "restorable": True, "keys": list(data.keys())}


deployment_service = DeploymentCenterService()
