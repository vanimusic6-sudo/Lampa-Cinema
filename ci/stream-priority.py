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
