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
    version.write_text(edit(edit(version.read_text(), "CURRENT_PROJECT_VERSION=218", "CURRENT_PROJECT_VERSION=221"),
                             "MARKETING_VERSION=1.0.59", "MARKETING_VERSION=1.0.62"))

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

# 62. Resolve aliases before a network query and keep alternate series editions.
import json as json62
bundle = base / 'PcoreTitleIndex.kt'
bundle.write_text(r'''package com.nuvio.capsule

internal object PcoreTitleIndex {
    data class Entry(val kind:String, val id:Int, val imdb:String, val name:String, val year:Int,
                     val kp:String = "", val aka:String = "")
    private val known = listOf(
        Entry("tv",45909,"tt1796154","Папины дочки",2007),
        Entry("tv",234291,"tt28751684","Папины дочки. Новые",2023),
        Entry("tv",234763,"tt28429213","Слово пацана. Кровь на асфальте",2023,"5304403","Слово пацана"),
        Entry("tv",99671,"tt9011124","Триггер",2020,"1100777"),
        Entry("movie",440515,"tt4577456","Новогодняя сказка",1972,"460617")
    )
    fun byId(kind:String,id:Int?) = known.firstOrNull { it.kind == kind && it.id == id }
    fun byImdb(kind:String,imdb:String) = known.firstOrNull { it.kind == kind && it.imdb == imdb }
    private fun near(a:String,b:String):Boolean {
        if (a == b) return true
        if (minOf(a.length,b.length)<4 || kotlin.math.abs(a.length-b.length)>1) return false
        val (s,l) = if (a.length<=b.length) a to b else b to a
        val i = s.indices.firstOrNull { s[it] != l[it] } ?: return true
        return if (s.length!=l.length) s.substring(i)==l.substring(i+1)
            else s.substring(i+1)==l.substring(i+1) ||
                (i+1<s.length && s[i]==l[i+1] && s[i+1]==l[i] && s.substring(i+2)==l.substring(i+2))
    }
    fun rank(query:List<String>, candidate:List<String>):Int {
        if (query.isEmpty() || candidate.size < query.size) return 0
        var errors=0
        for(i in query.indices) {
            if(query[i]==candidate[i]) continue
            if(++errors>1 || !near(query[i],candidate[i])) return 0
        }
        if (errors>0 && query.size==1 && query.first().length<7) return 0
        return (if(query.size==candidate.size) 4 else if(query.size>=2) 2 else 0) - errors
    }
    fun matches(kind:String, raw:String): List<Entry> {
        val words=SearchQueryPlanner.keywords(raw)
        val year=words.lastOrNull()?.toIntOrNull()?.takeIf { it in 1900..2099 }
        val terms=if(year==null) words else words.dropLast(1)
        return known.filter { it.kind==kind && (year==null || it.year==year) &&
            rank(terms,SearchQueryPlanner.keywords(it.name))>0 }
    }
    fun normalize(raw:String):String {
        val words = SearchQueryPlanner.keywords(raw)
        if (words.size < 2) return raw
        for (title in known) for (label in listOf(title.aka,title.name)) {
            if (label.isNotEmpty() && rank(words,SearchQueryPlanner.keywords(label))==3) return label
        }
        return raw
    }
}
''')

# Build a compact title fallback from the existing studio pages, without a live API.
assets62 = next((parent/'assets' for parent in [Path(sys.argv[1])/'androidApp/src/main',Path(sys.argv[1])/'app/src/main']
                 if (parent/'assets/pcore_studios').is_dir()),None)
if assets62:
    rows62={}
    for f in sorted((assets62/'pcore_studios').glob('*/*.jsonl')):
        for line in f.read_text().splitlines():
            row=json62.loads(line)
            k=row.get('media_type')
            title=row.get('name') or row.get('title')
            if not title or k not in ('tv','movie') or row.get('adult') or not row.get('id'): continue
            compact={key:row[key] for key in ('media_type','id','title','name','poster_path','original_name','original_title','release_date','first_air_date','imdb_id','original_language') if row.get(key)}
            rows62[(k,row['id'])]=k+'\t'+title.replace('\t',' ').replace('\n',' ')+'\t'+json62.dumps(compact,ensure_ascii=False,separators=(',',':'))
    (assets62/'pcore_titles.tsv').write_text('\n'.join(rows62.values()))

target=base/'CapsuleSources.kt'
code=target.read_text()
change('val query = filters["search"].orEmpty().trim().take(200)','''val query = PcoreTitleIndex.normalize(filters["search"].orEmpty().trim().take(200))''')
change('private suspend fun catalog(type: String, id: String, args: String): JsonObject {','''private val playbackContext = context.applicationContext
    private fun failure62(reason:String):List<JsonObject> {
        android.os.Handler(android.os.Looper.getMainLooper()).post {
            android.widget.Toast.makeText(playbackContext, reason, android.widget.Toast.LENGTH_LONG).show()
        }
        return emptyList()
    }
    private val localTitles62 by lazy {
        try {
            playbackContext.assets.open("pcore_titles.tsv").bufferedReader().useLines { lines ->
                lines.mapNotNull { line ->
                    val row=line.split('\\t',limit=3)
                    if(row.size==3) Triple(row[0], SearchQueryPlanner.keywords(row[1]), row[2]) else null
                }.toList()
            }
        } catch (_: IOException) { emptyList() }
    }
    private suspend fun search62(type:String,query:String):List<AnimeDto> = supervisorScope {
        val terms = SearchQueryPlanner.keywords(query)
        val remote = async { optional { unifiedTitleSearch(type,query) }.orEmpty() }
        val verified = PcoreTitleIndex.matches(type,query).flatMap { hit ->
            rememberCredit(if(type=="tv") "series" else "movie","tmdb:"+hit.id,hit.imdb,hit.name)
            titleHits(type,listOf(buildJsonObject {
                put("id",hit.id)
                put(if(type=="tv") "name" else "title",hit.name)
                put(if(type=="tv") "first_air_date" else "release_date",hit.year.toString())
                put("imdb_id",hit.imdb)
                put("media_type",type)
                put("adult",false)
            }))
        }
        val offline = withContext(Dispatchers.IO) {
            if (terms.isEmpty() || terms.first().length<2) emptyList() else localTitles62.asSequence()
                .filter { it.first==type && PcoreTitleIndex.rank(terms,it.second)>0 }
                .take(24).mapNotNull { optional { json.decodeFromString(AnimeDto.serializer(),it.third) } }.toList()
        }
        val local = verified + offline
        val hits = if(local.isEmpty()) remote.await() else {
            val fresh=withTimeoutOrNull(2700L) { remote.await() }
            if (fresh==null) remote.cancel()
            fresh.orEmpty()
        }
        val rows=mergeTitleHits(hits + local).sortedByDescending {
            PcoreTitleIndex.rank(terms, SearchQueryPlanner.keywords(it.name))
        }
        cub.remember(rows)
        rows
    }

    private suspend fun catalog(type: String, id: String, args: String): JsonObject {''')
change('query.isNotBlank()) unifiedTitleSearch(sourceType, query)','query.isNotBlank()) search62(sourceType, query)')
change('TmdbImages.url("w342", item.posterPath)?.let { put("poster", it) }','''(TmdbImages.url("w342", item.posterPath) ?: knownImdbId(type,id)?.takeIf(IMDB_TITLE::matches)
            ?.let { "https://images.metahub.space/poster/medium/$it/img" })?.let { put("poster", it) }''')
change('if (withContext(Dispatchers.IO) { secrets.account() } == null) return emptyList()', 'if (withContext(Dispatchers.IO) { secrets.account() } == null) return failure62("P01 · Проверьте вход в аккаунт источника")')
change('val coords = parseVideoId(type, id) ?: return emptyList()','''val coords = parseVideoId(type, id) ?: parseVideoId(type,rawId) ?: return failure62("P02 · Не распознан номер сезона или серии")''')
change('val tmdb = details?.id ?: knownTmdb\n            ?: return emptyList()','''val tmdb = details?.id ?: knownTmdb ?: PcoreTitleIndex.byImdb(tmdbType(type),coords.parent)?.id
            ?: return failure62("P03 · Не найден идентификатор в каталоге")
        val knownEntry = PcoreTitleIndex.byId(tmdbType(type),tmdb)''')
change('title = details?.name.orEmpty(), originalTitle = details?.nativeTitle,','title = details?.name?.takeIf { it.isNotBlank() } ?: knownEntry?.name.orEmpty(), originalTitle = details?.nativeTitle,')
change('imdbId = details?.externalIds?.imdbId?.takeIf(IMDB_TITLE::matches)','imdbId = knownEntry?.imdb ?: details?.externalIds?.imdbId?.takeIf(IMDB_TITLE::matches)')
change('year = details?.date?.take(4)?.toIntOrNull(), originalLanguage = details?.originalLanguage,','year = details?.date?.take(4)?.toIntOrNull() ?: knownEntry?.year, originalLanguage = details?.originalLanguage ?: knownEntry?.let { "ru" },')
change('return optional { online.resolve(identity, kids,','var reason62 = "P09 · Источник не вернул видео"\n        val resolved62 = optional { online.resolve(identity, kids,')
change('PcoreSeasonAffinity.key(id,kids) else null) }.orEmpty().map { stream ->','''PcoreSeasonAffinity.key(id,kids) else null, report = { reason62=it }) }
            ?: return failure62("P10 · Не удалось обработать ответ источника")
        if (resolved62.isEmpty()) return failure62(reason62)
        return resolved62.map { stream ->''')
target.write_text(code)

target=base/'SkazPlayback.kt'
code=target.read_text()
change('seasonKey: String? = null): List<VideoServer> {','seasonKey: String? = null, report: (String) -> Unit = {}): List<VideoServer> {')
change('return if (!isCurrentAccount(account)) emptyList() else servers','''if (servers.isEmpty()) report(request.explainEmpty())
        return if (!isCurrentAccount(account)) emptyList() else servers''')
change('private val denied = AtomicBoolean()', '''private val menusSeen = AtomicBoolean()
        private val playableRow = AtomicBoolean()
        private val httpFailure = java.util.concurrent.atomic.AtomicInteger(0)
        fun explainEmpty():String = when {
            denied.get() -> "P04 · Источник отклонил доступ к аккаунту"
            foundLink.get() -> "P08 · Ссылки получены, но проверка видео не прошла"
            playableRow.get() -> "P07 · Нет подходящей ссылки или качества"
            bridge.get() -> "P06 · Источник требует дополнительное подключение"
            menusSeen.get() && series -> "P12 · Нет совпадения для сезона " + identity.season + ", серии " + identity.episode
            menusSeen.get() -> "P11 · Меню получено без ссылки на фильм"
            httpFailure.get() != 0 -> "P05 · Источник ответил HTTP " + httpFailure.get()
            gotCatalog -> "P13 · Каталог получен, источники не ответили"
            else -> "P14 · Каталог источников не ответил"
        }

        private val denied = AtomicBoolean()''')
change('private val fields = mapOf(','''private val titleInfo = PcoreTitleIndex.byId(identity.tmdbType,identity.tmdbId)
        private val fields = mapOf(''')
change('"imdb_id" to identity.imdbId.orEmpty(),','''"kinopoisk_id" to titleInfo?.kp.orEmpty(),
            "imdb_id" to (identity.imdbId ?: titleInfo?.imdb).orEmpty(),''')
change('val objectMenu = menu as? JsonObject','''menusSeen.set(true)
                val objectMenu = menu as? JsonObject''')
change('''if (objectMenu?.blocked() == true) {
                    denied.set(true)
                    continue
                }''','''if (objectMenu?.blocked() == true) {
                    // A single menu may forbid this video while another provider is playable.
                    if (objectMenu.text("code") == "403" && !objectMenu.flag("accsdb") &&
                        !objectMenu.flag("blocked")) httpFailure.set(403)
                    else denied.set(true)
                    continue
                }''')
change('if (error.status == 401) denied.set(true)','''httpFailure.set(error.status)
                    if (error.status == 401) denied.set(true)''')
change('val type = objectMenu?.text("type").orEmpty()', '''val type = objectMenu?.text("type").orEmpty().lowercase()
                val menuSeason = if (!series) null else
                    SkazRules.coordinate(objectMenu ?: JsonObject(emptyMap()), task.url, season = true)
                        ?: task.season
                if (series && menuSeason != null && menuSeason != identity.season) continue''')
change('objectMenu == null -> emptyList()', '''objectMenu == null -> emptyList()
                    series && objectMenu.rows("episodes").isNotEmpty() -> objectMenu.rows("episodes")
                    series && objectMenu.rows("seasons").isNotEmpty() -> objectMenu.rows("seasons")''')
change('val season = SkazRules.coordinate(row, route, season = true) ?: row.text("id").toIntOrNull().takeIf { type == "season" }','''val season = SkazRules.coordinate(row, route, season = true)
                        ?: row.text("number","id").toIntOrNull()?.takeIf { type in setOf("season","seasons") && it in 1..100 }
                        ?: menuSeason''')
change('val episode = SkazRules.coordinate(row, route, season = false)','''val episode = SkazRules.coordinate(row, route, season = false)
                        ?: row.text("number","id").toIntOrNull()?.takeIf {
                            series && (type in setOf("episode","episodes") || objectMenu?.get("episodes") is JsonArray) && it in 1..500
                        }''')
change('if (method == "play" && matched) addMedia(task.url, row, voice, out)','''if (method == "play" && matched) addMedia(task.url, row, voice, out)
                    if (series && season == identity.season) {
                        for (child in row.rows("episodes").take(500)) {
                            val number = SkazRules.coordinate(child,null,false) ?: child.text("number","id").toIntOrNull()
                            if (number != identity.episode || SkazRules.coordinate(child,null,true)?.let { it != season } == true) continue
                            val label = SkazRules.label(child.text("voice_name","translate").ifBlank { voice })
                            if (kids && SkazRules.adultVoice(label)) continue
                            val sub = SkazRules.route(task.url,child.text("url","stream"))
                            if (sub!=null && queue.size<25) queue += Task(sub, season=season,matched=true,voice=label,file=true)
                            else if (sub==null) addMedia(task.url,child,label,out)
                        }
                    }''')
change('queue += Task(route, season = task.season, matched = task.matched, voice = voice)','queue += Task(route, season = menuSeason, matched = task.matched, voice = voice)')
change('val headers = SkazRules.streamHeaders(row)','''playableRow.set(true)
            val headers = SkazRules.streamHeaders(row)''')
change('for (key in listOf("stream", "url", "file", "src")) {',r'''for (key in listOf("stream", "url", "file", "src")) {
                val raw = row.text(key)
                if (raw.startsWith("[")) {
                    val packed = Regex("""\[([^\]]{1,32})\]\s*([^,\[]+)""")
                    for (match in packed.findAll(raw).take(12)) {
                        add(match.groupValues[2].trim(),match.groupValues[1],match.groupValues[1])
                    }
                    continue
                }''')
target.write_text(code)
