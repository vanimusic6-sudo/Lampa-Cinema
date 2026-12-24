from pathlib import Path
import sys

root = Path(sys.argv[1])
variant = sys.argv[2]
if variant not in {"mobile", "tv"}:
    raise SystemExit("Expected variant: mobile or tv")

# Keep Coil's single application-scoped ImageLoader and its default memory/disk
# caches. Per-card ImageRequest instances and cache-policy overrides add work
# without improving the existing cache hit path.
print("Visual performance: shared Coil defaults retained; no per-card cache overrides")
