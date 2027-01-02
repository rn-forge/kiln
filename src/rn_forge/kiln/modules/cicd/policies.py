"""The policy tables a `[ci.checks]` entry takes."""

from __future__ import annotations

import re

from pydantic import Field, field_validator

from rn_forge.kiln.modules.core.config.schema import ConfigModel

__all__ = ["AuditIgnore", "AuditPolicy", "LicensePolicy"]

_VULN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$")


class AuditIgnore(ConfigModel):
    """A vulnerability the dependency audit accepts, and why."""

    id: str
    """The advisory id (`GHSA-…`, `PYSEC-…`, `CVE-…`) the audit accepts.
    Changing it rewrites the audit command on `kiln apply`."""
    reason: str
    """Why the vulnerability is accepted; never empty. It is recorded beside the
    id, and changing it rewrites the audit task on `kiln apply`."""

    @field_validator("id")
    @classmethod
    def _id_is_an_advisory_id(cls, value: str) -> str:
        if not _VULN_ID.match(value):
            raise ValueError(
                f"ci.checks.pip-audit ignore id {value!r} is not an advisory id"
            )
        return value

    @field_validator("reason")
    @classmethod
    def _reason_is_given(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("ci.checks.pip-audit ignore reason must not be empty")
        return value.strip()


class AuditPolicy(ConfigModel):
    """The policy of the `pip-audit` check."""

    ignore: list[AuditIgnore] = Field(default_factory=list[AuditIgnore])
    """Accepted vulnerabilities, passed to `pip-audit --ignore-vuln` in order.
    Changing the list rewrites the audit task on `kiln apply`."""

    @field_validator("ignore")
    @classmethod
    def _ids_are_unique(cls, value: list[AuditIgnore]) -> list[AuditIgnore]:
        ids = [entry.id for entry in value]
        if len(set(ids)) != len(ids):
            raise ValueError("ci.checks.pip-audit ignore ids must be unique")
        return value


class LicensePolicy(ConfigModel):
    """The policy of the `licenses` check."""

    deny: list[str] = Field(
        default_factory=lambda: ["GPL", "GPL-*", "AGPL", "AGPL-*", "UNKNOWN"]
    )
    """License identifiers (globs allowed) the check fails on."""
    ignore: list[str] = Field(default_factory=list[str])
    """Packages the check skips."""
