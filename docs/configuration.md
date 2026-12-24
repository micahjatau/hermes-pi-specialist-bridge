# Configuration

No agent definitions or personal settings are bundled. Create and review user-scope Pi agent definitions in the operator's configured `agent_dir`; the bridge only exposes names explicitly present in `specialists` and backed by a matching `<name>.md` file.

## Settings example

This is illustrative only; replace paths with a dedicated disposable workspace and owner-controlled cache directory.

```yaml
plugins:
  entries:
    pi-specialist-bridge:
      enabled: false
      settings:
        workspace_root: "/path/to/disposable-workspace-root"
        agent_dir: "~/.pi/agent/agents"
        session_root: "~/.hermes/cache/hermes-pi-specialist-bridge"
        specialists:
          architect: direct
          implementer: worktree
          reviewer: direct
        reviewer_specialist: reviewer
```

The `specialists` value is a mapping from a safe filename stem (`[a-z][a-z0-9._-]{0,95}`) to one dispatch mode:

- `direct`: use Pi's native `spawn` API. This does not enforce read-only tools or access restrictions; agent-definition tool permissions and host OS permissions still apply.
- `worktree`: use Pi's native `runs.run` API with `worktree: true`. This requests a Pi-managed worktree; it is not an OS sandbox and does not guarantee every possible side effect is confined.

If `reviewer_specialist` is set, it must name an available `direct` specialist. The handoff task requests a non-mutating review, but that text is not an enforced security boundary. Do not configure a writer-capable agent as the review target if you require non-mutating behavior.

## Operator checks

1. Set `workspace_root` to a dedicated test root. The `workspace` argument to every operation must be an absolute existing directory contained within it.
2. Verify each configured name resolves to the intended user-scope agent file; do not include an agent definition you would not authorize to run under the host's normal Pi permissions.
3. Set `agent_dir` and `session_root` explicitly if the defaults are not appropriate. Restrict access to session data at the OS level.
4. Configure `reviewer_specialist` only after verifying it is `direct` and its agent definition is suitable for the intended review task.
5. Keep Hermes' native approval behavior enabled. Do not grant built-in-tool overrides or auto-approve bridge calls.
6. Use `hermes plugins config pi-specialist-bridge` to inspect/edit declared settings after a future authorized installation. Confirm the effective toolset in a disposable session before sending any task.

Changing settings does not create an approval. Any mutating tool call still requires a native one-call human approval for the exact canonical arguments.
