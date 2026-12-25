# Dependency and license inventory

The plugin bundles no Python runtime package or Node package. Hermes Agent, Pi, and `pi-subagents` are separate host prerequisites and are not redistributed here. The alpha.2 candidate imports the public Hermes Python SDK (API `0.1.0-beta`) and Pydantic supplied by Hermes `>=1.1.0`; bridge-specific modules otherwise use Python's standard library. The Pi extension's `ExtensionAPI` import is type-only and erased at runtime.

| Item | Observed version / license evidence | Relationship | Bundled? |
|---|---|---|---|
| Hermes Agent | Published alpha.1 observed on `1.0.8`; alpha.2 candidate declares `>=1.1.0`; source `LICENSE` states MIT | Host plugin runtime, native approval API, and SDK distribution | No |
| Hermes Python SDK | API `0.1.0-beta`, shipped with Hermes `1.1.0`; Hermes source `LICENSE` states MIT | Alpha.2 candidate declarations and native registration adapter | No |
| `@earendil-works/pi-coding-agent` | `1.10.0`; package metadata declares MIT | Pi host and extension type API | No |
| `pi-subagents` | `0.90.0`; package metadata declares MIT | Native Pi extension/API prerequisite | No |
| Python standard library | Provided by the Python interpreter | Plugin runtime | No bundled interpreter/library |
| Python test graph | `pytest==9.0.2`, `pydantic==2.13.4`, and transitive test/API support packages; versions and SHA-256 hashes are in `ci/requirements-test.lock` | Test-only; SDK source is fetched at the exact Hermes `1.1.0` commit in CI | No |
| `ruamel.yaml` | `0.18.17`; package metadata declares MIT | Ephemeral current Hermes catalog structural validator in hosted CI | No |
| TypeScript | `5.9.3`; package metadata declares Apache-2.0 | CI/type-check only | No |
| `@types/node` | `22.19.19`; package metadata declares MIT | CI/type-check declarations | No |

CI provisions exact host/test tooling only in ephemeral runners. The Python test graph is compiled to `ci/requirements-test.lock` with SHA-256 hashes and installed with pip's `--require-hashes`; `ci/requirements-test.in` records the inputs. The Pi type-check graph is locked in `ci/pi-typecheck-tools/package-lock.json`; the installation-smoke graph for Pi `1.10.0` and `pi-subagents` `0.90.0` is locked in `ci/installation-smoke-tools/package-lock.json`. The npm graphs use `npm ci`; GitHub Actions are pinned to reviewed immutable commit SHAs. The catalog workflow pins the current Hermes catalog validator source commit and uses `ruamel.yaml==0.18.17` only on ephemeral runners. The legacy alpha.1 installation workflow used Hermes Agent `1.0.8`, pinned to commit `a6a705983d77be85fa50121eb5f7768f4f6c321d`; alpha.2 candidate validation is separate and its evidence is specific to the exact candidate SHA. No dependency was installed into the protected local environment for candidate verification. The host packages' own dependencies are not copied into this plugin; their transitive license obligations remain with the host distribution. This inventory and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) are not a full legal review of external transitive dependency graphs. Do not infer that this project's Apache-2.0 license covers any host or tool dependency.
