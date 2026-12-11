#!/bin/sh
set -eu

REPO="cmgoffena13/selene"
HOME_DIR="${SELENE_HOME:-$HOME/.local/share/selene}"
BIN_DIR="${SELENE_BIN_DIR:-$HOME/.local/bin}"
BIN_NAME="selene"

os="$(uname -s)"
arch="$(uname -m)"
case "$os" in
  Darwin) os="macos" ;;
  Linux) os="linux" ;;
  MINGW* | MSYS* | CYGWIN*)
    echo "selene: on Windows, open PowerShell and run:" >&2
    echo "  irm https://raw.githubusercontent.com/$REPO/main/install.ps1 | iex" >&2
    exit 1
    ;;
  *)
    echo "selene: unsupported OS '$os'." >&2
    exit 1
    ;;
esac
case "$arch" in
  arm64 | aarch64) arch="arm64" ;;
  x86_64 | amd64) arch="x86_64" ;;
  *)
    echo "selene: unsupported architecture '$arch'." >&2
    exit 1
    ;;
esac
asset="selene-${os}-${arch}.zip"
url="https://github.com/$REPO/releases/latest/download/$asset"

echo "Installing selene ($os-$arch)..."
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
curl -fsSL "$url" -o "$tmp/$asset" || {
  echo "selene: download failed: $url" >&2
  exit 1
}

new_home="${HOME_DIR}.new"
old_home="${HOME_DIR}.old"
rm -rf "$new_home" "$old_home"
mkdir -p "$new_home"
unzip -qo "$tmp/$asset" -d "$new_home"
[ -f "$new_home/$BIN_NAME" ] || {
  echo "selene: zip did not contain $BIN_NAME" >&2
  exit 1
}
chmod 755 "$new_home/$BIN_NAME"

mkdir -p "$(dirname "$HOME_DIR")"
if [ -d "$HOME_DIR" ]; then
  mv "$HOME_DIR" "$old_home"
fi
mv "$new_home" "$HOME_DIR"
rm -rf "$old_home"

mkdir -p "$BIN_DIR"
ln -sfn "$HOME_DIR/$BIN_NAME" "$BIN_DIR/$BIN_NAME"

echo "Installed $HOME_DIR"
echo "Linked $BIN_DIR/$BIN_NAME"

on_path=0
oldifs="$IFS"
IFS=:
for dir in $PATH; do
  [ -n "$dir" ] || continue
  if [ "$dir" = "$BIN_DIR" ]; then
    on_path=1
    break
  fi
done
IFS="$oldifs"

if [ "$on_path" -eq 0 ]; then
  echo ""
  echo "$BIN_DIR is not on your PATH. Add it:"
  echo "  export PATH=\"$BIN_DIR:\$PATH\""
fi

echo ""
echo "Done. Run: selene --help"
