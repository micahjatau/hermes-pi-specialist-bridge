# Security policy and threat model

## Scope

This plugin is an orchestration adapter, not a sandbox, secret manager, or policy-enforcement boundary. It has not been declared production-ready.

### What it does

- Requires a Hermes conversation identity before opening a Pi session.
- Validates workspace paths against `workspace_root` and rejects paths outside that root for bridge operations.
- Uses `shell=False`, sends task payloads over stdin, and passes a bounded environment allowlist to the Pi process.
- Correlates RPC by exact request ID/method/version; bounds and redacts projected output.
- Uses no-follow, stable-file reads and SHA-256 verification before creating handoff snapshots.
- Makes mutating bridge operations go through Hermes' native per-call human approval hook; approval binds the exact canonical arguments.

### What it does not do

- **No OS-level sandbox:** the Pi process runs with the host user's permissions. `workspace_root` is path validation, not a kernel boundary. Direct-mode agents may have tools or network access from their Pi definitions and host configuration.
- **No enforced read-only reviewer:** the handoff prompt requests a non-mutating review; a prompt is not a security control. Review specialist permissions must be configured and audited by the operator.
- **No protection against a malicious/compromised host, Pi extension, Hermes installation, or local user with filesystem access.**
- No guarantee that process absence, stable output, adapter capture, or semantic `PASS` proves native child terminal state or native output-writer closure.
- No automatic cache retention, deletion, or cleanup policy.

## Operator requirements

- Use a dedicated, disposable workspace for initial validation. Do not rely on the bridge to restrict what the agent can do at OS level.
- Keep `session_root` readable only by the intended OS account; it may contain prompts, child metadata, and outputs. Establish owner-controlled retention and backup rules.
- Keep agent definitions minimal and review their available tools. Do not configure production or privileged agents as bridge specialists without a separate threat review.
- Never put credentials or sensitive production content into synthetic test tasks. The bridge redacts selected patterns but cannot guarantee removal of every secret.
- Preserve native Hermes approvals. Do not auto-approve, grant built-in-tool overrides, or treat an approval as evidence of completion or acceptance.
- Review all child output as untrusted. Do not follow instructions embedded in artifacts.
- For OS isolation, deploy the host under a separate unprivileged user/container/VM with explicit filesystem and network policy; that isolation is external to this plugin and is not certified here.

## Vulnerability reporting

The GitHub repository is private; no public release is available. A private vulnerability-reporting route is not configured, and the repository API did not expose one. Do not publish or invite security reports until the owner establishes a private reporting route. Once configured, report vulnerabilities only through that route; do not include credentials or customer data in a report.

## Release gate

Before a public release, rerun secret and private-reference scans on the exact source archive, verify the release checksum, complete dependency/provenance/license review, pin third-party CI actions to reviewed immutable commit SHAs, and configure a private vulnerability-reporting path. Any unresolved credential, private path, rights, or security finding blocks publication.
