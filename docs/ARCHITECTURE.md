# Architecture

## Responsibilities

Upstream norm-spec resolves targets and owns .norm parsing, inheritance,
and validation. The adapter consumes its structured collect/v2 result and
preserves source paths, target chains, and rule identity.

Codex owns the model request, tool scheduling, and sandbox. The adapter
projects a prepared target's rules through a tool result and mediates
writes routed through its own MCP tool.

## Guarded write

`prepare` resolves the workspace and target, including an existing parent
for a new file. It reads the original file state and collects applicable
rules with the pinned upstream runtime. It returns the target, rule
provenance, and an opaque receipt for one exact proposed change. The
preparation has no write effect.

`apply` uses a valid receipt from an earlier preparation. It verifies
the workspace and target containment, proposed change, base file state,
and freshly collected rule identities under the write boundary. It
consumes the receipt once. An unavailable dependency, an invalid
target, or a mismatch fails before the covered write. A valid empty
rule chain is represented explicitly.

The preview requires request evidence that the model sees the receipt
and rules before choosing the covered write. Apply attempts from a
tool batch that lacks a previously issued receipt must fail. The
[execution plan](planning/v0.1-execution.md) tracks the proof for the
packaged implementation.

## Scope lifetime

Codex can retain `prepare` results as ordinary tool history. Preparation
delivers the rules for the next covered write. Request-scoped retirement
would require a host-managed projection or a way to withdraw the
earlier results from model input. Built-in edits and shell writes
remain outside the adapter's guarded tool.
