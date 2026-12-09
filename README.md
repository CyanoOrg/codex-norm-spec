# codex-norm-spec

Deliver the applicable [.norm files](https://github.com/CyanoOrg/norm-spec)
to Codex before a write through the adapter.

[简体中文](README.zh-CN.md)

## Status

The `0.1.0-alpha.1` candidate supports guarded writes in Codex CLI.
It packages norm-spec `0.2.0-rc.1` for macOS arm64 and Linux x86-64
and requires Python 3.11 or newer. See the
[verified versions and evidence](docs/planning/status.md).

## Install

Build the marketplace from the repository with `python3 scripts/package.py`,
or obtain the matching checked candidate archive and checksum from GitHub
Actions. The builder verifies the upstream archive and accepts a local
copy through `--norm-archive`. Run these commands with the chosen archive.

```sh
cd /path/to/artifacts
shasum -a 256 -c codex-norm-spec-0.1.0-alpha.1-PLATFORM.tar.gz.sha256
mkdir norm-spec-marketplace
tar -xzf codex-norm-spec-0.1.0-alpha.1-PLATFORM.tar.gz -C norm-spec-marketplace
codex plugin marketplace add "$(pwd -P)/norm-spec-marketplace"
codex plugin add codex-norm-spec@norm-spec-local
```

Keep the marketplace directory at its registered path. In the workspace
you want to authorize, launch Codex with `CODEX_NORM_WORKSPACE` set for
that process.

```sh
CODEX_NORM_WORKSPACE="$(pwd -P)" codex
```

## Write workflow

Ask Codex to use the `norm-write` skill for the edit.

1. `prepare` collects the target's applicable rules and returns a receipt
   for the exact proposed content.
2. Review the returned rules. If they change the proposal, prepare the new
   content. In a later request `apply` rechecks the original file and rules
   before publishing the same proposed content.

The guarantee covers writes through this adapter. Built-in edits and shell
commands use their own write paths. Earlier tool results can stay in Codex
request history. See the [tool contract](docs/TOOL-PROTOCOL.md) for arguments,
errors, and supported file effects.

## Development

See the [architecture](docs/ARCHITECTURE.md),
[preview gates](docs/planning/v0.1-execution.md), and
[contribution workflow](https://github.com/CyanoOrg/codex-norm-spec/blob/main/CONTRIBUTING.md).

## License

[MIT](LICENSE).
