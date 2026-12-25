from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

from hermes_sdk.hooks import RequestApproval, ToolBlock

from plugin import (
    MUTATING_TOOLS,
    TOOL_NAMES,
    TOOLSET,
    _approval_directive,
    _safe_tool_call,
    approval_gate,
    plugin,
)
from plugin.transport import TransportError


def _context(*, surface="cli", source="cli", cron=None, origin=None, fork_origin="", delegated=False):
    session = SimpleNamespace(
        surface=surface,
        source=source,
        cron=cron,
        turn_origin=origin,
        fork_origin=fork_origin,
        in_delegated_child=lambda: delegated,
    )
    return SimpleNamespace(session=session, services=SimpleNamespace(profile="test-profile"))


def _event(name: str, args: dict | None = None):
    return SimpleNamespace(tool_name=name, args=args or {})


def test_sdk_declarations_are_narrow_cli_scoped_and_have_expected_hooks() -> None:
    tools = {item.name: item for item in plugin.tools}
    assert set(tools) == set(TOOL_NAMES)
    assert len(tools) == 8
    assert all(item.toolset == TOOLSET for item in tools.values())
    assert all(item.default_platforms == ("cli",) for item in tools.values())
    assert {item.hook.name for item in plugin.subscriptions} == {"pre_tool_call", "on_session_finalize"}
    assert len(plugin.subscriptions) == 2
    assert callable(plugin.initializer)
    assert "subagent" not in tools


def test_approval_hook_escalates_only_mutating_specialist_calls() -> None:
    context = _context()
    for name in MUTATING_TOOLS:
        decision = approval_gate(context, _event(name))
        assert isinstance(decision, RequestApproval)
    assert isinstance(approval_gate(context, _event("pi_specialist_cleanup", {"action": "apply"})), RequestApproval)
    assert approval_gate(context, _event("pi_specialist_cleanup", {"action": "plan"})) is None
    assert approval_gate(context, _event("pi_specialist_status")) is None
    assert approval_gate(context, _event("ordinary_tool")) is None


def test_approval_key_is_bound_to_canonical_arguments_and_unique_per_call() -> None:
    args = {
        "specialist": "architect",
        "task": "Review the synthetic TypeScript repository without edits or commands.",
        "workspace": "/tmp/synthetic-repo",
    }
    first = _approval_directive("pi_specialist_submit", args)
    reordered = _approval_directive("pi_specialist_submit", dict(reversed(list(args.items()))))
    changed = _approval_directive("pi_specialist_submit", {**args, "workspace": "/tmp/other-repo"})
    canonical = json.dumps(args, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    prefix = f"hermes-pi-specialist-bridge:pi_specialist_submit:{digest}:"
    assert isinstance(first, RequestApproval)
    assert first.rule_key.startswith(prefix)
    assert reordered.rule_key.startswith(prefix)
    assert first.rule_key != reordered.rule_key
    assert first.rule_key != changed.rule_key
    assert digest in first.message
    assert "synthetic TypeScript repository" in first.message
    assert len(first.message) < 1500


def test_non_cli_unattended_and_one_shot_surfaces_fail_closed() -> None:
    contexts = (
        _context(surface="telegram", source=""),
        _context(surface="", source="", cron=object()),
        _context(surface="cli", source="oneshot"),
        _context(surface="cli", source="cli", origin="process_notification"),
        _context(surface="cli", source="cli", fork_origin="background_review"),
        _context(surface="cli", source="cli", delegated=True),
    )
    for context in contexts:
        for name in ("pi_specialist_submit", "pi_specialist_status"):
            decision = approval_gate(context, _event(name))
            assert isinstance(decision, ToolBlock)
            assert "interactive local Hermes CLI" in decision.message


def test_registered_tool_handler_rechecks_surface_if_hook_is_skipped() -> None:
    calls: list[str] = []
    result = json.loads(_safe_tool_call(_context(surface="telegram", source=""), lambda _service: calls.append("called")))
    assert result["ok"] is False
    assert result["error"]["code"] == "interactive_cli_required"
    assert calls == []


def test_tool_handler_errors_are_redacted(monkeypatch) -> None:
    monkeypatch.setattr("plugin._service_for", lambda _ctx: object())

    def fail(_service):
        raise TransportError("rpc_timeout", "RPC timed out; Bearer verylongsecretvalue")

    output = json.loads(_safe_tool_call(_context(), fail))
    assert output["ok"] is False
    assert output["error"]["code"] == "rpc_timeout"
    assert "verylongsecretvalue" not in output["error"]["message"]


def test_every_registered_schema_has_closed_object_arguments() -> None:
    for tool in plugin.tools:
        params = tool.schema["parameters"]
        assert params["type"] == "object"
        assert params["additionalProperties"] is False
    handoff = next(item for item in plugin.tools if item.name == "pi_specialist_handoff")
    artifact = handoff.schema["parameters"]["$defs"]["ArtifactInput"]
    assert artifact["additionalProperties"] is False


def test_specialist_schema_does_not_embed_a_fixed_allowlist() -> None:
    submit = next(item for item in plugin.tools if item.name == "pi_specialist_submit")
    specialist = submit.schema["parameters"]["properties"]["specialist"]
    assert "enum" not in specialist
    assert specialist["pattern"] == "^[a-z][a-z0-9._-]{0,95}$"


def test_pi_extension_path_is_staged_source_not_an_installed_bridge() -> None:
    extension = Path(__file__).resolve().parents[1] / "pi" / "bridge-rpc.ts"
    assert extension.is_file()
    source = extension.read_text(encoding="utf-8")
    assert '"subagents:rpc:v1:request"' in source
    assert "pre_llm_call" not in source
