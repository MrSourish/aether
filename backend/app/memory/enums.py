from enum import StrEnum


class MemoryCategory(StrEnum):
    IDENTITY = "identity"
    PERSONALITY = "personality"
    BEHAVIOUR = "behaviour"
    INTEREST = "interest"
    PREFERENCE = "preference"
    EPISODIC = "episodic"
    SEMANTIC = "semantic"
    PROCEDURAL = "procedural"
    RELATIONSHIP = "relationship"
    GOAL = "goal"
    WORKING = "working"


class MemorySourceType(StrEnum):
    CONVERSATION = "conversation"
    DOCUMENT = "document"
    USER_ENTRY = "user_entry"
    INTELLIGENCE_RECORD = "intelligence_record"
    IMPORTED_DATASET = "imported_dataset"
    INTEGRATION = "integration"


class MemoryValidityStatus(StrEnum):
    ACTIVE = "active"
    ARCHIVED = "archived"
    OUTDATED = "outdated"
    REJECTED = "rejected"


class MemoryVerificationStatus(StrEnum):
    INFERRED = "inferred"
    CONFIRMED = "confirmed"
    DISPUTED = "disputed"
    REJECTED = "rejected"


class MemoryLinkType(StrEnum):
    RELATED_MEMORY = "related_memory"
    PERSON = "person"
    GOAL = "goal"
    LIFE_EVENT = "life_event"
    INTEREST = "interest"
    PREFERENCE = "preference"
    DECISION = "decision"
    KNOWLEDGE_ITEM = "knowledge_item"
