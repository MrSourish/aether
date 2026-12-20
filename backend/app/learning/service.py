from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AetherError
from app.learning.enums import HypothesisStatus, ObservationKind
from app.learning.models import (
    HypothesisEvidence,
    LearningConfig,
    LearningHypothesis,
    LearningObservation,
    LearningSignal,
    ProfileVersion,
)
from app.learning.schemas import (
    HypothesisFeedbackRequest,
    LearningOverviewResponse,
    ObservationCreateRequest,
)


class PLUEService:
    """Core Personal Learning and Understanding Engine (CPU-only, provider-independent)."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_or_create_config(self, owner_id: UUID) -> LearningConfig:
        res = await self.session.execute(select(LearningConfig).where(LearningConfig.owner_id == owner_id))
        cfg = res.scalar_one_or_none()
        if not cfg:
            cfg = LearningConfig(owner_id=owner_id, is_paused=False, enabled_domains=[], disabled_sources=[])
            self.session.add(cfg)
            await self.session.flush()
        return cfg

    async def set_paused(self, owner_id: UUID, paused: bool) -> LearningConfig:
        cfg = await self.get_or_create_config(owner_id)
        cfg.is_paused = paused
        return cfg

    async def collect_observation(
        self, owner_id: UUID, payload: ObservationCreateRequest
    ) -> LearningObservation:
        cfg = await self.get_or_create_config(owner_id)
        if cfg.is_paused:
            raise AetherError("LEARNING_PAUSED", "Personal learning is currently paused", status_code=409)

        obs = LearningObservation(
            owner_id=owner_id,
            source_type=payload.source_type,
            source_ref=payload.source_ref,
            domain=payload.domain.value,
            observation_kind=payload.observation_kind.value,
            content=payload.content,
            context=payload.context,
            classification=payload.classification,
            processing_status="pending",
            observed_at=datetime.now(UTC),
        )
        self.session.add(obs)
        await self.session.flush()

        # Never treat hypothetical questions as confirmed behaviour
        if obs.observation_kind == ObservationKind.HYPOTHETICAL.value:
            obs.processing_status = "skipped_hypothetical"
            return obs

        # Extract signal & run pattern/hypothesis update
        signal = LearningSignal(
            owner_id=owner_id,
            observation_id=obs.id,
            domain=obs.domain,
            attribute=f"{obs.domain}_tendency",
            extracted_value=obs.content,
            supporting_evidence=obs.content,
            classification=obs.classification,
            raw_confidence=0.75 if obs.classification == "explicit" else 0.60,
            extraction_model="cpu_baseline",
            validation_status="valid",
        )
        self.session.add(signal)
        obs.processing_status = "processed"
        await self.session.flush()

        await self._update_hypotheses(owner_id, obs)
        return obs

    async def _update_hypotheses(self, owner_id: UUID, obs: LearningObservation) -> None:
        res = await self.session.execute(
            select(LearningHypothesis).where(
                LearningHypothesis.owner_id == owner_id,
                LearningHypothesis.domain == obs.domain,
                LearningHypothesis.status != HypothesisStatus.REJECTED.value,
            )
        )
        existing = res.scalar_one_or_none()
        if not existing:
            hyp = LearningHypothesis(
                owner_id=owner_id,
                domain=obs.domain,
                description=f"Emerging {obs.domain} pattern",
                proposed_interpretation=obs.content,
                alternative_explanations=[
                    "Situational or temporary context",
                    "Exploratory curiosity rather than permanent preference",
                ],
                raw_confidence=0.6,
                calibrated_confidence=0.55,
                status=HypothesisStatus.AWAITING_OWNER_REVIEW.value,
            )
            self.session.add(hyp)
            await self.session.flush()
            self.session.add(HypothesisEvidence(hypothesis_id=hyp.id, observation_id=obs.id, stance="supporting"))
        else:
            is_contradiction = any(
                w in obs.content.lower() for w in ("not ", "never ", "changed", "instead")
            )
            stance = "contradicting" if is_contradiction else "supporting"
            self.session.add(HypothesisEvidence(hypothesis_id=existing.id, observation_id=obs.id, stance=stance))
            existing.latest_observed_at = datetime.now(UTC)
            if is_contradiction:
                existing.status = HypothesisStatus.DISPUTED.value
                existing.calibrated_confidence = max(0.2, round(existing.calibrated_confidence - 0.15, 2))
            else:
                existing.calibrated_confidence = min(0.95, round(existing.calibrated_confidence + 0.1, 2))

    async def review_hypothesis(
        self, owner_id: UUID, hypothesis_id: UUID, payload: HypothesisFeedbackRequest
    ) -> LearningHypothesis:
        res = await self.session.execute(
            select(LearningHypothesis).where(
                LearningHypothesis.id == hypothesis_id,
                LearningHypothesis.owner_id == owner_id,
            )
        )
        hyp = res.scalar_one_or_none()
        if not hyp:
            raise AetherError("HYPOTHESIS_NOT_FOUND", "Hypothesis not found", status_code=404)

        hyp.status = payload.status.value
        if payload.corrected_interpretation:
            hyp.proposed_interpretation = payload.corrected_interpretation
        hyp.version += 1

        if payload.status == HypothesisStatus.CONFIRMED:
            await self._create_profile_version(owner_id, f"Confirmed {hyp.domain} hypothesis v{hyp.version}")
        return hyp

    async def _create_profile_version(self, owner_id: UUID, notes: str) -> ProfileVersion:
        count_res = await self.session.execute(
            select(func.count(ProfileVersion.id)).where(ProfileVersion.owner_id == owner_id)
        )
        next_ver = count_res.scalar_one() + 1

        hyps_res = await self.session.execute(
            select(LearningHypothesis).where(LearningHypothesis.owner_id == owner_id)
        )
        hyps = list(hyps_res.scalars().all())
        confirmed = {h.domain: h.proposed_interpretation for h in hyps if h.status == HypothesisStatus.CONFIRMED.value}
        active = {h.domain: h.proposed_interpretation for h in hyps if h.status != HypothesisStatus.CONFIRMED.value}

        pv = ProfileVersion(
            owner_id=owner_id,
            version_number=next_ver,
            confirmed_insights=confirmed,
            active_hypotheses=active,
            summary_notes=notes,
        )
        self.session.add(pv)
        await self.session.flush()
        return pv

    async def get_overview(self, owner_id: UUID) -> LearningOverviewResponse:
        cfg = await self.get_or_create_config(owner_id)
        obs_count = (await self.session.execute(select(func.count(LearningObservation.id)).where(LearningObservation.owner_id == owner_id))).scalar_one()
        sig_count = (await self.session.execute(select(func.count(LearningSignal.id)).where(LearningSignal.owner_id == owner_id))).scalar_one()
        hyps = list((await self.session.execute(select(LearningHypothesis).where(LearningHypothesis.owner_id == owner_id))).scalars().all())

        return LearningOverviewResponse(
            total_observations=obs_count,
            total_signals=sig_count,
            active_hypotheses=len(hyps),
            confirmed_insights=sum(1 for h in hyps if h.status == HypothesisStatus.CONFIRMED.value),
            pending_reviews=sum(1 for h in hyps if h.status in {HypothesisStatus.AWAITING_OWNER_REVIEW.value, HypothesisStatus.DISPUTED.value}),
            is_paused=cfg.is_paused,
        )
