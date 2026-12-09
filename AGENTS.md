# AGENTS.md

codex-norm-spec is the Codex adapter for .norm. Start with
[decisions](docs/decisions.md), [architecture](docs/ARCHITECTURE.md), and
[current status](docs/planning/status.md).

- Follow the repository `.norm` and the [contribution workflow](CONTRIBUTING.md).
- Let upstream own parsing, inheritance, resolution, diagnostics, and validation.
- Put Codex tools, packaging, and host lifecycle behavior here. Record changes
  to the write contract or enforcement boundary before implementation.
- Keep the two README files aligned. Add user-facing changes under
  `[Unreleased]` in the changelog.
- Validate documentation with the pinned upstream `norm validate --all --strict`.
  For a request-delivery claim, inspect the actual provider request. For a
  write-guard claim, inspect filesystem state before and after execution.
- Use topic branches and signed commits. Get an independent written review for
  changes to the protocol, enforcement, or release process before maintainer
  review. The maintainer promotes the exact reviewed commit locally.
