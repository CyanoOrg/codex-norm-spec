# codex-norm-spec

A Codex adapter for conventions stored in
[.norm files](https://github.com/CyanoOrg/norm-spec). The first preview is
designed to deliver a target's rules before a write through the adapter.

[简体中文](README.zh-CN.md)

## Status

Repository bootstrap. A prototype has been exercised in isolated Codex
sessions. The packaged adapter and its release gates are planned in the
[first preview plan](docs/planning/v0.1-execution.md).

## Write workflow

1. Prepare an exact change for a target. The tool collects its inherited rules
   and returns a preparation receipt.
2. Review the rule message. Apply the same change on a later model request
   using the receipt. The tool rechecks the prepared change and rule identity
   before writing.

The planned guarantee covers mutations through the adapter's write tool.
Rule text from earlier tool results can remain in Codex request history.

## Development

See the [architecture](docs/ARCHITECTURE.md), [roadmap](ROADMAP.md),
[current status](docs/planning/status.md), and
[contribution workflow](CONTRIBUTING.md).

## License

[MIT](LICENSE).
