# Hybrid Gemini / Lampa core — DEV 0.10.0

## Architecture
- Baseline: refactor/three-pass at 2a5643c477be30c5e3838f387d6bc6441242f3dd. That branch already ports Gemini's hero, genre strip, bottom bar, catalogue, and detail geometry to Compose. Full visual equivalence to the separate Gemini export is not yet established.
- Original local Lampa runtime, CUB/TMDB, accounts, metadata, caching, catalogue pagination, and player remain authoritative. No replacement catalogue resolver or duplicate Kotlin state owner.
- Existing scoped CinemaNative bridge projects screen data and forwards actions. Known screens are Compose; compatibility HTML surfaces still exist for unmapped activities.
- Closed profile: no external plugin store, no installation, no user/cloud plugin execution and no cached external plugin replay through Plugins. Local module assets are loaded once with bounded error handling. Original web build behaviour is unchanged.
- Embedded sources from the user's Lamp.js repository, pinned commit cb6274e575da1e7c61166848d12d138d4a673a5a: Capsule Trailer 3.21.0 (unused JSONP script loader removed), Artwork Rescue 2.1.3, Wiki 1.5.0. Preserve original notices. Source inclusion authorized by the project owner; underlying external service data terms and artwork rights remain separate.
- Capsule Online 0.30.82 is now bundled from the same pinned user repository for the explicitly requested personal-use build in the private Lampa-Cinema repository. Original source attribution and the unresolved upstream-license notice are retained. This is not approval for public distribution. The server-directed arbitrary native request relay and downloadable WebSocket executable have been removed; RCH-only sources fail closed. Original authenticated direct-provider flows, selection and download code are retained. Live Skaz authorization/pairing and downloads are not verified.
- Capsule Motion is not included: the Compose renderer already owns the screen animation lifecycle, and DOM motion patches would introduce a second owner.
- Application ID and permanent signing certificate are retained from the original Cinema hybrid, not the separate Standalone.

## Three review passes
1. Restore the proven hybrid foundation without rewriting Lampa's network/player contracts.
2. Close all plugin management entry points, pin local module inputs, remove unused remote JSONP execution and keep offline asset loading independent of network availability.
3. Add closed-profile regression tests, required APK assets and dedicated branch CI. Review remaining compatibility surfaces and playback limitations separately.

## Verification boundary
CI exercises native policy tests, bridge and lifecycle tests, bundled module policy and source build. Device/TV startup, live catalogues, trailer playback, source availability, and full visual parity require physical testing. No claim of full integration or release readiness.
