"""Models for review history and human disposition loop."""
# ruff: noqa: TC001

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from radia_ai.features.jama_requirement_reviewer.models.review_models import (
    CategoryResult,
    DeltaReviewResponse,
    DeterminismContext,
    FinalRecommendation,
    RequirementReviewResponse,
    ReviewCompletion,
    ReviewFinding,
    ReviewStatus,
)
from radia_ai.features.jama_requirement_reviewer.utils.review_scoring import (
    average_score,
    status_from_score,
)


class ReviewWorkflow(StrEnum):
    """Supported review workflows tracked in history."""

    REQUIREMENT = "requirement"
    DELTA = "delta"
    SET = "set"


class FindingDispositionStatus(StrEnum):
    """Supported reviewer disposition states."""

    ACCEPTED = "Accepted"
    REJECTED = "Rejected"
    DEFERRED = "Deferred"


class FindingDisposition(BaseModel):
    """Disposition record for a specific finding index."""

    finding_index: int = Field(ge=0)
    disposition: FindingDispositionStatus
    reviewer_comment: str = ""
    reviewer_id: str | None = None
    updated_at: str


class ApplyFindingDispositionRequest(BaseModel):
    """Request body for applying reviewer disposition to a finding."""

    finding_index: int = Field(ge=0)
    disposition: FindingDispositionStatus
    reviewer_comment: str = ""
    # Ignored by the API: the reviewer is always the authenticated caller.
    reviewer_id: str | None = None


class RecommendationDecisionStatus(StrEnum):
    """Reviewer decision states for a requirement's final recommendation."""

    READY_TO_REPLACE = "ready_to_replace"
    REJECTED = "rejected"
    ACCEPTED_WITH_MODIFICATIONS = "accepted_with_modifications"


class RecommendationDecision(BaseModel):
    """Reviewer decision record for a requirement's final recommendation."""

    decision: RecommendationDecisionStatus
    reason: str = ""
    modified_description: str | None = None
    reviewer_id: str | None = None
    updated_at: str


class ApplyRecommendationDecisionRequest(BaseModel):
    """Request body for applying a reviewer decision to a final recommendation."""

    decision: RecommendationDecisionStatus
    reason: str = ""
    modified_description: str | None = None
    # Ignored by the API: the reviewer is always the authenticated caller.
    reviewer_id: str | None = None


class JamaWriteRecord(BaseModel):
    """Audit record of a reviewer-approved Description written back to Jama."""

    item_id: int
    document_key: str | None = None
    decision: RecommendationDecisionStatus
    description: str
    written_by: str | None = None
    written_at: str
    web_url: str | None = None
    # Jama's modifiedDate after the write; a later re-write expects to find this value.
    modified_date: str | None = None


class ReviewSet(BaseModel):
    """A set review run: groups every per-requirement review submitted for one uploaded set."""

    set_id: str
    created_at: str
    owner_id: str | None = None
    owner_name: str | None = None
    filename: str | None = None
    requirement_count: int


class CreateReviewSetRequest(BaseModel):
    """Request body for starting a set review run."""

    filename: str | None = Field(default=None, max_length=255)
    requirement_count: int = Field(ge=1, le=1000)


class ReviewHistoryEntry(BaseModel):
    """Stored record for a completed review run."""

    review_id: str
    workflow: ReviewWorkflow
    subject_id: str | None = None
    created_at: str
    # Tenant-qualified Entra object id of the user who ran the review. Entries
    # without an owner predate authentication and are visible to admins only.
    owner_id: str | None = None
    owner_name: str | None = None
    overall: ReviewStatus
    completion: ReviewCompletion = Field(default_factory=ReviewCompletion.complete)
    category_results: list[CategoryResult] = Field(default_factory=list)
    findings: list[ReviewFinding] = Field(default_factory=list)
    determinism: DeterminismContext
    dispositions: list[FindingDisposition] = Field(default_factory=list)
    # For delta reviews: map flattened finding index -> requirement_id
    finding_to_requirement_map: dict[int, str] = Field(default_factory=dict)
    requirement_text: str | None = None
    final_recommendation: FinalRecommendation | None = None
    recommendation_decision: RecommendationDecision | None = None
    # Set when the reviewed requirement was pulled from Jama.
    jama_item_id: int | None = None
    jama_modified_date: str | None = None
    jama_write: JamaWriteRecord | None = None
    duration_ms: int | None = None
    # Groups the per-requirement entries of one set review run.
    set_id: str | None = None
    # Stable client key used to make retries safe.
    idempotency_key: str | None = None


class ReviewHistoryListResponse(BaseModel):
    """Paginated-style response for review history listing."""

    total: int
    entries: list[ReviewHistoryEntry] = Field(default_factory=list)


def create_requirement_history_entry(
    review_id: str,
    created_at: str,
    subject_id: str | None,
    response: RequirementReviewResponse,
    workflow: ReviewWorkflow = ReviewWorkflow.REQUIREMENT,
    jama_item_id: int | None = None,
    jama_modified_date: str | None = None,
    set_id: str | None = None,
    idempotency_key: str | None = None,
) -> ReviewHistoryEntry:
    """Create a normalized history entry from single requirement response."""
    return ReviewHistoryEntry(
        review_id=review_id,
        workflow=workflow,
        subject_id=subject_id,
        created_at=created_at,
        overall=response.overall,
        completion=response.completion,
        category_results=response.category_results,
        findings=response.findings,
        determinism=response.determinism,
        requirement_text=response.requirement_text,
        final_recommendation=response.final_recommendation,
        jama_item_id=jama_item_id,
        jama_modified_date=jama_modified_date,
        duration_ms=response.duration_ms,
        set_id=set_id,
        idempotency_key=idempotency_key,
    )


def create_delta_history_entry(
    review_id: str,
    created_at: str,
    subject_id: str | None,
    response: DeltaReviewResponse,
) -> ReviewHistoryEntry:
    """Create a normalized history entry from delta response."""
    findings = []
    finding_to_requirement_map: dict[int, str] = {}
    global_index = 0

    for requirement_result in response.reviewed_requirements:
        for _ in requirement_result.findings:
            finding_to_requirement_map[global_index] = requirement_result.requirement_id
            global_index += 1
        findings.extend(requirement_result.findings)

    return ReviewHistoryEntry(
        review_id=review_id,
        workflow=ReviewWorkflow.DELTA,
        subject_id=subject_id,
        created_at=created_at,
        overall=response.overall,
        completion=response.completion,
        category_results=_merge_category_results(response),
        findings=findings,
        determinism=response.determinism,
        finding_to_requirement_map=finding_to_requirement_map,
        duration_ms=response.duration_ms,
    )


def _merge_category_results(response: DeltaReviewResponse) -> list[CategoryResult]:
    """
    Roll per-requirement category results up into one row per category.

    Each reviewed requirement reports every category, so concatenating them
    would repeat each category once per requirement. The scores are averaged
    across the change set and the status is the band that average falls in,
    matching how the overall verdict is aggregated.
    """
    scores: dict[str, list[float]] = {}
    for requirement_result in response.reviewed_requirements:
        for category_result in requirement_result.category_results:
            scores.setdefault(category_result.category, []).append(category_result.score)

    merged = []
    for category, category_scores in scores.items():
        score = average_score(category_scores)
        merged.append(
            CategoryResult(category=category, status=status_from_score(score), score=score)
        )
    return merged
