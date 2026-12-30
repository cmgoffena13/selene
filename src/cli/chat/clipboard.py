import shutil
import subprocess
import sys

CLIPBOARD_TIMEOUT_SECONDS = 2.0
LINUX_CLIPBOARD_COMMANDS: tuple[tuple[str, ...], ...] = (
    ("wl-copy",),
    ("xclip", "-selection", "clipboard"),
    ("xsel", "--clipboard", "--input"),
)


def _clipboard_input_bytes(text: str) -> bytes:
    encoded = text.encode("utf-8")
    if sys.platform == "win32":
        encoded = text.encode("utf-16")
    return encoded


def _run_clipboard_command(command: tuple[str, ...], text: str) -> bool:
    copied = False
    executable = shutil.which(command[0])
    if executable is not None:
        try:
            subprocess.run(
                [executable, *command[1:]],
                input=_clipboard_input_bytes(text),
                check=True,
                timeout=CLIPBOARD_TIMEOUT_SECONDS,
            )
            copied = True
        except (OSError, subprocess.SubprocessError):
            copied = False
    return copied


def copy_text_to_system_clipboard(text: str) -> bool:
    copied = False
    if sys.platform == "darwin":
        copied = _run_clipboard_command(("pbcopy",), text)
    elif sys.platform == "win32":
        copied = _run_clipboard_command(("clip",), text)
    else:
        for command in LINUX_CLIPBOARD_COMMANDS:
            if not copied:
                copied = _run_clipboard_command(command, text)
    return copied
