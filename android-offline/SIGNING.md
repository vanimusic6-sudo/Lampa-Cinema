# Permanent DEV signing identity

This project must use the original Cinema 0.2.3 certificate. SHA-256: `6682816221abc795f4d07decf01afa6036ef5574d7229a667e33e7ae1be54bec`.

Store the separately provided encrypted PKCS#12 file outside the repository. Save its password separately, ideally in a password manager. Never commit or publish either.

Set `LAMPA_ANDROID_KEYSTORE` to the private file path, or store it at `$HOME/.local/share/lampa-signing/Lampa-Permanent-DEV-signing.p12`. Set `LAMPA_ANDROID_SIGNING_PASSWORD` via a secret environment variable. Alias: `androiddebugkey`. Run `android-offline/build.sh` as before.

The build refuses missing or mismatched keys and checks the signed output. It does not generate a new signing identity. Versions before 0.2.3 with different certificates cannot be upgraded in place with this key. Keep the backup for all future builds.
