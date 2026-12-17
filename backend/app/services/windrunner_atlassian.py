"""Per-user Atlassian OAuth and narrowly scoped WindRunner Jira reads."""

from __future__ import annotations

import hashlib
import json
import re
import secrets
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol
from urllib.parse import urlencode

import httpx
from azure.core.exceptions import HttpResponseError, ResourceModifiedError, ResourceNotFoundError
from cryptography.fernet import InvalidToken

from app.core.config import AtlassianSettings
from app.core.credential_encryption import build_credential_cipher
from app.core.exceptions import RadiaBaseException
from app.core.logging import get_logger
from app.core.security import AuthenticatedUser

logger = get_logger(__name__)

_AUTH_URL = "https://auth.atlassian.com/authorize"
_TOKEN_URL = "https://auth.atlassian.com/oauth/token"  # noqa: S105
_RESOURCES_URL = "https://api.atlassian.com/oauth/token/accessible-resources"
_JIRA_API = "https://api.atlassian.com/ex/jira"
_SCOPES = "read:jira-work offline_access"
_STATE_TTL = timedelta(minutes=10)
_ISSUE_KEY = re.compile(r"^[A-Z][A-Z0-9_]{0,49}-[1-9][0-9]{0,9}$")
_CLOUD_ID = re.compile(r"^[A-Fa-f0-9-]{36}$")
_MAX_ISSUES = 100


class AtlassianNotConfiguredError(RadiaBaseException):
    http_status = 503
    error_code = "ATLASSIAN_NOT_CONFIGURED"


class AtlassianNotLinkedError(RadiaBaseException):
    http_status = 403
    error_code = "ATLASSIAN_ACCOUNT_NOT_LINKED"


class AtlassianReauthenticationRequiredError(RadiaBaseException):
    http_status = 403
    error_code = "ATLASSIAN_REAUTHENTICATION_REQUIRED"


class AtlassianSiteSelectionRequiredError(RadiaBaseException):
    http_status = 409
    error_code = "ATLASSIAN_SITE_SELECTION_REQUIRED"


class AtlassianRequestError(RadiaBaseException):
    http_status = 502
    error_code = "ATLASSIAN_REQUEST_FAILED"


class AtlassianPermissionError(RadiaBaseException):
    http_status = 403
    error_code = "ATLASSIAN_PERMISSION_DENIED"


class AtlassianRateLimitError(RadiaBaseException):
    http_status = 429
    error_code = "ATLASSIAN_RATE_LIMITED"


class AtlassianStateError(RadiaBaseException):
    http_status = 400
    error_code = "ATLASSIAN_INVALID_STATE"


class AtlassianConflictError(RadiaBaseException):
    http_status = 409
    error_code = "ATLASSIAN_RETRY"


class _BlobStore(Protocol):
    def upload_blob(
        self, blob_name: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str: ...

    def download_blob(self, blob_name: str) -> bytes: ...

    def download_blob_with_etag(self, blob_name: str) -> tuple[bytes, str]: ...

    def upload_blob_if_match(
        self,
        blob_name: str,
        data: bytes,
        etag: str,
        content_type: str = "application/octet-stream",
    ) -> str: ...

    def delete_blob(self, blob_name: str) -> None: ...


class AtlassianCredentialRepository:
    """Encrypts all per-user OAuth tokens and account metadata in a private blob."""

    def __init__(self, blob_store: _BlobStore, encryption_keys: str) -> None:
        self._blob = blob_store
        self._cipher = build_credential_cipher(
            encryption_keys, "ATLASSIAN_CREDENTIAL_ENCRYPTION_KEY"
        )

    @staticmethod
    def _user_blob(subject: str) -> str:
        return f"atlassian-links/{hashlib.sha256(subject.encode()).hexdigest()}.bin"

    @staticmethod
    def _state_blob(state: str) -> str:
        return f"atlassian-oauth-state/{hashlib.sha256(state.encode()).hexdigest()}.bin"

    def _encrypt(self, record: dict[str, Any]) -> bytes:
        return self._cipher.encrypt(json.dumps(record, separators=(",", ":")).encode())

    def _decrypt(self, encrypted: bytes) -> dict[str, Any] | None:
        try:
            value = json.loads(self._cipher.decrypt(encrypted))
        except (InvalidToken, ValueError, UnicodeDecodeError):
            return None
        return value if isinstance(value, dict) else None

    def read(self, subject: str) -> tuple[bool, dict[str, Any] | None]:
        exists, record, _ = self.read_with_etag(subject)
        return exists, record

    def read_with_etag(self, subject: str) -> tuple[bool, dict[str, Any] | None, str | None]:
        try:
            encrypted, etag = self._blob.download_blob_with_etag(self._user_blob(subject))
        except (ResourceNotFoundError, KeyError):
            return False, None, None
        record = self._decrypt(encrypted)
        if (
            not record
            or record.get("sub") != subject
            or not isinstance(record.get("access_token"), str)
        ):
            logger.error("atlassian_link_decrypt_or_validation_failed")
            return True, None, etag
        return True, record, etag

    def save(self, subject: str, record: dict[str, Any]) -> None:
        value = {**record, "sub": subject}
        self._blob.upload_blob(self._user_blob(subject), self._encrypt(value))

    def save_if_match(self, subject: str, record: dict[str, Any], etag: str) -> None:
        try:
            self._blob.upload_blob_if_match(
                self._user_blob(subject), self._encrypt({**record, "sub": subject}), etag
            )
        except HttpResponseError as exc:
            if not isinstance(
                exc, ResourceModifiedError | ResourceNotFoundError
            ) and exc.status_code not in (404, 409, 412):
                raise
            raise AtlassianConflictError(
                "Your Jira account changed during this request. Retry the operation."
            ) from exc

    def delete(self, subject: str) -> None:
        with suppress(ResourceNotFoundError, KeyError):
            self._blob.delete_blob(self._user_blob(subject))

    def save_state(self, state: str, subject: str, expires_at: datetime) -> None:
        self._blob.upload_blob(
            self._state_blob(state),
            self._encrypt({"sub": subject, "expires_at": expires_at.isoformat()}),
        )

    def consume_state(self, state: str, subject: str) -> bool:
        blob = self._state_blob(state)
        try:
            encrypted, etag = self._blob.download_blob_with_etag(blob)
        except (ResourceNotFoundError, KeyError):
            return False
        record = self._decrypt(encrypted)
        if not record or record.get("sub") != subject:
            return False
        try:
            expires_at = datetime.fromisoformat(record["expires_at"])
        except (KeyError, TypeError, ValueError):
            return False
        if expires_at.tzinfo is None or expires_at <= datetime.now(UTC):
            self._mark_state_consumed(blob, etag)
            return False
        try:
            self._blob.upload_blob_if_match(blob, self._encrypt({"consumed": True}), etag)
        except (ResourceModifiedError, HttpResponseError):
            return False
        try:
            self._blob.delete_blob(blob)
        except Exception as exc:
            logger.warning("atlassian_oauth_state_cleanup_failed", error_type=type(exc).__name__)
        return True

    def _mark_state_consumed(self, blob: str, etag: str) -> None:
        try:
            self._blob.upload_blob_if_match(blob, self._encrypt({"consumed": True}), etag)
        except (ResourceModifiedError, HttpResponseError):
            return
        try:
            self._blob.delete_blob(blob)
        except Exception as exc:
            logger.warning("atlassian_oauth_state_cleanup_failed", error_type=type(exc).__name__)


class AtlassianAccountService:
    def __init__(
        self,
        settings: AtlassianSettings,
        repository: AtlassianCredentialRepository | None,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._repository = repository
        self._client = client

    @property
    def linking_enabled(self) -> bool:
        return self._settings.is_linking_configured and self._repository is not None

    def _require_repository(self) -> AtlassianCredentialRepository:
        if not self.linking_enabled or self._repository is None:
            raise AtlassianNotConfiguredError(
                "Per-user Jira linking is not configured on this server."
            )
        return self._repository

    @staticmethod
    def _site_summary(site: dict[str, Any]) -> dict[str, str]:
        return {key: str(site[key]) for key in ("id", "name", "url")}

    def status(self, user: AuthenticatedUser) -> dict[str, Any]:
        if user.is_app:
            raise AtlassianNotConfiguredError("A signed-in user is required to link Jira.")
        if not self.linking_enabled:
            return {
                "linking_enabled": False,
                "linked": False,
                "relink_required": False,
                "linked_at": None,
                "sites": [],
                "selected_site_id": None,
            }
        exists, record = self._require_repository().read(user.subject_key)
        sites = record.get("sites", []) if record else []
        return {
            "linking_enabled": True,
            "linked": bool(record),
            "relink_required": exists
            and (record is None or bool(record.get("refresh_in_progress"))),
            "linked_at": record.get("linked_at") if record else None,
            "sites": [self._site_summary(site) for site in sites],
            "selected_site_id": record.get("cloud_id") if record else None,
        }

    def begin(self, user: AuthenticatedUser) -> str:
        if user.is_app:
            raise AtlassianNotConfiguredError("A signed-in user is required to link Jira.")
        repository = self._require_repository()
        state = secrets.token_urlsafe(32)
        repository.save_state(state, user.subject_key, datetime.now(UTC) + _STATE_TTL)
        query = urlencode(
            {
                "audience": "api.atlassian.com",
                "client_id": self._settings.client_id,
                "scope": _SCOPES,
                "redirect_uri": self._settings.redirect_uri,
                "state": state,
                "response_type": "code",
                "prompt": "consent",
            }
        )
        return f"{_AUTH_URL}?{query}"

    def consume_callback_state(self, user: AuthenticatedUser, state: str) -> None:
        if user.is_app:
            raise AtlassianStateError("A signed-in user is required to link Jira.")
        if not self._require_repository().consume_state(state, user.subject_key):
            raise AtlassianStateError(
                "The Atlassian authorization expired or belongs to a different Radia account. "
                "Start again from Settings."
            )

    async def finish(self, subject: str, code: str) -> None:
        if not self.linking_enabled:
            raise AtlassianNotConfiguredError("Per-user Jira linking is not configured.")
        token = await self._post_token(
            {
                "grant_type": "authorization_code",
                "client_id": self._settings.client_id,
                "client_secret": self._settings.client_secret,
                "code": code,
                "redirect_uri": self._settings.redirect_uri,
            }
        )
        if not isinstance(token.get("refresh_token"), str) or not token["refresh_token"]:
            raise AtlassianRequestError(
                "Atlassian did not provide a refresh token. Recheck offline_access and try again."
            )
        resources = await self._accessible_resources(token["access_token"])
        jira_sites = [
            self._site_summary(site)
            for site in resources
            if isinstance(site, dict)
            and all(site.get(key) for key in ("id", "name", "url"))
            and isinstance(site.get("scopes"), list)
            and "read:jira-work" in site["scopes"]
        ]
        if not jira_sites:
            raise AtlassianRequestError(
                "No Jira site is available to this grant. Authorize a Jira Cloud site and try again."
            )
        expires_in = self._positive_int(token.get("expires_in"))
        record = {
            "access_token": token["access_token"],
            "refresh_token": token.get("refresh_token"),
            "expires_at": (datetime.now(UTC) + timedelta(seconds=expires_in)).isoformat(),
            "linked_at": datetime.now(UTC).isoformat(),
            "sites": jira_sites,
            "cloud_id": jira_sites[0]["id"] if len(jira_sites) == 1 else None,
        }
        self._require_repository().save(subject, record)

    async def choose_site(self, user: AuthenticatedUser, cloud_id: str) -> dict[str, Any]:
        repository = self._require_repository()
        exists, record, etag = repository.read_with_etag(user.subject_key)
        if not exists or record is None:
            raise AtlassianNotLinkedError("Link your Jira account before choosing a site.")
        if not any(site["id"] == cloud_id for site in record.get("sites", [])):
            from app.core.exceptions import ValidationError

            raise ValidationError("Choose a Jira site listed in your linked Atlassian account.")
        if record.get("refresh_in_progress"):
            raise AtlassianConflictError("A Jira token refresh is in progress. Try again.")
        record["cloud_id"] = cloud_id
        assert etag is not None
        repository.save_if_match(user.subject_key, record, etag)
        return self.status(user)

    def unlink(self, user: AuthenticatedUser) -> dict[str, Any]:
        self._require_repository().delete(user.subject_key)
        return self.status(user)

    async def refresh_issues(
        self,
        user: AuthenticatedUser,
        issue_keys: list[str],
        next_page_token: str | None,
    ) -> dict[str, Any]:
        issue_keys = validate_issue_keys(issue_keys)
        repository = self._require_repository()
        _, record, etag = repository.read_with_etag(user.subject_key)
        if record is None:
            raise AtlassianNotLinkedError(
                "Link your Jira account in Settings to refresh Jira issues."
            )
        cloud_id = record.get("cloud_id")
        if not cloud_id:
            raise AtlassianSiteSelectionRequiredError(
                "Select a Jira site in Settings before refreshing WindRunner issues."
            )
        if not isinstance(cloud_id, str) or not _CLOUD_ID.fullmatch(cloud_id):
            raise AtlassianReauthenticationRequiredError(
                "The saved Jira site is invalid. Reconnect your Atlassian account in Settings."
            )
        assert etag is not None
        access_token, record = await self._valid_access_token(user.subject_key, record, etag)
        keys = ", ".join(issue_keys)
        jql = f"key in ({keys}) OR parent in ({keys})"
        payload: dict[str, Any] = {
            "jql": jql,
            "fields": ["status", "summary", "parent", "fixVersions"],
            "maxResults": _MAX_ISSUES,
        }
        if next_page_token:
            payload["nextPageToken"] = next_page_token
        try:
            response = await self._request(
                "POST",
                f"{_JIRA_API}/{cloud_id}/rest/api/3/search/jql",
                headers={"Authorization": f"Bearer {access_token}"},
                json_body=payload,
            )
            if response.status_code == 401:
                # The grant may have been revoked or rotated elsewhere.
                raise AtlassianReauthenticationRequiredError(
                    "Jira rejected this account link. Reconnect your Atlassian account in Settings."
                )
            if response.status_code == 403:
                raise AtlassianPermissionError(
                    "Jira denied access to one or more requested issues. Check your Jira permissions."
                )
            if response.status_code == 429:
                raise AtlassianRateLimitError(
                    "Jira is rate limiting issue refreshes. Wait briefly and try again."
                )
            response.raise_for_status()
            result = response.json()
        except (
            AtlassianReauthenticationRequiredError,
            AtlassianPermissionError,
            AtlassianRateLimitError,
        ):
            raise
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("windrunner_jira_refresh_failed", error_type=type(exc).__name__)
            raise AtlassianRequestError(
                "Jira could not refresh these issues. Check your account access and try again."
            ) from exc
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("issues"), list)
            or len(result["issues"]) > _MAX_ISSUES
        ):
            raise AtlassianRequestError("Jira returned an invalid issue-search response.")
        page_token = result.get("nextPageToken")
        if page_token is not None and (not isinstance(page_token, str) or len(page_token) > 4096):
            raise AtlassianRequestError("Jira returned an invalid pagination token.")
        is_last = result.get("isLast")
        if is_last is not None and not isinstance(is_last, bool):
            raise AtlassianRequestError("Jira returned invalid pagination metadata.")
        max_results = result.get("maxResults", payload["maxResults"])
        if (
            isinstance(max_results, bool)
            or not isinstance(max_results, int)
            or max_results < 0
            or max_results > _MAX_ISSUES
        ):
            raise AtlassianRequestError("Jira returned invalid pagination metadata.")
        return {
            "issues": result["issues"],
            "next_page_token": page_token,
            "is_last": is_last if is_last is not None else page_token is None,
            "max_results": max_results,
        }

    async def _valid_access_token(
        self, subject: str, record: dict[str, Any], etag: str
    ) -> tuple[str, dict[str, Any]]:
        try:
            expiry = datetime.fromisoformat(record["expires_at"])
        except (KeyError, TypeError, ValueError):
            expiry = datetime.min.replace(tzinfo=UTC)
        if expiry.tzinfo is not None and expiry > datetime.now(UTC) + timedelta(seconds=60):
            return str(record["access_token"]), record
        refresh_token = record.get("refresh_token")
        if not isinstance(refresh_token, str) or not refresh_token:
            raise AtlassianReauthenticationRequiredError(
                "Your Atlassian session expired. Reconnect your account in Settings."
            )
        repository = self._require_repository()
        lock = record.get("refresh_in_progress")
        if lock:
            raise AtlassianConflictError(
                "A Jira token refresh is already in progress or was interrupted. "
                "Retry shortly; if it persists, reconnect your account."
            )
        lock_id = secrets.token_urlsafe(24)
        repository.save_if_match(subject, {**record, "refresh_in_progress": lock_id}, etag)
        _, locked_record, locked_etag = repository.read_with_etag(subject)
        if (
            locked_record is None
            or locked_etag is None
            or locked_record.get("refresh_in_progress") != lock_id
        ):
            raise AtlassianConflictError("Your Jira account changed during token refresh. Retry.")
        response = await self._post_token(
            {
                "grant_type": "refresh_token",
                "client_id": self._settings.client_id,
                "client_secret": self._settings.client_secret,
                "refresh_token": refresh_token,
            },
            refresh=True,
        )
        new_refresh_token = response.get("refresh_token")
        if not isinstance(new_refresh_token, str) or not new_refresh_token:
            raise AtlassianReauthenticationRequiredError(
                "Atlassian could not rotate your session. Reconnect your account in Settings."
            )
        record = {
            **locked_record,
            "access_token": response["access_token"],
            "refresh_token": new_refresh_token,
            "expires_at": (
                datetime.now(UTC)
                + timedelta(seconds=self._positive_int(response.get("expires_in")))
            ).isoformat(),
        }
        record.pop("refresh_in_progress", None)
        repository.save_if_match(subject, record, locked_etag)
        return record["access_token"], record

    async def _post_token(
        self, payload: dict[str, str], *, refresh: bool = False
    ) -> dict[str, Any]:
        try:
            response = await self._request("POST", _TOKEN_URL, json_body=payload)
            if refresh and response.status_code in {400, 401, 403}:
                raise AtlassianReauthenticationRequiredError(
                    "Your Atlassian session expired or was revoked. Reconnect your account in Settings."
                )
            response.raise_for_status()
            value = response.json()
        except AtlassianReauthenticationRequiredError:
            raise
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("atlassian_oauth_token_exchange_failed", error_type=type(exc).__name__)
            raise AtlassianRequestError(
                "Atlassian authorization failed. Try connecting your account again."
            ) from exc
        if (
            not isinstance(value, dict)
            or not isinstance(value.get("access_token"), str)
            or not value["access_token"]
        ):
            raise AtlassianRequestError("Atlassian returned an invalid token response.")
        if "expires_in" not in value:
            raise AtlassianRequestError("Atlassian returned an incomplete token response.")
        return value

    async def _accessible_resources(self, access_token: str) -> list[dict[str, Any]]:
        try:
            response = await self._request(
                "GET",
                _RESOURCES_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            response.raise_for_status()
            result = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("atlassian_resource_lookup_failed", error_type=type(exc).__name__)
            raise AtlassianRequestError(
                "Atlassian did not return an accessible Jira site. Try connecting again."
            ) from exc
        if not isinstance(result, list):
            raise AtlassianRequestError("Atlassian returned an invalid site list.")
        return result

    @staticmethod
    def _positive_int(value: object) -> int:
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0 or value > 86400:
            raise AtlassianRequestError("Atlassian returned an invalid token expiration.")
        return value

    async def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        timeout = self._settings.timeout_seconds
        if self._client is not None:
            return await self._client.request(
                method, url, timeout=timeout, headers=headers, json=json_body
            )
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
            return await client.request(method, url, headers=headers, json=json_body)


def validate_issue_keys(issue_keys: list[str]) -> list[str]:
    """Normalize/deduplicate keys, rejecting anything not safe to interpolate into JQL."""
    if not issue_keys or len(issue_keys) > _MAX_ISSUES:
        from app.core.exceptions import ValidationError

        raise ValidationError(f"Provide between 1 and {_MAX_ISSUES} Jira issue keys.")
    normalized = [key.strip().upper() for key in issue_keys]
    if any(not _ISSUE_KEY.fullmatch(key) for key in normalized):
        from app.core.exceptions import ValidationError

        raise ValidationError("Issue keys must be valid Jira project keys such as ABC-123.")
    return list(dict.fromkeys(normalized))
