from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root=Path(sys.argv[1])
base=root/"app/src/main/java/com/nuvio"
def replace(path,old,new):
    s=path.read_text(encoding="utf-8")
    if s.count(old)!=1: raise RuntimeError(f"Unexpected source: {path} {old[:80]}")
    path.write_text(s.replace(old,new,1),encoding="utf-8")

p=base/"capsule/CapsuleSources.kt"
replace(p,'            val rows = (knownVideos.asSequence() + remaining).take(4_000).toList()', '''            val initialRows = (knownVideos.asSequence() + remaining).take(4_000).toList()
            val rows = mergeEpisodeRows(localizedEpisodes(details.id, id, initialRows), initialRows).take(4_000)''')
replace(p,'            merged[key] = merged[key]?.let { JsonObject(it + row) } ?: row','''            merged[key] = merged[key]?.let { old ->
                val values = (old + row).toMutableMap()
                val primaryName = row.str("name").takeUnless { it.matches(Regex("(?i)(серия|эпизод|episode)\\\\s*[0-9]+")) }
                val fallbackName = old.str("name").takeUnless { it.matches(Regex("(?i)(серия|эпизод|episode)\\\\s*[0-9]+")) }
                val title = preferRussianText(primaryName, fallbackName) ?: row.str("name").ifBlank { old.str("name") }
                if (title.isNotBlank()) values["name"] = JsonPrimitive(title)
                preferRussianText(row.str("overview"), old.str("overview"))?.let { values["overview"] = JsonPrimitive(it) }
                old.str("thumbnail").takeIf(String::isNotBlank)?.let { values["thumbnail"] = JsonPrimitive(it) }
                JsonObject(values)
            } ?: row''')
replace(p,'    private fun mergeEpisodeRows(primary: List<JsonObject>, reserve: List<JsonObject>): List<JsonObject> {','''    private suspend fun localizedEpisodes(showId: Int, parent: String, rows: List<JsonObject>): List<JsonObject> = supervisorScope {
        if (showId <= 0 || tmdbKey.isBlank()) return@supervisorScope emptyList()
        val needed = rows.filter { it.str("thumbnail").isBlank() ||
            !it.str("name").hasRussianLetters() ||
            it.str("name").startsWith("Серия ") || !it.str("overview").hasRussianLetters() }
            .mapNotNull { it.str("season").toIntOrNull()?.takeIf { n -> n in 1..100 } }.distinct().take(6)
        val limiter = Semaphore(3)
        val tasks = needed.map { season ->
            async {
                limiter.withPermit {
                    withTimeoutOrNull(1_800) {
                        tmdb("tv/$showId/season/$season", emptyMap())?.rows("episodes").orEmpty().mapNotNull { entry ->
                            val n = entry.str("episode_number").toIntOrNull()?.takeIf { it in 1..500 } ?: return@mapNotNull null
                            if (entry.str("season_number").toIntOrNull() != season) return@mapNotNull null
                            buildJsonObject {
                                put("id", "$parent:$season:$n")
                                put("season", season)
                                put("episode", n)
                                entry.str("name").takeIf(String::isNotBlank)?.let { put("name", it) }
                                entry.str("overview").takeIf(String::isNotBlank)?.let { put("overview", it) }
                                TmdbImages.url("w300", entry.str("still_path"))?.let { put("thumbnail", it) }
                            }
                        }
                    }.orEmpty()
                }
            }
        }
        try {
            withTimeoutOrNull(2_900) { tasks.flatMap { it.await() } }.orEmpty()
        } finally {
            tasks.forEach { if (!it.isCompleted) it.cancel() }
        }
    }

    private fun mergeEpisodeRows(primary: List<JsonObject>, reserve: List<JsonObject>): List<JsonObject> {''')

p=base/"tv/ui/screens/search/SearchViewModel.kt"
# Suggestions and results must use the same load. Previously, every settled
# keystroke started two independent searches against the same catalogs.
s=p.read_text()
a=s.index("    private fun fetchSuggestions(")
b=s.index("    private fun submitSearch()",a)
s=s[:a]+s[b:]
a=s.index("        const val SUGGESTION_DEBOUNCE_MS")
b=s.index("        const val LIVE_SEARCH_DEBOUNCE_MS",a)
p.write_text(s[:a]+s[b:])
replace(p,"    private var suggestionJob: Job? = null","    private var showLiveSuggestions = false")
replace(p,"        fetchSuggestions(trimmed)","")
replace(p,"        if (!keepSuggestions) {\n            suggestionJob?.cancel()\n        }",
        "        showLiveSuggestions = keepSuggestions")
replace(p,"suggestions = if (narrowed.isEmpty()) it.suggestions else narrowed,",
          "suggestions = if (trimmedInput.length < MIN_SEARCH_QUERY_LENGTH) emptyList() else narrowed,")
replace(p,"        searchGeneration++","""        searchGeneration++
        catalogRowsUpdateJob?.cancel()""")
replace(p,"                catalogRows = filteredRows","""                suggestions = if (showLiveSuggestions && state.query.trim() == state.submittedQuery.trim()) {
                    val names = filteredRows.mapIndexed { i, row ->
                        i to row.items.asSequence().filterNot { it.id.startsWith("__placeholder_") }
                            .take(32).map { it.name }.toList()
                    }.toMap()
                    rankedSuggestions(mergedCatalogNames(names, filteredRows.size), state.query.trim().lowercase())
                } else emptyList(),
                catalogRows = combinedSearchRows(filteredRows, state.submittedQuery)""")
replace(p,"    private suspend fun searchAddons(): List<Addon> =", """    private fun combinedSearchRows(rows: List<CatalogRow>, query: String): List<CatalogRow> {
        val entries = rows.flatMap { row -> row.items.filterNot { it.id.startsWith("__placeholder_") }
            .map { item -> item.copy(sourceAddonBaseUrl = item.sourceAddonBaseUrl ?: row.addonBaseUrl) } }
        if (entries.isEmpty()) return rows.filter { it.isLoading }.take(1)
        // Calculate once per title, not from every comparison in the sort.
        val normalized = query.trim().lowercase().replace('ё', 'е')
        val words = normalized.split(WORD_SEPARATOR).filter { it.isNotEmpty() }
        val items = com.nuvio.tv.domain.model.mergePersonWorks(entries)
            .map { item ->
                val name = item.name.lowercase().replace('ё', 'е')
                val tokens = name.split(WORD_SEPARATOR).filter { it.isNotEmpty() }
                val score = (if (tokens == words) 100 else 0) +
                    words.count { term -> tokens.any { it == term || (term.length >= 3 && it.startsWith(term)) } } * 6
                score to item
            }
            .sortedWith(compareByDescending<Pair<Int,MetaPreview>> { it.first }
                .thenByDescending { it.second.imdbRating ?: 0f })
            .map { it.second }
        fun row(id: String, name: Int, type: ContentType, entries: List<MetaPreview>): CatalogRow? {
            if (entries.isEmpty()) return null
            return CatalogRow(addonId = "pcore-search", addonName = "", addonBaseUrl = "",
                catalogId = id, catalogName = context.getString(name), type = type,
                items = entries, isLoading = false, hasMore = false, supportsSkip = false)
        }
        return listOfNotNull(
            row("best", R.string.pcore_search_best, ContentType.MOVIE, items.take(14)),
            row("movie", R.string.pcore_search_movies, ContentType.MOVIE, items.filter { it.apiType == "movie" }),
            row("series", R.string.pcore_search_series, ContentType.SERIES, items.filter { it.apiType == "series" || it.apiType == "tv" }),
        )
    }

    private suspend fun searchAddons(): List<Addon> =""")
for folder,values in [("values",["Top results","Movies","TV series"]),("values-ru",["Лучшие","Фильмы","Сериалы"])]:
    p=root/"app/src/main/res"/folder/"strings.xml"
    existing={x.get("name") for x in ET.parse(p).getroot()}
    names=["pcore_search_best","pcore_search_movies","pcore_search_series"]
    assert not set(names)&existing
    replace(p,"</resources>","\n"+"".join(f'    <string name="{k}">{v}</string>\n' for k,v in zip(names,values))+"</resources>")
    ET.parse(p)
print("TV: localized episodes and source-preserving search groups applied")
