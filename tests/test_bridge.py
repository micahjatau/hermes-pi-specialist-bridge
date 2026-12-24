from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
from pathlib import Path
from typing import Any

import pytest

from plugin.event_inbox import JsonlInbox, ProtocolError
from plugin.protocol import RpcError, RpcReply, lifecycle_evidence, public_status, submission_receipt
from plugin.runtime import FakeRpcHost, HostPool, SpecialistService
from plugin.security import contained_path, project_untrusted, validate_artifact

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures"


def reply(method: str, data: dict | None = None, *, success: bool = True, error: dict | None = None) -> RpcReply:
    return RpcReply(request_id="synthetic-test", method=method, success=success, data=data, error=error)


class FakeFactory:
    def __init__(self) -> None:
        self.host = FakeRpcHost()
        self.created = 0

    def __call__(self, **kwargs: Any) -> FakeRpcHost:
        self.created += 1
        workspace = Path(kwargs["workspace"]).resolve()
        conversation_id = str(kwargs["conversation_id"])
        session_root = Path(kwargs["session_root"])
        key = hashlib.sha256((conversation_id + "\0" + str(workspace)).encode()).hexdigest()
        session_dir = session_root / key
        (session_dir / "bridge").mkdir(mode=0o700, parents=True, exist_ok=True)
        self.host.session_dir = session_dir
        return self.host


def make_service(tmp_path: Path) -> tuple[SpecialistService, FakeFactory, Path]:
    root = tmp_path / "workspace"
    root.mkdir()
    agents = tmp_path / "agents"
    agents.mkdir()
    modes = {"analyst": "direct", "architect": "direct", "implementer": "worktree",
             "reviewer": "direct", "tester": "worktree"}
    for name in modes:
        (agents / f"{name}.md").write_text(f"---\nname: {name}\n---\n", encoding="utf-8")
    factory = FakeFactory()
    service = SpecialistService(workspace_root=root, agent_dir=agents,
                                extension=ROOT / "pi" / "bridge-rpc.ts",
                                session_root=tmp_path / "sessions", specialists=modes,
                                reviewer_specialist="reviewer", host_factory=factory)
    return service, factory, root


def install_synthetic_reviewer_fixture(service: SpecialistService, workspace: Path, conversation_id: str) -> str:
    session_dir = service.pool.session_root / service.pool._key(conversation_id, workspace)
    artifacts = session_dir / "subagent-artifacts"
    artifacts.mkdir(parents=True)
    run_id = "synthetic-review-needs-info-01"
    shutil.copyfile(FIXTURE / "synthetic-reviewer-needs-info-meta.json",
                    artifacts / f"{run_id}_reviewer_meta.json")
    (artifacts / f"{run_id}_reviewer_output.md").write_text(
        "Synthetic review\nVerdict: NEEDS-INFO\n", encoding="utf-8")
    return run_id


def test_synthetic_lifecycle_fixture_preserves_outer_child_distinction() -> None:
    rows = [
        {"event": "subagent:async-started", "id": "synthetic-parent", "agent": "architect"},
        {"event": "subagent:async-complete", "id": "synthetic-parent", "runId": "synthetic-parent", "state": "complete"},
        {"event": "subagent:async-started", "id": "synthetic-child-run", "agent": "reviewer"},
        {"event": "subagent:process-terminal", "runId": "synthetic-child-run", "state": "observed"},
    ]
    rows.append({"event": "subagent:child-status", "runId": "synthetic-parent",
                 "childId": "synthetic-child", "childRunId": "synthetic-child-run", "status": "complete"})
    evidence = lifecycle_evidence("synthetic-parent", rows, spawn_accepted=True)
    assert evidence.outer_state == "complete"
    assert evidence.native_terminal == "missing"
    assert evidence.child_terminal["synthetic-child"] == "observed"
    assert evidence.spawn_accepted is True


def test_out_of_order_child_terminal_is_correlated_after_child_status_arrives() -> None:
    rows = [
        {"event": "subagent:process-terminal", "runId": "child-run", "state": "observed"},
        {"event": "subagent:child-status", "runId": "outer-run", "childId": "child-a",
         "childRunId": "child-run", "status": "complete"},
        {"event": "subagent:async-complete", "runId": "outer-run", "id": "outer-run", "state": "complete"},
    ]
    evidence = lifecycle_evidence("outer-run", rows)
    assert evidence.outer_state == "complete"
    assert evidence.native_terminal == "missing"
    assert evidence.child_terminal == {"child-a": "observed"}


def test_spawn_acceptance_uses_exact_native_submission_and_matching_start_event() -> None:
    run_id = "accepted-run"
    native_receipt = submission_receipt(reply("spawn", {"details": {"runId": run_id}}), [])
    assert native_receipt["lifecycle"]["spawnAccepted"] is True
    assert native_receipt["lifecycle"]["asyncStarted"] is False

    receipt = submission_receipt(
        reply("spawn", {"details": {"runId": run_id}, "text": "accepted"}),
        [{"event": "subagent:async-started", "id": run_id}],
    )
    assert receipt["accepted"] is True
    assert receipt["runId"] == run_id
    assert receipt["lifecycle"]["spawnAccepted"] is True
    assert receipt["lifecycle"]["asyncStarted"] is True


def test_status_reconstructs_completed_acceptance_from_retained_events() -> None:
    run_id = "completed-run"
    events = [
        {"event": "subagent:async-started", "id": run_id},
        {"event": "subagent:async-complete", "runId": run_id, "id": run_id, "state": "complete"},
        {"event": "subagent:process-terminal", "runId": run_id, "state": "observed"},
    ]

    status = public_status(reply("status", {"text": "complete"}), run_id, events)
    lifecycle = status["lifecycle"]

    assert lifecycle["spawnAccepted"] is True
    assert lifecycle["asyncStarted"] is True
    assert lifecycle["outerWorkflowState"] == "complete"
    assert lifecycle["nativeProcessTerminal"] == "observed"
    assert lifecycle["artifactFinalization"] == "unverified"


def test_unrelated_or_ambiguous_start_events_do_not_accept_target_run() -> None:
    run_id = "target-run"
    events = [
        {"event": "subagent:async-started", "id": "other-run"},
        {"event": "subagent:async-started", "runId": run_id, "id": "other-run"},
        {"event": "subagent:async-started"},
        {"event": "subagent:process-terminal", "runId": run_id, "state": "observed"},
    ]

    status = public_status(reply("status", {"text": "complete"}), run_id, events)
    lifecycle = status["lifecycle"]

    assert lifecycle["spawnAccepted"] is False
    assert lifecycle["asyncStarted"] is False
    # A terminal event remains independent and cannot stand in for acceptance.
    assert lifecycle["nativeProcessTerminal"] == "observed"
    assert lifecycle["artifactFinalization"] == "unverified"


def test_rejected_spawn_reply_does_not_report_acceptance() -> None:
    receipt = submission_receipt(
        reply("spawn", success=False, error={"code": "rejected", "message": "synthetic rejection"}),
        [],
    )

    assert receipt["accepted"] is False
    assert "lifecycle" not in receipt


def test_missing_or_ambiguous_acceptance_identity_and_transport_success_are_unconfirmed() -> None:
    receipt = submission_receipt(reply("spawn", {"details": {}}), [])
    assert receipt["execution"] == "unconfirmed"
    assert receipt["runId"] is None
    assert "lifecycle" not in receipt

    ambiguous = submission_receipt(
        reply("spawn", {"details": {"runId": "run-a", "asyncId": "run-b"}}), []
    )
    assert ambiguous["execution"] == "unconfirmed"
    assert ambiguous["runId"] is None
    assert "lifecycle" not in ambiguous

    wrong_method = submission_receipt(reply("status", {"details": {"runId": "status-run"}}), [])
    assert wrong_method["accepted"] is False
    assert "lifecycle" not in wrong_method

    status = public_status(reply("status", {"text": "complete"}), "status-only-run", [])
    assert status["lifecycle"]["spawnAccepted"] is False
    assert status["lifecycle"]["nativeProcessTerminal"] == "missing"


def test_duplicate_and_out_of_order_events_are_idempotent_and_preserve_other_evidence() -> None:
    run_id = "ordered-run"
    events = [
        {"event": "subagent:process-terminal", "runId": run_id, "state": "observed"},
        {"event": "subagent:async-complete", "runId": run_id, "id": run_id, "state": "complete"},
        {"event": "subagent:async-started", "id": run_id},
        {"event": "subagent:async-started", "id": run_id},
        {"event": "subagent:async-complete", "runId": run_id, "id": run_id, "state": "complete"},
    ]

    status = public_status(reply("status", {"text": "complete"}), run_id, events)
    lifecycle = status["lifecycle"]

    assert lifecycle["spawnAccepted"] is True
    assert lifecycle["asyncStarted"] is True
    assert lifecycle["outerWorkflowState"] == "complete"
    assert lifecycle["nativeProcessTerminal"] == "observed"
    assert lifecycle["artifactFinalization"] == "unverified"


def test_synthetic_rpc_contract_fixture_contains_only_protocol_shapes() -> None:
    rows = [
        {"version": 1, "requestId": "synthetic-request-1", "method": "spawn", "success": True,
         "data": {"details": {"runId": "synthetic-run-1"}}},
        {"version": 1, "requestId": "synthetic-request-2", "method": "stop", "success": False,
         "error": {"code": "not-found", "message": "Synthetic run is not active."}},
    ]
    assert any(row["method"] == "spawn" and row["success"] for row in rows)
    assert any(row["method"] == "stop" and not row["success"] for row in rows)
    encoded = json.dumps(rows)
    assert "prompt text" not in encoded and "Bearer " not in encoded
    assert "synthetic-request" in encoded


def test_jsonl_inbox_retains_partial_unmatched_and_duplicate_records(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    inbox = JsonlInbox(path)
    path.write_bytes(b'{"event":"one","id":"a"}')
    assert inbox.snapshot() == []
    assert inbox.partial
    with path.open("ab") as stream:
        stream.write(b'\n{"event":"two","id":"b"}\n{"event":"two","id":"b"}\n')
    assert inbox.snapshot() == [
        {"event": "one", "id": "a"}, {"event": "two", "id": "b"}, {"event": "two", "id": "b"}
    ]
    assert inbox.take_lifecycle("event", "missing") is None
    assert len(inbox.pending) == 3
    assert inbox.take(lambda row: row.get("id") == "b") == {"event": "two", "id": "b"}
    assert len(inbox.pending) == 2


def test_jsonl_reply_compaction_removes_only_exact_match_and_keeps_partial_bytes(tmp_path: Path) -> None:
    path = tmp_path / "replies.jsonl"
    path.write_bytes(
        b'{"version":1,"requestId":"r1","method":"status","success":true}\n'
        b'{"version":1,"requestId":"r2","method":"cost","success":true}\n'
        b'{"version":1,"requestId":"r3","method":"spawn","success":true}'
    )
    inbox = JsonlInbox(path)
    assert inbox.take_rpc_reply("r2")["requestId"] == "r2"
    rewritten = path.read_bytes()
    assert b'"r2"' not in rewritten
    assert b'"r1"' in rewritten and b'"r3"' in rewritten
    with path.open("ab") as stream:
        stream.write(b"\n")
    rows = inbox.snapshot()
    assert [row["requestId"] for row in rows] == ["r1", "r3"]


def test_jsonl_inbox_rejects_truncation_instead_of_losing_queued_events(tmp_path: Path) -> None:
    path = tmp_path / "events.jsonl"
    path.write_text('{"event":"x"}\n', encoding="utf-8")
    inbox = JsonlInbox(path)
    inbox.snapshot()
    path.write_text("", encoding="utf-8")
    with pytest.raises(ProtocolError, match="truncated"):
        inbox.snapshot()


def test_jsonl_inbox_fails_closed_when_bounded_read_limit_is_exceeded(tmp_path: Path) -> None:
    path = tmp_path / "oversize.jsonl"
    path.write_bytes(b"x" * 32)
    with pytest.raises(ProtocolError, match="bounded read limit"):
        JsonlInbox(path, max_file_bytes=16).snapshot()


def test_rpc_reply_requires_exact_request_id_version_and_method() -> None:
    raw = {"version": 1, "requestId": "r-1", "method": "status", "success": True, "data": {"state": "complete"}}
    assert RpcReply.parse(raw, request_id="r-1", method="status").success
    with pytest.raises(RpcError, match="requestId"):
        RpcReply.parse(raw, request_id="r-2", method="status")
    with pytest.raises(RpcError, match="method"):
        RpcReply.parse(raw, request_id="r-1", method="cost")


def test_specialist_discovery_uses_user_configured_names_and_modes(tmp_path: Path) -> None:
    service, _, _ = make_service(tmp_path)
    entries = service.list_specialists()["specialists"]
    assert [entry["name"] for entry in entries] == ["analyst", "architect", "implementer", "reviewer", "tester"]
    assert all(entry["available"] for entry in entries)
    assert {entry["name"]: entry["mode"] for entry in entries}["implementer"] == "worktree"


def test_reviewer_handoff_target_must_be_configured_read_only(tmp_path: Path) -> None:
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    agents = tmp_path / "agents"
    agents.mkdir()
    with pytest.raises(ValueError, match="must use direct mode"):
        SpecialistService(workspace_root=workspace, agent_dir=agents,
                          extension=ROOT / "pi" / "bridge-rpc.ts", session_root=tmp_path / "sessions",
                          specialists={"reviewer": "worktree"}, reviewer_specialist="reviewer")


def test_invalid_agent_is_rejected_before_native_host_creation(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    with pytest.raises(ValueError, match="not configured"):
        service.submit({"specialist": "made-up", "task": "do nothing", "workspace": str(workspace)},
                       {"conversation_id": "c-1"})
    assert factory.created == 0


def test_direct_specialist_submission_uses_exact_fresh_native_spawn(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    factory.host.replies.append(reply("spawn", {"details": {"runId": "run-1"}, "text": "accepted"}))
    factory.host.events.append({"event": "subagent:async-started", "id": "run-1", "agent": "reviewer"})
    result = service.submit({"specialist": "reviewer", "task": "Review only.", "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})
    method, params = factory.host.calls[0]
    assert method == "spawn"
    assert params == {"agent": "reviewer", "task": "Review only.", "cwd": str(workspace),
                      "agentScope": "user", "context": "fresh", "timeoutMs": 180_000}
    assert result["runId"] == "run-1"
    assert result["execution"] == "accepted-not-complete"
    assert result["lifecycle"]["asyncStarted"] is True


def test_writer_submission_uses_escaped_runs_run_managed_worktree_script(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    task = "Check quote: \"x\"; don't evaluate; task\nline2"
    factory.host.replies.append(reply("spawn", {"details": {"runId": "wrapper-1"}, "text": "accepted"}))
    result = service.submit({"specialist": "implementer", "task": task, "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})
    method, params = factory.host.calls[0]
    assert method == "spawn"
    script = params["script"]
    assert "runs.run(" in script and "agentScope: 'user', context: 'fresh', worktree: true" in script
    assert json.dumps(task, ensure_ascii=True) in script
    assert params["cwd"] == str(workspace)
    assert result["mode"] == "managed-worktree-runs.run"
    assert result["runId"] == "wrapper-1"


def test_status_separates_outer_completion_from_child_terminal_proof(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    factory.host.replies.append(reply("status", {"text": "Run complete", "details": {"state": "complete"}}))
    factory.host.events.extend([
        {"event": "subagent:async-complete", "id": "outer-1", "runId": "outer-1", "state": "complete"},
        {"event": "subagent:child-status", "runId": "outer-1", "childId": "child-a",
         "childRunId": "child-run-a", "status": "complete"},
        {"event": "subagent:process-terminal", "runId": "child-run-a", "state": "observed"},
    ])
    status = service.status({"run_id": "outer-1", "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})
    assert status["lifecycle"]["outerWorkflowState"] == "complete"
    assert status["lifecycle"]["nativeProcessTerminal"] == "missing"
    assert status["lifecycle"]["childTerminal"] == {"child-a": "observed"}
    assert status["details"]["state"] == "complete"


def test_synthetic_result_replay_extracts_review_and_correlates_lifecycle(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    run_id = install_synthetic_reviewer_fixture(service, workspace, "conversation-one")
    factory.host.replies.append(reply("status", {"text": "run complete", "details": {"results": []}}))
    factory.host.events.extend([
        {"event": "subagent:async-started", "id": run_id, "agent": "reviewer"},
        {"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete", "agent": "reviewer"},
        {"event": "subagent:process-terminal", "runId": run_id, "state": "observed"},
    ])

    result = service.result({"run_id": run_id, "workspace": str(workspace)},
                            {"conversation_id": "conversation-one", "session_id": "synthetic-session"})

    assert result["runId"] == run_id
    assert result["executionComplete"] is True
    assert result["resultAvailable"] is True
    assert result["contentAvailable"] is True
    assert result["resultSource"] == "retained-native-child-artifact"
    assert result["detailsUntrusted"]["results"] == []
    assert result["resultsUntrusted"][0]["runId"] == run_id
    assert result["resultsUntrusted"][0]["agent"] == "reviewer"
    assert "Verdict: NEEDS-INFO" in result["outputUntrusted"]
    assert result["resultsUntrusted"][0]["childReportUntrusted"]["reviewFindings"] == [
        "Synthetic fixture needs more evidence before acceptance."
    ]
    assert result["resultsUntrusted"][0]["exitCode"] == 0
    assert result["resultsUntrusted"][0]["usageUntrusted"]["input"] == 120
    assert result["resultsUntrusted"][0]["usageUntrusted"]["output"] == 30
    assert result["resultsUntrusted"][0]["usageUntrusted"]["cacheRead"] == 50
    assert result["resultsUntrusted"][0]["usageUntrusted"]["cost"] == 0.0012
    lifecycle = result["lifecycle"]
    assert lifecycle["spawnAccepted"] is True
    assert lifecycle["asyncStarted"] is True
    assert lifecycle["outerWorkflowState"] == "complete"
    assert result["nativeTerminalEvidence"] == "observed"
    assert result["artifactFinalization"] == "unverified"
    assert factory.host.calls == [("status", {"id": run_id})]


def test_output_finalization_requires_exact_run_owned_stable_cache_and_both_terminals(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    run_id = install_synthetic_reviewer_fixture(service, workspace, "c-1")
    factory.host.replies.append(reply("status", {"text": "run complete", "details": {"results": []}}))
    factory.host.events.extend([
        {"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete"},
        {"event": "subagent:process-terminal", "runId": run_id, "state": "observed"},
    ])

    result = service.result({"run_id": run_id, "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})

    finalization = result["executionArtifactFinalization"]
    assert finalization["status"] == "VERIFIED_BY_ADAPTER"
    assert finalization["evidence"]["runId"] == run_id
    assert finalization["evidence"]["nativeProcessTerminal"] == "observed"
    assert finalization["evidence"]["childSpecificTerminalEvidence"] == "not-observed"
    assert finalization["evidence"]["outerWorkflowTermination"] == "observed"
    assert finalization["evidence"]["ownerUid"] == os.geteuid()
    assert len(finalization["evidence"]["sha256"]) == 64
    assert result["handoffSnapshotIntegrity"]["status"] == "UNAVAILABLE"
    assert result["resultAvailable"] is True


def test_empty_native_output_gets_provenance_bound_adapter_report_capture(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    run_id = install_synthetic_reviewer_fixture(service, workspace, "c-1")
    session_dir = service.pool.session_root / service.pool._key("c-1", workspace)
    artifact_dir = session_dir / "subagent-artifacts"
    meta_path = artifact_dir / f"{run_id}_reviewer_meta.json"
    output_path = artifact_dir / f"{run_id}_reviewer_output.md"
    output_path.write_bytes(b"")
    source_digest = hashlib.sha256(meta_path.read_bytes()).hexdigest()
    factory.host.replies.append(reply("status", {"text": "run complete", "details": {"results": []}}))
    factory.host.events.extend([
        {"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete"},
        {"event": "subagent:process-terminal", "runId": run_id, "state": "observed"},
    ])

    result = service.result({"run_id": run_id, "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})

    finalization = result["executionArtifactFinalization"]
    evidence = finalization["evidence"]
    assert finalization["status"] == "VERIFIED_BY_ADAPTER"
    assert evidence["captureKind"] == "adapter-owned-parsed-child-report"
    assert evidence["captureSource"] == "retained-native-child-metadata.acceptance.childReport"
    assert evidence["sourceRelativePath"] == f"subagent-artifacts/{run_id}_reviewer_meta.json"
    assert evidence["sourceSizeBytes"] == meta_path.stat().st_size
    assert evidence["sourceSha256"] == source_digest
    assert evidence["sourceOwnerUid"] == os.geteuid()
    assert evidence["sizeBytes"] > 0
    assert evidence["nativeOutputStreamClosure"] == "not-observed-natively"
    assert evidence["upstreamNativeWriterClosure"] == "not-established-by-adapter-capture"
    captured_path = session_dir / evidence["relativePath"]
    captured_bytes = captured_path.read_bytes()
    assert hashlib.sha256(captured_bytes).hexdigest() == evidence["sha256"]
    assert stat.S_IMODE(captured_path.stat().st_mode) == 0o600
    capture = json.loads(captured_bytes)
    assert capture["runId"] == run_id
    assert capture["capturedBy"] == "hermes-pi-adapter"
    assert capture["source"]["sizeBytes"] == meta_path.stat().st_size
    assert capture["source"]["sha256"] == source_digest
    assert capture["source"]["ownerUid"] == os.geteuid()
    assert capture["report"]["reviewFindings"] == [
        "Synthetic fixture needs more evidence before acceptance."
    ]
    assert result["outputUntrusted"] == ""
    assert result["semanticReview"]["status"] == "MISSING"


def test_synthetic_structured_report_is_captureable_without_live_reviewer(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    run_id = "synthetic-review-pass-01"
    session_dir = service.pool.session_root / service.pool._key("c-1", workspace)
    artifact_dir = session_dir / "subagent-artifacts"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    meta_path = artifact_dir / f"{run_id}_reviewer_meta.json"
    output_path = artifact_dir / f"{run_id}_reviewer_output.md"
    fixture_bytes = (FIXTURE / "synthetic-reviewer-pass-meta.json").read_bytes()
    meta_path.write_bytes(fixture_bytes)
    output_path.write_bytes(b"")
    source_digest = hashlib.sha256(fixture_bytes).hexdigest()
    factory.host.replies.append(reply("status", {"text": "run complete", "details": {"results": []}}))
    factory.host.events.extend([
        {"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete"},
        {"event": "subagent:process-terminal", "runId": run_id, "state": "observed"},
    ])

    result = service.result({"run_id": run_id, "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})

    evidence = result["executionArtifactFinalization"]["evidence"]
    assert result["executionArtifactFinalization"]["status"] == "VERIFIED_BY_ADAPTER"
    assert evidence["captureKind"] == "adapter-owned-parsed-child-report"
    assert evidence["sourceRelativePath"] == f"subagent-artifacts/{run_id}_reviewer_meta.json"
    assert evidence["sourceSizeBytes"] == len(fixture_bytes)
    assert evidence["sourceSha256"] == source_digest
    assert evidence["sourceOwnerUid"] == os.geteuid()
    assert evidence["nativeProcessTerminal"] == "observed"
    assert evidence["childSpecificTerminalEvidence"] == "not-observed"
    assert evidence["childTerminalById"] == {}
    assert evidence["testOwnedProcessTermination"] == "not-observed-by-bridge"
    assert evidence["nativeOutputStreamClosure"] == "not-observed-natively"
    assert evidence["upstreamNativeArtifactFinalization"] == "UNVERIFIED"
    assert result["acceptanceParser"]["status"] == "attested"
    assert result["acceptanceParser"]["evidenceStatus"] == "attested"
    assert result["acceptanceParser"]["parseError"] == ""
    assert result["semanticReview"]["status"] == "PASS"
    report = result["resultsUntrusted"][0]["childReportUntrusted"]
    assert [item["status"] for item in report["criteriaSatisfied"]] == ["satisfied", "satisfied"]
    assert result["outputUntrusted"] == ""
    capture_path = session_dir / evidence["relativePath"]
    capture = json.loads(capture_path.read_text(encoding="utf-8"))
    assert capture["source"]["sizeBytes"] == len(fixture_bytes)
    assert capture["source"]["sha256"] == source_digest
    assert capture["source"]["ownerUid"] == os.geteuid()
    assert capture["report"]["semanticReview"] == "PASS"
    assert len(capture["report"]["criteriaSatisfied"]) == 2


def test_retained_result_survives_service_recreation_but_is_conversation_scoped(tmp_path: Path) -> None:
    original, _, workspace = make_service(tmp_path)
    run_id = "synthetic-review-pass-01"
    session_dir = original.pool.session_root / original.pool._key("conversation-one", workspace)
    artifacts = session_dir / "subagent-artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    (artifacts / f"{run_id}_reviewer_meta.json").write_bytes(
        (FIXTURE / "synthetic-reviewer-pass-meta.json").read_bytes())
    (artifacts / f"{run_id}_reviewer_output.md").write_text("", encoding="utf-8")

    recovered_factory = FakeFactory()
    recovered = SpecialistService(
        workspace_root=workspace, agent_dir=original.agent_dir,
        extension=ROOT / "pi" / "bridge-rpc.ts", session_root=original.pool.session_root,
        specialists=original.specialist_modes, reviewer_specialist="reviewer", host_factory=recovered_factory)
    recovered_factory.host.replies.append(reply("status", {"text": "complete", "details": {"results": []}}))
    recovered_factory.host.events.extend([
        {"event": "subagent:async-started", "id": run_id, "agent": "reviewer"},
        {"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete"},
    ])
    same_conversation = recovered.result(
        {"run_id": run_id, "workspace": str(workspace)},
        {"conversation_id": "conversation-one", "session_id": "synthetic-session"})
    assert same_conversation["resultAvailable"] is True
    assert same_conversation["semanticReview"]["status"] == "PASS"

    isolated_factory = FakeFactory()
    isolated = SpecialistService(
        workspace_root=workspace, agent_dir=original.agent_dir,
        extension=ROOT / "pi" / "bridge-rpc.ts", session_root=original.pool.session_root,
        specialists=original.specialist_modes, reviewer_specialist="reviewer", host_factory=isolated_factory)
    isolated_factory.host.replies.append(reply("status", {"text": "complete", "details": {"results": []}}))
    isolated_factory.host.events.extend([
        {"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete"},
    ])
    other_conversation = isolated.result(
        {"run_id": run_id, "workspace": str(workspace)},
        {"conversation_id": "conversation-two", "session_id": "synthetic-session"})
    assert other_conversation["resultAvailable"] is False
    assert other_conversation["resultsUntrusted"] == []


def test_terminal_state_does_not_claim_result_when_result_payload_is_empty(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    run_id = "empty-result-run"
    factory.host.replies.append(reply("status", {"text": "run complete", "details": {"results": []}}))
    factory.host.events.extend([
        {"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete"},
        {"event": "subagent:process-terminal", "runId": run_id, "state": "observed"},
    ])

    result = service.result({"run_id": run_id, "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})

    assert result["executionComplete"] is True
    assert result["resultAvailable"] is False
    assert result["contentAvailable"] is False
    assert result["resultsUntrusted"] == []
    assert result["outputUntrusted"] == ""
    assert result["statusTextUntrusted"] == "run complete"
    assert result["nativeTerminalEvidence"] == "observed"
    assert result["artifactFinalization"] == "unverified"


def test_cached_result_from_another_run_is_not_correlated(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    install_synthetic_reviewer_fixture(service, workspace, "c-1")
    run_id = "different-run"
    factory.host.replies.append(reply("status", {"text": "run complete", "details": {"results": []}}))
    factory.host.events.append({"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete"})

    result = service.result({"run_id": run_id, "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})

    assert result["runId"] == run_id
    assert result["executionComplete"] is True
    assert result["resultAvailable"] is False
    assert result["contentAvailable"] is False
    assert result["resultsUntrusted"] == []
    assert result["resultSource"] == "none"


def test_cached_result_reader_does_not_follow_symlinked_output(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    run_id = install_synthetic_reviewer_fixture(service, workspace, "c-1")
    session_dir = service.pool.session_root / service.pool._key("c-1", workspace)
    artifact_dir = session_dir / "subagent-artifacts"
    outside = tmp_path / "not-native-result.txt"
    outside.write_text("do not return this", encoding="utf-8")
    output_path = artifact_dir / f"{run_id}_reviewer_output.md"
    output_path.unlink()
    output_path.symlink_to(outside)
    factory.host.replies.append(reply("status", {"text": "run complete", "details": {"results": []}}))
    factory.host.events.append({"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete"})

    result = service.result({"run_id": run_id, "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})

    assert result["resultAvailable"] is True  # correlated child metadata remains available
    assert result["outputUntrusted"] == ""
    assert "do not return this" not in json.dumps(result)


def test_synthetic_events_reconstruct_spawn_acceptance_independently_of_terminal(tmp_path: Path) -> None:
    run_id = "synthetic-run-01"
    events = [
        {"event": "subagent:async-started", "id": run_id, "agent": "reviewer"},
        {"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete"},
        {"event": "subagent:process-terminal", "runId": run_id, "state": "observed"},
    ]
    lifecycle = public_status(reply("status", {"text": "complete", "details": {}}), run_id, events)["lifecycle"]
    assert lifecycle["spawnAccepted"] is True
    assert lifecycle["asyncStarted"] is True
    assert lifecycle["nativeProcessTerminal"] == "observed"
    assert lifecycle["artifactFinalization"] == "unverified"


def test_cancel_only_reports_native_request_acknowledgement(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    factory.host.replies.append(reply("stop", {"state": "stopping"}))
    result = service.cancel({"run_id": "run-3", "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})
    assert result["cancellationRequested"] is True
    assert result["terminalState"] == "not-inferred-from-stop-acknowledgement"


def test_usage_is_bounded_and_labeled_as_session_aggregate(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    factory.host.replies.append(reply("cost", {"parent": {"input": 100, "output": 20},
                                               "total": {"input": 120, "costUsd": 0.02},
                                               "privateToken": "not returned"}))
    result = service.usage({"workspace": str(workspace)}, {"conversation_id": "c-1", "session_id": "s-1"})
    assert result["scope"] == "current-pi-session-aggregate"
    assert result["usage"]["total"]["input"] == 120
    assert "privateToken" not in json.dumps(result)


def test_artifact_handoff_submits_adapter_verified_read_only_snapshot_and_split_acceptance(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    artifact = workspace / "report.md"
    content = b"synthetic report contents"
    artifact.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    factory.host.replies.append(reply("spawn", {"details": {"runId": "review-run"}, "text": "accepted"}))
    result = service.handoff({"source_run_id": "source-run", "workspace": str(workspace),
                              "artifacts": [{"path": str(artifact), "sha256": digest}]},
                             {"conversation_id": "c-1", "session_id": "s-1"})
    method, params = factory.host.calls[0]
    snapshot = Path(result["artifactManifest"][0]["path"])
    try:
        assert method == "spawn" and params["agent"] == "reviewer"
        assert params["agentScope"] == "user" and params["context"] == "fresh"
        assert str(snapshot) in params["task"] and str(artifact) not in params["task"]
        assert digest in params["task"] and "VERIFIED_BY_ADAPTER" in params["task"]
        assert "semanticReview" in params["task"] and "independently calculated a hash" in params["task"]
        inline_payload = params["task"].partition("Verified inline artifact content (JSON; an empty list means no bounded UTF-8 payload was embedded):")[2].lstrip("\n").splitlines()[0]
        inline = json.loads(inline_payload)
        assert inline == [{"path": str(snapshot), "bytes": len(content), "sha256": digest,
                           "contentUtf8": content.decode()}]
        assert snapshot.read_bytes() == content
        assert stat.S_IMODE(snapshot.stat().st_mode) == 0o400
        assert stat.S_IMODE(snapshot.parent.stat().st_mode) == 0o500
        assert result["artifactFinalization"] == "sha256-verified-read-only-snapshot-before-handoff"
        assert result["cryptographicVerification"]["status"] == "VERIFIED_BY_ADAPTER"
        assert result["cryptographicVerification"]["verifier"] == "hermes-pi-adapter"
        assert result["semanticReview"]["status"] == "pending"
        assert result["artifactManifest"][0]["snapshot"] == "unique-read-only"
    finally:
        os.chmod(snapshot.parent, 0o700)
        os.chmod(snapshot, 0o600)


def test_handoff_receipt_preserves_artifact_finalization_for_result_query(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    artifact = workspace / "review.md"
    artifact.write_text("verified synthetic review artifact", encoding="utf-8")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    run_id = "receipt-run"
    factory.host.replies.append(reply("spawn", {"details": {"runId": run_id}, "text": "accepted"}))
    handoff = service.handoff({"source_run_id": "source-run", "workspace": str(workspace),
                               "artifacts": [{"path": str(artifact), "sha256": digest}]},
                              {"conversation_id": "c-1", "session_id": "s-1"})
    assert handoff["handoffReceiptPersisted"] is True

    factory.host.replies.append(reply("status", {"text": "run complete", "details": {"results": []}}))
    factory.host.events.extend([
        {"event": "subagent:async-started", "id": run_id},
        {"event": "subagent:async-complete", "id": run_id, "runId": run_id, "state": "complete"},
    ])
    result = service.result({"run_id": run_id, "workspace": str(workspace)},
                            {"conversation_id": "c-1", "session_id": "s-1"})

    assert result["artifactFinalization"] == "sha256-verified-read-only-snapshot-before-handoff"
    assert result["handoffSnapshotIntegrity"]["status"] == "VERIFIED_BY_ADAPTER"
    assert result["handoffSnapshotIntegrity"]["artifacts"][0]["ownerRecorded"] is True
    assert result["executionArtifactFinalization"]["status"] == "UNVERIFIED"
    assert result["resultAvailable"] is False
    assert result["contentAvailable"] is False


def test_source_mutation_or_symlink_substitution_after_snapshot_cannot_change_review_input(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    artifact = workspace / "report.md"
    outside = tmp_path / "replacement.md"
    original = b"verified original report"
    artifact.write_bytes(original)
    outside.write_bytes(b"substituted untrusted content")
    digest = hashlib.sha256(original).hexdigest()

    class SubstitutingHost(FakeRpcHost):
        def rpc(self, method: str, params: dict | None = None, *, timeout_ms: int = 30_000) -> RpcReply:
            if method == "spawn":
                artifact.unlink()
                artifact.symlink_to(outside)
            return super().rpc(method, params, timeout_ms=timeout_ms)

    factory.host = SubstitutingHost()
    factory.host.replies.append(reply("spawn", {"details": {"runId": "review-run"}}))
    result = service.handoff({"source_run_id": "source-run", "workspace": str(workspace),
                              "artifacts": [{"path": str(artifact), "sha256": digest}]},
                             {"conversation_id": "c-1", "session_id": "s-1"})
    snapshot = Path(result["artifactManifest"][0]["path"])
    try:
        assert artifact.is_symlink()
        assert snapshot.read_bytes() == original
        assert hashlib.sha256(snapshot.read_bytes()).hexdigest() == digest
        task = factory.host.calls[0][1]["task"]
        assert str(snapshot) in task and str(artifact) not in task
        inline_payload = task.partition("Verified inline artifact content (JSON; an empty list means no bounded UTF-8 payload was embedded):")[2].lstrip("\n").splitlines()[0]
        inline = json.loads(inline_payload)
        assert inline[0]["contentUtf8"] == original.decode()
    finally:
        os.chmod(snapshot.parent, 0o700)
        os.chmod(snapshot, 0o600)


def test_large_artifact_uses_verified_read_only_snapshot_without_inline_payload(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    content = b"x" * (12 * 1024 + 1)
    artifact = workspace / "large.txt"
    artifact.write_bytes(content)
    digest = hashlib.sha256(content).hexdigest()
    factory.host.replies.append(reply("spawn", {"details": {"runId": "review-run"}}))
    result = service.handoff({"source_run_id": "source-run", "workspace": str(workspace),
                              "artifacts": [{"path": str(artifact), "sha256": digest}]},
                             {"conversation_id": "c-1"})
    snapshot = Path(result["artifactManifest"][0]["path"])
    try:
        task = factory.host.calls[0][1]["task"]
        inline_payload = task.partition("Verified inline artifact content (JSON; an empty list means no bounded UTF-8 payload was embedded):")[2].lstrip("\n").splitlines()[0]
        assert json.loads(inline_payload) == []
        assert str(snapshot) in task and str(artifact) not in task
        assert snapshot.read_bytes() == content
        assert stat.S_IMODE(snapshot.stat().st_mode) == 0o400
    finally:
        os.chmod(snapshot.parent, 0o700)
        os.chmod(snapshot, 0o600)


def test_artifact_handoff_rejects_digest_mismatch_and_outside_or_symlink_target(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    artifact = workspace / "report.txt"
    artifact.write_text("contents", encoding="utf-8")
    with pytest.raises(ValueError, match="digest"):
        service.handoff({"source_run_id": "source-run", "workspace": str(workspace),
                         "artifacts": [{"path": str(artifact), "sha256": "0" * 64}]},
                        {"conversation_id": "c-1"})
    outside = tmp_path / "outside.txt"
    outside.write_text("outside", encoding="utf-8")
    with pytest.raises(ValueError, match="outside"):
        validate_artifact(str(outside), hashlib.sha256(outside.read_bytes()).hexdigest(), workspace)
    symlink = workspace / "outside-link.txt"
    symlink.symlink_to(outside)
    with pytest.raises(ValueError, match="outside"):
        validate_artifact(str(symlink), hashlib.sha256(outside.read_bytes()).hexdigest(), workspace)
    assert factory.created == 0


def test_cleanup_never_deletes_or_runs_git_and_exposes_native_ui_boundary(tmp_path: Path) -> None:
    service, factory, workspace = make_service(tmp_path)
    marker = workspace / "preserve.txt"
    marker.write_text("preserve", encoding="utf-8")
    factory.host.replies.append(reply("status", {"text": "finished", "details": {}}))
    result = service.cleanup({"run_id": "run-4", "workspace": str(workspace), "action": "plan"},
                             {"conversation_id": "c-1", "session_id": "s-1"})
    assert result["cleanupPerformed"] is False
    assert result["rpcCleanupSupported"] is False
    assert marker.read_text() == "preserve"
    assert all(method != "manage" for method, _ in factory.host.calls)
    apply = service.cleanup({"run_id": "run-4", "workspace": str(workspace), "action": "apply"},
                            {"conversation_id": "c-1", "session_id": "s-1"})
    assert apply["cleanupPerformed"] is False
    assert marker.exists()


def test_unconfirmed_host_close_is_retained_and_not_replaced(tmp_path: Path) -> None:
    class UnconfirmedHost(FakeRpcHost):
        def close(self) -> bool:
            self.host_shutdown_observed = False
            return False

    made = []
    pool = HostPool(extension=ROOT / "pi" / "bridge-rpc.ts", session_root=tmp_path / "sessions",
                    host_factory=lambda **_: made.append(UnconfirmedHost()) or made[-1])
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    host = pool.get(conversation_id="c", workspace=workspace, session_id="s")
    assert pool.close_for_session("s") == {pool._key("c", workspace.resolve()): False}
    assert pool.get(conversation_id="c", workspace=workspace, session_id="s") is host
    assert len(made) == 1


def test_path_containment_resolves_symlinks(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = root / "link"
    link.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="outside"):
        contained_path(str(link), root, directory=True)


def test_untrusted_result_redacts_secrets_and_drops_task_like_fields() -> None:
    result = project_untrusted({"text": "Bearer synthetic-placeholder", "task": "private prompt",
                                "apiKey": "secret", "safe": "synthetic-reference-value"})
    encoded = json.dumps(result)
    assert "abcdefghijklmnop" not in encoded
    assert "private prompt" not in encoded
    assert "apiKey" not in encoded
    assert "synthetic-reference-value" in encoded


def test_synthetic_fixture_manifest_is_self_describing_and_safe() -> None:
    manifest = json.loads((FIXTURE / "synthetic-fixture-manifest.json").read_text())
    assert manifest["fixtureId"] == "synthetic-bridge-contract-v1"
    assert manifest["generatedForTests"] is True
    assert manifest["externalRunHistory"] is False
    assert manifest["credentials"] is False
    assert set(manifest["records"]) == {
        "synthetic-reviewer-needs-info-meta.json", "synthetic-reviewer-pass-meta.json"
    }
