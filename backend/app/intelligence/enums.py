from enum import StrEnum


class IntelligenceCategory(StrEnum):
    IDENTITY = "identity"
    PERSONALITY = "personality"
    BEHAVIOUR = "behaviour"
    INTERESTS = "interests"
    PREFERENCES = "preferences"
    VALUES = "values"
    RELATIONSHIPS = "relationships"
    GOALS = "goals"
    EXPERIENCES = "experiences"


class VerificationStatus(StrEnum):
    INFERRED = "inferred"
    PENDING_VERIFICATION = "pending_verification"
    CONFIRMED = "confirmed"
    DISPUTED = "disputed"
    OUTDATED = "outdated"
    REJECTED = "rejected"


class ValidityStatus(StrEnum):
    CURRENT = "current"
    HISTORICAL = "historical"
    ARCHIVED = "archived"


class ClassificationType(StrEnum):
    EXPLICIT = "explicit"
    INFERRED = "inferred"


class ContradictionStatus(StrEnum):
    OPEN = "open"
    RESOLVED_KEEP_EXISTING = "resolved_keep_existing"
    RESOLVED_ACCEPT_NEW = "resolved_accept_new"
    RESOLVED_BOTH_CONTEXTUAL = "resolved_both_contextual"
    DISMISSED = "dismissed"
