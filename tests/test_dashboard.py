from pathlib import Path


ROOT = Path(__file__).parents[1]
INTEGRATION = ROOT / "custom_components" / "zvertbotvps"


def test_dashboard_uses_assigned_awg_ip_not_public_endpoint():
    panel = (INTEGRATION / "static" / "zvertbot-panel-v4.js").read_text(
        encoding="utf-8"
    )

    assert 'client.ip || client.allowed_ip || "—"' in panel
    assert 'client.last_ip || client.endpoint || "—"' in panel
    assert 'this._clients(awgClients, "awg")' in panel
    assert '"Внутренний IP"' in panel
    assert '"<th>Внешний IP</th>"' in panel


def test_dashboard_renders_naiveproxy_clients_from_dedicated_sensor():
    panel = (INTEGRATION / "static" / "zvertbot-panel-v4.js").read_text(
        encoding="utf-8"
    )

    assert 'naiveproxy: findByRole("sensor", "naiveproxy_clients")' in panel
    assert 'server.naiveproxy?.attributes?.clients || []' in panel
    assert '<h2>NaiveProxy — клиенты</h2>' in panel
    assert 'this._clients(naiveproxyClients, "naiveproxy")' in panel


def test_only_v4_dashboard_is_registered_and_legacy_asset_is_removed():
    setup = (INTEGRATION / "__init__.py").read_text(encoding="utf-8")

    assert "zvertbot-panel-v4.js" in setup
    assert "zvertbot-panel.js" not in setup
    assert not (INTEGRATION / "static" / "zvertbot-panel.js").exists()


def test_readme_uses_default_panel_screenshot_and_documents_v4_only():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert "docs/images/defaultpanel.png" in readme
    assert "custom:zvertbot-vps-panel-v4" in readme
    assert "V3" not in readme
    assert "v3" not in readme
