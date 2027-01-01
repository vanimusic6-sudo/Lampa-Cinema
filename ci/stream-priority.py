from pathlib import Path
import sys
root=Path(sys.argv[1]); mobile=sys.argv[2]=='mobile'
base=root/('composeApp/src/androidMain/kotlin/com/nuvio/capsule' if mobile else 'app/src/main/java/com/nuvio/capsule')
def edit(s,a,b):
    assert s.count(a)==1,(a,s.count(a)); return s.replace(a,b)
p=base/'SkazRules.kt'; s=p.read_text();
s=edit(s,'listOf("alloha", "hdrezka", "mirkinoz", "filmix")','listOf("alloha", "hdrezka", "filmix")')
s=edit(s,'listOf("alloha", "hdrezka", "vibix", "filmix")','listOf("alloha", "hdrezka", "filmix")')
s=edit(s,'listOf("filmix", "mirkinoz", "kinopub", "collaps", "vibix", "redheadsound", "videoseed", "hdvb", "kodik")','listOf("vkvideo", "vibix", "skaztv", "kinopub", "mirkinoz")')
s=edit(s,'        "kpu", "кпу" -> "kinopub"','''        "kpu", "кпу" -> "kinopub"
        "vk", "vkvideo", "вк", "вквидео" -> "vkvideo"
        "skaz", "skaztv", "сказ", "сказтв" -> "skaztv"
        "вибикс" -> "vibix"
        "кинопаб" -> "kinopub"
        "миркиноз" -> "mirkinoz"''')
s=edit(s,'    fun hasPrimary(','''    fun isPrimary(source: String): Boolean = source in movieOrder || source in seriesOrder
    fun allowed(source: String): Boolean = isPrimary(source) || source in reserveOrder

    fun hasPrimary('''); p.write_text(s)
p=base/'SkazPlayback.kt'; s=p.read_text(); s=edit(s,'if (family.isNotEmpty() && name.isNotEmpty())','if (SkazRules.allowed(family) && name.isNotEmpty())'); s=edit(s,'Source(name, path)','Source(name, path, family)');
import re
s,n=re.subn(r'(data class Source\(val name: String, val path: HttpUrl)(\))',r'\1, val family: String = SkazRules.family(name)\2',s); assert n==1
a=s.index('                if (!SkazRules.hasPrimary(sources.keys, series))'); b=s.index('\n            }\n            return emptyList()',a)
s=s[:a]+'''                // Keep the established resolver and its early-success behavior within each tier.
                if (!SkazRules.hasPrimary(sources.keys, series)) poll(7_800) {
                    SkazRules.hasPrimary(sources.keys, series)
                }
                val tierAttempted = mutableSetOf<Source>()
                suspend fun resolveTier(primary: Boolean): List<VideoServer> {
                    repeat(4) { round ->
                        if (denied.get()) return emptyList()
                        val available = sources.entries.filter {
                            SkazRules.isPrimary(it.key) == primary && it.value !in tierAttempted
                        }.sortedBy { SkazRules.priority(it.key, series) }.map { it.value }
                        tierAttempted.addAll(available)
                        if (available.isNotEmpty()) {
                            val videos = if (preferResolution) highestQuality(origin, available) else trySources(origin, available)
                            if (videos.isNotEmpty()) return videos
                        }
                        if (!pending || round == 3) return emptyList()
                        poll(2_800) { sources.entries.any {
                            SkazRules.isPrimary(it.key) == primary && it.value !in tierAttempted
                        } }
                    }
                    return emptyList()
                }
                val mainVideos = resolveTier(true)
                if (denied.get()) return emptyList()
                if (mainVideos.isNotEmpty()) return mainVideos
                val reserveVideos = resolveTier(false)
                if (denied.get()) return emptyList()
                if (reserveVideos.isNotEmpty()) return reserveVideos'''+s[b:]
s=s.replace('                val attempted = mutableSetOf<Source>()\n','')
p.write_text(s)
for p in root.rglob('SkazRulesTest.kt'):
    t=p.read_text()
    t=t.replace('listOf("alloha", "hdrezka", "mirkinoz", "filmix", "vibix"), sources.sortedBy','listOf("alloha", "hdrezka", "filmix", "vibix", "mirkinoz"), sources.sortedBy')
    t=t.replace('listOf("alloha", "hdrezka", "vibix", "filmix", "mirkinoz"), sources.sortedBy','listOf("alloha", "hdrezka", "filmix", "vibix", "mirkinoz"), sources.sortedBy')
    p.write_text(t)

# Backport the v4 search policy without replacing the original catalog providers.
def once(text, old, new):
    if text.count(old) != 1:
        raise RuntimeError(f"{p}: unexpected count for {old!r}: {text.count(old)}")
    return text.replace(old, new)

p = base / "CapsuleSources.kt"
s = p.read_text()
s = once(s, "val fullMatch = direct.any { hit ->", '''val titleWords = SearchQueryPlanner.words(clean)
    fun titleTier(item: AnimeDto): Int = listOfNotNull(item.name, item.originalName, item.originalTitle).maxOfOrNull {
        val candidate = SearchQueryPlanner.words(it)
        when {
            titleWords.isEmpty() -> 0
            candidate == titleWords -> 2
            titleWords.size >= 2 && candidate.take(titleWords.size) == titleWords -> 1
            else -> 0
        }
    } ?: 0
        val fullMatch = direct.any { titleTier(it) > 0 } || direct.any { hit ->''')
s = once(s, "val ranked = combined.sortedWith(compareByDescending<AnimeDto> { item ->",
         "val ranked = combined.sortedWith(compareByDescending<AnimeDto> { titleTier(it) }.thenByDescending { item ->")
s = once(s, "val publicMatches = publicTitles.await()", '''val publicMatches = if (direct.any { titleTier(it) == 2 } && !publicTitles.isCompleted) {
            publicTitles.cancel()
            emptyList()
        } else publicTitles.await()''')
p.write_text(s)

# 61: keep completed title hits, preserve provider identifiers and parse direct media menus.
def change(old,new):
    global code
    if code.count(old)!=1: raise RuntimeError(f"{target}: {old[:70]} ({code.count(old)})")
    code=code.replace(old,new)

target=base/'PublicContentClient.kt'
code=target.read_text()
change('sameHostRedirects: Boolean = false): String {','sameHostRedirects: Boolean = false, relayBudgetMs: Long = 3200L): String {')
change('withTimeoutOrNull(3_200) { readOnce(relay','withTimeoutOrNull(relayBudgetMs) { readOnce(relay')
target.write_text(code)

target=base/'CubCatalog.kt'
code=target.read_text()
a=code.index('        if (!CYRILLIC.containsMatchIn(query))')
b=code.index('\n    }',a)
code=code[:a]+'''        val localized = CYRILLIC.containsMatchIn(query)
        val terms = SearchQueryPlanner.words(query)
        val mirrors = (listOfNotNull(workingHost[hosts]) + hosts).distinct()
        val jobs = mirrors.take(3).flatMapIndexed { index, host ->
            val modes = if (localized && index == 0) listOf(true,false) else listOf(false)
            modes.map { Triple(host, it, index) }
        }
        return PcoreCompletionRace.collectUntilDeadline(jobs, 4200L, 4,
            grace = { hits: List<AnimeDto> ->
                if (terms.isNotEmpty() && hits.any { SearchQueryPlanner.words(it.name) == terms }) 300L else null
            }) { (host, regional, index) ->
            if (index > 0) kotlinx.coroutines.delay(index * 550L)
            val args = if (regional) params + ("language" to "ru") else params
            optional { read(type, "search/$type", args, listOf(host)) }
                .also { if (it.isNotEmpty()) workingHost[hosts] = host }
        }.distinctBy { it.id }'''+code[b:]
change('private suspend fun read(type: String?, path: String, query: Map<String, String>)','private suspend fun read(type: String?, path: String, query: Map<String, String>, endpoints: List<String> = hosts)')
change('readRows(hosts, path, query).mapNotNull { row ->','''readRows(endpoints, path, query).mapNotNull { original ->
            val row = if (path.startsWith("search/") && type != null) {
                val key = if (type == "tv") "name" else "title"
                val label = listOf(key, "name", "title", "original_name", "original_title")
                    .map { original.str(it) }.firstOrNull { it.isNotBlank() } ?: return@mapNotNull null
                if (original.str("media_type") in setOf("tv","movie") && original.str("media_type") != type)
                    return@mapNotNull null
                JsonObject(original + (key to JsonPrimitive(label)))
            } else original''')
change('http.read(Request.Builder().url(url))','http.read(Request.Builder().url(url), relayBudgetMs = if (path.startsWith("search/")) 650L else 3200L)')
target.write_text(code)

target=base/'CapsuleSources.kt'
code=target.read_text()

change('if (ranked.isNotEmpty()) if (ranked.isNotEmpty()) titleSearchCache.put','if (ranked.any { titleTier(it) > 0 }) titleSearchCache.put')
change('val clean = query.trim().take(180)',r'''val clean = query.trim().take(180).replace(Regex("""\s+"""), " ")''')
change('imdbId = details?.externalIds?.imdbId ?: coords.parent.takeIf(IMDB_TITLE::matches),','''imdbId = details?.externalIds?.imdbId?.takeIf(IMDB_TITLE::matches)
                ?: knownImdbId(type, coords.parent)?.takeIf(IMDB_TITLE::matches)
                ?: knownImdbId(type, "tmdb:$tmdb")?.takeIf(IMDB_TITLE::matches),''')
change('if (knownTmdb == null) 3_500 else 650','if (knownTmdb == null) 3_500 else 950')
target.write_text(code)

target=base/'SkazPlayback.kt'
code=target.read_text()
change('val family = SkazRules.family(row.text("balanser").ifBlank { name })','''val family = sequenceOf(row.text("balanser","balancer"), name, path.pathSegments.getOrNull(1).orEmpty())
                            .map { SkazRules.family(it) }.minByOrNull { SkazRules.priority(it, series) } ?: continue''')
change('val name = SkazRules.label(row.text("name", "balanser"))','val name = SkazRules.label(row.text("name", "balanser", "balancer").ifBlank { path.pathSegments.getOrNull(1).orEmpty() })')
change('args.forEach { (key, value) -> if (value.isNotEmpty()) setQueryParameter(key, value) }','''args.forEach { (key, value) ->
                    if (value.isNotEmpty() && (route.queryParameter(key).isNullOrEmpty() || key == "cub_id"))
                        setQueryParameter(key, value)
                }''')
change('objectMenu.text("method") in setOf("play", "call", "link") -> listOf(objectMenu)','''objectMenu.text("method").lowercase() in setOf("play", "call", "link") -> listOf(objectMenu)
                    objectMenu.rows("data").isEmpty() && objectMenu.rows("results").isEmpty() ->
                        objectMenu.rows("streams").ifEmpty { listOf(objectMenu) }''')
change('val method = row.text("method")','''val method = row.text("method").lowercase().ifBlank {
                        when {
                            row["quality"] is JsonObject || row["qualitys"] is JsonObject ||
                                row.text("stream","file","src").isNotBlank() -> "play"
                            route != null -> "call"
                            row.text("url").isNotBlank() -> "play"
                            else -> ""
                        }
                    }''')
change('if (!series && (type in setOf("season", "episode") || episode != null)) continue','if (!series && (type in setOf("season", "episode") || episode != null && episode != 0)) continue')
change('for (key in listOf("stream", "url"))','for (key in listOf("stream", "url", "file", "src"))')
change('for (value in raw.split(" or ").take(3)) {','''for (value in raw.split(" or ").take(3)) {
                    if (value.isBlank()) continue''')
change('if (row.flag("ads") || row.flag("vast")) return','if (row.text("type").lowercase() in setOf("ad","ads","vast","preroll") || row.flag("ads") || row.flag("vast")) return')
target.write_text(code)

target=base/'SkazRules.kt'
code=target.read_text()
change('"alloha", "allohatv" -> "alloha"','"alloha", "allohatv", "аллоха", "аллохаtv" -> "alloha"')
change('"filmix", "filmixtv", "fxapi" -> "filmix"','"filmix", "filmixtv", "fxapi", "филмикс" -> "filmix"')
target.write_text(code)

# Limit redirects to the media policy already used by the player.
target=base/'SkazHttp.kt'
code=target.read_text()
change('''        when (val response = requestOnce(video.http, url, "*/*", headers) { response ->''','''        inspectTarget(url, headers, 0)

    private suspend fun inspectTarget(url: HttpUrl, headers: Map<String,String>, hops: Int): String? =
        when (val response = requestOnce(video.http, url, "*/*", headers) { response ->''')
change('''            is Reply.Redirect -> null
        }

    private sealed interface Reply''','''            is Reply.Redirect -> if (hops >= 3) null else
                SkazRules.redirect(url, response.location, media = true)?.takeIf { isPublicVideoUrl(it) }?.let { next ->
                    inspectTarget(next, if (next.host == url.host) headers else emptyMap(), hops + 1)
                }
        }

    private sealed interface Reply''')
target.write_text(code)
