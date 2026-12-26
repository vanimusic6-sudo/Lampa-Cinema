from pathlib import Path
import re
import sys

root = Path(sys.argv[1]).resolve()
variant = sys.argv[2]
if variant not in {"mobile", "tv"}:
    raise SystemExit("Expected variant: mobile or tv")

excluded = {".gradle", "build", ".git", "generated", "node_modules"}
files = [
    p for p in root.rglob("*")
    if p.is_file()
    and p.suffix in {".kt", ".kts"}
    and not any(part in excluded for part in p.parts)
]

patterns = {
    "Coil loader/config": re.compile(r"ImageLoader|SingletonImageLoader|setSingletonImageLoaderFactory|newImageLoader|memoryCache|diskCache|networkCache|BitmapFactory", re.I),
    "Image requests/rendering": re.compile(r"AsyncImage|SubcomposeAsyncImage|rememberAsyncImagePainter|ImageRequest|crossfade|placeholder\(|\.size\(|\.precision\(|\.scale\(", re.I),
    "HTTP/cache/dispatcher": re.compile(r"OkHttpClient|HttpClient|Cache-Control|Cache\(|maxRequests|Dispatcher\(|connectionPool|callTimeout|connectTimeout|readTimeout|retryOnConnectionFailure", re.I),
    "Image URLs/transforms": re.compile(r"posterPath|backdropPath|thumbnail|imageUrl|image_url|BlurTransformation|Transformation", re.I),
    "Lazy UI/prefetch": re.compile(r"LazyRow|LazyColumn|LazyVerticalGrid|LazyHorizontalGrid|contentType\s*=|key\s*=|prefetchStrategy|LazyLayoutCacheWindow|beyondBoundsItemCount", re.I),
}
print(f"=== SOURCE AUDIT: {variant} ===")
print(f"Root: {root}")
print(f"Kotlin/KTS source files: {len(files)}")

all_lines = {}
scores = {}
for path in files:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        continue
    rel = path.relative_to(root).as_posix()
    all_lines[rel] = lines
    score = 0
    for title, rx in patterns.items():
        count = sum(1 for line in lines if rx.search(line))
        if count:
            score += min(count, 25)
    if score:
        scores[rel] = score

print("\n=== HIGHEST-DENSITY SOURCE FILES ===")
for rel, score in sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:35]:
    print(f"{score:4d}  {rel}")

for title, rx in patterns.items():
    print(f"\n=== {title} ===")
    emitted = 0
    for rel in sorted(all_lines):
        lines = all_lines[rel]
        hits = [i for i, line in enumerate(lines) if rx.search(line)]
        if not hits:
            continue
        # Prefer source/configuration files over tests and generated fixtures.
        for i in hits:
            if emitted >= 55:
                break
            lo, hi = max(0, i - 1), min(len(lines), i + 2)
            snippet = " | ".join(f"{n+1}:{lines[n].strip()[:180]}" for n in range(lo, hi))
            print(f"{rel}: {snippet}")
            emitted += 1
        if emitted >= 55:
            break
    if emitted == 0:
        print("(no matches)")

print("\n=== IMAGE/NETWORK DEPENDENCIES ===")
for path in sorted(root.rglob("*")):
    if not path.is_file() or path.name not in {"libs.versions.toml", "build.gradle.kts"}:
        continue
    if any(part in excluded for part in path.parts):
        continue
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        continue
    hits = [(i + 1, line.strip()) for i, line in enumerate(lines)
            if re.search(r"coil|okhttp|ktor|coroutines|compose.foundation|compose.ui", line, re.I)]
    if hits:
        print(path.relative_to(root).as_posix())
        for number, line in hits[:35]:
            print(f"  {number}: {line[:200]}")



# Review only the effective UI and trailer sources from a disposable copy
# before the signing environment is set up. Do not include Gradle properties.
import shutil, subprocess, tempfile
steps = [('actor-metadata.py', 'tv'), ('tv-rendering.py', ''), ('tv-metadata.py', ''), ('snapshot-motion.py', 'tv'), ('character-search.py', 'tv'), ('account-ui.py', 'tv'), ('profile-art.py', 'tv'), ('manual-sources.py', 'tv'), ('regression-repair.py', 'tv'), ('verified-regressions.py', 'tv'), ('full-metadata.py', 'tv'), ('storybook-avatars.py', 'tv'), ('local-avatar.py', 'tv'), ('profile-artwork-preference.py', 'tv'), ('account-polish.py', 'tv'), ('tv-polish.py', ''), ('tv-interaction.py', ''), ('single-abi.py', 'tv'), ('stability-review.py', ''), ('tv-lifecycle.py', ''), ('strict-trailer.py', ''), ('strict-editions.py', 'tv'), ('tv-motion-cache.py', ''), ('tv-global-sidebar.py', ''), ('discovery-ui.py', 'tv'), ('discovery-visibility.py', 'tv'), ('trailer-contract.py', 'tv'), ('smart-discovery.py', 'tv'), ('trailer-http-review.py', 'tv'), ('discovery-correctness.py', 'tv'), ('runtime/apply.py', 'tv'), ('experience/apply.py', 'tv'), ('personal/apply.py', 'tv'), ('visual-performance.py', 'tv'), ('stream-priority.py', 'tv'), ('sidebar-motion.py', '')]
selected_names = set("""
CollectionSection.kt MoreLikeThisSection.kt GridContentCard.kt PosterCard.kt PosterCardStyle.kt
PcoreCompletionRace.kt PublicMediaRoutes.kt PublicDns.kt CapsuleTrailerTest.kt TrailerHttpPolicyTest.kt
MediaNetworkSettings.kt MetaPreview.kt PlayerSurface.android.kt PlatformPlayerSurface.android.kt 
TrailerSessionStateTest.kt TrailerServiceUseTrailersGateTest.kt TrailerServiceCancellationTest.kt
AnimeDetailsDto.kt CubCatalog.kt Meta.kt TrailerFailureCode.kt
""".split())
with tempfile.TemporaryDirectory() as as_tmp:
    review = Path(as_tmp)/"src"
    shutil.copytree(root, review)
    for script, arg in steps:
        subprocess.run([sys.executable,str(Path(__file__).parent/script),str(review),*arg.split()],check=True,stdout=subprocess.DEVNULL)
    selected = sorted(path for path in review.rglob("*.kt") if path.name in selected_names or
        any(x in path.read_text() for x in ["fun CollectionSection(", "fun JsonObject.rows(", "fun capsuleTrailer(", "LocalTrailerPlayerPool provides", "fun PlatformPlayerSurface(", "class AnimeDetailsDto(", "object PcoreCompletionRace", "object PublicDns "]))
    dump = [f"=== EFFECTIVE SOURCE: {variant} ==="]
    for path in selected:
        source = path.read_text(encoding="utf-8")
        dump.append(f"\n===== {path.relative_to(review).as_posix()} ({len(source)} chars) =====\n")
        dump.append(source)
    (Path.cwd() / f"source-core-{variant}.txt").write_text("\n".join(dump))

