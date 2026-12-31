"""The `integration` check: a package's tests against its declared service containers."""

from __future__ import annotations

import math
import os
import subprocess
import time
from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from rn_forge.kiln.devops import failure, proc
from rn_forge.kiln.devops.ci import Package, Service

INTERVAL = 2.0


def _retries(service: Service) -> int:
    return math.ceil(service.health_wait / INTERVAL)


class Runner(Protocol):
    """Runs a command and returns its result.

    `env` is added to the process environment; `capture` returns stdout as text.
    """

    def __call__(
        self,
        command: list[str],
        env: dict[str, str] | None = None,
        capture: bool = False,
    ) -> subprocess.CompletedProcess[str]: ...


def subprocess_runner(
    command: list[str], env: dict[str, str] | None = None, capture: bool = False
) -> subprocess.CompletedProcess[str]:
    """Run `command` with `subprocess`; the default `Runner`."""
    return proc.run(
        command, env={**os.environ, **env} if env else None, capture=capture
    )


def container(package: Package, service: Service) -> str:
    """Return the name of the container that runs `service` for `package`."""
    return f"kiln-ci-{package.name}-{service.name}"


def start_command(package: Package, service: Service) -> list[str]:
    """Return the `docker run` command for `service`."""
    command = ["docker", "run", "-d", "--name", container(package, service)]
    for key, value in service.env.items():
        command += ["-e", f"{key}={value}"]
    for port in service.ports:
        command += ["-p", port]
    for volume in service.volumes:
        source, _, rest = volume.partition(":")
        target = os.path.abspath(os.path.join(package.dir, source))
        command += ["-v", f"{target}:{rest}"]
    if service.health_cmd:
        command += [
            "--health-cmd", service.health_cmd,
            "--health-interval", "2s",
            "--health-timeout", "5s",
            "--health-retries", str(_retries(service)),
        ]  # fmt: skip
    return [*command, service.image, *service.command]


def _ready(
    package: Package,
    service: Service,
    runner: Runner,
    sleep: Callable[[float], None],
    attempts: int,
) -> bool:
    field, want = (
        ("{{.State.Health.Status}}", "healthy")
        if service.health_cmd
        else ("{{.State.Status}}", "running")
    )
    for attempt in range(attempts):
        if attempt:
            sleep(INTERVAL)
        result = runner(
            ["docker", "inspect", "-f", field, container(package, service)],
            capture=True,
        )
        if result.stdout.strip() == want:
            return True
    return False


def run(
    package: Package,
    runner: Runner,
    pytest_args: list[str],
    sleep: Callable[[float], None] = time.sleep,
    attempts: int | None = None,
    coverage_root: Path | None = None,
) -> int:
    """Start `package`'s services, run its tests against them and remove them.

    The containers are removed also when the tests fail or a service never gets
    ready.

    Args:
        package: The member, with its services.
        runner: Runs every command.
        pytest_args: Arguments added to the pytest run, before the services' own.
        sleep: Waits between health checks.
        attempts: Health checks per service before giving up; by default
            `ceil(health_wait / 2)` of each service.
        coverage_root: The workspace root; when given, the tests run under coverage and write
            `<root>/.coverage.<name>.integration`.

    Returns:
        The exit status of pytest, or the status of a failed `docker run`, or 1 when a service does not become
        ready.
    """
    lists = dict.fromkeys(s.pytest_args for s in package.services)
    extra = [arg for args in lists for arg in args]
    expose = {k: v for s in package.services for k, v in s.expose.items()}
    try:
        for service in package.services:
            started = runner(start_command(package, service))
            if started.returncode:
                return started.returncode
        for service in package.services:
            if not _ready(
                package, service, runner, sleep, attempts or _retries(service)
            ):
                return failure.fail(f"{service.name} did not become ready")
        prefix = ["uv", "run", "--directory", package.dir, "--package", package.name]
        env = expose
        measure: list[str] = []
        if coverage_root is not None:
            measure = [
                "--cov=src", "--cov-branch", "--cov-fail-under=0",
                f"--cov-config={coverage_root / 'pyproject.toml'}", "--cov-report=",
            ]  # fmt: skip
            data = coverage_root / f".coverage.{package.name}.integration"
            env = {**expose, "COVERAGE_FILE": str(data)}
        command = [*prefix, "pytest", "-q", *measure, *pytest_args, *extra]
        return runner(command, env=env).returncode
    finally:
        for service in package.services:
            runner(["docker", "rm", "-f", container(package, service)])
