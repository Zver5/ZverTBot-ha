from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN


_SENSITIVE_KEY_PARTS = (
    "password",
    "passwd",
    "token",
    "secret",
    "private",
    "credential",
    "authorization",
    "auth",
    "psk",
    "uuid",
    "key",
)

_SENSITIVE_KEYS = {
    "host",
    "ip",
    "last_ip",
    "endpoint",
    "server_ip",
    "public_key",
    "key_path",
    "status_url",
    "username",
    "name",
    "email",
    "display_ip",
    "geoip",
    "geo",
    "city",
    "isp",
    "fingerprint",
    "connection_host",
}


def _is_sensitive_key(key: Any) -> bool:
    normalized = re.sub(r"[^a-z0-9]+", "_", str(key).lower()).strip("_")
    return (
        normalized in _SENSITIVE_KEYS
        or normalized.endswith("_name")
        or any(part in normalized for part in _SENSITIVE_KEY_PARTS)
    )


def _redact(value: Any) -> Any:
    """Recursively redact personal data and credential-like fields."""
    if isinstance(value, Mapping):
        return {
            key: (
                "**REDACTED**"
                if _is_sensitive_key(key)
                else _redact(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    if isinstance(value, tuple):
        return [_redact(item) for item in value]
    return value


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return connection diagnostics without exporting VPS payload data."""
    coordinator: DataUpdateCoordinator | None = hass.data.get(DOMAIN, {}).get(
        entry.entry_id
    )

    result: dict[str, Any] = {
        "entry": {
            "entry_id": entry.entry_id,
            "title": "ZverTBot VPS",
            "data": _redact(dict(entry.data)),
            "options": _redact(dict(entry.options)),
        }
    }

    if coordinator is None:
        result["coordinator"] = None
        return result

    result["coordinator"] = {
        "mode": getattr(coordinator, "mode", None),
        "update_interval": (
            coordinator.update_interval.total_seconds()
            if coordinator.update_interval
            else None
        ),
        "last_update_success": coordinator.last_update_success,
        "connection": {
            "state": getattr(coordinator, "connection_state", None),
            "last_success": getattr(coordinator, "last_success", None),
            "last_error_code": getattr(coordinator, "last_error_code", None),
            "last_error_stage": getattr(coordinator, "last_error_stage", None),
            "last_failure": getattr(coordinator, "last_failure", None),
            "last_attempt": getattr(coordinator, "last_attempt", None),
            "connection_host": "[REDACTED]",
            "consecutive_failures": getattr(
                coordinator, "consecutive_failures", 0
            ),
            "next_retry": getattr(coordinator, "next_retry", None),
        },
        # The VPS payload contains client identities, network metadata and
        # service-specific fields whose schema can evolve. Do not export it.
        "data": None,
    }

    return result
