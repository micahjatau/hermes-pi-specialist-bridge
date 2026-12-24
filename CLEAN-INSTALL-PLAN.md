# Isolated repository-install verification plan

The owner authorized the final repository-install verification in an ephemeral GitHub-hosted runner. The dedicated `.github/workflows/installation-smoke.yml` uses the official Hermes installer pinned to v1.0.8 commit `a6a705983d77be85fa50121eb5f7768f4f6c321d`, Pi `1.10.0`, and `pi-subagents` `0.90.0`; its npm graph is locked. It is intended to install this private repository at the workflow's exact `GITHUB_SHA` into disposable `HOME`/`HERMES_HOME`, leave the plugin disabled, validate discovery/configuration/registrations, run Plugin Doctor, exercise an offline `ping` and graceful Pi RPC shutdown, then uninstall and verify the plugin is absent. The job deliberately avoids recursively deleting runner paths; the GitHub-hosted runner is ephemeral and discards its temporary home and workspace at job teardown. Workflow permissions are `contents: read`; the only token use is temporary private-repository read access. No model API key or production credential is used.

This runner check must not modify an active Hermes/Pi installation, enable the plugin, restart a Gateway, launch a specialist task, or access production data. The user-authorized runner is the only installation target for this check.

## Isolated preparation

1. Create a fresh disposable home with no copied credentials, agent definitions, settings, cache, checkpoints, or session transcripts.
2. Use the observed baseline: Hermes Agent `1.0.8`, Pi `1.10.0`, and `pi-subagents` `0.90.0`. Record versions without making changes to the active installation.
3. Clone the private repository at the exact reviewed SHA and verify the source against the committed SHA-256 manifest.
4. Install disabled, without dependency installation or capability grants:

   ```sh
   hermes plugins install micahjatau/hermes-pi-specialist-bridge \
     --ref <REVIEWED_COMMIT_SHA> --no-deps --no-enable
   hermes plugins validate <isolated-plugin-path>
   hermes plugins doctor --ci hermes-pi-specialist-bridge
   ```

5. Inspect tool and hook registration: eight `pi_specialist` tools and two hooks; confirm no built-in-tool override or automatic dispatch hook is present.
6. Remove only this temporary installation from the disposable home. Verify the isolated repository checkout and its manifest are unchanged. Do not enable the plugin or launch any specialist.

## Evidence boundaries

- Record the commit SHA, manifest hash, exact host versions, validation/doctor output, and uninstall/integrity result in sanitized release evidence.
- Keep the synthetic unit, RPC, acceptance, artifact-capture, runtime-provenance, and session-local recovery tests distinct from repository-install evidence.
- Do not infer native child-terminal or writer-closure evidence from adapter captures or test fixtures.
- The runner uses Hermes's supported installer with browser, computer-use, interactive setup, and Gateway service stages intentionally skipped. This verifies the host/plugin installation path used here, not every optional installer product or stage; no general installer certification is claimed.
- If install/doctor attempts to enable the plugin, request additional permissions, or touch a non-temporary home, stop and report rather than continuing.

This plan is not authorization for a public release, Marketplace submission, M2 rerun, M3 work, or active runtime modification.
