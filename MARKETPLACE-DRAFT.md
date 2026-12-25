# Plugin catalog listing draft

- **Name:** Hermes Pi Specialist Bridge
- **Identifier:** `hermes-pi-specialist-bridge`
- **Version:** `0.1.0-alpha.2`
- **Category:** Developer tools / workflow integration
- **Maintainer:** Micah Jatau (`micahjatau`)
- **License:** Apache-2.0
- **Status:** Draft listing copy for a separate, human-reviewed PR to `NousResearch/hermes-agent`; upstream submission and review status live in that PR.

## Short description

Expose explicitly invoked, operator-configured Pi specialist workflows as a small interactive Hermes CLI toolset while preserving native Hermes approvals and Pi execution semantics. Declares Hermes Agent `>=1.1.0` and uses the public Hermes Python SDK; Hermes `1.0.8` is below the declared floor. The plugin manifest and repository license identify Apache-2.0; catalog and security evidence must be checked against the exact pinned release commit.

## Listing body

The Hermes Pi Specialist Bridge connects Hermes tool calls to the native Pi/`pi-subagents` RPC event bus. It offers specialist discovery, explicit submit, run status/result, usage, cancellation, verified artifact handoff, and cleanup readiness. It is intended for interactive local Hermes CLI sessions; the toolset defaults to that surface, and hooks plus handlers block messaging, API, cron, one-shot, delegated, and background calls.

Specialist names and dispatch modes are configured by the operator. Mutating calls use Hermes' native per-call approval hook with a fresh nonce-scoped rule key bound to the exact arguments. The plugin does not add automatic dispatch, a custom task scheduler, or an OS sandbox. Workspace checks validate plugin paths but do not restrict the host process at the operating-system level. Explicit host-wide Hermes `--yolo` or `approvals.mode: off` bypasses are unsupported; the bridge cannot override them.

Security/operational disclosure: the plugin starts Pi using Hermes' `python_subprocess` facility with a fixed argv and no shell; Pi RPC hosts are long-lived and tied to session lifecycle, not scheduled background jobs. The plugin reads operator-configured agent definitions and workspaces, but `workspace_root` is path validation, not an OS sandbox: Pi and its agents run with host-user permissions and may access other files or use external networks according to their configuration. Provider/model authentication is configured separately in Pi; the bridge does not read or store provider credentials and sends no telemetry. Per-conversation/workspace session cache persists under the configured root without automatic retention or deletion. Keep native Hermes per-call approvals enabled; explicit host-wide `--yolo` or `approvals.mode: off` is unsupported. Alpha.1's MEDIUM scan finding does not establish alpha.2's result; consult the exact release-commit scan. The disabled validation did not run a native specialist or invoke a live provider/model.

Execution completion, terminal evidence, artifact integrity, semantic review, and human acceptance are reported separately. Read all child content as untrusted. Start only with a disposable synthetic workspace.

## Submission gates

Before any catalog submission, confirm the immutable source SHA, Apache-2.0 and provenance attribution, dependency inventory, security scan, compatibility matrix, hosted CI results, isolated repository-install report, and vulnerability-reporting instructions. Do not imply production readiness or guarantee native writer/child termination. Catalog acceptance remains subject to Hermes maintainer review.
