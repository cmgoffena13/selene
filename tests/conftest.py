import os

import pytest

# Needs to happen before local imports
os.environ["ENV_STATE"] = "test"


@pytest.fixture(autouse=True)
def _assume_ollama_reachable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.core.llm.ensure_ollama_reachable", lambda _host: None)
