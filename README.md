# Hermes Pi Specialist Bridge

**Version:** `0.1.0-alpha.1` · **Status:** private alpha candidate; not a public release or Marketplace listing.

A small Hermes plugin that exposes explicit, approval-gated tools for working with user-configured Pi specialist definitions. It forwards calls through a narrow JSONL RPC extension to the native Pi/`pi-subagents` event bus. It does not replace Pi execution, add an agent runtime, or schedule work.

## Design boundaries

- Eight tools in the `pi_specialist` toolset; two hooks: exact-call native approval and session-finalize host close.
- Names and dispatch modes are configured by the operator. No personal agent definitions are included.
- `direct` uses native Pi `spawn`; `worktree` uses the native `runs.run` path with `worktree: true`. These select API paths, **not access-control levels**.
- Submit, artifact handoff, cancellation, and cleanup `apply` use Hermes' native per-call human approval. The approval digest is bound to the exact canonical arguments. No automatic dispatch or persistent approval is added.
- `workspace_root` is path validation, not an OS sandbox. Pi and its agents run with the host user's permissions and may have other tools or network access according to the host configuration.
- Handoff snapshots are adapter-created, SHA-256 verified, no-follow read, and read-only. The target specialist receives a non-mutating task prompt, but the prompt is not a security boundary.
- Run completion, child/outer terminal evidence, output-writer closure, adapter readback, artifact integrity, semantic review, and human acceptance are separate facts.

See [architecture](docs/architecture.md), [configuration](docs/configuration.md), [security](SECURITY.md), and [compatibility](COMPATIBILITY.md).

## CLI scope

This candidate is intended for Hermes CLI sessions only and has no web or desktop UI. The plugin registers Hermes tools but does not technically enforce the interface boundary; operators must not expose the toolset to non-CLI sessions or add it to a global default. When an authorized CLI session should expose this toolset, use the session-scoped flag:

```sh
hermes chat --toolsets pi_specialist
```

The host treats `--toolsets` as a session selection. If other toolsets are needed, verify the host's session behavior and specify them deliberately rather than widening global defaults.

## Prerequisites and verification status

The observed baseline is Hermes Agent `1.0.8`, Pi `1.10.0`, `pi-subagents` `0.90.0`, Node.js `22.23.4`, and Python `3.14.9`. The synthetic Python suite passed **63 tests** on Python `3.14.9`, and the Pi extension type-check passed with TypeScript `5.9.3` against Pi `1.10.0` types. The workflow targets Python `3.10`–`3.14`, but support for other versions is not claimed until hosted CI has passed on those versions. See the exact matrix and limitations in [COMPATIBILITY.md](COMPATIBILITY.md).

No additional Python or Node package is required at plugin runtime. Hermes, Pi, and the configured Pi extensions remain external prerequisites. See [DEPENDENCIES.md](DEPENDENCIES.md) and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

The local RPC smoke used synthetic requests only. It did not run a native specialist, establish native child-terminal or writer-closure evidence, or alter an active Hermes/Pi installation. Hosted CI and an isolated repository-based install/uninstall check remain release-verification steps.

## Installation status

No active installation or enable action has been performed. This private alpha is not for production repositories or sensitive data. Use the staged steps in [installation and rollback](docs/installation.md) only in an explicitly authorized, isolated environment. Do not point the bridge at a production checkout unless its owner explicitly authorizes that scope.

## License and provenance

Copyright 2026 Micah Jatau. This project is licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE), [third-party notices](THIRD-PARTY-NOTICES.md), and [source provenance](PROVENANCE.md). The license applies only to this project; separate host and tool dependencies retain their own licenses.
