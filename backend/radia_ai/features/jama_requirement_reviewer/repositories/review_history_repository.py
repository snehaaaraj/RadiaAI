"""Blob-backed repository for review history records.

Each review entry is stored as a JSON blob under the ``review-history/``
prefix, keyed by its ``review_id``.  This makes the repository stateless
across Vercel serverless invocations while reusing the Azure Blob Storage
account already configured for the project.

Entries older than 10 days are automatically deleted during list operations.
"""
# ruff: noqa: TC001

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from azure.core.exceptions import ResourceModifiedError, ResourceNotFoundError
from pydantic import ValidationError as PydanticValidationError

from app.core.azure_clients import BlobStorageClient
from app.core.exceptions import ValidationError
from radia_ai.features.jama_requirement_reviewer.models.review_history_models import (
    FindingDisposition,
    JamaWriteRecord,
    RecommendationDecision,
    ReviewHistoryEntry,
    ReviewSet,
    ReviewWorkflow,
)

if TYPE_CHECKING:
    from collections.abc import Callable

logger = logging.getLogger(__name__)

_BLOB_PREFIX = "review-history/"
# Set records live under their own prefix so history listing never reads them.
_SET_BLOB_PREFIX = "review-sets/"
_RETENTION_DAYS = 10


class ReviewHistoryRepository:
    """Blob Storage-backed repository for review history and dispositions."""

    def __init__(self, blob_client: BlobStorageClient) -> None:
        self._blob = blob_client

    # -- helpers -------------------------------------------------------------

    def _blob_name(self, review_id: str) -> str:
        return f"{_BLOB_PREFIX}{review_id}.json"

    def _put(self, entry: ReviewHistoryEntry) -> None:
        self._blob.upload_blob(
            self._blob_name(entry.review_id),
            entry.model_dump_json().encode(),
            content_type="application/json",
        )

    def _get(self, review_id: str) -> ReviewHistoryEntry | None:
        try:
            data = self._blob.download_blob(self._blob_name(review_id))
        except ResourceNotFoundError:
            return None
        return ReviewHistoryEntry.model_validate_json(data)

    def _get_with_etag(self, review_id: str) -> tuple[ReviewHistoryEntry | None, str | None]:
        try:
            data, etag = self._blob.download_blob_with_etag(self._blob_name(review_id))
        except ResourceNotFoundError:
            return None, None
        return ReviewHistoryEntry.model_validate_json(data), etag

    def _update(
        self,
        review_id: str,
        owner_id: str | None,
        transform: Callable[[ReviewHistoryEntry], ReviewHistoryEntry],
    ) -> ReviewHistoryEntry:
        for _ in range(5):
            entry, etag = self._get_with_etag(review_id)
            if entry is None or (owner_id is not None and entry.owner_id != owner_id):
                raise ValidationError(
                    "Review ID not found in history.",
                    detail={"review_id": review_id},
                )
            updated_entry = transform(entry)
            try:
                self._blob.upload_blob_if_match(
                    self._blob_name(review_id),
                    updated_entry.model_dump_json().encode(),
                    etag or "",
                    content_type="application/json",
                )
                return updated_entry
            except ResourceModifiedError:
                continue
        raise ValidationError(
            "Review is being updated elsewhere. Please retry.",
            detail={"review_id": review_id},
        )

    # -- public API (unchanged signatures) -----------------------------------

    def add_entry(self, entry: ReviewHistoryEntry) -> None:
        self._put(entry)

    def add_set(self, review_set: ReviewSet) -> None:
        self._blob.upload_blob(
            f"{_SET_BLOB_PREFIX}{review_set.set_id}.json",
            review_set.model_dump_json().encode(),
            content_type="application/json",
        )

    def get_set(self, set_id: str, owner_id: str | None = None) -> ReviewSet:
        """Return one set record; ``owner_id`` restricts lookup to that user's set."""
        try:
            review_set: ReviewSet | None = ReviewSet.model_validate_json(
                self._blob.download_blob(f"{_SET_BLOB_PREFIX}{set_id}.json")
            )
        except ResourceNotFoundError:
            review_set = None
        # Another user's set is reported as missing so set ids cannot be probed.
        if review_set is None or (owner_id is not None and review_set.owner_id != owner_id):
            raise ValidationError("Set review ID not found.", detail={"set_id": set_id})
        return review_set

    def cleanup_old_entries(self) -> int:
        """Delete entries and set records older than RETENTION_DAYS. Returns count deleted."""
        cutoff = datetime.now(UTC) - timedelta(days=_RETENTION_DAYS)
        blobs = [
            *self._blob.list_blobs(prefix=_BLOB_PREFIX),
            *self._blob.list_blobs(prefix=_SET_BLOB_PREFIX),
        ]
        deleted = 0

        for blob_meta in blobs:
            last_modified_str = blob_meta.get("last_modified")
            if not last_modified_str:
                continue

            try:
                last_modified = datetime.fromisoformat(last_modified_str.replace("Z", "+00:00"))
                if last_modified < cutoff:
                    self._blob.delete_blob(blob_meta["name"])
                    deleted += 1
                    logger.info(
                        "deleted_old_review_history",
                        extra={
                            "blob": blob_meta["name"],
                            "age_days": (datetime.now(UTC) - last_modified).days,
                        },
                    )
            except Exception:
                logger.warning("cleanup_failed_for_blob", extra={"blob": blob_meta["name"]})
                continue

        return deleted

    def list_entries(
        self,
        workflow: ReviewWorkflow | None = None,
        limit: int = 100,
        owner_id: str | None = None,
        set_id: str | None = None,
    ) -> list[ReviewHistoryEntry]:
        """List newest entries first; ``owner_id``/``set_id`` restrict to one user or set."""
        # Auto-cleanup on every list call (lightweight, runs async in background on Vercel)
        try:
            deleted = self.cleanup_old_entries()
            if deleted > 0:
                logger.info("review_history_cleanup", extra={"deleted_count": deleted})
        except Exception:
            logger.exception("review_history_cleanup_failed")

        blobs = self._blob.list_blobs(prefix=_BLOB_PREFIX)
        # Sort newest-first by last_modified (already ISO strings)
        blobs.sort(key=lambda b: b.get("last_modified", ""), reverse=True)

        entries: list[ReviewHistoryEntry] = []
        for blob_meta in blobs:
            if len(entries) >= limit:
                break
            try:
                data = self._blob.download_blob(blob_meta["name"])
                entry = ReviewHistoryEntry.model_validate_json(data)
            except (ResourceNotFoundError, PydanticValidationError):
                logger.warning("skipping_corrupt_history_blob", extra={"blob": blob_meta["name"]})
                continue
            if workflow is not None and entry.workflow != workflow:
                continue
            if owner_id is not None and entry.owner_id != owner_id:
                continue
            if set_id is not None and entry.set_id != set_id:
                continue
            entries.append(entry)
        return entries

    def find_by_idempotency_key(
        self, owner_id: str, idempotency_key: str
    ) -> ReviewHistoryEntry | None:
        """Find a previously recorded requirement review for this caller and key."""
        for blob_meta in self._blob.list_blobs(prefix=_BLOB_PREFIX):
            try:
                entry = ReviewHistoryEntry.model_validate_json(
                    self._blob.download_blob(blob_meta["name"])
                )
            except (ResourceNotFoundError, PydanticValidationError):
                continue
            if entry.owner_id == owner_id and entry.idempotency_key == idempotency_key:
                return entry
        return None

    def apply_disposition(
        self,
        review_id: str,
        disposition: FindingDisposition,
        owner_id: str | None = None,
    ) -> ReviewHistoryEntry:
        """Record a disposition; ``owner_id`` restricts the update to that user's review."""

        def transform(entry: ReviewHistoryEntry) -> ReviewHistoryEntry:
            if disposition.finding_index >= len(entry.findings):
                raise ValidationError(
                    "Finding index is out of range for this review.",
                    detail={
                        "review_id": review_id,
                        "finding_index": disposition.finding_index,
                        "finding_count": len(entry.findings),
                    },
                )
            updated_dispositions = [
                item
                for item in entry.dispositions
                if item.finding_index != disposition.finding_index
            ]
            updated_dispositions.append(disposition)
            return entry.model_copy(update={"dispositions": updated_dispositions})

        return self._update(review_id, owner_id, transform)

    def apply_recommendation_decision(
        self,
        review_id: str,
        decision: RecommendationDecision,
        owner_id: str | None = None,
    ) -> ReviewHistoryEntry:
        """Record a decision on the final recommendation; ``owner_id`` restricts the update."""

        def transform(entry: ReviewHistoryEntry) -> ReviewHistoryEntry:
            if entry.final_recommendation is None:
                raise ValidationError(
                    "This review has no final recommendation to decide on.",
                    detail={"review_id": review_id},
                )
            return entry.model_copy(update={"recommendation_decision": decision})

        return self._update(review_id, owner_id, transform)

    def get_entry(self, review_id: str, owner_id: str | None = None) -> ReviewHistoryEntry:
        """Return one entry; ``owner_id`` restricts lookup to that user's review."""
        entry = self._get(review_id)
        # Another user's review is reported as missing so review ids cannot be probed.
        if entry is None or (owner_id is not None and entry.owner_id != owner_id):
            raise ValidationError(
                "Review ID not found in history.",
                detail={"review_id": review_id},
            )
        return entry

    def record_jama_write(
        self, review_id: str, record: JamaWriteRecord, owner_id: str | None = None
    ) -> ReviewHistoryEntry:
        """Record that the approved Description was written back to Jama."""
        return self._update(
            review_id,
            owner_id,
            lambda entry: entry.model_copy(update={"jama_write": record}),
        )
