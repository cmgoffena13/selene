import contextlib
import io
import json
import platform
import shutil
import ssl
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import certifi

from src.utils import binary_path, get_version, is_compiled

REPO = "cmgoffena13/selene"
LATEST_RELEASE_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASE_TAG_URL = f"https://api.github.com/repos/{REPO}/releases/tags/{{tag}}"

_SYSTEMS = {"Linux": "linux", "Darwin": "macos", "Windows": "windows"}
_ARCHES = {"x86_64": "x86_64", "amd64": "x86_64", "arm64": "arm64", "aarch64": "arm64"}


def _get(url: str) -> bytes:
    if not url.startswith("https://"):
        raise ValueError(f"Refusing non-HTTPS download: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "selene"})
    context = ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(request, timeout=60, context=context) as response:
        return response.read()


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.removeprefix("v").split("."))


def asset_name() -> str:
    system = _SYSTEMS.get(platform.system())
    arch = _ARCHES.get(platform.machine().lower())
    if system is None or arch is None:
        raise RuntimeError(f"No selene build for {platform.system()} {platform.machine()}")
    return f"selene-{system}-{arch}.zip"


def _remove_tree(path: Path) -> None:
    with contextlib.suppress(OSError):
        if path.is_dir():
            shutil.rmtree(path)
        elif path.exists():
            path.unlink()


def upgrade(version: str | None = None) -> int:
    result = 1
    if not is_compiled():
        print("selene is running from source; update with git instead.", file=sys.stderr)
    else:
        exe = binary_path()
        install_root = exe.parent
        old = install_root.with_name(f"{install_root.name}.old")
        new = install_root.with_name(f"{install_root.name}.new")
        _remove_tree(old)
        _remove_tree(new)

        current = get_version()
        release = None
        tag = ""
        try:
            if version is None:
                release = json.loads(_get(LATEST_RELEASE_URL))
            else:
                tag = f"v{version.removeprefix('v')}"
                release = json.loads(_get(RELEASE_TAG_URL.format(tag=tag)))
        except urllib.error.HTTPError:
            label = tag if tag else "latest"
            print(f"No GitHub release found for {label}", file=sys.stderr)
        if release is not None:
            tag = release["tag_name"]
            target_key = _version_key(tag)
            current_key = _version_key(current)
            skip = target_key == current_key or (version is None and target_key <= current_key)
            if skip:
                print(f"selene is up to date ({current})")
                result = 0
            else:
                name = asset_name()
                asset = next((item for item in release["assets"] if item["name"] == name), None)
                if asset is None:
                    print(f"No release asset named {name} in {tag}", file=sys.stderr)
                else:
                    print(f"Updating selene {current} -> {tag.removeprefix('v')}...")
                    member = "selene.exe" if platform.system() == "Windows" else "selene"
                    payload = _get(asset["browser_download_url"])
                    new.mkdir(parents=True)
                    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
                        archive.extractall(new)
                    launcher = new / member
                    if not launcher.is_file():
                        _remove_tree(new)
                        print(f"Release zip did not contain {member}", file=sys.stderr)
                    else:
                        launcher.chmod(0o755)
                        install_root.replace(old)
                        try:
                            new.replace(install_root)
                        except OSError:
                            old.replace(install_root)
                            _remove_tree(new)
                            raise
                        _remove_tree(old)
                        print(f"Updated selene to {tag.removeprefix('v')}")
                        result = 0
    return result
