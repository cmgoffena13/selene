import subprocess
from pathlib import Path

from tests.fixtures.install import (
    INSTALL_PS1,
    INSTALL_SH,
    README_PATH,
    REPO,
    SHELL_ASSET,
    SHELL_BIN_DIR,
    SHELL_HOME,
    SHELL_INSTALL_COMMAND,
    SHELL_SYMLINK,
    SOURCE_INSTALL,
    UNIX_BIN_PATH,
    UNIX_HOME_PATH,
    WINDOWS_ASSET,
    WINDOWS_BIN_PATH,
    WINDOWS_INSTALL_COMMAND,
)


def test_install_scripts_match_release_assets() -> None:
    shell = Path(INSTALL_SH).read_text(encoding="utf-8")
    powershell = Path(INSTALL_PS1).read_text(encoding="utf-8")
    assert REPO in shell
    assert SHELL_ASSET in shell
    assert SHELL_BIN_DIR in shell
    assert SHELL_HOME in shell
    assert SHELL_SYMLINK in shell
    assert REPO in powershell
    assert WINDOWS_ASSET in powershell
    assert SHELL_BIN_DIR in powershell
    assert ".new" in powershell
    assert ".old" in powershell


def test_readme_install_section_uses_release_scripts() -> None:
    readme = Path(README_PATH).read_text(encoding="utf-8")
    assert SHELL_INSTALL_COMMAND in readme
    assert WINDOWS_INSTALL_COMMAND in readme
    assert UNIX_HOME_PATH in readme
    assert UNIX_BIN_PATH in readme
    assert WINDOWS_BIN_PATH in readme
    assert SOURCE_INSTALL in readme


def test_install_sh_syntax_is_valid() -> None:
    result = subprocess.run(
        ["/bin/sh", "-n", INSTALL_SH],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert result.stderr == ""
