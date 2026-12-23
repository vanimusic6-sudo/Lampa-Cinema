from pathlib import Path
import sys

root = Path(sys.argv[1])
mobile = sys.argv[2] == "mobile"
ui = root / ("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")

def edit(path, old, new, count=1):
    source = path.read_text(encoding="utf-8")
    found = source.count(old)
    if found != count:
        raise RuntimeError(f"Unexpected source {path}: expected {count} occurrences, found {found}: {old[:100]!r}")
    path.write_text(source.replace(old, new), encoding="utf-8")

folder = ui / ("features/collection" if mobile else "ui/screens/collection")
p = folder / "SmartCollectionsScreen.kt"
source = p.read_text(encoding="utf-8")

def add_import(name):
    global source
    line = "import " + name + "\\n"
    if line not in source:
        marker = "\\n\\nimport "
        if marker not in source:
            raise RuntimeError(f"Cannot add import to {p}")
        source = source.replace(marker, marker + line, 1)

add_import("androidx.compose.animation.core.animateFloatAsState")
add_import("androidx.compose.animation.core.spring")
add_import("androidx.compose.ui.graphics.graphicsLayer")

edit(p, "    var focused by remember { mutableStateOf(false) }", """    var focused by remember { mutableStateOf(false) }
    val focusScale by animateFloatAsState(
        targetValue = if (focused) 1.018f else 1f,
        animationSpec = spring(dampingRatio = 0.84f, stiffness = 520f),
        label = "collectionCardFocus"
    )""")
# Apply the scale on the card surface only; no layout remeasurement or list jump.
edit(p, "    Box(modifier.heightIn(min = HEIGHT.dp).clip(shape).background(style.tint)", """    Box(modifier.graphicsLayer {
        scaleX = focusScale
        scaleY = focusScale
    }.heightIn(min = HEIGHT.dp).clip(shape).background(style.tint)""")
p.write_text(source, encoding="utf-8")

# Short, bounded poster fades improve perceived response without removing the
# image transition or changing image loading/caching semantics.
card = ui / "ui/components/ContentCard.kt"
if card.exists():
    s = card.read_text(encoding="utf-8")
    if ".crossfade(160)" in s:
        edit(card, ".crossfade(160)", ".crossfade(120)")
    elif ".crossfade(120)" not in s:
        raise RuntimeError(f"ContentCard crossfade anchor missing: {card}")

print("Unified collection palette, subtle focus spring and shorter poster reveal applied:", "mobile" if mobile else "tv")
