from pathlib import Path
import re
import sys

root = Path(sys.argv[1])
mobile = sys.argv[2] == "mobile"
ui = root / ("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")

def replace(source, old, new, count=1):
    found = source.count(old)
    if found != count:
        raise RuntimeError(f"Unexpected source variant: expected {count}, found {found}: {old[:100]!r}")
    return source.replace(old, new)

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

# Keep the blurred source artwork but remove competing genre-specific color
# casts. The same graphite/indigo tint lets the covers establish the color.
a = source.index("private data class ShelfStyle")
b = source.index("@Composable\\nprivate fun ShelfArt", a)
style = source[a:b]
style, n = re.subn(r"Color\\(0xFF[0-9A-Fa-f]{6}\\)", "Color(0xFF293247)", style)
if n < 10:
    raise RuntimeError(f"Expected the full shelf palette, normalized only {n} colors")
source = source[:a] + style + source[b:]
source = replace(source, """0.0f to style.tint.copy(alpha = 0.93f),
            0.34f to style.tint.copy(alpha = 0.90f),
            0.64f to style.tint.copy(alpha = 0.42f),""", """0.0f to style.tint.copy(alpha = 0.84f),
            0.34f to style.tint.copy(alpha = 0.70f),
            0.64f to style.tint.copy(alpha = 0.24f),""")

source = replace(source, "    var focused by remember { mutableStateOf(false) }", """    var focused by remember { mutableStateOf(false) }
    val focusScale by animateFloatAsState(
        targetValue = if (focused) 1.018f else 1f,
        animationSpec = spring(dampingRatio = 0.84f, stiffness = 520f),
        label = "collectionCardFocus"
    )""")
source = replace(source, "    Box(modifier.heightIn(min = HEIGHT.dp).clip(shape).background(style.tint)", """    Box(modifier.graphicsLayer {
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
        card.write_text(s.replace(".crossfade(160)", ".crossfade(120)"), encoding="utf-8")
    elif ".crossfade(120)" not in s:
        raise RuntimeError(f"ContentCard crossfade anchor missing: {card}")

print("Unified collection palette, subtle focus spring and shorter poster reveal applied:", "mobile" if mobile else "tv")
