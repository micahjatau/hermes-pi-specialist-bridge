# Isolated repository-install verification record

The isolated release-install check passed on source revision `0efa6dea57d95cefc9fe97079085e2c14e2824ad` in GitHub Actions run [51638847680](https://github.com/micahjatau/hermes-pi-specialist-bridge/actions/runs/51638847680). The workflow used a disposable GitHub-hosted runner, checked that model API credentials were absent, and installed Hermes Agent `1.0.8` from commit `a6a705983d77be85fa50121eb5f7768f4f6c321d`, Pi `1.10.0`, and `pi-subagents` `0.90.0`.

The native Hermes install command targeted the exact workflow `GITHUB_SHA` with `--no-deps --no-enable`. No `--force` or scan-disable option was used. The workflow verified the included source manifest, discovered the plugin in its `not enabled` state, passed Hermes configuration/capability checks and Plugin Doctor (8 tools, 2 hooks), exercised an offline Pi RPC ping without a provider/model call, removed the plugin, and confirmed it was absent from post-uninstall discovery. The job completed successfully and was torn down by GitHub.

The workflow's adapter-side smoke record reported protocol v1, exit code 0, orderly shutdown, and drained stdout/stderr readers. This is a bounded integration observation and is not native child-terminal or native output-writer-closure evidence. No native specialist task, active plugin enablement, Gateway restart, or production data access was performed.

## Verification boundaries

- This verifies the tested plugin-install path in the pinned Hermes release, not every optional Hermes installer product or stage.
- It does not certify native specialist execution, semantic review, human acceptance, upgrade/rollback, production readiness, or OS-level isolation.
- The package's source includes no private evidence, session transcripts, credentials, personal agent definitions, or host-specific configuration.
- Marketplace submission is not part of this release.
