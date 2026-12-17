"""Requirements review endpoints."""

from time import perf_counter

from anyio import to_thread
from fastapi import APIRouter, Header, Path, Query, Request, status

from app.core.logging import get_logger
from app.core.security import RadiaUserDep
from app.schemas.common import APIResponse
from radia_ai.features.jama_requirement_reviewer.dependencies.container import (
    JamaServiceDep,
    RequirementDeltaReviewServiceDep,
    RequirementReviewServiceDep,
    ReviewHistoryServiceDep,
    ReviewVersionServiceDep,
)
from radia_ai.features.jama_requirement_reviewer.models.review_models import SET_ID_PATTERN
from radia_ai.features.jama_requirement_reviewer.schemas.review import (
    DeltaReviewInput,
    DeltaReviewResponse,
    RequirementReviewInput,
    RequirementReviewResponse,
    ReviewVersionResponse,
)
from radia_ai.features.jama_requirement_reviewer.schemas.review_history import (
    ApplyFindingDispositionRequest,
    ApplyRecommendationDecisionRequest,
    CreateReviewSetRequest,
    ReviewHistoryEntry,
    ReviewHistoryListResponse,
    ReviewSet,
    ReviewWorkflow,
)

router = APIRouter()
logger = get_logger(__name__)


def _elapsed_ms(started: float) -> int:
    return round((perf_counter() - started) * 1000)


# The review pipeline (Azure OpenAI chat completions, AI Search, Blob Storage)
# uses synchronous SDK clients. Calling them directly from an ``async def``
# endpoint blocks the event loop, which serialises every concurrent request —
# a set review of 10 requirements would queue behind one another and time out.
# Offloading to the worker threadpool lets the requests genuinely run in
# parallel, so each result returns as soon as that requirement is done.


@router.get(
    "/version",
    response_model=APIResponse[ReviewVersionResponse],
    summary="Get review engine version metadata",
    description=(
        "Returns reviewer bundle version, prompt versions, standards versions, and "
        "configuration hash needed for reproducibility."
    ),
    status_code=status.HTTP_200_OK,
)
async def get_review_version(
    request: Request,
    service: ReviewVersionServiceDep,
) -> APIResponse[ReviewVersionResponse]:
    logger.info("review_version_requested")
    version = service.get_review_version()
    return APIResponse(data=version, request_id=request.state.request_id)


@router.post(
    "/requirement",
    response_model=APIResponse[RequirementReviewResponse],
    summary="Run review for a single requirement",
    description=(
        "Runs language, structure, and verifiability reviewers and returns "
        "structured category status plus explainable findings."
    ),
    status_code=status.HTTP_200_OK,
)
async def review_requirement(
    body: RequirementReviewInput,
    request: Request,
    user: RadiaUserDep,
    service: RequirementReviewServiceDep,
    history_service: ReviewHistoryServiceDep,
    idempotency_key: str | None = Header(
        default=None, alias="Idempotency-Key", min_length=1, max_length=255
    ),
) -> APIResponse[RequirementReviewResponse]:
    logger.info("requirement_review_requested", requirement_id=body.requirement_id or "")
    if idempotency_key:
        existing = await to_thread.run_sync(
            lambda: history_service.find_idempotent_requirement_review(
                user.subject_key, idempotency_key
            )
        )
        if existing is not None:
            return APIResponse(data=existing, request_id=request.state.request_id)
    if body.set_id is not None:
        set_id = body.set_id
        # Reject before the expensive review runs; reviews may only join the caller's own set.
        await to_thread.run_sync(lambda: history_service.require_set(set_id, user.subject_key))
    started = perf_counter()
    response = await to_thread.run_sync(service.review_requirement, body)
    response = response.model_copy(update={"duration_ms": _elapsed_ms(started)})
    workflow = ReviewWorkflow.SET if body.source == "set" else ReviewWorkflow.REQUIREMENT
    review_id = await to_thread.run_sync(
        lambda: history_service.record_requirement_review(
            subject_id=body.requirement_id,
            response=response,
            owner_id=user.subject_key,
            owner_name=user.display_name or user.email,
            workflow=workflow,
            jama_item_id=body.jama_item_id,
            jama_modified_date=body.jama_modified_date,
            set_id=body.set_id,
            idempotency_key=idempotency_key,
        )
    )
    response = response.model_copy(update={"review_id": review_id})
    return APIResponse(data=response, request_id=request.state.request_id)


@router.post(
    "/sets",
    response_model=APIResponse[ReviewSet],
    summary="Start a set review run",
    description=(
        "Issues a set ID that groups every requirement review submitted for one uploaded "
        "set. Pass it as set_id (with source='set') on each POST /review/requirement."
    ),
    status_code=status.HTTP_201_CREATED,
)
async def create_review_set(
    body: CreateReviewSetRequest,
    request: Request,
    user: RadiaUserDep,
    history_service: ReviewHistoryServiceDep,
) -> APIResponse[ReviewSet]:
    review_set = await to_thread.run_sync(
        lambda: history_service.create_set(
            body, owner_id=user.subject_key, owner_name=user.display_name or user.email
        )
    )
    logger.info("review_set_created", set_id=review_set.set_id)
    return APIResponse(data=review_set, request_id=request.state.request_id)


@router.get(
    "/sets/{set_id}/results",
    response_model=APIResponse[ReviewHistoryListResponse],
    summary="List the reviews recorded for a set review run",
    description=(
        "Returns every review stored with this set ID, newest first. Only the user who "
        "created the set can read it; lets a reloaded page pick up reviews that finished "
        "on the server while the browser was away."
    ),
    status_code=status.HTTP_200_OK,
)
async def get_review_set_results(
    request: Request,
    user: RadiaUserDep,
    history_service: ReviewHistoryServiceDep,
    set_id: str = Path(pattern=SET_ID_PATTERN),
) -> APIResponse[ReviewHistoryListResponse]:
    results = await to_thread.run_sync(
        lambda: history_service.list_set_results(set_id, owner_id=user.subject_key)
    )
    return APIResponse(data=results, request_id=request.state.request_id)


@router.post(
    "/delta",
    response_model=APIResponse[DeltaReviewResponse],
    summary="Run delta review between requirement revisions",
    description=(
        "Detects new, modified, and deleted requirements. "
        "Reviews only changed requirement items during incremental execution."
    ),
    status_code=status.HTTP_200_OK,
)
async def review_delta(
    body: DeltaReviewInput,
    request: Request,
    user: RadiaUserDep,
    service: RequirementDeltaReviewServiceDep,
    history_service: ReviewHistoryServiceDep,
) -> APIResponse[DeltaReviewResponse]:
    logger.info(
        "delta_review_requested",
        specification_id=body.specification_id or "",
        baseline_count=len(body.baseline_requirements),
        updated_count=len(body.updated_requirements),
    )
    started = perf_counter()
    response = await to_thread.run_sync(service.review_delta, body)
    response = response.model_copy(update={"duration_ms": _elapsed_ms(started)})
    review_id = await to_thread.run_sync(
        lambda: history_service.record_delta_review(
            subject_id=body.specification_id,
            response=response,
            owner_id=user.subject_key,
            owner_name=user.display_name or user.email,
        )
    )
    response = response.model_copy(update={"review_id": review_id})
    return APIResponse(data=response, request_id=request.state.request_id)


@router.get(
    "/history",
    response_model=APIResponse[ReviewHistoryListResponse],
    summary="List review history entries",
    description=(
        "Returns the caller's own reviews. Administrators (Radia.Admin) see every user's "
        "reviews, or only their own with mine_only=true."
    ),
    status_code=status.HTTP_200_OK,
)
async def get_review_history(
    request: Request,
    user: RadiaUserDep,
    service: ReviewHistoryServiceDep,
    workflow: ReviewWorkflow | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    mine_only: bool = False,
) -> APIResponse[ReviewHistoryListResponse]:
    owner_id = None if user.is_admin and not mine_only else user.subject_key
    history = await to_thread.run_sync(
        lambda: service.list_history(workflow=workflow, limit=limit, owner_id=owner_id)
    )
    return APIResponse(data=history, request_id=request.state.request_id)


@router.post(
    "/history/{review_id}/disposition",
    response_model=APIResponse[ReviewHistoryEntry],
    summary="Apply reviewer disposition for a finding",
    description="Only the review's owner (or an administrator) can record dispositions.",
    status_code=status.HTTP_200_OK,
)
async def apply_finding_disposition(
    review_id: str,
    body: ApplyFindingDispositionRequest,
    request: Request,
    user: RadiaUserDep,
    service: ReviewHistoryServiceDep,
) -> APIResponse[ReviewHistoryEntry]:
    updated_entry = await to_thread.run_sync(
        lambda: service.apply_disposition(
            review_id=review_id,
            payload=body,
            reviewer_id=user.email or user.user_id,
            owner_id=None if user.is_admin else user.subject_key,
        )
    )
    return APIResponse(data=updated_entry, request_id=request.state.request_id)


@router.post(
    "/history/{review_id}/decision",
    response_model=APIResponse[ReviewHistoryEntry],
    summary="Apply reviewer decision for the final recommendation",
    description=(
        "Records whether the final recommendation is ready to replace the original, "
        "rejected with a reason, or accepted with modifications. Only the review's "
        "owner (or an administrator) can record a decision."
    ),
    status_code=status.HTTP_200_OK,
)
async def apply_recommendation_decision(
    review_id: str,
    body: ApplyRecommendationDecisionRequest,
    request: Request,
    user: RadiaUserDep,
    service: ReviewHistoryServiceDep,
) -> APIResponse[ReviewHistoryEntry]:
    updated_entry = await to_thread.run_sync(
        lambda: service.apply_recommendation_decision(
            review_id=review_id,
            payload=body,
            reviewer_id=user.email or user.user_id,
            owner_id=None if user.is_admin else user.subject_key,
        )
    )
    return APIResponse(data=updated_entry, request_id=request.state.request_id)


@router.post(
    "/history/{review_id}/jama-write",
    response_model=APIResponse[ReviewHistoryEntry],
    summary="Write the approved Description back to Jama",
    description=(
        "Writes the Description approved by the saved reviewer decision to the Jama item "
        "the review was run on: the final recommendation for 'Ready to replace', or the "
        "reviewer's modified text for 'Accept, but modify'. Rejected recommendations are "
        "never written. Only the Description field is changed, and the write runs as the "
        "signed-in user's linked Jama account so Jama enforces their permissions."
    ),
    status_code=status.HTTP_200_OK,
)
async def write_decision_to_jama(
    review_id: str,
    request: Request,
    user: RadiaUserDep,
    service: ReviewHistoryServiceDep,
    jama_service: JamaServiceDep,
) -> APIResponse[ReviewHistoryEntry]:
    logger.info("jama_write_requested", review_id=review_id)
    updated_entry = await to_thread.run_sync(
        lambda: service.write_decision_to_jama(
            review_id=review_id,
            jama_service=jama_service,
            written_by=user.email or user.user_id,
            owner_id=None if user.is_admin else user.subject_key,
        )
    )
    return APIResponse(data=updated_entry, request_id=request.state.request_id)
