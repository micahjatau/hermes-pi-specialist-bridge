from __future__ import annotations

import hashlib
import json
from pathlib import Path

from plugin import TOOLS, register
from plugin import _guarded
from plugin.transport import TransportError


class DummyContext:
    def __init__(self) -> None:
        self.tools = {}
        self.hooks = {}

    def get_config(self, key: str, default=None):
        return default

    def register_tool(self, *, name, toolset, schema, handler, **kwargs):
        self.tools[name] = {"toolset": toolset, "schema": schema, "handler": handler}

    def register_hook(self, name, handler):
        self.hooks[name] = handler


def test_registration_is_narrow_and_does_not_add_global_dispatch_hook() -> None:
    context = DummyContext()
    register(context)
    assert set(context.tools) == set(TOOLS)
    assert len(context.tools) == 8
    assert set(context.hooks) == {"pre_tool_call", "on_session_finalize"}
    assert "pre_llm_call" not in context.hooks
    assert "subagent" not in context.tools


def test_approval_hook_escalates_only_mutating_specialist_calls() -> None:
    context = DummyContext()
    register(context)
    gate = context.hooks["pre_tool_call"]
    for name in ("pi_specialist_submit", "pi_specialist_handoff", "pi_specialist_cancel"):
        directive = gate(tool_name=name, args={})
        assert directive and directive["action"] == "approve"
        assert directive["rule_key"].startswith(f"pi-specialist-bridge:{name}:")
    assert gate(tool_name="pi_specialist_cleanup", args={"action": "apply"})["action"] == "approve"
    assert gate(tool_name="pi_specialist_cleanup", args={"action": "plan"}) is None
    assert gate(tool_name="pi_specialist_status", args={}) is None
    assert gate(tool_name="ordinary_tool", args={}) is None


def test_approval_rule_key_and_preview_are_bound_to_exact_arguments() -> None:
    context = DummyContext()
    register(context)
    gate = context.hooks["pre_tool_call"]
    args = {
        "specialist": "architect",
        "task": "Review the synthetic TypeScript repository without edits or commands.",
        "workspace": "/tmp/synthetic-repo",
    }
    first = gate(tool_name="pi_specialist_submit", args=args)
    reordered = gate(tool_name="pi_specialist_submit", args=dict(reversed(list(args.items()))))
    changed = gate(tool_name="pi_specialist_submit", args={**args, "workspace": "/tmp/other-repo"})
    canonical = json.dumps(args, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    assert first["rule_key"] == reordered["rule_key"] == f"pi-specialist-bridge:pi_specialist_submit:{digest}"
    assert first["rule_key"] != changed["rule_key"]
    assert first["rule_key"] != gate(tool_name="pi_specialist_cancel", args=args)["rule_key"]
    assert digest in first["message"]
    assert "synthetic TypeScript repository" in first["message"]
    assert len(first["message"]) < 1500


def test_guarded_error_propagates_timeout_code_without_raw_exception_details() -> None:
    def fail(_args, _kwargs):
        raise TransportError("rpc_timeout", "RPC timed out; Bearer verylongsecretvalue")

    output = json.loads(_guarded(fail)({}, conversation_id="c-1"))
    assert output["ok"] is False
    assert output["error"]["code"] == "rpc_timeout"
    assert "verylongsecretvalue" not in output["error"]["message"]


def test_every_registered_schema_has_closed_object_arguments() -> None:
    for name, tool in TOOLS.items():
        assert tool["name"] == name
        assert tool["parameters"]["type"] == "object"
        assert tool["parameters"]["additionalProperties"] is False


def test_specialist_schema_does_not_embed_a_fixed_allowlist() -> None:
    specialist = TOOLS["pi_specialist_submit"]["parameters"]["properties"]["specialist"]
    assert "enum" not in specialist
    assert specialist["pattern"] == "^[a-z][a-z0-9._-]{0,95}$"


def test_pi_extension_path_is_staged_source_not_an_installed_bridge() -> None:
    extension = Path(__file__).resolve().parents[1] / "pi" / "bridge-rpc.ts"
    assert extension.is_file()
    source = extension.read_text(encoding="utf-8")
    assert '"subagents:rpc:v1:request"' in source
    assert "pre_llm_call" not in source
