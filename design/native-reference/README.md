# Compose migration reference (not compiled Android app)

`CinemaContract.kt` is dependency-free Kotlin (compiled with local kotlinc). `CinemaScreens.kt` illustrates Material3/Compose layout, screens and callbacks. Compose/Android SDK artifacts were not installed/verified, so the Compose code is uncompiled. Do not present it as production-ready. It requires an existing Compose project with a compatible Kotlin and Material3 version. No new dependency added to the delivered Web project.

## Adapter requirements from the supplied Lampa source

- Home, categories, library: use existing `src/core/api/api.js`, `src/components/main.js`, Activity stack. Reuse the existing offline cache and content filtering; do not fetch an extra featured poster or bypass adult filtering. Compose receives already filtered content and bounded opaque IDs.
- Details: `src/templates/full/start_new.js` and `index/android-offline/hero.js` show that plugins insert dynamic `.full-start__button` elements. Preserve the WebView rendering and original callback for plugin-controlled buttons until their adapter contract is known. Do not infer actions from a displayed label. Do not silently drop buttons that don't match a known native enum.
- Settings: `Lampa.Settings`, `Lampa.SettingsApi`, and template registration in `src/interaction/template.js`. Native screen can render typed known entries, but any unfamiliar plugin settings page must use a hosted WebView screen and original focus/navigation handler. Avoid duplicating storage.
- Player: `src/interaction/player.js` and `src/interaction/player/` are state owners. Video surface and original playback callbacks remain owned by host; Compose does not create a second player. Keep all available action IDs including quality, audio tracks, subtitles, PiP, queue, info and plugin additions. Seek request validated/clamped by host; no local simulated playback is substituted.
- Downloads: the supplied project has a media loading subsystem and external plugins. Do not infer a working download API from demo controls; route only known actions to the actual owner. Native UI is state projection, not a new downloader.
- Back: `Lampa.Controller.back()` / `Lampa.Activity` and the existing stack must remain authoritative. Don't keep a second independently mutable stack. Test focus restore after modal and plugin page.

## Bridge and security

Keep only local, authenticated app origin in the privileged WebView. Use a fixed, typed, versioned request/response/event contract and session-bound action IDs. Map event IDs to registered existing callbacks, verify current screen/session and expected parameter types/ranges, reject unknown IDs and stale messages. Never `eval` user-supplied strings or pass arbitrary URLs/JavaScript from a plugin to the native layer. Do not expose secrets or arbitrary file/network/intent APIs. Preserve WebView restrictions in existing MainActivity.java. This archive deliberately does not implement a new privileged bridge, because doing so without verifying real plugin actions would introduce both safety and compatibility risks.

## Remaining implementation gates

1. Wire the host state/events to the original Web engine and build a real Compose Android project with pinned, licensed dependencies.
2. Preserve HTML plugin surfaces, plugin-generated actions, back stack and D-pad transitions; test on actual Android TV and Android phone.
3. Replace reference glyphs and art placeholder with a native vector icon set and real cached image provider; verify accessibility, focus contrast and adaptive columns.
4. Test real playback, downloads, offline, custom routes and all language/theme variants. Only then consider replacing legacy production screens.

The Web implementation and standalone HTML lab are separate; this directory is reference code for the native architecture, not loaded at runtime.
