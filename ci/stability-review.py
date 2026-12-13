from pathlib import Path
import sys
root=Path(sys.argv[1])
p=root/"composeApp/src/commonMain/kotlin/com/nuvio/app/features/details/PersonSnapshotRepository.kt"
s=p.read_text(encoding="utf-8")
def edit(old,new,n=1):
    global s
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:100]!r}")
    s=s.replace(old,new)
# Keep the working mobile trailer path unchanged. Check actual combined-credit
# cache completion before cutting short the independent actor metadata fetch.
edit("        val primary = safeAwait(tmdb)\n        val alternativeResult = if (primary?.hasFilmography == true) {","        val primary = safeAwait(tmdb)\n        val primaryComplete = primary?.hasFilmography == true && TmdbMetadataService.cachedPersonDetail(id) != null\n        val alternativeResult = if (primaryComplete) {")
edit("filmographyPartial = primary?.hasFilmography != true && alternativeResult?.second != true","filmographyPartial = !primaryComplete && alternativeResult?.second != true")
p.write_text(s,encoding="utf-8")
p=root/"iosApp/Configuration/Version.xcconfig"
s=p.read_text(encoding="utf-8")
edit("CURRENT_PROJECT_VERSION=181","CURRENT_PROJECT_VERSION=182")
edit("MARKETING_VERSION=1.0.22","MARKETING_VERSION=1.0.23")
p.write_text(s,encoding="utf-8")
print("Mobile: correct filmography completeness; working trailer pipeline preserved")
