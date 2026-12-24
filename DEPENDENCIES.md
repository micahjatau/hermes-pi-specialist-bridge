# Dependency and license inventory

The plugin bundles no Python runtime package or Node package. Hermes Agent, Pi, and `pi-subagents` are separate host prerequisites and are not redistributed here. The Pi extension's `ExtensionAPI` import is type-only and erased at runtime. The plugin runtime uses Python's standard library.

| Item | Observed version / license evidence | Relationship | Bundled? |
|---|---|---|---|
| Hermes Agent | `1.0.8`; installed source `LICENSE` states MIT | Host plugin runtime and native approval API | No |
| `@earendil-works/pi-coding-agent` | `1.10.0`; package metadata declares MIT | Pi host and extension type API | No |
| `pi-subagents` | `0.90.0`; package metadata declares MIT | Native Pi extension/API prerequisite | No |
| Python standard library | Provided by the Python interpreter | Plugin runtime | No bundled interpreter/library |
| pytest | `9.0.2`; installed package metadata declares MIT | Test-only | No |
| TypeScript | `5.9.3`; package metadata declares Apache-2.0 | CI/type-check only | No |
| `@types/node` | `22.19.19`; package metadata declares MIT | CI/type-check declarations | No |

CI provisions exact test/type-check tooling in ephemeral runners. The Pi type-check dependency graph is locked in `ci/pi-typecheck-tools/package-lock.json` and installed with `npm ci`; GitHub Actions are pinned to reviewed immutable commit SHAs in `.github/workflows/ci.yml`. No dependency was installed into the protected local environment for candidate verification. The host packages' own dependencies are not copied into this plugin; their transitive license obligations remain with the host distribution. This inventory and [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) are not a full legal review of external transitive dependency graphs. Do not infer that this project's Apache-2.0 license covers any host or tool dependency.
