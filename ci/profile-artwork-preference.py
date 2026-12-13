from pathlib import Path
import sys
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:110]}")
    p.write_text(s.replace(old,new),encoding="utf-8")
p=base/"LocalAvatarStore.kt"
edit(p,"    fun url(context: Context, account: String, profile: String): String? {",'''    fun kidsArtwork(context: Context, account: String, profile: String): Boolean? {
        revision
        val preferences = prefs(context)
        val k = "artwork:" + key(account, profile)
        return if (preferences.contains(k)) preferences.getBoolean(k, false) else null
    }

    fun setKidsArtwork(context: Context, account: String, profile: String, kids: Boolean) {
        prefs(context).edit().putBoolean("artwork:" + key(account, profile), kids).apply()
        revision++
    }

    fun removeProfile(context: Context, account: String, profile: String) {
        save(context, account, profile, null)
        prefs(context).edit().remove("artwork:" + key(account, profile)).apply()
        revision++
    }

    fun url(context: Context, account: String, profile: String): String? {''')
if mobile:
    common=root/"composeApp/src/commonMain/kotlin/com/nuvio/app/features/profiles"
    plat=root/"composeApp/src/androidMain/kotlin/com/nuvio/app/features/profiles"
    ios=root/"composeApp/src/iosMain/kotlin/com/nuvio/app/features/profiles"
    edit(common/"LocalProfileAvatar.kt","    fun save(profile: NuvioProfile, url: String?): Boolean","    fun save(profile: NuvioProfile, url: String?): Boolean\n    fun kidsArtwork(profile: NuvioProfile): Boolean?\n    fun setKidsArtwork(profile: NuvioProfile, kids: Boolean)\n    fun remove(profile: NuvioProfile)")
    edit(plat/"LocalProfileAvatar.android.kt","    actual fun save(profile: NuvioProfile, url: String?): Boolean",'''    actual fun kidsArtwork(profile: NuvioProfile): Boolean? = context?.let { LocalAvatarStore.kidsArtwork(it, profile.userId, id(profile)) }
    actual fun setKidsArtwork(profile: NuvioProfile, kids: Boolean) { context?.let { LocalAvatarStore.setKidsArtwork(it, profile.userId, id(profile), kids) } }
    actual fun remove(profile: NuvioProfile) { context?.let { LocalAvatarStore.removeProfile(it, profile.userId, id(profile)) } }
    actual fun save(profile: NuvioProfile, url: String?): Boolean''')
    edit(ios/"LocalProfileAvatar.ios.kt","    actual fun save(profile: NuvioProfile, url: String?): Boolean = false","    actual fun save(profile: NuvioProfile, url: String?): Boolean = false\n    actual fun kidsArtwork(profile: NuvioProfile): Boolean? = null\n    actual fun setKidsArtwork(profile: NuvioProfile, kids: Boolean) = Unit\n    actual fun remove(profile: NuvioProfile) = Unit")
    p=common/"ProfileEditScreen.kt"
    edit(p,'var kidsArtwork by rememberSaveable { mutableStateOf(currentProfile?.avatarUrl?.contains("/kids-") == true || currentProfile?.avatarId?.startsWith("pcore-kids-") == true) }',
'''var kidsArtwork by rememberSaveable { mutableStateOf(currentProfile?.let(LocalProfileAvatar::kidsArtwork)
        ?: (currentProfile?.avatarUrl?.contains("/kids-") == true || currentProfile?.avatarId?.startsWith("pcore-kids-") == true)) }''')
    edit(p,"                        currentProfile?.let { LocalProfileAvatar.save(it, localPhoto) }","""                        currentProfile?.let {
                            LocalProfileAvatar.save(it, localPhoto)
                            LocalProfileAvatar.setKidsArtwork(it, kidsArtwork)
                        }""")
    edit(common/"ProfileRepository.kt","removedAvatar?.let { LocalProfileAvatar.save(it, null) }","removedAvatar?.let(LocalProfileAvatar::remove)",2)
    ui=root/"composeApp/src/commonMain/kotlin/com/nuvio/app/features/details/PersonDetailScreen.kt"
    edit(ui,"                    scaleX = 1f - 0.08f * smooth\n                    scaleY = scaleX\n                    alpha = 1f - 0.25f * smooth\n                    translationY = 12.dp.toPx() * smooth","                    scaleX = 1f - 0.12f * smooth\n                    scaleY = scaleX\n                    alpha = 1f - 0.35f * smooth\n                    translationY = -(24.dp.toPx() * smooth)")
else:
    ui=root/"app/src/main/java/com/nuvio/tv"
    p=ui/"ui/screens/profile/ProfileSelectionViewModel.kt"
    edit(p,"            com.nuvio.capsule.LocalAvatarStore.save(avatarContext, account, id.toString(), null)","            com.nuvio.capsule.LocalAvatarStore.removeProfile(avatarContext, account, id.toString())")
    p=ui/"ui/screens/profile/ProfileSelectionScreen.kt"
    edit(p,"    val pickLocalPhoto = com.nuvio.capsule.rememberAndroidLocalAvatarPicker(avatarContext) { localPhoto = it }","""    val pickLocalPhoto = com.nuvio.capsule.rememberAndroidLocalAvatarPicker(avatarContext) { localPhoto = it }
    var kidsArtwork by remember(profile.id, avatarAccount) {
        mutableStateOf(com.nuvio.capsule.LocalAvatarStore.kidsArtwork(avatarContext, avatarAccount, profile.id.toString())
            ?: (profile.avatarUrl?.contains("/kids-") == true || profile.avatarId?.startsWith("pcore-kids-") == true))
    }
    val curatedAvatars = avatarCatalog.filter { it.category == if (kidsArtwork) "pcore-kids" else "pcore-cinema" }
    val visibleAvatars = if (kidsArtwork) curatedAvatars else curatedAvatars + avatarCatalog.filterNot { it.id.startsWith("pcore-") }""")
    edit(p,"                        com.nuvio.capsule.LocalAvatarStore.save(avatarContext, avatarAccount, profile.id.toString(), localPhoto)","""                        com.nuvio.capsule.LocalAvatarStore.save(avatarContext, avatarAccount, profile.id.toString(), localPhoto)
                        com.nuvio.capsule.LocalAvatarStore.setKidsArtwork(avatarContext, avatarAccount, profile.id.toString(), kidsArtwork)""")
    edit(p,"                            if (avatarCatalog.isNotEmpty()) {\n                                AvatarPickerGrid(\n                                    avatars = avatarCatalog,","""                            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                                OverlayButton(text = stringResource(R.string.pcore_avatar_kids), isPrimary = kidsArtwork, onClick = {
                                    if (!kidsArtwork) {
                                        kidsArtwork = true
                                        localPhoto = null
                                        selectedAvatarId = avatarCatalog.firstOrNull { it.category == "pcore-kids" }?.id
                                    }
                                })
                                OverlayButton(text = stringResource(R.string.pcore_avatar_cinema), isPrimary = !kidsArtwork, onClick = {
                                    if (kidsArtwork) {
                                        kidsArtwork = false
                                        localPhoto = null
                                        selectedAvatarId = avatarCatalog.firstOrNull { it.category == "pcore-cinema" }?.id
                                    }
                                })
                            }
                            if (visibleAvatars.isNotEmpty()) {
                                AvatarPickerGrid(
                                    avatars = visibleAvatars,""")
print("Persist profile artwork collection independently of selected photo")
