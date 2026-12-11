INSTALL_SH = "install.sh"
INSTALL_PS1 = "install.ps1"
README_PATH = "README.md"
REPO = "cmgoffena13/selene"
SHELL_ASSET = "selene-${os}-${arch}.zip"
WINDOWS_ASSET = "selene-windows-x86_64.zip"
SHELL_BIN_DIR = "SELENE_BIN_DIR"
SHELL_INSTALL_COMMAND = (
    "curl -fsSL https://raw.githubusercontent.com/cmgoffena13/selene/main/install.sh | sh"
)
WINDOWS_INSTALL_COMMAND = (
    "irm https://raw.githubusercontent.com/cmgoffena13/selene/main/install.ps1 | iex"
)
UNIX_BIN_PATH = "~/.local/bin/selene"
WINDOWS_BIN_PATH = r"%LOCALAPPDATA%\selene\selene.exe"
SOURCE_INSTALL = "make compile"
