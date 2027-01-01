from __future__ import annotations

# Register Home Assistant's pytest fixtures for this isolated runtime test.
pytest_plugins = ["pytest_homeassistant_custom_component"]

from unittest.mock import patch

import pytest
from homeassistant import setup as ha_setup
from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.zvertbotvps.const import DOMAIN


@pytest.mark.asyncio
async def test_config_entry_setup_creates_entities_and_unloads_cleanly(
    hass, enable_custom_integrations
):
    """Exercise setup, platform forwarding and unload against Home Assistant Core."""
    status = {
        "server": {"ip": "192.0.2.10", "name": "test-vps"},
        "system": {
            "cpu": 12,
            "memory_percent": 34,
            "disk": {
                "percent": 45,
                "free_gb": 10,
                "used_gb": 20,
                "total_gb": 30,
            },
        },
        "services": {
            "ssh": {"status": "active"},
            "nginx": {"status": "active"},
        },
        "fail2ban": {"currently_banned": 0, "total_banned": 0},
        "backup": {},
        "connections": [],
        "awg": {"clients": []},
        "xray": {"clients": []},
        "hysteria": {"clients": []},
        "naiveproxy": {"users": [], "users_count": 0},
        "updated_at": "2026-12-30T00:00:00+00:00",
    }

    assert await ha_setup.async_setup_component(hass, "http", {})

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="ZverTBot VPS test",
        data={
            "mode": "tunnel",
            "status_url": "http://127.0.0.1:8080/vps-status.json",
            "poll_interval": 60,
            "http_timeout": 10,
        },
    )
    entry.add_to_hass(hass)

    with (
        patch("custom_components.zvertbotvps.add_extra_js_url"),
        patch(
            "custom_components.zvertbotvps.coordinator.ZverTBotCoordinator._async_update_data",
            return_value=status,
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    assert hass.data[DOMAIN][entry.entry_id].data == status

    registry = er.async_get(hass)
    entry_entities = [
        entity
        for entity in registry.entities.values()
        if entity.config_entry_id == entry.entry_id
    ]
    assert len(entry_entities) >= 20
    assert any(entity.unique_id.endswith("_connection") for entity in entry_entities)
    assert any(entity.unique_id.endswith("_refresh") for entity in entry_entities)
    assert any(entity.unique_id.endswith("_reconnect") for entity in entry_entities)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED
    assert entry.entry_id not in hass.data.get(DOMAIN, {})



@pytest.mark.asyncio
async def test_config_entry_loads_and_exposes_connection_sensor_when_vps_unavailable(
    hass, enable_custom_integrations
):
    """An unavailable VPS must not block integration setup or diagnostics."""
    assert await ha_setup.async_setup_component(hass, "http", {})

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="ZverTBot VPS offline",
        data={
            "mode": "tunnel",
            "status_url": "http://127.0.0.1:8080/vps-status.json",
            "poll_interval": 60,
            "http_timeout": 10,
        },
    )
    entry.add_to_hass(hass)

    with (
        patch("custom_components.zvertbotvps.add_extra_js_url"),
        patch(
            "custom_components.zvertbotvps.coordinator.ZverTBotCoordinator._async_update_data",
            side_effect=UpdateFailed("VPS is unreachable"),
        ),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.LOADED
    coordinator = hass.data[DOMAIN][entry.entry_id]
    assert coordinator.last_update_success is False

    registry = er.async_get(hass)
    connection_entity = next(
        entity
        for entity in registry.entities.values()
        if entity.config_entry_id == entry.entry_id
        and entity.unique_id.endswith("_connection")
    )
    assert connection_entity.domain == "binary_sensor"
    state = hass.states.get(connection_entity.entity_id)
    assert state is not None
    assert state.state == "unknown"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.entry_id not in hass.data.get(DOMAIN, {})


@pytest.mark.asyncio
async def test_tunnel_config_flow_schema_is_serializable(hass, enable_custom_integrations):
    """The tunnel form schema must serialize through Home Assistant's field codec."""
    import probatio
    from homeassistant.helpers import config_validation as cv

    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert flow["type"] == "form"
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"mode": "tunnel"}
    )
    assert flow["type"] == "form"
    probatio.to_field_list(flow["data_schema"], custom_serializer=cv.custom_serializer)


@pytest.mark.asyncio
async def test_tunnel_config_flow_rejects_invalid_status_url(hass, enable_custom_integrations):
    """Invalid URLs are rejected in the flow without putting callables in its schema."""
    flow = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"mode": "tunnel"}
    )
    flow = await hass.config_entries.flow.async_configure(
        flow["flow_id"],
        {
            "status_url": "file:///etc/passwd",
            "poll_interval": 60,
            "http_timeout": 10,
        },
    )
    assert flow["type"] == "form"
    assert flow["errors"]["status_url"] == "invalid_status_url"
