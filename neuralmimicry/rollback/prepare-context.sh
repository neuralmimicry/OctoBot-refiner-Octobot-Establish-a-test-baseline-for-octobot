#!/usr/bin/env bash
# Usage: prepare-context.sh CONTEXT_DIR PYTHON3.13
# Downloads the locked wheels of both architectures (hash-checked) and lays out
# the build context. The image build itself runs no code of either architecture.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
context="${1:?context directory}"
python="${2:?python 3.13 interpreter with pip}"
mkdir -p "$context"
cp "$here/Containerfile" "$context/"
for arch in amd64 arm64; do
  case "$arch" in amd64) machine=x86_64 ;; arm64) machine=aarch64 ;; esac
  platforms=(--platform any)
  for tag in 2_34 2_31 2_28 2_17; do platforms+=(--platform "manylinux_${tag}_${machine}"); done
  platforms+=(--platform "manylinux2014_${machine}")
  "$python" -m pip install --quiet --disable-pip-version-check --no-cache-dir --no-compile \
    --require-hashes --no-deps --only-binary :all: \
    --python-version 3.13 --implementation cp --abi cp313 --abi abi3 --abi none \
    "${platforms[@]}" --target "$context/python-$arch" -r "$here/beta3.lock"
  # console scripts name the build host's interpreter and nothing calls them
  rm -rf "$context/python-$arch/bin"
done
