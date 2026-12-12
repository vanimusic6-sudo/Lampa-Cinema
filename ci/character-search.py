from pathlib import Path
import sys
root=Path(sys.argv[1]); kind=sys.argv[2]; mobile=kind=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
def edit(p,old,new):
    s=p.read_text(encoding="utf-8")
    n=s.count(old)
    if n!=1: raise RuntimeError(f"{p}: expected one anchor; got {n}: {old[:100]}")
    p.write_text(s.replace(old,new,1),encoding="utf-8")
p=base/"CapsuleSources.kt"
if not mobile:
    edit(p,'        val items = optional {\n            when {','        val items = if (id == "cub-search" && query.isNotBlank()) unifiedTitleSearch(sourceType, query) else optional {\n            when {')
    edit(p,'    private suspend fun tmdb(path: String, params: Map<String, String>): JsonObject? {','''    private fun searchWords(value: String): List<String> =
        value.lowercase().replace('ё', 'е').split(Regex("[^\\\\p{L}\\\\p{N}]+"))
            .filter { it.length >= 2 }.take(12)

    private fun mergeTitleHits(items: List<AnimeDto>): List<AnimeDto> {
        val result = linkedMapOf<Int, AnimeDto>()
        for (item in items) {
            val old = result[item.id]
            result[item.id] = if (old == null) item else old.copy(
                movieTitle = preferRussianText(old.movieTitle, item.movieTitle),
                tvName = preferRussianText(old.tvName, item.tvName),
                overview = preferRussianText(old.overview, item.overview),
                posterPath = old.posterPath?.takeIf(String::isNotBlank) ?: item.posterPath,
                backdropPath = old.backdropPath?.takeIf(String::isNotBlank) ?: item.backdropPath,
                imdbId = old.imdbId ?: item.imdbId,
                popularity = maxOf(old.popularity ?: 0.0, item.popularity ?: 0.0),
                genreIds = old.genreIds ?: item.genreIds,
            )
        }
        return result.values.toList()
    }

    private fun titleHits(type: String, rows: List<JsonObject>): List<AnimeDto> = rows.mapNotNull { row ->
        optional { json.decodeFromJsonElement(AnimeDto.serializer(), row) }
            ?.takeIf { it.id > 0 && it.adult != true && it.name.isNotBlank() }
            ?.copy(mediaType = type)
    }

    private val searchLimiter = Semaphore(4)
    private data class SearchCache(val items: List<AnimeDto>, val time: Long)
    private val titleSearchCache = android.util.LruCache<Pair<String, String>, SearchCache>(48)

    private suspend fun unifiedTitleSearch(type: String, query: String): List<AnimeDto> = supervisorScope {
        val words = searchWords(query)
        val key = type to words.joinToString(" ")
        titleSearchCache.get(key)?.takeIf { android.os.SystemClock.elapsedRealtime() - it.time < 90_000L }
            ?.let { return@supervisorScope it.items }
        val clean = query.trim().take(180)
        val directCub = async {
            searchLimiter.withPermit { withTimeoutOrNull(3_300) { optional { cub.search(type, clean, 1) } }.orEmpty() }
        }
        val directTmdb = async {
            searchLimiter.withPermit { withTimeoutOrNull(3_000) {
                titleHits(type, tmdb("search/$type", mapOf("query" to clean))?.rows("results").orEmpty())
            }.orEmpty() }
        }
        val genres = mapOf(
            "комедия" to 35, "комедии" to 35, "comedy" to 35, "драма" to 18, "драмы" to 18, "drama" to 18,
            "ужасы" to 27, "horror" to 27, "триллер" to 53, "триллеры" to 53,
            "боевик" to 28, "боевики" to 28, "action" to 28, "мультфильмы" to 16, "аниме" to 16,
            "фантастика" to 878, "фэнтези" to 14, "детектив" to 9648, "детективы" to 9648,
            "криминал" to 80, "приключения" to 12, "семейные" to 10751, "мелодрамы" to 10749
        )
        val stop = setOf("фильм","фильмы","кино","сериал","сериалы","смотреть","найти","про","это","the","movie","series","film","все")
        val keywords = words.filterNot { it in stop }.distinct()
        val genre = keywords.singleOrNull()?.let(genres::get)?.let { value ->
            if (type == "tv") when (value) { 28,12 -> 10759; 878,14 -> 10765; 27,53 -> null; else -> value }
            else value
        }
        val personOrGenre = async {
            searchLimiter.withPermit {
                withTimeoutOrNull(3_600) {
                    if (genre != null) {
                        val fromTmdb = titleHits(type, tmdb("discover/$type", mapOf("with_genres" to genre.toString(), "sort_by" to "popularity.desc"))?.rows("results").orEmpty())
                        mergeTitleHits(fromTmdb + optional { cub.genre(type, genre, 1) }.orEmpty())
                    } else if (keywords.size in 2..5) {
                        val persons = tmdb("search/person", mapOf("query" to keywords.joinToString(" ")))?.rows("results").orEmpty()
                        val matched = persons.firstOrNull { person ->
                            person.str("adult") != "true" && listOf(person.str("name"), person.str("original_name")).any { label ->
                                val names = searchWords(label)
                                keywords.all { term -> names.any { it == term } }
                            }
                        }
                        val pid = matched?.str("id")?.toIntOrNull()?.takeIf { it > 0 }
                        val knownFor = matched?.rows("known_for").orEmpty()
                        val credits = pid?.let { tmdb("person/$it/combined_credits", emptyMap())?.rows("cast") }.orEmpty()
                        titleHits(type, (credits + knownFor).filter { it.str("media_type") == type })
                    } else emptyList()
                }.orEmpty()
            }
        }
        val direct = mergeTitleHits(directCub.await() + directTmdb.await())
        val extended = personOrGenre.await()
        val fallback = if (direct.isEmpty() && extended.isEmpty() && keywords.isNotEmpty()) {
            val candidates = (listOf(keywords.joinToString(" ")) + keywords.sortedByDescending { it.length }.filter { it.length >= 3 })
                .filter { it != clean.lowercase() }.distinct().take(3)
            candidates.map { term -> async {
                searchLimiter.withPermit {
                    withTimeoutOrNull(2_300) {
                        titleHits(type, tmdb("search/$type", mapOf("query" to term))?.rows("results").orEmpty())
                    }.orEmpty()
                }
            } }.flatMap { it.await() }.filter { hit ->
                val names = searchWords(listOf(hit.name, hit.originalName, hit.originalTitle).filterNotNull().joinToString(" "))
                keywords.any { term -> names.any { it == term || term.length >= 4 && it.startsWith(term) } }
            }
        } else emptyList()
        val combined = mergeTitleHits(direct + extended + fallback)
        val ranked = combined.sortedWith(compareByDescending<AnimeDto> { item ->
            val names = searchWords(listOf(item.name, item.originalName, item.originalTitle).filterNotNull().joinToString(" "))
            val exact = searchWords(item.name) == words
            (if (exact) 100 else 0) + keywords.count { token -> names.any { it == token || token.length >= 4 && it.startsWith(token) } } * 5
        }.thenByDescending { it.popularity ?: 0.0 }).take(100)
        cub.remember(ranked)
        titleSearchCache.put(key, SearchCache(ranked, android.os.SystemClock.elapsedRealtime()))
        ranked
    }

    private suspend fun tmdb(path: String, params: Map<String, String>): JsonObject? {''')
edit(p,'''    private val searchLimiter = Semaphore(4)''','''    private data class CharacterTitle(val item: AnimeDto, val roles: List<String>)
    private val characterIndex = android.util.LruCache<Pair<String, Int>, CharacterTitle>(256)

    private fun rememberSearchCharacters(type: String, details: AnimeDetailsDto) {
        val roles = details.cast.asSequence().flatMap { member ->
            sequenceOf(member.character, member.role) + member.roles.orEmpty().asSequence().map { it.character }
        }.filterNotNull().map(String::trim).filter(String::isNotBlank).distinct().take(180).toList()
        if (roles.isNotEmpty()) characterIndex.put(tmdbType(type) to details.id,
            CharacterTitle(details.toAnimeDto(tmdbType(type)), roles))
    }

    private fun localCharacterHits(type: String, query: List<String>): List<AnimeDto> {
        if (query.isEmpty()) return emptyList()
        return characterIndex.snapshot().asSequence().filter { it.key.first == type }.map { it.value }
            .filter { entry -> entry.roles.any { role ->
                val names = searchWords(role)
                query.all { word -> names.any { it == word || word.length >= 4 && it.startsWith(word) } }
            } }.map { it.item }.take(30).toList()
    }

    private suspend fun characterKeywordHits(type: String, terms: List<String>): List<AnimeDto> {
        if (terms.isEmpty() || terms.size > 5) return emptyList()
        val keywords = tmdb("search/keyword", mapOf("query" to terms.joinToString(" ")))?.rows("results").orEmpty()
        val ids = keywords.filter { row -> searchWords(row.str("name")) == terms }
            .mapNotNull { it.str("id").toIntOrNull()?.takeIf { id -> id > 0 } }.distinct().take(2)
        if (ids.isEmpty()) return emptyList()
        return titleHits(type, tmdb("discover/$type", mapOf(
            "with_keywords" to ids.joinToString("|"), "sort_by" to "popularity.desc",
        ))?.rows("results").orEmpty())
    }

    private val searchLimiter = Semaphore(4)''')
edit(p,'''        val members = details.titleCast()
        if (members.isNotEmpty()) titleCredits.put(type to details.id, members)''','''        val members = details.titleCast()
        if (members.isNotEmpty()) titleCredits.put(type to details.id, members)
        rememberSearchCharacters(type, details)''')
edit(p,'''        val extended = personOrGenre.await()
        val fallback = if (direct.isEmpty() && extended.isEmpty() && keywords.isNotEmpty()) {''','''        val local = localCharacterHits(type, keywords)
        val people = personOrGenre.await()
        val keywordTitles = if (direct.isEmpty() && people.isEmpty() && local.isEmpty()) {
            searchLimiter.withPermit { withTimeoutOrNull(2_000) {
                characterKeywordHits(type, keywords)
            }.orEmpty() }
        } else emptyList()
        val extended = mergeTitleHits(people + local + keywordTitles)
        val fallback = if (direct.isEmpty() && extended.isEmpty() && keywords.isNotEmpty()) {''')
# Never hold up search for the full cache TTL after a failed network query.
edit(p,'''        titleSearchCache.put(key, SearchCache(ranked, android.os.SystemClock.elapsedRealtime()))''','''        if (ranked.isNotEmpty()) titleSearchCache.put(key, SearchCache(ranked, android.os.SystemClock.elapsedRealtime()))''')
print("Search parity and bounded character metadata lookup applied:",kind)
