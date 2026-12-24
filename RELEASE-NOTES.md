# Release notes — 0.1.0-alpha.1

**State:** private alpha candidate; not a public release or Marketplace submission.

This alpha packages an explicit Hermes CLI toolset for native Pi specialist submission, status/result retrieval, usage, cancellation, artifact handoff, and cleanup readiness. Specialist names and dispatch modes are operator-configured; no agent definitions are included. Mutating tools retain native per-call human approval bound to the exact arguments.

## Compatibility and local verification

The observed baseline is Hermes CLI/runtime `1.0.8`, Pi `1.10.0`, `pi-subagents` `0.90.0`, Node.js `22.23.4`, and Python `3.14.9`. The synthetic Python suite passed `63` tests and strict TypeScript `5.9.3` type-checking passed against Pi `1.10.0` types. Hosted CI and isolated repository install/uninstall checks remain to be completed before release readiness can be claimed. See [COMPATIBILITY.md](COMPATIBILITY.md).

The local offline RPC smoke used synthetic requests only. No native specialist task, provider/model call, active plugin enablement, native child-terminal proof, or writer-closure proof was involved or established.

## Known limitations

- No OS sandbox; workspace checks are not a kernel boundary.
- Direct-mode or handoff prompts do not enforce tool permissions or non-mutation.
- Native child-specific terminal evidence and native output-writer closure can remain unverified.
- Adapter-captured reports do not become native output or human acceptance.
- Session cache data persists under the configured root without an automatic retention/deletion policy.
- Compatibility outside the observed baseline is not established; CI matrix targets are not support claims until they pass.

Do not use this alpha with production repositories or sensitive data. See [SECURITY.md](SECURITY.md) and [docs/installation.md](docs/installation.md).
