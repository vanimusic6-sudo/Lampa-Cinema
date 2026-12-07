#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
src=app/src/main/java/com/example
kotlinc "$src/model/CinemaModels.kt" "$src/data/NativeServices.kt" tests/NativeServicesCheck.kt -include-runtime -d "$tmp/check.jar"
java -jar "$tmp/check.jar"
