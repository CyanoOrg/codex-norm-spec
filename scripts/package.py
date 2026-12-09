#!/usr/bin/env python3
"""Build a reproducible local Codex marketplace from a sealed norm-spec archive."""

import argparse
import gzip
import hashlib
import io
import json
import platform
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "plugin/server"))
from contract import NORM_VERSION, VERSION  # noqa: E402

ASSET_SHA256 = {
    "aarch64-apple-darwin": "b91569bdb3f78fa3012d493eee7bb7f9240f125f75d3116d5ad8508ce21399c3",
    "x86_64-unknown-linux-gnu": "009f1ba4e614f59be059160219cb3e9fc2c6b7fdd91de8ce9e29b35d4edd5720",
}
HOST_TARGET = {("Darwin", "arm64"): "aarch64-apple-darwin", ("Linux", "x86_64"): "x86_64-unknown-linux-gnu"}
MARKETPLACE = {
    "name": "norm-spec-local",
    "interface": {"displayName": "Norm Spec"},
    "plugins": [{
        "name": "codex-norm-spec",
        "source": {"source": "local", "path": "./plugins/codex-norm-spec"},
        "policy": {"installation": "AVAILABLE", "authentication": "ON_USE"},
        "category": "Developer Tools",
    }],
}
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024


def upstream_files(target, offline_archive):
    stem = f"norm-spec-{NORM_VERSION}-{target}"
    if offline_archive:
        source = offline_archive.open("rb")
    else:
        url = f"https://github.com/CyanoOrg/norm-spec/releases/download/v{NORM_VERSION}/{stem}.tar.gz"
        source = urllib.request.urlopen(url, timeout=30)
    with source:
        blob = source.read(MAX_ARCHIVE_BYTES + 1)
    if len(blob) > MAX_ARCHIVE_BYTES or hashlib.sha256(blob).hexdigest() != ASSET_SHA256[target]:
        raise ValueError("norm-spec archive checksum does not match the pinned release")
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as tar:
        files = []
        for upstream, packaged, mode in (
            ("bin/norm", "runtime/norm", 0o755),
            ("LICENSE", "runtime/LICENSE", 0o644),
        ):
            member = tar.getmember(f"{stem}/{upstream}")
            if not member.isfile():
                raise ValueError(f"expected a regular file for {upstream}")
            with tar.extractfile(member) as stream:
                files.append((packaged, stream.read(), mode))
        return files


def build(target, offline_archive, output):
    files = [
        ("./.agents/plugins/marketplace.json", (json.dumps(MARKETPLACE, indent=2) + "\n").encode(), 0o644),
    ]
    prefix = "./plugins/codex-norm-spec/"
    paths = (
        ".codex-plugin/plugin.json", ".mcp.json", "server/contract.py", "server/upstream.py",
        "server/guarded_write.py", "server/mcp_server.py", "skills/norm-write/SKILL.md",
    )
    for name in paths:
        files.append((prefix + name, (ROOT / "plugin" / name).read_bytes(), 0o644))
    files.extend((prefix + name, blob, mode) for name, blob, mode in upstream_files(target, offline_archive))
    docs = ("docs/ARCHITECTURE.md", "docs/TOOL-PROTOCOL.md", "docs/decisions.md",
            "docs/planning/status.md", "docs/planning/v0.1-execution.md")
    for name in ("LICENSE", "README.md", "README.zh-CN.md", "SECURITY.md", *docs):
        files.append((prefix + name, (ROOT / name).read_bytes(), 0o644))

    output.mkdir(parents=True, exist_ok=True)
    destination = output / f"codex-norm-spec-{VERSION}-{target}.tar.gz"
    with destination.open("wb") as stream, gzip.GzipFile(filename="", mode="wb", fileobj=stream, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode="w") as bundle:
            for name, data, mode in sorted(files):
                member = tarfile.TarInfo(name)
                member.size = len(data)
                member.mode = mode
                bundle.addfile(member, io.BytesIO(data))
    checksum = hashlib.sha256(destination.read_bytes()).hexdigest()
    destination.with_suffix(".gz.sha256").write_text(f"{checksum}  {destination.name}\n", encoding="ascii")
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=ASSET_SHA256, default=HOST_TARGET.get((platform.system(), platform.machine())))
    parser.add_argument("--norm-archive", type=Path, help="Use a local copy of the exact pinned archive.")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if args.target is None:
        parser.error("this platform has no preview package, specify --target to cross-package")
    print(build(args.target, args.norm_archive, args.output_dir))


if __name__ == "__main__":
    main()
