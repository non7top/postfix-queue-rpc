from postfix_queue_rpc.settings import Settings


def test_settings_load_defaults_and_token_file(tmp_path, monkeypatch):
    token_file = tmp_path / "rpc.token"
    token_file.write_text("file-secret\n")

    monkeypatch.setenv("POSTFIX_EXEC", "docker exec -i mailu-smtp-1")
    monkeypatch.setenv("POSTFIX_QUEUE_PORT", "9010")
    monkeypatch.setenv("POSTFIX_QUEUE_UNIX_SOCKET", "/run/postfix-queue-rpc/rpc.sock")
    monkeypatch.setenv("POSTFIX_QUEUE_TOKEN_FILE", str(token_file))
    monkeypatch.setenv("POSTFIX_QUEUE_TIMEOUT", "30")

    s = Settings.load()
    assert s.host == "127.0.0.1"
    assert s.port == 9010
    assert s.unix_socket == "/run/postfix-queue-rpc/rpc.sock"
    assert s.exec_prefix == ("docker", "exec", "-i", "mailu-smtp-1")
    assert s.auth_token == "file-secret"
    assert s.timeout == 30.0
