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


selected_names = {
    "NuvioApplication.kt",
    "App.kt",
    "CustomPosterFallbackInterceptor.kt",
    "HomeRepository.kt",
    "HomeScreen.kt",
    "HomeContinueWatchingSection.kt",
    "ContentCard.kt",
    "CollectionCardRemoteImage.android.kt",
    "SearchRepository.kt",
    "TmdbMetadataService.kt",
    "ApiHttpClient.android.kt",
    "PlatformImageLoader.android.kt",
    "ArtworkBackdrop.kt",
    "HomeCatalogSettingsRepository.kt",
    "ModernHomeRows.kt",
    "HomeViewModelCatalogPipeline.kt",
    "HomeViewModel.kt",
    "HomeViewModelContinueWatching.kt",
    "ClassicHomeContent.kt",
    "GridHomeContent.kt",
    "ModernHomeContent.kt",
    "StaleWhileRevalidateCacheStrategy.kt",
    "MemoryBudget.kt",
    "TmdbMetadataService.kt",
    "MetaDetailsViewModel.kt",
    "MetaDetailsScreen.kt",
    "MainActivity.kt",
    "PlayerMediaSourceFactory.kt",
    "StreamScreen.kt",
    "StreamScreenViewModel.kt",
    "StreamRepositoryImpl.kt",
    "StreamRepository.kt",
    "PlayerScreen.kt",
    "PlayerRuntimeController.kt",
    "PlayerRuntimeControllerStreams.kt",
    "PlayerViewModel.kt",
    "SearchScreen.kt",
    "SearchScreenViewModel.kt",
    "SearchViewModel.kt",
    "CapsuleSources.kt",
    "EpisodeArtwork.kt",
    "SkazPlayback.kt",
    "PublicArtworkRoutes.kt",
    "DetailsViewModel.kt",
    "StreamsScreen.kt",
}
selected = sorted(
    (
        p for p in files
        if p.name in selected_names
        or p.name.startswith(("PlayerRuntimeController", "AfrPreflight", "FrameRate"))
        or "afr" in p.name.lower()
        or p.name in {
            "NuvioExoPlayerPerformanceHelper.kt",
            "PlayerPlaybackNetworking.kt",
            "PlayerSettings.kt",
            "PlayerSettingsDataStore.kt",
            "StreamSearchSessionCache.kt",
            "StreamAutoPlaySelector.kt",
            "StreamScreenViewModel.kt",
            "StreamRepositoryImpl.kt",
            "PlayerMediaSourceFactory.kt",
            "PlayerStartupCoordinator.kt",
            "PlayerInitializationCoordinator.kt",
        }
    ),
    key=lambda p: (p.name, p.as_posix())
)
dump = [f"=== CORE SOURCE DUMP: {variant} ==="]
for path in selected:
    rel = path.relative_to(root).as_posix()
    try:
        source = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        continue
    dump.append(f"\n===== {rel} ({len(source)} chars) =====\n")
    dump.append(source)
core_path = Path.cwd() / f"source-core-{variant}.txt"
core_path.write_text("\n".join(dump), encoding="utf-8")
print(f"Core source files exported: {len(selected)} -> {core_path.name}")

print("\n=== END SOURCE AUDIT ===")
