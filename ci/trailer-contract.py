from pathlib import Path
import sys
root=Path(sys.argv[1])
mobile=sys.argv[2]=="mobile"
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:120]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")
if mobile:
    src=root/"composeApp/src"
    common=src/"commonMain/kotlin/com/nuvio/app"
    android=src/"androidMain/kotlin/com/nuvio"
    # Preserve the type reported by the existing validated provider adapter.
    # Do not alter the URL or request authorization.
    p=android/"capsule/CapsuleSources.kt"
    edit(p,"    suspend fun trailer(type: String?, id: String?, title: String, year: String?): String? {",
           "    suspend fun trailer(type: String?, id: String?, title: String, year: String?): TrailerStream? {")
    edit(p,"optional { trailers.find(details).streams.firstOrNull()?.url }",
           "optional { trailers.find(details).streams.firstOrNull() }")
    p=android/"app/features/addons/AddonPlatform.android.kt"
    edit(p,"internal suspend fun capsuleTrailer(type: String, id: String, title: String, year: String?): String? =",
           "internal suspend fun capsuleTrailer(type: String, id: String, title: String, year: String?): com.nuvio.capsule.TrailerStream? =")
    p=android/"app/features/details/BuiltinTrailer.android.kt"
    edit(p,"?.let { TrailerPlaybackSource(videoUrl = it) }",
           "?.let { TrailerPlaybackSource(videoUrl = it.url, mimeType = it.mime) }")
    p=common/"features/trailer/TrailerPlaybackSource.kt"
    edit(p,"    val audioUrl: String? = null,","    val audioUrl: String? = null,\n    val mimeType: String? = null,")
    p=common/"features/trailer/TrailerPlayer.kt"
    edit(p,"        sourceAudioUrl = source.audioUrl,\n        useYoutubeChunkedPlayback = true,",
           "        sourceAudioUrl = source.audioUrl,\n        streamType = source.mimeType,\n        useYoutubeChunkedPlayback = true,")
    p=android/"app/features/player/PlaybackMediaItems.android.kt"
    edit(p,'        "hls", "m3u8" -> MimeTypes.APPLICATION_M3U8\n        "dash", "mpd" -> MimeTypes.APPLICATION_MPD',
           '''        "hls", "m3u8", "application/x-mpegurl", "application/vnd.apple.mpegurl" -> MimeTypes.APPLICATION_M3U8
        "dash", "mpd", "application/dash+xml" -> MimeTypes.APPLICATION_MPD
        "video/mp4" -> MimeTypes.VIDEO_MP4''')
    # Carry the type to the hero view too, including tablet and every actual.
    p=common/"features/details/MetaDetailsScreen.kt"
    s=p.read_text(encoding="utf-8")
    import re
    s,n=re.subn(r"(?m)^(\s*)heroTrailerSourceAudioUrl = heroTrailerSourceAudioUrl,$",
        r"\1heroTrailerSourceAudioUrl = heroTrailerSourceAudioUrl,\n\1heroTrailerSourceMimeType = heroTrailerPlaybackSource?.mimeType,",s)
    if n!=2: raise RuntimeError(f"Unexpected hero call count {n}")
    p.write_text(s,encoding="utf-8")
    folder=common/"features/details/components"
    p=folder/"DetailHero.kt"
    edit(p,"    heroTrailerSourceAudioUrl: String? = null,","    heroTrailerSourceAudioUrl: String? = null,\n    heroTrailerSourceMimeType: String? = null,")
    edit(p,"                            sourceAudioUrl = heroTrailerSourceAudioUrl,","                            sourceAudioUrl = heroTrailerSourceAudioUrl,\n                            sourceMimeType = heroTrailerSourceMimeType,")
    p=folder/"TabletDetailHero.kt"
    edit(p,"    heroTrailerSourceAudioUrl: String?,","    heroTrailerSourceAudioUrl: String?,\n    heroTrailerSourceMimeType: String? = null,")
    edit(p,"    heroTrailerSourceAudioUrl: String? = null,","    heroTrailerSourceAudioUrl: String? = null,\n    heroTrailerSourceMimeType: String? = null,")
    edit(p,"            heroTrailerSourceAudioUrl = heroTrailerSourceAudioUrl,","            heroTrailerSourceAudioUrl = heroTrailerSourceAudioUrl,\n            heroTrailerSourceMimeType = heroTrailerSourceMimeType,")
    edit(p,"                sourceAudioUrl = heroTrailerSourceAudioUrl,","                sourceAudioUrl = heroTrailerSourceAudioUrl,\n                sourceMimeType = heroTrailerSourceMimeType,")
    edit(folder/"HeroTrailerPlayerSurface.kt","    onError: () -> Unit,\n)","    onError: () -> Unit,\n    sourceMimeType: String? = null,\n)")
    for p in src.glob("*/kotlin/com/nuvio/app/features/details/components/HeroTrailerPlayerSurface.*.kt"):
        edit(p,"    onError: () -> Unit,\n)","    onError: () -> Unit,\n    sourceMimeType: String?,\n)")
    p=src/"androidFull/kotlin/com/nuvio/app/features/details/components/HeroTrailerPlayerSurface.android.kt"
    edit(p,"    val exoPlayer = remember(sourceUrl, sourceAudioUrl, dataSourceFactory) {",
           "    val exoPlayer = remember(sourceUrl, sourceAudioUrl, sourceMimeType, dataSourceFactory) {")
    edit(p,"                    setMediaItem(MediaItem.fromUri(sourceUrl))",
           "                    setMediaItem(MediaItem.Builder().setUri(sourceUrl).setMimeType(sourceMimeType).build())")
    # Keep the existing TLS-validating network factory; its non-YouTube path
    # does not modify URLs. No new transport headers or retry on denial.
    p=root/"iosApp/Configuration/Version.xcconfig"
    edit(p,"CURRENT_PROJECT_VERSION=186","CURRENT_PROJECT_VERSION=187")
    edit(p,"MARKETING_VERSION=1.0.27","MARKETING_VERSION=1.0.28")
else:
    ui=root/"app/src/main/java/com/nuvio/tv"
    # Capsule has an independent, explicitly requested action. The existing
    # visibility preference still controls the old external-trailer-only path.
    p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
    edit(p,"trailerAvailable = trailerButtonEnabled && (!trailerUrl.isNullOrBlank() || com.nuvio.tv.core.build.AppFeaturePolicy.inAppTrailerPlaybackEnabled),",
           '''trailerAvailable = (com.nuvio.tv.core.build.AppFeaturePolicy.inAppTrailerPlaybackEnabled &&
                            meta.apiType in setOf("movie", "series", "tv") && meta.name.isNotBlank()) ||
                            (trailerButtonEnabled && !trailerUrl.isNullOrBlank()),''')
    p=root/"app/build.gradle.kts"
    edit(p,"versionCode = 1107","versionCode = 1108")
    edit(p,'versionName = "1.1.27"','versionName = "1.1.28"')
print("Retain public trailer media type end-to-end on Mobile; independent trailer action on TV")
