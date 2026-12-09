"""Synthetic conventions shared by the MCP and provider-request checks."""


def declaration(scope, marker):
    metadata = ["  layer: root", "  profile: root"] if scope == "." else ["  layer: module"]
    return "\n".join([
        "---", "metadata:", *metadata,
        f'  scope: "{scope}"', '  version: "1.0"', "  description: Test declaration",
        "---", "", "# Rules", "", marker, "",
    ])
