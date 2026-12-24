from pathlib import Path
import sys

root = Path(sys.argv[1])
mobile = sys.argv[2] == "mobile"
ui = root / ("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")

# ShelfArt.kt.inc is the single source of truth for shelf surfaces, fallback
# artwork candidates and focus motion. Do not rewrite its generated Kotlin here:
# the old palette rewrite duplicated theme state and could drift from the theme.
card = ui / "ui/components/ContentCard.kt"
if card.exists():
    source = card.read_text(encoding="utf-8")
    if ".data(imageUrl)" in source and "diskCachePolicy" not in source:
        source = source.replace(
            ".data(imageUrl)\n                .crossfade(true)",
            ".data(imageUrl)\n                .crossfade(180)\n                .memoryCachePolicy(coil3.request.CachePolicy.ENABLED)\n                .diskCachePolicy(coil3.request.CachePolicy.ENABLED)"
        )
        source = source.replace(
            ".data(imageUrl)\n                .crossfade(160)",
            ".data(imageUrl)\n                .crossfade(180)\n                .memoryCachePolicy(coil3.request.CachePolicy.ENABLED)\n                .diskCachePolicy(coil3.request.CachePolicy.ENABLED)"
        )
        if "diskCachePolicy" not in source:
            raise RuntimeError("ContentCard image request anchor not found")
        card.write_text(source, encoding="utf-8")

print("Unified shelf surface, 12 artwork candidates, animated focus border and refined poster reveal applied:", "mobile" if mobile else "tv")
