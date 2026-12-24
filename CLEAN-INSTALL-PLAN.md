# Isolated repository-install verification plan

The owner has authorized one bounded repository-install/uninstall check, but it must not modify an active Hermes/Pi installation, enable the plugin, restart a Gateway, launch a specialist task, or access production data. The check is blocked until an exact reviewed commit exists. Use only a disposable `HOME`/`HERMES_HOME` and an immutable private-repository commit SHA.

## Isolated preparation

1. Create a fresh disposable home with no copied credentials, agent definitions, settings, cache, checkpoints, or session transcripts.
2. Use the observed baseline: Hermes Agent `1.0.8`, Pi `1.10.0`, and `pi-subagents` `0.90.0`. Record versions without making changes to the active installation.
3. Clone the private repository at the exact reviewed SHA and verify the source against the committed SHA-256 manifest.
4. Install disabled, without dependency installation or capability grants:

   ```sh
   hermes plugins install micahjatau/hermes-pi-specialist-bridge \
     --ref <REVIEWED_COMMIT_SHA> --no-deps --no-enable
   hermes plugins validate <isolated-plugin-path>
   hermes plugins doctor --ci pi-specialist-bridge
   ```

5. Inspect tool and hook registration: eight `pi_specialist` tools and two hooks; confirm no built-in-tool override or automatic dispatch hook is present.
6. Remove only this temporary installation from the disposable home. Verify the isolated repository checkout and its manifest are unchanged. Do not enable the plugin or launch any specialist.

## Evidence boundaries

- Record the commit SHA, manifest hash, exact host versions, validation/doctor output, and uninstall/integrity result in sanitized release evidence.
- Keep the synthetic unit, RPC, acceptance, artifact-capture, runtime-provenance, and session-local recovery tests distinct from repository-install evidence.
- Do not infer native child-terminal or writer-closure evidence from adapter captures or test fixtures.
- A full end-to-end installer reproduction was not part of this bounded pass and remains unverified; no general installer certification is claimed.
- If install/doctor attempts to enable the plugin, request additional permissions, or touch a non-temporary home, stop and report rather than continuing.

This plan is not authorization for a public release, Marketplace submission, M2 rerun, M3 work, or active runtime modification.
