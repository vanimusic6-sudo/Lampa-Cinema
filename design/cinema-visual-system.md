# Cinema visual system

Original Kotlin/Compose implementation; existing GPL-2.0 project license retained. No new dependencies or external assets.

- Art leads: posters and backdrops, near-black canvas, ivory primary actions, amber for state and emphasis.
- Phone: four destinations; persistent underlying screen during sections overlay. TV: remote-focusable rail, explicit focus ring, no decorative scrolling motion.
- Hierarchy: title, metadata, primary action, supporting controls. Settings and episodes are lists, not repeated decorated cards.
- Motion: brief transitions; respect animation preferences.
- Verification: compile and unit tests, then manual phone and TV visual review at narrow widths, large font, landscape, focus navigation, drawer scroll preservation, online/offline playback and external Android player handoff. Compilation is not visual approval.
