from pathlib import Path
import sys
root=Path(sys.argv[1]); kind=sys.argv[2]; mobile=kind=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
def edit(p,old,new,expected=1):
    s=p.read_text(encoding="utf-8")
    n=s.count(old)
    if n!=expected: raise RuntimeError(f"{p}: expected {expected} anchors; got {n}: {old[:100]}")
    p.write_text(s.replace(old,new),encoding="utf-8")

# A UI-only account gate. No new endpoints, credentials or authorization workarounds.
p=base/"SkazAccountDialog.kt"
edit(p,"internal fun showSkazAccount(context: Context, sources: CapsuleSources) {","internal fun showSkazAccount(context: Context, sources: CapsuleSources, onLinked: (() -> Unit)? = null): Boolean {")
edit(p,"    val activity = context.activity() ?: return\n    if (activity.isFinishing || activity.isDestroyed) return","    val activity = context.activity() ?: return false\n    if (activity.isFinishing || activity.isDestroyed) return false")
edit(p,'        status.text = if (linked) "Аккаунт Skaz подключён." else "Подключи аккаунт Skaz с действующей подпиской."',
'''        status.text = if (linked) "Аккаунт Skaz подключён.\\nСрок подписки: сервер не сообщил дату окончания." else "Подключи аккаунт Skaz с действующей подпиской."''')
edit(p,"                    SkazPairingState.Approved -> showLinked(true)",'''                    SkazPairingState.Approved -> {
                        showLinked(true)
                        if (onLinked != null) {
                            dialog.dismiss()
                            onLinked()
                        }
                    }''')
edit(p,"    scope.launch { showLinked(withContext(Dispatchers.IO) { sources.secrets.account() != null }) }\n}",'''    scope.launch {
        val linked = withContext(Dispatchers.IO) { sources.secrets.account() != null }
        if (linked && onLinked != null) {
            dialog.dismiss()
            onLinked()
        } else showLinked(linked)
    }
    return true
}''')
if mobile:
    p=ui/"features/addons/AddonPlatform.kt"
    edit(p,"internal expect fun openBuiltinAddonConfiguration(url: String): Boolean","internal expect fun openBuiltinAddonConfiguration(url: String): Boolean\ninternal expect suspend fun requestBuiltinAccount(onLinked: () -> Unit): Boolean")
    p=root/"composeApp/src/androidMain/kotlin/com/nuvio/app/features/addons/AddonPlatform.android.kt"
    edit(p,"actual object AddonStorage {",'''internal actual suspend fun requestBuiltinAccount(onLinked: () -> Unit): Boolean {
    val context = capsuleContext?.get() ?: return false
    val sources = capsuleSources ?: return false
    if (withContext(Dispatchers.IO) { sources.secrets.account() != null }) return false
    return withContext(Dispatchers.Main.immediate) { showSkazAccount(context, sources, onLinked) }
}

actual object AddonStorage {''')
    p=root/"composeApp/src/iosMain/kotlin/com/nuvio/app/features/addons/AddonPlatform.ios.kt"
    with p.open("a",encoding="utf-8") as f: f.write("\ninternal actual suspend fun requestBuiltinAccount(onLinked: () -> Unit): Boolean = false\n")
    p=ui/"features/streams/PlaybackAvailability.kt"
    edit(p,"    fun canStream(type: String, videoId: String): Boolean =","""    fun needsBuiltinAccount(type: String, videoId: String): Boolean {
        val builtin = com.nuvio.app.features.addons.builtinAddonManifest()?.transportUrl ?: return false
        val matching = addons.filter { it.enabled && it.manifest?.supportsStream(type, videoId) == true }
        return matching.isNotEmpty() && matching.all { it.manifest?.transportUrl == builtin } &&
            !(plugins.pluginsEnabled && plugins.scrapers.any { it.enabled && it.supportsType(type) }) &&
            MetaDetailsRepository.findEmbeddedStreams(videoId).isEmpty() && !ServerStreams.canServe(type, videoId)
    }

    fun canStream(type: String, videoId: String): Boolean =""")
    p=ui/"MainAppContent.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index("            val streamLaunchId = StreamLaunchStore.put(",s.index("        fun launchPlaybackWithDownloadPreference("))
    end=s.index("\n        }\n\n        fun openPartyMedia",start)
    body=s[start:end]
    s=s[:start]+'''            fun openStreams() {
                if (ProfileRepository.activeProfileId != activePlaybackProfileId) return
'''+ "\n".join("    "+line if line.strip() else line for line in body.splitlines())+'''
            }
            if (PlaybackAvailability.current().needsBuiltinAccount(type, videoId)) {
                coroutineScope.launch {
                    val consumed = com.nuvio.app.features.addons.requestBuiltinAccount { openStreams() }
                    if (!consumed) openStreams()
                }
            } else openStreams()'''+s[end:]
    p.write_text(s,encoding="utf-8")
else:
    p=ui/"core/streams/PlaybackAvailability.kt"
    edit(p,"    fun canStream(\n",'''    fun needsBuiltinAccount(type: String, videoId: String, contentId: String = videoId, video: Video? = null): Boolean {
        val matching = addons.filter { it.enabled && it.supportsStreamResource(type, videoId) }
        return matching.isNotEmpty() && matching.all { it.id == com.nuvio.capsule.CapsuleSources.ID } &&
            !scrapers.any { it.enabled && it.supportsType(type) } &&
            video?.streams.isNullOrEmpty() &&
            cachedMeta(type, contentId)?.videos?.any { it.id == videoId && it.streams.isNotEmpty() } != true &&
            !serverStreams(type, videoId)
    }

    fun canStream(
''')
    p=ui/"ui/screens/detail/MetaDetailsScreen.kt"
    s=p.read_text(encoding="utf-8")
    anchor="                val playEpisode: (Video) -> Unit = playEpisode@{ video ->"
    helper='''                val accountScope = rememberCoroutineScope()
                fun withCapsuleAccount(videoId: String, video: Video? = null, play: () -> Unit) {
                    if (!playbackAvailability.needsBuiltinAccount(meta.apiType, videoId, meta.id, video)) {
                        play()
                        return
                    }
                    accountScope.launch {
                        val sources = com.nuvio.capsule.CapsuleSources.get(context, com.nuvio.tv.BuildConfig.TMDB_API_KEY)
                        val linked = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) { sources.secrets.account() != null }
                        if (linked || !com.nuvio.capsule.showSkazAccount(context, sources, play)) play()
                    }
                }
'''
    if s.count(anchor)!=1: raise RuntimeError("Missing TV playback anchor")
    s=s.replace(anchor,helper+anchor,1)
    start=s.index(anchor);end=s.index("\n                }",s.index("                val playTitleManually:",start))+len("\n                }")
    chunk=s[start:end]
    for callback,expr in [("onPlayClick","video.id, video"),("onPlayManuallyClick","video.id, video"),("onPlayClick","videoId"),("onPlayManuallyClick","videoId")]:
        marker="\n                    "+callback+"(\n"
        pos=chunk.index(marker)+1
        closing=chunk.index("\n                    )",pos)+len("\n                    )")
        original=chunk[pos:closing]
        # distinguish processed lines by indentation
        chunk=chunk[:pos]+f"                    withCapsuleAccount({expr}) {{\n"+"\n".join("    "+l for l in original.splitlines())+"\n                    }"+chunk[closing:]
    s=s[:start]+chunk+s[end:]
    p.write_text(s,encoding="utf-8")
    p=ui/"ui/screens/detail/MoreLikeThisSection.kt"
    s=p.read_text(encoding="utf-8")
    start=s.index("        sourceLabel\n")
    end=s.index("\n    }\n}",start)
    p.write_text(s[:start]+s[end:],encoding="utf-8")
print("Account gate and clearer connection status applied:",kind)
