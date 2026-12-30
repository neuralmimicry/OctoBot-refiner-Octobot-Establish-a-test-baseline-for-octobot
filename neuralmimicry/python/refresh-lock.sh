#!/usr/bin/env bash
# Regenerate langchain.lock: resolve langchain-openai together with all of
# OctoBot's requirements, then keep only langchain-openai's own closure.
# Needs python3.13 and network access. Review the diff before committing it.
set -euo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
lock="$root/neuralmimicry/python/langchain.lock"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
python3.13 -m venv "$work/venv"
"$work/venv/bin/pip" install --quiet pip-tools
# below 1.2: later releases need a newer openai than services pins
printf 'langchain-openai<1.2\n' > "$work/langchain.in"
cp "$work/langchain.in" "$work/all.in"
find "$root" -path "$root/packages/binary" -prune -o -path '*/node_modules' -prune -o \
  \( -name requirements.txt -o -name full_requirements.txt -o -name extra_requirements.txt \) \
  -print | sort | sed 's/^/-r /' >> "$work/all.in"
"$work/venv/bin/pip-compile" --quiet --strip-extras --allow-unsafe --no-annotate --no-header \
  --output-file "$work/all.txt" "$work/all.in"
"$work/venv/bin/pip-compile" --quiet --strip-extras --allow-unsafe --no-annotate --no-header \
  --generate-hashes --constraint "$work/all.txt" \
  --output-file "$work/langchain.lock" "$work/langchain.in"
{ sed -n '/^#/p' "$lock"; cat "$work/langchain.lock"; } > "$work/new.lock"
mv "$work/new.lock" "$lock"
