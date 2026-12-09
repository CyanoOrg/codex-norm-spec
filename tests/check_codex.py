#!/usr/bin/env python3
"""Install the actual archive and assert rule delivery in real Codex requests."""

import argparse
import json
import os
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from fixtures import declaration

A = {"path": "a/edited.md", "content": "New A contents.\n"}
B = {"path": "b/edited.md", "content": "New B contents.\n"}
ROOT_RULE = "FIXTURE_SHARED_ROOT_RULE"
A_RULE = "FIXTURE_ONLY_A_RULE"
B_RULE = "FIXTURE_ONLY_B_RULE"
B_REVISED = "FIXTURE_REVISED_B_RULE"


def prepare(proposal):
    return "prepare", proposal


def apply(proposal, receipt):
    return "apply", {**proposal, "receipt": receipt}


def envelopes(value):
    if isinstance(value, list):
        for item in value:
            yield from envelopes(item)
    elif isinstance(value, dict):
        if value.get("apiVersion") == "codex-norm-spec/write/v1":
            yield value
        else:
            for item in value.values():
                yield from envelopes(item)
    elif isinstance(value, str):
        try:
            parsed = json.loads(value)
        except ValueError:
            return
        if isinstance(parsed, (list, dict)):
            yield from envelopes(parsed)


def advertised(body, name):
    for tool in body.get("tools", []):
        if tool.get("type") == "namespace" and "norm_write" in tool["name"]:
            for entry in tool["tools"]:
                if entry.get("name") == name:
                    return {"name": name, "namespace": tool["name"]}
        if tool.get("name", "").endswith("__norm_write__" + name):
            return {"name": tool["name"]}
    advertised_names = [item.get("name") for item in body.get("tools", [])]
    raise AssertionError(f"packaged {name} was not advertised: {advertised_names}")


def events(body, calls, step):
    response = {
        "id": f"resp_{step}", "object": "response", "created_at": 1,
        "status": "completed", "model": "fixture-model", "error": None,
        "output": [],
        "usage": {
            "input_tokens": 10, "output_tokens": 1, "total_tokens": 11,
            "input_tokens_details": {"cached_tokens": 0},
            "output_tokens_details": {"reasoning_tokens": 0},
        },
    }
    emitted = [{"type": "response.created", "response": {**response, "status": "in_progress"}}]
    for index, (name, arguments) in enumerate(calls):
        item = {
            **advertised(body, name),
            "id": f"fc_{step}_{index}", "type": "function_call", "status": "completed",
            "call_id": f"call_{step}_{index}", "arguments": json.dumps(arguments),
        }
        response["output"].append(item)
        emitted.extend([
            {"type": "response.output_item.added", "output_index": index,
             "item": {**item, "status": "in_progress", "arguments": ""}},
            {"type": "response.output_item.done", "output_index": index, "item": item},
        ])
    if not calls:
        part = {"type": "output_text", "text": "Fixture complete.", "annotations": [], "logprobs": []}
        item = {
            "id": f"msg_{step}", "type": "message", "status": "completed",
            "role": "assistant", "content": [part],
        }
        response["output"].append(item)
        emitted.extend([
            {"type": "response.output_item.added", "output_index": 0,
             "item": {**item, "status": "in_progress", "content": []}},
            {"type": "response.content_part.added", "item_id": item["id"], "output_index": 0,
             "content_index": 0, "part": {**part, "text": ""}},
            {"type": "response.output_text.delta", "item_id": item["id"], "output_index": 0,
             "content_index": 0, "delta": part["text"], "logprobs": []},
            {"type": "response.output_item.done", "output_index": 0, "item": item},
        ])
    emitted.append({"type": "response.completed", "response": response})
    return "".join("data: " + json.dumps(event) + "\n\n" for event in emitted) + "data: [DONE]\n\n"


class Fixture:
    def __init__(self, project):
        self.project = project
        self.rows = []
        self.error = None

    def respond(self, body):
        assert not body.get("previous_response_id"), "fixture requires full outgoing tool history"
        step = len(self.rows)
        outputs = [item["output"] for item in body["input"] if item["type"] == "function_call_output"]
        results = list(envelopes(outputs))
        prepared = {result["path"]: result for result in results if result["result"] == "prepared"}
        codes = {result["result"] for result in results}
        text = json.dumps(results)
        path_a = self.project / A["path"]
        path_b = self.project / B["path"]
        seen_a = path_a.read_text()
        seen_b = path_b.read_text() if path_b.is_file() else None
        if step == 0:
            assert not results and seen_a == "Original A contents.\n" and seen_b is None
            calls = [prepare(A), apply(A, "unissued-in-the-same-batch")]
        elif step == 1:
            assert "prepare_required" in codes and seen_a == "Original A contents.\n" and seen_b is None
            self.expect_rules(prepared[A["path"]], ["a/.norm", ".norm"], A_RULE)
            calls = [apply(A, prepared[A["path"]]["receipt"])]
        elif step == 2:
            assert "written" in codes and seen_a == A["content"] and seen_b is None
            assert B_RULE not in text
            calls = [prepare(B)]
        elif step == 3:
            assert A_RULE in text and seen_b is None
            self.expect_rules(prepared[B["path"]], ["b/.norm", ".norm"], B_RULE)
            assert text.count(ROOT_RULE) == 2
            (self.project / "b/.norm").write_text(declaration("b/", B_REVISED))
            calls = [apply(B, prepared[B["path"]]["receipt"])]
        elif step == 4:
            assert "rules_changed" in codes and seen_b is None
            calls = [prepare(B)]
        elif step == 5:
            assert seen_b is None and A_RULE in text and B_RULE in text
            self.expect_rules(prepared[B["path"]], ["b/.norm", ".norm"], B_REVISED)
            calls = [apply(B, prepared[B["path"]]["receipt"])]
        elif step == 6:
            assert seen_b == B["content"]
            assert any(result["result"] == "written" and result["path"] == B["path"] for result in results)
            calls = [apply(B, prepared[B["path"]]["receipt"])]
        elif step == 7:
            assert seen_b == B["content"] and "receipt_used" in codes
            calls = []
        else:
            raise AssertionError("unexpected provider request after the fixture completed")
        self.rows.append({
            "request": step + 1, "calls": [tool for tool, _ in calls],
            "results": sorted(codes), "aWasWritten": seen_a == A["content"],
            "bWasWritten": seen_b == B["content"], "aRule": A_RULE in text,
            "bRule": B_RULE in text, "revisedBRule": B_REVISED in text,
            "rootCopies": text.count(ROOT_RULE),
        })
        return events(body, calls, step)

    @staticmethod
    def expect_rules(result, paths, marker):
        assert [rule["path"] for rule in result["rules"]] == paths, result
        assert all(rule["digest"].startswith("sha256:") for rule in result["rules"]), result
        assert marker in result["rules"][0]["body"], result
        assert ROOT_RULE in result["rules"][1]["body"], result
        assert result["receipt"].startswith("norm_")


def handler_for(fixture):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            if self.path.startswith("/v1/models"):
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"models":[],"data":[]}')
            else:
                self.send_error(404)

        def do_POST(self):
            try:
                assert self.path == "/v1/responses", self.path
                length = int(self.headers["content-length"])
                data = fixture.respond(json.loads(self.rfile.read(length))).encode()
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.end_headers()
                self.wfile.write(data)
            except Exception as error:
                fixture.error = error
                self.send_error(500, "fixture assertion failed")

    return Handler


def run(codex, market):
    with tempfile.TemporaryDirectory(prefix="codex-norm-e2e-") as temporary:
        root = Path(temporary).resolve()
        project = root / "workspace"
        profile = root / "profile"
        home = root / "home"
        for directory in (project / "a", project / "b", profile, home):
            directory.mkdir(parents=True)
        (project / ".norm").write_text(declaration(".", ROOT_RULE))
        (project / "a/.norm").write_text(declaration("a/", A_RULE))
        (project / "b/.norm").write_text(declaration("b/", B_RULE))
        (project / A["path"]).write_text("Original A contents.\n")
        catalog = root / "models.json"
        catalog.write_text(json.dumps({"models": [{
            "slug": "fixture-model", "display_name": "Fixture model", "supported_reasoning_levels": [],
            "base_instructions": "Follow the synthetic test.", "shell_type": "unified_exec",
            "apply_patch_tool_type": "freeform", "visibility": "list", "supported_in_api": True,
            "priority": 0, "support_verbosity": False, "truncation_policy": {"mode": "tokens", "limit": 10000},
            "experimental_supported_tools": [],
        }]}))
        env = {
            "PATH": os.environ["PATH"], "HOME": str(home), "CODEX_HOME": str(profile),
            "TERM": "dumb", "NO_PROXY": "127.0.0.1,localhost", "NORM_FIXTURE_KEY": "loopback",
            "CODEX_NORM_WORKSPACE": str(project),
        }
        fixture = Fixture(project)

        def cli(*args):
            return subprocess.run(
                [codex, *args], cwd=project, env=env, stdin=subprocess.DEVNULL,
                capture_output=True, text=True, check=True, timeout=75,
            ).stdout

        with ThreadingHTTPServer(("127.0.0.1", 0), handler_for(fixture)) as server:
            port = server.server_address[1]
            (profile / "config.toml").write_text(f'''
model_catalog_json = {json.dumps(str(catalog))}
model = "fixture-model"
model_provider = "norm_loopback"
approval_policy = "never"
web_search = "disabled"
check_for_update_on_startup = false

[features]
remote_models = false

[model_providers.norm_loopback]
name = "Local fixture"
base_url = "http://127.0.0.1:{port}/v1"
wire_api = "responses"
env_key = "NORM_FIXTURE_KEY"
supports_websockets = false
request_max_retries = 0
stream_max_retries = 0

[plugins."codex-norm-spec@norm-spec-local".mcp_servers.norm_write]
default_tools_approval_mode = "approve"
''')
            server_thread = threading.Thread(target=server.serve_forever, daemon=True)
            server_thread.start()
            try:
                cli_version = cli("--version").strip()
                cli("plugin", "marketplace", "add", str(market))
                installed = json.loads(cli("plugin", "add", "codex-norm-spec@norm-spec-local", "--json"))
                assert Path(installed["installedPath"]).is_relative_to(profile), installed
                assert installed["version"] == "0.1.0-alpha.1", installed
                cli("exec", "--skip-git-repo-check", "--ephemeral", "--sandbox", "workspace-write",
                    "--json", "Run the synthetic guarded-write test.")
            except subprocess.CalledProcessError as error:
                if fixture.error is not None:
                    raise fixture.error from error
                raise RuntimeError(f"Codex fixture failed:\n{error.stdout}\n{error.stderr}") from error
            finally:
                server.shutdown()
                server_thread.join(timeout=5)
        assert fixture.error is None, fixture.error
        assert len(fixture.rows) == 8, fixture.rows
        assert (project / A["path"]).read_text() == A["content"]
        assert (project / B["path"]).read_text() == B["content"]
        return {"codex": cli_version, "version": installed["version"], "requests": fixture.rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", required=True)
    parser.add_argument("--marketplace", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = run(args.codex, args.marketplace.resolve(strict=True))
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(f"Verified the installed {report['version']} on {report['codex']} across {len(report['requests'])} requests.")
