from __future__ import annotations

import os

from plugin.acceptance import (
    build_integration_contract,
    parse_semantic_review,
    verified_handoff_snapshot,
)


def test_semantic_review_distinguishes_missing_malformed_conflicting_and_verdicts() -> None:
    assert parse_semantic_review("ordinary text", {})["status"] == "MISSING"
    malformed = parse_semantic_review(
        '```acceptance-report\n{"semanticReview":"MAYBE"}\n```', {}
    )
    assert malformed["status"] == "MALFORMED"
    conflicting = parse_semantic_review(
        "semanticReview: PASS\nverdict: FAIL", {}
    )
    assert conflicting["status"] == "CONFLICTING"
    assert parse_semantic_review("semanticReview: NEEDS-INFO", {})["status"] == "NEEDS-INFO"
    assert parse_semantic_review("verdict: FAIL", {})["status"] == "FAIL"
    assert parse_semantic_review("verdict: PASS", {})["status"] == "PASS"


def test_adapter_receipt_must_match_run_and_contain_consistent_owned_snapshot() -> None:
    run_id = "review-run-1"
    receipt = {
        "version": 1,
        "runId": run_id,
        "artifactManifest": [{
            "path": "/tmp/.pi-specialist-handoff-review-run-1/artifact-01.md",
            "sha256": "a" * 64,
            "bytes": 1199,
            "snapshot": "unique-read-only",
            "verifiedBy": "hermes-pi-adapter",
            "ownerUid": os.geteuid(),
        }],
    }
    verified = verified_handoff_snapshot(receipt, run_id)
    assert verified["status"] == "VERIFIED_BY_ADAPTER"
    assert verified["artifacts"][0]["ownerRecorded"] is True
    assert verified_handoff_snapshot(receipt, "different-run")["status"] == "UNAVAILABLE"
    tampered = {**receipt, "artifactManifest": [{**receipt["artifactManifest"][0], "sha256": "b" * 64,
                                                    "verifiedBy": "child"}]}
    assert verified_handoff_snapshot(tampered, run_id)["status"] == "UNAVAILABLE"
    traversal = {**receipt, "artifactManifest": [{**receipt["artifactManifest"][0],
                                                    "path": "/tmp/elsewhere/artifact-01.md"}]}
    assert verified_handoff_snapshot(traversal, run_id)["status"] == "UNAVAILABLE"
    wrong_owner = {**receipt, "artifactManifest": [{**receipt["artifactManifest"][0],
                                                     "ownerUid": os.geteuid() + 1}]}
    assert verified_handoff_snapshot(wrong_owner, run_id)["status"] == "UNAVAILABLE"


def test_execution_finalization_crypto_semantics_and_human_acceptance_are_independent() -> None:
    run_id = "review-run-2"
    receipt = {
        "version": 1,
        "runId": run_id,
        "artifactManifest": [{
            "path": "/tmp/.pi-specialist-handoff-review-run-2/artifact-01.md",
            "sha256": "c" * 64,
            "bytes": 20,
            "snapshot": "unique-read-only",
            "verifiedBy": "hermes-pi-adapter",
            "ownerUid": os.geteuid(),
        }],
    }
    contract = build_integration_contract(
        run_id=run_id,
        lifecycle={"outerWorkflowState": "complete", "spawnAccepted": True,
                   "nativeProcessTerminal": "observed"},
        result={"contentAvailable": True,
                "executionArtifactFinalization": {"status": "UNVERIFIED"},
                "cachedResult": {"exitCode": 0,
                                 "outputUntrusted": "semanticReview: NEEDS-INFO",
                                 "childReportUntrusted": {"semanticReview": "NEEDS-INFO"},
                                 "usage": {"scope": "child"}}},
        handoff_receipt=receipt,
    )
    assert contract["execution"]["outcome"] == "succeeded"
    assert contract["semanticReview"]["status"] == "NEEDS-INFO"
    assert contract["cryptographicVerification"]["status"] == "VERIFIED_BY_ADAPTER"
    assert contract["artifactFinalization"]["status"] == "UNVERIFIED"
    assert contract["humanAcceptance"]["status"] == "PENDING"
    assert contract["contentAvailability"] == "available"
    assert contract["usage"]["scope"] == "child"
    assert contract["processes"]["childTermination"] == "not-observed"
    assert contract["processes"]["childTerminalById"] == {}
    assert contract["processes"]["nativeRunProcessTerminal"] == "observed"
    assert "accepted" not in contract


def test_boolean_exit_code_and_missing_lifecycle_are_not_success() -> None:
    contract = build_integration_contract(
        run_id="run-3", lifecycle={},
        result={"cachedResult": {"exitCode": True, "outputUntrusted": "",
                                 "childReportUntrusted": {
                                     "cryptographicVerification": "VERIFIED_BY_ADAPTER"}}},
    )
    assert contract["execution"]["outcome"] == "unknown"
    assert contract["execution"]["childExitCode"] is None
    assert contract["semanticReview"]["status"] == "MISSING"
    assert contract["cryptographicVerification"]["status"] == "UNAVAILABLE"
    assert contract["humanAcceptance"]["status"] == "PENDING"
