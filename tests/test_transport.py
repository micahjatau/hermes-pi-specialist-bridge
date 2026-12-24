from __future__ import annotations

import json
import queue
import sys
import time
from pathlib import Path

import pytest

from plugin.transport import PiRpcHost, TransportError

ROOT = Path(__file__).resolve().parents[1]


class QueueReader:
    def __init__(self) -> None:
        self.queue: queue.Queue[str | None] = queue.Queue()

    def __iter__(self):
        while True:
            line = self.queue.get()
            if line is None:
                return
            yield line


class FakeStdin:
    def __init__(self, process: "FakeProcess") -> None:
        self.process = process
        self.closed = False

    def write(self, text: str) -> int:
        self.process.stdin_text += text
        for line in text.splitlines():
            if not line:
                continue
            command = json.loads(line)
            if command["type"] == "prompt":
                message = command["message"]
                request = json.loads(message.removeprefix("/hermes-pi-bridge-rpc "))
                if self.process.reply:
                    path = Path(self.process.env["HERMES_PI_BRIDGE_DIR"]) / "results.jsonl"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    reply = {"version": 1, "requestId": request["requestId"],
                             "method": request["method"], "success": True, "data": {"text": "synthetic ok"}}
                    with path.open("a", encoding="utf-8") as stream:
                        stream.write(json.dumps(reply) + "\n")
            response = {"type": "response", "id": command["id"], "success": True,
                        "data": {"disposition": "handled"}}
            self.process.stdout.queue.put(json.dumps(response) + "\n")
        return len(text)

    def flush(self) -> None:
        pass

    def close(self) -> None:
        self.closed = True


class FakeProcess:
    def __init__(self, *, reply: bool) -> None:
        self.stdout = QueueReader()
        self.stderr = iter(())
        self.returncode = None
        self.stdin_text = ""
        self.reply = reply
        self.env: dict[str, str] = {}
        self.stdin = FakeStdin(self)

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode


@pytest.fixture
def fake_popen(monkeypatch, tmp_path: Path):
    captured = {}

    def factory(argv, **kwargs):
        process = FakeProcess(reply=captured.get("reply", True))
        process.env = kwargs["env"]
        captured["argv"] = argv
        captured["env"] = kwargs["env"]
        captured["cwd"] = kwargs["cwd"]
        captured["shell"] = kwargs["shell"]
        captured["process"] = process
        return process

    monkeypatch.setattr("plugin.transport.subprocess.Popen", factory)
    binary = tmp_path / "pi-mock"
    binary.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    binary.chmod(0o700)
    captured["binary"] = str(binary)
    return captured


def test_transport_sends_prompt_only_over_stdin_and_uses_allowlisted_env(fake_popen, tmp_path: Path, monkeypatch) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    monkeypatch.setenv("SHOULD_NOT_FORWARD", "environment-secret")
    host = PiRpcHost(workspace=workspace, conversation_id="conversation-1",
                     extension=ROOT / "pi" / "bridge-rpc.ts", session_root=tmp_path / "sessions",
                     pi_binary=fake_popen["binary"])
    task = "synthetic-task-secret-marker"
    response = host.rpc("spawn", {"task": task}, timeout_ms=1_000)
    assert response.success is True
    assert task not in " ".join(fake_popen["argv"])
    assert task in fake_popen["process"].stdin_text
    assert "SHOULD_NOT_FORWARD" not in fake_popen["env"]
    assert "environment-secret" not in json.dumps(fake_popen["env"])
    assert fake_popen["argv"] == [
        fake_popen["binary"], "--mode", "rpc",
        "--session-dir", str(host.session_dir),
        "--session-id", host.session_id,
        "--extension", str(host.extension),
    ]
    assert fake_popen["cwd"] == str(workspace.resolve())
    assert fake_popen["shell"] is False


def test_transport_timeout_is_not_reported_as_child_cancellation(fake_popen, tmp_path: Path, monkeypatch) -> None:
    fake_popen["reply"] = False
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    host = PiRpcHost(workspace=workspace, conversation_id="conversation-timeout",
                     extension=ROOT / "pi" / "bridge-rpc.ts", session_root=tmp_path / "sessions",
                     pi_binary=fake_popen["binary"])
    with pytest.raises(TransportError, match="exact subagents requestId") as exc:
        host.rpc("status", {"id": "run-1"}, timeout_ms=1_000)
    assert exc.value.code == "rpc_timeout"
    assert host.is_alive is True


def _write_pi_stub(path: Path, source: str) -> str:
    path.write_text(f"#!{sys.executable}\n{source}", encoding="utf-8")
    path.chmod(0o700)
    return str(path)


def test_close_uses_stdin_eof_and_drains_both_output_pipes(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    marker = tmp_path / "child-finished.txt"
    source = (
        "from pathlib import Path\n"
        "import sys\n"
        f"marker = Path({str(marker)!r})\n"
        "payload = sys.stdin.read()\n"
        "for _ in range(64):\n"
        "    sys.stdout.write('o' * 16384 + '\\n')\n"
        "    sys.stderr.write('e' * 16384 + '\\n')\n"
        "sys.stdout.flush()\n"
        "sys.stderr.flush()\n"
        "marker.write_text('stdin_bytes=' + str(len(payload.encode('utf-8'))) + '\\n', encoding='utf-8')\n"
    )
    host = PiRpcHost(workspace=workspace, conversation_id="conversation-close-drain",
                     extension=ROOT / "pi" / "bridge-rpc.ts", session_root=tmp_path / "sessions",
                     pi_binary=_write_pi_stub(tmp_path / "pi-close-drain", source))

    try:
        assert host.close(timeout=3.0) is True
        assert host.is_alive is False
        assert host.proc.returncode == 0
        assert host.host_shutdown_observed is True
        assert marker.read_text(encoding="utf-8") == "stdin_bytes=0\n"
        assert host.stderr_line_count == 64
    finally:
        if host.is_alive:
            host.close(timeout=2.0)


def test_close_timeout_is_bounded_and_can_be_retried(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    ready = tmp_path / "child-ready.txt"
    marker = tmp_path / "child-finished.txt"
    source = (
        "from pathlib import Path\n"
        "import sys\n"
        "import time\n"
        f"ready = Path({str(ready)!r})\n"
        f"marker = Path({str(marker)!r})\n"
        "ready.write_text('ready', encoding='utf-8')\n"
        "payload = sys.stdin.read()\n"
        "time.sleep(0.8)\n"
        "marker.write_text('stdin_bytes=' + str(len(payload.encode('utf-8'))), encoding='utf-8')\n"
    )
    host = PiRpcHost(workspace=workspace, conversation_id="conversation-close-timeout",
                     extension=ROOT / "pi" / "bridge-rpc.ts", session_root=tmp_path / "sessions",
                     pi_binary=_write_pi_stub(tmp_path / "pi-close-timeout", source))

    try:
        ready_deadline = time.monotonic() + 2.0
        while not ready.exists() and time.monotonic() < ready_deadline:
            time.sleep(0.01)
        assert ready.exists()
        started = time.monotonic()
        assert host.close(timeout=0.05) is False
        assert time.monotonic() - started < 0.5
        assert host.is_alive is True
        assert host.close(timeout=2.0) is True
        assert host.proc.returncode == 0
        assert host.host_shutdown_observed is True
        assert marker.read_text(encoding="utf-8") == "stdin_bytes=0"
    finally:
        if host.is_alive:
            host.close(timeout=2.0)
