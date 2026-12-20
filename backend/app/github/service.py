from dataclasses import dataclass, field
from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.core.exceptions import AetherError


@dataclass
class PullRequestRecord:
    id: UUID
    repo: str
    title: str
    description: str
    source_branch: str
    target_branch: str
    changed_files: list[str]
    test_report: dict
    review_status: str = "pending_review"
    merge_status: str = "open"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class GitHubIntegrationService:
    """Manages GitHub repository connections, feature branches, and pull requests."""

    PROTECTED_BRANCHES = {"main", "master", "production"}

    def __init__(self) -> None:
        self._connected_repo: str | None = None
        self._branches: list[str] = ["main"]
        self._pull_requests: dict[UUID, PullRequestRecord] = {}

    def connect_repository(self, repo_full_name: str) -> dict:
        if "/" not in repo_full_name:
            raise AetherError("INVALID_REPO", "Repository must be in 'owner/name' format", status_code=400)
        self._connected_repo = repo_full_name
        return {"connected": True, "repository": repo_full_name, "protected_branches": sorted(self.PROTECTED_BRANCHES)}

    def create_feature_branch(self, branch_name: str) -> dict:
        if branch_name in self.PROTECTED_BRANCHES:
            raise AetherError("PROTECTED_BRANCH", f"Cannot create or push directly to '{branch_name}'", status_code=403)
        if branch_name not in self._branches:
            self._branches.append(branch_name)
        return {"branch": branch_name, "branches": list(self._branches)}

    def open_pull_request(
        self,
        *,
        title: str,
        description: str,
        source_branch: str,
        target_branch: str = "main",
        changed_files: list[str],
        test_report: dict,
    ) -> PullRequestRecord:
        if not self._connected_repo:
            raise AetherError("NO_REPO_CONNECTED", "Connect a GitHub repository first", status_code=400)
        if source_branch in self.PROTECTED_BRANCHES:
            raise AetherError("PROTECTED_BRANCH", "Source branch cannot be a protected production branch", status_code=403)

        pr = PullRequestRecord(
            id=uuid4(),
            repo=self._connected_repo,
            title=title,
            description=description,
            source_branch=source_branch,
            target_branch=target_branch,
            changed_files=changed_files,
            test_report=test_report,
        )
        self._pull_requests[pr.id] = pr
        return pr

    def list_pull_requests(self) -> list[PullRequestRecord]:
        return list(self._pull_requests.values())


github_service = GitHubIntegrationService()
