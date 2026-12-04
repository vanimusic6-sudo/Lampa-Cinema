# Lampa Cinema

Private development repository for the Lampa Cinema Android fork.

## Status

Source import and integration of the Cinema V2 interface are pending. The V2 design demo is not the production interface. No APK is considered ready until compiled from source and tested.

## Build

Import the Lampa 0.4.0 source tree (including its original GPL-2.0 license and notices), then use the Android SDK build script. The permanent DEV certificate must remain unchanged.

Never commit the PKCS#12 keystore, password, tokens, or signing credentials. Use repository Actions secrets for signing. Distribute corresponding GPL source with distributed binaries.
