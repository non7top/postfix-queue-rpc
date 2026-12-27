import json
import subprocess

import pytest

from postfix_queue_rpc.queue import PostfixQueue, QueueError, validate_queue_ids


def test_validate_queue_ids_accepts_alphanumeric_and_dedups():
    assert validate_queue_ids(["4Zabc123", "Q1", "4Zabc123"]) == ["4Zabc123", "Q1"]
    assert validate_queue_ids([]) == []


@pytest.mark.parametrize("bad", ["", "-h", "bad id", "../etc", "Q1\nQ2", "Q1;id"])
def test_validate_queue_ids_rejects_unsafe_values(bad):
    with pytest.raises(ValueError):
        validate_queue_ids([bad])


def test_list_queue_filters_by_sender_and_queue_name(monkeypatch):
    entries = [
        {"queue_id": "Q1", "sender": "Alice@x.test", "queue_name": "active"},
        {"queue_id": "Q2", "sender": "bob@x.test", "queue_name": "hold"},
        {"queue_id": "Q3", "sender": "alice@x.test", "queue_name": "hold"},
    ]
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(
            argv, 0, stdout="\n".join(json.dumps(e) for e in entries) + "\n", stderr=""
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    q = PostfixQueue(exec_prefix=["docker", "exec", "-i", "mailu-smtp-1"], timeout=15.0)

    assert [e["queue_id"] for e in q.list_queue(sender="alice@x.test")] == ["Q1", "Q3"]
    assert [e["queue_id"] for e in q.list_queue(sender="alice@x.test", queue_name="hold")] == ["Q3"]
    assert calls[0][0] == ["docker", "exec", "-i", "mailu-smtp-1", "postqueue", "-j"]
    assert calls[0][1]["timeout"] == 15.0


def test_release_runs_postsuper_then_flush_per_id(monkeypatch):
    calls = []

    def fake_run(argv, **kwargs):
        calls.append((argv, kwargs.get("input")))
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    q = PostfixQueue()
    assert q.release(["Q1", "Q2", "Q1"]) == 2
    assert calls == [
        (["postsuper", "-H", "-"], "Q1\nQ2\n"),
        (["postqueue", "-i", "Q1"], None),
        (["postqueue", "-i", "Q2"], None),
    ]


def test_subprocess_failure_raises_queue_error(monkeypatch):
    def fake_run(argv, **kwargs):
        raise subprocess.CalledProcessError(1, argv, stderr="postqueue down")

    monkeypatch.setattr(subprocess, "run", fake_run)
    q = PostfixQueue()
    with pytest.raises(QueueError, match="postqueue down"):
        q.ping()
