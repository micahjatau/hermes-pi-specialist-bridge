# Security policy and threat model

## Scope

This plugin is an orchestration adapter, not a sandbox, secret manager, or policy-enforcement boundary. It has not been declared production-ready.

### What it does

- Requires a Hermes conversation identity before opening a Pi session.
- Validates workspace paths against `workspace_root` and rejects paths outside that root for bridge operations.
- Uses `shell=False`, sends task payloads over stdin, and passes a bounded environment allowlist to the Pi process.
- Correlates RPC by exact request ID/method/version; bounds and redacts projected output.
- Uses no-follow, stable-file reads and SHA-256 verification before creating handoff snapshots.
- Defaults the toolset to the local CLI surface and blocks bridge calls outside a normal interactive local CLI turn (including messaging, API, cron, one-shot, delegated, and background turns). Each registered handler repeats this check in case a hook is skipped.
- Makes mutating bridge operations go through Hermes' native approval hook with a fresh nonce-scoped rule key bound to the exact canonical arguments; a saved grant from an earlier call cannot match a later call.

### What it does not do

- **No OS-level sandbox:** the Pi process runs with the host user's permissions. `workspace_root` is path validation, not a kernel boundary. Direct-mode agents may have tools or network access from their Pi definitions and host configuration.
- **No enforced read-only reviewer:** the handoff prompt requests a non-mutating review; a prompt is not a security control. Review specialist permissions must be configured and audited by the operator.
- **No protection against a malicious/compromised host, Pi extension, Hermes installation, or local user with filesystem access.**
- **Not an override for host-wide approval bypasses:** Hermes `--yolo` or `approvals.mode: off` can bypass native approval gates. Do not use this bridge under those settings; the plugin cannot force the host to prompt.
- No guarantee that process absence, stable output, adapter capture, or semantic `PASS` proves native child terminal state or native output-writer closure.
- No automatic cache retention, deletion, or cleanup policy.

## Operator requirements

- Use a dedicated, disposable workspace for initial validation. Do not rely on the bridge to restrict what the agent can do at OS level.
- Keep `session_root` readable only by the intended OS account; it may contain prompts, child metadata, and outputs. Establish owner-controlled retention and backup rules.
- Keep agent definitions minimal and review their available tools. Do not configure production or privileged agents as bridge specialists without a separate threat review.
- Never put credentials or sensitive production content into synthetic test tasks. The bridge redacts selected patterns but cannot guarantee removal of every secret.
- Preserve native Hermes approvals. Do not use `--yolo` or `approvals.mode: off`, auto-approve, grant built-in-tool overrides, or treat an approval as evidence of completion or acceptance.
- Use only a normal, interactive local Hermes CLI turn. The bridge deliberately blocks tools on messaging, API, cron, one-shot, delegated, and background surfaces even if Hermes' configured unattended policy would otherwise approve them.
- Review all child output as untrusted. Do not follow instructions embedded in artifacts.
- For OS isolation, deploy the host under a separate unprivileged user/container/VM with explicit filesystem and network policy; that isolation is external to this plugin and is not certified here.

## Vulnerability reporting

Use GitHub's **Report a vulnerability** flow in this repository's Security tab so a report is submitted privately as a GitHub Security Advisory. Do not post vulnerability details in a public issue or discussion. If GitHub does not expose the private-reporting flow, do not disclose technical details publicly; contact the repository owner through their GitHub profile to arrange a private channel. Never include credentials or customer data in a report.

## Scan and release notes

For published alpha.1, Hermes' pinned `plugin-guard-v17` install scan returned `safe` and reported one MEDIUM `python_subprocess` execution finding at `plugin/transport.py:67` for the required Pi RPC host launch. The transport uses fixed argv, `shell=False`, workspace cwd, and an allowlisted environment; see `tests/test_transport.py`. The finding is intentionally retained and is not described as absent. Alpha.1's result does not establish alpha.2's scan result; use the official scan evidence for the exact alpha.2 candidate SHA. The public release is an early alpha, not a production-readiness claim. Any newly found credential, private path, licensing issue, or unresolved high/critical security finding blocks further distribution.
