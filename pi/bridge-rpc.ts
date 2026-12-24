import { appendFileSync, chmodSync, mkdirSync } from "node:fs";
import { isAbsolute, join } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const RPC_VERSION = 1;
const METHODS = new Set(["ping", "status", "manage", "spawn", "steer", "interrupt", "stop", "resume", "cost"]);
const LIFECYCLE_EVENTS = [
  "subagent:async-started",
  "subagent:async-complete",
  "subagent:child-status",
  "subagent:process-terminal",
  "subagent:jobs-changed",
] as const;
const DROPPED_KEYS = new Set([
  "argv", "command", "env", "environment", "prompt", "task", "raw", "stderr", "stdout",
  "transcript", "auth", "authorization", "token", "secret", "password",
]);

function redactText(value: string): string {
  return value
    .slice(0, 12_000)
    .replace(/\b(authorization\s*[:=]\s*bearer)\s+[^\s,;]+/gi, "$1 [REDACTED]")
    .replace(/\b(bearer)\s+[A-Za-z0-9._~+/-]+=*/gi, "$1 [REDACTED]")
    .replace(/\b(api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password|passwd|secret)(\s*[:=]\s*)(['"]?)[^\s,'"]+/gi, "$1$2[REDACTED]")
    .replace(/\b(?:sk-[A-Za-z0-9_-]{12,}|gh[pousr]_[A-Za-z0-9_]{12,}|github_pat_[A-Za-z0-9_]{12,}|xox[baprs]-[A-Za-z0-9-]{12,}|AIza[A-Za-z0-9_-]{20,})\b/g, "[REDACTED]");
}

function safeOutput(value: unknown, key = "", depth = 0): unknown {
  if (depth > 8) return "[depth-limited]";
  const normalizedKey = key.toLowerCase().replace(/[-_]/g, "");
  if (DROPPED_KEYS.has(key.toLowerCase()) || ["apikey", "token", "secret", "password", "credential", "authorization", "privatekey", "prompt", "task"].some((part) => normalizedKey.includes(part))) return undefined;
  if (typeof value === "string") return redactText(value);
  if (typeof value === "number" || typeof value === "boolean" || value === null) return value;
  if (Array.isArray(value)) return value.slice(0, 64).map((item) => safeOutput(item, "", depth + 1));
  if (value && typeof value === "object") {
    const output: Record<string, unknown> = {};
    for (const [field, item] of Object.entries(value as Record<string, unknown>).slice(0, 128)) {
      const safe = safeOutput(item, field, depth + 1);
      if (safe !== undefined) output[field] = safe;
    }
    return output;
  }
  return "[unsupported-value]";
}

function appendSecure(path: string, value: unknown): void {
  const line = `${JSON.stringify(value)}\n`;
  if (Buffer.byteLength(line, "utf8") > 512 * 1024) throw new Error("Bridge record exceeds the bounded size limit");
  appendFileSync(path, line, { encoding: "utf8", mode: 0o600 });
  chmodSync(path, 0o600);
}

export default function hermesPiBridgeRpc(pi: ExtensionAPI) {
  const bridgeDir = process.env.HERMES_PI_BRIDGE_DIR;
  if (!bridgeDir || !isAbsolute(bridgeDir)) throw new Error("HERMES_PI_BRIDGE_DIR must be an absolute path");
  mkdirSync(bridgeDir, { recursive: true, mode: 0o700 });
  const eventsPath = join(bridgeDir, "events.jsonl");
  const resultsPath = join(bridgeDir, "results.jsonl");

  for (const eventName of LIFECYCLE_EVENTS) {
    pi.events.on(eventName, (value: unknown) => {
      const event: Record<string, unknown> = { event: eventName };
      if (value && typeof value === "object") {
        const source = value as Record<string, unknown>;
        for (const key of ["runId", "id", "childId", "childRunId", "state", "status", "agent", "index"]) {
          const item = source[key];
          if (typeof item === "string" || typeof item === "number" || typeof item === "boolean") event[key] = item;
        }
      }
      appendSecure(eventsPath, event);
    });
  }

  pi.registerCommand("hermes-pi-bridge-rpc", {
    description: "Correlated, narrow bridge to the native pi-subagents v1 RPC event bus",
    handler: async (args) => {
      let input: unknown;
      try {
        input = JSON.parse(args);
      } catch {
        throw new Error("Bridge RPC command requires JSON");
      }
      if (!input || typeof input !== "object" || Array.isArray(input)) throw new Error("Bridge RPC request must be an object");
      const request = input as Record<string, unknown>;
      if (request.version !== RPC_VERSION) throw new Error("Unsupported bridge RPC version");
      if (typeof request.requestId !== "string" || !request.requestId.trim() || /[\r\n]/.test(request.requestId)) {
        throw new Error("RPC requestId must be a non-empty string without newlines");
      }
      if (typeof request.method !== "string" || !METHODS.has(request.method)) throw new Error("Unsupported pi-subagents RPC method");
      if (request.params !== undefined && (!request.params || typeof request.params !== "object" || Array.isArray(request.params))) {
        throw new Error("RPC params must be an object");
      }
      const timeoutMs = typeof request.timeoutMs === "number"
        ? Math.max(1_000, Math.min(180_000, Math.floor(request.timeoutMs)))
        : 30_000;
      const requestId = request.requestId;
      const method = request.method;
      const started = Date.now();
      const reply = await new Promise<unknown>((resolve, reject) => {
        let unsubscribe: (() => void) | undefined;
        const timer = setTimeout(() => {
          unsubscribe?.();
          reject(new Error(`Bridge RPC reply timed out after ${timeoutMs}ms`));
        }, timeoutMs);
        unsubscribe = pi.events.on(`subagents:rpc:v1:reply:${requestId}`, (value: unknown) => {
          if (!value || typeof value !== "object") return;
          const candidate = value as Record<string, unknown>;
          if (candidate.requestId !== requestId || candidate.method !== method || candidate.version !== RPC_VERSION) return;
          clearTimeout(timer);
          unsubscribe?.();
          resolve(candidate);
        });
        pi.events.emit("subagents:rpc:v1:request", {
          version: RPC_VERSION,
          requestId,
          method,
          ...(request.params !== undefined ? { params: request.params } : {}),
        });
      });
      const safeReply = safeOutput(reply);
      appendSecure(resultsPath, {
        version: RPC_VERSION,
        requestId,
        method,
        elapsedMs: Date.now() - started,
        ...(safeReply && typeof safeReply === "object" ? safeReply as Record<string, unknown> : { success: false }),
      });
    },
  });
}
