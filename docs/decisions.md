# Decisions

Append decisions in order. Supersede an earlier decision by referencing it in
a new entry.

## D001 — Start with an independent guarded-write adapter

Accepted 2026-12-09.

Start with explicit preparation before a covered write through a Codex
MCP tool. Pin the first preview's verification to norm-spec
`0.2.0-rc.1` and discover `norm-spec/collect/v2` at the compatibility
boundary. Keep parsing, inheritance, and validation in norm-spec. Adopt
norm-adapter-sdk under an exact pin when a shared projection is needed.

The intended contract follows the isolated prototype in the
[status document](planning/status.md). Adapter claims cover measured
delivery and writes. A future decision can extend the scope when the
host supplies a replaceable request projection.

## D002 — Use the norm-spec family contribution and release workflow

Accepted 2026-12-09.

Start as a public MIT project with its own preview cadence. Keep signed,
linear main history, mandatory green CI, maintainer-reviewed pull
requests, and immutable version tags. Use the four ruleset names in
[norm-spec D019](https://github.com/CyanoOrg/norm-spec/blob/main/docs/decisions.md#d019--family-wide-ruleset-unification-supersedes-two-d018-execution-details)
with no bypass actors. Maintainers promote exact candidate heads locally.
Automation prepares branches and pull requests.

## D003 — Bind the preview to one workspace and an exact UTF-8 write

Accepted 2026-12-09.

The CLI operator supplies the trusted workspace at process launch using
`CODEX_NORM_WORKSPACE`. The installed stdio server binds the process to
that existing directory. Tool inputs carry a workspace-relative path
and the complete proposed UTF-8 file content. `prepare` returns the
ordered `collect/v2` chain, operation, and a short-lived receipt.
`apply` also takes that receipt. It consumes a recognized receipt on
the first apply attempt and requires a fresh preparation after failure.
The binding includes the target and parent identity, expected file
state or absence, proposed content digest, and ordered rule identity.

Use descriptor-relative path checks on macOS and Linux. Reject path
escapes, symlink components, special and hard-linked destination files,
and host control paths. Serialize adapter applies within the workspace,
recheck state before commit, and publish complete bytes atomically.
The preview assumes a trusted workspace and cooperating writers.
POSIX replacement of an existing file does not offer an atomic
compare-and-swap against an independent writer. The guard detects
observed external changes and protects new files with no-clobber
creation. It does not interpret the meaning of natural-language rules.

Distribute the plugin with the verified norm-spec `0.2.0-rc.1` binary
for the matching platform. The builder checks the upstream archive digest.
The server uses the packaged binary and checks its compatibility report.
Use a standard-library Python 3.11 or newer server in the CLI preview.
Verify package installation from a local marketplace and verify request
delivery with an isolated Codex CLI and loopback provider.

[Tool contract](TOOL-PROTOCOL.md)
