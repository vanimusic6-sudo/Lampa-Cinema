from pathlib import Path
import sys
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:90]}")
    p.write_text(s.replace(old,new),encoding="utf-8")
p=base/"SkazPlayback.kt"
edit(p,"preferredHeight: Int = MediaNetworkSettings.preferredHeight): List<VideoServer>","preferredHeight: Int = MediaNetworkSettings.preferredHeight, allSources: Boolean = false): List<VideoServer>")
edit(p,"            origins = SkazRules.discoveryMirrors,","            origins = SkazRules.discoveryMirrors,\n            allSources = allSources"+(" && !downloadOnly" if mobile else "")+",")
edit(p,"        val preferResolution: Boolean = false\n","        val preferResolution: Boolean = false,\n        val allSources: Boolean = false\n")
edit(p,"                if (!SkazRules.hasPrimary(sources.keys, series))",'''                if (allSources) {
                    poll(4_000) { false }
                    if (denied.get()) return emptyList()
                    val available = sources.entries.sortedBy { SkazRules.priority(it.key, series) }.map { it.value }
                    val result = mutableListOf<VideoServer>()
                    withTimeoutOrNull(25_000) {
                        for (batch in available.chunked(4)) {
                            val batchResults = coroutineScope {
                                batch.map { source -> async { sourceVideos(origin, source, 6_000) } }.map { it.await() }
                            }
                            if (denied.get()) return@withTimeoutOrNull
                            result.addAll(batchResults.flatten())
                        }
                    }
                    if (denied.get()) return emptyList()
                    if (result.isNotEmpty()) return result.distinctBy { it.id }
                    continue
                }

                if (!SkazRules.hasPrimary(sources.keys, series))''')
p=base/"CapsuleSources.kt"
if mobile:
    edit(p,'streams(type, id, kids, url.queryParameter("download") == "1")','streams(type, id, kids, url.queryParameter("download") == "1", url.queryParameter("manual") == "1")')
    edit(p,"kids: Boolean, downloadOnly: Boolean): List<JsonObject>","kids: Boolean, downloadOnly: Boolean, allSources: Boolean = false): List<JsonObject>")
    edit(p,"online.resolve(identity, kids, downloadOnly)","online.resolve(identity, kids, downloadOnly, allSources = allSources)")
    p=ui/"features/streams/StreamSearchSessions.kt"
    edit(p,"val debridConfiguration: String = LocalDebridAvailabilityService.cacheCheckConfiguration(),","val debridConfiguration: String = LocalDebridAvailabilityService.cacheCheckConfiguration(),\n    val manualSelection: Boolean = false,")
    edit(p,'            add("debrid:$debridConfiguration")','            add("debrid:$debridConfiguration")\n            add("manual:$manualSelection")')
    edit(p,"            val url = buildAddonResourceUrl(","            val baseUrl = buildAddonResourceUrl(")
    edit(p,'            log.d { "Fetching streams from: $url" }','''            val builtin = com.nuvio.app.features.addons.builtinAddonManifest()?.transportUrl
            val url = if (targets.manualSelection && builtin != null && addon.manifest.transportUrl == builtin) {
                baseUrl + (if ('?' in baseUrl) "&" else "?") + "manual=1"
            } else baseUrl
            log.d { "Fetching streams from: $url" }''')
    p=ui/"features/streams/StreamsRepository.kt"
    edit(p,"            pluginProviderGroups = pluginProviderGroups,\n        )","            pluginProviderGroups = pluginProviderGroups,\n            manualSelection = manualSelection,\n        )")
else:
    edit(p,'streams(type, id, kids)).toString()','streams(type, id, kids, url.queryParameter("manual") == "1")).toString()')
    edit(p,"kids: Boolean): List<JsonObject>","kids: Boolean, allSources: Boolean = false): List<JsonObject>")
    edit(p,"online.resolve(identity, kids)","online.resolve(identity, kids, allSources = allSources)")
    p=ui/"domain/repository/StreamRepository.kt"
    edit(p,"        continuePluginOnly: Boolean = false\n    ): Flow","        continuePluginOnly: Boolean = false,\n        manualSelection: Boolean = false\n    ): Flow")
    p=ui/"data/repository/StreamRepositoryImpl.kt"
    edit(p,"        continuePluginOnly: Boolean\n    ): Flow","        continuePluginOnly: Boolean,\n        manualSelection: Boolean\n    ): Flow",2)
    edit(p,"            priorityBingeGroup\n        )","            priorityBingeGroup,\n            manualSelection\n        )")
    edit(p,"                    continuePluginOnly = continuePluginOnly\n                )","                    continuePluginOnly = continuePluginOnly,\n                    manualSelection = manualSelection\n                )")
    edit(p,"        priorityBingeGroup: String? = null\n    ): StreamSearchRequestKey","        priorityBingeGroup: String? = null,\n        manualSelection: Boolean = false\n    ): StreamSearchRequestKey")
    edit(p,'            continuePluginOnly -> "continuePluginOnly"','            manualSelection -> "manual"\n            continuePluginOnly -> "continuePluginOnly"')
    edit(p,"val streamsResult = getStreamsFromAddon(addon, type, videoId)","val streamsResult = getStreamsFromAddonInternal(addon, type, videoId, manualSelection)")
    edit(p,"    ): NetworkResult<List<Stream>> {\n        val cleanBaseUrl",'''    ): NetworkResult<List<Stream>> = getStreamsFromAddonInternal(addon, type, videoId, false)

    private suspend fun getStreamsFromAddonInternal(
        addon: Addon, type: String, videoId: String, manualSelection: Boolean
    ): NetworkResult<List<Stream>> {
        val cleanBaseUrl''')
    edit(p,'        val streamUrl = "$basePath/stream/$encodedType/$encodedVideoId.json$baseQuery"','''        val rawStreamUrl = "$basePath/stream/$encodedType/$encodedVideoId.json$baseQuery"
        val streamUrl = if (manualSelection && addon.id == com.nuvio.capsule.CapsuleSources.ID) {
            rawStreamUrl + (if ('?' in rawStreamUrl) "&" else "?") + "manual=1"
        } else rawStreamUrl''')
    p=ui/"ui/screens/stream/StreamScreenViewModel.kt"
    edit(p,"                    priorityBingeGroup = persistedBingeGroup\n                ).collect","                    priorityBingeGroup = persistedBingeGroup,\n                    manualSelection = manualSelection\n                ).collect")
    p=ui/"ui/screens/player/PlayerRuntimeControllerStreams.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index("        // The episode list and the fallback picker search every source.")
    end=s.index("        ).collect { result ->",start)
    part=s[start:end]
    if part.count("priorityBingeGroup = currentStreamBingeGroup")!=1: raise RuntimeError("Manual episode request anchor")
    s=s[:start]+part.replace("priorityBingeGroup = currentStreamBingeGroup","priorityBingeGroup = currentStreamBingeGroup,\n            manualSelection = manualSelection")+s[end:]
    p.write_text(s,encoding="utf-8")
print("Manual source collection enabled; automatic selection unchanged")
