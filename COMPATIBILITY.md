# Compatibility matrix

The `0.1.0-alpha.1` and `0.1.0-alpha.2` versions are early public GitHub prereleases, not general support claims. Evidence is version- and SHA-specific. Alpha.1's historical verification is preserved below; alpha.2 uses the public Hermes SDK and requires Hermes `>=1.1.0`. Validation installs are isolated, disabled, and removed; no local activation is implied.

## Alpha.2 — SHA-specific evidence

- Alpha.2 migrated from legacy `register(ctx)` to Hermes SDK declarations and declares `requires_hermes: ">=1.1.0"`, because Hermes `1.1.0` is the first release identified by upstream docs as shipping the SDK. Upstream tree inspection found no `hermes_sdk/` package at `v1.0.8` and 24 package paths at `v1.1.0`; this is source evidence, not a substitute for the release's official validation.
- Local synthetic tests: `67 passed` on Python `3.14`, using the Hermes SDK source pinned to commit `064c0c9df2d1df27a813b5978bcd11fd757dcb2d`. Hosted test results must be checked on the exact commit behind the alpha.2 release tag.
- Official manifest, `--require-sdk` admission, Plugin Doctor, native scan, isolated disabled install/removal, and below-floor results are tied to an exact SHA. Check the hosted runs for the commit behind the alpha.2 release tag; alpha.1 results and local tests do not establish alpha.2 compatibility.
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

- Hermes `1.1.0` declares Python `>=3.11,<3.15`; its pinned SDK source imports `NotRequired` from `typing`, which is unavailable on Python `3.10`. Alpha.2's hosted regression matrix therefore covers Python `3.11`–`3.14`. Alpha.1's historical Python `3.10` pass does not extend to the Hermes SDK-based alpha.2 line.
- Node.js minimum and Pi API compatibility before `1.10.0` are not established.
- `pi-subagents` compatibility below or above `0.90.0` is not established.
- Hermes CLI reports `1.0.8`; the inspected source checkout's `pyproject.toml` declares `1.0.6`. This metadata mismatch is disclosed and unresolved. The observed compatibility assertion is limited to the running CLI/runtime reporting `1.0.8`.
- The isolated offline RPC smoke exercised a Pi `ping` and adapter-observed shutdown/read-drain. It did not execute a native specialist and does not establish native child-terminal or native output-writer-closure evidence.
- Do not infer semantic acceptance, human acceptance, OS-level isolation, or production readiness from a type-check, unit tests, installation smoke, or this matrix.

Update this matrix only from exact local/hosted test results; do not silently widen it.
