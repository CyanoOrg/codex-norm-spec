"""Use the packaged collector without implementing norm-spec semantics."""

import json
import re
import subprocess

from contract import COLLECT_API, COLLECT_DIGEST, MAX_RULE_BYTES, NORM_VERSION, ToolError


def decode(response):
    try:
        return json.loads(response.stdout)
    except (UnicodeError, ValueError, RecursionError):
        return None


class Collector:
    def __init__(self, binary):
        self.binary = binary
        self.verified = False

    def command(self, *arguments):
        try:
            return subprocess.run(
                [self.binary, *arguments], stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                timeout=5, check=False,
            )
        except subprocess.TimeoutExpired as error:
            code = "collection_failed" if arguments[0] == "collect" else "runtime_unavailable"
            raise ToolError(code, "The pinned norm-spec process timed out.") from error
        except OSError as error:
            self.verified = False
            raise ToolError("runtime_unavailable", "The packaged norm-spec runtime could not run.") from error

    def verify(self):
        if self.verified:
            return
        response = self.command("compatibility")
        report = decode(response)
        try:
            valid = (
                response.returncode == 0
                and report["apiVersion"] == "norm-spec/compatibility/v1"
                and report["product"] == {"name": "norm-spec", "version": NORM_VERSION}
                and COLLECT_API in report["machineApis"]
                and any(
                    suite["suite"] == "norm-spec/collect-v2-cli/v1"
                    and suite["contractDigest"] == COLLECT_DIGEST
                    for suite in report["conformanceSuites"]
                )
            )
        except (KeyError, TypeError):
            valid = False
        if not valid:
            raise ToolError("runtime_unavailable", "The packaged norm-spec compatibility pin did not match.")
        self.verified = True

    def collect(self, root, scope):
        self.verify()
        response = self.command("collect", "--root", str(root), "--batch", "--target=" + scope)
        report = decode(response)
        if response.returncode:
            error = report.get("error") if isinstance(report, dict) else None
            upstream_code = error.get("code") if isinstance(error, dict) else None
            details = {}
            if isinstance(upstream_code, str) and re.fullmatch(r"norm/[a-z0-9/-]{1,100}", upstream_code):
                details["upstreamCode"] = upstream_code
            raise ToolError("collection_failed", "norm-spec could not collect the applicable rules.", **details)

        try:
            (selected,) = report["scopes"]
            rules = selected["norms"]
            valid = (
                report["apiVersion"] == COLLECT_API
                and report["root"] == "."
                and selected["target"] == scope
                and isinstance(rules, list)
                and all(
                    set(rule) == {"path", "digest", "frontmatter", "body"}
                    and isinstance(rule["path"], str)
                    and re.fullmatch(r"sha256:[a-f0-9]{64}", rule["digest"])
                    and isinstance(rule["frontmatter"], dict)
                    and isinstance(rule["body"], str)
                    for rule in rules
                )
            )
        except (KeyError, TypeError, ValueError):
            valid = False
        if not valid:
            raise ToolError("collection_failed", "norm-spec returned an unexpected collect/v2 result.")
        if len(json.dumps(rules, ensure_ascii=False, separators=(",", ":")).encode()) > MAX_RULE_BYTES:
            raise ToolError("collection_failed", "The applicable rules exceed the whole-result delivery limit.")
        return rules
