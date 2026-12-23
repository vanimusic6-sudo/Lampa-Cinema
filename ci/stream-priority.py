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
s=edit(s,'val fast = fromSeason()','val fast: List<VideoServer>? = null // Recheck primary providers for every episode.')
a=s.index('                if (!SkazRules.hasPrimary(sources.keys, series))'); b=s.index('\n            }\n            return emptyList()',a)
s=s[:a]+'''                // Resolve primary providers before considering any reserve.
                poll(7_800) { false }
                if (denied.get()) return emptyList()
                val primary = sources.entries.filter { SkazRules.isPrimary(it.key) }
                    .sortedBy { SkazRules.priority(it.key, series) }.map { it.value }
                val mainVideos = collectTier(origin, primary)
                if (denied.get()) return emptyList()
                if (mainVideos.isNotEmpty()) return mainVideos
                // Polling has already been bounded; a stale pending flag must not block fallback.
                val reserve = sources.entries.filterNot { SkazRules.isPrimary(it.key) }
                    .sortedBy { SkazRules.priority(it.key, series) }.map { it.value }
                val reserveVideos = collectTier(origin, reserve)
                if (denied.get()) return emptyList()
                if (reserveVideos.isNotEmpty()) return reserveVideos'''+s[b:]
a=s.index('        private suspend fun trySources('); b=s.index('        private fun VideoServer?.rank()',a)
s=s[:a]+'''        private val providerFamilies = java.util.concurrent.ConcurrentHashMap<String,String>()

        private suspend fun collectTier(origin: HttpUrl, sources: List<Source>): List<VideoServer> {
            if (sources.isEmpty()) return emptyList()
            val found = PcoreCompletionRace.collectUntilDeadline(sources, 22_000L, 4) { source ->
                if (denied.get()) emptyList() else (try { sourceVideos(origin, source, 8_200L) } catch (e: kotlinx.coroutines.CancellationException) { throw e } catch (e: Exception) { emptyList() }).also { videos ->
                    videos.forEach { providerFamilies[it.id] = source.family }
                }
            }
            if (denied.get() || found.isEmpty()) return emptyList()
            val bestRank = found.maxOf { it.quality.selectionRank() }
            val alloha = found.filter { providerFamilies[it.id] == "alloha" &&
                it.voiceOrder() < 90 && it.quality.selectionRank() >= bestRank - 1 }
            val chosen = if (alloha.isNotEmpty()) alloha else found
            val winner = orderAutomatic(chosen).first()
            return chosen.filter { providerFamilies[it.id] == providerFamilies[winner.id] }
        }

'''+s[b:]
s=edit(s,'pcoreVoiceRanks[serverId(source,video)] = video.voiceRank','pcoreVoiceRanks[serverId(source,video)] = if (source.family == "alloha" && video.voiceRank == 50) 7 else video.voiceRank')
s=s.replace('                val attempted = mutableSetOf<Source>()\n','')
p.write_text(s)
for p in root.rglob('SkazRulesTest.kt'):
    t=p.read_text()
    t=t.replace('listOf("alloha", "hdrezka", "mirkinoz", "filmix", "vibix"), sources.sortedBy','listOf("alloha", "hdrezka", "filmix", "vibix", "mirkinoz"), sources.sortedBy')
    t=t.replace('listOf("alloha", "hdrezka", "vibix", "filmix", "mirkinoz"), sources.sortedBy','listOf("alloha", "hdrezka", "filmix", "vibix", "mirkinoz"), sources.sortedBy')
    p.write_text(t)
