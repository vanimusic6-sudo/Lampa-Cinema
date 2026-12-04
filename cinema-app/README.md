# Cinema — independent native application

0.6.0 starts a new Android application module. No WebView, HTML, Lampa DOM bridge or JS bundle is compiled into this APK. The old source remains in history and branch legacy-lampa-0.5.1. Its license is preserved; no previous implementation is copied into the new UI.

## UI principles / reference review
- Apple TV (Apple Android guide): artwork-led composition, simple primary action and clear visual hierarchy.
- Netflix (Google Play): browsing rails and emphasis on artwork, not decorative UI.
- IVI, Okko and Kinopoisk screenshot references: content-first sections, direct watch/download actions, distinct mobile and ten-foot layout.
- Android design guidance: adaptive layout, D-pad focus and press states, native lazy grids/lists, touch targets.
- JetStreamCompose and Android Compose samples (Apache-2.0): study architecture and focus principles; new source is independently written, not copied.
- Graphite/red ink signature and custom drawn vector marks; no commercial service logos, screenshots or fonts bundled.

References:
- https://support.apple.com/guide/tvplus/android-apd581030aae/web
- https://play.google.com/store/apps/details?id=com.netflix.mediaclient
- https://play.google.com/store/apps/details?id=com.apple.atve.androidtv.appletv
- https://habr.com/ru/articles/891320/
- https://dribbble.com/shots/16257206-Okko-Mobile-App-UI
- https://www.kinopoisk.ru/media/news/4004716/
- https://developer.android.com/design/ui/mobile
- https://developer.android.com/design/ui/tv/guides/styles/focus-system
- https://developer.android.com/codelabs/adaptive-material-guidance
- https://github.com/android/tv-samples/tree/main/JetStreamCompose

## Provider boundary
Capsule Online 0.30.79 in vanimusic6-sudo/Lamp.js is still tied to Lampa globals. Its header also says upstream licensing is not established. Do not bundle or copy it until resolved. The independent app accepts a version-1 data document via Android's document picker. This is a real import and playback contract, not a working live connection to Capsule Online. Provider-side resolver/export integration is still required. No arbitrary JS execution.

Schema:
```json
{"version":1,"provider":"Capsule Online","items":[{"id":"provider-id","title":"Title","year":"2026","genre":"Drama","synopsis":"Description","poster":"https://example.org/poster.jpg","backdrop":"https://example.org/backdrop.jpg","series":false,"streams":[{"id":"ru1080","voice":"Дубляж","quality":1080,"url":"https://example.org/movie.mp4","mime":"video/mp4","downloadable":true}],"episodes":[]}]}
```
Series use episodes with id, season, number, title, released and streams in the same shape. All URLs are supplied by the provider; no credentials in this schema. Only content the user is entitled to play/download. HLS playback is supported via Media3; the current background downloader accepts only downloadable MP4 (no fake HLS downloads). Batch quality intersection is tested but batch download UI is not implemented. Metadata import is cached locally; no automatic online catalogue yet. Legacy favorites, downloads and plugin settings are not migrated. Existing package ID and certificate are preserved; development branch only.

## Tests
Unit tests validate schema, URL shape and actual quality availability. CI also runs lint and a real Android emulator screenshot job (debug-only fixtures) with visible-element assertions and crash log checks. Screenshot fixture artwork is original geometric placeholder art; not real film posters. Review actual images before claiming visual acceptance. Automated bounds checks are not a replacement for manual D-pad and accessibility testing.

## Security and licenses
No WebView or arbitrary HTML/plugin execution in this module. HTTPS only; no external auth headers, no cleartext transport. Poster loader checks address ranges, sizes and content type; DNS rebinding remains a risk and should be addressed with a pinned DNS-aware HTTP client before accepting untrusted provider feeds. Media URLs are explicitly user-triggered; host restrictions are syntactic and not a full SSRF sandbox. Catalog file size capped and app-private, no backup. No signing key stored in Git. AndroidX/Media3 dependencies are Apache-2.0; transitive dependency notices and license review must precede distribution. This is a private development build, not a fully audited release.
