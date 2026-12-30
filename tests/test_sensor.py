import importlib.util
import sys
import types
from pathlib import Path


def load_sensor_module():
    package_name = "custom_components.zvertbotvps"

    package = types.ModuleType(package_name)
    package.__path__ = [
        str(Path(__file__).parents[1] / "custom_components" / "zvertbotvps")
    ]
    sys.modules[package_name] = package

    sensor = types.ModuleType("homeassistant.components.sensor")

    class SensorEntity:
        pass

    class SensorDeviceClass:
        TIMESTAMP = "timestamp"

    sensor.SensorEntity = SensorEntity
    sensor.SensorDeviceClass = SensorDeviceClass

    config_entries = types.ModuleType("homeassistant.config_entries")
    config_entries.ConfigEntry = type("ConfigEntry", (), {})

    core = types.ModuleType("homeassistant.core")
    core.HomeAssistant = type("HomeAssistant", (), {})

    const = types.ModuleType("homeassistant.const")
    const.PERCENTAGE = "%"

    update_coordinator = types.ModuleType(
        "homeassistant.helpers.update_coordinator"
    )

    class CoordinatorEntity:
        def __class_getitem__(cls, item):
            return cls

        def __init__(self, coordinator=None):
            self.coordinator = coordinator

    update_coordinator.CoordinatorEntity = CoordinatorEntity

    entity_registry = types.ModuleType(
        "homeassistant.helpers.entity_registry"
    )

    class EntityRegistry:
        entities = {}

        def async_remove(self, entity_id):
            pass

    entity_registry.async_get = lambda hass: EntityRegistry()

    dt = types.ModuleType("homeassistant.util.dt")

    homeassistant = types.ModuleType("homeassistant")
    components = types.ModuleType("homeassistant.components")
    helpers = types.ModuleType("homeassistant.helpers")
    util = types.ModuleType("homeassistant.util")

    homeassistant.components = components
    homeassistant.config_entries = config_entries
    homeassistant.const = const
    homeassistant.core = core
    homeassistant.helpers = helpers
    homeassistant.util = util

    sys.modules.update(
        {
            "homeassistant": homeassistant,
            "homeassistant.components": components,
            "homeassistant.components.sensor": sensor,
            "homeassistant.config_entries": config_entries,
            "homeassistant.const": const,
            "homeassistant.core": core,
            "homeassistant.helpers": helpers,
            "homeassistant.helpers.update_coordinator": update_coordinator,
            "homeassistant.helpers.entity_registry": entity_registry,
            "homeassistant.util": util,
            "homeassistant.util.dt": dt,
        }
    )

    const_module = types.ModuleType(f"{package_name}.const")
    const_module.DOMAIN = "zvertbotvps"
    sys.modules[f"{package_name}.const"] = const_module

    coordinator_module = types.ModuleType(f"{package_name}.coordinator")

    class ZverTBotCoordinator:
        pass

    coordinator_module.ZverTBotCoordinator = ZverTBotCoordinator
    sys.modules[f"{package_name}.coordinator"] = coordinator_module

    module_name = f"{package_name}.sensor"
    path = (
        Path(__file__).parents[1]
        / "custom_components"
        / "zvertbotvps"
        / "sensor.py"
    )
    spec = importlib.util.spec_from_file_location(
        module_name,
        path,
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_all_stats_attributes_exclude_large_duplicate_collections():
    module = load_sensor_module()

    class Coordinator:
        server_ip = "192.0.2.1"
        mode = "tunnel"
        data = {
            "server": {"ip": "192.0.2.1"},
            "system": {},
            "services": {},
            "backup": {},
            "fail2ban": {},
            "connections": [
                {"source": "10.0.0.1", "destination": "example:443"}
                for _ in range(100)
            ],
            "naiveproxy": {
                "port": 8443,
                "tls": True,
                "status": 1,
                "users": [{"name": "alice"}],
                "clients": [{"name": "alice", "online": True}],
            },
            "awg": {
                "clients": [{"name": "Valya", "ip": "10.66.66.4", "total": "68.70 GB"}],
            },
            "xray": {
                "clients": [{"name": "Test", "total": "1 GB"}],
            },
            "hysteria": {
                "clients": [{"name": "hysteria", "total_bytes": 1603005}],
            },
            "awg_clients": [{"name": "Valya", "total": "68.70 GB"}],
            "xray_clients": [{"name": "Test", "total": "1 GB"}],
            "updated_at": "2026-09-12T10:00:00+03:00",
        }

    sensor = object.__new__(module.VPSAllStatsSensor)
    sensor.coordinator = Coordinator()

    attrs = sensor.extra_state_attributes

    assert attrs["server_ip"] == "192.0.2.1"
    assert attrs["updated_at"] == "2026-09-12T10:00:00+03:00"
    assert "peers" not in attrs
    assert "xray_clients" not in attrs
    assert "awg_clients" not in attrs
    assert "awg" not in attrs
    assert "xray" not in attrs
    assert "hysteria" not in attrs
    assert attrs["naiveproxy"] == {"port": 8443, "tls": True, "status": 1}
    assert "users" not in attrs["naiveproxy"]
    assert "clients" not in attrs["naiveproxy"]
    assert "connections" not in attrs



def test_client_collections_are_exposed_by_aggregate_sensors():
    module = load_sensor_module()

    class Coordinator:
        data = {
            "awg": {
                "clients": [
                    {"name": "Valya", "ip": "10.66.66.4", "total": "68.70 GB"}
                ]
            },
            "xray": {
                "clients": [
                    {"name": "Test", "ip": "192.0.2.10", "total": "1 GB"}
                ]
            },
            "hysteria": {
                "clients": [
                    {"name": "hysteria", "total_bytes": 1603005, "online_devices": 0}
                ]
            },
        }

        def clients(self, kind):
            return self.data.get(kind, {}).get("clients", [])

    awg = object.__new__(module.VPSAWGClientsSensor)
    awg.coordinator = Coordinator()

    xray = object.__new__(module.VPSXrayClientsSensor)
    xray.coordinator = Coordinator()

    hysteria = object.__new__(module.VPSHysteriaClientsSensor)
    hysteria.coordinator = Coordinator()

    assert awg.native_value == 1
    assert awg.extra_state_attributes["clients"][0]["name"] == "Valya"
    assert xray.native_value == 1
    assert xray.extra_state_attributes["clients"][0]["name"] == "Test"
    assert hysteria.native_value == 1
    hysteria_client = hysteria.extra_state_attributes["clients"][0]
    assert hysteria_client["total_bytes"] == 1603005
    assert hysteria_client["online_devices"] == 0


def test_ssh_key_sensor_attributes_use_cached_key_info():
    module = load_sensor_module()

    class Entry:
        entry_id = "test-entry"

    class Coordinator:
        entry = Entry()
        mode = "ssh"
        settings = {
            "key_path": "/config/ssh/vps_key",
            "host": "192.0.2.10",
            "username": "root",
        }
        connection_port = 22
        status_url = "http://192.0.2.10:8085"

    sensor = object.__new__(module.VPSSSHKeySensor)
    sensor.coordinator = Coordinator()
    sensor._key_info = {
        "key_status": "найден",
        "fingerprint": "SHA256:test",
        "modified": "06.10.2026 15:00",
        "permissions": "0o600",
    }

    attributes = sensor.extra_state_attributes

    assert attributes["key_status"] == "найден"
    assert attributes["fingerprint"] == "SHA256:test"
    assert attributes["modified"] == "06.10.2026 15:00"
    assert attributes["permissions"] == "0o600"
    assert attributes["path"] == "/config/ssh/vps_key"
    assert attributes["host"] == "192.0.2.10"
    assert attributes["username"] == "root"


def test_ssh_key_info_reads_key_metadata_outside_sensor_properties(tmp_path):
    module = load_sensor_module()

    key = tmp_path / "vps_key"
    key.write_text("dummy-private-key", encoding="utf-8")
    key.chmod(0o600)

    info = module._read_ssh_key_info(key)

    assert info["key_status"] == "найден"
    assert info["fingerprint"] is None
    assert info["permissions"] == "0o600"
    assert info["modified"] is not None


def test_ssh_key_sensor_attributes_do_not_access_filesystem():
    from unittest.mock import PropertyMock, patch

    module = load_sensor_module()

    class Entry:
        entry_id = "test-entry"

    class Coordinator:
        entry = Entry()
        mode = "ssh"
        settings = {
            "key_path": "/config/ssh/vps_key",
            "host": "192.0.2.10",
            "username": "root",
        }
        connection_port = 22
        status_url = "http://192.0.2.10:8085"

    sensor = object.__new__(module.VPSSSHKeySensor)
    sensor.coordinator = Coordinator()
    sensor._key_info = {
        "key_status": "найден",
        "fingerprint": "SHA256:test",
        "modified": "06.10.2026 15:00",
        "permissions": "0o600",
    }

    with patch.object(
        module.VPSSSHKeySensor,
        "_key_path",
        new_callable=PropertyMock,
        return_value=Path("/this/path/must/not/be/accessed"),
    ):
        attributes = sensor.extra_state_attributes

    assert attributes["key_status"] == "найден"
    assert attributes["fingerprint"] == "SHA256:test"
    assert attributes["path"] == "/this/path/must/not/be/accessed"


def test_naiveproxy_sensor_exposes_users_and_service_metadata_without_secrets():
    module = load_sensor_module()

    class Entry:
        entry_id = "test-entry"

    class Coordinator:
        entry = Entry()
        data = {
            "naiveproxy": {
                "port": 443,
                "tls": True,
                "status": 1,
                "users": [{"name": "alice"}, {"name": "bob"}],
                "clients": [
                    {"name": "alice", "online": True, "geoip": {"city": "Helsinki"}}
                ],
                "traffic_supported": False,
            }
        }

    sensor = object.__new__(module.VPSNaiveProxyClientsSensor)
    sensor.coordinator = Coordinator()

    assert sensor.native_value == 2
    attrs = sensor.extra_state_attributes
    assert attrs["users"] == [{"name": "alice"}, {"name": "bob"}]
    assert attrs["clients"] == [
        {"name": "alice", "online": True, "geoip": {"city": "Helsinki"}}
    ]
    assert attrs["zvertbot_entry_id"] == "test-entry"
    assert attrs["zvertbot_role"] == "naiveproxy_clients"
    assert attrs["port"] == 443
    assert attrs["tls"] is True
    assert attrs["status"] == 1
    assert attrs["traffic_supported"] is False
    assert "password" not in str(attrs).lower()


def test_naiveproxy_sensor_prefers_authoritative_users_count():
    module = load_sensor_module()

    class Coordinator:
        data = {
            "naiveproxy": {
                "users_count": 5,
                "users": [{"name": "alice"}, {"name": "bob"}],
            }
        }

    sensor = object.__new__(module.VPSNaiveProxyClientsSensor)
    sensor.coordinator = Coordinator()
    assert sensor.native_value == 5


def test_naiveproxy_sensor_returns_unknown_when_count_is_unavailable():
    module = load_sensor_module()

    class Coordinator:
        data = {"naiveproxy": {"users_count": None, "users": []}}

    sensor = object.__new__(module.VPSNaiveProxyClientsSensor)
    sensor.coordinator = Coordinator()
    assert sensor.native_value is None



def test_parse_bytes_rejects_malformed_and_non_finite_values():
    module = load_sensor_module()

    for value in ("1..5 GB", "1.2.3 MB", "NaN GB", "inf MB", "-1 GB", True):
        assert module._parse_bytes(value) is None


def test_parse_bytes_accepts_valid_decimal_values_and_units():
    module = load_sensor_module()

    assert module._parse_bytes("1.5 GB") == 1.5 * 1024**3
    assert module._parse_bytes("1,5 MB") == 1.5 * 1024**2
    assert module._parse_bytes(".5 KiB") == 0.5 * 1024
    assert module._parse_bytes(1024) == 1024.0
