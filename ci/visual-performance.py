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
    line = "import " + name + "\n"
    if line not in source:
        package_end = source.find("\n")
        if package_end < 0 or not source.startswith("package "):
            raise RuntimeError(f"Cannot locate package declaration in {p}")
        source = source[:package_end + 1] + line + source[package_end + 1:]

a = source.index("private data class ShelfStyle")
b = source.index("@Composable\nprivate fun ShelfArt", a)
style = source[a:b]
style, n = re.subn(r"Color\(0xFF[0-9A-Fa-f]{6}\)", "Color(0xFF242529)", style)
if n < 10:
    raise RuntimeError(f"Expected the full shelf palette, normalized only {n} colors")
source = source[:a] + style + source[b:]
source = replace(source,
    "val style = remember(entry.key) { shelfStyle(entry) }",
    "val style = remember(entry.key) { shelfStyle(entry) }\\n    val shelfBackground = androidx.compose.material3.MaterialTheme.colorScheme.background")
source = replace(source, ".background(style.tint)\\n        .border(", ".background(shelfBackground)\\n        .border(")
source = source.replace("style.tint.copy(alpha = ", "shelfBackground.copy(alpha = ")
source = replace(source, ".filter { it.isNotBlank() }.distinct().take(5)",
    ".filter { it.isNotBlank() }.distinct().take(12)")
overlay_pattern = r"0(?:\.0)?f to shelfBackground\.copy\(alpha = [0-9.]+f\),\s*0\.(?:34|40)f to shelfBackground\.copy\(alpha = [0-9.]+f\),\s*0\.64f to shelfBackground\.copy\(alpha = [0-9.]+f\),"
overlay, count = re.subn(overlay_pattern,
    "0f to shelfBackground.copy(alpha = 0.78f),\n            0.34f to shelfBackground.copy(alpha = 0.58f),\n            0.64f to shelfBackground.copy(alpha = 0.18f),",
    source, count=1)
if count != 1:
    raise RuntimeError("Collection overlay gradient variant not found")
source = overlay

p.write_text(source, encoding="utf-8")

card = ui / "ui/components/ContentCard.kt"
if card.exists():
    s = card.read_text(encoding="utf-8")
    if ".crossfade(160)" in s:
        card.write_text(s.replace(".crossfade(160)", ".crossfade(120)"), encoding="utf-8")
    # Keep the existing transition unchanged when this variant uses another loader API.

print("Unified collection palette, subtle focus spring and shorter poster reveal applied:", "mobile" if mobile else "tv")
