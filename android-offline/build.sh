#!/usr/bin/env bash
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
sdk="${ANDROID_SDK_ROOT:-${ANDROID_HOME:-}}"
: "${sdk:?Set ANDROID_SDK_ROOT to the Android SDK directory}"
tools="$sdk/build-tools/${LAMPA_ANDROID_BUILD_TOOLS:-36.0.0}"
android_jar="$sdk/platforms/${LAMPA_ANDROID_PLATFORM:-android-36}/android.jar"
web="$root/build/offline"
out="$root/build/android-offline"
version="$(sed -n 's/.*android:versionName="\([0-9.]*\)".*/\1/p' "$root/android-offline/AndroidManifest.xml")"
: "${version:?Android versionName is missing}"
apk="$out/Lampa-Offline-$version-DEV.apk"

test -s "$web/index.html"
test -s "$web/app.min.js"
test -s "$android_jar"
mkdir -p "$out/classes" "$out/dex" "$out/assets"
ln -sfn "$web" "$out/assets/lampa"

package_args=()
if [[ -n "${LAMPA_ANDROID_APPLICATION_ID:-}" ]]; then
    package_args=(--rename-manifest-package "$LAMPA_ANDROID_APPLICATION_ID")
fi
"$tools/aapt2" compile --dir "$root/android-offline/res" -o "$out/resources.zip"
"$tools/aapt2" link -I "$android_jar" --manifest "$root/android-offline/AndroidManifest.xml" \
    "${package_args[@]}" -A "$out/assets" -o "$out/base.apk" "$out/resources.zip"

javac --release 8 -classpath "$android_jar" -d "$out/classes" \
    "$root/android-offline/src/com/vanimusic/lampa/offline/MainActivity.java"
jar cf "$out/classes.jar" -C "$out/classes" .
"$tools/d8" --min-api 24 --lib "$android_jar" --output "$out/dex" "$out/classes.jar"
(cd "$out/dex" && zip -q -j "$out/base.apk" classes.dex)
"$tools/zipalign" -f 4 "$out/base.apk" "$out/aligned.apk"

# Never generate a replacement signing identity implicitly.
keystore="${LAMPA_ANDROID_KEYSTORE:-$HOME/.local/share/lampa-signing/Lampa-Permanent-DEV-signing.p12}"
: "${LAMPA_ANDROID_SIGNING_PASSWORD:?Provide the permanent keystore password via environment}"
export LAMPA_ANDROID_SIGNING_PASSWORD
if [[ ! -s "$keystore" ]]; then
    echo "Permanent Lampa signing key missing; refusing to generate another." >&2
    exit 1
fi
expected="6682816221abc795f4d07decf01afa6036ef5574d7229a667e33e7ae1be54bec"
actual="$(keytool -exportcert -keystore "$keystore" -alias androiddebugkey \
    -storepass:env LAMPA_ANDROID_SIGNING_PASSWORD | sha256sum | cut -d ' ' -f1)"
if [[ "$actual" != "$expected" ]]; then
    echo "Incorrect Lampa signing certificate; refusing to build." >&2
    exit 1
fi
# Publish only after checking the resulting APK certificate.
tmp="$(mktemp "$out/.signed.XXXXXX.apk")"
trap 'rm -f "$tmp"' EXIT
"$tools/apksigner" sign --ks "$keystore" --ks-key-alias androiddebugkey \
    --ks-pass env:LAMPA_ANDROID_SIGNING_PASSWORD --key-pass env:LAMPA_ANDROID_SIGNING_PASSWORD \
    --out "$tmp" "$out/aligned.apk"
report="$("$tools/apksigner" verify --print-certs "$tmp")"
actual="$(printf '%s\n' "$report" | sed -n 's/^Signer #1 certificate SHA-256 digest: //p')"
if [[ "$actual" != "$expected" ]]; then
    echo "APK signature mismatch; refusing to publish." >&2
    exit 1
fi
mv -f "$tmp" "$apk"
