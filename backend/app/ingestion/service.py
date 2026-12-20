import hashlib
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AetherError
from app.ingestion.parsers import parse_file_bytes
from app.intelligence.extractor import IntelligenceExtractor
from app.intelligence.schemas import ExtractionRequest
from app.memory.enums import MemorySourceType
from app.memory.pipeline import MemoryPipeline
from app.memory.schemas import MemoryCaptureRequest
from app.models.entities import ImportJob
from app.repositories.audit_repo import AuditRepository


class ImportService:
    """Manages file validation, deduplication, parsing, and extraction into Intelligence & Memory."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.audit = AuditRepository(session)
        self.intel_extractor = IntelligenceExtractor(session)
        self.memory_pipeline = MemoryPipeline(session)

    async def process_upload(
        self,
        *,
        owner_id: UUID,
        filename: str,
        content: bytes,
        ip_address: str | None = None,
    ) -> ImportJob:
        if not content:
            raise AetherError("EMPTY_FILE", "Uploaded file is empty", status_code=400)

        file_hash = hashlib.sha256(content).hexdigest()
        job = ImportJob(
            source_type="file_upload",
            source_name=filename,
            status="validating",
            items_processed=0,
            metadata_json={"sha256": file_hash, "size_bytes": len(content)},
        )
        self.session.add(job)
        await self.session.flush()

        try:
            job.status = "processing"
            parsed = parse_file_bytes(filename, content)
            job.source_type = parsed.file_type
            job.status = "extracting"

            intel_extracted = 0
            memories_stored = 0

            for chunk in parsed.chunks:
                ref = f"{filename}#{chunk.source_location}"
                intel_res = await self.intel_extractor.run(
                    owner_id,
                    ExtractionRequest(
                        source_type=parsed.file_type,
                        source_ref=ref,
                        raw_content=chunk.text,
                    ),
                )
                intel_extracted += intel_res.extracted_count

                mem_res = await self.memory_pipeline.capture_and_store(
                    owner_id,
                    MemoryCaptureRequest(
                        source_type=MemorySourceType.DOCUMENT,
                        source_ref=ref,
                        raw_content=chunk.text,
                    ),
                )
                memories_stored += mem_res.stored_count
                job.items_processed += 1

            job.status = "completed"
            job.completed_at = datetime.now(UTC)
            job.metadata_json = {
                **job.metadata_json,
                "chunks": len(parsed.chunks),
                "intelligence_extracted": intel_extracted,
                "memories_stored": memories_stored,
                **parsed.metadata,
            }
            await self.audit.record(
                action="import.completed",
                resource_type="import_job",
                actor_id=owner_id,
                resource_id=str(job.id),
                ip_address=ip_address,
                details={"filename": filename, "file_type": parsed.file_type},
            )
        except ValueError as exc:
            job.status = "failed"
            job.metadata_json = {**job.metadata_json, "error": str(exc)}
            raise AetherError("UNSUPPORTED_FORMAT", str(exc), status_code=400) from exc

        return job

    async def list_jobs(self, limit: int = 50) -> list[ImportJob]:
        res = await self.session.execute(
            select(ImportJob).order_by(ImportJob.created_at.desc()).limit(limit)
        )
        return list(res.scalars().all())
