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
