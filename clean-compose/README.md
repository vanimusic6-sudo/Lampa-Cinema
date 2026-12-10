# Lampa Cinema — native architecture development

Based on clean-compose-0.4 at c26ad8d0a60e25674771f17459be7b576c12faf1. This branch is deliberately not a release and does not publish APKs.

The Compose surface owns all visible screens. The original WebView is retained as an invisible engine host, with touch, focus and accessibility disabled. No DOM selectors, HTML fallback or old Clean UI adapter participate in presentation. The original core and provider implementations are unchanged. The engine still initializes its original internal HTML application; extracting that initialization into a truly headless runtime is outstanding.

Native home invokes Lampa.Api.main for each source (TMDB/CUB), reusing provider routing and the core offline cache. Native search calls the original TMDB search API; CUB search is not exported by the current core and is not represented as implemented. Library reads existing bookmark/history data via Favorite.get. Detail is a catalogue summary, not full metadata or playback. Image fetching permits only public HTTPS TMDB artwork with bounded downloads/decoding; custom proxy image paths are not supported. A child account profile fails closed until the full core access checks can be shared. First-start language is initialized from device locale only when absent.

Pending: genuine headless core boot, full metadata/parental/access checks, provider-aware search, settings/account and plugin data contracts, offline downloaded-video playback, native player, full UI fidelity, physical device tests and live provider tests. Do not treat this branch as feature-complete.

GPL-2.0-only project; no Nuvio code, assets, or dependencies imported. Existing AndroidX licensing concerns apply to distribution; private development only.
