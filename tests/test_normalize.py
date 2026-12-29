import importlib.util
from pathlib import Path

_MODULE_PATH = Path(__file__).parents[1] / "custom_components" / "zvertbotvps" / "normalize.py"
_SPEC = importlib.util.spec_from_file_location("zvertbotvps_normalize", _MODULE_PATH)
_MODULE = importlib.util.module_from_spec(_SPEC)
assert _SPEC.loader is not None
_SPEC.loader.exec_module(_MODULE)
normalize_status = _MODULE.normalize_status


def test_normalize_status_uses_awg_clients_as_peers_when_peers_missing():
    raw = {
        "server": {"ip": "31.77.218.240"},
        "awg": {
            "clients": [
                {
                    "name": "Valya",
                    "ip": "10.66.66.4",
                    "online": False,
                    "total": "68.70 GB",
                }
            ],
        },
        "xray": {"clients": []},
    }

    data = normalize_status(raw)

    assert data["awg"]["peers"][0]["name"] == "Valya"
    assert data["awg"]["clients"][0]["name"] == "Valya"
    assert data["xray"]["clients"] == []


def test_normalize_status_preserves_awg_peer_fields_and_enriches_client():
    raw = {
        "server": {"ip": "31.77.218.240"},
        "awg": {
            "clients": [
                {
                    "name": "Valya",
                    "ip": "10.66.66.4",
                    "total": "68.70 GB",
                    "online": True,
                    "last_ip": "192.0.2.10",
                }
            ],
            "peers": [
                {
                    "ip": "10.66.66.4",
                    "endpoint": "192.0.2.10:443",
                }
            ],
        },
        "xray": {"clients": []},
    }

    data = normalize_status(raw)

    peer = data["awg"]["peers"][0]
    assert peer["name"] == "Valya"
    assert peer["total"] == "68.70 GB"
    assert peer["online"] is True
    assert peer["endpoint"] == "192.0.2.10:443"


def test_normalize_status_preserves_hysteria_client_collection_and_fields():
    raw = {
        "server": {"ip": "192.0.2.1"},
        "hysteria": {
            "clients": [
                {
                    "name": "hysteria",
                    "ip": "",
                    "last_ip": "192.0.2.20",
                    "online": False,
                    "hs": "offline",
                    "last_seen": "2026-12-11T09:35:07.858515",
                    "total": "1.53 MB",
                    "total_bytes": 1603005,
                    "online_devices": 0,
                    "geoip": {},
                }
            ]
        },
    }

    data = normalize_status(raw)
    client = data["hysteria"]["clients"][0]

    assert client["name"] == "hysteria"
    assert client["last_ip"] == "192.0.2.20"
    assert client["online"] is False
    assert client["total_bytes"] == 1603005
    assert client["online_devices"] == 0
    assert client["geoip"] == {}


def test_normalize_status_preserves_updated_at_without_legacy_aliases():
    raw = {
        "server": {"ip": "192.0.2.1"},
        "updated_at": "2026-09-12T10:00:00+03:00",
    }

    data = normalize_status(raw)

    assert data["updated_at"] == "2026-09-12T10:00:00+03:00"
    assert "vps_stats_last_check" not in data
    assert "check_timestamp" not in data


def test_normalize_status_preserves_safe_naiveproxy_user_names():
    data = normalize_status({
        "naiveproxy": {
            "port": 443,
            "tls": True,
            "status": 1,
            "users_count": 2,
            "users": ["alice", "bob_2"],
            "traffic_supported": False,
        }
    })

    assert data["naiveproxy"]["users"] == [
        {"name": "alice"},
        {"name": "bob_2"},
    ]
    assert data["naiveproxy"]["port"] == 443
    assert data["naiveproxy"]["tls"] is True
    assert data["naiveproxy"]["traffic_supported"] is False


def test_normalize_status_accepts_normalized_user_names_without_extra_fields():
    data = normalize_status({
        "naiveproxy": {
            "users": [
                "alice",
                None,
                {"name": "bob", "password": "must-not-leak"},
                {"password": "must-not-leak"},
            ],
            "password": "must-not-leak",
        }
    })

    assert data["naiveproxy"]["users"] == [
        {"name": "alice"},
        {"name": "bob"},
    ]
    assert "password" not in str(data["naiveproxy"])


def test_normalize_status_handles_malformed_naiveproxy_users_collection():
    string_users = normalize_status({"naiveproxy": {"users": "alice"}})
    numeric_users = normalize_status({"naiveproxy": {"users": 42}})
    assert string_users["naiveproxy"]["users"] == []
    assert numeric_users["naiveproxy"]["users"] == []


def test_normalize_status_is_idempotent_for_naiveproxy_users():
    raw = {
        "server": {"ip": "192.0.2.1"},
        "naiveproxy": {
            "users": ["NaiveProxy", "Tes2453"],
            "password": "must-not-leak",
        },
    }

    once = normalize_status(raw)
    twice = normalize_status(once)

    expected = [{"name": "NaiveProxy"}, {"name": "Tes2453"}]
    assert once["naiveproxy"]["users"] == expected
    assert twice["naiveproxy"]["users"] == expected
    assert "password" not in str(twice["naiveproxy"])


def test_normalize_status_preserves_naiveproxy_per_client_activity():
    clients = [
        {
            "name": "alice",
            "online": True,
            "hs": "active",
            "ip": "192.0.2.10",
            "last_ip": "192.0.2.10",
            "last_seen": "2026-12-22 15:30:00",
            "geoip": {"country": "DE", "city": "Frankfurt"},
        },
        {
            "name": "bob",
            "online": False,
            "hs": "offline",
            "ip": "",
            "last_ip": "198.51.100.20",
            "last_seen": "2026-12-22 14:10:00",
            "geoip": {"country": "US", "city": "Chicago"},
        },
    ]
    raw = {
        "naiveproxy": {
            "port": 443,
            "tls": True,
            "status": 1,
            "users_count": 2,
            "users": ["alice", "bob"],
            "clients": clients,
            "activity_mode": "recent_request_5m",
            "traffic_supported": False,
        }
    }

    data = normalize_status(raw)
    naive = data["naiveproxy"]

    assert naive["clients"] == clients
    assert naive["clients"][0]["last_ip"] == "192.0.2.10"
    assert naive["clients"][0]["last_seen"] == "2026-12-22 15:30:00"
    assert naive["clients"][0]["geoip"]["city"] == "Frankfurt"
    assert naive["clients"][1]["online"] is False
    assert naive["activity_mode"] == "recent_request_5m"
    assert naive["traffic_supported"] is False


def test_normalize_status_prefers_valid_naiveproxy_users_count():
    data = normalize_status({
        "naiveproxy": {
            "users_count": 7,
            "users": ["alice", "bob"],
            "clients": [{"name": "alice"}],
        }
    })

    assert data["naiveproxy"]["users_count"] == 7


def test_normalize_status_derives_naiveproxy_count_from_user_list():
    data = normalize_status({
        "naiveproxy": {
            "users": ["alice", {"name": "bob"}, {"password": "discard"}],
        }
    })

    assert data["naiveproxy"]["users_count"] == 2


def test_normalize_status_keeps_missing_or_invalid_naiveproxy_count_unknown():
    missing = normalize_status({"naiveproxy": {}})
    invalid = normalize_status({
        "naiveproxy": {"users_count": -1, "users": "not-a-list"}
    })
    boolean = normalize_status({"naiveproxy": {"users_count": True}})

    assert missing["naiveproxy"]["users_count"] is None
    assert invalid["naiveproxy"]["users_count"] is None
    assert boolean["naiveproxy"]["users_count"] is None


def test_normalize_status_prefers_valid_naiveproxy_users_count():
    data = normalize_status({
        "naiveproxy": {
            "users_count": 7,
            "users": ["alice", "bob"],
            "clients": [{"name": "alice"}],
        }
    })
    assert data["naiveproxy"]["users_count"] == 7


def test_normalize_status_derives_naiveproxy_count_from_user_list():
    data = normalize_status({
        "naiveproxy": {
            "users": ["alice", {"name": "bob"}, {"password": "discard"}],
        }
    })
    assert data["naiveproxy"]["users_count"] == 2


def test_normalize_status_keeps_missing_or_invalid_naiveproxy_count_unknown():
    missing = normalize_status({"naiveproxy": {}})
    invalid = normalize_status({
        "naiveproxy": {"users_count": -1, "users": "not-a-list"}
    })
    boolean = normalize_status({"naiveproxy": {"users_count": True}})
    assert missing["naiveproxy"]["users_count"] is None
    assert invalid["naiveproxy"]["users_count"] is None
    assert boolean["naiveproxy"]["users_count"] is None
