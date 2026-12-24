#!/usr/bin/env python3
"""Fail closed on private-path, real-ID, or high-confidence token-shaped content."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_PATH = re.compile(r"/(?:root|home)/[^\s\"'<>]+|/mnt/[A-Z][A-Za-z0-9_.-]+")
UUID = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
TOKEN = re.compile(r"\b(?:sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9_]{24,}|github_pat_[A-Za-z0-9_]{24,}|xox[baprs]-[A-Za-z0-9-]{24,}|AIza[A-Za-z0-9_-]{28,})\b")
ASSIGNED_SECRET = re.compile(
    r"(?i)\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password|passwd)"
    r"\s*[:=]\s*['\"](?!<|\$\{)[A-Za-z0-9._~+/-]{24,}['\"]"
)


def main() -> int:
    findings: list[tuple[str, str]] = []
    for path in sorted(ROOT.rglob("*")):
        if any(part in {".git", ".pytest_cache", "__pycache__", "node_modules"} for part in path.parts):
            continue
        if path.is_symlink():
            findings.append((str(path.relative_to(ROOT)), "symlink"))
            continue
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            findings.append((str(path.relative_to(ROOT)), "non-text-file"))
            continue
        for label, pattern in (("private-path", PRIVATE_PATH), ("uuid", UUID),
                               ("token-shaped-value", TOKEN), ("assigned-secret", ASSIGNED_SECRET)):
            if pattern.search(text):
                findings.append((str(path.relative_to(ROOT)), label))
    for relative, label in findings:
        print(f"BLOCKED {relative}: {label}")
    if findings:
        print(f"Public-tree policy failed with {len(findings)} finding(s).", file=sys.stderr)
        return 1
    print("Public-tree policy passed: no private-path, UUID, token-shaped, or assigned-secret finding.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
