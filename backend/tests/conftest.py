import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import get_repository  # noqa: E402
from app.services import feature_generator  # noqa: E402

REPO = get_repository("pallets/click")
CLONE = ROOT.parent / "data" / "repos" / "click"
CAND_DIR = ROOT / "data" / "candidates"


@pytest.fixture(scope="session")
def candidates():
    return feature_generator.load_library(CAND_DIR)


@pytest.fixture(scope="session")
def by_slug(candidates):
    return {c["slug"]: c for c in candidates}


@pytest.fixture(scope="session")
def clone():
    if not (CLONE / ".git").exists():
        pytest.skip("pinned click clone not present (run the pipeline once)")
    return CLONE


@pytest.fixture(scope="session")
def analysis(clone):
    from app.services import repository_analyzer
    return repository_analyzer.analyze_repository(clone, REPO, REPO["pinned_sha"])
