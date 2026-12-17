"""Unit tests for standards and review history endpoints."""

import pytest
from fastapi.testclient import TestClient
from tests.conftest import InMemoryBlobClient

from app.core.exceptions import ValidationError
from radia_ai.features.jama_requirement_reviewer.models.review_history_models import (
    CreateReviewSetRequest,
)
from radia_ai.features.jama_requirement_reviewer.models.review_models import (
    ConsolidatedReviewResult,
    ReviewCompletion,
)
from radia_ai.features.jama_requirement_reviewer.repositories.review_history_repository import (
    ReviewHistoryRepository,
)
from radia_ai.features.jama_requirement_reviewer.services.review_history_service import (
    ReviewHistoryService,
)

_SET_REQUIREMENT = {"text": "The subsystem should respond fast.", "source": "set"}


@pytest.mark.unit
def test_set_review_id_groups_requirement_reviews(client: TestClient) -> None:
    created = client.post(
        "/api/v1/review/sets", json={"filename": "spec.pdf", "requirement_count": 2}
    )
    assert created.status_code == 201
    review_set = created.json()["data"]
    set_id = review_set["set_id"]
    assert set_id.startswith("set-")
    assert review_set["filename"] == "spec.pdf"
    assert review_set["requirement_count"] == 2

    review_ids = {
        client.post(
            "/api/v1/review/requirement",
            json={**_SET_REQUIREMENT, "requirement_id": f"REQ-{n}", "set_id": set_id},
        ).json()["data"]["review_id"]
        for n in (1, 2)
    }

    entries = client.get("/api/v1/review/history", params={"workflow": "set"}).json()["data"][
        "entries"
    ]
    assert {e["review_id"] for e in entries if e.get("set_id") == set_id} == review_ids

    # A reloaded page recovers finished reviews through the set's own results endpoint.
    results = client.get(f"/api/v1/review/sets/{set_id}/results").json()["data"]["entries"]
    assert {e["review_id"] for e in results} == review_ids
    assert {e["subject_id"] for e in results} == {"REQ-1", "REQ-2"}


@pytest.mark.unit
def test_requirement_review_retry_reuses_recorded_result(client: TestClient) -> None:
    headers = {"Idempotency-Key": "set-item-retry-1"}
    payload = {**_SET_REQUIREMENT, "requirement_id": "REQ-RETRY-1"}

    first = client.post("/api/v1/review/requirement", json=payload, headers=headers)
    second = client.post("/api/v1/review/requirement", json=payload, headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["data"]["review_id"] == first.json()["data"]["review_id"]
    entries = client.get("/api/v1/review/history", params={"workflow": "set"}).json()["data"][
        "entries"
    ]
    assert sum(entry["review_id"] == first.json()["data"]["review_id"] for entry in entries) == 1


@pytest.mark.unit
def test_review_history_storage_errors_are_not_reported_as_missing() -> None:
    class FailingBlob(InMemoryBlobClient):
        def download_blob(self, blob_name: str) -> bytes:
            raise RuntimeError(f"storage unavailable for {blob_name}")

    repository = ReviewHistoryRepository(FailingBlob())
    with pytest.raises(RuntimeError, match="storage unavailable"):
        repository.get_entry("rev-storage-error")


@pytest.mark.unit
def test_set_results_reject_unknown_set_id(client: TestClient) -> None:
    unknown = client.get("/api/v1/review/sets/set-00000000-0000-4000-8000-000000000000/results")
    assert unknown.status_code == 422
    assert unknown.json()["error"]["message"] == "Set review ID not found."
    malformed = client.get("/api/v1/review/sets/not-a-set/results")
    assert malformed.status_code == 422


@pytest.mark.unit
@pytest.mark.parametrize(
    "set_id",
    [
        "set-00000000-0000-4000-8000-000000000000",  # well-formed but never issued
        "set-../review-history/x",  # not a server-issued id
    ],
)
def test_requirement_review_rejects_unknown_set_id(client: TestClient, set_id: str) -> None:
    response = client.post(
        "/api/v1/review/requirement", json={**_SET_REQUIREMENT, "set_id": set_id}
    )
    assert response.status_code in (400, 422)


@pytest.mark.unit
def test_requirement_review_rejects_set_id_outside_set_review(client: TestClient) -> None:
    set_id = client.post("/api/v1/review/sets", json={"requirement_count": 1}).json()["data"][
        "set_id"
    ]
    response = client.post(
        "/api/v1/review/requirement",
        json={**_SET_REQUIREMENT, "source": "single", "set_id": set_id},
    )
    assert response.status_code == 422


@pytest.mark.unit
def test_require_set_hides_other_users_sets() -> None:
    service = ReviewHistoryService(ReviewHistoryRepository(InMemoryBlobClient()))
    review_set = service.create_set(CreateReviewSetRequest(requirement_count=3), owner_id="alice")

    assert service.require_set(review_set.set_id, "alice") == review_set
    with pytest.raises(ValidationError, match="Set review ID not found"):
        service.require_set(review_set.set_id, "bob")
    with pytest.raises(ValidationError, match="Set review ID not found"):
        service.list_set_results(review_set.set_id, "bob")


@pytest.mark.unit
def test_get_standards_returns_references(client: TestClient) -> None:
    response = client.get("/api/v1/standards")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    standards = body["data"]["standards"]
    assert len(standards) >= 1
    assert any(item["key"] == "incose" for item in standards)


@pytest.mark.unit
def test_requirement_review_reports_and_records_time_taken(client: TestClient) -> None:
    review = client.post(
        "/api/v1/review/requirement",
        json={"requirement_id": "REQ-TIME-1", "text": "The subsystem should respond fast."},
    ).json()["data"]
    assert isinstance(review["duration_ms"], int)
    assert review["duration_ms"] >= 0

    entries = client.get("/api/v1/review/history", params={"workflow": "requirement"}).json()[
        "data"
    ]["entries"]
    entry = next(item for item in entries if item["review_id"] == review["review_id"])
    assert entry["duration_ms"] == review["duration_ms"]


@pytest.mark.unit
def test_set_review_requests_are_recorded_with_set_workflow(client: TestClient) -> None:
    review_response = client.post(
        "/api/v1/review/requirement",
        json={
            "requirement_id": "REQ-SET-1",
            "text": "The subsystem should respond fast.",
            "source": "set",
        },
    )
    assert review_response.status_code == 200
    review_id = review_response.json()["data"]["review_id"]

    history_response = client.get("/api/v1/review/history", params={"workflow": "set"})
    assert history_response.status_code == 200
    entries = history_response.json()["data"]["entries"]
    assert any(entry["review_id"] == review_id for entry in entries)
    assert all(entry["workflow"] == "set" for entry in entries)

    # A set-review entry should not show up when filtering for individual reviews.
    requirement_history_response = client.get(
        "/api/v1/review/history", params={"workflow": "requirement"}
    )
    requirement_entries = requirement_history_response.json()["data"]["entries"]
    assert all(entry["review_id"] != review_id for entry in requirement_entries)


@pytest.mark.unit
def test_review_history_and_disposition_flow(client: TestClient) -> None:
    review_response = client.post(
        "/api/v1/review/requirement",
        json={"requirement_id": "REQ-HIST-1", "text": "The subsystem should respond fast."},
    )
    assert review_response.status_code == 200

    history_response = client.get("/api/v1/review/history")
    assert history_response.status_code == 200
    history_body = history_response.json()
    assert history_body["success"] is True
    entries = history_body["data"]["entries"]
    assert len(entries) >= 1

    latest_entry = entries[0]
    review_id = latest_entry["review_id"]
    assert latest_entry["workflow"] == "requirement"
    assert len(latest_entry["findings"]) >= 1

    disposition_response = client.post(
        f"/api/v1/review/history/{review_id}/disposition",
        json={
            "finding_index": 0,
            "disposition": "Accepted",
            "reviewer_comment": "Acknowledged and accepted for update.",
            "reviewer_id": "engineer@example.com",
        },
    )
    assert disposition_response.status_code == 200
    disposition_body = disposition_response.json()
    assert disposition_body["success"] is True
    dispositions = disposition_body["data"]["dispositions"]
    assert len(dispositions) == 1
    assert dispositions[0]["disposition"] == "Accepted"


@pytest.mark.unit
def test_review_history_rejects_out_of_range_finding_index(
    client: TestClient, review_engine
) -> None:
    """A disposition pointing past the stored findings is rejected, not recorded."""
    review_engine.install(
        ConsolidatedReviewResult(findings=[], completion=ReviewCompletion.complete())
    )

    review_response = client.post(
        "/api/v1/review/requirement",
        json={"requirement_id": "REQ-HIST-EMPTY", "text": "The subsystem shall respond."},
    )
    assert review_response.status_code == 200
    review_id = review_response.json()["data"]["review_id"]

    disposition_response = client.post(
        f"/api/v1/review/history/{review_id}/disposition",
        json={"finding_index": 0, "disposition": "Accepted"},
    )

    assert disposition_response.status_code == 422
    disposition_body = disposition_response.json()
    assert disposition_body["success"] is False
    assert disposition_body["error"]["message"] == "Finding index is out of range for this review."


@pytest.mark.unit
def test_review_history_recommendation_decision_flow(client: TestClient) -> None:
    review_response = client.post(
        "/api/v1/review/requirement",
        json={"requirement_id": "REQ-HIST-DECISION", "text": "The subsystem should respond fast."},
    )
    assert review_response.status_code == 200
    review_id = review_response.json()["data"]["review_id"]

    decision_response = client.post(
        f"/api/v1/review/history/{review_id}/decision",
        json={"decision": "ready_to_replace"},
    )
    assert decision_response.status_code == 200
    decision_body = decision_response.json()
    assert decision_body["success"] is True
    recommendation_decision = decision_body["data"]["recommendation_decision"]
    assert recommendation_decision["decision"] == "ready_to_replace"


@pytest.mark.unit
def test_review_history_recommendation_decision_requires_reason_when_rejected(
    client: TestClient,
) -> None:
    review_response = client.post(
        "/api/v1/review/requirement",
        json={"requirement_id": "REQ-HIST-REJECT", "text": "The subsystem should respond fast."},
    )
    assert review_response.status_code == 200
    review_id = review_response.json()["data"]["review_id"]

    decision_response = client.post(
        f"/api/v1/review/history/{review_id}/decision",
        json={"decision": "rejected"},
    )

    assert decision_response.status_code == 422
    decision_body = decision_response.json()
    assert decision_body["success"] is False
    assert "reason" in decision_body["error"]["message"].lower()


@pytest.mark.unit
def test_review_history_recommendation_decision_requires_modified_description(
    client: TestClient,
) -> None:
    review_response = client.post(
        "/api/v1/review/requirement",
        json={"requirement_id": "REQ-HIST-MODIFY", "text": "The subsystem should respond fast."},
    )
    assert review_response.status_code == 200
    review_id = review_response.json()["data"]["review_id"]

    decision_response = client.post(
        f"/api/v1/review/history/{review_id}/decision",
        json={"decision": "accepted_with_modifications"},
    )

    assert decision_response.status_code == 422
    decision_body = decision_response.json()
    assert decision_body["success"] is False
    assert "modified description" in decision_body["error"]["message"].lower()

    decision_response = client.post(
        f"/api/v1/review/history/{review_id}/decision",
        json={
            "decision": "accepted_with_modifications",
            "modified_description": "The subsystem shall respond within 200 ms.",
        },
    )
    assert decision_response.status_code == 200
    recommendation_decision = decision_response.json()["data"]["recommendation_decision"]
    assert recommendation_decision["decision"] == "accepted_with_modifications"
    assert (
        recommendation_decision["modified_description"]
        == "The subsystem shall respond within 200 ms."
    )


@pytest.mark.unit
def test_review_history_cleanup_deletes_old_entries(test_app) -> None:
    """Entries older than 10 days are automatically deleted during list."""
    from datetime import UTC, datetime, timedelta

    from radia_ai.features.jama_requirement_reviewer.models.review_history_models import (
        ReviewHistoryEntry,
        ReviewWorkflow,
    )
    from radia_ai.features.jama_requirement_reviewer.models.review_models import (
        DeterminismConfigSnapshot,
        DeterminismContext,
        ReviewStatus,
    )
    from radia_ai.features.jama_requirement_reviewer.repositories.review_history_repository import (
        ReviewHistoryRepository,
    )

    # Get the repository directly from app state
    repo: ReviewHistoryRepository = test_app.state.review_history_repository
    blob_client = repo._blob

    # Create a minimal determinism context
    determinism = DeterminismContext(
        reviewer_bundle_version="1.0.0",
        config_hash="test-hash",
        config_snapshot=DeterminismConfigSnapshot(
            temperature=0.0,
            max_tokens=4096,
            retrieval_top_k=5,
        ),
    )

    # Create an old entry (11 days ago)
    old_entry = ReviewHistoryEntry(
        review_id="old-review-123",
        workflow=ReviewWorkflow.REQUIREMENT,
        created_at=(datetime.now(UTC) - timedelta(days=11)).isoformat(),
        overall=ReviewStatus.REVISION_RECOMMENDED,
        determinism=determinism,
    )
    blob_client.upload_blob(
        "review-history/old-review-123.json",
        old_entry.model_dump_json().encode(),
    )

    # Create a recent entry (2 days ago)
    recent_entry = ReviewHistoryEntry(
        review_id="recent-review-456",
        workflow=ReviewWorkflow.REQUIREMENT,
        created_at=(datetime.now(UTC) - timedelta(days=2)).isoformat(),
        overall=ReviewStatus.ACCEPTABLE,
        determinism=determinism,
    )
    repo.add_entry(recent_entry)

    # Patch the list_blobs to return proper timestamps
    original_list_blobs = blob_client.list_blobs

    def patched_list_blobs(prefix: str = "") -> list:
        blobs = original_list_blobs(prefix)
        for blob in blobs:
            if "old-review" in blob["name"]:
                blob["last_modified"] = (datetime.now(UTC) - timedelta(days=11)).isoformat()
        return blobs

    blob_client.list_blobs = patched_list_blobs

    # List entries - this should trigger cleanup
    entries = repo.list_entries()

    # Only the recent entry should remain
    assert len(entries) == 1
    assert entries[0].review_id == "recent-review-456"
    assert "review-history/old-review-123.json" not in blob_client._blobs
