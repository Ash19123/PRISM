"""Machine-readable Proof Certificate schema.

A certificate is `certified` only if every required check is `passed`. Checks that were
never executed stay `not_run` - they are never defaulted to passed.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

CheckStatus = Literal["passed", "failed", "not_run"]
Overall = Literal["certified", "rejected", "incomplete"]
REQUIRED_CHECKS = ("provenance", "novelty", "baseline", "oracle", "regression", "mutation", "diversity")


class Provenance(BaseModel):
    status: CheckStatus = "not_run"
    files: list[dict[str, Any]] = Field(default_factory=list)
    symbols: list[dict[str, Any]] = Field(default_factory=list)
    git: dict[str, Any] = Field(default_factory=dict)
    patch: dict[str, Any] = Field(default_factory=dict)


class Novelty(BaseModel):
    status: CheckStatus = "not_run"
    evidence: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class HarborCheck(BaseModel):
    status: CheckStatus = "not_run"
    reward: float | None = None
    expected_reward: float
    command: str | None = None
    detail: dict[str, Any] = Field(default_factory=dict)


class Regression(BaseModel):
    status: CheckStatus = "not_run"
    baseline_passing: int | None = None
    oracle_passing: int | None = None
    regressions: list[str] = Field(default_factory=list)


class Mutation(BaseModel):
    status: CheckStatus = "not_run"
    killed: int = 0
    total: int = 0
    score: float | None = None
    threshold: float | None = None
    surviving: list[dict[str, Any]] = Field(default_factory=list)
    mutants: list[dict[str, Any]] = Field(default_factory=list)


class Diversity(BaseModel):
    status: CheckStatus = "not_run"
    evidence: list[str] = Field(default_factory=list)
    comparisons: list[dict[str, Any]] = Field(default_factory=list)


class ProofCertificate(BaseModel):
    schema_version: str = "prism.proof-certificate/v1"
    task_id: str
    task_name: str
    repository: str
    repository_url: str
    base_commit: str
    base_ref: str | None = None
    license: str | None = None
    generated_at: str
    harbor_version: str | None = None
    provenance: Provenance = Provenance()
    novelty: Novelty = Novelty()
    baseline: HarborCheck
    oracle: HarborCheck
    regression: Regression = Regression()
    mutation: Mutation = Mutation()
    diversity: Diversity = Diversity()
    feature_tests: dict[str, Any] = Field(default_factory=dict)
    artifacts: dict[str, Any] = Field(default_factory=dict)
    integrity: dict[str, Any] = Field(default_factory=dict)
    overall_status: Overall = "incomplete"
    failure_reasons: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _derive_overall(self) -> "ProofCertificate":
        statuses = {n: getattr(self, n).status for n in REQUIRED_CHECKS}
        if all(s == "passed" for s in statuses.values()):
            self.overall_status = "certified"
        elif any(s == "failed" for s in statuses.values()):
            self.overall_status = "rejected"
            self.failure_reasons = self.failure_reasons or [f"{n}: failed" for n, s in statuses.items() if s == "failed"]
        else:
            self.overall_status = "incomplete"
            self.failure_reasons = self.failure_reasons or [f"{n}: not run" for n, s in statuses.items() if s == "not_run"]
        return self


def canonical(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def seal(cert: dict) -> dict:
    """Attach a content digest over the certificate body (tamper evidence)."""
    body = {k: v for k, v in cert.items() if k != "integrity_digest"}
    body.setdefault("integrity", {})
    cert = dict(body)
    cert["integrity_digest"] = {"algorithm": "sha256-canonical-json", "value": sha256_hex(canonical(body))}
    return cert


def verify_seal(cert: dict) -> bool:
    d = cert.get("integrity_digest")
    if not d:
        return False
    body = {k: v for k, v in cert.items() if k != "integrity_digest"}
    return sha256_hex(canonical(body)) == d.get("value")
