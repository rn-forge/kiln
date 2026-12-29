"""The Node dependency audit, and the list of accepted advisories."""

from __future__ import annotations

import json
import os
import subprocess
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from rn_forge.commons.fs.documents import YamlUtils

from rn_forge.kiln.composition import cycle
from tests.conftest import requires
from tests.modules.tasks.support import _node_lib_root

ADVISORY = "GHSA-aaaa-bbbb-cccc"

ADVISORIES = {
    "left-pad": [
        {
            "id": 1,
            "url": f"https://github.com/advisories/{ADVISORY}",
            "title": "t",
            "severity": "high",
            "vulnerable_versions": "<2.0.0",
            "cwe": [],
            "cvss": {"score": 7, "vectorString": None},
        }
    ]
}

LOCK = """\
lockfileVersion: '9.0'

settings:
  autoInstallPeers: true
  excludeLinksFromLockfile: false

importers:

  .:
    dependencies:
      left-pad:
        specifier: 1.3.0
        version: 1.3.0

packages:

  left-pad@1.3.0:
    resolution: {integrity: sha512-XI5MPzVNApjAyhQzphX8BkmKsKUxD4LdyK24iZeQGinBN9yTQT3bFlCBy/aVx2HrNcqQGsdot8ghrjyrvMCoEA==}

snapshots:

  left-pad@1.3.0: {}
"""


class _Registry(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_error(404)

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path != "/-/npm/v1/security/advisories/bulk":
            self.send_error(404)
            return
        body = json.dumps(ADVISORIES).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def registry() -> Iterator[str]:
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Registry)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/"
    server.shutdown()
    server.server_close()


@requires("task", "pnpm")
def test_an_accepted_advisory_passes_the_audit(tmp_path: Path, registry: str) -> None:
    root = _node_lib_root(tmp_path)
    cycle.apply(root)
    (root / "package.json").write_text(
        json.dumps(
            {
                "name": "demo",
                "version": "1.0.0",
                "dependencies": {"left-pad": "1.3.0"},
            }
        ),
        encoding="utf-8",
    )
    (root / "pnpm-lock.yaml").write_text(LOCK, encoding="utf-8")
    workspace = root / "pnpm-workspace.yaml"
    workspace.write_text(f"registry: {registry}\n", encoding="utf-8")
    tasks = YamlUtils.load((root / "tasks/node.yml").read_text(encoding="utf-8"))
    (command,) = tasks["tasks"]["lint:audit"]["cmds"]
    env = {
        k: v
        for k, v in os.environ.items()
        if k != "CI" and not k.lower().startswith(("npm_config_", "pnpm_config_"))
    }

    def audit() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", "-c", command],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )

    refused = audit()
    assert refused.returncode == 1, refused.stdout + refused.stderr
    assert ADVISORY in refused.stdout

    with workspace.open("a", encoding="utf-8") as file:
        file.write(f"auditConfig:\n  ignoreGhsas:\n    - {ADVISORY}\n")
    accepted = audit()
    assert accepted.returncode == 0, accepted.stdout + accepted.stderr


def test_apply_leaves_the_accepted_advisories_alone(tmp_path: Path) -> None:
    root = _node_lib_root(tmp_path)
    cycle.apply(root)
    workspace = root / "pnpm-workspace.yaml"
    workspace.write_text(
        f"auditConfig:\n  ignoreGhsas:\n    # no fixed version yet.\n    - {ADVISORY}\n",
        encoding="utf-8",
    )
    before = workspace.read_bytes()
    cycle.apply(root)
    assert workspace.read_bytes() == before
