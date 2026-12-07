#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
kotlinc app/src/main/java/com/example/data/SkazPairingPolicy.kt tests/SkazPairingCheck.kt -include-runtime -d "$tmp/check.jar"
java -jar "$tmp/check.jar"
