from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.intelligence.enums import (
    ClassificationType,
    IntelligenceCategory,
    ValidityStatus,
    VerificationStatus,
)
from app.intelligence.models import IntelligenceRecord
from app.intelligence.repository import IntelligenceRepository
from app.intelligence.schemas import ExtractionRequest, ExtractionResponse, IntelligenceResponse


@dataclass
class CandidateFact:
    category: IntelligenceCategory
    subcategory: str
    title: str
    description: str
    confidence: float
    supporting_evidence: str


_OPPOSING_PAIRS = [
    ("alone", "collaborative"),
    ("solo", "team"),
    ("morning", "night"),
    ("remote", "office"),
]


class IntelligenceExtractor:
    """10-step personal intelligence extraction pipeline with duplicate & contradiction detection."""

    def __init__(self, session: AsyncSession) -> None:
        self.repo = IntelligenceRepository(session)

    def _extract_candidates(self, raw_content: str) -> list[CandidateFact]:
        """Extract candidate facts from raw text (deterministic baseline; AIProvider-ready)."""
        candidates: list[CandidateFact] = []
        for sentence in [s.strip() for s in raw_content.split(".") if s.strip()]:
            lower = sentence.lower()
            if any(k in lower for k in ("prefer", "like", "enjoy", "love")):
                candidates.append(
                    CandidateFact(
                        category=IntelligenceCategory.PREFERENCES,
                        subcategory="working_preferences" if "work" in lower else "personal_preferences",
                        title="Working style preference" if "work" in lower else sentence[:80],
                        description=sentence,
                        confidence=0.72,
                        supporting_evidence=sentence,
                    )
                )
            elif any(k in lower for k in ("goal", "aim", "plan to", "want to build")):
                candidates.append(
                    CandidateFact(
                        category=IntelligenceCategory.GOALS,
                        subcategory="short_term_goals",
                        title=sentence[:80],
                        description=sentence,
                        confidence=0.75,
                        supporting_evidence=sentence,
                    )
                )
            elif any(k in lower for k in ("interest", "hobby", "fascinated")):
                candidates.append(
                    CandidateFact(
                        category=IntelligenceCategory.INTERESTS,
                        subcategory="intellectual_interests",
                        title=sentence[:80],
                        description=sentence,
                        confidence=0.70,
                        supporting_evidence=sentence,
                    )
                )
        return candidates

    def _is_contradictory(self, existing_desc: str, new_desc: str) -> bool:
        e_low = existing_desc.lower()
        n_low = new_desc.lower()
        for left, right in _OPPOSING_PAIRS:
            if (left in e_low and right in n_low) or (right in e_low and left in n_low):
                return True
        return False

    async def run(self, owner_id: UUID, payload: ExtractionRequest) -> ExtractionResponse:
        # 1. Store raw evidence separately from interpretations
        source = await self.repo.create_evidence_source(
            owner_id=owner_id,
            source_type=payload.source_type,
            source_ref=payload.source_ref,
            raw_content=payload.raw_content,
            observed_at=payload.observed_at or datetime.now(UTC),
        )

        # 2-6. Identify, extract, classify, and score candidate facts
        candidates = self._extract_candidates(payload.raw_content)

        created_records: list[IntelligenceRecord] = []
        duplicates_skipped = 0
        contradictions_detected = 0

        for cand in candidates:
            existing = await self.repo.find_by_category_and_title(
                owner_id, cand.category.value, cand.title
            )
            if existing and existing.description.strip().lower() == cand.description.strip().lower():
                duplicates_skipped += 1
                continue

            record = await self.repo.create_record(
                owner_id=owner_id,
                category=cand.category.value,
                subcategory=cand.subcategory,
                title=cand.title,
                description=cand.description,
                source_id=source.id,
                supporting_evidence=cand.supporting_evidence,
                confidence_score=cand.confidence,
                classification=ClassificationType.INFERRED.value,
                verification_status=VerificationStatus.PENDING_VERIFICATION.value,
                validity_status=ValidityStatus.CURRENT.value,
                observed_at=source.observed_at,
                attributes={},
            )
            created_records.append(record)

            # 8-9. Contradiction detection without overwriting existing record
            if existing and self._is_contradictory(existing.description, cand.description):
                existing.verification_status = VerificationStatus.DISPUTED.value
                await self.repo.create_contradiction(
                    owner_id=owner_id,
                    existing_record_id=existing.id,
                    conflicting_record_id=record.id,
                    conflict_summary=f"Conflict on '{cand.title}': '{existing.description}' vs '{cand.description}'",
                    suggested_interpretation="Both may be true in different contexts, or the owner's preference has evolved.",
                )
                contradictions_detected += 1

        return ExtractionResponse(
            source_id=source.id,
            extracted_count=len(created_records),
            duplicates_skipped=duplicates_skipped,
            contradictions_detected=contradictions_detected,
            records=[IntelligenceResponse.model_validate(r) for r in created_records],
        )
