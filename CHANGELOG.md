# Changelog

## 0.1.0-alpha.2 — untagged catalog-preparation candidate

- Migrated the directory plugin from legacy `register(ctx)` to Hermes SDK declarations and exact native registration adapters.
- Raised the candidate's declared Hermes floor to `>=1.1.0`; Hermes `1.0.8` is intentionally below the SDK floor.
- Kept the bridge CLI-only and explicit, with fail-closed surface guards and nonce-scoped native exact-argument approval requests.
- Added a pinned Hermes SDK source checkout and Pydantic to the hash-locked synthetic-test graph; local tests passed (`67 passed`) on Python `3.14` against the pinned SDK source.
- Prepared SHA-specific workflows for official manifest, admission, Plugin Doctor, native scan, below-floor, and isolated installation checks; consult the hosted run for the exact candidate SHA. Alpha.2 is not released or catalog-submitted.

## 0.1.0-alpha.1 — public GitHub prerelease

- Packaged a CLI-only Hermes toolset and narrow Pi RPC extension for explicitly invoked native specialist runs.
- Generalized specialist names and dispatch modes into operator settings; no agent definitions are bundled.
- Made the artifact-review target configurable and required it to use direct dispatch mode.
- Preserved exact-argument native approval, run/lifecycle correlation, bounded result projection, artifact digest checks, and adapter provenance reporting.
- Added synthetic regression tests, an architecture/evidence model, configuration and security documentation, and staged install/rollback guidance.
- Applied Apache-2.0 to project-owned material with copyright-holder authorization; added attribution and dependency notices.
- Pinned third-party CI actions to reviewed immutable commits and hash-locked the CI test graph and TypeScript tooling.
- Added Python 3.10-compatible fallbacks for code-object fingerprint fields with a focused regression test.
- Hosted CI passed on Python 3.10–3.14; the isolated repository install/validation/offline-smoke/uninstall workflow passed with the plugin disabled.
- No Marketplace submission, native specialist task, live provider/model invocation, or production-readiness claim is included.
