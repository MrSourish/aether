from enum import StrEnum


class ProposalStatus(StrEnum):
    PROPOSED = "proposed"
    AWAITING_APPROVAL = "awaiting_approval"
    APPROVED = "approved"
    GENERATING = "generating"
    TESTING = "testing"
    FAILED = "failed"
    READY_FOR_REVIEW = "ready_for_review"
    REJECTED = "rejected"
    MERGED = "merged"
    DEPLOYED = "deployed"
    ROLLED_BACK = "rolled_back"
