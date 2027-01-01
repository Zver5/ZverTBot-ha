from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.zvertbotvps.const import DOMAIN, MODE_SSH, MODE_TUNNEL


@pytest.fixture
def status_payload():
    return {
        "server": {"ip": "192.0.2.15", "name": "test-vps"},
        "system": {"cpu": 10, "memory_percent": 20},
        "services": {},
        "connections": [],
        "awg": {"clients": []},
        "xray": {"clients": []},
        "hysteria": {"clients": []},
        "naiveproxy": {"users": [], "users_count": 0},
    }


async def start_flow(hass, enable_custom_integrations):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"
    return result


@pytest.mark.asyncio
async def test_tunnel_setup_creates_config_entry(hass, enable_custom_integrations, status_payload):
    """The user flow accepts tunnel settings and creates a real HA config entry."""
    flow = await start_flow(hass, enable_custom_integrations)
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"mode": MODE_TUNNEL}
    )
    assert flow["type"] == FlowResultType.FORM
    assert flow["step_id"] == "tunnel"

    with patch(
        "custom_components.zvertbotvps.config_flow.ZverTBotConfigFlow._test_tunnel",
        new_callable=AsyncMock,
        return_value=status_payload,
    ) as test_connection:
        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"],
            {
                "status_url": "https://vps.example.test/status.json",
                "poll_interval": 60,
                "http_timeout": 10,
            },
        )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["title"] == "ZverTBot VPS 192.0.2.15"
    assert result["data"] == {
        "mode": MODE_TUNNEL,
        "status_url": "https://vps.example.test/status.json",
    }
    assert result["options"] == {
        "status_url": "https://vps.example.test/status.json",
        "poll_interval": 60,
        "http_timeout": 10,
    }
    test_connection.assert_awaited_once()


@pytest.mark.asyncio
async def test_tunnel_setup_rejects_non_http_url_without_connecting(
    hass, enable_custom_integrations
):
    """An invalid endpoint is shown as a field error and never fetched."""
    flow = await start_flow(hass, enable_custom_integrations)
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"mode": MODE_TUNNEL}
    )

    with patch(
        "custom_components.zvertbotvps.config_flow.ZverTBotConfigFlow._test_tunnel",
        new_callable=AsyncMock,
    ) as test_connection:
        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"],
            {
                "status_url": "file:///etc/passwd",
                "poll_interval": 60,
                "http_timeout": 10,
            },
        )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "tunnel"
    assert result["errors"]["status_url"] == "invalid_status_url"
    test_connection.assert_not_awaited()


@pytest.mark.asyncio
async def test_tunnel_setup_reports_connection_failure(
    hass, enable_custom_integrations
):
    """A reachable form with an unavailable endpoint stays in the flow."""
    from custom_components.zvertbotvps.config_flow import CannotConnect

    flow = await start_flow(hass, enable_custom_integrations)
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"mode": MODE_TUNNEL}
    )

    with patch(
        "custom_components.zvertbotvps.config_flow.ZverTBotConfigFlow._test_tunnel",
        new_callable=AsyncMock,
        side_effect=CannotConnect,
    ):
        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"],
            {
                "status_url": "http://192.0.2.15:8080/vps-status.json",
                "poll_interval": 60,
                "http_timeout": 10,
            },
        )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "tunnel"
    assert result["errors"]["base"] == "cannot_connect"


@pytest.mark.asyncio
async def test_ssh_setup_existing_key_creates_config_entry(
    hass, enable_custom_integrations, status_payload
):
    """The direct SSH path traverses the actual key-selection forms."""
    flow = await start_flow(hass, enable_custom_integrations)
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"mode": MODE_SSH}
    )
    assert flow["step_id"] == "ssh"

    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"],
        {
            "host": "vps.example.test",
            "port": 22,
            "username": "root",
            "poll_interval": 60,
        },
    )
    assert flow["step_id"] == "ssh_key"

    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"source": "existing"}
    )
    assert flow["step_id"] == "ssh_key_existing"

    with patch(
        "custom_components.zvertbotvps.config_flow.ZverTBotConfigFlow._test_ssh",
        new_callable=AsyncMock,
        return_value=status_payload,
    ) as test_connection:
        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {"key_path": "/config/ssh/vps_key"}
        )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == {
        "mode": MODE_SSH,
        "host": "vps.example.test",
        "port": 22,
        "username": "root",
        "key_path": "/config/ssh/vps_key",
    }
    assert result["options"] == {"poll_interval": 60}
    test_connection.assert_awaited_once()


@pytest.mark.asyncio
async def test_ssh_setup_requires_host_and_username(hass, enable_custom_integrations):
    """Required SSH fields are validated by the live flow, not source inspection."""
    flow = await start_flow(hass, enable_custom_integrations)
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"mode": MODE_SSH}
    )

    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"],
        {"host": " ", "port": 22, "username": "", "poll_interval": 60},
    )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "ssh"
    assert result["errors"]["host"] == "required"


@pytest.mark.asyncio
async def test_duplicate_tunnel_entry_is_aborted(
    hass, enable_custom_integrations, status_payload
):
    """The flow manager prevents adding a second entry for the same VPS."""
    flow = await start_flow(hass, enable_custom_integrations)
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"mode": MODE_TUNNEL}
    )

    with patch(
        "custom_components.zvertbotvps.config_flow.ZverTBotConfigFlow._test_tunnel",
        new_callable=AsyncMock,
        return_value=status_payload,
    ):
        first = await hass.config_entries.flow.async_configure(
            flow["flow_id"],
            {
                "status_url": "https://vps.example.test/status.json",
                "poll_interval": 60,
                "http_timeout": 10,
            },
        )

    assert first["type"] == FlowResultType.CREATE_ENTRY

    flow = await start_flow(hass, enable_custom_integrations)
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"mode": MODE_TUNNEL}
    )
    with patch(
        "custom_components.zvertbotvps.config_flow.ZverTBotConfigFlow._test_tunnel",
        new_callable=AsyncMock,
        return_value=status_payload,
    ):
        duplicate = await hass.config_entries.flow.async_configure(
            flow["flow_id"],
            {
                "status_url": "https://other-address.example.test/status.json",
                "poll_interval": 60,
                "http_timeout": 10,
            },
        )

    assert duplicate["type"] == FlowResultType.ABORT
    assert duplicate["reason"] == "already_configured"


@pytest.mark.asyncio
async def test_ssh_setup_generates_key_and_finishes_public_key_step(
    hass, enable_custom_integrations, status_payload
):
    """The create-key branch generates a key and completes the live SSH flow."""
    flow = await start_flow(hass, enable_custom_integrations)
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"mode": MODE_SSH}
    )
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"],
        {
            "host": "vps.example.test",
            "port": 22,
            "username": "root",
            "poll_interval": 60,
        },
    )
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"source": "create"}
    )
    assert flow["step_id"] == "ssh_key_create"

    with (
        patch(
            "custom_components.zvertbotvps.config_flow.asyncio.to_thread",
            new_callable=AsyncMock,
            side_effect=[None, "ssh-ed25519 AAAATEST generated-key"],
        ) as generate_key,
        patch(
            "custom_components.zvertbotvps.config_flow.ZverTBotConfigFlow._test_ssh",
            new_callable=AsyncMock,
            return_value=status_payload,
        ) as test_connection,
    ):
        flow = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {"key_name": "integration_test_key"}
        )

        assert flow["type"] == FlowResultType.FORM
        assert flow["step_id"] == "ssh_key_public"
        assert flow["description_placeholders"]["key_path"] == (
            "/config/ssh/integration_test_key"
        )
        assert flow["description_placeholders"]["public_key"] == (
            "ssh-ed25519 AAAATEST generated-key"
        )

        result = await hass.config_entries.flow.async_configure(
            flow["flow_id"], {}
        )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"]["key_path"] == "/config/ssh/integration_test_key"
    assert result["data"]["host"] == "vps.example.test"
    assert generate_key.await_count == 2
    test_connection.assert_awaited_once()


@pytest.mark.asyncio
async def test_tunnel_options_flow_rejects_invalid_status_url(
    hass, enable_custom_integrations
):
    """The live options flow rejects unsafe schemes and keeps the entry unchanged."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="ZverTBot VPS options invalid URL",
        data={"mode": MODE_TUNNEL, "status_url": "http://192.0.2.15/status.json"},
        options={
            "status_url": "http://192.0.2.15/status.json",
            "poll_interval": 60,
            "http_timeout": 10,
        },
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"mode": MODE_TUNNEL}
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "status_url": "file:///etc/passwd",
            "poll_interval": 120,
            "http_timeout": 15,
        },
    )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "tunnel"
    assert result["errors"]["status_url"] == "invalid_status_url"
    assert entry.options["status_url"] == "http://192.0.2.15/status.json"


@pytest.mark.asyncio
async def test_tunnel_options_flow_updates_settings(hass, enable_custom_integrations):
    """The options flow uses HA's real options manager and persists submitted values."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="ZverTBot VPS options test",
        data={"mode": MODE_TUNNEL, "status_url": "http://192.0.2.15/status.json"},
        options={
            "status_url": "http://192.0.2.15/status.json",
            "poll_interval": 60,
            "http_timeout": 10,
        },
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == FlowResultType.MENU

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"next_step_id": "settings"}
    )
    assert result["step_id"] == "settings"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"mode": MODE_TUNNEL}
    )
    assert result["step_id"] == "tunnel"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "status_url": "https://vps.example.test/status.json",
            "poll_interval": 120,
            "http_timeout": 15,
        },
    )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"]["status_url"] == "https://vps.example.test/status.json"
    assert result["data"]["poll_interval"] == 120
    assert result["data"]["http_timeout"] == 15
