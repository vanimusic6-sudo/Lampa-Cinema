#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
src=native-android/app/src/main/java/com/vanimusic/lampa/offline
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
# Use the real model declarations; exclude Android/Compose-only declarations.
{
    echo 'package com.vanimusic.lampa.offline'
    sed -n '/^internal data class UiPrefs(/p' "$src/CinemaModels.kt"
    sed -n '/^internal data class Action(/,/^internal val token /p' "$src/CinemaModels.kt" | sed '$d'
} > "$tmp/Models.kt"
kotlinc "$tmp/Models.kt" "$src/CinemaPresentation.kt" design/tests/CinemaPresentationTest.kt -include-runtime -d "$tmp/test.jar"
java -jar "$tmp/test.jar"
