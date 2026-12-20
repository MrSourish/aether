import re
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AetherError
from app.nlsa.models import (
    ConfigurationChangeRequest,
    ConfigurationVersion,
    DeviceConfiguration,
    SystemConfiguration,
)
from app.repositories.audit_repo import AuditRepository

ALLOWED_ACTIONS = {
    "config.update",
    "ui.theme.update",
    "provider.switch",
    "module.disable",
    "module.enable",
    "device.configure",
    "backup.schedule.update",
}


@dataclass
class ParsedInstruction:
    action_id: str | None
    category: str
    target_key: str
    proposed_value: dict
    risk_level: int
    clarification: str | None = None


class NLSAService:
    """Natural Language System Administration Engine with allowlisted execution & rollback."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    def parse_instruction(self, instruction: str) -> ParsedInstruction:
        low = instruction.lower().strip()

        # Ambiguity detection
        if low in {"change the api", "change api", "update api"}:
            return ParsedInstruction(
                action_id=None,
                category="ai",
                target_key="",
                proposed_value={},
                risk_level=2,
                clarification="Which API configuration do you want to change: the default AI provider, a connected integration, or a specific endpoint?",
            )
        if low in {"make it blue", "change colour", "change color"}:
            return ParsedInstruction(
                action_id=None,
                category="ui",
                target_key="",
                proposed_value={},
                risk_level=1,
                clarification="Which interface component should be changed (e.g., primary colour, sidebar, or background)?",
            )

        # Branding: Rename AETHER
        name_match = re.search(r"(?:rename aether to|change aether'?s name to)\s+(.+)", instruction, re.IGNORECASE)
        if name_match:
            new_name = name_match.group(1).strip().rstrip(".")
            return ParsedInstruction("config.update", "global", "app.name", {"value": new_name}, risk_level=1)

        # UI: Primary colour
        color_match = re.search(r"primary colou?r to\s+(#[0-9a-fA-F]{3,8}|[a-zA-Z\s]+)", instruction, re.IGNORECASE)
        if color_match:
            color = color_match.group(1).strip().rstrip(".")
            return ParsedInstruction("ui.theme.update", "ui", "ui.primary_color", {"value": color}, risk_level=1)

        # AI Provider switch (Level 2: Moderate risk -> requires confirmation)
        prov_match = re.search(r"(?:switch|replace).*?(?:provider to|with)\s+([a-zA-Z0-9_-]+)", instruction, re.IGNORECASE)
        if prov_match:
            provider = prov_match.group(1).strip().lower()
            return ParsedInstruction("provider.switch", "ai", "ai.default_provider", {"value": provider}, risk_level=2)

        # Module disable / enable (Level 2)
        mod_match = re.search(r"(disable|enable)\s+(adle|plue|ppife|memory)", instruction, re.IGNORECASE)
        if mod_match:
            verb = mod_match.group(1).lower()
            mod = mod_match.group(2).lower()
            action = "module.disable" if verb == "disable" else "module.enable"
            return ParsedInstruction(action, "module", f"module.{mod}.enabled", {"value": verb == "enable"}, risk_level=2)

        # Backup schedule (Level 2)
        if "backup schedule" in low:
            return ParsedInstruction("backup.schedule.update", "infrastructure", "backup.schedule", {"value": instruction}, risk_level=2)

        raise AetherError("UNSUPPORTED_COMMAND", "Instruction is not a supported NLSA action", status_code=400)

    async def process_instruction(
        self, owner_id: UUID, instruction: str, ip_address: str | None = None
    ) -> dict:
        parsed = self.parse_instruction(instruction)
        if parsed.clarification:
            return {"status": "needs_clarification", "clarification": parsed.clarification}

        if parsed.action_id not in ALLOWED_ACTIONS:
            raise AetherError("ACTION_NOT_ALLOWED", "Action is not in the NLSA allowlist", status_code=403)

        req = ConfigurationChangeRequest(
            owner_id=owner_id,
            instruction=instruction,
            action_id=parsed.action_id,
            target_key=parsed.target_key,
            proposed_value=parsed.proposed_value,
            risk_level=parsed.risk_level,
            status="pending_approval" if parsed.risk_level >= 2 else "approved",
        )
        self.session.add(req)
        await self.session.flush()

        if parsed.risk_level == 1:
            await self._apply_change(owner_id, req, parsed.category, ip_address=ip_address)
            return {
                "status": "executed",
                "request_id": str(req.id),
                "target_key": req.target_key,
                "new_value": req.proposed_value,
                "risk_level": req.risk_level,
            }

        return {
            "status": "awaiting_approval",
            "request_id": str(req.id),
            "action_id": req.action_id,
            "target_key": req.target_key,
            "proposed_value": req.proposed_value,
            "risk_level": req.risk_level,
        }

    async def approve_and_execute(
        self, owner_id: UUID, request_id: UUID, ip_address: str | None = None
    ) -> ConfigurationChangeRequest:
        res = await self.session.execute(
            select(ConfigurationChangeRequest).where(
                ConfigurationChangeRequest.id == request_id,
                ConfigurationChangeRequest.owner_id == owner_id,
            )
        )
        req = res.scalar_one_or_none()
        if not req:
            raise AetherError("REQUEST_NOT_FOUND", "Configuration change request not found", status_code=404)
        if req.status != "pending_approval":
            raise AetherError("INVALID_STATE", "Request is not pending approval", status_code=400)

        await self._apply_change(owner_id, req, "system", ip_address=ip_address)
        return req

    async def _apply_change(
        self,
        owner_id: UUID,
        req: ConfigurationChangeRequest,
        category: str,
        ip_address: str | None = None,
    ) -> None:
        res = await self.session.execute(
            select(SystemConfiguration).where(
                SystemConfiguration.owner_id == owner_id,
                SystemConfiguration.key == req.target_key,
            )
        )
        cfg = res.scalar_one_or_none()
        prev_val = cfg.value_json if cfg else {}
        if not cfg:
            cfg = SystemConfiguration(
                owner_id=owner_id,
                key=req.target_key,
                category=category,
                value_json=req.proposed_value,
                version=1,
            )
            self.session.add(cfg)
            await self.session.flush()
        else:
            cfg.value_json = req.proposed_value
            cfg.version += 1

        self.session.add(
            ConfigurationVersion(
                config_id=cfg.id,
                version=cfg.version,
                previous_value=prev_val,
                new_value=req.proposed_value,
                changed_by_action=req.action_id,
            )
        )
        req.status = "executed"
        req.result_message = f"Updated {req.target_key} to version {cfg.version}"

        await self.audit.record(
            action=f"nlsa.{req.action_id}",
            resource_type="system_configuration",
            actor_id=owner_id,
            resource_id=str(cfg.id),
            ip_address=ip_address,
            details={"key": req.target_key, "version": cfg.version},
        )

    async def rollback_config(self, owner_id: UUID, config_key: str) -> SystemConfiguration:
        cfg = (
            await self.session.execute(
                select(SystemConfiguration).where(
                    SystemConfiguration.owner_id == owner_id,
                    SystemConfiguration.key == config_key,
                )
            )
        ).scalar_one_or_none()
        if not cfg:
            raise AetherError("CONFIG_NOT_FOUND", "Configuration key not found", status_code=404)

        latest_ver = (
            await self.session.execute(
                select(ConfigurationVersion)
                .where(ConfigurationVersion.config_id == cfg.id)
                .order_by(ConfigurationVersion.version.desc())
            )
        ).scalars().first()
        if not latest_ver or not latest_ver.previous_value:
            raise AetherError("NO_ROLLBACK_VERSION", "No previous version available for rollback", status_code=400)

        cfg.value_json = latest_ver.previous_value
        cfg.version += 1
        return cfg

    async def list_configs(self, owner_id: UUID) -> list[dict]:
        rows = (
            await self.session.execute(select(SystemConfiguration).where(SystemConfiguration.owner_id == owner_id))
        ).scalars().all()
        return [
            {
                "id": str(c.id),
                "key": c.key,
                "category": c.category,
                "value": {"value": "***MASKED***"} if c.is_secret else c.value_json,
                "is_secret": c.is_secret,
                "version": c.version,
            }
            for c in rows
        ]

    async def register_device(self, owner_id: UUID, device_name: str, device_type: str = "desktop") -> DeviceConfiguration:
        dev = DeviceConfiguration(owner_id=owner_id, device_name=device_name, device_type=device_type)
        self.session.add(dev)
        await self.session.flush()
        return dev
