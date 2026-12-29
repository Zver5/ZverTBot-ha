from __future__ import annotations

from copy import deepcopy
from typing import Any


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _list(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, dict)]


def normalize_status(raw: dict[str, Any]) -> dict[str, Any]:
    """Normalize the VPS status payload while preserving its public contract."""
    data = deepcopy(raw)
    data["server"] = _dict(data.get("server"))
    data["system"] = _dict(data.get("system"))
    data["services"] = _dict(data.get("services"))
    data["backup"] = _dict(data.get("backup"))
    data["fail2ban"] = _dict(data.get("fail2ban"))
    data["connections"] = _list(data.get("connections"))

    awg = _dict(data.get("awg"))
    xray = _dict(data.get("xray"))
    hysteria = _dict(data.get("hysteria"))
    naiveproxy_raw = _dict(data.get("naiveproxy"))
    naiveproxy = {
        key: naiveproxy_raw[key]
        for key in (
            "port",
            "tls",
            "status",
            "users_count",
            "users",
            "clients",
            "activity_mode",
            "traffic_supported",
        )
        if key in naiveproxy_raw
    }

    # Accept the transitional flat form as well.
    if not awg and isinstance(data.get("awg_clients"), list):
        awg = {"clients": data["awg_clients"]}
    if not xray and isinstance(data.get("xray_clients"), list):
        xray = {"clients": data["xray_clients"]}
    if not hysteria and isinstance(data.get("hysteria_clients"), list):
        hysteria = {"clients": data["hysteria_clients"]}

    awg["clients"] = _list(awg.get("clients"))
    xray["clients"] = _list(xray.get("clients"))
    hysteria["clients"] = _list(hysteria.get("clients"))
    naiveproxy["clients"] = _list(naiveproxy.get("clients"))
    naiveproxy_users = naiveproxy.get("users", [])
    if not isinstance(naiveproxy_users, list):
        naiveproxy_users = []

    safe_users = []
    for user in naiveproxy_users:
        if isinstance(user, str) and user:
            safe_users.append({"name": user})
        elif isinstance(user, dict):
            name = user.get("name")
            if isinstance(name, str) and name:
                safe_users.append({"name": name})
    naiveproxy["users"] = safe_users

    raw_users_count = naiveproxy_raw.get("users_count")
    if "users_count" in naiveproxy_raw:
        naiveproxy["users_count"] = (
            raw_users_count
            if (
                isinstance(raw_users_count, int)
                and not isinstance(raw_users_count, bool)
                and raw_users_count >= 0
            )
            else None
        )
    elif isinstance(naiveproxy_raw.get("users"), list):
        naiveproxy["users_count"] = len(safe_users)
    else:
        naiveproxy["users_count"] = None

    # The dashboard expects `peers` to contain the complete AWG client
    # presentation data. Some payloads provide peers and the enriched client
    # registry separately, so merge the two collections by IP/name instead of
    # choosing one and silently dropping fields such as online/last_ip/GeoIP.
    raw_peers = _list(awg.get("peers"))
    clients = awg["clients"]
    client_by_ip = {str(item.get("ip")): item for item in clients if item.get("ip")}
    client_by_name = {str(item.get("name")): item for item in clients if item.get("name")}

    peers = []
    for peer in raw_peers or clients:
        enriched = dict(peer)
        match = client_by_ip.get(str(peer.get("ip"))) if peer.get("ip") else None
        if match is None and peer.get("name"):
            match = client_by_name.get(str(peer.get("name")))
        if match:
            merged = dict(match)
            merged.update(enriched)
            enriched = merged
        peers.append(enriched)

    awg["peers"] = peers

    data["awg"] = awg
    data["xray"] = xray
    data["hysteria"] = hysteria
    data["naiveproxy"] = naiveproxy

    return data
