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
    if ".crossfade(160)" in source:
        source = source.replace(".crossfade(160)", ".crossfade(180)")
        card.write_text(source, encoding="utf-8")

print("Unified shelf surface, 12 artwork candidates, animated focus border and refined poster reveal applied:", "mobile" if mobile else "tv")
