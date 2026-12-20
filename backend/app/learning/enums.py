from enum import StrEnum


class LearningDomain(StrEnum):
    PERSONALITY = "personality"
    BEHAVIOUR = "behaviour"
    PREFERENCES = "preferences"
    DECISIONS = "decisions"
    INTERESTS = "interests"
    MOTIVATIONS = "motivations"
    EMOTIONAL_CONTEXT = "emotional_context"
    GOALS = "goals"


class ObservationKind(StrEnum):
    SAID = "said"
    DID = "did"
    CONSIDERED = "considered"
    HYPOTHETICAL = "hypothetical"
    INFERRED = "inferred"


class HypothesisStatus(StrEnum):
    PROPOSED = "proposed"
    UNDER_EVALUATION = "under_evaluation"
    AWAITING_OWNER_REVIEW = "awaiting_owner_review"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    DISPUTED = "disputed"
    OUTDATED = "outdated"
