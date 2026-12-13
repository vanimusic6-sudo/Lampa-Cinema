# Capsule Trailer JS/native comparison

Reviewed canonical JS plugin blob a7be06d59099e85c451f089fa54034e2c170d323 (Lamp.js, trailer.js), original Pcore source archives and current patch chain.

- JS lines 579–635 preserve format and carry playback metadata; lines 1675–1743 choose a candidate; lines 1779–1889 handle playback failure; lines 2694–2755 add a dedicated action independent of search results.
- Mobile native adapter already produces TrailerStream(url, mime, title, provider). The old CapsuleSources.trailer discarded all but URL. Both popup and hero had to infer type from URL. This patch carries explicit MIME through both Android surfaces and preserves existing iOS signatures.
- The Android YouTube-specific factory's non-YouTube path delegates to ordinary HTTP; it does not append its range parameter there. Do not claim that it causes HTTP 400.
- TV uses a separate URL-keyed MIME registry and independent request logic. Its button previously also depended on detailPageTrailerButtonEnabled. Full-build movie/series action now remains available independently; external-only behavior is unchanged.
- JS preserves alternative stream candidates; native automatic selection returns the first candidate. Full parity, provider response validity, and actual HTTP 400 root cause remain open.
- No changes to provider access, request authorization, URL rewriting, TLS verification, or retries of rejected requests. No credentials in diagnostics.
- The existing general mobile playback network has a trust-all TLS implementation. This is a separate security concern; this patch does not route trailers through that path or broaden it.

Verification: exact source anchors and CI compilation; actual same-title playback on both devices remains required.
