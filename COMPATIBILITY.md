# Compatibility matrix

`0.1.0-alpha.1` is a private alpha candidate. The matrix below records observed verification; it is not a general support claim. The hosted Python `3.10`–`3.14` matrix passed on commit `997507dca7c61e788ca63d1bf9f4b60e74fcfaf3` (workflow run `51618568609`). This evidence is limited to the tested matrix.

| Component | Observed version | Verification status |
|---|---:|---|
| Hermes Agent CLI/runtime | `1.0.8` | Plugin CLI, manifest, and settings API inspected; isolated validation passed. No lower Hermes version is established. |
| Pi | `1.10.0` | Pi extension strict type-check passed against this API package. |
| `pi-subagents` | `0.90.0` | Host dependency version observed; no cross-version native specialist compatibility claim. |
| Python | `3.10`–`3.14` | Hosted CI matrix passed on commit `997507dca7c61e788ca63d1bf9f4b60e74fcfaf3` (run `51618568609`); local `3.14.9` synthetic tests previously passed. |
| Node.js | `22.23.4` | Runtime used for the Pi extension type-check. |
| TypeScript | `5.9.3` | `tsc --noEmit --strict` passed against Pi `1.10.0` types. |
| `@types/node` | `22.19.19` | Pinned type-check declarations in CI. |

## Version limits and evidence boundaries

- Python `3.10`–`3.14` is the only hosted test matrix verified here. This does not establish compatibility with every Hermes/Python combination or versions outside that matrix.
- Node.js minimum and Pi API compatibility before `1.10.0` are not established.
- `pi-subagents` compatibility below or above `0.90.0` is not established.
- Hermes CLI reports `1.0.8`; the inspected source checkout's `pyproject.toml` declares `1.0.6`. This metadata mismatch is disclosed and unresolved. The observed compatibility assertion is limited to the running CLI/runtime reporting `1.0.8`.
- A local synthetic RPC smoke exercised correlated `ping`, `spawn`, and `interrupt` messages and orderly parent shutdown. It did not execute a native specialist or establish native child-terminal or output-writer-closure evidence.
- Do not infer semantic acceptance, human acceptance, OS-level isolation, or production readiness from a type-check, unit tests, or this matrix.

Update this matrix only from exact local/hosted test results; do not silently widen it.
