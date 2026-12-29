from __future__ import annotations

import asyncio
import importlib.util
import sys
import types
from pathlib import Path


ROOT = Path(__file__).parents[1]
PACKAGE = "custom_components.zvertbotvps"


def load_module():
    package = types.ModuleType(PACKAGE)
    package.__path__ = [str(ROOT / "custom_components" / "zvertbotvps")]
    sys.modules[PACKAGE] = package

    const = types.ModuleType(f"{PACKAGE}.const")
    const.DOMAIN = "zvertbotvps"
    sys.modules[f"{PACKAGE}.const"] = const

    coordinator_module = types.ModuleType(f"{PACKAGE}.coordinator")

    class ZverTBotCoordinator:
        pass

    coordinator_module.ZverTBotCoordinator = ZverTBotCoordinator
    sys.modules[f"{PACKAGE}.coordinator"] = coordinator_module

    binary_sensor = types.ModuleType("homeassistant.components.binary_sensor")

    class BinarySensorDeviceClass:
        CONNECTIVITY = "connectivity"
        RUNNING = "running"

    class BinarySensorEntity:
        pass

    binary_sensor.BinarySensorDeviceClass = BinarySensorDeviceClass
    binary_sensor.BinarySensorEntity = BinarySensorEntity

    config_entries = types.ModuleType("homeassistant.config_entries")
    config_entries.ConfigEntry = object

    core = types.ModuleType("homeassistant.core")
    core.HomeAssistant = object

    update_coordinator = types.ModuleType(
        "homeassistant.helpers.update_coordinator"
    )

    class CoordinatorEntity:
        @classmethod
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator):
            self.coordinator = coordinator

        @property
        def available(self):
            return self.coordinator.last_update_success

    update_coordinator.CoordinatorEntity = CoordinatorEntity

    homeassistant = types.ModuleType("homeassistant")
    components = types.ModuleType("homeassistant.components")
    helpers = types.ModuleType("homeassistant.helpers")

    sys.modules.update(
        {
            "homeassistant": homeassistant,
            "homeassistant.components": components,
            "homeassistant.components.binary_sensor": binary_sensor,
            "homeassistant.config_entries": config_entries,
            "homeassistant.core": core,
            "homeassistant.helpers": helpers,
            "homeassistant.helpers.update_coordinator": update_coordinator,
        }
    )

    path = ROOT / "custom_components" / "zvertbotvps" / "binary_sensor.py"
    spec = importlib.util.spec_from_file_location(
        f"{PACKAGE}.binary_sensor",
        path,
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"{PACKAGE}.binary_sensor"] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def make_coordinator(module, state="connected", services=None):
    class Entry:
        entry_id = "test-entry"

    class Coordinator(module.ZverTBotCoordinator):
        entry = Entry()
        mode = "ssh"
        connection_state = state
        last_attempt = "2026-09-16T20:01:00+00:00"
        last_success = "2026-09-16T20:00:00+00:00"
        last_refresh = "2026-09-16T20:00:00+00:00"
        last_failure = "2026-09-16T20:02:00+00:00" if state != "connected" else None
        last_error = "tcp_connect (TCP_CONNECT_FAILED)" if state != "connected" else None
        last_error_stage = "tcp_connect" if state != "connected" else None
        last_error_code = "TCP_CONNECT_FAILED" if state != "connected" else None
        consecutive_failures = 3 if state != "connected" else 0
        next_retry = (
            "2026-09-16T20:10:00+00:00" if state == "paused" else None
        )
        last_update_success = True

        def __init__(self):
            self.data = {"services": services or {}}
            self.listeners = []

        def async_add_listener(self, listener):
            self.listeners.append(listener)

            def remove_listener():
                self.listeners.remove(listener)

            return remove_listener

        def service(self, name):
            return self.data.get("services", {}).get(name, {})

        def notify(self):
            for listener in tuple(self.listeners):
                listener()

    return Coordinator()


def test_connection_binary_sensor_is_on_only_when_connected():
    module = load_module()

    connected = module.VPSConnectionBinarySensor(
        make_coordinator(module, "connected")
    )
    failed = module.VPSConnectionBinarySensor(
        make_coordinator(module, "failed")
    )
    paused = module.VPSConnectionBinarySensor(
        make_coordinator(module, "paused")
    )
    unknown = module.VPSConnectionBinarySensor(
        make_coordinator(module, "unknown")
    )

    assert connected.is_on is True
    assert failed.is_on is False
    assert paused.is_on is False
    assert unknown.is_on is None


def test_connection_binary_sensor_stays_available_during_failures():
    module = load_module()

    for state in ("unknown", "connected", "failed", "paused"):
        sensor = module.VPSConnectionBinarySensor(make_coordinator(module, state))
        assert sensor.available is True


def test_connection_binary_sensor_exposes_safe_diagnostics():
    module = load_module()

    sensor = module.VPSConnectionBinarySensor(
        make_coordinator(module, "paused")
    )

    assert sensor.extra_state_attributes == {
        "zvertbot_entry_id": "test-entry",
        "zvertbot_role": "connection",
        "state": "paused",
        "mode": "ssh",
        "last_attempt": "2026-09-16T20:01:00+00:00",
        "last_success": "2026-09-16T20:00:00+00:00",
        "last_refresh": "2026-09-16T20:00:00+00:00",
        "last_failure": "2026-09-16T20:02:00+00:00",
        "last_error": "tcp_connect (TCP_CONNECT_FAILED)",
        "last_error_stage": "tcp_connect",
        "last_error_code": "TCP_CONNECT_FAILED",
        "consecutive_failures": 3,
        "next_retry": "2026-09-16T20:10:00+00:00",
    }


def test_connection_binary_sensor_has_stable_identity():
    module = load_module()

    sensor = module.VPSConnectionBinarySensor(
        make_coordinator(module, "connected")
    )

    assert sensor._attr_unique_id == "test-entry_connection"
    assert sensor._attr_name == "Connection"
    assert sensor._attr_device_class == "connectivity"


def test_setup_adds_initial_services_and_later_services_once():
    module = load_module()
    coordinator = make_coordinator(
        module,
        services={"ssh": {"status": "active"}, "xray": {"status": "active"}},
    )

    class Entry:
        entry_id = "test-entry"

        def async_on_unload(self, callback):
            self.unload_callback = callback

    entry = Entry()

    class Hass:
        data = {"zvertbotvps": {"test-entry": coordinator}}

    added_batches = []
    asyncio.run(
        module.async_setup_entry(
            Hass(),
            entry,
            lambda entities: added_batches.append(entities),
        )
    )

    assert len(added_batches) == 1
    assert [
        entity.service_name
        for entity in added_batches[0]
        if isinstance(entity, module.VPSServiceBinarySensor)
    ] == ["ssh", "xray"]

    coordinator.data["services"]["naiveproxy"] = {"status": "active"}
    coordinator.notify()
    coordinator.notify()

    assert len(added_batches) == 2
    new_entities = added_batches[1]
    assert len(new_entities) == 1
    assert new_entities[0].service_name == "naiveproxy"
    assert new_entities[0]._attr_unique_id == "test-entry_service_naiveproxy"

    entry.unload_callback()
    assert coordinator.listeners == []


def test_service_sensor_becomes_unavailable_when_service_disappears():
    module = load_module()
    coordinator = make_coordinator(
        module,
        services={"xray": {"status": "active"}},
    )
    sensor = module.VPSServiceBinarySensor(coordinator, "xray")

    assert sensor.available is True
    coordinator.data["services"] = {}
    assert sensor.available is False


def test_service_binary_sensor_distinguishes_known_and_unknown_statuses():
    module = load_module()

    class Coordinator:
        def __init__(self, status):
            self.status = status

        def service(self, name):
            return {"status": self.status}

    expected = {
        "active": True,
        "running": True,
        "1": True,
        1: True,
        "inactive": False,
        "stopped": False,
        "0": False,
        0: False,
        "maintenance": None,
        "starting": None,
        None: None,
    }
    for status, state in expected.items():
        sensor = object.__new__(module.VPSServiceBinarySensor)
        sensor.coordinator = Coordinator(status)
        sensor.service_name = "nginx"
        assert sensor.is_on is state, status
