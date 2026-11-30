"""Shared encryption-key validation for user integration credentials."""

from cryptography.fernet import Fernet, MultiFernet

from app.core.exceptions import ConfigurationError


def build_credential_cipher(encryption_keys: str, setting_name: str) -> MultiFernet:
    keys = [key.strip() for key in encryption_keys.split(",") if key.strip()]
    if not keys:
        raise ConfigurationError(f"{setting_name} is not configured.")
    try:
        return MultiFernet([Fernet(key.encode()) for key in keys])
    except (ValueError, TypeError) as exc:
        raise ConfigurationError(
            f"{setting_name} must be one or more comma-separated Fernet keys."
        ) from exc
