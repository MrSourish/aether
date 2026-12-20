from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AetherError
from app.intelligence.enums import ContradictionStatus, ValidityStatus, VerificationStatus
from app.intelligence.models import IntelligenceContradiction, IntelligenceRecord
from app.intelligence.repository import IntelligenceRepository
from app.intelligence.schemas import (
    ContradictionResolveRequest,
    IntelligenceCreateRequest,
    IntelligenceUpdateRequest,
    IntelligenceVerifyRequest,
)
from app.repositories.audit_repo import AuditRepository


class IntelligenceService:
    """Manages intelligence lifecycle, verification, evolution, and contradictions."""

    def __init__(self, session: AsyncSession) -> None:
        self.repo = IntelligenceRepository(session)
        self.audit = AuditRepository(session)

    async def create_record(
        self,
        owner_id: UUID,
        payload: IntelligenceCreateRequest,
        ip_address: str | None = None,
    ) -> IntelligenceRecord:
        record = await self.repo.create_record(
            owner_id=owner_id,
            category=payload.category.value,
            subcategory=payload.subcategory,
            title=payload.title,
            description=payload.description,
            supporting_evidence=payload.supporting_evidence,
            confidence_score=payload.confidence_score,
            classification=payload.classification.value,
            verification_status=VerificationStatus.CONFIRMED.value
            if payload.classification.value == "explicit"
            else VerificationStatus.PENDING_VERIFICATION.value,
            validity_status=ValidityStatus.CURRENT.value,
            observed_at=payload.observed_at or datetime.now(UTC),
            attributes=payload.attributes,
        )
        await self.repo.add_history(
            record_id=record.id,
            actor_id=owner_id,
            change_type="created",
            previous_state={},
            new_state={"title": record.title, "description": record.description, "verification_status": record.verification_status},
        )
        await self.audit.record(
            action="intelligence.create",
            resource_type="intelligence_record",
            actor_id=owner_id,
            resource_id=str(record.id),
            ip_address=ip_address,
            details={"category": record.category},
        )
        return record

    async def update_record(
        self,
        owner_id: UUID,
        record_id: UUID,
        payload: IntelligenceUpdateRequest,
        ip_address: str | None = None,
    ) -> IntelligenceRecord:
        record = await self.repo.get_record(owner_id, record_id)
        if not record:
            raise AetherError("RECORD_NOT_FOUND", "Intelligence record not found", status_code=404)

        previous = {
            "title": record.title,
            "description": record.description,
            "subcategory": record.subcategory,
            "confidence_score": record.confidence_score,
            "validity_status": record.validity_status,
        }

        if payload.title is not None:
            record.title = payload.title
        if payload.description is not None:
            record.description = payload.description
        if payload.subcategory is not None:
            record.subcategory = payload.subcategory
        if payload.confidence_score is not None:
            record.confidence_score = payload.confidence_score
        if payload.validity_status is not None:
            record.validity_status = payload.validity_status.value
        if payload.attributes is not None:
            record.attributes = payload.attributes

        new_state = {
            "title": record.title,
            "description": record.description,
            "subcategory": record.subcategory,
            "confidence_score": record.confidence_score,
            "validity_status": record.validity_status,
        }
        await self.repo.add_history(
            record_id=record.id,
            actor_id=owner_id,
            change_type="updated",
            previous_state=previous,
            new_state=new_state,
            reason=payload.reason,
        )
        await self.audit.record(
            action="intelligence.update",
            resource_type="intelligence_record",
            actor_id=owner_id,
            resource_id=str(record.id),
            ip_address=ip_address,
        )
        return record

    async def verify_record(
        self,
        owner_id: UUID,
        record_id: UUID,
        payload: IntelligenceVerifyRequest,
        ip_address: str | None = None,
    ) -> IntelligenceRecord:
        record = await self.repo.get_record(owner_id, record_id)
        if not record:
            raise AetherError("RECORD_NOT_FOUND", "Intelligence record not found", status_code=404)

        prev_status = record.verification_status
        record.verification_status = payload.verification_status.value

        await self.repo.add_history(
            record_id=record.id,
            actor_id=owner_id,
            change_type="verification_changed",
            previous_state={"verification_status": prev_status},
            new_state={"verification_status": record.verification_status},
            reason=payload.reason,
        )
        await self.audit.record(
            action="intelligence.verify",
            resource_type="intelligence_record",
            actor_id=owner_id,
            resource_id=str(record.id),
            ip_address=ip_address,
            details={"status": record.verification_status},
        )
        return record

    async def archive_record(self, owner_id: UUID, record_id: UUID) -> IntelligenceRecord:
        return await self.update_record(
            owner_id,
            record_id,
            IntelligenceUpdateRequest(validity_status=ValidityStatus.ARCHIVED, reason="Archived by owner"),
        )

    async def resolve_contradiction(
        self,
        owner_id: UUID,
        contradiction_id: UUID,
        payload: ContradictionResolveRequest,
    ) -> IntelligenceContradiction:
        contradiction = await self.repo.get_contradiction(owner_id, contradiction_id)
        if not contradiction:
            raise AetherError("CONTRADICTION_NOT_FOUND", "Contradiction not found", status_code=404)

        contradiction.status = payload.status.value
        contradiction.resolution_notes = payload.resolution_notes
        contradiction.resolved_at = datetime.now(UTC)

        if payload.status == ContradictionStatus.RESOLVED_ACCEPT_NEW:
            existing = await self.repo.get_record(owner_id, contradiction.existing_record_id)
            if existing:
                existing.validity_status = ValidityStatus.HISTORICAL.value
                existing.verification_status = VerificationStatus.OUTDATED.value
            new_rec = await self.repo.get_record(owner_id, contradiction.conflicting_record_id)
            if new_rec:
                new_rec.verification_status = VerificationStatus.CONFIRMED.value
        elif payload.status == ContradictionStatus.RESOLVED_KEEP_EXISTING:
            new_rec = await self.repo.get_record(owner_id, contradiction.conflicting_record_id)
            if new_rec:
                new_rec.verification_status = VerificationStatus.REJECTED.value

        return contradiction
