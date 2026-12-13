from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:110]}")
    p.write_text(s.replace(old,new),encoding="utf-8")
(base/"LocalAvatarStore.kt").write_text("package com.nuvio.capsule\n\nimport android.content.Context\nimport android.net.Uri\nimport android.graphics.Bitmap\nimport android.graphics.BitmapFactory\nimport android.widget.Toast\nimport androidx.activity.compose.rememberLauncherForActivityResult\nimport androidx.activity.result.contract.ActivityResultContracts\nimport androidx.compose.runtime.*\nimport kotlinx.coroutines.*\nimport java.io.File\nimport java.security.MessageDigest\nimport java.util.UUID\n\n/** Device-private, sanitized pictures; no content URI or image data enters profile sync. */\ninternal object LocalAvatarStore {\n    var revision by mutableStateOf(0)\n        private set\n    private val filename = Regex(\"[a-f0-9]{32}\\\\.jpg\")\n    private fun directory(context: Context) = File(context.noBackupFilesDir, \"pcore-profile-photos\").apply { mkdirs() }\n    private fun prefs(context: Context) = context.getSharedPreferences(\"pcore_local_profile_photos\", Context.MODE_PRIVATE)\n    private fun key(account: String, profile: String): String = MessageDigest.getInstance(\"SHA-256\")\n        .digest(\"$account\\u0000$profile\".toByteArray()).joinToString(\"\") { \"%02x\".format(it.toInt() and 255) }\n\n    fun url(context: Context, account: String, profile: String): String? {\n        revision // observable by Compose callers\n        val name = prefs(context).getString(key(account, profile), null)?.takeIf(filename::matches) ?: return null\n        return File(directory(context), name).takeIf { it.isFile }?.let { Uri.fromFile(it).toString() }\n    }\n\n    fun save(context: Context, account: String, profile: String, picture: String?): Boolean {\n        val prefs = prefs(context)\n        val key = key(account, profile)\n        val directory = directory(context).canonicalFile\n        val previous = prefs.getString(key, null)\n        val newName = if (picture == null) null else {\n            val parsed = Uri.parse(picture)\n            if (parsed.scheme != \"file\") return false\n            val file = parsed.path?.let(::File)?.canonicalFile ?: return false\n            if (file.parentFile != directory || !file.isFile || !filename.matches(file.name)) return false\n            file.name\n        }\n        if (previous == newName) return true\n        if (newName == null) prefs.edit().remove(key).apply() else prefs.edit().putString(key, newName).apply()\n        val used = prefs.all.values.toSet()\n        if (previous != null && filename.matches(previous) && previous !in used) File(directory, previous).delete()\n        revision++\n        return true\n    }\n\n    suspend fun importPhoto(context: Context, uri: Uri): String? = withContext(Dispatchers.IO) {\n        try {\n            if (uri.scheme != \"content\") return@withContext null\n            val bytes = context.contentResolver.openInputStream(uri)?.use { input ->\n                val out = java.io.ByteArrayOutputStream()\n                val buffer = ByteArray(32_768)\n                var total = 0\n                while (true) {\n                    ensureActive()\n                    val read = input.read(buffer)\n                    if (read < 0) break\n                    total += read\n                    if (total > 12 * 1024 * 1024) return@withContext null\n                    out.write(buffer, 0, read)\n                }\n                out.toByteArray()\n            } ?: return@withContext null\n            val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }\n            BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)\n            if (bounds.outWidth !in 1..16000 || bounds.outHeight !in 1..16000) return@withContext null\n            var sample = 1\n            while (maxOf(bounds.outWidth, bounds.outHeight) / sample > 1024) sample *= 2\n            val decoded = BitmapFactory.decodeByteArray(bytes, 0, bytes.size,\n                BitmapFactory.Options().apply { inSampleSize = sample; inPreferredConfig = Bitmap.Config.ARGB_8888 })\n                ?: return@withContext null\n            val side = minOf(decoded.width, decoded.height)\n            val square = Bitmap.createBitmap(decoded, (decoded.width-side)/2, (decoded.height-side)/2, side, side)\n            val output = Bitmap.createScaledBitmap(square, 512, 512, true)\n            val dir = directory(context)\n            val used = prefs(context).all.values.toSet()\n            dir.listFiles()?.filter { filename.matches(it.name) && it.name !in used && System.currentTimeMillis() - it.lastModified() > 86_400_000L }\n                ?.forEach { it.delete() }\n            val file = File(dir, UUID.randomUUID().toString().replace(\"-\", \"\") + \".jpg\")\n            try {\n                file.outputStream().use { check(output.compress(Bitmap.CompressFormat.JPEG, 90, it)) }\n                Uri.fromFile(file).toString()\n            } catch (e: Exception) {\n                file.delete()\n                throw e\n            } finally {\n                listOf(output, square, decoded).distinct().forEach { it.recycle() }\n            }\n        } catch (cancelled: CancellationException) {\n            throw cancelled\n        } catch (_: Exception) {\n            null\n        }\n    }\n}\n\n@Composable\ninternal fun rememberAndroidLocalAvatarPicker(context: Context, onPicked: (String) -> Unit): () -> Unit {\n    val scope = rememberCoroutineScope()\n    val callback by rememberUpdatedState(onPicked)\n    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->\n        if (uri != null) scope.launch {\n            val result = LocalAvatarStore.importPhoto(context.applicationContext, uri)\n            if (result != null) callback(result)\n            else Toast.makeText(context, \"Не удалось открыть изображение\", Toast.LENGTH_SHORT).show()\n        }\n    }\n    return {\n        try { launcher.launch(\"image/*\") }\n        catch (_: android.content.ActivityNotFoundException) {\n            Toast.makeText(context, \"На устройстве нет приложения для выбора фото\", Toast.LENGTH_SHORT).show()\n        }\n    }\n}\n",encoding="utf-8")
if mobile:
    common=root/"composeApp/src/commonMain/kotlin/com/nuvio/app/features/profiles"
    plat=root/"composeApp/src/androidMain/kotlin/com/nuvio/app/features/profiles"
    ios=root/"composeApp/src/iosMain/kotlin/com/nuvio/app/features/profiles"
    (common/"LocalProfileAvatar.kt").write_text('''package com.nuvio.app.features.profiles
import androidx.compose.runtime.Composable
internal expect object LocalProfileAvatar {
    fun url(profile: NuvioProfile): String?
    fun save(profile: NuvioProfile, url: String?): Boolean
}
@Composable internal expect fun rememberLocalAvatarPicker(onPicked: (String) -> Unit): () -> Unit
''',encoding="utf-8")
    (plat/"LocalProfileAvatar.android.kt").write_text('''package com.nuvio.app.features.profiles
import android.content.Context
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import com.nuvio.capsule.LocalAvatarStore
import com.nuvio.capsule.rememberAndroidLocalAvatarPicker
internal actual object LocalProfileAvatar {
    private var context: Context? = null
    fun initialize(value: Context) { context = value.applicationContext }
    private fun id(profile: NuvioProfile) = profile.id.ifBlank { "index:${profile.profileIndex}" }
    actual fun url(profile: NuvioProfile): String? = context?.let { LocalAvatarStore.url(it, profile.userId, id(profile)) }
    actual fun save(profile: NuvioProfile, url: String?): Boolean = context?.let { LocalAvatarStore.save(it, profile.userId, id(profile), url) } ?: false
}
@Composable internal actual fun rememberLocalAvatarPicker(onPicked: (String) -> Unit): () -> Unit =
    rememberAndroidLocalAvatarPicker(LocalContext.current, onPicked)
''',encoding="utf-8")
    (ios/"LocalProfileAvatar.ios.kt").write_text('''package com.nuvio.app.features.profiles
import androidx.compose.runtime.Composable
internal actual object LocalProfileAvatar {
    actual fun url(profile: NuvioProfile): String? = null
    actual fun save(profile: NuvioProfile, url: String?): Boolean = false
}
@Composable internal actual fun rememberLocalAvatarPicker(onPicked: (String) -> Unit): () -> Unit = {}
''',encoding="utf-8")
    edit(plat/"ProfileStorage.android.kt","    fun initialize(context: Context) {","    fun initialize(context: Context) {\n        LocalProfileAvatar.initialize(context)")
    edit(common/"ProfileModels.kt","fun profileAvatarImageUrl(profile: NuvioProfile, avatar: AvatarCatalogItem?): String? =\n    normalizedAvatarUrl(profile.avatarUrl)","fun profileAvatarImageUrl(profile: NuvioProfile, avatar: AvatarCatalogItem?): String? =\n    LocalProfileAvatar.url(profile) ?: normalizedAvatarUrl(profile.avatarUrl)")
    for file,n in [("ProfileSelectionScreen.kt",1),("ProfileSwitcherTab.kt",2)]:
        edit(common/file,"    val avatarImageUrl = remember(profile.avatarUrl, avatarItem) {\n        profileAvatarImageUrl(profile, avatarItem)\n    }","    val avatarImageUrl = profileAvatarImageUrl(profile, avatarItem)",n)
    p=common/"ProfileEditScreen.kt"
    edit(p,"    val customAvatarUrl = remember(avatarUrl) { normalizedAvatarUrl(avatarUrl) }","""    var localPhoto by remember(currentProfile?.id, currentProfile?.profileIndex) {
        mutableStateOf(currentProfile?.let(LocalProfileAvatar::url))
    }
    val pickLocalPhoto = rememberLocalAvatarPicker { localPhoto = it }
    val customAvatarUrl = remember(avatarUrl) { normalizedAvatarUrl(avatarUrl) }""")
    edit(p,"    val visibleAvatarItem = if (customAvatarUrl == null) selectedAvatarItem else null","    val visibleAvatarItem = if (customAvatarUrl == null && localPhoto == null) selectedAvatarItem else null")
    edit(p,"                customAvatarUrl = customAvatarUrl,","                customAvatarUrl = localPhoto ?: customAvatarUrl,")
    edit(p,"                            avatarUrl = value\n                            if (value.isNotBlank()) {","                            avatarUrl = value\n                            localPhoto = null\n                            if (value.isNotBlank()) {")
    edit(p,"                    if (avatarUrlIsInvalid) {","""                    if (currentProfile != null) {
                        Button(onClick = pickLocalPhoto) { Text(stringResource(Res.string.pcore_local_photo)) }
                        if (localPhoto != null) Button(onClick = { localPhoto = null }) {
                            Text(stringResource(Res.string.pcore_remove_local_photo))
                        }
                    }
                    if (avatarUrlIsInvalid) {""")
    edit(p,"                            avatarUrl = \"\"\n                            selectedAvatarId = avatar.id","                            avatarUrl = \"\"\n                            localPhoto = null\n                            selectedAvatarId = avatar.id")
    edit(p,"                                kidsArtwork = true\n                                avatarUrl = \"\"","                                kidsArtwork = true\n                                localPhoto = null\n                                avatarUrl = \"\"")
    edit(p,"                                kidsArtwork = false\n                                avatarUrl = \"\"","                                kidsArtwork = false\n                                localPhoto = null\n                                avatarUrl = \"\"")
    edit(p,"                        isSaving = false\n                        onSaved()","                        currentProfile?.let { LocalProfileAvatar.save(it, localPhoto) }\n                        isSaving = false\n                        onSaved()")
    p=common/"ProfileRepository.kt"
    edit(p,"    suspend fun deleteProfile(profileIndex: Int) {","    suspend fun deleteProfile(profileIndex: Int) {\n        val removedAvatar = _state.value.profiles.firstOrNull { it.profileIndex == profileIndex }")
    edit(p,"            val remaining = _state.value.profiles.filter { it.profileIndex != profileIndex }","            removedAvatar?.let { LocalProfileAvatar.save(it, null) }\n            val remaining = _state.value.profiles.filter { it.profileIndex != profileIndex }")
    edit(p,'            SupabaseProvider.client.postgrest.rpc("sync_delete_profile_data", params)','            SupabaseProvider.client.postgrest.rpc("sync_delete_profile_data", params)\n            removedAvatar?.let { LocalProfileAvatar.save(it, null) }')
    res=root/"composeApp/src/commonMain/composeResources"
else:
    ui=root/"app/src/main/java/com/nuvio/tv"
    p=ui/"ui/screens/profile/ProfileSelectionViewModel.kt"
    edit(p,"    private val themeDataStore: com.nuvio.tv.data.local.ThemeDataStore\n","    private val themeDataStore: com.nuvio.tv.data.local.ThemeDataStore,\n    private val avatarAuth: com.nuvio.tv.core.auth.AuthManager\n")
    edit(p,"    val activeProfileId: StateFlow<Int> = profileManager.activeProfileId","    val avatarAuthState = avatarAuth.authState\n    val activeProfileId: StateFlow<Int> = profileManager.activeProfileId")
    edit(p,"    private val avatarAuth: com.nuvio.tv.core.auth.AuthManager\n","    private val avatarAuth: com.nuvio.tv.core.auth.AuthManager,\n    @dagger.hilt.android.qualifiers.ApplicationContext private val avatarContext: android.content.Context\n")
    edit(p,"            profileManager.deleteProfile(id)\n            profileSyncService.deleteProfileData(id)","            if (!profileManager.deleteProfile(id)) return@launch\n            val account = avatarAuth.currentUserId ?: \"device-local\"\n            com.nuvio.capsule.LocalAvatarStore.save(avatarContext, account, id.toString(), null)\n            profileSyncService.deleteProfileData(id)")
    p=ui/"ui/screens/profile/ProfileSelectionScreen.kt"
    edit(p,"    val context = LocalContext.current\n    val profiles by viewModel.profiles.collectAsState()","""    val context = LocalContext.current
    val avatarAuthState by viewModel.avatarAuthState.collectAsState()
    val avatarAccount = (avatarAuthState as? com.nuvio.tv.domain.model.AuthState.FullAccount)?.userId ?: "device-local"
    val avatarRevision = com.nuvio.capsule.LocalAvatarStore.revision
    val profiles by viewModel.profiles.collectAsState()""")
    edit(p,"    val avatarImageUrlsById = remember(avatarCatalog, profiles) {","    val avatarImageUrlsById = remember(avatarCatalog, profiles, avatarRevision, avatarAccount) {")
    edit(p,"            avatarCatalog.forEach { avatar -> put(avatar.id, avatar.imageUrl) }","""            avatarCatalog.forEach { avatar -> put(avatar.id, avatar.imageUrl) }
            profiles.forEach { profile ->
                com.nuvio.capsule.LocalAvatarStore.url(context, avatarAccount, profile.id.toString())
                    ?.let { put("pcore-local-profile:${profile.id}", it) }
            }""")
    edit(p,"                        avatarImageUrl = profile.avatarUrl?.takeIf { it.isNotBlank() }","                        avatarImageUrl = avatarImageUrlsById[\"pcore-local-profile:${profile.id}\"]\n                            ?: profile.avatarUrl?.takeIf { it.isNotBlank() }")
    edit(p,"            EditProfileOverlay(\n                profile = profile,","            EditProfileOverlay(\n                profile = profile,\n                avatarAccount = avatarAccount,")
    edit(p,"private fun EditProfileOverlay(\n    profile: UserProfile,","private fun EditProfileOverlay(\n    profile: UserProfile,\n    avatarAccount: String,")
    edit(p,"    val previewAvatarImageUrl = when {","""    val avatarContext = LocalContext.current
    var localPhoto by remember(profile.id, avatarAccount) {
        mutableStateOf(com.nuvio.capsule.LocalAvatarStore.url(avatarContext, avatarAccount, profile.id.toString()))
    }
    val pickLocalPhoto = com.nuvio.capsule.rememberAndroidLocalAvatarPicker(avatarContext) { localPhoto = it }
    val previewAvatarImageUrl = localPhoto ?: when {""")
    edit(p,"                        onSaveProfile(\n                            profile.copy(","                        com.nuvio.capsule.LocalAvatarStore.save(avatarContext, avatarAccount, profile.id.toString(), localPhoto)\n                        onSaveProfile(\n                            profile.copy(")
    edit(p,"                            if (avatarCatalog.isNotEmpty()) {\n                                AvatarPickerGrid(","""                            OverlayButton(text = stringResource(R.string.pcore_local_photo), isPrimary = false, onClick = pickLocalPhoto)
                            if (localPhoto != null) OverlayButton(text = stringResource(R.string.pcore_remove_local_photo),
                                isPrimary = false, onClick = { localPhoto = null })
                            if (avatarCatalog.isNotEmpty()) {
                                AvatarPickerGrid(""")
    edit(p,"                                    onAvatarSelected = { avatar ->\n                                        if (selectedAvatarId == avatar.id) {","                                    onAvatarSelected = { avatar ->\n                                        localPhoto = null\n                                        if (selectedAvatarId == avatar.id) {")
    p=ui/"MainActivity.kt"
    edit(p,"            val activeProfileAvatarImageUrl = remember(activeProfile, avatarCatalog) {\n                activeProfile?.avatarUrl?.takeIf { it.isNotBlank() }","""            val avatarRevision = com.nuvio.capsule.LocalAvatarStore.revision
            val activeProfileAvatarImageUrl = remember(activeProfile, avatarCatalog, avatarRevision, authState) {
                val account = (authState as? AuthState.FullAccount)?.userId ?: "device-local"
                activeProfile?.let { com.nuvio.capsule.LocalAvatarStore.url(this@MainActivity, account, it.id.toString()) }
                    ?: activeProfile?.avatarUrl?.takeIf { it.isNotBlank() }""")
    res=root/"app/src/main/res"
for folder,labels in [("values",["Choose a private photo","Remove local photo"]),("values-ru",["Выбрать своё фото (локально)","Убрать своё фото"])]:
    p=res/folder/"strings.xml"
    edit(p,"</resources>",f'\n    <string name="pcore_local_photo">{labels[0]}</string>\n    <string name="pcore_remove_local_photo">{labels[1]}</string>\n</resources>')
    ET.parse(p)
print("Private photo chooser for existing profiles installed")
