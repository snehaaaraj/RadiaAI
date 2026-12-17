"""
Azure service client wrappers.

Thin wrappers around the Azure SDKs providing typed interfaces for:
  - Azure OpenAI (chat completions + embeddings)
  - Azure AI Search (index management, document upload, vector/hybrid search)
  - Azure Blob Storage (upload/download blobs)

Each client is designed to be instantiated once at startup (via the DI container)
and reused for the lifetime of the application.
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Any, cast

from azure.core import MatchConditions
from azure.core.credentials import AzureKeyCredential
from azure.core.exceptions import ResourceNotFoundError
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    HnswAlgorithmConfiguration,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    SearchIndex,
    SemanticConfiguration,
    SemanticField,
    SemanticPrioritizedFields,
    SemanticSearch,
    SimpleField,
    VectorSearch,
    VectorSearchProfile,
)
from azure.search.documents.models import VectorizedQuery
from azure.storage.blob import BlobServiceClient, ContentSettings
from openai import AzureOpenAI

from app.core.config import AppSettings, AzureBlobSettings, AzureOpenAISettings, AzureSearchSettings
from app.core.exceptions import EmbeddingError, LLMError
from app.core.logging import get_logger

if TYPE_CHECKING:
    from collections.abc import Iterator

    from openai.types.chat import ChatCompletionMessage

logger = get_logger(__name__)

# Container Apps ingress closes a request after 240s. Bound a single OpenAI call
# (including the SDK's own retries) so a slow review fails cleanly instead of
# being cut off by the platform while the server keeps working.
_OPENAI_TIMEOUT_SECONDS = 90.0
_OPENAI_MAX_RETRIES = 1

_SEARCH_UPLOAD_BATCH_SIZE = 100


# ---------------------------------------------------------------------------
# Azure OpenAI client
# ---------------------------------------------------------------------------


class OpenAIClient:
    """Wraps Azure OpenAI for chat completions and embedding generation."""

    def __init__(self, settings: AzureOpenAISettings) -> None:
        self._settings = settings
        self._client = AzureOpenAI(
            azure_endpoint=str(settings.endpoint),
            api_key=settings.api_key,
            api_version=settings.api_version,
            timeout=_OPENAI_TIMEOUT_SECONDS,
            max_retries=_OPENAI_MAX_RETRIES,
        )

    def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Generate embedding vectors for a batch of texts."""
        if not texts:
            return []

        try:
            # Truncate to stay within the 8192 token limit
            truncated = [t[:30000] for t in texts]
            response = self._client.embeddings.create(
                input=truncated,
                model=self._settings.embedding_deployment,
                dimensions=self._settings.embedding_dimensions,
            )
            return [item.embedding for item in response.data]
        except Exception as e:
            logger.error(
                "embedding_generation_failed",
                model=self._settings.embedding_deployment,
                text_count=len(texts),
                error=str(e),
            )
            raise EmbeddingError(
                message=f"Failed to generate embeddings for {len(texts)} text(s)",
                model=self._settings.embedding_deployment,
                original_error=str(e),
                detail={"text_count": len(texts)},
            ) from e

    def probe(self) -> None:
        """Verify that the Azure OpenAI endpoint accepts authenticated requests."""
        self._client.models.list()

    def chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        model: str | None = None,
    ) -> str:
        """
        Run a chat completion and return the assistant message content.

        *model* overrides the default ``chat_deployment`` for this call only,
        so latency-sensitive callers (e.g. the RAG chat endpoint) can target a
        faster deployment without affecting other callers (e.g. the Jama
        Requirement Reviewer, which stays on the configured reasoning model).
        """
        target_model = model or self._settings.chat_deployment
        try:
            kwargs: dict[str, Any] = {
                "model": target_model,
                "messages": messages,
                "max_completion_tokens": max_tokens or self._settings.max_tokens,
            }
            # Some models (e.g. GPT-5, o-series) only support temperature=1.
            # Only pass temperature if explicitly requested and non-default.
            temp = temperature if temperature is not None else self._settings.temperature
            if temp > 0.0:
                kwargs["temperature"] = temp

            response = self._client.chat.completions.create(**kwargs)
            return response.choices[0].message.content or ""
        except Exception as e:
            logger.error(
                "chat_completion_failed",
                model=target_model,
                message_count=len(messages),
                error=str(e),
            )
            raise LLMError(
                message=f"Chat completion failed with model {target_model}",
                model=target_model,
                original_error=str(e),
                detail={"message_count": len(messages)},
            ) from e

    def chat_completion_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        model: str | None = None,
    ) -> ChatCompletionMessage:
        """
        Run one chat completion with function-calling tools offered, returning the
        raw assistant message (``.content`` and, when the model requests one or
        more tools, ``.tool_calls``) rather than just the text.

        Used only by the MCP tool-calling loop (``app.services.mcp.orchestrator``):
        every other caller wants plain text and should keep using
        ``chat_completion``/``stream_chat_completion``, which never see tool calls.
        """
        target_model = model or self._settings.chat_deployment
        try:
            kwargs: dict[str, Any] = {
                "model": target_model,
                "messages": messages,
                "max_completion_tokens": max_tokens or self._settings.max_tokens,
                "tools": tools,
                "tool_choice": "auto",
            }
            temp = temperature if temperature is not None else self._settings.temperature
            if temp > 0.0:
                kwargs["temperature"] = temp

            response = self._client.chat.completions.create(**kwargs)
            return cast("ChatCompletionMessage", response.choices[0].message)
        except Exception as e:
            logger.error(
                "chat_completion_with_tools_failed",
                model=target_model,
                message_count=len(messages),
                tool_count=len(tools),
                error=str(e),
            )
            raise LLMError(
                message=f"Tool-augmented chat completion failed with model {target_model}",
                model=target_model,
                original_error=str(e),
                detail={"message_count": len(messages)},
            ) from e

    def stream_chat_completion(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        model: str | None = None,
    ) -> Iterator[str]:
        """
        Run a chat completion in streaming mode, yielding answer text deltas as
        they arrive from Azure OpenAI instead of blocking until the full
        response is generated.

        This is a blocking generator - the caller (``RAGService``) is expected
        to run it on a worker thread, matching ``chat_completion``'s sync API.
        """
        target_model = model or self._settings.chat_deployment
        try:
            kwargs: dict[str, Any] = {
                "model": target_model,
                "messages": messages,
                "max_completion_tokens": max_tokens or self._settings.max_tokens,
                "stream": True,
            }
            temp = temperature if temperature is not None else self._settings.temperature
            if temp > 0.0:
                kwargs["temperature"] = temp

            stream = self._client.chat.completions.create(**kwargs)
            for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta.content
                if delta:
                    yield delta
        except Exception as e:
            logger.error(
                "chat_stream_completion_failed",
                model=target_model,
                message_count=len(messages),
                error=str(e),
            )
            raise LLMError(
                message=f"Streaming chat completion failed with model {target_model}",
                model=target_model,
                original_error=str(e),
                detail={"message_count": len(messages)},
            ) from e


# ---------------------------------------------------------------------------
# Azure AI Search client
# ---------------------------------------------------------------------------


class SearchService:
    """Wraps Azure AI Search for index management and querying."""

    def __init__(
        self, settings: AzureSearchSettings, openai_client: OpenAIClient, app_settings: AppSettings
    ) -> None:
        self._settings = settings
        self._openai = openai_client
        self._app_settings = app_settings
        credential = AzureKeyCredential(settings.api_key)
        self._index_client = SearchIndexClient(
            endpoint=str(settings.endpoint), credential=credential
        )
        self._search_client = SearchClient(
            endpoint=str(settings.endpoint),
            index_name=settings.index_name,
            credential=credential,
        )

    # -- Index management --

    def probe(self) -> None:
        """Verify that the configured search index is reachable."""
        self._index_client.get_index(self._settings.index_name)

    def ensure_index(self) -> None:
        """Create or update the search index with the expected schema."""
        embedding_dims = self._app_settings.azure_openai.embedding_dimensions

        fields = [
            SimpleField(
                name="chunk_id", type=SearchFieldDataType.String, key=True, filterable=True
            ),
            SearchableField(
                name="content", type=SearchFieldDataType.String, analyzer_name="en.microsoft"
            ),
            SimpleField(
                name="source", type=SearchFieldDataType.String, filterable=True, facetable=True
            ),
            SimpleField(
                name="filename", type=SearchFieldDataType.String, filterable=True, facetable=True
            ),
            SimpleField(
                name="document_type",
                type=SearchFieldDataType.String,
                filterable=True,
                facetable=True,
            ),
            SimpleField(name="section", type=SearchFieldDataType.String, filterable=True),
            SimpleField(name="page_number", type=SearchFieldDataType.Int32, filterable=True),
            SimpleField(name="chunk_index", type=SearchFieldDataType.Int32, filterable=True),
            SimpleField(name="file_hash", type=SearchFieldDataType.String, filterable=True),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=embedding_dims,
                vector_search_profile_name="default-vector-profile",
            ),
        ]

        vector_search = VectorSearch(
            algorithms=[HnswAlgorithmConfiguration(name="default-hnsw")],
            profiles=[
                VectorSearchProfile(
                    name="default-vector-profile", algorithm_configuration_name="default-hnsw"
                )
            ],
        )

        semantic_config = SemanticConfiguration(
            name=self._settings.semantic_config_name,
            prioritized_fields=SemanticPrioritizedFields(
                title_field=SemanticField(field_name="filename"),
                content_fields=[SemanticField(field_name="content")],
                keywords_fields=[SemanticField(field_name="document_type")],
            ),
        )

        index = SearchIndex(
            name=self._settings.index_name,
            fields=fields,
            vector_search=vector_search,
            semantic_search=SemanticSearch(configurations=[semantic_config]),
        )

        # NOTE: This runs on every application startup (including every serverless
        # cold start on Vercel). It must never silently delete an existing index -
        # doing so previously wiped all ingested documents when a *transient*
        # error (throttling, a concurrent cold start racing on the same PUT,
        # a network blip, etc.) was mistaken for a genuine schema conflict.
        # Deleting a populated index is only ever appropriate as a deliberate,
        # human-initiated maintenance action - never as an automatic fallback.
        try:
            self._index_client.get_index(self._settings.index_name)
        except ResourceNotFoundError:
            # Index does not exist yet - safe to create from scratch.
            self._index_client.create_or_update_index(index)
            logger.info("search_index_created", index_name=self._settings.index_name)
            return

        try:
            self._index_client.create_or_update_index(index)
        except Exception:
            # The index already exists and updating its schema failed (e.g. an
            # incompatible field type change). Surface this loudly instead of
            # deleting production data automatically - a real schema migration
            # requires an explicit, deliberate recreation step.
            logger.exception(
                "search_index_schema_update_failed",
                index_name=self._settings.index_name,
            )
            raise

        logger.info("search_index_ensured", index_name=self._settings.index_name)

    # -- Document operations --

    def upload_documents(self, documents: list[dict[str, Any]]) -> int:
        """Upload (merge-or-upload) documents into the search index. Returns count uploaded."""
        if not documents:
            return 0

        succeeded = 0
        for offset in range(0, len(documents), _SEARCH_UPLOAD_BATCH_SIZE):
            batch = documents[offset : offset + _SEARCH_UPLOAD_BATCH_SIZE]
            result = self._search_client.upload_documents(documents=batch)
            batch_succeeded = sum(1 for item in result if item.succeeded)
            succeeded += batch_succeeded
            logger.info(
                "document_batch_uploaded",
                batch_number=(offset // _SEARCH_UPLOAD_BATCH_SIZE) + 1,
                batch_size=len(batch),
                succeeded=batch_succeeded,
            )

        logger.info("documents_uploaded", total=len(documents), succeeded=succeeded)
        return succeeded

    def delete_documents_by_file_hash(self, file_hash: str) -> None:
        """Delete all chunks belonging to a specific file hash."""
        chunks = self.get_document_chunks(file_hash)
        chunk_ids = [chunk["chunk_id"] for chunk in chunks]
        for offset in range(0, len(chunk_ids), _SEARCH_UPLOAD_BATCH_SIZE):
            batch = [
                {"chunk_id": chunk_id}
                for chunk_id in chunk_ids[offset : offset + _SEARCH_UPLOAD_BATCH_SIZE]
            ]
            results = self._search_client.delete_documents(documents=batch)
            if any(not result.succeeded for result in results):
                raise RuntimeError(
                    f"Could not delete every indexed chunk for file hash {file_hash}"
                )
        if chunk_ids:
            logger.info("chunks_deleted", file_hash=file_hash, count=len(chunk_ids))

    def get_document_chunks(self, file_hash: str) -> list[dict[str, Any]]:
        """Return every indexed chunk belonging to a file, ordered by chunk position."""
        results = self._search_client.search(
            search_text="*",
            filter=f"file_hash eq '{file_hash}'",
            select=["chunk_id", "content", "chunk_index", "page_number", "section"],
        )
        chunks = [dict(chunk) for page in results.by_page() for chunk in page]
        chunks.sort(key=lambda chunk: int(chunk.get("chunk_index") or 0))
        return chunks

    def iter_indexed_document_chunks(self) -> Iterator[dict[str, Any]]:
        """Iterate all index rows needed to backfill a newly created document catalog."""
        results = self._search_client.search(
            search_text="*",
            select=[
                "chunk_id",
                "source",
                "filename",
                "document_type",
                "file_hash",
                "chunk_index",
                "page_number",
                "section",
            ],
        )
        for page in results.by_page():
            yield from (dict(row) for row in page)

    # -- Search --

    def search(
        self,
        query: str,
        *,
        mode: str = "hybrid",
        top_k: int | None = None,
        filters: dict[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        """Execute keyword, vector, or hybrid search."""
        top = top_k or self._app_settings.retrieval_top_k
        filter_expr = _build_filter(filters) if filters else None

        vector_query = None
        search_text: str | None = query

        if mode in ("vector", "hybrid"):
            embeddings = self._openai.generate_embeddings([query])
            if embeddings:
                vector_query = VectorizedQuery(
                    vector=embeddings[0],
                    k_nearest_neighbors=top,
                    fields="content_vector",
                )

        if mode == "vector":
            search_text = None

        results = self._search_client.search(
            search_text=search_text,
            vector_queries=[vector_query] if vector_query else None,
            filter=filter_expr,
            top=top,
            select=[
                "chunk_id",
                "content",
                "source",
                "filename",
                "document_type",
                "section",
                "page_number",
            ],
        )

        return [
            {
                "chunk_id": r["chunk_id"],
                "score": r.get("@search.score", 0.0),
                "content": r["content"],
                "source": r.get("source", ""),
                "filename": r.get("filename", ""),
                "document_type": r.get("document_type", ""),
                "section": r.get("section", ""),
                "page_number": r.get("page_number"),
                "highlights": list((r.get("@search.highlights") or {}).get("content", [])),
            }
            for r in results
        ]

    def get_indexed_file_hashes(self) -> set[str]:
        """Return all distinct file_hash values currently in the index."""
        try:
            results = self._search_client.search(
                search_text="*",
                select=["file_hash"],
            )
            return {r["file_hash"] for r in results if r.get("file_hash")}
        except Exception:
            logger.exception("get_indexed_file_hashes_failed")
            raise

    def get_indexed_files(self, *, source: str) -> dict[str, set[str]]:
        """Return indexed file hashes grouped by filename for one source.

        This is used by source synchronizers to reconcile files that were
        removed or replaced upstream without relying on an external manifest.
        Errors are raised because an incomplete result could cause valid search
        documents to be deleted.
        """
        results = self._search_client.search(
            search_text="*",
            filter=f"source eq '{source}'",
            select=["filename", "file_hash"],
        )
        indexed: dict[str, set[str]] = {}
        for result in results:
            filename = result.get("filename")
            file_hash = result.get("file_hash")
            if filename and file_hash:
                indexed.setdefault(filename, set()).add(file_hash)
        return indexed


# ---------------------------------------------------------------------------
# Azure Blob Storage client
# ---------------------------------------------------------------------------


class BlobStorageClient:
    """Wraps Azure Blob Storage for document upload/download."""

    def __init__(self, settings: AzureBlobSettings) -> None:
        self._settings = settings
        self._service_client = BlobServiceClient.from_connection_string(settings.connection_string)
        self._container_client = self._service_client.get_container_client(settings.container_name)

    def upload_blob(
        self, blob_name: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str:
        """Upload a blob and return its URL."""
        blob_client = self._container_client.get_blob_client(blob_name)
        blob_client.upload_blob(
            data,
            overwrite=True,
            content_settings=ContentSettings(content_type=content_type),
        )
        return cast(str, blob_client.url)

    def download_blob_with_etag(self, blob_name: str) -> tuple[bytes, str]:
        """Download a blob and return its current ETag for conditional updates."""
        blob_client = self._container_client.get_blob_client(blob_name)
        download = blob_client.download_blob()
        properties = blob_client.get_blob_properties()
        return download.readall(), str(properties.etag)

    def upload_blob_if_match(
        self,
        blob_name: str,
        data: bytes,
        etag: str,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Replace a blob only if it still has the supplied ETag."""
        blob_client = self._container_client.get_blob_client(blob_name)
        blob_client.upload_blob(
            data,
            overwrite=True,
            etag=etag,
            match_condition=MatchConditions.IfNotModified,
            content_settings=ContentSettings(content_type=content_type),
        )
        return cast(str, blob_client.url)

    def probe(self) -> None:
        """Verify that the configured blob container is reachable."""
        self._container_client.get_container_properties()

    def ensure_container(self) -> None:
        """Create the configured container (private access) if it does not exist yet."""
        from azure.core.exceptions import ResourceExistsError

        try:
            self._container_client.create_container()
        except ResourceExistsError:
            return

    def download_blob(self, blob_name: str) -> bytes:
        """Download blob content as bytes."""
        blob_client = self._container_client.get_blob_client(blob_name)
        return blob_client.download_blob().readall()

    def list_blobs(self, prefix: str = "") -> list[dict[str, Any]]:
        """List blobs with metadata."""
        blobs = self._container_client.list_blobs(name_starts_with=prefix or None)
        return [
            {
                "name": blob.name,
                "size": blob.size,
                "last_modified": blob.last_modified.isoformat() if blob.last_modified else None,
                "content_type": blob.content_settings.content_type
                if blob.content_settings
                else None,
                "etag": blob.etag,
            }
            for blob in blobs
        ]

    def delete_blob(self, blob_name: str) -> None:
        """Delete a blob by name."""
        blob_client = self._container_client.get_blob_client(blob_name)
        blob_client.delete_blob()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def compute_file_hash(data: bytes) -> str:
    """Compute a SHA-256 hash for file change detection."""
    return hashlib.sha256(data).hexdigest()


def _build_filter(filters: dict[str, str]) -> str:
    """Build an OData filter expression from key-value pairs."""
    parts = [f"{key} eq '{value}'" for key, value in filters.items() if value]
    return " and ".join(parts) if parts else ""
