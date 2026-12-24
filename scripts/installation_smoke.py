"""Offline installed-Pi RPC and orderly shutdown smoke for an ephemeral CI runner."""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from plugin.transport import PiRpcHost


def main() -> None:
    root = ROOT
    wrapper = os.environ.get("HPSB_PI_WRAPPER")
    if not wrapper or not Path(wrapper).is_file():
        raise SystemExit("HPSB_PI_WRAPPER must name the ephemeral Pi wrapper")

    with tempfile.TemporaryDirectory(prefix="hpsb-install-smoke-") as temp:
        temp_root = Path(temp)
        workspace = temp_root / "workspace"
        workspace.mkdir()
        host = PiRpcHost(
            workspace=workspace,
            conversation_id="installation-smoke-offline-ping",
            extension=root / "pi" / "bridge-rpc.ts",
            session_root=temp_root / "sessions",
            pi_binary=wrapper,
        )
        close_ok = False
        try:
            reply = host.rpc("ping", {}, timeout_ms=10_000)
            if not reply.success or not isinstance(reply.data, dict):
                raise AssertionError("pi-subagents RPC ping did not return a successful data object")
            if reply.data.get("version") != 1:
                raise AssertionError("pi-subagents RPC ping returned the wrong protocol version")
            methods = reply.data.get("methods")
            if not isinstance(methods, list) or not {"ping", "spawn", "status"}.issubset(methods):
                raise AssertionError("pi-subagents RPC ping did not advertise expected v1 methods")
        finally:
            close_ok = host.close(timeout=15.0)

        if not close_ok or not host.host_shutdown_observed:
            raise AssertionError("Pi did not complete its orderly stdin-EOF shutdown and reader drain")
        if host.proc.returncode != 0:
            raise AssertionError(f"Pi exited non-zero after graceful shutdown: {host.proc.returncode}")

        print(json.dumps({
            "result": "passed",
            "rpc": "pi-subagents-v1-ping",
            "protocolVersion": 1,
            "advertisedMethods": len(methods),
            "gracefulShutdown": True,
            "exitCode": host.proc.returncode,
            "stdoutAndStderrReadersDrained": True,
            "liveModelInvocation": False,
        }, sort_keys=True))


if __name__ == "__main__":
    main()
