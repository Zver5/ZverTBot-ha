from __future__ import annotations

import json
import logging
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from .const import (
    DEFAULT_SSH_PORT,
    DEFAULT_SSH_USERNAME,
)
from .normalize import normalize_status


_LOGGER = logging.getLogger(__name__)


class SSHStatusError(Exception):
    """Unable to connect to or execute a command on the VPS over SSH."""

    def __init__(self, message: str, *, stage: str = "ssh", code: str = "SSH_ERROR"):
        super().__init__(message)
        self.stage = stage
        self.code = code


class SSHStatusResponseError(SSHStatusError):
    """VPS returned an invalid status response."""

    def __init__(self, message: str):
        super().__init__(message, stage="response", code="INVALID_RESPONSE")


class SSHStatusClient:
    """System OpenSSH client for VPS status."""

    def __init__(
        self,
        host: str,
        username: str,
        key_path: str,
        port: int = DEFAULT_SSH_PORT,
    ) -> None:
        self.host = host
        self.username = username or DEFAULT_SSH_USERNAME
        self.key_path = str(Path(key_path).expanduser())
        self.port = port
        self._lock = threading.Lock()

    def _ssh_command(self) -> list[str]:
        return [
            "/usr/bin/ssh",
            "-i",
            self.key_path,
            "-p",
            str(self.port),
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            "-o",
            "ServerAliveInterval=30",
            "-o",
            "ServerAliveCountMax=3",
            "-o",
            "StrictHostKeyChecking=accept-new",
            f"{self.username}@{self.host}",
            (
                "curl --fail --silent --show-error --max-time 15 "
                "http://127.0.0.1:8080/vps-status.json"
            ),
        ]

    @staticmethod
    def _classify_ssh_error(error: str, returncode: int) -> tuple[str, str]:
        """Identify the failing OpenSSH phase from its diagnostic output."""
        message = error.lower()
        if "could not resolve hostname" in message or "name or service not known" in message:
            return "dns", "DNS_FAILED"
        if any(value in message for value in ("no route to host", "network is unreachable")):
            return "tcp_connect", "NETWORK_UNREACHABLE"
        if "connection refused" in message:
            return "tcp_connect", "CONNECTION_REFUSED"
        if "connection timed out" in message or "operation timed out" in message:
            return "tcp_connect", "TCP_TIMEOUT"
        if "host key verification failed" in message or "remote host identification has changed" in message:
            return "host_key", "HOST_KEY_CHANGED"
        if "permission denied" in message or "authentication failed" in message:
            return "authentication", "AUTH_FAILED"
        if "connect to host" in message or "ssh: connect" in message:
            return "tcp_connect", "SSH_CONNECT_FAILED"
        if returncode == 255:
            return "ssh_handshake", "SSH_HANDSHAKE_FAILED"
        return "remote_command", "SSH_COMMAND_FAILED"

    def close(self) -> None:
        """No persistent SSH process to close."""

    def read(self) -> dict[str, Any]:
        with self._lock:
            key = Path(self.key_path)
            if not key.is_file():
                raise SSHStatusError(
                    f"SSH key not found: {key}",
                    stage="local_precheck",
                    code="SSH_KEY_NOT_FOUND",
                )

            command = self._ssh_command()
            started = time.monotonic()
            _LOGGER.debug(
                "Starting VPS SSH status request to %s@%s:%s",
                self.username,
                self.host,
                self.port,
            )
            try:
                result = subprocess.run(
                    command,
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
            except subprocess.TimeoutExpired as err:
                elapsed = time.monotonic() - started
                _LOGGER.warning(
                    "VPS SSH status request timed out after %.2fs "
                    "(subprocess timeout=%ss)",
                    elapsed,
                    err.timeout,
                )
                raise SSHStatusError(
                    f"SSH command timed out after {err.timeout}s",
                    stage="ssh_transport",
                    code="SSH_TIMEOUT",
                ) from err
            except Exception as err:
                elapsed = time.monotonic() - started
                _LOGGER.warning(
                    "VPS SSH status request failed after %.2fs: %s",
                    elapsed,
                    err,
                )
                raise SSHStatusError(
                    f"Unable to start SSH client: {type(err).__name__}: {err}",
                    stage="local_precheck",
                    code="SSH_CLIENT_ERROR",
                ) from err

            elapsed = time.monotonic() - started
            _LOGGER.debug(
                "VPS SSH status request finished in %.2fs with exit code %s",
                elapsed,
                result.returncode,
            )

        if result.returncode != 0:
            error = (result.stderr or result.stdout).strip()
            _LOGGER.error(
                "VPS SSH status request failed for %s@%s:%s "
                "(exit code %s): %s",
                self.username,
                self.host,
                self.port,
                result.returncode,
                error or "unknown SSH error",
            )
            diagnostic = self._classify_ssh_error(error, result.returncode)
            raise SSHStatusError(
                error or f"ssh exited with code {result.returncode}",
                stage=diagnostic[0],
                code=diagnostic[1],
            )

        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError as err:
            _LOGGER.error("VPS returned invalid JSON: %s", err)
            raise SSHStatusResponseError(
                f"VPS returned invalid JSON: {err}"
            ) from err

        if not isinstance(data, dict) or not isinstance(data.get("server"), dict):
            _LOGGER.error("VPS returned an invalid status response")
            raise SSHStatusResponseError("VPS returned an invalid status response")

        return normalize_status(data)


def read_vps_status(
    host: str,
    username: str,
    key_path: str,
    port: int = DEFAULT_SSH_PORT,
) -> dict[str, Any]:
    client = SSHStatusClient(
        host,
        username,
        key_path,
        port,
    )
    try:
        return client.read()
    finally:
        client.close()
