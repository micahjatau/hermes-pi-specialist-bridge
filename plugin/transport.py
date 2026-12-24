"""One-command Pi JSONL RPC host. No shell, prompt argv, or unrestricted env inheritance."""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from .event_inbox import JsonlInbox, ProtocolError
from .protocol import RPC_METHODS, RPC_VERSION, RpcError, RpcReply


class TransportError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class PiRpcHost:
    """Start a dedicated parent Pi session for one Hermes conversation/workspace.

    The native Pi session file is new and integration-owned. It is reopened on
    later calls so pi-subagents can enforce the same owner-session identity.
    Existing Pi sessions are never discovered or opened by this class.
    """

    def __init__(self, *, workspace: Path, conversation_id: str, extension: Path,
                 session_root: Path, pi_binary: str | None = None) -> None:
        self.workspace = Path(workspace).resolve(strict=True)
        self.extension = Path(extension).resolve(strict=True)
        if not self.workspace.is_dir() or not self.extension.is_file():
            raise TransportError("invalid_config", "workspace or extension path is unavailable")
        binary = pi_binary or shutil.which("pi") or str(Path.home() / ".pi" / "agent" / "bin" / "pi")
        if not Path(binary).exists():
            raise TransportError("pi_unavailable", "Pi executable is not available at the configured or default path")
        self.pi_binary = str(Path(binary).resolve())
        if not os.access(self.pi_binary, os.X_OK):
            raise TransportError("pi_unavailable", "configured Pi executable is not executable")

        import hashlib
        key = hashlib.sha256((conversation_id + "\0" + str(self.workspace)).encode()).hexdigest()
        base = Path(session_root).expanduser().resolve()
        self.session_dir = base / key
        self.bridge_dir = self.session_dir / "bridge"
        self.session_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.bridge_dir.mkdir(mode=0o700, exist_ok=True)
        os.chmod(self.session_dir, 0o700)
        os.chmod(self.bridge_dir, 0o700)
        self.session_id = "hpsb" + key[:32]
        self.events_file = self.bridge_dir / "events.jsonl"
        self.results_file = self.bridge_dir / "results.jsonl"
        self.events = JsonlInbox(self.events_file)
        self.results = JsonlInbox(self.results_file)
        self._responses: dict[str, dict] = {}
        self._cv = threading.Condition()
        self._command_lock = threading.Lock()
        self._rpc_lock = threading.Lock()
        self._stderr_lines = 0
        self._shutdown_observed = False
        self._env = self._allowed_environment()
        self.proc = subprocess.Popen(
            [self.pi_binary, "--mode", "rpc", "--session-dir", str(self.session_dir),
             "--session-id", self.session_id, "--extension", str(self.extension)],
            cwd=str(self.workspace), env=self._env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True, encoding="utf-8", bufsize=1, shell=False,
        )
        self._reader = threading.Thread(target=self._read_stdout, daemon=True, name="pi-specialist-rpc-reader")
        self._stderr_reader = threading.Thread(target=self._read_stderr, daemon=True, name="pi-specialist-rpc-stderr")
        self._reader.start()
        self._stderr_reader.start()

    def _allowed_environment(self) -> dict[str, str]:
        home = str(Path.home())
        path = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
        env = {
            "HOME": home,
            "PATH": path,
            "TERM": "dumb",
            "NO_COLOR": "1",
            "LANG": "C.UTF-8",
            "HERMES_PI_BRIDGE_DIR": str(self.bridge_dir),
            "PI_SUBAGENTS_WORKTREE_DIR": str(self.session_dir / "worktrees"),
        }
        for name in ("LC_ALL",):
            value = os.environ.get(name)
            if value and "\n" not in value and "\x00" not in value:
                env[name] = value
        return env

    def _read_stdout(self) -> None:
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            try:
                event = json.loads(line)
            except (json.JSONDecodeError, TypeError):
                continue
            if not isinstance(event, dict) or event.get("type") != "response":
                continue
            command_id = event.get("id")
            if not isinstance(command_id, str):
                continue
            with self._cv:
                self._responses[command_id] = event
                self._cv.notify_all()

    def _read_stderr(self) -> None:
        assert self.proc.stderr is not None
        for _line in self.proc.stderr:
            self._stderr_lines += 1

    def _write_command(self, command: dict) -> None:
        if self.proc.poll() is not None or self.proc.stdin is None:
            raise TransportError("host_closed", "Pi JSON-RPC host is not running")
        try:
            self.proc.stdin.write(json.dumps(command, separators=(",", ":")) + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise TransportError("transport_write_failed", "Pi JSON-RPC stdin closed unexpectedly") from exc

    def _command(self, command: str, *, command_timeout: float = 30.0, **fields: Any) -> dict:
        command_id = "hermes-pi-bridge-" + uuid.uuid4().hex
        with self._command_lock:
            self._write_command({"type": command, "id": command_id, **fields})
            deadline = time.monotonic() + command_timeout
            with self._cv:
                while command_id not in self._responses:
                    if self.proc.poll() is not None:
                        raise TransportError("host_exited", "Pi JSON-RPC host exited before command acknowledgement")
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise TransportError("transport_timeout", "Pi JSON-RPC command acknowledgement timed out")
                    self._cv.wait(min(remaining, 0.25))
                return self._responses.pop(command_id)

    def rpc(self, method: str, params: dict | None = None, *, timeout_ms: int = 30_000) -> RpcReply:
        # Protect the shared JSONL inbox/compaction; native child concurrency is unaffected.
        with self._rpc_lock:
            return self._rpc_unlocked(method, params, timeout_ms=timeout_ms)

    def _rpc_unlocked(self, method: str, params: dict | None = None, *, timeout_ms: int = 30_000) -> RpcReply:
        if method not in RPC_METHODS:
            raise RpcError("unsupported_method", "RPC method is not in the supported v1 allowlist")
        if not isinstance(timeout_ms, int) or isinstance(timeout_ms, bool) or not 1_000 <= timeout_ms <= 180_000:
            raise RpcError("invalid_timeout", "timeout_ms must be between 1000 and 180000")
        if params is not None and not isinstance(params, dict):
            raise RpcError("invalid_params", "RPC params must be an object")
        request_id = "psb-" + str(uuid.uuid4())
        request = {"version": RPC_VERSION, "requestId": request_id, "method": method}
        if params is not None:
            request["params"] = params
        request["timeoutMs"] = timeout_ms
        # Task and prompt text is serialized to stdin, never placed in argv.
        message = "/hermes-pi-bridge-rpc " + json.dumps(request, separators=(",", ":"))
        response = self._command("prompt", command_timeout=timeout_ms / 1000 + 5, message=message)
        if response.get("success") is not True:
            raise TransportError("extension_command_failed", "Pi did not acknowledge the bridge command")
        data = response.get("data") if isinstance(response.get("data"), dict) else {}
        if data.get("disposition") != "handled":
            raise TransportError("extension_not_handled", "Pi did not dispatch the bridge extension command")

        deadline = time.monotonic() + timeout_ms / 1000
        record = self.results.take_rpc_reply(request_id)
        while record is None and time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise TransportError("host_exited", "Pi host exited before the correlated subagents reply")
            time.sleep(0.025)
            record = self.results.take_rpc_reply(request_id)
        if record is None:
            raise TransportError("rpc_timeout", "Timed out waiting for the exact subagents requestId")
        return RpcReply.parse(record, request_id=request_id, method=method)

    def snapshot_events(self) -> list[dict]:
        return self.events.snapshot()

    def close(self, *, timeout: float = 3.0) -> bool:
        """Request orderly shutdown by closing stdin; never force-kill or infer native child proof."""
        if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
            return False
        try:
            timeout_value = float(timeout)
        except (OverflowError, ValueError):
            return False
        if not math.isfinite(timeout_value) or timeout_value < 0:
            return False

        deadline = time.monotonic() + min(timeout_value, 30.0)
        if not self._rpc_lock.acquire(timeout=max(0.0, deadline - time.monotonic())):
            return False
        try:
            if not self._command_lock.acquire(timeout=max(0.0, deadline - time.monotonic())):
                return False
            try:
                if self.proc.poll() is None:
                    if self.proc.stdin is None:
                        return False
                    try:
                        if not self.proc.stdin.closed:
                            self.proc.stdin.close()
                    except OSError:
                        if self.proc.poll() is None:
                            return False
            finally:
                self._command_lock.release()

            try:
                self.proc.wait(timeout=max(0.0, deadline - time.monotonic()))
            except (OSError, subprocess.TimeoutExpired):
                self._shutdown_observed = False
                return False

            for reader in (self._reader, self._stderr_reader):
                if reader is not threading.current_thread():
                    reader.join(timeout=max(0.0, deadline - time.monotonic()))
            readers_drained = not self._reader.is_alive() and not self._stderr_reader.is_alive()
            if readers_drained:
                for stream in (self.proc.stdout, self.proc.stderr):
                    if stream is not None:
                        try:
                            stream.close()
                        except OSError:
                            pass
            self._shutdown_observed = self.proc.returncode == 0 and readers_drained
            return self._shutdown_observed
        finally:
            self._rpc_lock.release()

    @property
    def host_shutdown_observed(self) -> bool:
        return self._shutdown_observed

    @property
    def is_alive(self) -> bool:
        return self.proc.poll() is None

    @property
    def stderr_line_count(self) -> int:
        return self._stderr_lines
