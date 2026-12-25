# Compatibility matrix

The published `0.1.0-alpha.1` release is an early public GitHub prerelease, not a general support claim. Its evidence is preserved below. A separate, untagged `0.1.0-alpha.2` catalog-preparation candidate is on `catalog-prep/v0.1.0-alpha.2`; it is not released or active in the protected installation. Any isolated CI install is disabled and removed.

## Untagged alpha.2 candidate — SHA-specific evidence

- The candidate migrated from legacy `register(ctx)` to Hermes SDK declarations and declares `requires_hermes: ">=1.1.0"`, because Hermes `1.1.0` is the first release identified by upstream docs as shipping the SDK. Upstream tree inspection found no `hermes_sdk/` package at `v1.0.8` and 24 package paths at `v1.1.0`; this is source evidence, not an official candidate validation result.
- Local synthetic tests: `67 passed` on Python `3.14`, using the Hermes SDK source pinned to commit `064c0c9df2d1df27a813b5978bcd11fd757dcb2d`.
- Official manifest, `--require-sdk` admission, Plugin Doctor, native scan, and below-floor results are tied to the exact candidate SHA. Check the hosted runs for that SHA; alpha.1 results and this local suite do not establish alpha.2 compatibility.
- The published alpha.1 release, its tag, and its installation remain unchanged. Do not infer alpha.2 compatibility from alpha.1's historical 1.0.8 results.

## Published alpha.1 evidence

| Component | Observed version | Verification status |
|---|---:|---|
| Hermes Agent CLI/runtime | `1.0.8` | Pinned isolated installation, manifest validation, and Plugin Doctor passed. No lower Hermes version is established. |
| Pi | `1.10.0` | Pi extension strict type-check passed against this API package; used in isolated offline RPC smoke. |
| `pi-subagents` | `0.90.0` | Used in isolated offline RPC smoke; no cross-version native specialist compatibility claim. |
| Python | `3.10`–`3.14` | Hosted CI matrix passed. Local Python `3.14.9` synthetic tests also passed previously. |
| Node.js | `22.23.4` | Runtime used for the Pi extension type-check and isolated smoke. |
| TypeScript | `5.9.3` | `tsc --noEmit --strict` passed against Pi `1.10.0` types. |
| `@types/node` | `22.19.19` | Pinned type-check declarations in CI. |

## Version limits and evidence boundaries

- Python `3.10`–`3.14` is the only hosted test matrix verified here. This does not establish compatibility with every Hermes/Python combination or versions outside that matrix.
- Node.js minimum and Pi API compatibility before `1.10.0` are not established.
- `pi-subagents` compatibility below or above `0.90.0` is not established.
- Hermes CLI reports `1.0.8`; the inspected source checkout's `pyproject.toml` declares `1.0.6`. This metadata mismatch is disclosed and unresolved. The observed compatibility assertion is limited to the running CLI/runtime reporting `1.0.8`.
- The isolated offline RPC smoke exercised a Pi `ping` and adapter-observed shutdown/read-drain. It did not execute a native specialist and does not establish native child-terminal or native output-writer-closure evidence.
- Do not infer semantic acceptance, human acceptance, OS-level isolation, or production readiness from a type-check, unit tests, installation smoke, or this matrix.

Update this matrix only from exact local/hosted test results; do not silently widen it.
