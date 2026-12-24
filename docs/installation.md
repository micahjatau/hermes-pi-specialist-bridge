# Installation, upgrade, rollback, and removal

These are operator instructions for a future approved private alpha install. The source repository is private; the candidate must remain private and pinned to an immutable reviewed commit. No active Hermes/Pi installation may be modified. The release verification uses a disposable home and does not enable the plugin.

## Isolated install from the private repository

After the sanitized Reviewer gate is complete and the exact reviewed commit has been pushed, clone or install only that SHA in a disposable Hermes home:

```sh
hermes plugins install micahjatau/hermes-pi-specialist-bridge \
  --ref <REVIEWED_COMMIT_SHA> --no-deps --no-enable
hermes plugins doctor --ci hermes-pi-specialist-bridge
hermes plugins list
```

The repository-installed plugin identifier follows the manifest name `hermes-pi-specialist-bridge` (the legacy local directory name `pi-specialist-bridge` is not the Git-install identifier). Configure `workspace_root`, `agent_dir`, `session_root`, `specialists`, and (if needed) `reviewer_specialist` before any authorized enablement. Do not enable this alpha during repository-install verification. Do not grant built-in-tool overrides. Keep Hermes native per-call approvals enabled. The plugin itself does not enforce a CLI-only boundary; invoke it only from an authorized CLI session.

## Local candidate validation (no activation)

```sh
hermes plugins doctor --ci /path/to/hermes-pi-specialist-bridge
hermes plugins validate /path/to/hermes-pi-specialist-bridge
```

These commands validate a directory and do not install or enable it. Do not copy this candidate over an existing plugin directory. A local candidate check is not a substitute for the pinned repository-install/uninstall test.

## Upgrade

1. Confirm no bridge-owned specialist work is active; use native status and terminal evidence, not process absence alone.
2. Preserve plugin settings, the current installed files, rollback source revision, and session cache. Do not delete session data.
3. Disable only at an approved zero-work boundary; do not force-kill Pi or restart a service to apply the update.
4. Review the new release SHA, license/provenance report, and scanner findings. Decline an unexpected security caution; do not use `--force` to bypass a warning.
5. Update to the approved revision, validate/doctor it while disabled, compare the effective settings, then enable without built-in-tool overrides only after separate authorization.
6. Confirm tool registration and runtime identity in a disposable session. Stop before any specialist run unless it is separately authorized.

```sh
hermes plugins disable hermes-pi-specialist-bridge
hermes plugins update hermes-pi-specialist-bridge
hermes plugins doctor --ci hermes-pi-specialist-bridge
```

## Rollback

At an approved zero-work boundary, disable the plugin and reinstall the previous immutable revision (using the same trusted private source):

```sh
hermes plugins disable hermes-pi-specialist-bridge
hermes plugins install micahjatau/hermes-pi-specialist-bridge \
  --ref <PREVIOUS_SHA> --force --no-deps --no-enable
hermes plugins doctor --ci hermes-pi-specialist-bridge
```

Restore only the prior plugin source and settings. Do not restore or delete the persistent session cache unless the owner explicitly directs it; cache data may be needed for retained-run recovery. Re-enable only after explicit approval and with `--no-allow-tool-override`.

## Uninstall

In the isolated release-verification home, remove only the temporary test installation and verify the source checkout remains unchanged:

```sh
hermes plugins remove hermes-pi-specialist-bridge
```

For a repository-installed operator plugin, uninstall only at an approved zero-work boundary:

```sh
hermes plugins disable hermes-pi-specialist-bridge
hermes plugins remove hermes-pi-specialist-bridge
```

Uninstall does not imply deletion of the configured `session_root`, user agent definitions, Pi-managed worktrees, or branches. Those remain under their native owners and require separate review/disposition. Never run cleanup through shell/Git as part of plugin removal.
