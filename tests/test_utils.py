import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from src.utils import (
    ensure_dir,
    get_selene_config_dir,
    get_version,
    is_compiled,
    read_json,
    write_json,
)
from tests.fixtures.utils import CONFIG_DIR_ENV, CONFIG_PARTS, JSON_PAYLOAD, REPO_CONFIG_DIR


def test_get_version_matches_pyproject() -> None:
    root = Path(__file__).resolve().parents[1]
    with (root / "pyproject.toml").open("rb") as f:
        expected = tomllib.load(f)["project"]["version"]
    assert get_version() == expected


def test_get_version_raises_when_pyproject_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "missing-meipass"), raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "missing-exe" / "selene"))
    with pytest.raises(FileNotFoundError):
        get_version()


def test_get_version_raises_when_frozen_meipass_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", None, raising=False)
    with pytest.raises(RuntimeError, match=r"frozen build missing sys\._MEIPASS"):
        get_version()


def test_ensure_dir_creates_and_returns_path(tmp_path: Path) -> None:
    target = tmp_path / "a" / "b"
    assert not target.exists()
    out = ensure_dir(target)
    assert out == target
    assert target.is_dir()


def test_get_selene_config_dir_creates_parts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(CONFIG_DIR_ENV, raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    result = get_selene_config_dir(*CONFIG_PARTS)
    expected = tmp_path / ".config" / "selene" / CONFIG_PARTS[0] / CONFIG_PARTS[1]
    assert result == expected
    assert result.is_dir()


def test_get_selene_config_dir_uses_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    override = tmp_path / "custom"
    monkeypatch.setenv(CONFIG_DIR_ENV, str(override))
    result = get_selene_config_dir(*CONFIG_PARTS)
    expected = override.joinpath(*CONFIG_PARTS)
    assert result == expected
    assert result.is_dir()


def test_env_file_sets_the_config_dir(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(f"{CONFIG_DIR_ENV}={REPO_CONFIG_DIR}\n", encoding="utf-8")
    env = os.environ.copy()
    env.pop(CONFIG_DIR_ENV, None)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
    code = "from src.utils import get_selene_config_dir; print(get_selene_config_dir())"
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0
    assert completed.stdout.strip() == REPO_CONFIG_DIR
    assert (tmp_path / REPO_CONFIG_DIR).is_dir()


def test_write_json_and_read_json_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "payload.json"
    write_json(path, JSON_PAYLOAD)
    assert read_json(path) == JSON_PAYLOAD


def test_is_compiled_is_false_under_pytest() -> None:
    assert is_compiled() is False
