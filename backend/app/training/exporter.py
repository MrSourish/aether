import io
import json
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.intelligence.enums import IntelligenceCategory, ValidityStatus, VerificationStatus
from app.intelligence.models import IntelligenceRecord
from app.memory.enums import MemoryValidityStatus
from app.memory.models import MemoryItem
from app.models.entities import ExportJob
from app.repositories.audit_repo import AuditRepository


class KnowledgeTransferExporter:
    """Builds versioned, provider-independent personal intelligence export bundles."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    async def create_export(
        self,
        *,
        owner_id: UUID,
        min_confidence: float = 0.6,
        version_label: str | None = None,
        ip_address: str | None = None,
    ) -> ExportJob:
        dataset_id = uuid4()
        version = version_label or datetime.now(UTC).strftime("v%Y%m%d.%H%M%S")

        intel_res = await self.session.execute(
            select(IntelligenceRecord).where(
                IntelligenceRecord.owner_id == owner_id,
                IntelligenceRecord.validity_status == ValidityStatus.CURRENT.value,
            )
        )
        all_intel = list(intel_res.scalars().all())

        approved_intel = [
            r
            for r in all_intel
            if r.verification_status == VerificationStatus.CONFIRMED.value
            and r.confidence_score >= min_confidence
        ]
        excluded_count = len(all_intel) - len(approved_intel)

        mem_res = await self.session.execute(
            select(MemoryItem).where(
                MemoryItem.owner_id == owner_id,
                MemoryItem.validity_status == MemoryValidityStatus.ACTIVE.value,
            )
        )
        memories = list(mem_res.scalars().all())

        # Build category buckets
        by_category: dict[str, list[dict]] = {c.value: [] for c in IntelligenceCategory}
        training_examples: list[dict] = []
        evaluation_examples: list[dict] = []

        for r in approved_intel:
            item = {
                "id": str(r.id),
                "subcategory": r.subcategory,
                "title": r.title,
                "description": r.description,
                "confidence_score": r.confidence_score,
                "supporting_evidence": r.supporting_evidence,
                "observed_at": r.observed_at.isoformat(),
            }
            by_category.setdefault(r.category, []).append(item)

            training_examples.append(
                {
                    "instruction": f"What is the owner's {r.category} regarding '{r.title}'?",
                    "response": r.description,
                    "category": r.category,
                    "source_id": str(r.id),
                }
            )
            evaluation_examples.append(
                {
                    "prompt": f"Recall the owner's {r.category}: {r.title}",
                    "expected_keywords": [r.title],
                    "reference": r.description,
                }
            )

        manifest = {
            "dataset_id": str(dataset_id),
            "version": version,
            "created_at": datetime.now(UTC).isoformat(),
            "schema_version": "1.0",
            "provider_independent": True,
            "statistics": {
                "approved_intelligence_count": len(approved_intel),
                "excluded_intelligence_count": excluded_count,
                "memories_count": len(memories),
                "training_examples_count": len(training_examples),
                "evaluation_examples_count": len(evaluation_examples),
            },
            "validation_report": {
                "min_confidence_threshold": min_confidence,
                "only_confirmed_records": True,
                "passed": True,
            },
        }

        export_dir = Path(settings.AETHER_STORAGE_PATH) / "exports"
        export_dir.mkdir(parents=True, exist_ok=True)
        zip_path = export_dir / f"aether_dataset_{version}_{dataset_id}.zip"

        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("manifest.json", json.dumps(manifest, indent=2))
            for cat, items in by_category.items():
                zf.writestr(f"{cat}.json", json.dumps(items, indent=2))
            zf.writestr(
                "memories.json",
                json.dumps(
                    [
                        {
                            "id": str(m.id),
                            "category": m.category,
                            "content": m.content,
                            "confidence": m.confidence,
                            "importance": m.importance,
                        }
                        for m in memories
                    ],
                    indent=2,
                ),
            )
            zf.writestr(
                "training_examples.jsonl",
                "\n".join(json.dumps(ex) for ex in training_examples),
            )
            zf.writestr(
                "evaluation_examples.jsonl",
                "\n".join(json.dumps(ex) for ex in evaluation_examples),
            )
            zf.writestr("sources.json", json.dumps([], indent=2))

        zip_path.write_bytes(buf.getvalue())

        job = ExportJob(
            export_format="zip_bundle",
            status="completed",
            artifact_path=str(zip_path),
            metadata_json=manifest,
            completed_at=datetime.now(UTC),
        )
        self.session.add(job)
        await self.session.flush()

        await self.audit.record(
            action="training.export_created",
            resource_type="export_job",
            actor_id=owner_id,
            resource_id=str(job.id),
            ip_address=ip_address,
            details={"version": version},
        )
        return job
