"""Hermes SDK declarations for the staged native Pi specialist bridge."""
from __future__ import annotations

import hashlib
import json
import logging
import threading
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import Field

from hermes_sdk import HookContext, Plugin, SetupContext, ToolCall, ToolParams
from hermes_sdk.hooks import RequestApproval, SessionClosing, ToolBlock, ToolProposed, session, tool

from .runtime import SpecialistService, initialize_runtime_identity
from .security import redact_text


logger = logging.getLogger(__name__)

TOOLSET = "pi_specialist"
TOOL_NAMES = frozenset({
    "pi_specialist_list",
    "pi_specialist_submit",
    "pi_specialist_status",
    "pi_specialist_result",
    "pi_specialist_cancel",
    "pi_specialist_usage",
    "pi_specialist_handoff",
    "pi_specialist_cleanup",
})
MUTATING_TOOLS = frozenset({"pi_specialist_submit", "pi_specialist_handoff", "pi_specialist_cancel"})


class SubmitInput(ToolParams):
    specialist: str = Field(pattern=r"^[a-z][a-z0-9._-]{0,95}$", min_length=1, max_length=96)
    task: str = Field(min_length=1, max_length=20_000)
    workspace: str = Field(min_length=1)


class RunInput(ToolParams):
    run_id: str = Field(min_length=1, max_length=128)
    workspace: str = Field(min_length=1)


class WorkspaceInput(ToolParams):
    workspace: str = Field(min_length=1)


class ArtifactInput(ToolParams):
    path: str = Field(min_length=1)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class HandoffInput(ToolParams):
    source_run_id: str = Field(min_length=1, max_length=128)
    workspace: str = Field(min_length=1)
    artifacts: list[ArtifactInput] = Field(min_length=1, max_length=16)


class CleanupInput(ToolParams):
    run_id: str = Field(min_length=1, max_length=128)
    workspace: str = Field(min_length=1)
    action: Literal["status", "plan", "apply"]


plugin = Plugin()
_services_by_profile: dict[str, SpecialistService] = {}
_services_lock = threading.RLock()


def _interactive_local_cli(ctx: Any) -> bool:
    """Fail closed outside a normal interactive local Hermes CLI turn."""
    try:
        session_context = ctx.session
        return (
            session_context.surface == "cli"
            and session_context.source == "cli"
            and session_context.cron is None
            and session_context.turn_origin is None
            and not session_context.fork_origin
            and not session_context.in_delegated_child()
        )
    except Exception:
        return False


def _build_service(services: Any) -> SpecialistService:
    settings = services.settings
    workspace_root = settings.get("workspace_root", "")
    agent_dir = settings.get("agent_dir", "~/.pi/agent/agents")
    session_root = settings.get("session_root", "~/.hermes/cache/hermes-pi-specialist-bridge")
    specialists = settings.get("specialists", {})
    reviewer_specialist = settings.get("reviewer_specialist", "")
    return SpecialistService(
        workspace_root=Path(workspace_root).expanduser() if isinstance(workspace_root, str) and workspace_root else None,
        agent_dir=Path(agent_dir).expanduser(),
        extension=Path(__file__).resolve().parents[1] / "pi" / "bridge-rpc.ts",
        session_root=Path(session_root).expanduser(),
        specialists=specialists,
        reviewer_specialist=reviewer_specialist or None,
    )


def _drop_service(profile: str, expected: SpecialistService) -> None:
    with _services_lock:
        if _services_by_profile.get(profile) is expected:
            _services_by_profile.pop(profile, None)


@plugin.setup
def setup(ctx: SetupContext) -> None:
    """Create this profile's service using only the SDK-owned settings facade."""
    profile = ctx.services.profile
    service = _build_service(ctx.services)
    with _services_lock:
        _services_by_profile[profile] = service
    ctx.on_cleanup(lambda: _drop_service(profile, service))


def _service_for(ctx: ToolCall | HookContext) -> SpecialistService | None:
    profile = ctx.services.profile
    with _services_lock:
        return _services_by_profile.get(profile)


def _tool_context(ctx: ToolCall) -> dict[str, str | None]:
    return {"session_id": ctx.session_id, "conversation_id": ctx.conversation_id}


def _json_result(result: Any) -> str:
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))


def _safe_tool_call(ctx: ToolCall, operation: Callable[[SpecialistService], Any]) -> str:
    if not _interactive_local_cli(ctx):
        return _json_result({
            "ok": False,
            "error": {
                "code": "interactive_cli_required",
                "message": "Pi specialist tools are available only in an interactive local Hermes CLI session.",
            },
        })
    service = _service_for(ctx)
    if service is None:
        return _json_result({
            "ok": False,
            "error": {"code": "plugin_not_initialized", "message": "The bridge is not active in this profile."},
        })
    try:
        return _json_result(operation(service))
    except Exception as exc:
        code = getattr(exc, "code", "invalid_request")
        if not isinstance(code, str):
            code = "bridge_error"
        return _json_result({"ok": False, "error": {"code": code, "message": redact_text(str(exc), max_chars=500)}})


@plugin.tool(toolset=TOOLSET, default_platforms=("cli",), summary="List configured Pi specialists")
def pi_specialist_list(ctx: ToolCall) -> str:
    """Discover configured user-scope Pi specialist definitions; does not launch a run."""
    return _safe_tool_call(ctx, lambda service: service.list_specialists())


@plugin.tool(toolset=TOOLSET, default_platforms=("cli",), summary="Submit a task to a Pi specialist")
def pi_specialist_submit(ctx: ToolCall, params: SubmitInput) -> str:
    """Explicitly submit one task to one named Pi specialist; native Hermes approval is required."""
    return _safe_tool_call(ctx, lambda service: service.submit(params.model_dump(), _tool_context(ctx)))


@plugin.tool(toolset=TOOLSET, default_platforms=("cli",), summary="Read Pi specialist run status")
def pi_specialist_status(ctx: ToolCall, params: RunInput) -> str:
    """Read native Pi subagent status and exact lifecycle evidence for one run."""
    return _safe_tool_call(ctx, lambda service: service.status(params.model_dump(), _tool_context(ctx)))


@plugin.tool(toolset=TOOLSET, default_platforms=("cli",), summary="Read a bounded Pi specialist result")
def pi_specialist_result(ctx: ToolCall, params: RunInput) -> str:
    """Retrieve a bounded, redacted result while keeping completion and native terminal evidence separate."""
    return _safe_tool_call(ctx, lambda service: service.result(params.model_dump(), _tool_context(ctx)))


@plugin.tool(toolset=TOOLSET, default_platforms=("cli",), summary="Cancel a Pi specialist run")
def pi_specialist_cancel(ctx: ToolCall, params: RunInput) -> str:
    """Request native Pi cancellation; acknowledgement is not terminal proof and Hermes approval is required."""
    return _safe_tool_call(ctx, lambda service: service.cancel(params.model_dump(), _tool_context(ctx)))


@plugin.tool(toolset=TOOLSET, default_platforms=("cli",), summary="Read Pi specialist usage")
def pi_specialist_usage(ctx: ToolCall, params: WorkspaceInput) -> str:
    """Read bounded native Pi cost/usage data, labeled as session aggregate unless native data is run-scoped."""
    return _safe_tool_call(ctx, lambda service: service.usage(params.model_dump(), _tool_context(ctx)))


@plugin.tool(toolset=TOOLSET, default_platforms=("cli",), summary="Verify and hand off artifacts to a reviewer")
def pi_specialist_handoff(ctx: ToolCall, params: HandoffInput) -> str:
    """Verify a SHA-256 manifest and explicitly submit it to the configured review specialist."""
    return _safe_tool_call(ctx, lambda service: service.handoff(params.model_dump(), _tool_context(ctx)))


@plugin.tool(toolset=TOOLSET, default_platforms=("cli",), summary="Inspect cleanup readiness or request a Pi UI handoff")
def pi_specialist_cleanup(ctx: ToolCall, params: CleanupInput) -> str:
    """Inspect cleanup readiness or request the native Pi management UI handoff; the plugin never deletes worktrees or branches."""
    return _safe_tool_call(ctx, lambda service: service.cleanup(params.model_dump(), _tool_context(ctx)))


def _approval_directive(tool_name: str, args: Any) -> RequestApproval:
    """Bind one native approval request to these canonical args and this invocation only."""
    safe_args = dict(args) if isinstance(args, Mapping) else {}
    canonical = json.dumps(safe_args, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    preview = redact_text(canonical, max_chars=1200)
    return RequestApproval(
        message=(
            f"Approve this exact {tool_name} call? args_sha256={digest}; "
            f"redacted_args_preview={preview}. Choose once for this call."
        ),
        rule_key=f"hermes-pi-specialist-bridge:{tool_name}:{digest}:{uuid.uuid4().hex}",
    )


@plugin.on(tool.before_call)
def approval_gate(ctx: HookContext, event: ToolProposed) -> RequestApproval | ToolBlock | None:
    if event.tool_name not in TOOL_NAMES:
        return None
    if not _interactive_local_cli(ctx):
        return ToolBlock(
            "Pi specialist tools require an interactive local Hermes CLI session. "
            "This non-CLI or unattended call is blocked; ask the user to retry interactively."
        )
    if event.tool_name in MUTATING_TOOLS:
        return _approval_directive(event.tool_name, event.args)
    if event.tool_name == "pi_specialist_cleanup" and event.args.get("action") == "apply":
        return _approval_directive(event.tool_name, event.args)
    return None


@plugin.on(session.close)
def finalize_session(ctx: HookContext, event: SessionClosing) -> None:
    service = _service_for(ctx)
    if service is None:
        return
    results = service.pool.close_for_session(event.session_id)
    if any(not closed for closed in results.values()):
        logger.warning("Pi specialist host shutdown was not observed; no force-kill or child-terminal claim was made")


def _tool_schema_fingerprint() -> str:
    declarations = [
        {
            "name": item.name,
            "toolset": item.toolset,
            "default_platforms": list(item.default_platforms),
            "schema": item.schema,
        }
        for item in sorted(plugin.tools, key=lambda declaration: declaration.name)
    ]
    canonical = json.dumps(declarations, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


TOOL_SCHEMA_FINGERPRINT = _tool_schema_fingerprint()

# Pin loaded module identity once the full package namespace and its tool policy are defined.
initialize_runtime_identity()
