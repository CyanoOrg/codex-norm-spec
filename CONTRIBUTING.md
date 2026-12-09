# Contributing

1. Read `AGENTS.md` and `.norm`. Place cross-cutting behavior proposals in
   [planning](docs/planning/status.md) and record accepted contract changes
   in the [decision log](docs/decisions.md) before implementing them.
2. Create a topic branch from current `main`. Use signed Conventional Commits.
   Rebase when needed to preserve linear history.
3. Run the checks that cover the change. The repository gate validates `.norm`
   with the exact upstream version in [CI](.github/workflows/ci.yml).
   Changes to context delivery or writes must include the corresponding
   request and filesystem evidence from the preview plan.
4. Open a pull request with the change, its scope, and verification at the
   candidate head. Get an independent written review for protocol,
   enforcement, and release work.
5. The maintainer reviews the candidate and promotes the approved, green
   signed head from a local checkout. Tag a release at the promoted commit
   after its exact-head gates pass.

Follow the [code of conduct](CODE_OF_CONDUCT.md). Report vulnerabilities
through the [security policy](SECURITY.md).
