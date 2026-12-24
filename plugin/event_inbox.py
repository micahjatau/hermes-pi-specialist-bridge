"""Lossless JSONL event and reply inbox with bounded reads and correlation."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Callable

Predicate = Callable[[dict], bool]


class ProtocolError(RuntimeError):
    """Malformed or inconsistent bridge protocol data."""


class JsonlInbox:
    """Incremental reader which retains partial bytes and every unmatched event.

    A successful ``take`` consumes only the single matching record. Snapshot is
    non-consuming, so looking for one event never drops other queued events.
    """

    def __init__(self, path: Path, offset: int = 0, max_file_bytes: int = 8 * 1024 * 1024) -> None:
        self.path = Path(path)
        self.offset = offset
        self.max_file_bytes = max_file_bytes
        self.partial = b""
        self.pending: list[dict] = []
        self.malformed_lines = 0

    def ingest(self) -> int:
        if not self.path.exists():
            return 0
        size = self.path.stat().st_size
        if size > self.max_file_bytes:
            raise ProtocolError("bridge JSONL file exceeded the bounded read limit")
        if size < self.offset:
            raise ProtocolError("bridge JSONL file was truncated; refusing to lose queued events")
        with self.path.open("rb") as stream:
            stream.seek(self.offset)
            chunk = stream.read()
            self.offset = stream.tell()
        if not chunk:
            return 0
        rows = (self.partial + chunk).split(b"\n")
        self.partial = rows.pop()
        added = 0
        for raw in rows:
            if not raw.strip():
                continue
            try:
                value = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self.malformed_lines += 1
                continue
            if isinstance(value, dict):
                self.pending.append(value)
                added += 1
            else:
                self.malformed_lines += 1
        return added

    def snapshot(self) -> list[dict]:
        self.ingest()
        return list(self.pending)

    def take(self, predicate: Predicate) -> dict | None:
        self.ingest()
        for index, event in enumerate(self.pending):
            if predicate(event):
                return self.pending.pop(index)
        return None

    def take_rpc_reply(self, request_id: str) -> dict | None:
        record = self.take(lambda row: row.get("requestId") == request_id
                           and isinstance(row.get("method"), str))
        if record is not None:
            self.compact()
        return record

    def compact(self) -> None:
        """Remove only consumed rows; unmatched JSON and partial bytes are retained."""
        payload = b"".join((json.dumps(row, ensure_ascii=True, separators=(",", ":")).encode("utf-8") + b"\n")
                           for row in self.pending) + self.partial
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = self.path.with_name(self.path.name + ".compact.tmp")
        with temporary.open("wb") as stream:
            os.chmod(temporary, 0o600)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.path)
        os.chmod(self.path, 0o600)
        self.offset = len(payload)

    def take_lifecycle(self, event_name: str, run_id: str,
                       predicate: Predicate | None = None) -> dict | None:
        def matches(row: dict) -> bool:
            if row.get("event") != event_name or run_id not in (row.get("runId"), row.get("id")):
                return False
            return predicate(row) if predicate else True
        return self.take(matches)
