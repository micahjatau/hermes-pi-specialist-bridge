"""RPC envelopes and lifecycle evidence projection."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .security import project_untrusted, project_usage, validate_run_id

RPC_VERSION = 1
RPC_METHODS = frozenset({"ping", "status", "manage", "spawn", "steer", "interrupt", "stop", "resume", "cost"})
EVENT_NAMES = frozenset({
    "subagent:async-started", "subagent:async-complete", "subagent:child-status",
    "subagent:process-terminal", "subagent:jobs-changed",
})


class RpcError(RuntimeError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class RpcReply:
    request_id: str
    method: str
    success: bool
    data: dict[str, Any] | None = None
    error: dict[str, Any] | None = None

    @classmethod
    def parse(cls, raw: Any, *, request_id: str, method: str) -> "RpcReply":
        if not isinstance(raw, dict):
            raise RpcError("invalid_reply", "RPC reply must be an object")
        if raw.get("version") != RPC_VERSION or raw.get("requestId") != request_id:
            raise RpcError("correlation_mismatch", "RPC reply version/requestId did not match")
        if raw.get("method") not in (None, method):
            raise RpcError("correlation_mismatch", "RPC reply method did not match request")
        success = raw.get("success")
        if not isinstance(success, bool):
            raise RpcError("invalid_reply", "RPC reply success must be boolean")
        data = raw.get("data") if isinstance(raw.get("data"), dict) else None
        error = raw.get("error") if isinstance(raw.get("error"), dict) else None
        if success and error is not None:
            raise RpcError("invalid_reply", "successful RPC reply also carried an error")
        if not success and error is None:
            raise RpcError("invalid_reply", "failed RPC reply omitted structured error")
        return cls(request_id=request_id, method=method, success=success, data=data, error=error)

    def public(self) -> dict[str, Any]:
        if not self.success:
            error = project_untrusted(self.error or {})
            return {"success": False, "method": self.method, "error": error}
        return {"success": True, "method": self.method,
                "data": project_untrusted(self.data or {})}


@dataclass
class LifecycleEvidence:
    run_id: str
    spawn_accepted: bool = False
    async_started: bool = False
    outer_state: str | None = None
    native_terminal: str = "missing"
    child_statuses: dict[str, str] = field(default_factory=dict)
    child_run_ids: dict[str, str] = field(default_factory=dict)
    child_terminal: dict[str, str] = field(default_factory=dict)
    artifact_finalization: str = "unverified"
    outer_terminal_event_observed: bool = False

    def public(self) -> dict[str, Any]:
        return {
            "runId": self.run_id,
            "transportAcknowledgement": "separate-pi-rpc-response",
            "spawnAccepted": self.spawn_accepted,
            "asyncStarted": self.async_started,
            "outerWorkflowState": self.outer_state or "unknown",
            "outerWorkflowTermination": "observed" if self.outer_terminal_event_observed else "not-observed",
            "nativeProcessTerminal": self.native_terminal,
            "childStatuses": dict(self.child_statuses),
            "childRunIds": dict(self.child_run_ids),
            "childTerminal": dict(self.child_terminal),
            "testOwnedProcessTermination": "not-observed-by-bridge",
            "outputStreamClosure": "not-observed-natively",
            "artifactFinalization": self.artifact_finalization,
        }


def _event_matches_execution(event: dict[str, Any], run_id: str) -> bool:
    """Accept only an unambiguous exact execution identity from an event."""
    identities = [event[key] for key in ("runId", "id") if key in event]
    return bool(identities) and all(isinstance(value, str) and value == run_id for value in identities)


def lifecycle_evidence(run_id: str, events: list[dict], *, spawn_accepted: bool = False,
                       artifact_finalization: str = "unverified") -> LifecycleEvidence:
    run_id = validate_run_id(run_id)
    evidence = LifecycleEvidence(run_id=run_id, spawn_accepted=spawn_accepted,
                                 artifact_finalization=artifact_finalization)
    terminal_by_run: dict[str, str] = {}
    for event in events:
        if not isinstance(event, dict):
            continue
        event_name = event.get("event")
        if event_name == "subagent:async-started" and _event_matches_execution(event, run_id):
            evidence.async_started = True
            evidence.spawn_accepted = True
        elif event_name == "subagent:async-complete" and _event_matches_execution(event, run_id):
            state = event.get("state")
            if isinstance(state, str):
                evidence.outer_state = state
                evidence.outer_terminal_event_observed = state in {"complete", "failed", "stopped", "cancelled"}
        elif event_name == "subagent:process-terminal" and event.get("runId") == run_id:
            state = event.get("state")
            if state == "observed":
                evidence.native_terminal = "observed"
            elif evidence.native_terminal != "observed" and isinstance(state, str):
                evidence.native_terminal = state
        elif event_name == "subagent:child-status" and event.get("runId") == run_id:
            child_id, status, child_run_id = event.get("childId"), event.get("status"), event.get("childRunId")
            if isinstance(child_id, str) and isinstance(status, str):
                evidence.child_statuses[child_id] = status
            if isinstance(child_id, str) and isinstance(child_run_id, str):
                evidence.child_run_ids[child_id] = child_run_id
        elif event_name == "subagent:process-terminal":
            terminal_run = event.get("runId")
            terminal_state = event.get("state")
            if isinstance(terminal_run, str) and isinstance(terminal_state, str):
                terminal_by_run[terminal_run] = terminal_state
    run_to_child = {child_run: child_id for child_id, child_run in evidence.child_run_ids.items()}
    for terminal_run, terminal_state in terminal_by_run.items():
        if terminal_run in run_to_child:
            evidence.child_terminal[run_to_child[terminal_run]] = terminal_state
    return evidence


def public_status(reply: RpcReply, run_id: str, events: list[dict]) -> dict[str, Any]:
    if not reply.success:
        return {"ok": False, "runId": run_id, "rpc": reply.public()}
    evidence = lifecycle_evidence(run_id, events)
    data = reply.data or {}
    # Status text is untrusted. Keep a bounded, redacted projection only.
    return {
        "ok": True,
        "runId": run_id,
        "lifecycle": evidence.public(),
        "statusTextUntrusted": project_untrusted(data.get("text", "")),
        "details": project_untrusted(data.get("details", {})),
    }


def public_usage(reply: RpcReply) -> dict[str, Any]:
    if not reply.success:
        return {"ok": False, "rpc": reply.public()}
    return {"ok": True, "scope": "current-pi-session-aggregate",
            "usage": project_usage((reply.data or {}).get("data", reply.data or {}))}


def submission_receipt(reply: RpcReply, events: list[dict]) -> dict[str, Any]:
    if not reply.success or reply.method != "spawn":
        return {"accepted": False, "rpc": reply.public()}
    data = reply.data or {}
    details = data.get("details") if isinstance(data.get("details"), dict) else {}
    identities = [details[key] for key in ("runId", "asyncId") if key in details]
    if not identities or not all(isinstance(value, str) and value for value in identities) or len(set(identities)) != 1:
        return {"accepted": True, "runId": None, "execution": "unconfirmed",
                "warning": "spawn reply had no unique exact run identity; do not treat as success"}
    run_id = identities[0]
    evidence = lifecycle_evidence(run_id, events, spawn_accepted=True)
    return {"accepted": True, "runId": run_id, "execution": "accepted-not-complete",
            "lifecycle": evidence.public(),
            "summaryUntrusted": project_untrusted(data.get("text", ""))}
