"""Prefect test server for the reporting pipeline tests in this directory."""

from __future__ import annotations

import pytest

import os
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_pythonpath = os.environ.get("PYTHONPATH", "")
if str(_ROOT) not in _pythonpath.split(":"):
    os.environ["PYTHONPATH"] = str(_ROOT) if not _pythonpath else f"{_ROOT}:{_pythonpath}"

from data.pipelines.fastapi_compat import allow_legacy_body_constraints

allow_legacy_body_constraints()


@pytest.fixture(scope="session")
def prefect_harness():
    from prefect.testing.utilities import prefect_test_harness

    with prefect_test_harness():
        yield
