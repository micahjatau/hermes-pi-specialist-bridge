# Contributing

This is an early public alpha prerelease. Do not send credentials, personal agent definitions, customer data, session transcripts, or private artifacts through public issues, discussions, or pull requests. Use the private vulnerability-reporting flow described in [SECURITY.md](SECURITY.md) for security reports.

## Development rules

- Keep production runtime dependencies at zero unless separately reviewed and approved.
- Preserve native Hermes approvals, Pi `pi-subagents` execution semantics, exact-call digests, and the distinctions among lifecycle, terminal, artifact, semantic, and human evidence.
- Do not add automatic dispatch, custom admission control, tool-override grants, or an OS-sandbox claim.
- Use synthetic fixtures with generated names and IDs only. Never copy real session output, cache files, checkpoints, or run identifiers into tests.
- Do not include personal agent definitions or host-specific configuration. Document operator settings with placeholders.
- Keep `workspace_root` described as path validation; review all file and subprocess changes for symlink, ownership, size, and data-projection behavior.
- Review provenance, contributor rights, and licenses before copying any code, text, or generated artifact.

## Checks

```sh
python -m pip install -r ci/requirements-test.lock --require-hashes
python -m pytest -q tests
```

The install command above is for an isolated development environment only. The hash-locked test graph is compiled from `ci/requirements-test.in`; its source dependency is `requirements-test.txt`. The plugin runtime does not need pytest. Type-check and host-tool versions are documented in `.github/workflows/ci.yml` and `COMPATIBILITY.md`.

Pull requests should include the test result, candidate-tree secret/private-reference scan result, dependency/license delta, and a concise threat-model impact note. Do not attach raw test output if it contains sensitive paths or data.
