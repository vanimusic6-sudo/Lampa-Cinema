# Capsule Online for CloudStream — beta 0.2

Independent Kotlin implementation in a separate branch. Base: Lampa Cinema 0.9.0 (aa68b3be64f16c5093e3c7aa0d0ed3ae3a88476f). No third-party Lampa / Skaz code copied. Repository remains private. CI produces a private .cs3 artifact only, not a public install repository.

## Setup
Plugin settings accept a TMDB API Read Access Token from https://www.themoviedb.org/settings/api and optional HTTPS URL of a catalog you are authorized to access, with optional Bearer token issued by the catalog operator. Secrets use Android Keystore AES-GCM, are not put into playback headers, and are not logged by this plugin. Clear credentials in settings. Changing the catalog URL clears an old catalog token unless explicitly replaced.

## Catalog contract
A JSON array of objects with id, title, optional tmdbId, year, plot, poster, videos and episodes. Videos contain url, quality (height), voice. Episodes contain season, episode, title, videos. Optional cub object can contain plot/poster exported with permission. No live CUB integration. The default sample is Big Buck Bunny, © 2008 Blender Foundation, CC BY 3.0 (https://peach.blender.org/about/). No live playback test has been done. Search is over the imported catalog, not the full TMDB library. The plugin queries TMDB for localized title, poster, backdrop, plot, genres and year; TMDB is not a video source.

## Limits
Skaz official login link opens in browser only; no Skaz client session or film API has been verified. No upstream provider extraction, DRM bypass, account impersonation or remote JS. CloudStream handles native playback, downloads and casting; actual compatibility must be tested on a device. URLs use exact HTTPS host allowlist, but HLS child requests, DNS rebinding and player redirects are not enforced by this plugin. Only allow domains you trust. Do not share private signed URLs. A remote catalog must be explicitly authorized by its operator. CloudStream SDK uses a moving pre-release stub; pin/audit before publishing, complete TMDB logo attribution (https://developer.themoviedb.org/docs/faq), dependency review and device tests. No public repo.json until build and publication permission are confirmed.

This product uses the TMDB API but is not endorsed or certified by TMDB.
