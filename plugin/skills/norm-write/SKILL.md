---
name: norm-write
description: Use for .norm-guided edits through codex-norm-spec, including the first write to a directory.
---

For each file the user has authorized you to change, prepare the workspace-relative
path and its complete proposed content with the norm_write prepare tool.
Read the ordered .norm entries and relevant references in the result. If any rule
requires different content, prepare the revised proposal and read its result.

Call norm_write apply in a later model request with the fresh receipt, the exact
path, and the exact prepared content. If it reports a failure, surface the issue
or prepare again after resolving it. Use the guarded tools for the requested
guarded writes. Ask the user before switching to a different write path.
