import importlib.util
import json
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
    const.DEFAULT_SSH_PORT = 22
    const.DEFAULT_SSH_USERNAME = "root"
    sys.modules[f"{PACKAGE}.const"] = const

    normalize = types.ModuleType(f"{PACKAGE}.normalize")

    def normalize_status(value):
        return value

    normalize.normalize_status = normalize_status
    sys.modules[f"{PACKAGE}.normalize"] = normalize

    path = ROOT / "custom_components" / "zvertbotvps" / "ssh.py"
    spec = importlib.util.spec_from_file_location(f"{PACKAGE}.ssh", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"{PACKAGE}.ssh"] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def load_keygen_module():
    path = ROOT / "custom_components" / "zvertbotvps" / "keygen.py"
    spec = importlib.util.spec_from_file_location(f"{PACKAGE}.keygen", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"{PACKAGE}.keygen"] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_ssh_command_uses_vps_status_endpoint():
    module = load_module()

    client = module.SSHStatusClient(
        "192.0.2.1",
        "root",
        "/root/.ssh/vps_key",
        2222,
    )

    command = client._ssh_command()

    assert command[0].endswith("/ssh")
    assert command[1:4] == ["-F", "/dev/null", "-i"]
    assert command[4] == "/root/.ssh/vps_key"
    assert command[5:8] == ["-p", "2222", "-o"]
    assert "root@192.0.2.1" in command
    assert command[-2] == "root@192.0.2.1"
    assert command[-1].startswith("curl --fail --silent")
    assert "--max-filesize 1048576" in command[-1]
    assert command[-1].endswith(
        "http://127.0.0.1:8080/vps-status.json 2>/dev/null"
    )


def test_ssh_command_disables_user_config_agent_and_forwarding():
    module = load_module()
    client = module.SSHStatusClient("example", "root", "/tmp/key")

    command = client._ssh_command()

    options = [
        command[index + 1]
        for index, value in enumerate(command[:-1])
        if value == "-o"
    ]
    assert "IdentitiesOnly=yes" in options
    assert "IdentityAgent=none" in options
    assert "ClearAllForwardings=yes" in options
    assert "PermitLocalCommand=no" in options
    assert "ProxyCommand=none" in options
    assert "ProxyJump=none" in options
    assert "ControlMaster=no" in options
    assert "ControlPath=none" in options
    assert "ControlPersist=no" in options
    assert "StrictHostKeyChecking=accept-new" in options
    assert "--" in command
    assert command.index("--") < command.index("root@example")


def test_classify_ssh_errors_by_connection_stage():
    module = load_module()
    classify = module.SSHStatusClient._classify_ssh_error

    assert classify("Could not resolve hostname vps", 255) == ("dns", "DNS_FAILED")
    assert classify("connect to host vps port 22: Connection refused", 255) == (
        "tcp_connect",
        "CONNECTION_REFUSED",
    )
    assert classify("Host key verification failed.", 255) == (
        "host_key",
        "HOST_KEY_CHANGED",
    )
    assert classify("Permission denied (publickey).", 255) == (
        "authentication",
        "AUTH_FAILED",
    )
    assert classify("kex_exchange_identification: Connection closed", 255) == (
        "ssh_handshake",
        "SSH_HANDSHAKE_FAILED",
    )


def test_read_fails_when_ssh_key_is_missing(tmp_path):
    module = load_module()

    client = module.SSHStatusClient(
        "example",
        "root",
        str(tmp_path / "missing_key"),
    )

    try:
        client.read()
    except module.SSHStatusError as err:
        assert "SSH key not found" in str(err)
    else:
        raise AssertionError("Expected SSHStatusError")


def test_read_fails_cleanly_when_openssh_is_unavailable(tmp_path, monkeypatch):
    module = load_module()
    key = tmp_path / "key"
    key.write_text("test")
    monkeypatch.setattr(module.shutil, "which", lambda _name: None)

    client = module.SSHStatusClient("example", "root", str(key))

    try:
        client.read()
    except module.SSHStatusError as err:
        assert err.code == "SSH_CLIENT_NOT_FOUND"
        assert err.stage == "local_precheck"
    else:
        raise AssertionError("Expected SSHStatusError")


def test_read_rejects_oversized_status_response(tmp_path, monkeypatch):
    module = load_module()
    key = tmp_path / "key"
    key.write_text("test")

    class Result:
        returncode = 0
        stdout = " " * (module.MAX_STATUS_RESPONSE_BYTES + 1)
        stderr = ""

    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs: Result())

    client = module.SSHStatusClient("example", "root", str(key))

    try:
        client.read()
    except module.SSHStatusResponseError as err:
        assert "exceeds" in str(err)
    else:
        raise AssertionError("Expected SSHStatusResponseError")


def test_read_parses_valid_response(tmp_path, monkeypatch):
    module = load_module()

    key = tmp_path / "key"
    key.write_text("test")

    payload = {
        "server": {"ip": "192.0.2.1"},
        "system": {},
    }

    class Result:
        returncode = 0
        stdout = json.dumps(payload)
        stderr = ""

    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs: Result())

    client = module.SSHStatusClient(
        "example",
        "root",
        str(key),
    )

    assert client.read() == payload


def test_read_logs_ssh_command_error(tmp_path, monkeypatch, caplog):
    module = load_module()

    key = tmp_path / "key"
    key.write_text("test")

    class Result:
        returncode = 255
        stdout = ""
        stderr = "Host key verification failed."

    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs: Result())

    client = module.SSHStatusClient(
        "example",
        "root",
        str(key),
    )

    with caplog.at_level("ERROR"):
        try:
            client.read()
        except module.SSHStatusError as err:
            assert "SSH request failed (HOST_KEY_CHANGED)" in str(err)
            assert "Host key verification failed." not in str(err)
        else:
            raise AssertionError("Expected SSHStatusError")

    assert "VPS SSH status request failed for root@example:22" in caplog.text
    assert "Host key verification failed." not in caplog.text
    assert "HOST_KEY_CHANGED" in caplog.text


def test_read_rejects_invalid_json(tmp_path, monkeypatch):
    module = load_module()

    key = tmp_path / "key"
    key.write_text("test")

    class Result:
        returncode = 0
        stdout = "{not-json"
        stderr = ""

    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs: Result())

    client = module.SSHStatusClient(
        "example",
        "root",
        str(key),
    )

    try:
        client.read()
    except module.SSHStatusResponseError as err:
        assert "invalid JSON" in str(err)
    else:
        raise AssertionError("Expected SSHStatusError")


def test_read_rejects_invalid_vps_payload(tmp_path, monkeypatch):
    module = load_module()

    key = tmp_path / "key"
    key.write_text("test")

    class Result:
        returncode = 0
        stdout = json.dumps({"system": {}})
        stderr = ""

    monkeypatch.setattr(module.subprocess, "run", lambda *args, **kwargs: Result())

    client = module.SSHStatusClient(
        "example",
        "root",
        str(key),
    )

    try:
        client.read()
    except module.SSHStatusResponseError as err:
        assert "invalid status response" in str(err)
    else:
        raise AssertionError("Expected SSHStatusError")


def test_read_vps_status_uses_one_client_and_closes(monkeypatch):
    module = load_module()

    calls = []

    class FakeClient:
        def __init__(self, host, username, key_path, port):
            calls.append(("init", host, username, key_path, port))

        def read(self):
            calls.append(("read",))
            return {"server": {"ip": "192.0.2.1"}}

        def close(self):
            calls.append(("close",))

    monkeypatch.setattr(module, "SSHStatusClient", FakeClient)

    result = module.read_vps_status(
        "example",
        "root",
        "/tmp/key",
        22,
    )

    assert result == {"server": {"ip": "192.0.2.1"}}
    assert calls == [
        ("init", "example", "root", "/tmp/key", 22),
        ("read",),
        ("close",),
    ]


def test_default_ssh_key_path_is_container_accessible():
    const_path = ROOT / "custom_components" / "zvertbotvps" / "const.py"
    namespace = {}
    exec(compile(const_path.read_text(), const_path, "exec"), namespace)

    assert namespace["DEFAULT_SSH_KEY_PATH"] == "/config/ssh/vps_key"


def test_generate_ssh_key_pair_creates_ed25519_key(tmp_path):
    module = load_keygen_module()

    private_key = tmp_path / "ssh" / "nested" / "zvertbot_vps"

    public_key = module.generate_ssh_key_pair(private_key)

    assert private_key.is_file()
    assert Path(f"{private_key}.pub").is_file()
    assert public_key.startswith("ssh-ed25519 ")
    assert private_key.stat().st_mode & 0o777 == 0o600


def test_generate_ssh_key_pair_cleans_partial_files_on_ssh_keygen_failure(
    tmp_path, monkeypatch
):
    module = load_keygen_module()
    private_key = tmp_path / "zvertbot_vps"
    public_key = Path(f"{private_key}.pub")

    class Result:
        returncode = 1
        stdout = ""
        stderr = "ssh-keygen failed"

    def fake_run(*args, **kwargs):
        private_key.write_text("partial", encoding="utf-8")
        public_key.write_text("partial", encoding="utf-8")
        return Result()

    monkeypatch.setattr(module.subprocess, "run", fake_run)

    try:
        module.generate_ssh_key_pair(private_key)
    except module.SSHKeyGenerationError as err:
        assert "ssh-keygen failed" in str(err)
    else:
        raise AssertionError("Expected SSHKeyGenerationError")

    assert not private_key.exists()
    assert not public_key.exists()


def test_generate_ssh_key_pair_refuses_existing_key(tmp_path):
    module = load_keygen_module()

    private_key = tmp_path / "zvertbot_vps"
    private_key.write_text("existing", encoding="utf-8")

    try:
        module.generate_ssh_key_pair(private_key)
    except module.SSHKeyGenerationError as err:
        assert "already exists" in str(err)
    else:
        raise AssertionError("Expected SSHKeyGenerationError")
