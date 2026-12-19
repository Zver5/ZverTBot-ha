from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DEFAULT_HTTP_TIMEOUT,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_SSH_BACKOFF,
    DEFAULT_SSH_KEY_PATH,
    DEFAULT_SSH_PORT,
    DEFAULT_SSH_USERNAME,
    DEFAULT_STATUS_URL,
    DOMAIN,
    MODE_SSH,
)
from .normalize import normalize_status
from .ssh import SSHStatusClient, SSHStatusError, SSHStatusResponseError

_LOGGER = logging.getLogger(__name__)


class ZverTBotCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        self.settings = {**entry.data, **entry.options}
        self.mode = self.settings.get("mode", "tunnel")
        self.status_url = self.settings.get("status_url", DEFAULT_STATUS_URL)
        self.poll_interval = max(
            30,
            int(self.settings.get("poll_interval", DEFAULT_POLL_INTERVAL)),
        )
        self.http_timeout = max(
            3,
            int(self.settings.get("http_timeout", DEFAULT_HTTP_TIMEOUT)),
        )
        self.session = async_get_clientsession(hass)
        self._ssh_blocked_until = 0.0
        self._ssh_retry_at: datetime | None = None
        self._ssh_client: SSHStatusClient | None = None
        self._connection_state = "unknown"
        self._last_success: str | None = None
        self._last_error: str | None = None
        self._last_error_code: str | None = None
        self._consecutive_failures = 0
        self._last_refresh: datetime | None = None
        if self.mode == MODE_SSH:
            self._ssh_client = SSHStatusClient(
                str(self.settings["host"]),
                str(self.settings.get("username", DEFAULT_SSH_USERNAME)),
                str(self.settings.get("key_path", DEFAULT_SSH_KEY_PATH)),
                int(self.settings.get("port", DEFAULT_SSH_PORT)),
            )
        super().__init__(
            hass,
            logger=_LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=self.poll_interval),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        if self.mode == MODE_SSH:
            return await self._async_update_ssh()
        return await self._async_update_tunnel()

    async def _async_update_tunnel(self) -> dict[str, Any]:
        try:
            async with self.session.get(
                self.status_url, timeout=self.http_timeout
            ) as response:
                response.raise_for_status()
                data = await response.json(content_type=None)
        except (ClientError, TimeoutError, ValueError) as err:
            self._mark_connection_failure(str(err))
            _LOGGER.warning(
                "VPS tunnel status request failed entry=%s code=%s error_type=%s: %s",
                getattr(self.entry, "entry_id", "unknown"),
                self._last_error_code,
                type(err).__name__,
                err,
            )
            raise UpdateFailed(f"Unable to read VPS status: {err}") from err
        try:
            result = self._validate(data)
        except UpdateFailed as err:
            self._mark_connection_failure(str(err))
            raise
        self._mark_connection_success()
        self._mark_refresh()
        return result

    async def _async_update_ssh(self) -> dict[str, Any]:
        now = asyncio.get_running_loop().time()
        if now < self._ssh_blocked_until:
            remaining = int(self._ssh_blocked_until - now)
            self._connection_state = "paused"
            raise UpdateFailed(f"SSH reconnect paused for {remaining}s after failure")
        if self._ssh_client is None:
            self._mark_connection_failure("SSH client is not configured")
            raise UpdateFailed("SSH client is not configured")
        try:
            data = await asyncio.to_thread(self._ssh_client.read)
        except SSHStatusResponseError as err:
            self._ssh_blocked_until = now + DEFAULT_SSH_BACKOFF
            self._ssh_retry_at = datetime.now(timezone.utc) + timedelta(
                seconds=DEFAULT_SSH_BACKOFF
            )
            self._mark_connection_failure(str(err))
            _LOGGER.warning(
                "VPS SSH returned an invalid status response; code=%s error_type=%s: %s",
                self._last_error_code,
                type(err).__name__,
                err,
            )
            raise UpdateFailed(
                f"VPS returned an invalid status response over SSH: {err}"
            ) from err
        except SSHStatusError as err:
            self._ssh_client.close()
            self._ssh_blocked_until = now + DEFAULT_SSH_BACKOFF
            self._ssh_retry_at = datetime.now(timezone.utc) + timedelta(
                seconds=DEFAULT_SSH_BACKOFF
            )
            self._mark_connection_failure(str(err))
            _LOGGER.warning(
                "VPS SSH connection failed; code=%s error_type=%s; backoff enabled: %s",
                self._last_error_code,
                type(err).__name__,
                err,
            )
            raise UpdateFailed(
                f"Unable to read VPS status over SSH: {err}"
            ) from err
        self._ssh_blocked_until = 0.0
        self._ssh_retry_at = None
        try:
            result = self._validate(data)
        except UpdateFailed as err:
            self._mark_connection_failure(str(err))
            raise
        self._mark_connection_success()
        self._mark_refresh()
        return result

    def _mark_refresh(self) -> None:
        self._last_refresh = datetime.now(timezone.utc)

    def _mark_connection_success(self) -> None:
        self._connection_state = "connected"
        self._last_success = datetime.now(timezone.utc).isoformat()
        self._last_error = None
        self._last_error_code = None
        self._consecutive_failures = 0

    @staticmethod
    def _classify_error(error: str) -> str:
        """Map low-level connection errors to stable, user-facing categories."""
        message = error.lower()
        if "permission denied" in message or "authentication" in message:
            return "AUTH_FAILED"
        if "host key verification failed" in message or "remote host identification has changed" in message:
            return "HOST_KEY_CHANGED"
        if "connection refused" in message:
            return "CONNECTION_REFUSED"
        if "no route to host" in message or "network is unreachable" in message:
            return "NETWORK_UNREACHABLE"
        if any(value in message for value in ("name or service not known", "could not resolve", "temporary failure in name resolution")):
            return "DNS_FAILED"
        if "timed out" in message or "timeout" in message:
            return "TIMEOUT"
        if "ssh key not found" in message:
            return "SSH_KEY_NOT_FOUND"
        if (
            "invalid json" in message
            or "invalid status response" in message
            or "status response is invalid" in message
        ):
            return "INVALID_RESPONSE"
        if "404" in message or "not found" in message:
            return "STATUS_ENDPOINT_NOT_FOUND"
        if "ssh client is not configured" in message:
            return "SSH_NOT_CONFIGURED"
        return "CONNECTION_ERROR"

    def _mark_connection_failure(self, error: str) -> None:
        self._connection_state = "failed"
        self._last_error = error
        self._last_error_code = self._classify_error(error)
        self._consecutive_failures += 1

    @property
    def connection_state(self) -> str:
        if self.mode == MODE_SSH and self._ssh_retry_at is not None:
            if self._ssh_retry_at > datetime.now(timezone.utc):
                return "paused"
        return self._connection_state

    @property
    def last_success(self) -> str | None:
        return self._last_success

    @property
    def last_error(self) -> str | None:
        return self._last_error

    @property
    def last_error_code(self) -> str | None:
        return self._last_error_code

    @property
    def last_refresh(self) -> str | None:
        if self._last_refresh is None:
            return None
        return self._last_refresh.replace(microsecond=0).isoformat()

    @property
    def connection_port(self) -> int | None:
        if self.mode == MODE_SSH:
            try:
                return int(
                    self.settings.get("port", DEFAULT_SSH_PORT)
                )
            except (TypeError, ValueError):
                return DEFAULT_SSH_PORT

        from urllib.parse import urlparse

        try:
            parsed = urlparse(str(self.status_url))
            if parsed.port is not None:
                return parsed.port
            if parsed.scheme == "https":
                return 443
            if parsed.scheme == "http":
                return 80
        except ValueError:
            pass

        return None

    @property
    def consecutive_failures(self) -> int:
        return self._consecutive_failures

    @property
    def next_retry(self) -> str | None:
        if self.mode != MODE_SSH or self._ssh_retry_at is None:
            return None
        if self._ssh_retry_at <= datetime.now(timezone.utc):
            return None
        return self._ssh_retry_at.replace(microsecond=0).isoformat()

    @staticmethod
    def _validate(data: Any) -> dict[str, Any]:
        if not isinstance(data, dict) or not isinstance(data.get("server"), dict):
            raise UpdateFailed("VPS status response is invalid")
        return normalize_status(data)

    async def async_request_reconnect(self) -> None:
        """Reset connection backoff and force an immediate status refresh."""
        _LOGGER.info(
            "Manual VPS reconnect requested for entry=%s mode=%s",
            getattr(self.entry, "entry_id", "unknown"),
            self.mode,
        )
        self._ssh_blocked_until = 0.0
        self._ssh_retry_at = None
        if self._ssh_client is not None:
            await asyncio.to_thread(self._ssh_client.close)
        await self.async_request_refresh()

    async def async_request_refresh_now(self) -> None:
        """Force an immediate VPS status refresh."""
        _LOGGER.info(
            "Manual VPS refresh requested for entry=%s mode=%s",
            getattr(self.entry, "entry_id", "unknown"),
            self.mode,
        )
        await self.async_request_refresh()

    async def async_shutdown(self) -> None:
        if self._ssh_client is not None:
            await asyncio.to_thread(self._ssh_client.close)
        await super().async_shutdown()

    @property
    def server_ip(self) -> str:
        return str(self.data.get("server", {}).get("ip", ""))

    def service(self, name: str) -> dict[str, Any]:
        value = self.data.get("services", {}).get(name, {})
        return value if isinstance(value, dict) else {}

    def clients(self, kind: str) -> list[dict[str, Any]]:
        value = self.data.get(kind, {}).get("clients", [])
        return value if isinstance(value, list) else []
