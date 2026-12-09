# Project status

## Bootstrap on 2026-12-09

The repository defines the original contribution and decision process.
Its CI uses the upstream norm-spec 0.2.0-rc.1 Linux archive with a pinned
digest and queries compatibility before validating repository conventions.

An isolated prototype on Codex CLI 0.174.0-alpha.17 used a local
loopback provider and one synthetic file. The captured write request
followed the prepared rule delivery. Attempts without a prior receipt,
with stale rules or changed input, and with a replayed receipt were
rejected before mutation. Earlier tool results could still carry rules
into later requests. This establishes a candidate contract for the
[packaged preview](v0.1-execution.md).

## In flight

- Specify typed requests, response errors, receipt lifetime, and precise
  write effects before implementing the MCP server.
- Turn the prototype probes into repeatable gates on a clean Codex install.
