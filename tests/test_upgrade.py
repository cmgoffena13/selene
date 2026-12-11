import email.message
import io
import json
import ssl
import subprocess
import sys
import urllib.error
import zipfile
from pathlib import Path

import pytest

from src.cli.command import build_parser, run
from src.cli.commands import upgrade as upgrade_mod
from src.utils import binary_path
from tests.fixtures.command import SELENE_WRAPPER
from tests.fixtures.upgrade import (
    CURRENT_VERSION,
    FILE_URL,
    HTTPS_URL,
    LATEST_TAG,
    LINUX_ASSET,
    MACOS_ASSET,
    MISSING_VERSION,
    NEW_BINARY,
    OLD_BINARY,
    OLDER_TAG,
    PINNED_VERSION,
    PINNED_VERSION_V,
    SIBLING_BYTES,
    SIBLING_MEMBER,
    SOURCE_MESSAGE,
    STALE_OLD,
    UNIX_MEMBER,
    UP_TO_DATE_PREFIX,
    UPDATE_COMMAND,
    VERSION_FLAG,
    WINDOWS_ASSET,
)


def _zip(member: str, payload: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(member, payload)
        archive.writestr(SIBLING_MEMBER, SIBLING_BYTES)
    return buffer.getvalue()


def _setup(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    *,
    tag: str,
    assets: list[str],
    current: str = CURRENT_VERSION,
) -> tuple[Path, list[str]]:
    install_root = tmp_path / "selene"
    install_root.mkdir()
    exe = install_root / UNIX_MEMBER
    exe.write_bytes(OLD_BINARY)
    (install_root / SIBLING_MEMBER).write_bytes(STALE_OLD)
    monkeypatch.setattr(sys, "argv", [str(exe), UPDATE_COMMAND])
    monkeypatch.setattr(upgrade_mod, "is_compiled", lambda: True)
    monkeypatch.setattr(upgrade_mod, "get_version", lambda: current)
    monkeypatch.setattr(upgrade_mod.platform, "system", lambda: "Darwin")
    monkeypatch.setattr(upgrade_mod.platform, "machine", lambda: "arm64")
    release = {
        "tag_name": tag,
        "assets": [{"name": name, "browser_download_url": f"https://dl/{name}"} for name in assets],
    }
    urls: list[str] = []

    def fake_get(url: str) -> bytes:
        urls.append(url)
        payload = _zip(UNIX_MEMBER, NEW_BINARY)
        latest = url == upgrade_mod.LATEST_RELEASE_URL
        pinned = url == upgrade_mod.RELEASE_TAG_URL.format(tag=tag)
        if latest or pinned:
            payload = json.dumps(release).encode()
        elif url.startswith(f"https://api.github.com/repos/{upgrade_mod.REPO}/releases/tags/"):
            raise urllib.error.HTTPError(url, 404, "Not Found", email.message.Message(), None)
        return payload

    monkeypatch.setattr(upgrade_mod, "_get", fake_get)
    return exe, urls


def test_upgrade_lives_in_commands_directory() -> None:
    assert upgrade_mod.__name__ == "src.cli.commands.upgrade"
    assert Path(upgrade_mod.__file__).resolve().parent.name == "commands"


def test_update_parser_accepts_optional_version() -> None:
    parser = build_parser()
    args = parser.parse_args([UPDATE_COMMAND, VERSION_FLAG, PINNED_VERSION])
    assert args.command == UPDATE_COMMAND
    assert args.release_version == PINNED_VERSION


def test_upgrade_replaces_binary(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    exe, urls = _setup(monkeypatch, tmp_path, tag=LATEST_TAG, assets=[MACOS_ASSET])
    stale = exe.parent.with_name(f"{exe.parent.name}.old")
    stale.mkdir()
    (stale / UNIX_MEMBER).write_bytes(STALE_OLD)

    assert upgrade_mod.upgrade() == 0
    assert exe.read_bytes() == NEW_BINARY
    assert (exe.parent / SIBLING_MEMBER).read_bytes() == SIBLING_BYTES
    assert exe.stat().st_mode & 0o111
    assert not exe.parent.with_name(f"{exe.parent.name}.old").exists()
    assert not exe.parent.with_name(f"{exe.parent.name}.new").exists()
    assert "Updating selene 0.1.19 -> 0.2.0" in capsys.readouterr().out
    assert urls[0] == upgrade_mod.LATEST_RELEASE_URL
    assert upgrade_mod.REPO == "cmgoffena13/selene"


def test_upgrade_up_to_date_compares_without_v_prefix(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    exe, _ = _setup(monkeypatch, tmp_path, tag="v0.1.19", assets=[])
    assert upgrade_mod.upgrade() == 0
    assert exe.read_bytes() == OLD_BINARY
    assert f"{UP_TO_DATE_PREFIX} (0.1.19)" in capsys.readouterr().out


def test_upgrade_latest_never_downgrades(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    exe, _ = _setup(monkeypatch, tmp_path, tag=OLDER_TAG, assets=[MACOS_ASSET])
    assert upgrade_mod.upgrade() == 0
    assert exe.read_bytes() == OLD_BINARY


def test_upgrade_pinned_downgrades(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    exe, urls = _setup(
        monkeypatch,
        tmp_path,
        tag=OLDER_TAG,
        assets=[MACOS_ASSET],
        current=CURRENT_VERSION,
    )
    assert upgrade_mod.upgrade(version=PINNED_VERSION) == 0
    assert exe.read_bytes() == NEW_BINARY
    assert (exe.parent / SIBLING_MEMBER).read_bytes() == SIBLING_BYTES
    assert "Updating selene 0.1.19 -> 0.1.9" in capsys.readouterr().out
    assert urls[0] == upgrade_mod.RELEASE_TAG_URL.format(tag="v0.1.9")


def test_upgrade_pinned_upgrades(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    exe, urls = _setup(monkeypatch, tmp_path, tag=LATEST_TAG, assets=[MACOS_ASSET])
    assert upgrade_mod.upgrade(version=PINNED_VERSION_V) == 0
    assert exe.read_bytes() == NEW_BINARY
    assert "Updating selene 0.1.19 -> 0.2.0" in capsys.readouterr().out
    assert urls[0] == upgrade_mod.RELEASE_TAG_URL.format(tag="v0.2.0")


def test_upgrade_pinned_equal_is_noop(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    exe, _ = _setup(monkeypatch, tmp_path, tag="v0.1.19", assets=[MACOS_ASSET])
    assert upgrade_mod.upgrade(version=CURRENT_VERSION) == 0
    assert exe.read_bytes() == OLD_BINARY
    assert f"{UP_TO_DATE_PREFIX} (0.1.19)" in capsys.readouterr().out


def test_upgrade_pinned_missing_tag_exits_one(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    exe, _ = _setup(monkeypatch, tmp_path, tag=LATEST_TAG, assets=[MACOS_ASSET])
    assert upgrade_mod.upgrade(version=MISSING_VERSION) == 1
    assert exe.read_bytes() == OLD_BINARY
    assert "v9.9.9" in capsys.readouterr().err


def test_upgrade_missing_asset_exits_one(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    exe, _ = _setup(monkeypatch, tmp_path, tag=LATEST_TAG, assets=[LINUX_ASSET])
    assert upgrade_mod.upgrade() == 1
    assert exe.read_bytes() == OLD_BINARY
    assert MACOS_ASSET in capsys.readouterr().err


def test_upgrade_from_source_uses_real_is_compiled(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert upgrade_mod.upgrade() == 1
    assert SOURCE_MESSAGE in capsys.readouterr().err


@pytest.mark.parametrize(
    ("system", "machine", "expected"),
    [
        ("Linux", "x86_64", LINUX_ASSET),
        ("Darwin", "arm64", MACOS_ASSET),
        ("Windows", "AMD64", WINDOWS_ASSET),
    ],
)
def test_asset_name_matches_release_workflow(
    monkeypatch: pytest.MonkeyPatch, system: str, machine: str, expected: str
) -> None:
    monkeypatch.setattr(upgrade_mod.platform, "system", lambda: system)
    monkeypatch.setattr(upgrade_mod.platform, "machine", lambda: machine)
    assert upgrade_mod.asset_name() == expected


def test_upgrade_restores_old_binary_when_swap_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    exe, _ = _setup(monkeypatch, tmp_path, tag=LATEST_TAG, assets=[MACOS_ASSET])
    install_root = exe.parent
    real_replace = Path.replace

    def flaky_replace(self: Path, target: Path) -> Path:
        if self.name == f"{install_root.name}.new":
            raise PermissionError("locked")
        return real_replace(self, target)

    monkeypatch.setattr(Path, "replace", flaky_replace)
    with pytest.raises(PermissionError):
        upgrade_mod.upgrade()
    assert exe.read_bytes() == OLD_BINARY
    assert (install_root / SIBLING_MEMBER).read_bytes() == STALE_OLD
    assert not install_root.with_name(f"{install_root.name}.new").exists()


def test_get_refuses_non_https() -> None:
    with pytest.raises(ValueError, match="non-HTTPS"):
        upgrade_mod._get(FILE_URL)


def test_get_reads_response(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, object] = {}

    def fake_context(*, cafile: str) -> ssl.SSLContext:
        seen["cafile"] = cafile
        return ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)

    def fake_urlopen(request: object, timeout: int, context: ssl.SSLContext) -> io.BytesIO:
        seen["url"] = getattr(request, "full_url", "")
        seen["context"] = context
        assert timeout == 60
        return io.BytesIO(b"payload")

    monkeypatch.setattr(upgrade_mod.ssl, "create_default_context", fake_context)
    monkeypatch.setattr(upgrade_mod.urllib.request, "urlopen", fake_urlopen)
    assert upgrade_mod._get(HTTPS_URL) == b"payload"
    assert seen["url"] == HTTPS_URL
    assert seen["cafile"] == upgrade_mod.certifi.where()
    assert seen["context"] is not None


def test_run_update_dispatches(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(upgrade_mod, "upgrade", lambda **_kwargs: 0)
    assert run([UPDATE_COMMAND]) is None


def test_run_update_dispatches_version(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, str | None] = {}

    def capture(version: str | None = None) -> int:
        seen["version"] = version
        return 0

    monkeypatch.setattr(upgrade_mod, "upgrade", capture)
    assert run([UPDATE_COMMAND, VERSION_FLAG, "0.11.0"]) is None
    assert seen == {"version": "0.11.0"}


def test_run_update_exits_with_upgrade_code(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(upgrade_mod, "upgrade", lambda **_kwargs: 7)
    with pytest.raises(SystemExit) as exited:
        run([UPDATE_COMMAND])
    assert exited.value.code == 7


def test_asset_name_unknown_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(upgrade_mod.platform, "system", lambda: "FreeBSD")
    monkeypatch.setattr(upgrade_mod.platform, "machine", lambda: "riscv64")
    with pytest.raises(RuntimeError, match="No selene build"):
        upgrade_mod.asset_name()


def test_binary_path_resolves_argv_and_path_lookup(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    binary = tmp_path / "selene"
    binary.write_text("x", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [str(binary), UPDATE_COMMAND])
    assert binary_path() == binary.resolve()

    real = tmp_path / "real" / "selene"
    real.parent.mkdir()
    real.write_text("x", encoding="utf-8")
    link = tmp_path / "bin" / "selene"
    link.parent.mkdir()
    link.symlink_to(real)
    monkeypatch.setattr(sys, "argv", ["selene", UPDATE_COMMAND])
    monkeypatch.setattr("src.utils.shutil.which", lambda _name: str(link))
    assert binary_path() == real.resolve()


def test_selene_binary_update_from_source_exits_one() -> None:
    result = subprocess.run(
        [str(SELENE_WRAPPER), UPDATE_COMMAND],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert SOURCE_MESSAGE in result.stderr
