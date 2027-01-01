from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, OptionsFlowWithReload
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig

import voluptuous as vol

from .config_flow import CannotConnect, InvalidResponse, validate_status_url
from .const import (
    DEFAULT_HTTP_TIMEOUT,
    DEFAULT_POLL_INTERVAL,
    DEFAULT_SSH_HOST,
    DEFAULT_SSH_KEY_PATH,
    DEFAULT_SSH_PORT,
    DEFAULT_SSH_USERNAME,
    DEFAULT_STATUS_URL,
    DOMAIN,
    MAX_POLL_INTERVAL,
    MIN_POLL_INTERVAL,
    MODE_SSH,
    MODE_TUNNEL,
)
from .coordinator import ZverTBotCoordinator
from .keygen import SSHKeyGenerationError, generate_ssh_key_pair
from .normalize import normalize_status
from .ssh import (
    SSHStatusClient,
    SSHStatusError,
    SSHStatusResponseError,
    read_vps_status,
)

PLATFORMS = ["sensor", "binary_sensor", "button"]

_LOGGER = logging.getLogger(__name__)


CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up ZverTBot VPS frontend resources."""
    static_path = Path(__file__).parent / "static"
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                "/api/zvertbotvps/static",
                str(static_path),
                False,
            )
        ]
    )
    add_extra_js_url(hass, "/api/zvertbotvps/static/zvertbot-panel-v4.js")
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = ZverTBotCoordinator(hass, entry)
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator

    # A failed first poll must not prevent diagnostic entities from loading.
    # async_refresh records UpdateFailed on the coordinator instead of raising
    # ConfigEntryNotReady as async_config_entry_first_refresh would.
    await coordinator.async_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        coordinator = hass.data[DOMAIN].pop(entry.entry_id, None)
        if coordinator is not None:
            await coordinator.async_shutdown()
    return unloaded


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if entry.version < 5:
        hass.config_entries.async_update_entry(entry, version=5)
    return True


class ZverTBotOptionsFlow(OptionsFlowWithReload):
    def __init__(self) -> None:
        self._mode = None

    async def async_step_init(self, user_input=None):
        return self.async_show_menu(
            step_id="init",
            menu_options=["settings", "test_connection"],
        )

    async def async_step_settings(self, user_input=None):
        if user_input is not None:
            self._mode = user_input["mode"]
            return await (
                self.async_step_ssh()
                if self._mode == MODE_SSH
                else self.async_step_tunnel()
            )

        current = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "mode",
                        default=current.get("mode", MODE_TUNNEL),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=[MODE_TUNNEL, MODE_SSH],
                            translation_key="connection_mode",
                        )
                    ),
                }
            ),
        )

    async def async_step_tunnel(self, user_input=None):
        current = {**self.config_entry.data, **self.config_entry.options}
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                status_url = validate_status_url(user_input["status_url"])
            except vol.Invalid:
                errors["status_url"] = "invalid_status_url"
            else:
                return self.async_create_entry(
                    title="",
                    data={
                        "mode": MODE_TUNNEL,
                        "status_url": status_url,
                        "poll_interval": int(user_input["poll_interval"]),
                        "http_timeout": int(user_input["http_timeout"]),
                    },
                )
        return self.async_show_form(
            step_id="tunnel",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "status_url",
                        default=str(
                            current.get("status_url", DEFAULT_STATUS_URL)
                        ),
                    ): str,
                    vol.Required(
                        "poll_interval",
                        default=int(
                            current.get("poll_interval", DEFAULT_POLL_INTERVAL)
                        ),
                    ): vol.All(
                        vol.Coerce(int),
                        vol.Range(
                            min=MIN_POLL_INTERVAL,
                            max=MAX_POLL_INTERVAL,
                        ),
                    ),
                    vol.Required(
                        "http_timeout",
                        default=int(
                            current.get("http_timeout", DEFAULT_HTTP_TIMEOUT)
                        ),
                    ): vol.All(
                        vol.Coerce(int),
                        vol.Range(min=3, max=60),
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_ssh(self, user_input=None):
        current = {**self.config_entry.data, **self.config_entry.options}
        errors: dict[str, str] = {}

        if user_input is not None:
            values = {
                "host": str(user_input["host"]).strip(),
                "port": int(user_input["port"]),
                "username": str(user_input["username"]).strip(),
                "poll_interval": int(user_input["poll_interval"]),
            }

            if not values["host"]:
                errors["host"] = "required"
            elif not values["username"]:
                errors["username"] = "required"

            if errors:
                return self.async_show_form(
                    step_id="ssh",
                    data_schema=self._ssh_options_schema(values),
                    errors=errors,
                )

            self._ssh_data = values
            return await self.async_step_ssh_key()

        return self.async_show_form(
            step_id="ssh",
            data_schema=self._ssh_options_schema(current),
            errors=errors,
            description_placeholders=await self.hass.async_add_executor_job(
                self._ssh_description_placeholders, current
            ),
        )

    async def async_step_ssh_key(self, user_input=None):
        if user_input is not None:
            if user_input["source"] == "create":
                return await self.async_step_ssh_key_create()

            return await self.async_step_ssh_key_existing()

        return self.async_show_form(
            step_id="ssh_key",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "source",
                        default="existing",
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=["existing", "create"],
                            translation_key="ssh_key_source",
                        )
                    )
                }
            ),
        )

    async def async_step_ssh_key_existing(self, user_input=None):
        errors: dict[str, str] = {}

        if user_input is not None:
            key_path = str(user_input["key_path"]).strip()

            if not key_path:
                errors["key_path"] = "required"
            else:
                self._ssh_data["key_path"] = key_path
                self._ssh_key_source = "existing"
                return await self._finish_ssh_setup()

        return self.async_show_form(
            step_id="ssh_key_existing",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "key_path",
                        default=str(
                            {
                                **self.config_entry.data,
                                **self.config_entry.options,
                            }.get("key_path", DEFAULT_SSH_KEY_PATH)
                        ),
                    ): str,
                }
            ),
            errors=errors,
        )

    async def async_step_ssh_key_create(self, user_input=None):
        errors: dict[str, str] = {}

        if user_input is not None:
            key_name = str(user_input["key_name"]).strip()

            if not key_name:
                errors["key_name"] = "required"
            elif Path(key_name).name != key_name or key_name in {".", ".."}:
                errors["key_name"] = "invalid_key_name"
            else:
                key_path = Path("/config/ssh") / key_name

                try:
                    await asyncio.to_thread(
                        key_path.parent.mkdir,
                        parents=True,
                        exist_ok=True,
                    )
                    public_key = await asyncio.to_thread(
                        generate_ssh_key_pair,
                        key_path,
                    )
                except (SSHKeyGenerationError, OSError) as err:
                    errors["base"] = "key_generation_failed"
                    _LOGGER.exception(
                        "Unable to create SSH key at %s: %s",
                        key_path,
                        err,
                    )
                else:
                    self._ssh_data["key_path"] = str(key_path)
                    self._public_key = public_key
                    self._ssh_key_source = "create"
                    return await self.async_step_ssh_key_public()

            if errors:
                return self.async_show_form(
                    step_id="ssh_key_create",
                    data_schema=vol.Schema(
                        {
                            vol.Required(
                                "key_name",
                                default=key_name,
                            ): str,
                        }
                    ),
                    errors=errors,
                )

        return self.async_show_form(
            step_id="ssh_key_create",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        "key_name",
                        default="vps_key",
                    ): str,
                }
            ),
            errors=errors,
        )

    async def async_step_ssh_key_public(self, user_input=None, errors=None):
        if user_input is not None:
            return await self._finish_ssh_setup()

        return self.async_show_form(
            step_id="ssh_key_public",
            data_schema=vol.Schema({}),
            errors=errors or {},
            description_placeholders={
                "key_path": self._ssh_data["key_path"],
                "public_key": self._public_key,
            },
        )

    async def async_step_test_connection(self, user_input=None):
        if user_input is not None:
            return await self.async_step_init()

        current = {**self.config_entry.data, **self.config_entry.options}

        try:
            if current.get("mode", MODE_TUNNEL) == MODE_SSH:
                data = await self._test_connection_ssh(current)
            else:
                data = await self._test_tunnel(current)
        except CannotConnect:
            return self.async_show_form(
                step_id="test_connection",
                data_schema=vol.Schema({}),
                errors={"base": "cannot_connect"},
            )
        except InvalidResponse:
            return self.async_show_form(
                step_id="test_connection",
                data_schema=vol.Schema({}),
                errors={"base": "invalid_response"},
            )
        except Exception:
            _LOGGER.exception(
                "Unexpected connection test error for entry=%s mode=%s",
                self.config_entry.entry_id,
                current.get("mode", MODE_TUNNEL),
            )
            return self.async_show_form(
                step_id="test_connection",
                data_schema=vol.Schema({}),
                errors={"base": "unknown_error"},
            )

        server_ip = str(data.get("server", {}).get("ip", "")).strip()

        return self.async_show_form(
            step_id="test_connection",
            data_schema=vol.Schema({}),
            description_placeholders={
                "server_ip": server_ip or "unknown",
            },
        )

    async def _test_tunnel(self, user_input: dict) -> dict:
        session = async_get_clientsession(self.hass)

        try:
            async with session.get(
                str(user_input["status_url"]),
                timeout=int(user_input["http_timeout"]),
            ) as response:
                response.raise_for_status()
                data = await response.json(content_type=None)
        except Exception as err:
            raise CannotConnect from err

        if not isinstance(data, dict) or not isinstance(
            data.get("server"), dict
        ):
            raise InvalidResponse

        return normalize_status(data)

    async def _test_connection_ssh(self, user_input: dict) -> dict:
        _LOGGER.info(
            "Testing SSH connection for entry=%s port=%s",
            self.config_entry.entry_id,
            user_input.get("port"),
        )
        try:
            return await self._test_ssh(user_input)
        except SSHStatusResponseError as err:
            raise InvalidResponse from err
        except SSHStatusError as err:
            raise CannotConnect from err

    async def _test_ssh(self, user_input):
        host = str(user_input["host"]).strip()
        key_path = Path(str(user_input["key_path"])).expanduser()

        key_exists = await self.hass.async_add_executor_job(key_path.is_file)
        if not host or not key_exists:
            raise SSHStatusError("SSH key does not exist")

        try:
            return await asyncio.to_thread(
                read_vps_status,
                host,
                str(user_input["username"]).strip(),
                str(key_path),
                int(user_input["port"]),
            )
        except SSHStatusResponseError:
            raise
        except SSHStatusError:
            raise

    async def _finish_ssh_setup(self):
        try:
            data = await self._test_ssh(self._ssh_data)
        except SSHStatusError:
            if getattr(self, "_ssh_key_source", None) == "create":
                return await self.async_step_ssh_key_public(
                    errors={"base": "cannot_connect"}
                )

            return self.async_show_form(
                step_id="ssh_key_existing",
                data_schema=vol.Schema(
                    {
                        vol.Required(
                            "key_path",
                            default=self._ssh_data["key_path"],
                        ): str,
                    }
                ),
                errors={"base": "cannot_connect"},
            )
        except Exception:
            _LOGGER.exception(
                "Unexpected SSH setup error for existing entry=%s host=%s",
                self.config_entry.entry_id,
                self._ssh_data.get("host"),
            )

            if getattr(self, "_ssh_key_source", None) == "create":
                return await self.async_step_ssh_key_public(
                    errors={"base": "unknown_error"}
                )

            return self.async_show_form(
                step_id="ssh_key_existing",
                data_schema=vol.Schema(
                    {
                        vol.Required(
                            "key_path",
                            default=self._ssh_data["key_path"],
                        ): str,
                    }
                ),
                errors={"base": "unknown_error"},
            )

        return self.async_create_entry(
            title="",
            data={
                "mode": MODE_SSH,
                "host": self._ssh_data["host"],
                "port": int(self._ssh_data["port"]),
                "username": self._ssh_data["username"],
                "key_path": self._ssh_data["key_path"],
                "poll_interval": int(self._ssh_data["poll_interval"]),
            },
        )

    @staticmethod
    def _ssh_description_placeholders(current: dict) -> dict[str, str]:
        key_path = Path(str(current.get("key_path", DEFAULT_SSH_KEY_PATH))).expanduser()
        exists = key_path.is_file()
        public_path = Path(f"{key_path}.pub")
        fingerprint = "не определён"
        key_mtime = "не определён"
        if key_path.is_file():
            try:
                from datetime import datetime

                key_mtime = datetime.fromtimestamp(
                    key_path.stat().st_mtime
                ).astimezone().strftime("%d.%m.%Y %H:%M")
            except OSError as err:
                _LOGGER.warning(
                    "Unable to read SSH key metadata for %s: %s",
                    key_path,
                    err,
                )

        if public_path.is_file():
            try:
                import base64
                import hashlib

                parts = public_path.read_text(encoding="utf-8").split()
                if len(parts) >= 2:
                    blob = base64.b64decode(parts[1], validate=True)
                    fingerprint = "SHA256:" + base64.b64encode(
                        hashlib.sha256(blob).digest()
                    ).decode("ascii").rstrip("=")
            except (OSError, ValueError, IndexError):
                fingerprint = "не определён"
        return {
            "key_path": str(key_path),
            "key_status": "найден" if exists else "не найден",
            "key_fingerprint": fingerprint,
            "key_modified": key_mtime,
        }

    @staticmethod
    def _ssh_options_schema(current: dict) -> vol.Schema:
        return vol.Schema(
            {
                vol.Required(
                    "host",
                    default=str(current.get("host", DEFAULT_SSH_HOST)),
                ): str,
                vol.Required(
                    "port",
                    default=int(current.get("port", DEFAULT_SSH_PORT)),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
                vol.Required(
                    "username",
                    default=str(
                        current.get("username", DEFAULT_SSH_USERNAME)
                    ),
                ): str,
                vol.Required(
                    "key_path",
                    default=str(
                        current.get("key_path", DEFAULT_SSH_KEY_PATH)
                    ),
                ): str,
                vol.Required(
                    "poll_interval",
                    default=int(
                        current.get("poll_interval", DEFAULT_POLL_INTERVAL)
                    ),
                ): vol.All(
                    vol.Coerce(int),
                    vol.Range(
                        min=MIN_POLL_INTERVAL,
                        max=MAX_POLL_INTERVAL,
                    ),
                ),
            }
        )
