from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
res=root/("composeApp/src/commonMain/composeResources" if mobile else "app/src/main/res")
tests=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/capsule" if mobile else "app/src/test/java/com/nuvio/capsule")
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:120]}")
    p.write_text(s.replace(old,new),encoding="utf-8")

# Production and test share the same query planner.
(base/"SearchQueryPlanner.kt").write_text("package com.nuvio.capsule\n\ninternal object SearchQueryPlanner {\n    private val separator = Regex(\"[^\\\\p{L}\\\\p{N}]+\")\n    private val stop = setOf(\"фильм\", \"фильмы\", \"кино\", \"сериал\", \"сериалы\", \"смотреть\", \"найти\", \"про\", \"это\", \"the\", \"movie\", \"series\", \"film\", \"все\")\n    fun words(value: String): List<String> = value.lowercase().replace('ё', 'е').split(separator).filter { it.length >= 2 }.take(12)\n    fun keywords(value: String): List<String> = words(value).filterNot { it in stop }.distinct()\n    fun variants(value: String): List<String> {\n        val terms = keywords(value)\n        if (terms.isEmpty()) return emptyList()\n        val raw = value.trim().lowercase()\n        return buildList {\n            add(terms.joinToString(\" \"))\n            if (terms.size >= 2) {\n                add(terms.take(2).joinToString(\"-\") + terms.drop(2).joinToString(\" \", prefix = if (terms.size > 2) \" \" else \"\"))\n                add(terms.take(2).joinToString(\" \"))\n                add(terms.takeLast(2).joinToString(\" \"))\n                add(terms.dropLast(1).joinToString(\" \"))\n                add(terms.drop(1).joinToString(\" \"))\n            }\n            addAll(terms.sortedByDescending { it.length }.filter { it.length >= 3 })\n        }.filter { it.isNotBlank() && it != raw }.distinct().take(6)\n    }\n    fun score(query: String, title: String): Int {\n        val terms = keywords(query)\n        val name = words(title)\n        if (terms.isEmpty() || name.isEmpty()) return 0\n        val matched = terms.count { q -> name.any { it == q || q.length >= 4 && it.startsWith(q) } }\n        if (matched == 0) return 0\n        val exact = if (name == terms) 100 else 0\n        val coverage = matched * 12\n        val compactness = if (name.all { it in terms }) 5 else 0\n        return exact + coverage + compactness\n    }\n}\n",encoding="utf-8")
tests.mkdir(parents=True,exist_ok=True)
(tests/"SearchQueryPlannerTest.kt").write_text("package com.nuvio.capsule\n\nimport org.junit.Assert.*\nimport org.junit.Test\n\nclass SearchQueryPlannerTest {\n    @Test fun handlesRussianPunctuationAndExtraWords() {\n        val q = \"человек паук нуар\"\n        val p = SearchQueryPlanner\n        assertTrue(\"человек-паук нуар\" in p.variants(q))\n        assertTrue(\"человек паук\" in p.variants(q))\n        assertTrue(\"нуар\" in p.variants(q))\n        assertTrue(p.score(q, \"Человек-паук: Нуар\") > p.score(q, \"Человек-паук\"))\n        assertTrue(p.score(q, \"Человек-паук\") > p.score(q, \"Человек\"))\n        assertEquals(0, p.score(q, \"Титаник\"))\n        assertTrue(\"человек паук\" in p.variants(\"смотреть фильм человек паук\"))\n        assertTrue(p.variants(\"!!!\").isEmpty())\n        assertTrue(p.variants(\"фильм\").isEmpty())\n        assertEquals(listOf(\"елки\"), p.words(\"Ёлки: 2\"))\n        assertTrue(\"слово пацана\" in p.variants(\"Слово пацана\"))\n        assertTrue(p.score(\"Слово пацана\", \"Слово пацана\") >= 100)\n        assertTrue(\"папины дочки\" in p.variants(\"Папины дочки\"))\n        assertTrue(p.score(\"Папины дочки\", \"Папины дочки\") >= 100)\n        assertEquals(0, p.score(\"Слово пацана\", \"Папины дочки\"))\n        assertEquals(0, p.score(\"Папины дочки\", \"Слово пацана\"))\n    }\n}\n",encoding="utf-8")
p=base/"CapsuleSources.kt"
s=p.read_text(encoding="utf-8")
start=s.index("    private fun searchWords(value: String)")
end=s.index("\n\n    private fun mergeTitleHits",start)
s=s[:start]+"    private fun searchWords(value: String): List<String> = SearchQueryPlanner.words(value)"+s[end:]
start=s.index("        val stop = setOf(");end=s.index("\n        val genre =",start)
s=s[:start]+"        val keywords = SearchQueryPlanner.keywords(query)"+s[end:]
start=s.index("            val candidates = buildList {",s.index("        val fallback = if (!hasExact"))
end=s.index("            hits.filter { hit ->",start)
s=s[:start]+'''            val candidates = SearchQueryPlanner.variants(clean)
            val hits = java.util.concurrent.ConcurrentLinkedQueue<AnimeDto>()
            withTimeoutOrNull(10_500) {
                supervisorScope {
                    candidates.map { term -> async {
                        searchLimiter.withPermit {
                            val cubHits = withTimeoutOrNull(6_500) { optional { cub.search(type, term, 1) } }.orEmpty()
                            val result = if (cubHits.isNotEmpty()) cubHits else withTimeoutOrNull(2_000) {
                                titleHits(type, tmdb("search/$type", mapOf("query" to term))?.rows("results").orEmpty())
                            }.orEmpty()
                            hits.addAll(result)
                        }
                    } }.forEach { task -> task.await() }
                }
            }
'''+s[end:]
start=s.index("        val ranked = combined.sortedWith(compareByDescending<AnimeDto>")
end=s.index("\n        cub.remember(ranked)",start)
s=s[:start]+'''        val ranked = combined.sortedWith(compareByDescending<AnimeDto> { item ->
            listOfNotNull(item.name, item.originalName, item.originalTitle).maxOfOrNull {
                SearchQueryPlanner.score(query, it)
            } ?: 0
        }.thenByDescending { it.popularity ?: 0.0 }).take(100)'''+s[end:]
p.write_text(s,encoding="utf-8")

# Record the reliability of the credit snapshot; a current-title fallback is not the full filmography.
p=ui/("features/details/PersonDetail.kt" if mobile else "domain/model/PersonDetail.kt")
edit(p,"    val crewCredits: Map<PersonCreditCategory, List<MetaPreview>> = emptyMap(),","    val crewCredits: Map<PersonCreditCategory, List<MetaPreview>> = emptyMap(),\n    val filmographyPartial: Boolean = false,")
p=ui/("features/details/PersonSnapshotRepository.kt" if mobile else "ui/screens/cast/PersonSnapshotRepository.kt")
edit(p,"    private val slots = Semaphore(3)","    private val slots = Semaphore(3)\n    private val warmupSlots = Semaphore(2)")
if mobile:
    edit(p,"        scope.launch { load(person.tmdbId ?: 0, person.name, person.wikidataId, person.photo) }",'''        scope.launch {
            if (!warmupSlots.tryAcquire()) return@launch
            try { load(person.tmdbId ?: 0, person.name, person.wikidataId, person.photo) }
            finally { warmupSlots.release() }
        }''')
    edit(p,"            var merged = cachedPublicPersonDetail(id, name, wiki, photo)","            var merged = cachedPublicPersonDetail(id, name, wiki, photo)\n            var independentCredits = false")
    edit(p,"                    merged = merged?.mergeCredits(incoming) ?: incoming","                    if (incoming.filmography().values.flatten().distinctBy { it.id }.size > 1) independentCredits = true\n                    merged = merged?.mergeCredits(incoming) ?: incoming")
    edit(p,"            merged\n        }\n        val primary = safeAwait(tmdb)\n        val alternative = safeAwait(public)",'''            merged to independentCredits
        }
        val primary = safeAwait(tmdb)
        val alternativeResult = if (primary?.hasFilmography == true) {
            val ready = withTimeoutOrNull(1_200) { safeAwait(public) }
            if (!public.isCompleted) public.cancel()
            ready
        } else safeAwait(public)
        val alternative = alternativeResult?.first ?: cachedPublicPersonDetail(id, name, wiki, photo)''')
    edit(p,"        registerPersonCredits(combined)\n        combined","        registerPersonCredits(combined)\n        combined.copy(filmographyPartial = primary?.hasFilmography != true && alternativeResult?.second != true)")
else:
    edit(p,"        scope.launch { load(service, id, name, photo) }",'''        scope.launch {
            if (!warmupSlots.tryAcquire()) return@launch
            try { load(service, id, name, photo) }
            finally { warmupSlots.release() }
        }''')
    edit(p,"        val combined = listOfNotNull(safeAwait(tmdb), safeAwait(wiki), reserve).reduceOrNull { a, b -> a.mergeCredits(b) }",'''        val primary = safeAwait(tmdb)
        val alternative = if (primary?.hasFilmography == true) {
            val ready = withTimeoutOrNull(1_200) { safeAwait(wiki) }
            if (!wiki.isCompleted) wiki.cancel()
            ready
        } else safeAwait(wiki)
        val combined = listOfNotNull(primary, alternative, reserve).reduceOrNull { a, b -> a.mergeCredits(b) }''')
    edit(p,"        combined\n    }","        combined.copy(filmographyPartial = primary?.hasFilmography != true &&\n            (alternative?.filmography()?.values?.flatten()?.distinctBy { it.id }?.size ?: 0) <= 1)\n    }")
edit(p,"if (result != null && result.filmography().values.flatten().distinctBy { it.id }.size > 1) guard.withLock {","if (result != null && result.hasFilmography && !result.filmographyPartial) guard.withLock {")

# Explicit recovery action for an incomplete result, on the same screen.
for folder,values in [("values",["Partial filmography. Some sources did not return credits.","Load again"]),("values-ru",["Фильмография неполная. Не все источники ответили.","Загрузить снова"])]:
    p=res/folder/"strings.xml"
    edit(p,"</resources>","\n    <string name=\"pcore_partial_filmography\">"+values[0]+"</string>\n    <string name=\"pcore_retry_filmography\">"+values[1]+"</string>\n</resources>")
    ET.parse(p)
if mobile:
    p=ui/"features/details/PersonDetailScreen.kt"
    edit(p,"import androidx.compose.material3.Text\n","import androidx.compose.material3.Text\nimport androidx.compose.material3.TextButton\n")
    edit(p,"                person = state.personDetail,\n                preferCrew = preferCrew,","                person = state.personDetail,\n                onRetry = { retry++ },\n                preferCrew = preferCrew,")
    edit(p,"        val person = PersonSnapshotRepository.load(personId, personName, wikidataId, initialProfilePhoto, refresh = retry > 0)","        uiState = PersonDetailUiState.Loading\n        val person = PersonSnapshotRepository.load(personId, personName, wikidataId, initialProfilePhoto, refresh = retry > 0)")
    for f in ["PersonDetailContent","WidePersonDetailContent","PersonFilmography"]:
        edit(p,"private fun "+f+"(\n    person: PersonDetail,","private fun "+f+"(\n    person: PersonDetail,\n    onRetry: () -> Unit,")
    edit(p,"                    WidePersonDetailContent(\n                        person = person,","                    WidePersonDetailContent(\n                        person = person, onRetry = onRetry,")
    edit(p,"person = person, personKey = personKey, preferCrew = preferCrew,","person = person, onRetry = onRetry, personKey = personKey, preferCrew = preferCrew,",2)
    edit(p,'            if (header != null) item(key = "person-header") { header.invoke() }','''            if (header != null) item(key = "person-header") { header.invoke() }
            if (person.filmographyPartial) item(key = "filmography-partial") {
                Column(Modifier.fillMaxWidth().padding(horizontal = horizontalPadding)) {
                    Text(stringResource(Res.string.pcore_partial_filmography), color = MaterialTheme.colorScheme.onSurfaceVariant)
                    TextButton(onClick = onRetry) { Text(stringResource(Res.string.pcore_retry_filmography)) }
                }
            }''')
else:
    p=ui/"ui/screens/cast/CastDetailScreen.kt"
    edit(p,"                    person = state.personDetail,\n                    preferCrew = viewModel.preferCrew,","                    person = state.personDetail,\n                    onRetry = viewModel::retry,\n                    preferCrew = viewModel.preferCrew,")
    edit(p,"private fun CastDetailContent(\n    person: PersonDetail,","private fun CastDetailContent(\n    person: PersonDetail,\n    onRetry: () -> Unit,")
    edit(p,"                if (currentCredits.isNotEmpty() && !isBiographyExpanded) {",'''                if (person.filmographyPartial && !isBiographyExpanded) {
                    Row(Modifier.fillMaxWidth().padding(horizontal = NuvioTheme.spacing.xxxl),
                        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(stringResource(R.string.pcore_partial_filmography), modifier = Modifier.weight(1f))
                        Button(onClick = onRetry) { Text(stringResource(R.string.pcore_retry_filmography)) }
                    }
                }
                if (currentCredits.isNotEmpty() && !isBiographyExpanded) {''')

# Manual mode only: retain distinct available variants already returned by the authenticated source.
# The same authorization, child filtering, quality cap, media validation and time limits remain.
p=base/"SkazPlayback.kt"
edit(p,"if (result.isNotEmpty()) return result.distinctBy { it.id }","if (result.isNotEmpty()) return result.distinctBy { Triple(it.name, it.quality, it.url) }")
s=p.read_text(encoding="utf-8")
start=s.index("        private suspend fun sourceVideos("); end=s.index("\n        private fun serverId(",start)
part=s[start:end]
part=part.replace("            return withTimeoutOrNull(timeout) {","            val manualResults = mutableListOf<VideoServer>()\n            val resolved = withTimeoutOrNull(timeout) {",1)
old="""                    val voice = playable.firstOrNull()?.first?.voice ?: continue
                    return@withTimeoutOrNull playable.filter { it.first.voice.equals(voice, ignoreCase = true) }
                        .distinctBy { it.first.quality to it.first.hdr }
                        .map { (video, mime) ->"""
new="""                    val voice = playable.firstOrNull()?.first?.voice ?: continue
                    val selected = if (allSources) playable else playable.filter { it.first.voice.equals(voice, ignoreCase = true) }
                    val entries = (if (allSources) selected.distinctBy { it.first.url } else selected.distinctBy { it.first.quality to it.first.hdr })
                        .map { (video, mime) ->"""
if part.count(old)!=1: raise RuntimeError("Unexpected manual source result selection")
part=part.replace(old,new,1)
old="""                        }
                }
                emptyList()
            }.orEmpty()
        }
"""
new="""                        }
                    if (!allSources) return@withTimeoutOrNull entries
                    manualResults.addAll(entries)
                }
                if (allSources) manualResults.toList() else emptyList()
            }
            return if (allSources) manualResults.distinctBy { Triple(it.name, it.quality, it.url) } else resolved.orEmpty()
        }
"""
if part.count(old)!=1: raise RuntimeError("Unexpected source result tail")
part=part.replace(old,new,1)
p.write_text(s[:start]+part+s[end:],encoding="utf-8")
p=base/"CapsuleSources.kt"
edit(p,'                put("name", "Capsule Online · ${stream.quality.label}")','                put("name", if (allSources) "${stream.name.substringBefore(" · ")} · ${stream.quality.label}" else "Capsule Online · ${stream.quality.label}")')
# The previous poster test expected substitution even though user wants identity preservation.
p=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/app/features/details/PersonFilmographyMergeTest.kt" if mobile else "app/src/test/java/com/nuvio/tv/domain/model/PersonFilmographyMergeTest.kt")
s=p.read_text(encoding="utf-8")
if "assertEquals(tmdb.poster, merged.poster)" in s:
    s=s.replace("assertEquals(tmdb.poster, merged.poster)","assertEquals(imdb.poster, merged.poster)")
    s=s.replace("assertEquals(imdb.poster, merged.rawPosterUrl)","assertEquals(tmdb.poster, merged.rawPosterUrl)")
    p.write_text(s,encoding="utf-8")
print("Verified query planner, source-labelled manual results, partial filmography state and warmup limits installed")
