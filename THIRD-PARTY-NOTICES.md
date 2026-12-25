# Third-party notices

This project does not bundle Hermes Agent, its Python SDK, Pi, `pi-subagents`, Python, Node.js,
or the test/type-check tooling listed below. They are separate host or
verification dependencies. Their source, binaries, and transitive dependencies
remain under their respective owners' terms; this project does not relicense
them. Alpha.1 observations and the alpha.2 candidate's declared prerequisites
are distinguished below; candidate hosted validation evidence is tied to its exact source SHA and GitHub Actions run.

| Project / package | Version | License | Role | Project reference |
|---|---:|---|---|---|
| Hermes Agent | alpha.1 observed on `1.0.8`; alpha.2 requires `>=1.1.0` | MIT | External host prerequisite and SDK distribution | <https://github.com/NousResearch/hermes-agent> |
| Hermes Python SDK | API `0.1.0-beta`, shipped with Hermes `1.1.0` | MIT (part of Hermes Agent) | Alpha.2 candidate runtime API; not bundled | <https://github.com/NousResearch/hermes-agent/tree/v1.1.0/hermes_sdk> |
| `@earendil-works/pi-coding-agent` | `1.10.0` | MIT | External Pi host and extension API | <https://github.com/earendil-works/pi> |
| `pi-subagents` | `0.90.0` | MIT | External Pi extension/API prerequisite | <https://github.com/nicobailon/pi-subagents> |
| pytest | `9.0.2` | MIT | Test-only tool | <https://github.com/pytest-dev/pytest> |
| Pydantic | `2.13.4` test-lock pin | MIT | SDK schema API support; Hermes supplies the runtime dependency | <https://github.com/pydantic/pydantic> |
| `ruamel.yaml` | `0.18.17` | MIT | Ephemeral current-catalog structural validation in hosted CI | <https://pypi.org/project/ruamel.yaml/0.18.17/> |
| TypeScript | `5.9.3` | Apache-2.0 | CI type-check tool | <https://github.com/microsoft/TypeScript> |
| `@types/node` | `22.19.19` | MIT | CI type-check declarations | <https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/node> |

The alpha.2 candidate imports the public Hermes SDK and Pydantic provided by the Hermes `>=1.1.0` host; it bundles neither. Its bridge-specific modules otherwise use Python's standard library. CI installs the listed test and type-check tools into ephemeral runners and checks the SDK source at its exact `1.1.0` commit. This notice is attribution, not a substitute for the upstream license texts or a complete license review of the external tools' transitive dependency graphs.
