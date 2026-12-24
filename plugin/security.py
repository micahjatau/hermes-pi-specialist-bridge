"""Path, name, and output-projection helpers. No subprocess or file writes here."""
from __future__ import annotations

import hashlib
import os
import re
import stat
from pathlib import Path
from typing import Any

_NAME_RE = re.compile(r"^[a-z][a-z0-9._-]{0,95}$")
_RUN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_SECRET_PATTERNS = (
    (re.compile(r"(?i)\b(authorization\s*[:=]\s*bearer)\s+[^\s,;]+"), r"\1 [REDACTED]"),
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9._~+/-]+=*"), r"\1 [REDACTED]"),
    (re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password|passwd|secret)\b(\s*[:=]\s*)(['\"]?)[^\s,'\"]+"), r"\1\2[REDACTED]"),
    (re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9_]{12,}|github_pat_[A-Za-z0-9_]{12,}|xox[baprs]-[A-Za-z0-9-]{12,}|AIza[A-Za-z0-9_-]{20,})\b"), "[REDACTED]"),
)
_DROP_KEYS = {"argv", "command", "env", "environment", "prompt", "task", "raw", "stderr", "stdout", "transcript", "auth", "authorization", "token", "secret", "password"}
_SAFE_USAGE_KEYS = {"input", "output", "cacheRead", "cacheWrite", "total", "cost", "costUsd", "turns", "durationMs", "parent", "children", "childTotal", "unresolvedAsyncChildren", "runId", "agent", "model", "version"}


def validate_specialist(name: Any, allowed_names: Any = None) -> str:
    if not isinstance(name, str) or not _NAME_RE.fullmatch(name):
        raise ValueError("specialist must be a valid user-scope definition name")
    if allowed_names is not None and name not in allowed_names:
        raise ValueError("specialist is not configured for this plugin")
    return name


def validate_specialist_config(value: Any) -> dict[str, str]:
    if value is None:
        return {}
    if not isinstance(value, dict) or len(value) > 64:
        raise ValueError("specialists must be a mapping of at most 64 definition names to modes")
    result: dict[str, str] = {}
    for name, mode in value.items():
        checked_name = validate_specialist(name)
        if not isinstance(mode, str) or mode not in {"direct", "worktree"}:
            raise ValueError(f"specialist mode for {checked_name} must be 'direct' or 'worktree'")
        result[checked_name] = mode
    return result


def validate_run_id(run_id: Any) -> str:
    if not isinstance(run_id, str) or not _RUN_ID_RE.fullmatch(run_id):
        raise ValueError("run_id must be a non-empty native run identifier")
    return run_id


def contained_path(path: Any, allowed_root: Path, *, must_exist: bool = True,
                   directory: bool | None = None) -> Path:
    if not isinstance(path, str) or not path or "\x00" in path:
        raise ValueError("path must be a non-empty string")
    candidate = Path(path).expanduser()
    if not candidate.is_absolute():
        raise ValueError("path must be absolute")
    root = Path(allowed_root).expanduser().resolve(strict=True)
    resolved = candidate.resolve(strict=must_exist)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ValueError("path is outside the configured workspace root") from exc
    if must_exist and not resolved.exists():
        raise ValueError("path does not exist")
    if directory is True and not resolved.is_dir():
        raise ValueError("workspace must be a directory")
    if directory is False and not resolved.is_file():
        raise ValueError("artifact must be a regular file")
    return resolved


def read_verified_artifact(path: Any, expected_sha256: Any, allowed_root: Path,
                           *, max_bytes: int = 8 * 1024 * 1024) -> tuple[dict[str, Any], bytes]:
    """Read exact in-root regular-file bytes without following symlinks, then verify SHA-256."""
    if not isinstance(expected_sha256, str) or not _SHA256_RE.fullmatch(expected_sha256):
        raise ValueError("each artifact requires a lowercase SHA-256 digest")
    if not isinstance(max_bytes, int) or max_bytes < 0:
        raise ValueError("artifact byte limit must be a non-negative integer")
    candidate = Path(path).expanduser() if isinstance(path, str) else None
    if candidate is None or not candidate.is_absolute() or "\x00" in str(candidate):
        raise ValueError("artifact path must be absolute")
    root = Path(allowed_root).expanduser().resolve(strict=True)
    try:
        resolved = candidate.resolve(strict=True)
        relative = resolved.relative_to(root)
    except (OSError, ValueError) as exc:
        raise ValueError("artifact path is outside the configured workspace root") from exc
    if not relative.parts:
        raise ValueError("artifact must be a regular file")

    nofollow = getattr(os, "O_NOFOLLOW", None)
    directory_flag = getattr(os, "O_DIRECTORY", None)
    if nofollow is None or directory_flag is None or os.open not in getattr(os, "supports_dir_fd", set()):
        raise ValueError("safe no-follow artifact reads are unavailable on this platform")
    cloexec = getattr(os, "O_CLOEXEC", 0)
    dir_fds: list[int] = []
    file_fd: int | None = None
    try:
        root_fd = os.open(root, os.O_RDONLY | directory_flag | nofollow | cloexec)
        dir_fds.append(root_fd)
        parent_fd = root_fd
        for component in relative.parts[:-1]:
            child_fd = os.open(component, os.O_RDONLY | directory_flag | nofollow | cloexec,
                               dir_fd=parent_fd)
            dir_fds.append(child_fd)
            parent_fd = child_fd
        file_fd = os.open(relative.parts[-1], os.O_RDONLY | nofollow | cloexec, dir_fd=parent_fd)
        before = os.fstat(file_fd)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("artifact must be a regular file")
        if before.st_size > max_bytes:
            raise ValueError("artifact exceeds the handoff byte limit")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(file_fd, min(1024 * 1024, max_bytes + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("artifact exceeds the handoff byte limit")
        data = b"".join(chunks)
        after = os.fstat(file_fd)
        if len(data) != before.st_size or after.st_size != before.st_size:
            raise ValueError("artifact changed while the adapter was reading it")
    except OSError as exc:
        raise ValueError("artifact path could not be opened safely without following symlinks") from exc
    finally:
        if file_fd is not None:
            os.close(file_fd)
        for descriptor in reversed(dir_fds):
            os.close(descriptor)

    digest = hashlib.sha256(data).hexdigest()
    if digest != expected_sha256:
        raise ValueError("artifact digest does not match the explicit handoff manifest")
    return {"path": str(resolved), "bytes": len(data), "sha256": digest}, data


def validate_artifact(path: Any, expected_sha256: Any, allowed_root: Path,
                      *, max_bytes: int = 8 * 1024 * 1024) -> dict[str, Any]:
    metadata, _ = read_verified_artifact(path, expected_sha256, allowed_root, max_bytes=max_bytes)
    return metadata


def redact_text(value: str, *, max_chars: int = 12_000) -> str:
    text = value[:max_chars]
    for pattern, replacement in _SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    if len(value) > max_chars:
        text += " [truncated]"
    return text


def project_untrusted(value: Any, *, depth: int = 0) -> Any:
    """Bound and redact untrusted RPC output before it is returned to Hermes."""
    if depth > 8:
        return "[depth-limited]"
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, bool) or value is None or isinstance(value, (int, float)):
        return value
    if isinstance(value, list):
        return [project_untrusted(item, depth=depth + 1) for item in value[:64]]
    if isinstance(value, dict):
        projected = {}
        for key, item in list(value.items())[:128]:
            if not isinstance(key, str):
                continue
            normalized = key.lower().replace("-", "").replace("_", "")
            if key.lower() in _DROP_KEYS or any(part in normalized for part in
                                                 ("apikey", "token", "secret", "password", "credential", "authorization", "privatekey", "prompt", "task")):
                continue
            projected[key] = project_untrusted(item, depth=depth + 1)
        return projected
    return "[unsupported-value]"


def project_usage(value: Any, *, depth: int = 0) -> Any:
    if depth > 6:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value if value >= 0 else None
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, str):
        return redact_text(value, max_chars=160) if depth else None
    if isinstance(value, list):
        return [project_usage(item, depth=depth + 1) for item in value[:32]]
    if isinstance(value, dict):
        return {key: project_usage(item, depth=depth + 1) for key, item in list(value.items())[:64]
                if isinstance(key, str) and key in _SAFE_USAGE_KEYS}
    return None
