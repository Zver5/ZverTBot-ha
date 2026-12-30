from __future__ import annotations

import json
import logging
import shutil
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

MAX_STATUS_RESPONSE_BYTES = 1_048_576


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
    """Isolated system OpenSSH client for VPS status."""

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

    def _ssh_command(self, executable: str | None = None) -> list[str]:
        return [
            executable or shutil.which("ssh") or "/usr/bin/ssh",
            "-F",
            "/dev/null",
            "-i",
            self.key_path,
            "-p",
            str(self.port),
            "-o",
            "BatchMode=yes",
            "-o",
            "LogLevel=ERROR",
            "-o",
            "ConnectTimeout=10",
            "-o",
            "ServerAliveInterval=30",
            "-o",
            "ServerAliveCountMax=3",
            "-o",
            "IdentitiesOnly=yes",
            "-o",
            "IdentityAgent=none",
            "-o",
            "ClearAllForwardings=yes",
            "-o",
            "PermitLocalCommand=no",
            "-o",
            "ProxyCommand=none",
            "-o",
            "ProxyJump=none",
            "-o",
            "ControlMaster=no",
            "-o",
            "ControlPath=none",
            "-o",
            "ControlPersist=no",
            "-o",
            "StrictHostKeyChecking=accept-new",
            "--",
            f"{self.username}@{self.host}",
            (
                f"curl --fail --silent --show-error --max-time 15 "
                f"--max-filesize {MAX_STATUS_RESPONSE_BYTES} "
                "http://127.0.0.1:8080/vps-status.json 2>/dev/null"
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

            executable = shutil.which("ssh")
            if executable is None:
                raise SSHStatusError(
                    "OpenSSH client is not installed in the Home Assistant environment",
                    stage="local_precheck",
                    code="SSH_CLIENT_NOT_FOUND",
                )

            command = self._ssh_command(executable)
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
                    stdin=subprocess.DEVNULL,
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
                    "VPS SSH status request could not start after %.2fs (%s)",
                    elapsed,
                    type(err).__name__,
                )
                raise SSHStatusError(
                    f"Unable to start SSH client ({type(err).__name__})",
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
            diagnostic = self._classify_ssh_error(error, result.returncode)
            _LOGGER.error(
                "VPS SSH status request failed for %s@%s:%s "
                "(exit code %s, stage=%s, code=%s)",
                self.username,
                self.host,
                self.port,
                result.returncode,
                diagnostic[0],
                diagnostic[1],
            )
            raise SSHStatusError(
                f"SSH request failed ({diagnostic[1]})",
                stage=diagnostic[0],
                code=diagnostic[1],
            )

        if len(result.stdout.encode("utf-8")) > MAX_STATUS_RESPONSE_BYTES:
            raise SSHStatusResponseError(
                f"VPS status response exceeds {MAX_STATUS_RESPONSE_BYTES} bytes"
            )

        try:
            data = json.loads(result.stdout)
        except json.JSONDecodeError as err:
            _LOGGER.error("VPS returned invalid JSON")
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
