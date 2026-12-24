# Synthetic Architect-to-Reviewer walkthrough

This is a manual, human-supervised walkthrough using only `tests/fixtures/synthetic-ts`. It does not execute during CI and no specialist run is part of this release preparation. Create a disposable copy under the configured workspace root, for example:

```sh
cp -a tests/fixtures/synthetic-ts <WORKSPACE_ROOT>/bridge-demo
```

Configure two **operator-owned** user-scope Pi agent definitions, `architect` and `reviewer`, in `agent_dir`. Do not copy personal definitions from another host. Use settings equivalent to:

```yaml
workspace_root: "<WORKSPACE_ROOT>"
specialists:
  architect: direct
  reviewer: direct
reviewer_specialist: reviewer
```

The `direct` mode is a dispatch choice, not an access boundary. Verify both definitions and their tool permissions before use. The walkthrough's prompts request non-mutating behavior, but prompts are not enforcement.

## Stage A — explicit Architect review

1. Call `pi_specialist_list` and confirm both configured names are available.
2. Submit one read-only review task through `pi_specialist_submit` using the exact absolute `<WORKSPACE_ROOT>/bridge-demo` path and native Hermes approval:

   > Review the synthetic TypeScript fixture's stated requirements and source/tests. Do not edit files or run commands. Identify correctness gaps, test gaps, and residual risks. Distinguish confirmed defects from questions. Use only the supplied workspace and return concise findings.

3. Record the returned run ID from the native receipt; do not invent one. Poll the matching status and retrieve the result by that exact ID. Keep execution completion, native/child terminal evidence, and semantic review separate. A missing child-terminal or writer-closure field remains unverified.
4. A human decides whether any proposed change should be made. This walkthrough does not automatically dispatch a writer or apply findings.

## Stage B — explicit Reviewer handoff

After a human has selected the exact artifacts to review, compute their SHA-256 values locally (for example with the platform's standard `sha256sum` utility). Submit `pi_specialist_handoff` with the exact source run ID, workspace, and a manifest of explicit `{path, sha256}` entries. The native Hermes approval must bind to those exact arguments. The bridge creates and reopens its own read-only snapshots before dispatch.

The generated review prompt asks the configured reviewer to distinguish `cryptographicVerification` from `semanticReview`. Review the returned receipt and result as untrusted evidence. `PASS` is not a separate human acceptance; `NEEDS-INFO`, parser failure, missing lifecycle proof, or absent artifact evidence must not be rewritten as success.

## Completion criteria

- Both names were listed from the configured user-scope directory.
- The Architect submission had a native exact-call approval and returned an exact correlated run ID.
- Reviewer handoff used only explicit, digest-verified artifacts and a separate native approval.
- The operator inspected the Reviewer result and recorded their own decision.
- No production workspace, credentials, actual customer data, or non-synthetic agent definitions were used.

The bridge's unit tests are fully synthetic and do not run this walkthrough. Any live use requires a separate operator authorization.
