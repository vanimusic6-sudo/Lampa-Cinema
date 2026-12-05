# Lampa Cinema — streaming visual system

Original GPL-2.0 Kotlin/Compose UI; no third-party logos, artwork assets or dependencies introduced. Netflix-inspired discovery and playback composition, IVI-inspired catalogue density and detail hierarchy, Lampa warm neutral palette.

Native surfaces share typography, primary/secondary actions, focus treatment, bottom sheets on touch devices, modal dialogs on TV, consistent spacing. The catalogue uses mobile portrait and TV landscape hero artwork, stable section navigation, grouped collections, and compact metadata. Film details, search, settings, extensions, episode selection/download management, playback, forms and recovery use the same primitives. Plugin-owned HTML remains a compatibility surface and is not replaced by native mock UI.

Review: original IDs and playback commands retained, secret input masking retained, no permission or network changes. Device acceptance: narrow/mobile, landscape, TV D-pad, catalogue scroll through drawer, modal dismiss, long strings, empty/loading/error, local/online playback, external player return. CI and physical device review are separate gates.
