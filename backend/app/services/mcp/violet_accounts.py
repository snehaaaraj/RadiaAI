"""Encrypted personal Violet credentials for authenticated Radia users."""

from __future__ import annotations

import hashlib
import json
from contextlib import suppress
from datetime import UTC, datetime
from typing import Protocol

from azure.core.exceptions import ResourceNotFoundError
from cryptography.fernet import InvalidToken
from pydantic import BaseModel, SecretStr, field_validator

from app.core.credential_encryption import build_credential_cipher
from app.core.exceptions import ConfigurationError, ValidationError
from app.core.logging import get_logger
from app.core.security import AuthenticatedUser
from app.services.mcp.client import MCPClientAdapter
from app.services.mcp.errors import MCPError

logger = get_logger(__name__)


class VioletAccountRequest(BaseModel):
    api_key: SecretStr

    @field_validator("api_key")
    @classmethod
    def validate_key(cls, value: SecretStr) -> SecretStr:
        key = value.get_secret_value().strip()
        if (
            not key
            or len(key) > 4096
            or not key.isascii()
            or any(ord(c) < 32 or ord(c) == 127 for c in key)
        ):
            raise ValueError("Enter a valid Violet API key.")
        return SecretStr(key)


class VioletAccountStatus(BaseModel):
    linking_enabled: bool
    linked: bool = False
    relink_required: bool = False
    linked_at: str | None = None


class _BlobStore(Protocol):
    def upload_blob(
        self, blob_name: str, data: bytes, content_type: str = "application/octet-stream"
    ) -> str: ...

    def download_blob(self, blob_name: str) -> bytes: ...

    def delete_blob(self, blob_name: str) -> None: ...


class VioletCredentialRepository:
    def __init__(self, blob_store: _BlobStore, encryption_keys: str) -> None:
        self._blob = blob_store
        self._cipher = build_credential_cipher(
            encryption_keys, "MCP_VIOLET_CREDENTIAL_ENCRYPTION_KEY"
        )

    @staticmethod
    def _blob_name(subject: str) -> str:
        return f"violet-links/{hashlib.sha256(subject.encode()).hexdigest()}.bin"

    def read(self, subject: str) -> tuple[bool, str | None, str | None]:
        try:
            ciphertext = self._blob.download_blob(self._blob_name(subject))
        except (ResourceNotFoundError, KeyError):
            return False, None, None
        try:
            payload = json.loads(self._cipher.decrypt(ciphertext))
            if (
                not isinstance(payload, dict)
                or payload.get("sub") != subject
                or not isinstance(payload.get("api_key"), str)
                or not payload["api_key"]
                or not isinstance(payload.get("linked_at"), str)
            ):
                raise ValueError("Invalid encrypted Violet record")
        except (InvalidToken, ValueError, UnicodeDecodeError):
            logger.error("violet_link_decrypt_or_validation_failed")
            return True, None, None
        return True, payload["api_key"], payload["linked_at"]

    def save(self, subject: str, api_key: str) -> None:
        payload = json.dumps(
            {"sub": subject, "api_key": api_key, "linked_at": datetime.now(UTC).isoformat()}
        ).encode()
        self._blob.upload_blob(self._blob_name(subject), self._cipher.encrypt(payload))

    def delete(self, subject: str) -> None:
        with suppress(ResourceNotFoundError, KeyError):
            self._blob.delete_blob(self._blob_name(subject))


class VioletAccountService:
    def __init__(
        self,
        repository: VioletCredentialRepository | None,
        mcp_client: MCPClientAdapter,
        enabled: bool,
    ) -> None:
        self._repository = repository
        self._mcp_client = mcp_client
        self._enabled = enabled

    @property
    def personal_keys_enabled(self) -> bool:
        return self._enabled

    def _require_repository(self, user: AuthenticatedUser) -> VioletCredentialRepository:
        if user.is_app:
            raise ValidationError("A signed-in user is required to manage a Violet account.")
        if not self._enabled or self._repository is None or not self._mcp_client.enabled:
            raise ConfigurationError("Personal Violet account linking is not configured.")
        return self._repository

    def status(self, user: AuthenticatedUser) -> VioletAccountStatus:
        if user.is_app:
            raise ValidationError("A signed-in user is required to manage a Violet account.")
        if not self._enabled or self._repository is None or not self._mcp_client.enabled:
            return VioletAccountStatus(linking_enabled=False)
        exists, key, linked_at = self._repository.read(user.subject_key)
        return VioletAccountStatus(
            linking_enabled=True,
            linked=key is not None,
            relink_required=exists and key is None,
            linked_at=linked_at,
        )

    async def verify(self, user: AuthenticatedUser, api_key: str) -> None:
        self._require_repository(user)
        try:
            await self._mcp_client.call_tool("violet_list_programs", {}, violet_api_key=api_key)
        except MCPError as exc:
            logger.info("violet_account_verification_failed", error_type=type(exc).__name__)
            raise ValidationError(
                "Could not verify the Violet key. Check your key and contact your administrator "
                "if the problem persists."
            ) from exc

    def credentials_for(self, user: AuthenticatedUser) -> str | None:
        if not self._enabled:
            return None
        repository = self._require_repository(user)
        return repository.read(user.subject_key)[1]

    def save(self, user: AuthenticatedUser, api_key: str) -> VioletAccountStatus:
        self._require_repository(user).save(user.subject_key, api_key)
        logger.info("violet_account_linked")
        return self.status(user)

    def unlink(self, user: AuthenticatedUser) -> VioletAccountStatus:
        self._require_repository(user).delete(user.subject_key)
        logger.info("violet_account_unlinked")
        return self.status(user)
