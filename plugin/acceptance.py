"""Versioned integration evidence contract; child-provided claims remain untrusted."""
from __future__ import annotations

import json
import os
import re
from pathlib import PurePath
from typing import Any

REVIEW_STATES = {"PASS", "FAIL", "NEEDS-INFO"}
CRYPTO_STATES = {"VERIFIED_BY_ADAPTER", "UNAVAILABLE", "NOT_APPLICABLE"}


def _review_tokens(value: Any) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        semantic = value.get("semanticReview")
        if isinstance(semantic, str):
            found.append(semantic.strip())
        elif isinstance(semantic, dict) and isinstance(semantic.get("status"), str):
            found.append(semantic["status"].strip())
        for field in ("reviewFindings", "manualNotes", "notes"):
            entries = value.get(field)
            if isinstance(entries, str):
                entries = [entries]
            if isinstance(entries, list):
                for entry in entries[:64]:
                    if isinstance(entry, str):
                        found.extend(re.findall(r"(?i)\bsemanticReview\s*[:=]\s*(PASS|FAIL|NEEDS-INFO)\b", entry))
    return found


def parse_semantic_review(output: Any, child_report: Any) -> dict[str, Any]:
    """Accept only exact allowlisted verdicts; missing/bad/conflicting never pass."""
    tokens = _review_tokens(child_report)
    if isinstance(output, str):
        tokens.extend(re.findall(r"(?im)^\s*(?:`?semanticReview`?|semantic-review)\s*[:=]\s*([^\s`]+)", output))
        tokens.extend(re.findall(r"(?im)^\s*(?:verdict|semantic verdict)\s*:\s*(PASS|FAIL|NEEDS-INFO)\b", output))
        for body in re.findall(r"```(?:acceptance-report|acceptance_report|json)\s*\n(.*?)```", output, re.S | re.I):
            try:
                parsed = json.loads(body)
            except (TypeError, json.JSONDecodeError):
                if "semanticReview" in body or "semantic_review" in body:
                    return {"status": "MALFORMED", "source": "child-output", "reason": "invalid structured JSON"}
                continue
            if isinstance(parsed, dict):
                tokens.extend(_review_tokens(parsed))
    if not tokens:
        return {"status": "MISSING", "source": "none"}
    normalized = [token.upper() for token in tokens]
    if any(token not in REVIEW_STATES for token in normalized):
        return {"status": "MALFORMED", "source": "child-output", "reason": "verdict outside allowlist"}
    distinct = sorted(set(normalized))
    if len(distinct) != 1:
        return {"status": "CONFLICTING", "source": "child-output", "reported": distinct}
    return {"status": distinct[0], "source": "validated-child-assessment"}


def verified_handoff_snapshot(receipt: Any, run_id: str) -> dict[str, Any]:
    """Return crypto status only from a matching adapter-persisted receipt."""
    if not isinstance(receipt, dict) or receipt.get("version") != 1 or receipt.get("runId") != run_id:
        return {"status": "UNAVAILABLE", "source": "no-matching-adapter-receipt"}
    entries = receipt.get("artifactManifest")
    if not isinstance(entries, list) or not entries or len(entries) > 16:
        return {"status": "UNAVAILABLE", "source": "malformed-adapter-receipt"}
    checked = []
    for item in entries:
        if not isinstance(item, dict):
            return {"status": "UNAVAILABLE", "source": "malformed-adapter-receipt"}
        path, digest, size = item.get("path"), item.get("sha256"), item.get("bytes")
        parsed_path = PurePath(path) if isinstance(path, str) else None
        path_shape_ok = bool(parsed_path and parsed_path.is_absolute() and
                             parsed_path.parent.name.startswith(".pi-specialist-handoff-") and
                             re.fullmatch(r"artifact-\d{2}\.[A-Za-z0-9]{1,10}", parsed_path.name))
        owner_uid = item.get("ownerUid")
        if (not path_shape_ok or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest) or
                not isinstance(size, int) or isinstance(size, bool) or size < 0 or
                item.get("snapshot") != "unique-read-only" or item.get("verifiedBy") != "hermes-pi-adapter" or
                (owner_uid is not None and (not isinstance(owner_uid, int) or isinstance(owner_uid, bool) or owner_uid < 0 or owner_uid != os.geteuid()))):
            return {"status": "UNAVAILABLE", "source": "inconsistent-adapter-receipt"}
        checked.append({"path": path, "bytes": size, "sha256": digest,
                        "ownerUid": owner_uid, "ownerRecorded": owner_uid is not None})
    return {"status": "VERIFIED_BY_ADAPTER", "source": "matching-persisted-adapter-receipt",
            "artifacts": checked}


def build_integration_contract(*, run_id: str, lifecycle: dict[str, Any], result: dict[str, Any],
                               handoff_receipt: Any = None) -> dict[str, Any]:
    cached = result.get("cachedResult") if isinstance(result.get("cachedResult"), dict) else {}
    child_report = cached.get("childReportUntrusted")
    output = cached.get("outputUntrusted", "")
    semantic = parse_semantic_review(output, child_report)
    crypto = verified_handoff_snapshot(handoff_receipt, run_id)
    outer_state = lifecycle.get("outerWorkflowState", "unknown")
    child_terminal_by_id = lifecycle.get("childTerminal", {})
    if not isinstance(child_terminal_by_id, dict):
        child_terminal_by_id = {}
    child_terminal_values = list(child_terminal_by_id.values())
    child_termination = ("observed" if "observed" in child_terminal_values else
                         "reported-not-observed" if child_terminal_values else "not-observed")
    exit_code = cached.get("exitCode")
    if outer_state == "complete" and exit_code == 0:
        outcome = "succeeded"
    elif outer_state in {"failed", "stopped", "cancelled"} or (isinstance(exit_code, int) and not isinstance(exit_code, bool) and exit_code != 0):
        outcome = "failed"
    else:
        outcome = "unknown"
    return {
        "contractVersion": 1,
        "execution": {"runId": run_id, "outcome": outcome,
                       "spawnAccepted": lifecycle.get("spawnAccepted") is True,
                       "childExitCode": exit_code if isinstance(exit_code, int) and not isinstance(exit_code, bool) else None,
                       "outerWorkflowState": outer_state},
        "processes": {
            "childTermination": child_termination,
            "childTerminalById": child_terminal_by_id,
            "nativeRunProcessTerminal": lifecycle.get("nativeProcessTerminal", "not-observed"),
            "outerWrapperTermination": lifecycle.get("outerWorkflowTermination", "not-observed"),
            "testOwnedProcessTermination": lifecycle.get("testOwnedProcessTermination", "not-observed-by-bridge"),
            "nativeOutputStreamClosure": lifecycle.get("outputStreamClosure", "not-observed-natively"),
            "adapterCacheReadClosure": cached.get("outputArtifactEvidence", {}).get("readComplete", False)
                if isinstance(cached.get("outputArtifactEvidence"), dict) else False,
        },
        "contentAvailability": "available" if result.get("contentAvailable") is True else "unavailable",
        "cryptographicVerification": crypto,
        "artifactFinalization": result.get("executionArtifactFinalization", {"status": "UNVERIFIED"}),
        "handoffSnapshotIntegrity": crypto,
        "semanticReview": semantic,
        "humanAcceptance": {"status": "PENDING", "source": "no-separate-human-acceptance-record"},
        "usage": cached.get("usage", {"scope": "unavailable"}),
        "acceptanceParser": cached.get("acceptanceParser", {"status": "missing"}),
    }
