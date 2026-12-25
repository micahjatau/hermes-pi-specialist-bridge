# Installation, upgrade, rollback, and removal

`0.1.0-alpha.1` is the latest published early alpha. `0.1.0-alpha.2` is an untagged, unreleased catalog-preparation candidate; do not install it as a release. Start in a disposable, non-production workspace. The original smoke verification installed alpha.1 with the plugin disabled; it did not enable the plugin or run a specialist task. Alpha.2 defaults the toolset to the CLI surface and blocks non-interactive/non-CLI calls in both the hook and tool handlers. `workspace_root` remains path validation rather than an OS sandbox.

## Prerequisites

- Hermes Agent `>=1.1.0`; alpha.2 uses the public Hermes Python SDK. Hermes `1.0.8` is below the declared floor and is expected to reject the candidate.
- Pi `1.10.0` and `pi-subagents` `0.90.0`
- Node.js `22.23.4` for the Pi extension
- User-scope Pi agent definitions for the specialist names you configure

These host projects and their dependencies are separate from this plugin and are not installed by the command below. See [dependency inventory](../DEPENDENCIES.md) and [third-party notices](../THIRD-PARTY-NOTICES.md).

## Install and validate (plugin stays disabled)

Hermes `--ref` accepts a 40-character commit SHA, not a tag name. Resolve the lightweight `v0.1.0-alpha.1` release tag and install that exact revision with dependency installation and activation explicitly skipped:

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

Confirm the plugin is listed but not enabled. Then configure `workspace_root`, `agent_dir`, `session_root`, `specialists`, and (if needed) `reviewer_specialist`:

```sh
hermes plugins config hermes-pi-specialist-bridge
```

Review every configured Pi agent and its available tools. Keep native Hermes approvals enabled; do not use `--yolo` or `approvals.mode: off`, and do not grant built-in-tool overrides. Each mutating call receives a fresh approval key, so a prior grant cannot match it. Only enable the plugin after a separate operator review and authorization. Use it only from a normal interactive local CLI session, for example:

```sh
hermes chat --toolsets pi_specialist
```

## Local directory validation (no install or activation)

```sh
hermes plugins manifest /path/to/hermes-pi-specialist-bridge --check
hermes plugins validate /path/to/hermes-pi-specialist-bridge --require-sdk
hermes plugins doctor --ci /path/to/hermes-pi-specialist-bridge
```

These commands validate a directory and do not install or enable it, but the SDK capability probe imports plugin code. Run them only on trusted source; the temporary profile is not a security sandbox. Do not copy this candidate over an existing plugin directory. Alpha.2 official validation is specific to the candidate SHA; local validation is not a substitute for that SHA's pinned hosted catalog workflow.

## Upgrade

1. Confirm no bridge-owned specialist work is active; use native status and terminal evidence, not process absence alone.
2. Preserve plugin settings, the current installed files, rollback source revision, and session cache. Do not delete session data.
3. Disable only at an approved zero-work boundary; do not force-kill Pi or restart a service to apply the update.
4. Review the new release SHA, license/provenance report, and scanner findings. If Hermes asks for confirmation or blocks an install, stop and investigate; do not use `--force` to bypass a warning.
5. Update to the approved immutable revision, validate/doctor it while disabled, compare effective settings, then enable only after separate authorization and without built-in-tool overrides.
6. Confirm tool registration and runtime identity in a disposable session. Stop before any specialist run unless it is separately authorized.

Because this install is pinned to an immutable commit, do not use `hermes plugins update` to move it. Upgrade only through a separately reviewed release SHA and an approved zero-work remove/reinstall procedure; the alpha smoke did not test upgrades.

## Rollback

At an approved zero-work boundary, preserve settings and cache, disable and remove only the plugin, then install the previously reviewed immutable revision disabled. Do not use `--force` to bypass a scan; if Hermes blocks or prompts, stop and investigate instead of forcing the rollback.

```sh
hermes plugins disable hermes-pi-specialist-bridge
hermes plugins remove hermes-pi-specialist-bridge
hermes plugins install micahjatau/hermes-pi-specialist-bridge \
  --ref <PREVIOUS_REVIEWED_SHA> --no-deps --no-enable
hermes plugins doctor --ci hermes-pi-specialist-bridge
```

Restore only the prior plugin source and settings. Do not restore or delete the persistent session cache unless the owner explicitly directs it; cache data may be needed for retained-run recovery. The rollback path has not been separately exercised by the alpha installation smoke.

## Uninstall

At an approved zero-work boundary:

```sh
hermes plugins disable hermes-pi-specialist-bridge
hermes plugins remove hermes-pi-specialist-bridge
```

Uninstall does not imply deletion of the configured `session_root`, user agent definitions, Pi-managed worktrees, or branches. Those remain under their native owners and require separate review/disposition. Never run cleanup through shell/Git as part of plugin removal.
