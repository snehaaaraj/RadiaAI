"""
Dependency injection container.

This module is the single place where concrete implementations are wired to
abstract interfaces. Endpoint handlers declare what they need via type annotations
and Depends(); this module provides the actual instances.

Initialises Azure OpenAI, Azure AI Search, and Blob Storage clients at startup.
Wires the LLM review enhancer into all reviewers for LLM-based review.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager, suppress
from typing import Annotated, cast

import anyio
from anyio import to_thread
from fastapi import Depends, FastAPI, Request

from app.core.azure_clients import BlobStorageClient, OpenAIClient, SearchService
from app.core.config import AppSettings, get_settings
from app.core.logging import get_logger
from app.core.security import RadiaUserDep
from app.documents.repository import DocumentCatalogRepository
from app.ingestion.job_store import IngestionJobStore
from app.ingestion.service import IngestionService
from app.ingestion.sharepoint_webhook import SharePointWebhookService
from app.ingestion.status_store import IngestionStatusStore
from app.rag.llm_review_enhancer_v2 import LLMReviewEnhancer
from app.rag.service import RAGService
from app.services.mcp.client import MCPClientAdapter
from app.services.mcp.violet_accounts import VioletAccountService, VioletCredentialRepository
from radia_ai.features.jama_requirement_reviewer.connectors.jama_client import (
    JamaTokenCache,
)
from radia_ai.features.jama_requirement_reviewer.connectors.sharepoint_client import (
    SharePointStandardsClient,
)
from radia_ai.features.jama_requirement_reviewer.repositories.jama_credential_repository import (
    JamaCredentialRepository,
)
from radia_ai.features.jama_requirement_reviewer.repositories.review_history_repository import (
    ReviewHistoryRepository,
)
from radia_ai.features.jama_requirement_reviewer.reviewers.consolidated import (
    build_category_reviewers,
)
from radia_ai.features.jama_requirement_reviewer.reviewers.orchestrator import ReviewOrchestrator
from radia_ai.features.jama_requirement_reviewer.services.jama_account_service import (
    JamaAccountService,
)
from radia_ai.features.jama_requirement_reviewer.services.jama_service import JamaService
from radia_ai.features.jama_requirement_reviewer.services.requirement_delta_review_service import (
    RequirementDeltaReviewService,
)
from radia_ai.features.jama_requirement_reviewer.services.requirement_review_service import (
    RequirementReviewService,
)
from radia_ai.features.jama_requirement_reviewer.services.review_history_service import (
    ReviewHistoryService,
)
from radia_ai.features.jama_requirement_reviewer.services.review_version_service import (
    ReviewVersionService,
)
from radia_ai.features.jama_requirement_reviewer.services.standards_service import StandardsService
from radia_ai.features.jama_requirement_reviewer.skillz.service import SkillzService
from radia_ai.features.jama_requirement_reviewer.standards.registry import StandardsRegistry
from radia_ai.features.jama_requirement_reviewer.synthesis.recommendation_synthesizer import (
    RecommendationSynthesizer,
)

logger = get_logger(__name__)

# Review requests are served by offloading blocking Azure SDK calls to the AnyIO
# worker threadpool. The default limit (40) is shared by every threadpool user in
# the process, so a large set review could starve unrelated endpoints. Raising it
# keeps headroom for concurrent set reviews plus regular traffic; threads here are
# I/O-bound (waiting on Azure), not CPU-bound, so they stay cheap.
_WORKER_THREAD_LIMIT = 64


def _resolve_settings(app: FastAPI) -> AppSettings:
    """Use explicit app-scoped settings when present, else load the default settings."""
    return getattr(app.state, "settings", None) or get_settings()


# ---------------------------------------------------------------------------
# Lifespan - startup and shutdown hooks
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    FastAPI lifespan context manager.

    Startup: initialise Azure clients, RAG pipeline, ingestion service,
             and hybrid review orchestrator.
    Shutdown: gracefully close connections and flush logs.
    """
    settings = _resolve_settings(app)
    logger.info(
        "application_startup",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
    )

    # Endpoints offload blocking Azure SDK calls to this threadpool; size it so
    # a concurrent set review cannot exhaust the shared default capacity.
    try:
        limiter = to_thread.current_default_thread_limiter()
        if limiter.total_tokens < _WORKER_THREAD_LIMIT:
            limiter.total_tokens = _WORKER_THREAD_LIMIT
        logger.info("worker_threadpool_configured", total_tokens=limiter.total_tokens)
    except (RuntimeError, anyio.WouldBlock):
        logger.warning("worker_threadpool_config_skipped")

    # Azure clients
    openai_client = OpenAIClient(settings.azure_openai)
    search_service = SearchService(settings.azure_search, openai_client, settings)
    blob_client = BlobStorageClient(settings.azure_blob)

    # Ensure the search index exists with the correct schema
    try:
        search_service.ensure_index()
    except Exception:
        logger.exception("search_index_creation_failed")

    document_catalog = DocumentCatalogRepository(settings.azure_search)
    try:
        document_catalog.ensure_index()
        if document_catalog.is_empty():
            document_catalog.backfill(search_service.iter_indexed_document_chunks())
    except Exception:
        logger.exception("document_catalog_initialization_failed")

    app.state.openai_client = openai_client
    app.state.search_service = search_service
    app.state.document_catalog_repository = document_catalog
    app.state.blob_client = blob_client

    # RAG service
    rag_service = RAGService(settings, openai_client, search_service)
    app.state.rag_service = rag_service

    # LLM review enhancer
    llm_enhancer = LLMReviewEnhancer(rag_service)
    app.state.llm_enhancer = llm_enhancer

    # SharePoint + Standards
    sharepoint_client = SharePointStandardsClient(settings.sharepoint)

    # Jama Connect integration. Every request acts as the signed-in user's own
    # linked Jama account; there is no shared service account.
    app.state.jama_token_cache = JamaTokenCache()
    logger.info("jama_service_ready", user_linking_enabled=settings.jama.is_linking_configured)

    # MCP (Model Context Protocol) chat tool integration - disabled by default.
    # The adapter is always constructed so dependants can check `.enabled`
    # without a None check; it never makes a network call unless configured.
    app.state.mcp_client = MCPClientAdapter(settings.mcp)
    logger.info("mcp_client_ready", enabled=settings.mcp.is_configured)

    # Ingestion service
    ingestion_service = IngestionService(
        settings=settings,
        openai_client=openai_client,
        search_service=search_service,
        blob_client=blob_client,
        sharepoint_client=sharepoint_client,
        document_catalog=document_catalog,
    )
    app.state.ingestion_service = ingestion_service
    app.state.ingestion_job_store = IngestionJobStore(settings)

    # Ingestion status store - lets the frontend poll for the outcome of the most
    # recent ingestion run, whether triggered manually or via the SharePoint webhook.
    ingestion_status_store = IngestionStatusStore(blob_client)
    app.state.ingestion_status_store = ingestion_status_store

    # SharePoint webhook - auto-triggers ingestion when documents change in SharePoint,
    # instead of relying solely on the manual "Ingest Documents" button.
    sharepoint_webhook_service = SharePointWebhookService(
        settings=settings.sharepoint,
        sharepoint_client=sharepoint_client,
        blob_client=blob_client,
        job_store=app.state.ingestion_job_store,
    )
    app.state.sharepoint_webhook_service = sharepoint_webhook_service
    if settings.sharepoint.is_webhook_configured:
        try:
            sharepoint_webhook_service.ensure_subscription()
        except Exception:
            logger.exception("sharepoint_webhook_subscription_bootstrap_failed")

    app.state.standards_service = StandardsService(
        StandardsRegistry(), sharepoint_client, sharepoint_webhook_service
    )
    app.state.sharepoint_client = sharepoint_client

    # Skillz rules + final recommendation synthesis
    app.state.skillz_service = _build_skillz_service(settings, sharepoint_client)
    app.state.recommendation_synthesizer = RecommendationSynthesizer(
        openai_client, app.state.skillz_service
    )

    # Note: Auto-sync removed for Vercel serverless compatibility.
    # Use manual ingestion via POST /api/v1/ingest endpoint or UI button instead.
    logger.info("ingestion_service_ready", message="Manual ingestion available via /api/v1/ingest")

    # Review orchestrator (LLM-based review)
    app.state.review_orchestrator = _build_review_orchestrator(
        settings,
        app.state.standards_service,
        llm_enhancer,
        app.state.recommendation_synthesizer,
    )
    app.state.review_version_service = ReviewVersionService(app.state.review_orchestrator)
    app.state.requirement_review_service = RequirementReviewService(app.state.review_orchestrator)
    app.state.review_history_repository = ReviewHistoryRepository(blob_client)
    app.state.review_history_service = ReviewHistoryService(app.state.review_history_repository)
    app.state.requirement_delta_review_service = RequirementDeltaReviewService(
        app.state.review_orchestrator,
        app.state.review_version_service,
    )

    yield  # application runs

    with suppress(Exception):
        await app.state.mcp_client.aclose()

    logger.info("application_shutdown")


# ---------------------------------------------------------------------------
# Common injectable dependencies
# ---------------------------------------------------------------------------

SettingsDep = Annotated[AppSettings, Depends(get_settings)]


def _build_review_orchestrator(
    settings: AppSettings,
    standards_service: StandardsService | None = None,
    llm_enhancer: LLMReviewEnhancer | None = None,
    synthesizer: RecommendationSynthesizer | None = None,
) -> ReviewOrchestrator:
    """Construct the LLM-based review orchestrator with registered reviewers."""
    return ReviewOrchestrator(
        settings=settings,
        reviewers=build_category_reviewers(),
        standards_service=standards_service,
        llm_enhancer=llm_enhancer,
        reviewer_bundle_version="2.0.0",
        synthesizer=synthesizer,
    )


def _build_skillz_service(
    settings: AppSettings, sharepoint_client: SharePointStandardsClient
) -> SkillzService:
    """Skillz rules are read with the SharePoint credentials when they are configured."""
    source = sharepoint_client if settings.sharepoint.is_configured else None
    return SkillzService(settings.skillz, source)


def get_skillz_service(request: Request) -> SkillzService:
    """Resolve the Skillz service, building it for cold serverless invocations."""
    service = getattr(request.app.state, "skillz_service", None)
    if service is None:
        settings = _resolve_settings(request.app)
        sharepoint_client = getattr(
            request.app.state, "sharepoint_client", None
        ) or SharePointStandardsClient(settings.sharepoint)
        service = _build_skillz_service(settings, sharepoint_client)
        request.app.state.skillz_service = service
    return cast(SkillzService, service)


def get_recommendation_synthesizer(request: Request) -> RecommendationSynthesizer | None:
    """
    Resolve the final-recommendation synthesizer.

    Returns None only when the Azure OpenAI client cannot be constructed; the
    review then still returns its scores and findings without a recommendation.
    """
    synthesizer = getattr(request.app.state, "recommendation_synthesizer", None)
    if synthesizer is not None:
        return cast(RecommendationSynthesizer, synthesizer)

    settings = _resolve_settings(request.app)
    try:
        openai_client = getattr(request.app.state, "openai_client", None) or OpenAIClient(
            settings.azure_openai
        )
    except Exception:
        logger.exception("recommendation_synthesizer_bootstrap_failed")
        return None
    request.app.state.openai_client = openai_client
    synthesizer = RecommendationSynthesizer(openai_client, get_skillz_service(request))
    request.app.state.recommendation_synthesizer = synthesizer
    return synthesizer


def get_review_version_service(request: Request) -> ReviewVersionService:
    """Resolve review version service from application state."""
    service = getattr(request.app.state, "review_version_service", None)
    if service is None:
        orchestrator = get_review_orchestrator(request)
        service = ReviewVersionService(orchestrator)
        request.app.state.review_version_service = service
    return service


ReviewVersionServiceDep = Annotated[ReviewVersionService, Depends(get_review_version_service)]


def get_llm_enhancer(request: Request) -> LLMReviewEnhancer | None:
    """
    Resolve the LLM review enhancer, rebuilding the Azure chain if needed.

    Normally the enhancer is created during lifespan startup. When app state is
    missing it (a request served by a process that never ran lifespan - e.g. a
    cold serverless invocation), rebuild it from settings rather than handing the
    orchestrator a None enhancer, which would make every review silently return
    zero findings.

    Returns None only when the Azure clients cannot be constructed at all; the
    orchestrator then reports REVIEW_ENGINE_UNAVAILABLE instead of a clean review.
    """
    enhancer = getattr(request.app.state, "llm_enhancer", None)
    if enhancer is not None:
        return cast(LLMReviewEnhancer, enhancer)

    rag_service = getattr(request.app.state, "rag_service", None)
    if rag_service is None:
        settings = _resolve_settings(request.app)
        try:
            openai_client = getattr(request.app.state, "openai_client", None) or OpenAIClient(
                settings.azure_openai
            )
            search_service = getattr(request.app.state, "search_service", None) or SearchService(
                settings.azure_search, openai_client, settings
            )
        except Exception:
            logger.exception("llm_enhancer_bootstrap_failed")
            return None

        rag_service = RAGService(settings, openai_client, search_service)
        request.app.state.openai_client = openai_client
        request.app.state.search_service = search_service
        request.app.state.rag_service = rag_service
        logger.warning("llm_enhancer_rebuilt_outside_lifespan")

    enhancer = LLMReviewEnhancer(rag_service)
    request.app.state.llm_enhancer = enhancer
    return enhancer


def get_review_orchestrator(request: Request) -> ReviewOrchestrator:
    """Resolve review orchestrator from application state."""
    orchestrator = getattr(request.app.state, "review_orchestrator", None)
    if orchestrator is None:
        settings = _resolve_settings(request.app)
        standards_service = get_standards_service(request)
        orchestrator = _build_review_orchestrator(
            settings,
            standards_service,
            get_llm_enhancer(request),
            get_recommendation_synthesizer(request),
        )
        request.app.state.review_orchestrator = orchestrator
    return orchestrator


def get_requirement_review_service(request: Request) -> RequirementReviewService:
    """Resolve requirement review service from application state."""
    service = getattr(request.app.state, "requirement_review_service", None)
    if service is None:
        orchestrator = get_review_orchestrator(request)
        service = RequirementReviewService(orchestrator)
        request.app.state.requirement_review_service = service
    return service


RequirementReviewServiceDep = Annotated[
    RequirementReviewService, Depends(get_requirement_review_service)
]


def get_requirement_delta_review_service(request: Request) -> RequirementDeltaReviewService:
    """Resolve requirement delta review service from application state."""
    service = getattr(request.app.state, "requirement_delta_review_service", None)
    if service is None:
        service = RequirementDeltaReviewService(
            orchestrator=get_review_orchestrator(request),
            review_version_service=get_review_version_service(request),
        )
        request.app.state.requirement_delta_review_service = service
    return service


RequirementDeltaReviewServiceDep = Annotated[
    RequirementDeltaReviewService, Depends(get_requirement_delta_review_service)
]


def get_review_history_service(request: Request) -> ReviewHistoryService:
    """Resolve review history service from application state."""
    service = getattr(request.app.state, "review_history_service", None)
    if service is None:
        repository = getattr(request.app.state, "review_history_repository", None)
        if repository is None:
            blob_client = getattr(request.app.state, "blob_client", None)
            if blob_client is None:
                settings = get_settings()
                from app.core.azure_clients import BlobStorageClient as _Blob

                blob_client = _Blob(settings.azure_blob)
            repository = ReviewHistoryRepository(blob_client)
            request.app.state.review_history_repository = repository
        service = ReviewHistoryService(repository)
        request.app.state.review_history_service = service
    return service


ReviewHistoryServiceDep = Annotated[ReviewHistoryService, Depends(get_review_history_service)]


def get_standards_service(request: Request) -> StandardsService:
    """Resolve standards service from application state."""
    service = getattr(request.app.state, "standards_service", None)
    if service is None:
        settings = _resolve_settings(request.app)
        sharepoint_client = SharePointStandardsClient(settings.sharepoint)
        try:
            webhook_service: SharePointWebhookService | None = get_sharepoint_webhook_service(
                request
            )
        except Exception:
            # Cold-start / test contexts may lack the ingestion service needed to build
            # the webhook service; the fallback renewal check is best-effort, not required.
            logger.warning("sharepoint_webhook_service_unavailable_for_standards")
            webhook_service = None
        service = StandardsService(StandardsRegistry(), sharepoint_client, webhook_service)
        request.app.state.standards_service = service
    return service


StandardsServiceDep = Annotated[StandardsService, Depends(get_standards_service)]


def get_jama_token_cache(request: Request) -> JamaTokenCache:
    """Process-wide cache of Jama bearer tokens so each request need not re-authenticate."""
    cache = getattr(request.app.state, "jama_token_cache", None)
    if cache is None:
        cache = JamaTokenCache()
        request.app.state.jama_token_cache = cache
    return cast(JamaTokenCache, cache)


def get_jama_credential_repository(request: Request) -> JamaCredentialRepository | None:
    """Resolve the encrypted per-user Jama credential store, or None when not configured."""
    repository = getattr(request.app.state, "jama_credential_repository", None)
    if repository is not None:
        return cast(JamaCredentialRepository, repository)
    settings = _resolve_settings(request.app)
    if not settings.jama.is_linking_configured:
        return None
    blob_client = BlobStorageClient(
        settings.azure_blob.model_copy(
            update={"container_name": settings.jama.credential_container_name}
        )
    )
    try:
        blob_client.ensure_container()
    except Exception:
        logger.exception("jama_credential_container_init_failed")
    repository = JamaCredentialRepository(blob_client, settings.jama.credential_encryption_key)
    request.app.state.jama_credential_repository = repository
    return repository


def get_jama_account_service(request: Request) -> JamaAccountService:
    """Resolve the service that links users to their own Jama accounts."""
    return JamaAccountService(
        settings=_resolve_settings(request.app),
        repository=get_jama_credential_repository(request),
        token_cache=get_jama_token_cache(request),
    )


JamaAccountServiceDep = Annotated[JamaAccountService, Depends(get_jama_account_service)]


def get_jama_service(account_service: JamaAccountServiceDep, user: RadiaUserDep) -> JamaService:
    """Resolve a Jama service that acts as the signed-in user's linked Jama account."""
    return account_service.service_for(user)


JamaServiceDep = Annotated[JamaService, Depends(get_jama_service)]


# ---------------------------------------------------------------------------
# Azure service injectable dependencies
# ---------------------------------------------------------------------------


def get_search_service(request: Request) -> SearchService:
    """Resolve Azure AI Search service from application state."""
    return cast(SearchService, request.app.state.search_service)


SearchServiceDep = Annotated[SearchService, Depends(get_search_service)]


def get_document_catalog_repository(request: Request) -> DocumentCatalogRepository:
    """Resolve the document catalog from application state."""
    return cast(DocumentCatalogRepository, request.app.state.document_catalog_repository)


DocumentCatalogRepositoryDep = Annotated[
    DocumentCatalogRepository, Depends(get_document_catalog_repository)
]


def get_rag_service(request: Request) -> RAGService:
    """Resolve RAG service from application state."""
    return cast(RAGService, request.app.state.rag_service)


RAGServiceDep = Annotated[RAGService, Depends(get_rag_service)]


def get_mcp_client(request: Request) -> MCPClientAdapter:
    """Resolve the MCP chat tool client from application state.

    Always returns an adapter instance, even when MCP is disabled - callers
    check ``.enabled`` rather than handling a missing dependency.
    """
    return cast(MCPClientAdapter, request.app.state.mcp_client)


MCPClientDep = Annotated[MCPClientAdapter, Depends(get_mcp_client)]


def get_violet_account_service(request: Request, mcp_client: MCPClientDep) -> VioletAccountService:
    settings = _resolve_settings(request.app)
    mcp = settings.mcp
    repository = getattr(request.app.state, "violet_credential_repository", None)
    if (
        repository is None
        and mcp.violet_personal_keys_enabled
        and mcp.violet_credential_encryption_key
    ):
        blob_client = BlobStorageClient(
            settings.azure_blob.model_copy(
                update={"container_name": mcp.violet_credential_container_name}
            )
        )
        blob_client.ensure_container()
        repository = VioletCredentialRepository(blob_client, mcp.violet_credential_encryption_key)
        request.app.state.violet_credential_repository = repository
    return VioletAccountService(repository, mcp_client, mcp.violet_personal_keys_enabled)


VioletAccountServiceDep = Annotated[VioletAccountService, Depends(get_violet_account_service)]


def get_ingestion_service(request: Request) -> IngestionService:
    """Resolve ingestion service from application state."""
    return cast(IngestionService, request.app.state.ingestion_service)


IngestionServiceDep = Annotated[IngestionService, Depends(get_ingestion_service)]


def get_sharepoint_webhook_service(request: Request) -> SharePointWebhookService:
    """Resolve the SharePoint webhook subscription service from application state."""
    service = getattr(request.app.state, "sharepoint_webhook_service", None)
    if service is None:
        settings = _resolve_settings(request.app)
        sharepoint_client = getattr(request.app.state, "sharepoint_client", None) or (
            SharePointStandardsClient(settings.sharepoint)
        )
        blob_client = getattr(request.app.state, "blob_client", None) or BlobStorageClient(
            settings.azure_blob
        )
        service = SharePointWebhookService(
            settings=settings.sharepoint,
            sharepoint_client=sharepoint_client,
            blob_client=blob_client,
            job_store=get_ingestion_job_store(request),
        )
        request.app.state.sharepoint_webhook_service = service
    return service


SharePointWebhookServiceDep = Annotated[
    SharePointWebhookService, Depends(get_sharepoint_webhook_service)
]


def get_ingestion_status_store(request: Request) -> IngestionStatusStore:
    """Resolve the ingestion status store from application state."""
    store = getattr(request.app.state, "ingestion_status_store", None)
    if store is None:
        settings = _resolve_settings(request.app)
        blob_client = getattr(request.app.state, "blob_client", None) or BlobStorageClient(
            settings.azure_blob
        )
        store = IngestionStatusStore(blob_client)
        request.app.state.ingestion_status_store = store
    return store


IngestionStatusStoreDep = Annotated[IngestionStatusStore, Depends(get_ingestion_status_store)]


def get_ingestion_job_store(request: Request) -> IngestionJobStore:
    """Resolve the durable queue and per-job status repository."""
    store = getattr(request.app.state, "ingestion_job_store", None)
    if store is None:
        store = IngestionJobStore(_resolve_settings(request.app))
        request.app.state.ingestion_job_store = store
    return store


IngestionJobStoreDep = Annotated[IngestionJobStore, Depends(get_ingestion_job_store)]
