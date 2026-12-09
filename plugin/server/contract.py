"""Shared constants for the plugin and its pinned upstream runtime."""

VERSION = "0.1.0-alpha.1"
WRITE_API = "codex-norm-spec/write/v1"
NORM_VERSION = "0.2.0-rc.1"
COLLECT_API = "norm-spec/collect/v2"
COLLECT_DIGEST = "sha256:89df10e7008ab38c56c4348f72d9d1bfd771e925708d7809bb044a172f04e954"

MAX_CONTENT_BYTES = 256 * 1024
MAX_RULE_BYTES = 12 * 1024
RECEIPT_SECONDS = 300
MAX_RECEIPTS = 128


class ToolError(Exception):
    def __init__(self, code, message, **details):
        super().__init__(message)
        self.code = code
        self.details = details

    def result(self):
        return {
            "apiVersion": WRITE_API,
            "result": self.code,
            "message": str(self),
            **self.details,
        }
