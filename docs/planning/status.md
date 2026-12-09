# Project status

## 0.1.0-alpha.1 candidate

The adapter implements the [single-file write contract](../TOOL-PROTOCOL.md)
from D003. The package builder carries norm-spec `0.2.0-rc.1` under the
published archive digests. The local marketplace installs the sealed
runtime, the MCP server, and the `norm-write` skill.

An isolated macOS arm64 profile installed the candidate and exercised it on
Codex CLI `0.174.0-alpha.17` with a loopback provider. The provider observed
eight requests. Preparing and trying an unissued apply in the same batch left
A's original content intact. B's inherited rule reached the request selecting
its first apply while B was absent. Updating B's rule rejected that apply.
A fresh preparation reached a later successful write, and replay of its receipt
was rejected. A's old tool result and a second copy of the shared root remained
in the request after B's preparation.

The packaged stdio tests cover empty and invalid rule sets, stale files,
concurrent writes, receipt lifetime, wrong targets, and a missing runtime.
CI runs package, stdio and installed-host verification on Linux x86-64
and macOS arm64. The required `norm-validate` gate aggregates both results.

## Promotion

Use the candidate archive and request trace from the reviewed exact-head CI
run. The promotion and release-install gates in the
[execution plan](v0.1-execution.md) remain open.
