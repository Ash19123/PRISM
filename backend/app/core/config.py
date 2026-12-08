"""Central configuration. Everything overridable through environment variables.

The repository allow-list is deliberately a code constant, not user input: the
hackathon track permits exactly one repository per submission and the pinned
baseline commit must never change silently.
"""
from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

# --- Permitted repositories (exactly one is selectable) ---------------------
PERMITTED_REPOSITORIES = {
    "pallets/click": {
        "slug": "pallets/click",
        "url": "https://github.com/pallets/click",
        "clone_url": "https://github.com/pallets/click.git",
        "name": "click",
        "language": "python",
        "license": "BSD-3-Clause",
        # Pinned baseline: release tag 8.5.1. Never change without re-running the factory.
        "pinned_ref": "8.5.1",
        "pinned_sha": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
        "test_command": "python -m pytest -p no:cacheprovider tests",
        "package_dir": "src/click",
    }
}
DEFAULT_REPOSITORY = "pallets/click"


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def find_harbor() -> str:
    exe = shutil.which("harbor")
    if exe:
        return exe
    scripts = Path(sys.executable).parent
    for cand in ("harbor.exe", "harbor"):
        if (scripts / cand).exists():
            return str(scripts / cand)
    return "harbor"


@dataclass
class Settings:
    root: Path = ROOT
    data_dir: Path = field(default_factory=lambda: Path(_env("PRISM_DATA_DIR") or ROOT / "data"))
    artifacts_dir: Path = field(default_factory=lambda: Path(_env("PRISM_ARTIFACTS_DIR") or ROOT / "artifacts"))
    candidates_dir: Path = ROOT / "backend" / "data" / "candidates"
    container_scripts_dir: Path = ROOT / "backend" / "container_scripts"
    harbor_bin: str = field(default_factory=lambda: _env("HARBOR_BIN") or find_harbor())
    docker_bin: str = field(default_factory=lambda: _env("DOCKER_BIN") or "docker")
    # Hosted showcase: serve recorded results only; never start pipeline runs.
    read_only: bool = field(default_factory=lambda: _env("PRISM_READ_ONLY").lower() in ("1", "true", "yes"))
    # Timeouts (seconds)
    docker_build_timeout: int = 1200
    test_timeout: int = 900
    mutant_timeout: int = 90
    harbor_timeout: int = 1500
    # Resource limits for validation containers
    container_memory: str = "3g"
    container_cpus: str = "2"
    # Acceptance thresholds
    min_mutation_score: float = 0.8
    min_mutants: int = 8
    required_tasks: int = 5
    # Where candidates come from: synth (generated at run time), library (stored bundles) or both.
    candidate_source: str = field(default_factory=lambda: _env("PRISM_SOURCE") or "synth")
    # Fixed seed reproduces a batch exactly; unset picks a new one and skips certified variants.
    seed: str = field(default_factory=lambda: _env("PRISM_SEED"))
    # LLM abstraction (optional)
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL"))
    llm_api_key: str = field(default_factory=lambda: _env("LLM_API_KEY"))
    llm_base_url: str = field(default_factory=lambda: _env("LLM_BASE_URL"))

    @property
    def repos_dir(self) -> Path:
        return self.data_dir / "repos"

    @property
    def work_dir(self) -> Path:
        return self.data_dir / "work"

    @property
    def ledger_path(self) -> Path:
        return self.data_dir / "certified_variants.json"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "prism.db"

    @property
    def tasks_dir(self) -> Path:
        return self.artifacts_dir / "tasks"

    @property
    def certificates_dir(self) -> Path:
        return self.artifacts_dir / "certificates"

    @property
    def harbor_jobs_dir(self) -> Path:
        return self.artifacts_dir / "harbor-jobs"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.repos_dir, self.work_dir, self.artifacts_dir,
                  self.tasks_dir, self.certificates_dir, self.harbor_jobs_dir):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()


def get_repository(slug: str | None) -> dict:
    slug = slug or DEFAULT_REPOSITORY
    if slug not in PERMITTED_REPOSITORIES:
        raise ValueError(
            f"Repository {slug!r} is not permitted. Permitted: {sorted(PERMITTED_REPOSITORIES)}"
        )
    return PERMITTED_REPOSITORIES[slug]
