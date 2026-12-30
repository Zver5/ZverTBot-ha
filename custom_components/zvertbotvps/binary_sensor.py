from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ZverTBotCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities) -> None:
    coordinator: ZverTBotCoordinator = hass.data[DOMAIN][entry.entry_id]
    initial_services = (coordinator.data or {}).get("services", {})
    known_services = {
        name for name in initial_services if isinstance(name, str)
    } if isinstance(initial_services, dict) else set()

    entities = [VPSConnectionBinarySensor(coordinator)]
    entities.extend(
        VPSServiceBinarySensor(coordinator, name)
        for name in sorted(known_services)
    )
    async_add_entities(entities)

    def add_new_services() -> None:
        services = (coordinator.data or {}).get("services", {})
        if not isinstance(services, dict):
            return

        new_services = sorted(
            name
            for name in services
            if isinstance(name, str) and name not in known_services
        )
        if not new_services:
            return

        known_services.update(new_services)
        async_add_entities(
            [VPSServiceBinarySensor(coordinator, name) for name in new_services]
        )

    remove_listener = coordinator.async_add_listener(add_new_services)
    entry.async_on_unload(remove_listener)


class VPSConnectionBinarySensor(
    CoordinatorEntity[ZverTBotCoordinator], BinarySensorEntity
):
    """Connection diagnostics remain available when polling fails."""

    _attr_has_entity_name = True
    _attr_name = "Connection"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: ZverTBotCoordinator):
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_connection"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, coordinator.entry.entry_id)},
            "name": getattr(coordinator.entry, "title", None) or "ZverTBot VPS",
            "manufacturer": "ZverTBot",
            "model": "VPS",
        }

    @property
    def available(self) -> bool:
        """Keep the diagnostic entity visible during coordinator failures."""
        return True

    @property
    def is_on(self) -> bool | None:
        """Return unknown until the first successful or failed attempt."""
        state = self.coordinator.connection_state
        if state == "connected":
            return True
        if state in ("failed", "paused"):
            return False
        return None

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        return {
            "zvertbot_entry_id": self.coordinator.entry.entry_id,
            "zvertbot_role": "connection",
            "state": self.coordinator.connection_state,
            "mode": self.coordinator.mode,
            "last_attempt": self.coordinator.last_attempt,
            "last_success": self.coordinator.last_success,
            "last_refresh": self.coordinator.last_refresh,
            "last_failure": self.coordinator.last_failure,
            "last_error": self.coordinator.last_error,
            "last_error_stage": self.coordinator.last_error_stage,
            "last_error_code": self.coordinator.last_error_code,
            "consecutive_failures": self.coordinator.consecutive_failures,
            "next_retry": self.coordinator.next_retry,
        }


class VPSServiceBinarySensor(CoordinatorEntity[ZverTBotCoordinator], BinarySensorEntity):
    _attr_has_entity_name = True
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, coordinator, service_name: str):
        super().__init__(coordinator)
        self.service_name = service_name
        self._attr_name = f"Service {service_name}"
        self._attr_unique_id = f"{coordinator.entry.entry_id}_service_{service_name}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, coordinator.entry.entry_id)},
            "name": "ZverTBot VPS",
            "manufacturer": "ZverTBot",
            "model": "VPS",
        }

    @property
    def available(self) -> bool:
        return (
            super().available
            and self.service_name in (self.coordinator.data or {}).get("services", {})
        )

    @property
    def is_on(self) -> bool | None:
        value = self.coordinator.service(self.service_name).get("status")
        if isinstance(value, bool):
            return value
        if isinstance(value, int):
            return value == 1 if value in (0, 1) else None

        status = str(value).strip().lower() if value is not None else ""
        if status in {"1", "active", "running", "up", "online"}:
            return True
        if status in {"0", "inactive", "stopped", "down", "offline", "failed", "error", "disabled"}:
            return False
        return None

    @property
    def extra_state_attributes(self):
        return {"uptime": self.coordinator.service(self.service_name).get("uptime")}
