# Release candidate specification

## Goal

Package the already implemented Hermes-to-Pi specialist bridge as a minimal, non-activated, publicly reviewable alpha candidate. Preserve native Hermes approval and Pi/`pi-subagents` execution semantics; do not add orchestration, admission control, or infrastructure behavior.

## Requirements

1. The distributable tree contains only bridge source, a Pi RPC extension, synthetic tests/fixtures, and public documentation/build metadata. It contains no private infrastructure paths, project-specific names, owner-specific agent files/configuration, real run/session identifiers, transcripts, credentials, or historical evidence.
2. Specialist names and modes are user-configured. The package must not require or ship any particular specialist definition. Definitions are discovered only in the configured user-scope agent directory.
3. Mutating submission, handoff, cancellation, and cleanup-apply operations use Hermes' SDK `RequestApproval` decision bound to the exact canonical arguments. Each request uses a fresh nonce-scoped rule key so a prior session/permanent grant cannot approve a later call. The bridge fails closed outside a normal interactive local Hermes CLI turn (including messaging, API, cron, one-shot, delegated/background turns) and rechecks the surface in every tool handler. Explicit host-wide `--yolo` or `approvals.mode: off` remains an operator-controlled native bypass and is unsupported for bridge use; the plugin must not claim to override it.
4. Workspace checks, bounded/redacted projections, exact-run correlation, artifact digest checks, no-follow reads, adapter-capture provenance, and explicit distinctions among lifecycle/terminal/artifact/semantic evidence remain intact.
5. The adapter does not claim an OS sandbox, native child-writer closure, or universal semantic acceptance. Session-local recovery and cache retention boundaries are documented.
6. Production runtime has no new Python or Node package dependency. Hermes, Pi, and `pi-subagents` remain external host prerequisites.
7. Checks are reproducible without network, credentials, live service access, package installation, or specialist execution when run against a prepared checkout. CI may provision pinned test/type-check tooling in its isolated runner.
8. The original implementation scope was alpha-only and excluded install/enablement, remote repository creation, push, Marketplace submission, and publication. A separate owner-authorized GitHub prerelease process is documented in `PUBLICATION.md`; it does not change the feature freeze or approve Marketplace submission.

## Acceptance criteria

- Generic SDK plugin manifest and config schema; no owner-specific names or paths. Manifest declares `requires_hermes: ">=1.1.0"`, the first Hermes release identified by upstream docs as shipping the SDK; official validator and hosted evidence must be checked for the exact candidate SHA. Tool defaults and runtime guards limit bridge operations to interactive local Hermes CLI turns.
- Synthetic-only tests pass for approval binding, transport, lifecycle correlation, result/acceptance projection, artifact integrity, session recovery/isolation, runtime provenance, and plugin registration.
- TypeScript extension type-checks against the documented Pi API version.
- Secret/private-reference scan returns no unapproved findings; dependency/license and upstream source provenance are documented with unresolved questions explicit.
- Install, configure, upgrade, rollback, uninstall, compatibility, security, and release instructions are present.
- The distributable source tree is cleanly separable from private acceptance evidence; no private evidence is copied into a public archive.
