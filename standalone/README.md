# Lampa Cinema — standalone migration (development snapshot)

Based directly on the supplied Gemini Android Studio project. Compose screens and player controls retained; no dynamically loaded Lampa plugins or demonstration streams.

## Skaz device pairing

The public official script https://skaz.tv/onlines.js was inspected as text (without execution) via read-only GitHub Actions job 47759742415 on 2026-12-07. The activation flow uses HTTPS `/lampa/start.php` with `unic`, `name`, `r`, then `/lampa/poll.php` with `token`, `r` every 3 seconds. Only server approval (`state=approved` with valid account data) is persisted. QR images are generated locally. Activation credentials are encrypted with Android Keystore. Redirects disabled, activation URL allowlist enforced, response size and retries bounded. The settings and services screens use the same account card. The external cabinet can revoke the device; local disconnect does not revoke the server account.

The protocol was implemented independently from the inspected behavior; the original script was not embedded. No live account has been paired. The rest of Capsule Online still requires authenticated stream resolution, source comparisons, downloads, etc. CUB sync, full Capsule Trailer aggregation and other Capsule modules remain incomplete. No claim of production readiness.

Build: `./gradlew :app:assembleDebug`. The supplied Gemini package ID remains distinct from the existing application. Do not replace the production app or signing key. Run `bash tests/check-native.sh` and `bash tests/check-pairing.sh` for local pure Kotlin checks. Android compile was attempted but Gradle distribution DNS resolution failed in the isolated environment. No APK produced.

ZXing 3.5.3 is Apache-2.0 licensed (license in packaged assets). Existing project dependencies still need a full audit before production distribution.
