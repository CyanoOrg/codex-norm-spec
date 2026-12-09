# Guarded write tool contract

Both MCP tools use the `codex-norm-spec/write/v1` result envelope. Run one
Codex CLI process with `CODEX_NORM_WORKSPACE` set to the intended absolute
workspace root. The tools cannot select a different root. Use the plugin in
the workspace the operator has authorized.

## Requests

| Argument | prepare | apply |
| --- | --- | --- |
| `path` | Required. Slash-separated relative file path with an existing parent. | Same path as prepare. |
| `content` | Required. Exact full replacement text in UTF-8, up to 256 KiB. | Same bytes as prepare. |
| `receipt` | Returned on success. | Required. Opaque token previously returned by prepare. |

Empty content is valid. Path components `.` and `..`, symlinks, absolute
paths, control characters, backslashes, and `.git`, `.codex` and `.agents`
components are rejected. Existing destinations must be ordinary,
single-link, user-owned UTF-8 files. The adapter does not create parent
directories. Prepare collects for the target's parent, including when
the destination is new.

## Results

A successful `prepare` includes `path`, `operation` (`create` or `replace`),
`scope`, ordered `rules`, `expiresInSeconds`, and `receipt`. Each rule carries
the upstream path, digest, frontmatter, and body. An empty `rules` array
is a successful collection. The server caps the compact rules JSON at 12 KiB. It rejects larger
chains without issuing a receipt.

A successful `apply` returns `path` and `operation` after the complete bytes
are visible. Create publishes a private file without overwriting an
existing name. Replace preserves the regular file's permission bits and
group. It replaces the inode and metadata such as file timestamps. Creation uses a
short-lived, same-directory staging file. Interruption between publishing
and removing the staging link can leave a complete destination and a
hidden .codex-norm-*.tmp link.

Receipts expire after five minutes, live in one server process, and cannot
be reused after a recognized apply attempt. A process remembers up to 128
live or spent receipts in the window. The first attempt consumes the receipt
even if the input, file, rules or operation no longer match. On failure,
review the diagnostic and prepare again before calling apply.

## Errors

MCP tool errors set `isError` and report a stable `result` with a short
`message`. A typed upstream failure may include `upstreamCode`.

| Result | Condition |
| --- | --- |
| `invalid_arguments` | The request schema or text limit failed. |
| `workspace_unavailable` | The startup workspace is missing, invalid, or has been replaced. |
| `invalid_target` | The path is unsupported or cannot be opened safely. |
| `runtime_unavailable` | The packaged runtime cannot run or fails compatibility checks. |
| `collection_failed` | Collection fails, is malformed, times out, or exceeds the delivery limit. |
| `prepare_required` | The token is unknown to this process or expired. |
| `receipt_used` | A previous attempt consumed this token. |
| `receipt_limit` | This process has reached the maximum number of unexpired receipts. |
| `prepared_change_mismatch` | The target or exact proposed bytes differ from prepare. |
| `target_changed` | The parent or original file state differs from prepare or changes before commit. |
| `rules_changed` | The current ordered chain has a different path or digest. |
| `write_busy` | Another adapter apply holds the workspace commit lock. |
| `write_failed` | The filesystem rejected the guarded operation. |

The rules and token are delivered together in MCP text content. Call apply
only after reviewing that result in a later model request. The adapter can
reject a call without a valid token. The host controls what history reaches
the model and how much of that history remains.
