#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYSIDE_SETUP_DIR="${PYSIDE_SETUP_DIR:-$HOME/.cache/pyside-setup}"
PYSIDE_SETUP_DIR="$(cd "$PYSIDE_SETUP_DIR" && pwd)"
export PYTHONPATH="$PYSIDE_SETUP_DIR/sources/pyside-tools${PYTHONPATH:+:$PYTHONPATH}"

if [[ -n "${JAVA_HOME:-}" ]]; then
  export PATH="$JAVA_HOME/bin:$PATH"
fi

: "${PYSIDE_ANDROID_WHEEL:?Set PYSIDE_ANDROID_WHEEL to the PySide6 Android wheel}"
: "${SHIBOKEN_ANDROID_WHEEL:?Set SHIBOKEN_ANDROID_WHEEL to the Shiboken6 Android wheel}"

# python-for-android rejects storage paths containing spaces. Build in a
# clean WSL directory and copy the finished artifacts back to the project.
BUILD_DIR="${ANDROID_BUILD_DIR:-$HOME/.cache/books-quest-android-build}"
if [[ -z "$BUILD_DIR" || "$BUILD_DIR" == "/" || "$BUILD_DIR" == "." || "$BUILD_DIR" == *" "* ]]; then
  echo "ANDROID_BUILD_DIR must be a non-root path without spaces" >&2
  exit 1
fi
if [[ "${ANDROID_CLEAN_BUILD:-0}" == "1" ]]; then
  rm -rf "$BUILD_DIR"
fi
mkdir -p "$BUILD_DIR/android/wheels"
# Force Qt to regenerate its specs while retaining the native build cache.
rm -f "$BUILD_DIR/buildozer.spec" "$BUILD_DIR/pysidedeploy.spec"
find "$BUILD_DIR" -type f \( -name '*.apk' -o -name '*.aab' \) -delete

(
  cd "$ROOT_DIR"
  tar \
    --exclude='.git' \
    --exclude='venv' \
    --exclude='build' \
    --exclude='dist' \
    --exclude='.buildozer' \
    --exclude='deployment' \
    --exclude='android/wheels' \
    --exclude='updater' \
    --exclude='updater_old' \
    --exclude='main.exe' \
    --exclude='app/data/user_data' \
    --exclude='app/data/app_data/installation_infos.json' \
    --exclude='app/logs' \
    --exclude='app/tmp' \
    --exclude='__pycache__' \
    --exclude='*.pyc' \
    --exclude='*.apk' \
    --exclude='*.aab' \
    --exclude='*.spec' \
    -cf - .
) | (
  cd "$BUILD_DIR"
  tar -xf -
)

cp "$PYSIDE_ANDROID_WHEEL" "$BUILD_DIR/android/wheels/"
cp "$SHIBOKEN_ANDROID_WHEEL" "$BUILD_DIR/android/wheels/"
export PYSIDE_ANDROID_WHEEL="$BUILD_DIR/android/wheels/$(basename "$PYSIDE_ANDROID_WHEEL")"
export SHIBOKEN_ANDROID_WHEEL="$BUILD_DIR/android/wheels/$(basename "$SHIBOKEN_ANDROID_WHEEL")"

args=(
  --name BooksQuest
  --wheel-pyside "$PYSIDE_ANDROID_WHEEL"
  --wheel-shiboken "$SHIBOKEN_ANDROID_WHEEL"
  --extra-ignore-dirs ".buildozer,deployment,android/wheels,updater,updater_old"
)

if [[ "${ANDROID_ALLOW_INSTALL:-0}" != "1" ]]; then
  args+=(--no-install)
fi
# PySide6 6.12.1's Android wheels are compiled with NDK r30. Using the
# deployer's default r28c runtime libc++ causes an UnsatisfiedLinkError for
# std::__ndk1::__hash_memory at startup.
if [[ -z "${ANDROID_NDK_PATH:-}" ]]; then
  export ANDROID_NDK_PATH="$HOME/.pyside6_android_deploy/android-ndk/android-ndk-r30"
fi
if [[ ! -d "$ANDROID_NDK_PATH" ]]; then
  echo "Android NDK r30 not found at $ANDROID_NDK_PATH; see android/README.md" >&2
  exit 1
fi
args+=(--ndk-path "$ANDROID_NDK_PATH")
if [[ -n "${ANDROID_SDK_PATH:-}" ]]; then
  args+=(--sdk-path "$ANDROID_SDK_PATH")
fi
if [[ "${ANDROID_KEEP_DEPLOYMENT_FILES:-0}" == "1" ]]; then
  args+=(--keep-deployment-files)
fi

cd "$BUILD_DIR"
python3 android/deploy.py "${args[@]}"

artifact="$(
  find "$BUILD_DIR" -type f \( -name '*.apk' -o -name '*.aab' \) -printf '%T@ %p\n' \
    | sort -nr | head -n 1 | cut -d' ' -f2-
)"
if [[ -z "$artifact" ]]; then
  echo "Android deployment finished without producing an APK/AAB; see the build log" >&2
  exit 1
fi

mkdir -p "$ROOT_DIR/dist/android"
cp "$artifact" "$ROOT_DIR/dist/android/"
printf 'Android artifact copied to %s\n' "$ROOT_DIR/dist/android/$(basename "$artifact")"
