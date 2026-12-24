# Architecture and evidence model

## Component flow

```text
Hermes tool call
  -> plugin schema/handler and approval hook
  -> Python bridge validates settings, workspace, and exact run identity
  -> one Pi RPC host for (Hermes conversation, canonical workspace)
  -> bundled Pi extension command over stdin/JSONL
  -> native `pi-subagents` RPC event bus
  -> native spawn / managed worktree run / status / result / cost / stop / manage
```

The extension is loaded only into the Pi process launched by the bridge. RPC messages carry a version, request ID, method, and bounded params. Replies are matched by exact request ID, method, and version; lifecycle events are retained until correlated. Prompts are sent over stdin, not included in process arguments. The subprocess uses `shell=False` and an explicit environment allowlist.

## Session identity and recovery

The host pool key is a SHA-256 of the Hermes conversation identifier and canonical workspace path. A Pi session directory is persistent under the configured `session_root`. The same conversation/workspace can resume retained session data after bridge/Gateway service recreation, subject to native Pi availability and filesystem retention. A different conversation or workspace gets a different key. The bridge does not provide a global run-ID index. The test suite checks service recreation and conversation isolation with synthetic files; it does not claim to emulate every Gateway restart scenario.

The cache is durable and has no automatic retention or deletion policy. Configure it under an owner-controlled directory with restrictive permissions and a backup/retention policy appropriate to the workspace. The plugin's cleanup tool does not delete cache files, worktrees, or branches.

## Tool behavior

- `pi_specialist_list`: lists configured name/mode pairs intersected with files in the configured user-scope agent directory; it does not start Pi.
- `pi_specialist_submit`: validates a configured agent and workspace, then uses native `spawn` for `direct` or `runs.run` with `worktree: true` for `worktree` mode.
- `pi_specialist_status` / `pi_specialist_result`: query native status and project bounded evidence. Retained metadata can provide an adapter-owned parsed-report capture when native output is empty.
- `pi_specialist_handoff`: verifies an explicit SHA-256 manifest, creates unique read-only snapshots, reopens and verifies them, then explicitly submits them to the configured direct-mode review specialist.
- `pi_specialist_cancel`: requests native stop; acknowledgement does not imply terminal state.
- `pi_specialist_usage`: returns bounded usage and labels its scope according to native evidence.
- `pi_specialist_cleanup`: inspects cleanup or points to the native Pi management UI. It never performs deletion or shell/Git cleanup itself.

Submit, handoff, cancel, and cleanup `apply` are guarded by a Hermes `pre_tool_call` approval hook. Its rule key includes the SHA-256 of canonical JSON arguments. Only the native human-selected one-call approval can authorize that exact call.

## Evidence fields are not interchangeable

1. A successful RPC or a submission receipt is not execution completion.
2. Outer workflow completion is not child-specific process termination.
3. Process absence, a stable file, or adapter readback is not proof of native output writer closure.
4. A native child report is untrusted content. Adapter capture identifies its source, owner, size, and digest; it does not turn it into native output.
5. A verified artifact snapshot is not semantic acceptance.
6. A semantic `PASS` is not a separate human acceptance decision.

Missing evidence remains missing/unknown. These limits are part of the alpha contract; do not infer stronger guarantees from a successful integration test or a semantic verdict.
