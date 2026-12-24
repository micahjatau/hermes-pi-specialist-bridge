# Compatibility matrix

`0.1.0-alpha.1` is an early public GitHub prerelease, not a general support claim. The matrix records the exact versions exercised. Hosted Python `3.10`–`3.14` CI and the Pi extension type-check passed on the pre-release code baseline `0efa6dea57d95cefc9fe97079085e2c14e2824ad` (CI run [51638847578](https://github.com/micahjatau/hermes-pi-specialist-bridge/actions/runs/51638847578)). The isolated install smoke passed on that baseline (run [51638847680](https://github.com/micahjatau/hermes-pi-specialist-bridge/actions/runs/51638847680)).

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
