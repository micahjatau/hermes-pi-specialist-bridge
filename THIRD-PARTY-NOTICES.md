# Third-party notices

This project does not bundle Hermes Agent, Pi, `pi-subagents`, Python, Node.js,
or the test/type-check tooling listed below. They are separate host or
verification dependencies. Their source, binaries, and transitive dependencies
remain under their respective owners' terms; this project does not relicense
them. Versions and license identifiers were checked from package or source
metadata for the observed verification baseline.

| Project / package | Version | License | Role | Project reference |
|---|---:|---|---|---|
| Hermes Agent | `1.0.8` | MIT | External host prerequisite | <https://github.com/NousResearch/hermes-agent> |
| `@earendil-works/pi-coding-agent` | `1.10.0` | MIT | External Pi host and extension API | <https://github.com/earendil-works/pi> |
| `pi-subagents` | `0.90.0` | MIT | External Pi extension/API prerequisite | <https://github.com/nicobailon/pi-subagents> |
| pytest | `9.0.2` | MIT | Test-only tool | <https://github.com/pytest-dev/pytest> |
| TypeScript | `5.9.3` | Apache-2.0 | CI type-check tool | <https://github.com/microsoft/TypeScript> |
| `@types/node` | `22.19.19` | MIT | CI type-check declarations | <https://github.com/DefinitelyTyped/DefinitelyTyped/tree/master/types/node> |

The bridge's runtime uses Python's standard library and does not require a
separately bundled Python or Node package. CI installs the listed test and
type-check tools into ephemeral runners. This notice is attribution, not a
substitute for the upstream license texts or a complete license review of the
external tools' transitive dependency graphs.
