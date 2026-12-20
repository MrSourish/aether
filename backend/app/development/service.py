import asyncio
import os
import re
import subprocess
import sys
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AetherError
from app.development.enums import ProposalStatus
from app.development.models import DevelopmentJob, FeatureProposal
from app.repositories.audit_repo import AuditRepository


class SelfDevelopmentService:
    """Controlled self-development workflow: Proposal -> Approval -> Sandbox -> Review."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.audit = AuditRepository(session)

    async def create_proposal(self, owner_id: UUID, data: dict, ip_address: str | None = None) -> FeatureProposal:
        proposal = FeatureProposal(
            owner_id=owner_id,
            status=ProposalStatus.AWAITING_APPROVAL.value,
            **data,
        )
        self.session.add(proposal)
        await self.session.flush()
        await self.audit.record(
            action="development.proposal_created",
            resource_type="feature_proposal",
            actor_id=owner_id,
            resource_id=str(proposal.id),
            ip_address=ip_address,
            details={"feature_name": proposal.feature_name},
        )
        return proposal

    async def decide_proposal(
        self,
        owner_id: UUID,
        proposal_id: UUID,
        *,
        approve: bool,
        notes: str | None = None,
        ip_address: str | None = None,
    ) -> FeatureProposal:
        res = await self.session.execute(
            select(FeatureProposal).where(
                FeatureProposal.id == proposal_id,
                FeatureProposal.owner_id == owner_id,
            ).with_for_update()
        )
        proposal = res.scalar_one_or_none()
        if not proposal:
            raise AetherError("PROPOSAL_NOT_FOUND", "Feature proposal not found", status_code=404)
        if proposal.status not in {ProposalStatus.PROPOSED.value, ProposalStatus.AWAITING_APPROVAL.value}:
            raise AetherError("PROPOSAL_ALREADY_DECIDED", "This proposal already has a decision.", status_code=409)

        proposal.status = ProposalStatus.APPROVED.value if approve else ProposalStatus.REJECTED.value
        proposal.decision_notes = notes
        await self.audit.record(
            action="development.proposal_approved" if approve else "development.proposal_rejected",
            resource_type="feature_proposal",
            actor_id=owner_id,
            resource_id=str(proposal.id),
            ip_address=ip_address,
        )
        return proposal

    async def execute_in_sandbox(
        self,
        owner_id: UUID,
        proposal_id: UUID,
        ip_address: str | None = None,
    ) -> DevelopmentJob:
        res = await self.session.execute(
            select(FeatureProposal).where(
                FeatureProposal.id == proposal_id,
                FeatureProposal.owner_id == owner_id,
            ).with_for_update()
        )
        proposal = res.scalar_one_or_none()
        if not proposal:
            raise AetherError("PROPOSAL_NOT_FOUND", "Feature proposal not found", status_code=404)
        if proposal.status != ProposalStatus.APPROVED.value:
            raise AetherError("PROPOSAL_NOT_APPROVED", "Proposal must be approved before execution", status_code=400)

        slug = re.sub(r"[^a-z0-9]+", "-", proposal.feature_name.lower()).strip("-")[:40]
        branch_name = f"feat/{slug}"
        sandbox_id = uuid4()
        sandbox_dir = Path(settings.AETHER_STORAGE_PATH) / "sandboxes" / str(sandbox_id)
        sandbox_dir.mkdir(parents=True, exist_ok=True)

        proposal.status = ProposalStatus.GENERATING.value
        job = DevelopmentJob(
            proposal_id=proposal.id,
            branch_name=branch_name,
            workspace_path=str(sandbox_dir),
            status=ProposalStatus.GENERATING.value,
        )
        self.session.add(job)
        await self.session.flush()

        # Generate isolated module + test (no production secrets)
        (sandbox_dir / "feature.py").write_text(
            '"""Generated feature draft."""\n\n'
            "def run_feature() -> dict:\n"
            f'    return {{"feature": {proposal.feature_name!r}, "status": "ok"}}\n',
            encoding="utf-8",
        )
        (sandbox_dir / "test_feature.py").write_text(
            "from feature import run_feature\n\n"
            "def test_run_feature():\n"
            '    assert run_feature()["status"] == "ok"\n',
            encoding="utf-8",
        )

        # Run sandboxed pytest with strict timeout and clean env
        proposal.status = ProposalStatus.TESTING.value
        job.status = ProposalStatus.TESTING.value
        try:
            proc = await asyncio.to_thread(
                subprocess.run,
                [sys.executable, "-m", "pytest", "test_feature.py", "-v"],
                cwd=str(sandbox_dir),
                capture_output=True,
                text=True,
                timeout=15,
                env={"SYSTEMROOT": os.environ.get("SYSTEMROOT", ""), "PATH": ""},
            )
            passed = proc.returncode == 0
            job.execution_logs = proc.stdout + "\n" + proc.stderr
            job.test_results = {"passed": passed, "returncode": proc.returncode}
        except (OSError, subprocess.TimeoutExpired) as error:
            passed = False
            job.execution_logs = str(error)
            job.test_results = {"passed": False, "error": type(error).__name__}
        job.review_report = {
            "branch": branch_name,
            "changed_files": ["feature.py", "test_feature.py"],
            "new_functionality": proposal.feature_name,
            "artifact_type": "standalone scaffold",
            "test_scope": "Generated module smoke test",
            "database_changes": proposal.database_impact,
            "tests_passed": passed,
            "requires_human_review": True,
        }

        final_status = ProposalStatus.READY_FOR_REVIEW.value if passed else ProposalStatus.FAILED.value
        proposal.status = final_status
        job.status = final_status

        await self.audit.record(
            action="development.sandbox_executed",
            resource_type="development_job",
            actor_id=owner_id,
            resource_id=str(job.id),
            ip_address=ip_address,
            details={"branch": branch_name, "passed": passed},
        )
        return job
