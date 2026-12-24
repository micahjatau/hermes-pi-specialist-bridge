"""Hermes plugin entry point for the staged native Pi specialist bridge."""
from __future__ import annotations

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Callable

from .runtime import SpecialistService, initialize_runtime_identity
from .security import redact_text


logger = logging.getLogger(__name__)

TOOLSET = "pi_specialist"
MUTATING_TOOLS = frozenset({"pi_specialist_submit", "pi_specialist_handoff", "pi_specialist_cancel"})

TOOLS: dict[str, dict[str, Any]] = {
    "pi_specialist_list": {
        "name": "pi_specialist_list",
        "description": "Discover configured user-scope Pi specialist definitions; does not launch a run.",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    "pi_specialist_submit": {
        "name": "pi_specialist_submit",
        "description": "Explicitly submit one task to one named Pi specialist. Native Hermes human approval is required.",
        "parameters": {"type": "object", "properties": {
            "specialist": {"type": "string", "pattern": "^[a-z][a-z0-9._-]{0,95}$", "description": "Name configured in the plugin's specialists mapping and present in the user agent directory."},
            "task": {"type": "string", "minLength": 1, "maxLength": 20000},
            "workspace": {"type": "string", "description": "Absolute existing directory under the configured workspace_root."},
        }, "required": ["specialist", "task", "workspace"], "additionalProperties": False},
    },
    "pi_specialist_status": {
        "name": "pi_specialist_status",
        "description": "Read the native Pi subagent status and exact lifecycle evidence for one run.",
        "parameters": {"type": "object", "properties": {
            "run_id": {"type": "string", "minLength": 1, "maxLength": 128},
            "workspace": {"type": "string"},
        }, "required": ["run_id", "workspace"], "additionalProperties": False},
    },
    "pi_specialist_result": {
        "name": "pi_specialist_result",
        "description": "Retrieve a bounded, redacted specialist result while keeping completion and native terminal evidence separate.",
        "parameters": {"type": "object", "properties": {
            "run_id": {"type": "string", "minLength": 1, "maxLength": 128},
            "workspace": {"type": "string"},
        }, "required": ["run_id", "workspace"], "additionalProperties": False},
    },
    "pi_specialist_cancel": {
        "name": "pi_specialist_cancel",
        "description": "Request native Pi cancellation for a run. Native human approval is required; acknowledgement is not terminal proof.",
        "parameters": {"type": "object", "properties": {
            "run_id": {"type": "string", "minLength": 1, "maxLength": 128},
            "workspace": {"type": "string"},
        }, "required": ["run_id", "workspace"], "additionalProperties": False},
    },
    "pi_specialist_usage": {
        "name": "pi_specialist_usage",
        "description": "Read bounded native Pi cost/usage data, labeled as session aggregate unless native data provides a run scope.",
        "parameters": {"type": "object", "properties": {"workspace": {"type": "string"}},
                       "required": ["workspace"], "additionalProperties": False},
    },
    "pi_specialist_handoff": {
        "name": "pi_specialist_handoff",
        "description": "Verify a SHA-256 artifact manifest and explicitly submit it to the configured review specialist. Native human approval is required.",
        "parameters": {"type": "object", "properties": {
            "source_run_id": {"type": "string", "minLength": 1, "maxLength": 128},
            "workspace": {"type": "string"},
            "artifacts": {"type": "array", "minItems": 1, "maxItems": 16, "items": {
                "type": "object", "properties": {
                    "path": {"type": "string"},
                    "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                }, "required": ["path", "sha256"], "additionalProperties": False,
            }},
        }, "required": ["source_run_id", "workspace", "artifacts"], "additionalProperties": False},
    },
    "pi_specialist_cleanup": {
        "name": "pi_specialist_cleanup",
        "description": "Inspect cleanup readiness or request the native Pi management UI handoff; the plugin never deletes worktrees or branches.",
        "parameters": {"type": "object", "properties": {
            "run_id": {"type": "string", "minLength": 1, "maxLength": 128},
            "workspace": {"type": "string"},
            "action": {"type": "string", "enum": ["status", "plan", "apply"]},
        }, "required": ["run_id", "workspace", "action"], "additionalProperties": False},
    },
}


def _json_result(result: Any) -> str:
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))


def _approval_directive(tool_name: str, args: Any) -> dict[str, str]:
    """Bind Hermes' persistent approval grain to this exact canonical argument object."""
    safe_args = args if isinstance(args, dict) else {}
    canonical = json.dumps(safe_args, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    preview = redact_text(canonical, max_chars=1200)
    return {
        "action": "approve",
        "message": (
            f"Approve this exact {tool_name} call? args_sha256={digest}; "
            f"redacted_args_preview={preview}. Choose once for this call."
        ),
        "rule_key": f"pi-specialist-bridge:{tool_name}:{digest}",
    }


def _guarded(fn: Callable[[dict, dict], Any]) -> Callable[..., str]:
    def handler(args: dict, **kwargs: Any) -> str:
        try:
            return _json_result(fn(args, kwargs))
        except Exception as exc:
            code = getattr(exc, "code", "invalid_request")
            if not isinstance(code, str):
                code = "bridge_error"
            return _json_result({"ok": False, "error": {"code": code, "message": redact_text(str(exc), max_chars=500)}})
    return handler


def register(ctx) -> None:
    workspace_root = ctx.get_config("workspace_root")
    root = Path(__file__).resolve().parents[1]
    agent_dir = ctx.get_config("agent_dir", default="~/.pi/agent/agents")
    session_root = ctx.get_config("session_root", default="~/.hermes/cache/hermes-pi-specialist-bridge")
    specialists = ctx.get_config("specialists", default={})
    reviewer_specialist = ctx.get_config("reviewer_specialist", default="")
    service = SpecialistService(
        workspace_root=Path(workspace_root).expanduser() if isinstance(workspace_root, str) and workspace_root else None,
        agent_dir=Path(agent_dir).expanduser(),
        extension=root / "pi" / "bridge-rpc.ts",
        session_root=Path(session_root).expanduser(),
        specialists=specialists,
        reviewer_specialist=reviewer_specialist or None,
    )

    handlers = {
        "pi_specialist_list": lambda _args, _kwargs: service.list_specialists(),
        "pi_specialist_submit": service.submit,
        "pi_specialist_status": service.status,
        "pi_specialist_result": service.result,
        "pi_specialist_cancel": service.cancel,
        "pi_specialist_usage": service.usage,
        "pi_specialist_handoff": service.handoff,
        "pi_specialist_cleanup": service.cleanup,
    }
    for name, schema in TOOLS.items():
        ctx.register_tool(name=name, toolset=TOOLSET, schema=schema,
                          handler=_guarded(handlers[name]), description=schema["description"])

    def approval_gate(tool_name: str = "", args: Any = None, **_: Any) -> dict[str, str] | None:
        if tool_name in MUTATING_TOOLS:
            return _approval_directive(tool_name, args)
        if tool_name == "pi_specialist_cleanup" and isinstance(args, dict) and args.get("action") == "apply":
            return _approval_directive(tool_name, args)
        return None

    def finalize_session(session_id: str | None = None, **_: Any) -> None:
        results = service.pool.close_for_session(session_id)
        if any(not closed for closed in results.values()):
            logger.warning("Pi specialist host shutdown was not observed; no force-kill or child-terminal claim was made")

    ctx.register_hook("pre_tool_call", approval_gate)
    ctx.register_hook("on_session_finalize", finalize_session)


# Pin loaded module identity once the full package namespace and its tool policy are defined.
initialize_runtime_identity()
