# Release notes

## 0.1.0-alpha.2

Alpha.2 uses the public Hermes Python SDK and declares Hermes `>=1.1.0`; Hermes `1.0.8` is below the SDK floor. It keeps the bridge CLI-only and explicit, with native exact-argument approval requests. Synthetic tests, catalog validation, and native scan results are specific to the exact release commit; consult that commit's GitHub Actions runs rather than infer results from alpha.1. See [COMPATIBILITY.md](COMPATIBILITY.md) for evidence boundaries.

## 0.1.0-alpha.1 — public GitHub prerelease

**State:** public GitHub prerelease; not submitted to the Hermes Marketplace.

This alpha packages an explicit Hermes CLI toolset for native Pi specialist submission, status/result retrieval, usage, cancellation, artifact handoff, and cleanup readiness. Specialist names and dispatch modes are operator-configured; no agent definitions are included. Mutating tools retain native per-call human approval bound to the exact arguments.

## Alpha.1 compatibility and verification

Alpha.1 hosted CI passed on Python `3.10`–`3.14`, and the Pi extension type-check passed against Pi `1.10.0` types. Its isolated repository-install smoke used Hermes Agent `1.0.8`, Pi `1.10.0`, `pi-subagents` `0.90.0`, Node.js `22.23.4`, and Python `3.12.10`. It installed the exact workflow commit with `--no-deps --no-enable`, verified Hermes validation and Plugin Doctor registration (8 tools, 2 hooks), exercised an offline Pi RPC ping without a provider/model call, and uninstalled the plugin.

Alpha.1's native Hermes install scan returned `safe` and reported one MEDIUM `python_subprocess` execution finding for the required Pi RPC host launch. The launch uses a fixed argv list, `shell=False`, a workspace cwd, and an allowlisted environment. This historical finding is not an alpha.2 scan exemption or result. See [SECURITY.md](SECURITY.md), [COMPATIBILITY.md](COMPATIBILITY.md), and the [installation instructions](docs/installation.md).

## Known limitations

- No OS sandbox; workspace checks are not a kernel boundary.
- Direct-mode or handoff prompts do not enforce tool permissions or non-mutation.
- Native child-specific terminal evidence and native output-writer closure can remain unverified. Adapter-side shutdown/read-drain observations do not prove either native condition.
- Adapter-captured reports do not become native output or human acceptance.
- Session cache data persists under the configured root without an automatic retention/deletion policy.
- The compatibility evidence is limited to the versions and matrix stated in [COMPATIBILITY.md](COMPATIBILITY.md); other combinations are not established.

Do not use this alpha with production repositories or sensitive data. It is not a security sandbox, a production-readiness claim, or a Marketplace listing. See [SECURITY.md](SECURITY.md) and [docs/installation.md](docs/installation.md).
