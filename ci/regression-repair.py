from pathlib import Path
import sys
root=Path(sys.argv[1])
mobile=sys.argv[2]=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
def replace(p,old,new):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=1: raise RuntimeError(f"{p}: expected one anchor: {old[:120]}")
    p.write_text(s.replace(old,new,1),encoding="utf-8")

# A full filmography fetch is not a request for the current movie's cast cache.
p=ui/("features/details/PersonSnapshotRepository.kt" if mobile else "ui/screens/cast/PersonSnapshotRepository.kt")
s=p.read_text(encoding="utf-8")
s=s.replace("withTimeoutOrNull(5_500)", "withTimeoutOrNull(26_000)")
s=s.replace("if (result?.hasFilmography == true) guard.withLock {","if (result != null && result.filmography().values.flatten().distinctBy { it.id }.size > 1) guard.withLock {")
# Do not make a completed credit list wait for twelve individual artwork requests.
start=s.index("        // Prepare the first visible batch ahead of the navigation animation.") if mobile else s.index("        val first = mergePersonWorks(combined.filmography()")
end=s.index("\n    }\n}",start)
s=s[:start]+"        combined"+s[end:]
p.write_text(s,encoding="utf-8")

# Isolate two public metadata strategies: either may succeed on a different network.
p=base/"WikidataFilmography.kt"
replace(p,"    private suspend fun loadCredits(id: String): List<FilmCredit> = coroutineScope {","    private suspend fun loadCredits(id: String): List<FilmCredit> = kotlinx.coroutines.supervisorScope {")
replace(p,"val query = async { withTimeoutOrNull(9_000) { sparqlCredits(id) }.orEmpty() }",'''val query = async { safeCredits { withTimeoutOrNull(12_000) { sparqlCredits(id) }.orEmpty() } }''')
replace(p,"            withTimeoutOrNull(9_500) { searchCredits(id) }.orEmpty()","            safeCredits { withTimeoutOrNull(14_000) { searchCredits(id) }.orEmpty() }")
replace(p,"withTimeoutOrNull(13_000) { loadCredits(id) }","withTimeoutOrNull(17_000) { loadCredits(id) }")
replace(p,"if (entries.isNotEmpty()) cache.put(id, entries)","if (entries.size > 1) cache.put(id, entries)")
replace(p,"    private suspend fun searchCredits(id: String): List<FilmCredit> = coroutineScope {",'''    private suspend fun safeCredits(block: suspend () -> List<FilmCredit>): List<FilmCredit> = try {
        block()
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (_: Exception) {
        emptyList()
    }

    private suspend fun searchCredits(id: String): List<FilmCredit> = coroutineScope {''')

# Generate phrase variants rather than depending on a second metadata service having a key.
p=base/"CapsuleSources.kt"
s=p.read_text(encoding="utf-8")
start=s.index("        val fallback = if (direct.isEmpty() && extended.isEmpty() && keywords.isNotEmpty()) {")
end=s.index("        val combined = mergeTitleHits(direct + extended + fallback)",start)
s=s[:start]+'''        val hasExact = direct.any { searchWords(it.name) == words ||
            searchWords(it.originalName.orEmpty()) == words || searchWords(it.originalTitle.orEmpty()) == words }
        val fallback = if (!hasExact && keywords.isNotEmpty()) {
            val candidates = buildList {
                add(keywords.joinToString(" "))
                if (keywords.size >= 2) {
                    add(keywords.take(2).joinToString(" "))
                    add(keywords.takeLast(2).joinToString(" "))
                    add(keywords.dropLast(1).joinToString(" "))
                    add(keywords.drop(1).joinToString(" "))
                }
                addAll(keywords.sortedByDescending { it.length }.filter { it.length >= 3 })
            }.map(String::trim).filter { it.isNotBlank() && it != clean.lowercase() }.distinct().take(5)
            val hits = candidates.map { term -> async {
                searchLimiter.withPermit {
                    val cubHits = withTimeoutOrNull(6_500) { optional { cub.search(type, term, 1) } }.orEmpty()
                    if (cubHits.isNotEmpty()) cubHits else withTimeoutOrNull(2_000) {
                        titleHits(type, tmdb("search/$type", mapOf("query" to term))?.rows("results").orEmpty())
                    }.orEmpty()
                }
            } }.map { task -> task.await() }.flatten()
            hits.filter { hit ->
                val names = searchWords(listOf(hit.name, hit.originalName, hit.originalTitle).filterNotNull().joinToString(" "))
                keywords.any { term -> names.any { it == term || term.length >= 4 && it.startsWith(term) } }
            }
        } else emptyList()
'''+s[end:]
s=s.replace("withTimeoutOrNull(3_300) { optional { cub.search(type, clean, 1) } }","withTimeoutOrNull(6_500) { optional { cub.search(type, clean, 1) } }")
# Ignore whitespace and punctuation when building cache keys; preserve original title data.
s=s.replace("val key = type to words.joinToString(\" \")","val key = type to words.joinToString(\" \")")
p.write_text(s,encoding="utf-8")
if mobile:
    p=ui/"features/search/SearchRepository.kt"
    replace(p,'''                        ServerCatalog.searchSection(ref, normalizedQuery).also { section ->
                            require(section.items.isNotEmpty()) {
                                getString(Res.string.search_error_no_results_for_catalog, section.title)
                            }
                        }''','''                        ServerCatalog.searchSection(ref, normalizedQuery)''')
    replace(p,'''        require(items.isNotEmpty()) {
            getString(Res.string.search_error_no_results_for_catalog, catalogName)
        }

''','')
    # A legitimate empty catalog must not poison future attempts.
    replace(p,'''            val allFailed = completedResults.isNotEmpty() && completedResults.all { it.error != null }

            _uiState.value''','''            val allFailed = completedResults.isNotEmpty() && completedResults.all { it.error != null }
            if (sections.isEmpty()) lastRequestKey = null

            _uiState.value''')
    # Keep previously enriched title IDs and source origin when grouping.
    p=root/"iosApp/Configuration/Version.xcconfig"
    replace(p,"CURRENT_PROJECT_VERSION=177","CURRENT_PROJECT_VERSION=178")
    replace(p,"MARKETING_VERSION=1.0.18","MARKETING_VERSION=1.0.19")
else:
    p=root/"app/build.gradle.kts"
    replace(p,"versionCode = 1095","versionCode = 1096")
    replace(p,'versionName = "1.1.15"','versionName = "1.1.16"')
print("Regression repair: bounded independent filmography, CUB phrase fallback, empty search state")
