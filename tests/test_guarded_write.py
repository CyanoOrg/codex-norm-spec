"""Exercise the packaged MCP entry point and the real pinned collector."""

import json
import os
import select
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fixtures import declaration

PLUGIN = "plugins/codex-norm-spec"


class Client:
    def __init__(self, plugin, workspace):
        env = {**os.environ, "CODEX_NORM_WORKSPACE": str(workspace)}
        self.process = subprocess.Popen(
            [sys.executable, "-E", "-B", "server/mcp_server.py"],
            cwd=plugin, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        self.request_id = 0

    def rpc(self, method, params=None):
        self.request_id += 1
        packet = {"jsonrpc": "2.0", "id": self.request_id, "method": method, "params": params or {}}
        self.process.stdin.write(json.dumps(packet).encode() + b"\n")
        self.process.stdin.flush()
        if not select.select([self.process.stdout], [], [], 12)[0]:
            raise AssertionError("MCP server did not respond")
        response = self.process.stdout.readline()
        if not response:
            raise AssertionError(self.process.stderr.read().decode())
        decoded = json.loads(response)
        assert decoded["id"] == self.request_id, decoded
        return decoded

    def tool(self, name, **arguments):
        response = self.rpc("tools/call", {"name": name, "arguments": arguments})["result"]
        result = json.loads(response["content"][0]["text"])
        assert result["apiVersion"] == "codex-norm-spec/write/v1", result
        assert response["isError"] == (result["result"] not in {"prepared", "written"}), response
        return result

    def close(self):
        self.process.stdin.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
        self.process.stdout.close()
        self.process.stderr.close()


class GuardedWriteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        market = os.environ.get("NORM_TEST_MARKETPLACE")
        if not market:
            raise RuntimeError("Set NORM_TEST_MARKETPLACE to an unpacked candidate marketplace")
        cls.plugin = Path(market).resolve() / PLUGIN
        cls.binary = cls.plugin / "runtime/norm"
        if not cls.binary.is_file():
            raise RuntimeError("No sealed runtime in the test package")

    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix="norm-write-tests-")
        self.addCleanup(directory.cleanup)
        self.fixture = Path(directory.name)
        self.workspace = self.fixture / "workspace"
        self.parent = self.workspace / "b"
        self.parent.mkdir(parents=True)
        self.file = self.parent / "edit.md"
        self.client = self.open_client()

    def open_client(self, plugin=None, workspace=None):
        client = Client(plugin or self.plugin, workspace or self.workspace)
        self.addCleanup(client.close)
        return client

    def prepare(self, path="b/edit.md", content="new\n", client=None):
        return (client or self.client).tool("prepare", path=path, content=content)

    def apply(self, receipt, path="b/edit.md", content="new\n", client=None):
        return (client or self.client).tool("apply", path=path, content=content, receipt=receipt)

    def assert_result(self, result, code):
        self.assertEqual(result["result"], code, result)

    def assert_no_stage(self):
        self.assertEqual(list(self.parent.glob(".codex-norm-*.tmp")), [])

    def test_initialize_and_schema(self):
        manifest = json.loads((self.plugin / ".codex-plugin/plugin.json").read_text())
        reply = self.client.rpc("initialize", {"protocolVersion": "2025-06-18"})["result"]
        self.assertEqual(reply["protocolVersion"], "2025-06-18")
        self.assertEqual(reply["serverInfo"]["version"], manifest["version"])
        tools = self.client.rpc("tools/list")["result"]["tools"]
        self.assertEqual([tool["name"] for tool in tools], ["prepare", "apply"])
        self.assertEqual(tools[1]["inputSchema"]["required"], ["path", "content", "receipt"])

    def test_create_preserves_rule_order_and_identity(self):
        (self.workspace / ".norm").write_text(declaration(".", "ROOT_RULE"))
        (self.parent / ".norm").write_text(declaration("b/", "B_RULE"))
        prepared = self.prepare(content="修改 🌱\n")
        self.assert_result(prepared, "prepared")
        self.assertEqual(prepared["scope"], "b")
        self.assertEqual(prepared["operation"], "create")
        self.assertEqual([entry["path"] for entry in prepared["rules"]], ["b/.norm", ".norm"])
        self.assertIn("B_RULE", prepared["rules"][0]["body"])
        self.assertRegex(prepared["rules"][0]["digest"], r"^sha256:[0-9a-f]{64}$")
        self.assertFalse(self.file.exists())
        self.assert_no_stage()
        self.assert_result(self.apply(prepared["receipt"], content="修改 🌱\n"), "written")
        self.assertEqual(self.file.read_bytes(), "修改 🌱\n".encode())
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o600)
        self.assert_result(self.apply(prepared["receipt"], content="修改 🌱\n"), "receipt_used")
        self.assert_no_stage()

    def test_empty_rule_set_and_replacement(self):
        self.file.write_text("old\n")
        self.file.chmod(0o640)
        prepared = self.prepare(content="")
        self.assert_result(prepared, "prepared")
        self.assertEqual(prepared["rules"], [])
        self.assertEqual(prepared["operation"], "replace")
        self.assertEqual(self.file.read_text(), "old\n")
        self.assert_result(self.apply(prepared["receipt"], content=""), "written")
        self.assertEqual(self.file.read_bytes(), b"")
        self.assertEqual(stat.S_IMODE(self.file.stat().st_mode), 0o640)

    def test_unissued_and_cross_process_receipts(self):
        self.assert_result(self.apply("unissued"), "prepare_required")
        prepared = self.prepare()
        self.assert_result(self.apply(prepared["receipt"], client=self.open_client()), "prepare_required")
        self.assertFalse(self.file.exists())

    def test_mismatch_and_malformed_apply_consume_receipt(self):
        for arguments, expected in (
            ({"path": "b/other.md", "content": "new\n"}, "prepared_change_mismatch"),
            ({"path": "b/edit.md", "content": "different\n"}, "prepared_change_mismatch"),
            ({"path": "b/edit.md"}, "invalid_arguments"),
        ):
            token = self.prepare()["receipt"]
            self.assert_result(self.client.tool("apply", receipt=token, **arguments), expected)
            self.assert_result(self.apply(token), "receipt_used")
            self.assertFalse(self.file.exists())
            self.assertFalse((self.parent / "other.md").exists())

    def test_external_file_change_and_creation(self):
        token = self.prepare()["receipt"]
        self.file.write_text("external create\n")
        self.assert_result(self.apply(token), "target_changed")
        self.assertEqual(self.file.read_text(), "external create\n")

        token = self.prepare()["receipt"]
        self.file.write_text("external edit\n")
        self.assert_result(self.apply(token), "target_changed")
        self.assertEqual(self.file.read_text(), "external edit\n")

    def test_rule_change_requires_fresh_delivery(self):
        rule = self.parent / ".norm"
        rule.write_text(declaration("b/", "BEFORE"))
        token = self.prepare()["receipt"]
        rule.write_text(declaration("b/", "AFTER"))
        self.assert_result(self.apply(token), "rules_changed")
        self.assertFalse(self.file.exists())
        self.assert_no_stage()
        prepared = self.prepare()
        self.assertIn("AFTER", prepared["rules"][0]["body"])
        self.assert_result(self.apply(prepared["receipt"]), "written")

    def test_invalid_and_oversize_rules_fail_closed(self):
        rule = self.parent / ".norm"
        token = self.prepare()["receipt"]
        rule.write_text("invalid norm\n")
        rejection = self.apply(token)
        self.assert_result(rejection, "collection_failed")
        self.assertEqual(rejection["upstreamCode"], "norm/parse/not-a1")
        self.assert_result(self.prepare(), "collection_failed")
        rule.write_text(declaration("b/", "x" * 14000))
        self.assert_result(self.prepare(), "collection_failed")
        self.assertFalse(self.file.exists())
        self.assert_no_stage()

    def test_symlinked_rule_cannot_leave_workspace(self):
        external = self.fixture / "external.norm"
        external.write_text(declaration("b/", "PRIVATE_RULE"))
        (self.parent / ".norm").symlink_to(external)
        result = self.prepare()
        self.assert_result(result, "collection_failed")
        self.assertNotIn("PRIVATE_RULE", json.dumps(result))
        self.assertFalse(self.file.exists())

    def test_unavailable_runtime_leaves_file_unchanged(self):
        alternate = self.fixture / "plugin"
        shutil.copytree(self.plugin, alternate)
        client = self.open_client(plugin=alternate)
        self.file.write_text("before\n")
        token = self.prepare(client=client)["receipt"]
        (alternate / "runtime/norm").unlink()
        self.assert_result(self.apply(token, client=client), "runtime_unavailable")
        self.assertEqual(self.file.read_text(), "before\n")
        self.assert_no_stage()

    def test_path_constraints(self):
        outside = self.fixture / "outside"
        outside.mkdir()
        (outside / "protected.md").write_text("outside\n")
        (self.workspace / "link").symlink_to(outside, target_is_directory=True)
        self.file.symlink_to(outside / "protected.md")
        for target in ("b/edit.md", "link/protected.md", "../outside/protected.md",
                       "/etc/anything", "no-parent/file.md", "b/../b/edit.md",
                       ".GIT/config", ".codex/config.toml", "b/\\outside", "b//edit.md"):
            with self.subTest(target=target):
                self.assert_result(self.prepare(path=target), "invalid_target")
        self.file.unlink()
        os.link(outside / "protected.md", self.file)
        self.assert_result(self.prepare(), "invalid_target")
        self.file.unlink()
        os.mkfifo(self.file)
        self.assert_result(self.prepare(), "invalid_target")
        self.assertEqual((outside / "protected.md").read_text(), "outside\n")

    def test_replaced_parent_and_workspace(self):
        prepared = self.prepare()
        self.parent.rename(self.workspace / "archived-b")
        self.parent.mkdir()
        self.assert_result(self.apply(prepared["receipt"]), "target_changed")
        self.assertFalse(self.file.exists())
        self.assertFalse((self.workspace / "archived-b/edit.md").exists())

        prepared = self.prepare()
        self.workspace.rename(self.fixture / "archived-workspace")
        self.parent.mkdir(parents=True)
        self.assert_result(self.apply(prepared["receipt"]), "workspace_unavailable")
        self.assertFalse(self.file.exists())

    def test_concurrent_applications_do_not_overwrite_the_winner(self):
        for original in (None, "base\n"):
            with self.subTest(operation="create" if original is None else "replace"):
                if original is not None:
                    self.file.write_text(original)
                peer = self.open_client()
                inputs = [(self.client, "first\n"), (peer, "second\n")]
                receipts = [(client, text, self.prepare(client=client, content=text)["receipt"])
                            for client, text in inputs]
                gate = threading.Barrier(2)

                def run(entry):
                    client, text, token = entry
                    gate.wait(timeout=5)
                    return text, self.apply(token, client=client, content=text)["result"]

                with ThreadPoolExecutor(max_workers=2) as pool:
                    outcomes = list(pool.map(run, receipts))
                winners = [text for text, code in outcomes if code == "written"]
                self.assertEqual(len(winners), 1, outcomes)
                self.assertTrue(any(code in {"write_busy", "target_changed"} for _, code in outcomes), outcomes)
                self.assertEqual(self.file.read_text(), winners[0])
                self.assert_no_stage()
                self.file.unlink()

    def test_wrong_workspace_is_disabled(self):
        client = self.open_client(workspace="relative")
        self.assert_result(self.prepare(client=client), "workspace_unavailable")
        self.assertFalse(self.file.exists())

    def test_receipt_expiry_returns_prepare_required(self):
        sys.path.insert(0, str(self.plugin / "server"))
        self.addCleanup(sys.path.remove, str(self.plugin / "server"))
        from guarded_write import GuardedWrite, Workspace
        from upstream import Collector
        from contract import ToolError
        engine = GuardedWrite(Workspace(self.workspace), Collector(self.binary))
        arguments = {"path": "b/edit.md", "content": "new\n"}
        with patch("guarded_write.time.monotonic", return_value=10):
            prepared = engine.call("prepare", arguments)
        with patch("guarded_write.time.monotonic", return_value=310), self.assertRaises(ToolError) as error:
            engine.call("apply", {**arguments, "receipt": prepared["receipt"]})
        self.assertEqual(error.exception.code, "prepare_required")
        self.assertFalse(self.file.exists())


if __name__ == "__main__":
    unittest.main()
