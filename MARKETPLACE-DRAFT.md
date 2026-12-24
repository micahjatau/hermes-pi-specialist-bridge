# Marketplace draft — not submitted

**Name:** Hermes Pi Specialist Bridge  
**Identifier:** `pi-specialist-bridge`  
**Version:** `0.1.0-alpha.1`  
**Category:** Developer tools / workflow integration  
**Status:** draft only; the project has a public GitHub alpha prerelease, but no Hermes Marketplace submission has been made.

## Short description

Expose explicitly invoked, operator-configured Pi specialist workflows as a small Hermes CLI toolset while preserving native Hermes approvals and Pi execution semantics.

## Listing body

The Hermes Pi Specialist Bridge connects Hermes tool calls to the native Pi/`pi-subagents` RPC event bus. It offers specialist discovery, explicit submit, run status/result, usage, cancellation, verified artifact handoff, and cleanup readiness.

Specialist names and dispatch modes are configured by the operator. Mutating calls require Hermes' native per-call human approval bound to the exact arguments. The plugin does not add automatic dispatch, a custom task scheduler, or an OS sandbox. Workspace checks validate plugin paths but do not restrict the host process at the operating-system level.

Execution completion, terminal evidence, artifact integrity, semantic review, and human acceptance are reported separately. Read all child content as untrusted. Start only with a disposable synthetic workspace.

## Submission gates

Before any Marketplace submission, confirm the immutable source SHA, Apache-2.0 and provenance attribution, dependency inventory, security scan, compatibility matrix, hosted CI results, isolated repository-install report, and vulnerability-reporting instructions. Do not imply production readiness or guarantee native writer/child termination. Marketplace submission requires separate authorization and is not part of this release.
