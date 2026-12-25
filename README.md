# Hermes Pi Specialist Bridge

**Latest published:** `0.1.0-alpha.1` · **Prepared candidate:** `0.1.0-alpha.2` (untagged, unreleased, and not submitted to the Hermes catalog).

A small Hermes plugin that exposes explicit, approval-gated tools for working with user-configured Pi specialist definitions. It forwards calls through a narrow JSONL RPC extension to the native Pi/`pi-subagents` event bus. It does not replace Pi execution, add an agent runtime, or schedule work.

## Install (disabled by default)

Prerequisites for the prepared alpha.2 candidate: Hermes Agent `>=1.1.0` (public Python SDK), Pi `1.10.0`, `pi-subagents` `0.90.0`, and Node.js `22.23.4` for the Pi extension. The published alpha.1 release was verified on Hermes `1.0.8`; the untagged alpha.2 candidate declares a `1.1.0` minimum and is not supported on 1.0.8. The install example below still resolves the unchanged alpha.1 tag and leaves it disabled:

```sh
RELEASE_COMMIT_SHA="$(git ls-remote --exit-code \
  https://github.com/micahjatau/hermes-pi-specialist-bridge.git \
  refs/tags/v0.1.0-alpha.1 | awk 'NR == 1 { print $1 }')"
test "${#RELEASE_COMMIT_SHA}" -eq 40
hermes plugins install micahjatau/hermes-pi-specialist-bridge \
  --ref "$RELEASE_COMMIT_SHA" --no-deps --no-enable
hermes plugins doctor --ci hermes-pi-specialist-bridge
hermes plugins validate "${HERMES_HOME:-$HOME/.hermes}/plugins/hermes-pi-specialist-bridge"
hermes plugins list
```

Configure `workspace_root`, `agent_dir`, `session_root`, and `specialists` before any authorized enablement. Keep Hermes' native per-call approvals enabled; do not grant built-in-tool overrides. The install smoke intentionally stopped with the plugin disabled. See [installation and rollback](docs/installation.md) for staged operator steps.

## Design boundaries

- Eight tools in the `pi_specialist` toolset; two hooks: exact-call native approval and session-finalize host close.
- Names and dispatch modes are configured by the operator. No personal agent definitions are included.
- `direct` uses native Pi `spawn`; `worktree` uses the native `runs.run` path with `worktree: true`. These select API paths, **not access-control levels**.
- Submit, artifact handoff, cancellation, and cleanup `apply` use Hermes' native approval hook with a fresh nonce-scoped rule key bound to the exact canonical arguments; a prior saved grant cannot match a later call. No automatic dispatch is added.
- `workspace_root` is path validation, not an OS sandbox. Pi and its agents run with the host user's permissions and may have other tools or network access according to the host configuration.
- Handoff snapshots are adapter-created, SHA-256 verified, no-follow read, and read-only. The target specialist receives a non-mutating task prompt, but the prompt is not a security boundary.
- Run completion, child/outer terminal evidence, output-writer closure, adapter readback, artifact integrity, semantic review, and human acceptance are separate facts.

See [architecture](docs/architecture.md), [configuration](docs/configuration.md), [security](SECURITY.md), and [compatibility](COMPATIBILITY.md).

## CLI scope

This plugin is intended for normal interactive Hermes CLI sessions only and has no web or desktop UI. Its toolset defaults to the CLI surface; the pre-tool hook and every registered handler fail closed outside an interactive local CLI turn, including messaging, API, cron, one-shot, delegated, and background turns. When an authorized CLI session should expose the toolset, use the session-scoped flag:

```sh
hermes chat --toolsets pi_specialist
```

The host treats `--toolsets` as a session selection. If other toolsets are needed, verify the host's session behavior and specify them deliberately rather than widening global defaults.

## Verification and limitations

Those hosted CI and installation-smoke results apply only to the published alpha.1 baseline. The untagged alpha.2 candidate has migrated to Hermes SDK declarations and declares Hermes `>=1.1.0`; its local synthetic suite passed (`67 passed` on Python `3.14` against the pinned SDK source). Official checks are SHA-specific; use the hosted Actions runs for the exact alpha.2 candidate instead of inferring compatibility from alpha.1. See [compatibility](COMPATIBILITY.md) and [release notes](RELEASE-NOTES.md) for the evidence boundary.

The smoke's orderly-shutdown and drained-reader fields are adapter-side observations, not proof of native child-terminal state or native output-writer closure. No native specialist task or live provider/model call was made. This alpha has no OS sandbox, is not certified for production or sensitive data, and does not enforce read-only reviewer permissions. Session cache data persists under the configured root without an automatic retention/deletion policy. The bridge cannot override Hermes' explicit host-wide `--yolo` or `approvals.mode: off`; those settings are unsupported for bridge use. See [SECURITY.md](SECURITY.md).

## License and provenance

Copyright 2026 Micah Jatau. This project is licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE), [third-party notices](THIRD-PARTY-NOTICES.md), and [source provenance](PROVENANCE.md). The license applies only to this project; separate host and tool dependencies retain their own licenses. This project is not affiliated with or endorsed by Hermes, Pi, or `pi-subagents` maintainers.
