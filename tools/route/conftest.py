"""Shared test setup: no test may reach the real Claude API or write the real design/routing_requirements.yaml."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))


@pytest.fixture(autouse=True)
def _isolate_claude(tmp_path_factory, monkeypatch):
    import ask
    monkeypatch.setattr(ask, "REQUIREMENTS", tmp_path_factory.mktemp("req") / "routing_requirements.yaml")
    monkeypatch.setattr(ask, "_client", lambda: (_ for _ in ()).throw(RuntimeError("no Claude API in tests")))
    ask._jobs.update(thread=None, result=None, kind=None)
