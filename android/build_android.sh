#!/usr/bin/env bash
# Build Survivors for Android inside WSL (Ubuntu 22.04/24.04).
#
#   ./android/build_android.sh debug     -> bin/*.apk  (sideload on a phone to test)
#   ./android/build_android.sh release   -> bin/*.aab  (signed, upload to Google Play)
#
# First run downloads the Android SDK/NDK (~3-4 GB) and takes 30-60 minutes; later builds take minutes.
set -euo pipefail

MODE="${1:-debug}"
SRC="$(cd "$(dirname "$0")/.." && pwd)"
WORK="$HOME/survivors-build"          # build on the Linux filesystem: /mnt/d is slow and breaks permissions

if ! command -v buildozer >/dev/null; then
  sudo apt-get update
  sudo apt-get install -y git zip unzip rsync openjdk-17-jdk python3-pip python3-venv autoconf libtool pkg-config \
      zlib1g-dev libncurses-dev cmake libffi-dev libssl-dev build-essential ccache
  python3 -m venv "$HOME/.buildozer-venv"
  "$HOME/.buildozer-venv/bin/pip" install --upgrade pip
  "$HOME/.buildozer-venv/bin/pip" install buildozer cython==0.29.37 setuptools
fi
export PATH="$HOME/.buildozer-venv/bin:$HOME/.local/bin:$PATH"

mkdir -p "$WORK"
rsync -a --delete --exclude .venv --exclude .buildozer --exclude bin --exclude save --exclude iterations \
      --exclude __pycache__ "$SRC/" "$WORK/"
cd "$WORK"

if [ "$MODE" = "release" ]; then
  KEYSTORE="$HOME/survivors-upload.keystore"
  if [ ! -f "$KEYSTORE" ]; then
    echo ">> Creating your upload key. BACK UP $KEYSTORE AND ITS PASSWORD - losing it locks you out of updates."
    keytool -genkeypair -v -keystore "$KEYSTORE" -alias survivors -keyalg RSA -keysize 2048 -validity 10000
  fi
  read -r -s -p "Keystore password: " PW; echo
  export P4A_RELEASE_KEYSTORE="$KEYSTORE" P4A_RELEASE_KEYALIAS=survivors
  export P4A_RELEASE_KEYSTORE_PASSWD="$PW" P4A_RELEASE_KEYALIAS_PASSWD="$PW"
  buildozer android release
else
  buildozer android debug
fi

mkdir -p "$SRC/bin"
cp -v bin/* "$SRC/bin/"
echo ">> Done. Output copied to $SRC/bin"
