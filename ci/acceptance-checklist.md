# Pcore — consolidated acceptance checklist

Scope: both Android builds, with TV-specific focus and rendering requirements. This document consolidates the user's requests; a compiled APK is not a pass for device behavior.

| Area | Acceptance criteria | Verification required |
| --- | --- | --- |
| TV trailers | Same public trailer selection as Mobile; explicit errors, retry, no stalled player, no unsafe TLS changes | Same title on TV and Mobile, logs of provider/candidate counts, first frame or Media3 error |
| TV home | Classic, Modern and Grid retain original Nuvio movement/focus; stable rapid D-pad movement; no 16:9 focused-poster expansion | Compare screen recording against original Nuvio; frame timing for each layout |
| TV details | Beautiful original fade; no duplicate navigation, bounded backdrop memory, no crash while entering/back/scrolling | Rapid OK/back, repeated opening, scroll with/without trailer, low RAM |
| Cast | Exact identity, full credits where available, no arbitrary single-title cache, descriptions, aligned focus rings, no Show more, portrait motion | Known actors and films, cold/warm network, opening credits, remote navigation |
| Images and localization | Preserve working posters; recover missing/failed images; gradual reveal; Russian titles/episode names/descriptions where available | Films/series across sources, failing image, slow connection |
| Search | Best/Movies/Series; actor, genre, character where indexed; ignore extra words; empty result message rather than generic failure | Russian queries incl. extra words, exact titles, no-results and source outage |
| Online | Authenticated account pairing, professional UI, quick automatic selection, manual results, retry eligible independent sources, versions dialog, real subscription expiry only if returned by service | Authorized account, no account, missing source, multiple editions, mixed audio tracks |
| Profiles | Profile choice on launch, cartoon fairy-tale/film-inspired avatars, own local photo, real content restrictions independent of artwork | Create/edit/delete profile, account isolation, child controls, restart |
| Player | Responsive controls, track labels from source, stable automatic source/quality choice | TV remote and Mobile, streams with named and unnamed tracks, slow network |
| Build | One signed R8 Release APK per platform: TV universal, Mobile arm64-v8a. Verify actual ABI set, mapping and certificate | CI success and artifact checks; update over previous permanent signature |

Open limitations: full device regression tests, frame metrics, real age restrictions, version-selection dialog, subscription expiry API verification, and the total character search coverage have not been established. Do not mark them complete merely because source changes compile.
