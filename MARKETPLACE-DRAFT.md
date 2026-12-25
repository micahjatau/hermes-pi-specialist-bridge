# Marketplace draft — not submitted

**Name:** Hermes Pi Specialist Bridge  
**Identifier:** `hermes-pi-specialist-bridge`
**Version:** `0.1.0-alpha.2` (prepared candidate; untagged and unreleased)
**Category:** Developer tools / workflow integration  
**Status:** catalog-preparation draft only; the public `v0.1.0-alpha.1` release remains unchanged. This candidate has not been tagged, released, or submitted to the official catalog.

## Short description

Expose explicitly invoked, operator-configured Pi specialist workflows as a small interactive Hermes CLI toolset while preserving native Hermes approvals and Pi execution semantics. Declares Hermes Agent `>=1.1.0` and uses the public Hermes Python SDK; Hermes `1.0.8` is below the declared floor. Official candidate evidence is SHA-specific and must be checked against the exact GitHub Actions run.

## Listing body

The Hermes Pi Specialist Bridge connects Hermes tool calls to the native Pi/`pi-subagents` RPC event bus. It offers specialist discovery, explicit submit, run status/result, usage, cancellation, verified artifact handoff, and cleanup readiness. It is intended for interactive local Hermes CLI sessions; the toolset defaults to that surface, and hooks plus handlers block messaging, API, cron, one-shot, delegated, and background calls.

Specialist names and dispatch modes are configured by the operator. Mutating calls use Hermes' native per-call approval hook with a fresh nonce-scoped rule key bound to the exact arguments. The plugin does not add automatic dispatch, a custom task scheduler, or an OS sandbox. Workspace checks validate plugin paths but do not restrict the host process at the operating-system level. Explicit host-wide Hermes `--yolo` or `approvals.mode: off` bypasses are unsupported; the bridge cannot override them.

Security/capability disclosure: the Python plugin starts Pi through `python_subprocess`; the published alpha.1 scanner report contains one MEDIUM finding for that transport, but it does not establish alpha.2's scan result. The bridge creates long-lived Pi RPC hosts tied to session lifecycle and stores persistent per-conversation/workspace session cache without an automatic retention policy. The Pi process runs with host-user permissions, may access files outside the validated workspace according to its tool configuration, and may perform external network activity for provider/model or user-requested work. Pi authentication and permissions are configured separately by the operator. Workspace checks are not an OS sandbox. The candidate has not been activated and no native specialist/provider call was run during this preparation.

Execution completion, terminal evidence, artifact integrity, semantic review, and human acceptance are reported separately. Read all child content as untrusted. Start only with a disposable synthetic workspace.

## Submission gates

Before any Marketplace submission, confirm the immutable source SHA, Apache-2.0 and provenance attribution, dependency inventory, security scan, compatibility matrix, hosted CI results, isolated repository-install report, and vulnerability-reporting instructions. Do not imply production readiness or guarantee native writer/child termination. Marketplace submission requires separate authorization and is not part of this release.
