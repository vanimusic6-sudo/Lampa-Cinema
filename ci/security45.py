"""Release policy applied to the extracted Pcore source, after the feature patches."""
from pathlib import Path
import re, shutil, sys
root = Path(sys.argv[1]).resolve()

def change(path, old, new):
    text = path.read_text()
    if text.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r} in {path}")
    path.write_text(text.replace(old, new))

def replace_tree(target, source):
    assert target.is_dir() and source.is_dir() and root in target.resolve().parents
    shutil.rmtree(target)
    shutil.copytree(source, target)

def lock_transport(app, resources, rules):
    change(app / 'AndroidManifest.xml', 'usesCleartextTraffic="true"', 'usesCleartextTraffic="false"')
    change(resources / 'network_security_config.xml', 'cleartextTrafficPermitted="true"', 'cleartextTrafficPermitted="false"')
    # Prevent verbose client traces (including third-party library request logs) in release.
    with rules.open('a') as out:
        out.write("""
# Avoid sending verbose request diagnostics to logcat in release builds.
-assumenosideeffects class android.util.Log {
    public static int v(...);
    public static int d(...);
    public static int i(...);
}
""")

app = root / "androidApp/src"
compose = root / "composeApp"
src = compose / "src"
android = src / "androidMain"
res = android / "res/xml"
lock_transport(app / "main", res, compose / "proguard-rules.pro")
for manifest in [app / "full/AndroidManifest.xml", src / "androidFull/AndroidManifest.xml"]:
    change(manifest, '    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />', '')
change(res / "file_paths.xml", '    <cache-path\n        name="nuvio_updates"\n        path="updates/" />', '')
(src / "androidFull/res/xml/updater_file_paths.xml").unlink()

def kotlin(name):
    return src / name / "kotlin/com/nuvio/app"

full = kotlin('androidFull')
store = kotlin('androidPlaystore')
shared = kotlin('fullCommonMain') / 'features'
common = kotlin('commonMain') / 'features'
for area in ['plugins', 'updater']:
    replace_tree(full / 'features' / area, store / 'features' / area)
for area in ['plugins', 'settings']:
    shutil.rmtree(shared / area)
shutil.copytree(store / 'features/settings', full / 'features/settings')
for flag in ['pluginsEnabled','inAppUpdaterEnabled']:
    change(full / 'core/build/AppFeaturePolicy.android.kt', f'{flag}: Boolean = true', f'{flag}: Boolean = false')
change(compose / 'build.gradle.kts', '                    implementation(files("libs/quickjs-kt-android-1.0.5-nuvio.aar"))', '')
updater = common / 'updater/AppUpdaterRepository.kt'
s = updater.read_text()
updater.write_text(s[:s.index('= runCatching {',s.index('suspend fun getLatestChannelUpdate'))] +
                   '=\n        Result.failure(NoChannelReleaseException())\n\n' + s[s.index('    internal fun releasePath'):])
for old, new in [('CURRENT_PROJECT_VERSION=203','CURRENT_PROJECT_VERSION=204'),('MARKETING_VERSION=1.0.44','MARKETING_VERSION=1.0.45')]:
    change(root / 'iosApp/Configuration/Version.xcconfig', old, new)

streams = common / 'streams/StreamSearchSessions.kt'
change(streams, 'log.d { "Fetching streams from: $url" }', 'log.d { "Fetching streams" }')
change(streams, 'log.w(error) { "Failed to fetch streams from ${addon.addonName}" }', 'log.w { "Stream request failed" }')
change(streams, 'error = error.message)', 'error = "Источник недоступен")')
# Retain the failure category without logging request bodies, addresses or stack traces.
application = kotlin('androidMain') / 'NuvioApplication.kt'
change(application, '        super.onCreate()', '''        super.onCreate()
        if (applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE == 0) {
            co.touchlab.kermit.Logger.setLogWriters(object : co.touchlab.kermit.LogWriter() {
                override fun log(severity: co.touchlab.kermit.Severity, message: String, tag: String, throwable: Throwable?) {
                    if (severity >= co.touchlab.kermit.Severity.Warn) {
                        android.util.Log.w("Pcore", throwable?.javaClass?.simpleName ?: severity.name)
                    }
                }
            })
        }''')

d = common / 'downloads'
a = kotlin('androidMain') / 'features/downloads'
models = d / 'DownloadsModels.kt'
change(models, ' && !url.startsWith("http://", ignoreCase = true)', '')
with models.open('a') as out:
    out.write("""
internal fun DownloadItem.stripCompletedRequest(): DownloadItem =
    if (status != DownloadStatus.Completed) this else copy(
        sourceUrl = "", sourceHeaders = emptyMap(), sourceResponseHeaders = emptyMap(),
        subtitleRequests = emptyList(), sourceSubtitles = emptyList(), errorMessage = null
    )
""")
repo = d / 'DownloadsRepository.kt'
change(repo,'normalizeCompletedLocalFileUri(statusNormalized)', 'normalizeCompletedLocalFileUri(statusNormalized).stripCompletedRequest()')
change(repo,'                transform(item)\n', '                transform(item).stripCompletedRequest()\n')
change(repo,'private object DownloadsCodec', 'internal object DownloadsCodec')
change(repo,'items = items.toList(),', 'items = items.map { it.stripCompletedRequest() },')
subs = d / 'DownloadSubtitles.kt'
change(subs, '(subtitle.url.startsWith("https://", true) || subtitle.url.startsWith("http://", true))', 'subtitle.url.startsWith("https://", true)')
change(subs,'saved.none { it.sourceUrl == subtitle.url }', 'saved.none { it.sourceUrl == subtitleKey(subtitle.url) }')
change(subs,'DownloadedSubtitle(subtitle.url,', 'DownloadedSubtitle(subtitleKey(subtitle.url),')
change(subs,'    private fun readManifest(storage: DownloadSubtitleStorage): SubtitleManifest =', '''    private fun subtitleKey(url: String) =
        "digest:" + com.nuvio.app.features.profiles.ProfilePinCrypto.sha256Hex(url)

    fun migrateManifest(uri: String) {
        if (uri.startsWith("file:")) runCatching { readManifest(DownloadSubtitleStorage(uri)) }
    }

    private fun readManifest(storage: DownloadSubtitleStorage): SubtitleManifest =''')
change(subs, '}.getOrNull() ?: SubtitleManifest()', '''}.getOrNull()?.let { old ->
            if (old.tracks.all { it.sourceUrl.startsWith("digest:") }) old else {
                val clean = old.copy(tracks = old.tracks.map {
                    if (it.sourceUrl.startsWith("digest:")) it else it.copy(sourceUrl = subtitleKey(it.sourceUrl))
                })
                runCatching { storage.write("manifest.json", json.encodeToString(clean)) }
                clean
            }
        } ?: SubtitleManifest()''')

http = a / 'AndroidDownloadTransfer.kt'
change(http, '.followSslRedirects(true)', '''.followSslRedirects(false)
    .addNetworkInterceptor { chain ->
        val request = chain.request()
        val original = chain.call().request().url
        if (!request.url.isHttps) throw IOException("HTTPS required")
        if (request.url.host == original.host && request.url.port == original.port) {
            chain.proceed(request)
        } else {
            val safe = request.newBuilder()
            val allowed = setOf("host", "range", "accept-encoding", "connection")
            for (name in request.headers.names()) {
                if (name.lowercase() !in allowed) safe.removeHeader(name)
            }
            chain.proceed(safe.build())
        }
    }''')
change(http, 'if (!key.equals("Range", true)', 'if (key.lowercase() !in setOf("host", "connection", "transfer-encoding", "content-length") && !key.equals("Range", true)')
scheduler = a / 'AndroidDownloadScheduler.kt'
change(scheduler,'error.message ?: "Download failed"', 'if (error is DownloadHttpException) "HTTP ${error.statusCode}" else "Ошибка загрузки"')
change(scheduler,'current.copy(item = current.item.copy(\n                    status = DownloadStatus.Completed,', 'current.copy(validator = null, item = current.item.copy(\n                    status = DownloadStatus.Completed,')
change(scheduler,'                    errorMessage = null,\n                ))\n            }\n            false','                    errorMessage = null,\n                ).stripCompletedRequest())\n            }\n            false')

shutil.copyfile(Path(__file__).with_name('DownloadVault.kt'), a / 'DownloadVault.kt')
change(repo, '    fun decodeItems(payload: String): List<DownloadItem> =', '''    fun migrateLegacy(payload: String): String {
        val records = json.decodeFromString<StoredDownloadsPayload>(payload).items
        records.forEach { it.localFileUri?.let(DownloadSubtitles::migrateManifest) }
        return encodeItems(records)
    }

    fun decodeItems(payload: String): List<DownloadItem> =''')
prefs = a / 'DownloadsStorage.android.kt'
s = prefs.read_text()
prefs.write_text(s[:s.index('        preferences = context.')] + '''        val store = context.getSharedPreferences(preferencesName, Context.MODE_PRIVATE)
        preferences = store
        // Existing accounts may never be selected again. Upgrade all old payloads once.
        for ((id, raw) in store.all) {
            if (!id.startsWith(payloadKey) || raw !is String || !DownloadVault.legacy(raw)) continue
            runCatching {
                val migrated = DownloadVault.seal(id, DownloadsCodec.migrateLegacy(raw))
                if (store.getString(id, null) == raw) store.edit().putString(id, migrated).apply()
            }
        }
    }

    private val unavailable = mutableSetOf<String>()

    @Synchronized actual fun loadPayload(): String? {
        val id = ProfileScopedKey.of(payloadKey)
        val raw = preferences?.getString(id, null) ?: return null
        return runCatching { DownloadVault.open(id, raw) }
            .onSuccess { unavailable.remove(id) }
            .onFailure { unavailable.add(id) }.getOrNull()
    }

    @Synchronized actual fun savePayload(payload: String) {
        val id = ProfileScopedKey.of(payloadKey)
        if (id in unavailable) return
        // Keep the previous encrypted checkpoint if the keystore is temporarily unavailable.
        val value = runCatching { DownloadVault.seal(id, payload) }.getOrNull() ?: return
        preferences?.edit()?.putString(id, value)?.apply()
    }
}
''')
records = a / 'AndroidDownloadStore.kt'
change(records, '        val output = file.startWrite()', '''        writeRecord(file, transfer)
        state.value = state.value + (transfer.item.fileName to transfer)
    }

    private fun writeRecord(file: AtomicFile, transfer: AndroidDownloadTransfer) {
        val sealedValue = DownloadVault.seal(file.baseFile.name, json.encodeToString(transfer))
        val output = file.startWrite()''')
change(records,'output.write(json.encodeToString(transfer).toByteArray())','output.write(sealedValue.encodeToByteArray())')
change(records,'        state.value = state.value + (transfer.item.fileName to transfer)\n    }\n\n    private fun load()', '    }\n\n    private fun load()')
change(records, '                json.decodeFromString<AndroidDownloadTransfer>(AtomicFile(file).readFully().decodeToString())', '''                val record = AtomicFile(file)
                val raw = record.readFully().decodeToString()
                val old = json.decodeFromString<AndroidDownloadTransfer>(DownloadVault.open(file.name, raw))
                require(file.name == recordFile(old.item.fileName).name)
                val clean = if (old.item.status == DownloadStatus.Completed) {
                    old.copy(item = old.item.stripCompletedRequest(), validator = null)
                } else old
                if (DownloadVault.legacy(raw) || clean != old) {
                    clean.item.localFileUri?.let(DownloadSubtitles::migrateManifest)
                    runCatching { writeRecord(record, clean) }
                }
                clean''')
# Removed JS-engine tests only apply to the upstream implementation.
replace_tests = kotlin("androidFullHostTest") / "features/plugins"
shutil.rmtree(replace_tests)
replace_tests.mkdir()
(replace_tests / "NoPluginRuntimeTest.kt").write_text("""package com.nuvio.app.features.plugins

import com.nuvio.app.core.build.AppFeaturePolicy
import org.junit.Assert.*
import org.junit.Test

class NoPluginRuntimeTest {
    @Test fun disabledEvenIfRequested() {
        assertFalse(AppFeaturePolicy.pluginsEnabled)
        assertFalse(AppFeaturePolicy.inAppUpdaterEnabled)
        PluginRepository.setPluginsEnabled(true)
        assertTrue(PluginRepository.getEnabledScrapersForType("movie").isEmpty())
    }
}
""")

# Official Gradle release checksums https://gradle.org/release-checksums/
# The archived wrapper is the official 8.14 bootstrap, configured for 9.4.1.
expected_wrapper = '7d3a4ac4de1c32b59bc6a4eb8ecb8e612ccd0cf1ae1e99f66902da64df296172'
gradle_version = '9.4.1'
expected_zip = '2ab2958f2a1e51120c326cad6f385153bb11ee93b3c216c5fccebfdfbb7ec6cb'

# Validate the archived bootstrap JAR before Gradle runs. Use a new distribution
# directory so a zip checked by an older workflow cannot satisfy this build.
import hashlib
wrapper = root / 'gradle/wrapper'
jar = wrapper / 'gradle-wrapper.jar'
properties = wrapper / 'gradle-wrapper.properties'
if hashlib.sha256(jar.read_bytes()).hexdigest() != expected_wrapper:
    raise SystemExit("Unexpected Gradle wrapper JAR")
if 'distributionSha256Sum=' in properties.read_text():
    raise SystemExit("Reconcile existing Gradle distribution checksums")
change(properties, 'distributionPath=wrapper/dists', 'distributionPath=wrapper/pcore-verified')
change(properties, 'zipStorePath=wrapper/dists', 'zipStorePath=wrapper/pcore-verified')
change(properties, f'gradle-{gradle_version}-bin.zip', f'gradle-{gradle_version}-bin.zip\ndistributionSha256Sum={expected_zip}')
with (root / 'settings.gradle.kts').open('a') as settings:
    settings.write("""
// Always compile release tasks in this workflow from the checked-out sources.
buildCache {
    local { isEnabled = false }
}
""")
print("Verified wrapper and pinned Gradle " + gradle_version + " distribution. Task output cache disabled.")
