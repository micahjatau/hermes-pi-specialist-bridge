# Release notes

## 0.1.0-alpha.2 — untagged catalog-preparation candidate

**State:** preparation only; not tagged, released, or submitted. The candidate uses the Hermes Python SDK and declares Hermes `>=1.1.0`. Its local synthetic suite passed (`67 passed` on Python `3.14` against the pinned SDK source). Official manifest, admission, Plugin Doctor, scan, and hosted CI evidence is specific to the exact candidate SHA; consult that SHA's GitHub Actions runs rather than infer results from alpha.1. See [COMPATIBILITY.md](COMPATIBILITY.md) for the evidence boundary.

## 0.1.0-alpha.1 — public GitHub prerelease

**State:** public GitHub prerelease; not submitted to the Hermes Marketplace.

This alpha packages an explicit Hermes CLI toolset for native Pi specialist submission, status/result retrieval, usage, cancellation, artifact handoff, and cleanup readiness. Specialist names and dispatch modes are operator-configured; no agent definitions are included. Mutating tools retain native per-call human approval bound to the exact arguments.

## Compatibility and verification

The hosted CI matrix passed on Python `3.10`–`3.14` and the Pi extension type-check passed against Pi `1.10.0` types. The isolated repository-install smoke used Hermes Agent `1.0.8`, Pi `1.10.0`, `pi-subagents` `0.90.0`, Node.js `22.23.4`, and Python `3.12.10`. It installed this repository at the exact workflow commit with `--no-deps --no-enable`, verified Hermes validation and Plugin Doctor registration (8 tools, 2 hooks), exercised an offline Pi RPC ping without a provider/model call, and uninstalled the plugin.

The native Hermes install scan returns `safe`; one MEDIUM `python_subprocess` execution finding remains for the required Pi RPC host launch. The launch uses a fixed argv list, `shell=False`, a workspace cwd, and an allowlisted environment. See [SECURITY.md](SECURITY.md), [COMPATIBILITY.md](COMPATIBILITY.md), and the [installation instructions](docs/installation.md).

## Known limitations

- No OS sandbox; workspace checks are not a kernel boundary.
- Direct-mode or handoff prompts do not enforce tool permissions or non-mutation.
- Native child-specific terminal evidence and native output-writer closure can remain unverified. Adapter-side shutdown/read-drain observations do not prove either native condition.
- Adapter-captured reports do not become native output or human acceptance.
- Session cache data persists under the configured root without an automatic retention/deletion policy.
- The compatibility evidence is limited to the versions and matrix stated in [COMPATIBILITY.md](COMPATIBILITY.md); other combinations are not established.

Do not use this alpha with production repositories or sensitive data. It is not a security sandbox, a production-readiness claim, or a Marketplace listing. See [SECURITY.md](SECURITY.md) and [docs/installation.md](docs/installation.md).
