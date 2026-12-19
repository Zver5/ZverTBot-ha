from __future__ import annotations

import asyncio
import logging
import socket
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
        self._last_error_stage: str | None = None
        self._last_error_message: str | None = None
        self._last_failure: str | None = None
        self._last_attempt: str | None = None
        self._last_logged_error: tuple[str | None, str | None] | None = None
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
        self._last_attempt = datetime.now(timezone.utc).isoformat()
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
            stage, code = self._classify_tunnel_error(err)
            self._mark_connection_failure(str(err), stage=stage, code=code)
            self._log_connection_failure(err)
            raise UpdateFailed(
                f"VPS tunnel request failed at {stage} ({code})"
            ) from None
        try:
            result = self._validate(data)
        except UpdateFailed as err:
            self._mark_connection_failure(
                str(err), stage="response", code="INVALID_RESPONSE"
            )
            self._log_connection_failure(err)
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
            self._mark_connection_failure(
                "SSH client is not configured",
                stage="configuration",
                code="SSH_NOT_CONFIGURED",
            )
            raise UpdateFailed("SSH client is not configured")
        try:
            data = await asyncio.to_thread(self._ssh_client.read)
        except SSHStatusResponseError as err:
            self._ssh_blocked_until = now + DEFAULT_SSH_BACKOFF
            self._ssh_retry_at = datetime.now(timezone.utc) + timedelta(
                seconds=DEFAULT_SSH_BACKOFF
            )
            self._mark_connection_failure(
                str(err), stage="response", code="INVALID_RESPONSE"
            )
            self._log_connection_failure(err)
            raise UpdateFailed(
                "VPS returned an invalid status response over SSH"
            ) from err
        except SSHStatusError as err:
            self._ssh_client.close()
            self._ssh_blocked_until = now + DEFAULT_SSH_BACKOFF
            self._ssh_retry_at = datetime.now(timezone.utc) + timedelta(
                seconds=DEFAULT_SSH_BACKOFF
            )
            self._mark_connection_failure(
                str(err),
                stage=getattr(err, "stage", "ssh"),
                code=getattr(err, "code", None),
            )
            self._log_connection_failure(err)
            raise UpdateFailed(
                f"Unable to read VPS status over SSH ({getattr(err, 'code', 'SSH_ERROR')})"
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
        self._last_error_stage = None
        self._last_error_message = None
        self._last_failure = None
        self._last_logged_error = None
        self._consecutive_failures = 0

    @staticmethod
    def _classify_tunnel_error(error: Exception) -> tuple[str, str]:
        """Classify HTTP tunnel failures by the connection phase."""
        name = type(error).__name__.lower()
        message = str(error).lower()
        os_error = getattr(error, "os_error", None)
        if isinstance(os_error, socket.gaierror) or (
            getattr(os_error, "errno", None)
            in {getattr(socket, "EAI_NONAME", -2), getattr(socket, "EAI_AGAIN", -3)}
        ):
            return "dns", "DNS_FAILED"
        if "dns" in name or "name or service not known" in message:
            return "dns", "DNS_FAILED"
        if (
            "connector" in name
            or "connect call failed" in message
            or "connection refused" in message
            or "connection reset" in message
        ):
            return "tcp_connect", "TCP_CONNECT_FAILED"
        if isinstance(error, ValueError):
            return "response", "INVALID_RESPONSE"
        if "timeout" in name or isinstance(error, TimeoutError):
            return "http_request", "TIMEOUT"
        status = getattr(error, "status", None)
        if status:
            return "http_response", f"HTTP_{status}"
        return "http_request", "HTTP_REQUEST_FAILED"

    @staticmethod
    def _classify_error(error: str) -> str:
        """Map low-level connection errors to stable categories."""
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
        if "invalid json" in message or "invalid status response" in message or "status response is invalid" in message:
            return "INVALID_RESPONSE"
        if "404" in message or "not found" in message:
            return "STATUS_ENDPOINT_NOT_FOUND"
        if "ssh client is not configured" in message:
            return "SSH_NOT_CONFIGURED"
        return "CONNECTION_ERROR"

    def _mark_connection_failure(
        self, error: str, *, stage: str | None = None, code: str | None = None
    ) -> None:
        self._connection_state = "failed"
        self._last_error_code = code or self._classify_error(error)
        self._last_error_stage = stage or "connection"
        # Never expose raw transport errors, URLs, hostnames or local paths.
        safe_error = f"{self._last_error_stage} ({self._last_error_code})"
        self._last_error = safe_error
        self._last_error_message = safe_error
        self._last_failure = datetime.now(timezone.utc).isoformat()
        self._consecutive_failures += 1

    def _log_connection_failure(self, error: Exception) -> None:
        """Log new failure signatures and repeat only every fifth occurrence."""
        signature = (self._last_error_stage, self._last_error_code)
        if signature != self._last_logged_error or self._consecutive_failures % 5 == 0:
            _LOGGER.warning(
                "VPS connection failed entry=%s mode=%s stage=%s code=%s "
                "failure_count=%s error_type=%s: %s",
                getattr(self.entry, "entry_id", "unknown"),
                self.mode,
                self._last_error_stage,
                self._last_error_code,
                self._consecutive_failures,
                type(error).__name__,
                self._last_error_message,
            )
            self._last_logged_error = signature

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
    def last_error_stage(self) -> str | None:
        return self._last_error_stage

    @property
    def last_error_message(self) -> str | None:
        return self._last_error_message

    @property
    def last_failure(self) -> str | None:
        return self._last_failure

    @property
    def last_attempt(self) -> str | None:
        return self._last_attempt

    @property
    def connection_host(self) -> str | None:
        if self.mode == MODE_SSH:
            return str(self.settings.get("host", "")) or None
        from urllib.parse import urlparse
        try:
            return urlparse(str(self.status_url)).hostname
        except ValueError:
            return None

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
