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
s=s[:a]+'''                // Resolve each advertised path once. A late primary may arrive
                // even while we are waiting for a reserve on a pending catalog.
                val tried = mutableSetOf<Source>()
                fun available(primary: Boolean) = sources.values.filter {
                    SkazRules.isPrimary(it.family) == primary && it !in tried
                }.sortedBy { SkazRules.priority(it.family, series) }

                if (available(true).isEmpty() && pending) {
                    poll(if (sources.isEmpty()) 4_500L else 1_400L) {
                        available(true).isNotEmpty()
                    }
                }
                var pollsLeft = 2
                while (!denied.get()) {
                    val primary = available(true)
                    val batch = primary.ifEmpty { available(false) }
                    if (batch.isEmpty()) {
                        if (!pending || pollsLeft-- <= 0) break
                        poll(1_800L) { sources.values.any { it !in tried } }
                        continue
                    }
                    tried.addAll(batch)
                    val videos = if (preferResolution) highestQuality(origin, batch)
                        else trySources(origin, batch)
                    if (denied.get()) return emptyList()
                    if (videos.isNotEmpty()) return videos
                    // A ready reserve should not wait through another polling window.
                }
                if (denied.get()) return emptyList()'''+s[b:]
s=s.replace('                val attempted = mutableSetOf<Source>()\n','')
# Candidates are already sorted by voice and height. Once a batch
# succeeds, subsequent batches cannot improve its first playable entry
# unless the earlier, higher-ranked probes failed.
s=edit(s, "                for (batch in ranked.chunked(4)) {", """                for (batch in ranked.chunked(4)) {
                    if (!allSources && manualResults.isNotEmpty()) {
                        val best = orderAutomatic(manualResults).first()
                        val next = batch.first()
                        if (next.voiceRank > best.voiceOrder() ||
                            (next.voiceRank == best.voiceOrder() && next.quality.selectionRank() <= best.rank())) break
                    }""")
s=edit(s, "PcoreCompletionRace.collectUntilDeadline(sources,22_000L,4,",
          "PcoreCompletionRace.collectUntilDeadline(sources,12_000L,4,")
s=edit(s, "entries.any { it.voiceOrder() == 50 && it.rank() >= targetRank } -> 1250L", """entries.any { it.voiceOrder() <= 6 && it.rank() >= targetRank } -> 650L
                        entries.any { it.voiceOrder() <= 7 } -> 1_450L
                        entries.any { it.voiceOrder() == 50 && it.rank() >= targetRank } -> 1_750L""")
p.write_text(s)
for p in root.rglob('SkazRulesTest.kt'):
    t=p.read_text()
    t=t.replace('listOf("alloha", "hdrezka", "mirkinoz", "filmix", "vibix"), sources.sortedBy','listOf("alloha", "hdrezka", "filmix", "vibix", "mirkinoz"), sources.sortedBy')
    t=t.replace('listOf("alloha", "hdrezka", "vibix", "filmix", "mirkinoz"), sources.sortedBy','listOf("alloha", "hdrezka", "filmix", "vibix", "mirkinoz"), sources.sortedBy')
    p.write_text(t)

# Apply the detail and search changes after both variants have the native providers.
import subprocess
changes = Path(__file__).with_name("details.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)
changes = Path(__file__).with_name("trailer38.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)

# Keep the post-generation UI, loading and transport changes versioned together.
changes = Path(__file__).with_name("pcore39.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)
changes = Path(__file__).with_name("pcore40.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)
changes = Path(__file__).with_name("pcore41.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)
changes = Path(__file__).with_name("pcore42.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)
changes = Path(__file__).with_name("pcore43.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)
changes = Path(__file__).with_name("pcore44.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)
import zipfile
for part in range(2):
    with zipfile.ZipFile(Path(__file__).with_name(f"art44-{part}.zip")) as bundle:
        bundle.extractall(root)
subprocess.run([sys.executable, str(Path(__file__).with_name("security45.py")), str(root)], check=True)
changes = Path(__file__).with_name("pcore46.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)
changes = Path(__file__).with_name("pcore47.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)

# The same square master supplies legacy, round and adaptive launchers.
import shutil
changes = Path(__file__).with_name("pcore48.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)
res = root / "composeApp/src/androidMain/res"
for folder in res.glob("mipmap-*"):
    for name in ("ic_launcher.webp", "ic_launcher_round.webp", "ic_launcher_foreground.webp"):
        target = folder / name
        if target.exists():
            shutil.copyfile(changes.with_name("pcore_mark.webp"), target)

changes = Path(__file__).with_name("pcore49.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)

changes = Path(__file__).with_name("pcore50.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)

changes = Path(__file__).with_name("pcore51.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)
subprocess.run([sys.executable, str(changes.with_name("brand51.py")), str(root)],check=True)

changes = Path(__file__).with_name("pcore52.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)

# Match the pre-53 manual polling interval expected by the historical patch.
if mobile:
    playback = base / "SkazPlayback.kt"
    code = playback.read_text()
    if "poll(2_000) { false }" in code:
        playback.write_text(edit(code, "poll(2_000) { false }", "poll(4_000) { false }"))
changes = Path(__file__).with_name("pcore53.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=root, check=True)

import zipfile
with zipfile.ZipFile(Path(__file__).with_name("avatars56.zip")) as art:
    for i in range(16):
        name = f"p{i:02d}.webp"
        (Path(sys.argv[1]) / "androidApp/src/main/assets/pcore_avatars" / name).write_bytes(art.read(name))

import hashlib, io
changes = Path(__file__).with_name("pcore57.patch").resolve()
subprocess.run(["patch", "--batch", "--fuzz=0", "--forward", "-p1", "-i", str(changes)], cwd=Path(sys.argv[1]), check=True)
payload = b"".join(changes.with_name(f"catalog57.zip.part{i:02d}").read_bytes() for i in range(6))
if hashlib.sha256(payload).hexdigest() != "89f91bba4251110c8f077340ba38579c337a7fd51a424637fd6c9cca93a814d3":
    raise RuntimeError("Incomplete Pcore studio assets")
with zipfile.ZipFile(io.BytesIO(payload)) as art:
    for asset in art.namelist():
        if not asset.startswith(("pcore_shelves/", "pcore_studios/")) or ".." in asset:
            raise ValueError("Unexpected studio asset")
        art.extract(asset, Path(sys.argv[1]) / "androidApp/src/main/assets")

payload = b"".join(changes.with_name(f"banners58.zip.part{i:02d}").read_bytes() for i in range(2))
if hashlib.sha256(payload).hexdigest() != "1a6e79eefb585139313331d00b131bae0b876941f1b2151e26f074006db8924a":
    raise RuntimeError("Incomplete Pcore banner assets")
assets = Path(sys.argv[1]) / "androidApp/src/main/assets"
with zipfile.ZipFile(io.BytesIO(payload)) as art:
    for asset in art.namelist():
        if not asset.startswith("pcore_shelves/") or ".." in asset:
            raise ValueError(asset)
        art.extract(asset, assets)
shelves = assets / "pcore_shelves"
if len(list(shelves.glob("*.webp"))) != 40 or any(not (shelves / "preview" / p.name).is_file() for p in shelves.glob("*.webp")):
    raise RuntimeError("Incomplete shelf previews")

payload = b"".join(changes.with_name(f"studios59.zip.part{i:02d}").read_bytes() for i in range(2))
if hashlib.sha256(payload).hexdigest() != "2b054087eceffa8c9c55c74174b9852613b3fc8072cab63b0517495bf559dc35":
    raise RuntimeError("Incomplete studio catalogue")
with zipfile.ZipFile(io.BytesIO(payload)) as expansion:
    for asset in expansion.namelist():
        if not asset.startswith("pcore_studios/") or ".." in asset:
            raise ValueError(asset)
        expansion.extract(asset, assets)
if sum(len(p.read_bytes().splitlines()) for p in (assets / "pcore_studios").glob("*/*.jsonl")) != 8421:
    raise RuntimeError("Studio catalogue page count mismatch")

# Mobile playback and title discovery, after applying the historical patches.
if mobile:
    p = base / "SkazPlayback.kt"
    s = edit(p.read_text(), '''                    if (!downloadOnly && url.encodedPath.substringAfterLast('.').lowercase() in
                        setOf("mkv", "avi", "mov", "mp4", "webm")) continue
''', '')
    s = edit(s, 'else it.equals("application/x-mpegURL", true) || it.equals("application/dash+xml", true) ||',
             'else it.startsWith("video/", true) || it.equals("application/x-mpegURL", true) || it.equals("application/dash+xml", true) ||')
    # A primary listing is not proof that it has a working URL.
    s = edit(s, 'denied.get() || SkazRules.hasPrimary(sources.keys,series)',
             'denied.get() || listOf("alloha","filmix","hdrezka","kinopub").all { it in sources }')
    s = edit(s, 'poll(1_650) { SkazRules.hasPrimary(sources.keys, series) }',
             'poll(3_500) { denied.get() }')
    p.write_text(s)

    p = base / "CapsuleSources.kt"
    s = edit(p.read_text(), 'val knownExact = localMatches.any(::exact)', '''val titleWords = SearchQueryPlanner.words(clean)
        fun titleTier(item: AnimeDto): Int = listOfNotNull(item.name, item.originalName, item.originalTitle).maxOfOrNull {
            val candidate = SearchQueryPlanner.words(it)
            when {
                titleWords.isEmpty() -> 0
                candidate == titleWords -> 2
                titleWords.size >= 2 && candidate.take(titleWords.size) == titleWords -> 1
                else -> 0
            }
        } ?: 0
        val knownExact = localMatches.any { titleTier(it) == 2 }''')
    s = edit(s, 'if (hits.any(::exact)) 95L else null', 'if (hits.any { titleTier(it) == 2 }) 450L else null')
    s = edit(s, 'val fullMatch = direct.any(::exact) || freeGuy',
             'val fullMatch = direct.any { titleTier(it) > 0 } || (type == "movie" && freeGuy)')
    s = edit(s, 'val fallback = if (!fullMatch && keywords.isNotEmpty() && extended.isEmpty())',
             'val fallback = if (!fullMatch && keywords.isNotEmpty())')
    s = edit(s, 'if (fullMatch) null else withTimeoutOrNull(350L)',
             'if (direct.any { titleTier(it) == 2 }) null else withTimeoutOrNull(if (fullMatch) 500L else 1800L)')
    s = edit(s, 'compareByDescending<Pair<Int, AnimeDto>> { it.first }',
             'compareByDescending<Pair<Int, AnimeDto>> { titleTier(it.second) }.thenByDescending { it.first }')
    p.write_text(s)
    version = root / "iosApp/Configuration/Version.xcconfig"
    version.write_text(edit(edit(version.read_text(), "CURRENT_PROJECT_VERSION=218", "CURRENT_PROJECT_VERSION=220"),
                             "MARKETING_VERSION=1.0.59", "MARKETING_VERSION=1.0.61"))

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
change('if (knownExact) 580L else 3_300L','if (knownExact) 900L else 4_650L')
change('if (ranked.isNotEmpty()) titleSearchCache.put','if (ranked.any { titleTier(it) > 0 }) titleSearchCache.put')
change('val clean = if (freeGuy) "Главный герой" else query.trim().take(180)',r'''val clean = if (freeGuy) "Главный герой" else query.trim().take(180).replace(Regex("""\s+"""), " ")''')
change('imdbId = details?.externalIds?.imdbId ?: coords.parent.takeIf(IMDB_TITLE::matches),','''imdbId = details?.externalIds?.imdbId?.takeIf(IMDB_TITLE::matches)
                ?: knownImdbId(type, coords.parent)?.takeIf(IMDB_TITLE::matches)
                ?: knownImdbId(type, "tmdb:$tmdb")?.takeIf(IMDB_TITLE::matches),''')
change('if (knownTmdb == null) 3_500 else 130','if (knownTmdb == null) 3_500 else 950')
target.write_text(code)

target=base/'SkazPlayback.kt'
code=target.read_text()
change('val rawFamily = SkazRules.family(row.text("balanser").ifBlank { name })','''val rawFamily = sequenceOf(row.text("balanser","balancer"), name, path.pathSegments.getOrNull(1).orEmpty())
                            .map { SkazRules.family(it) }
                            .firstOrNull { SkazRules.allowed(it) || it in setOf("kpuapi","kinopubtv","kinopubapi","kinopabtv") } ?: continue''')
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
change('if (row.flag("ads") || row.flag("vast")) {','if (row.text("type").lowercase() in setOf("ad","ads","vast","preroll") || row.flag("ads") || row.flag("vast")) {')
target.write_text(code)

target=base/'SkazRules.kt'
code=target.read_text()
change('"alloha", "allohatv" -> "alloha"','"alloha", "allohatv", "аллоха", "аллохаtv" -> "alloha"')
change('"filmix", "filmixtv", "fxapi" -> "filmix"','"filmix", "filmixtv", "fxapi", "филмикс" -> "filmix"')
target.write_text(code)

# Limit redirects to the media policy already used by the player.
target=base/'SkazHttp.kt'
code=target.read_text()
change('''        when (val response = requestOnce(video.http, url, "*/*", headers) { response ->''','''        inspectTarget(url, headers, onAd, 0)

    private suspend fun inspectTarget(url: HttpUrl, headers: Map<String,String>, onAd: () -> Unit, hops: Int): String? =
        when (val response = requestOnce(video.http, url, "*/*", headers) { response ->''')
change('''            is Reply.Redirect -> null
        }

    private sealed interface Reply''','''            is Reply.Redirect -> if (hops >= 3) null else
                SkazRules.redirect(url, response.location, media = true)?.takeIf { isPublicVideoUrl(it) }?.let { next ->
                    inspectTarget(next, if (next.host == url.host) headers else emptyMap(), onAd, hops + 1)
                }
        }

    private sealed interface Reply''')
target.write_text(code)
