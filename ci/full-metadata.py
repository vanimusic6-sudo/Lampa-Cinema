from pathlib import Path
import sys
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:100]!r}")
    p.write_text(s.replace(old,new),encoding="utf-8")

# A name lookup independent of the optional TMDB key; validate the person identity before loading credits.
p=base/"WikidataFilmography.kt"
edit(p,"    private suspend fun resolvePerson(personId: Int, name: String): String? {",'''    private val searchedNames = LruCache<String, String>(64)

    suspend fun findActingCredits(name: String): List<FilmCredit> {
        val normalized = normalizedName(name)
        if (normalized.isBlank() || normalized.length > 100) return emptyList()
        val qid = searchedNames.get(normalized) ?: withTimeoutOrNull(5_000) {
            safeCreditsIdentity { resolvePerson(0, name) }
        }?.also { searchedNames.put(normalized, it) } ?: return emptyList()
        return load(0, name, qid).filter { it.role == WikidataCreditRole.ACTING }
    }

    private suspend fun safeCreditsIdentity(block: suspend () -> String?): String? = try {
        block()
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (_: Exception) {
        null
    }

    private suspend fun resolvePerson(personId: Int, name: String): String? {''')

p=base/"CapsuleSources.kt"
edit(p,'        val details = details(type, id, preferCached = type == "movie")','        val details = details(type, id, preferCached = false)')
# Full details and catalog summaries have different lifetimes; a summary never satisfies a detail fetch.
edit(p,"    private suspend fun details(type: String, id: String, preferCached: Boolean = false): AnimeDetailsDto? {",'''    private val fullTitleDetails = android.util.LruCache<Pair<String, Int>, AnimeDetailsDto>(64)

    private suspend fun details(type: String, id: String, preferCached: Boolean = false): AnimeDetailsDto? {''')
edit(p,"        rememberId(type, numeric, imdb)\n        ",'''        rememberId(type, numeric, imdb)
        fullTitleDetails.get(type to numeric)?.let { return it }
        ''')
edit(p,"        return resolved.copy(\n            movieTitle = name.takeIf { type == \"movie\" },","        return resolved.copy(\n            movieTitle = name.takeIf { type == \"movie\" },")
s=p.read_text(encoding="utf-8")
a=s.index("        return resolved.copy(",s.index("private val fullTitleDetails"))
b=s.index("\n        )",a)+len("\n        )")
s=s[:b]+".also { if (it.cast.isNotEmpty()) fullTitleDetails.put(type to numeric, it) }"+s[b:]
# A matching IMDb response must never be skipped just because a catalog summary contains a poster.
a=s.index("        val reserve = async {",s.index("        val article = async",s.index("private suspend fun metadata")))
b=s.index("\n        val seasons = async",a)
s=s[:a]+'''        val reserve = async {
            if (imdb == null) null else Cinemeta.shared.metadata(type, imdb)?.cinemetaDetails(type, id, imdb)
        }'''+s[b:]
p.write_text(s,encoding="utf-8")

# Exact title-linked Wikidata cast; no fuzzy title or actor-name lookup for the film itself.
edit(p,"    private suspend fun metadata(type: String, id: String): JsonObject? = supervisorScope {",'''    private suspend fun publicTitleCast(type: String, id: String, imdb: String?): List<JsonObject> {
        val entity = wikimedia.wikidataTitle(type, imdb, cachedTitleId(type, id)) ?: return emptyList()
        val valid = Regex("Q[1-9][0-9]{0,14}")
        val people = entity.obj("claims")?.rows("P161").orEmpty().filter { it.str("rank") != "deprecated" }
            .mapNotNull { it.obj("mainsnak")?.obj("datavalue")?.obj("value")?.str("id")?.takeIf(valid::matches) }
            .distinct().take(100)
        if (people.isEmpty()) return emptyList()
        val byId = people.chunked(40).flatMap { ids ->
            wikimedia.request("www.wikidata.org", mapOf(
                "action" to "wbgetentities", "ids" to ids.joinToString("|"),
                "props" to "labels|claims", "languages" to "ru|en",
            )).obj("entities").orEmpty().values.filterIsInstance<JsonObject>()
        }.associateBy { it.str("id") }
        return people.mapNotNull { qid ->
            val person = byId[qid] ?: return@mapNotNull null
            val labels = person.obj("labels")
            val name = labels?.obj("en")?.str("value")?.takeIf(String::isNotBlank)
                ?: labels?.obj("ru")?.str("value")?.takeIf(String::isNotBlank) ?: return@mapNotNull null
            buildJsonObject {
                put("name", name)
                person.titleClaims("P4985").singleOrNull()?.toIntOrNull()?.takeIf { it > 0 }?.let { put("tmdbId", it) }
            }
        }
    }

    private fun mergeCastRows(vararg sources: List<JsonObject>): List<JsonObject> {
        val result = mutableListOf<JsonObject>()
        fun personId(row: JsonObject) = row.str("tmdbId").toIntOrNull()?.takeIf { it > 0 }
        fun personName(row: JsonObject) = row.str("name").trim().lowercase()
        val rows: List<JsonObject> = sources.flatMap { source -> source }
        for (row: JsonObject in rows) {
            if (personName(row).isBlank()) continue
            val id = personId(row)
            val index = result.indexOfFirst { existing ->
                val oldId = personId(existing)
                if (oldId != null && id != null) oldId == id else personName(existing) == personName(row)
            }
            if (index < 0) result.add(row) else {
                val previous = result[index]
                val merged = previous.toMutableMap()
                for ((key, value) in row) {
                    if (key !in merged || previous.str(key).isBlank()) merged[key] = value
                }
                result[index] = JsonObject(merged)
            }
        }
        return result.take(180)
    }

    private suspend fun metadata(type: String, id: String): JsonObject? = supervisorScope {''')
# Enrich both branches, even if only IMDb identity exists.
edit(p,'            combined["imdb_id"] = JsonPrimitive(imdb)','''            combined["imdb_id"] = JsonPrimitive(imdb)
            val existingPeople = (combined["app_extras"] as? JsonObject)?.rows("cast").orEmpty()
            if (existingPeople.size < 8) {
                val extra = withTimeoutOrNull(4_000) { optional { publicTitleCast(type, id, imdb) } }.orEmpty()
                val people = mergeCastRows(existingPeople, extra)
                if (people.isNotEmpty()) {
                    val extras = (combined["app_extras"] as? JsonObject).orEmpty().toMutableMap()
                    extras["cast"] = JsonArray(people)
                    combined["app_extras"] = JsonObject(extras)
                    combined["cast"] = JsonArray(people.map { JsonPrimitive(it.str("name")) })
                }
            }''')
s=p.read_text(encoding="utf-8")
a=s.index("        val cast = details.titleCast()",s.index("private suspend fun metadata"))
b=s.index("        val expanded = article.await()",a)
role="role" if mobile else "character"
s=s[:a]+'''        val cast = details.titleCast().map { person ->
            buildJsonObject {
                put("name", person.name)
                person.'''+role+'''?.let { put("character", it) }
                person.photo?.let { put("photo", it) }
                person.tmdbId?.let { put("tmdbId", it) }
            }
        }
        val backupPeople = backup.obj("app_extras")?.rows("cast").orEmpty()
        val fallbackPeople = fallback.obj("app_extras")?.rows("cast").orEmpty()
        val preliminary = mergeCastRows(cast, backupPeople, fallbackPeople)
        val public = if (preliminary.size < 8) withTimeoutOrNull(4_000) {
            optional { publicTitleCast(type, id, imdb) }
        }.orEmpty() else emptyList()
        val namesOnly = (backup["cast"] as? JsonArray).orEmpty().filterIsInstance<JsonPrimitive>()
            .filter { it.isString && it.content.isNotBlank() }.map { name -> buildJsonObject { put("name", name) } }
        val people = mergeCastRows(preliminary, public, namesOnly)
        if (people.isNotEmpty()) {
            val extras = backup.obj("app_extras").orEmpty().toMutableMap()
            fallback.obj("app_extras")?.forEach { (key, value) -> if (key !in extras) extras[key] = value }
            extras["cast"] = JsonArray(people)
            base["app_extras"] = JsonObject(extras)
            base["cast"] = JsonArray(people.map { JsonPrimitive(it.str("name")) })
        }
'''+s[b:]
p.write_text(s,encoding="utf-8")

# Search by person independently from title search, retaining IMDb-only films.
edit(p,'        val items = if (id == "cub-search" && query.isNotBlank()) unifiedTitleSearch(sourceType, query) else optional {','''        val (items, actorWorks) = supervisorScope {
        val actor = async {
            if (id != "cub-search" || query.isBlank()) return@async emptyList<FilmCredit>()
            val terms = SearchQueryPlanner.keywords(query)
            if (terms.size !in 2..5 || terms.any { term -> term.any(Char::isDigit) }) return@async emptyList<FilmCredit>()
            withTimeoutOrNull(4_000) {
                optional { WikidataFilmography.findActingCredits(terms.joinToString(" ")) }
            }.orEmpty().filter { it.type == type }
        }
        val items = if (id == "cub-search" && query.isNotBlank()) unifiedTitleSearch(sourceType, query) else optional {''')
s=p.read_text(encoding="utf-8")
a=s.index("        val decorated = withTimeoutOrNull(2_000) { cub.withRegionalArtwork(items) }")
s=s[:a]+'''        val strongTitleMatch = id == "cub-search" && items.any {
            SearchQueryPlanner.words(it.name) == SearchQueryPlanner.keywords(query)
        }
        if (strongTitleMatch) actor.cancel()
        val credits = if (strongTitleMatch) emptyList() else try {
            withTimeoutOrNull(if (items.isEmpty()) 4_000L else 450L) { actor.await() } ?: run {
                actor.cancel()
                emptyList()
            }
        } catch (cancelled: CancellationException) {
            if (!kotlinx.coroutines.currentCoroutineContext().isActive) throw cancelled
            actor.cancel()
            emptyList()
        } catch (_: Exception) {
            actor.cancel()
            emptyList()
        }
        items to credits
        }
        val actorRows = actorWorks.distinctBy { it.imdbId }.take(100).map { credit ->
            rememberCredit(type, credit.mediaId, credit.imdbId, credit.name)
            buildJsonObject {
                put("id", credit.mediaId)
                put("type", type)
                put("name", credit.name)
                put("imdb_id", credit.imdbId)
                credit.year?.let { put("releaseInfo", it) }
                put("poster", credit.poster)
            }
        }
'''+s[a:]
# When a verified actor is found, don't mix unrelated single-word title matches into their results.
s=s.replace("cub.withRegionalArtwork(items) } ?: items","cub.withRegionalArtwork(items) } ?: items",1)
if mobile:
    old='''        return jsonList("metas", decorated.map { item ->
            preview(type, "tmdb:$'''+"{item.id}"+'''", item.asCatalogSummary())
        })'''
    new='''        val titleRows = decorated.map { item ->
            preview(type, "tmdb:$'''+"{item.id}"+'''", item.asCatalogSummary())
        }
        return jsonList("metas", if (actorRows.isNotEmpty()) actorRows else titleRows)'''
else:
    old='''        val payload = jsonList("metas", decorated.map { item ->
            preview(type, "tmdb:$'''+"{item.id}"+'''", item.asCatalogSummary())
        })'''
    new='''        val titleRows = decorated.map { item ->
            preview(type, "tmdb:$'''+"{item.id}"+'''", item.asCatalogSummary())
        }
        val payload = jsonList("metas", if (actorRows.isNotEmpty()) actorRows else titleRows)'''
if s.count(old)!=1: raise RuntimeError("Search presentation anchor")
s=s.replace(old,new)
if "import kotlinx.coroutines.isActive\n" not in s:
    s=s.replace("import kotlinx.coroutines.CancellationException\n","import kotlinx.coroutines.CancellationException\nimport kotlinx.coroutines.isActive\n")
p.write_text(s,encoding="utf-8")

# A person hero scrolls naturally; do not scale/fade the entire header twice in a lazy list.
if mobile:
    p=ui/"features/details/PersonDetailScreen.kt"
    edit(p,'''            .graphicsLayer {
                val progress = collapseProgress()
                val scale = 1f - progress * 0.12f
                scaleX = scale
                scaleY = scale
                alpha = 1f - progress * 0.35f
                translationY = -(progress * 24.dp.toPx())
            },''','''            ,'''.strip())
    # Keep shared-element transition but only apply parallax to the photo itself.
    edit(p,'''                .then(avatarSharedElementModifier)
                .size(140.dp)''','''                .then(avatarSharedElementModifier)
                .graphicsLayer {
                    val p = collapseProgress().coerceIn(0f, 1f)
                    val smooth = p * p * (3f - 2f * p)
                    scaleX = 1f - 0.08f * smooth
                    scaleY = scaleX
                    alpha = 1f - 0.25f * smooth
                    translationY = 12.dp.toPx() * smooth
                }
                .size(140.dp)''')
    p=root/"iosApp/Configuration/Version.xcconfig"
    edit(p,"CURRENT_PROJECT_VERSION=178","CURRENT_PROJECT_VERSION=179")
    edit(p,"MARKETING_VERSION=1.0.19","MARKETING_VERSION=1.0.20")
else:
    p=root/"app/build.gradle.kts"
    edit(p,"versionCode = 1096","versionCode = 1097")
    edit(p,'versionName = "1.1.16"','versionName = "1.1.17"')
print("Exact-identity full metadata, independent actor search and portrait motion applied")
