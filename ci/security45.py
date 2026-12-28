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

app = root / "app"
main = app / "src/main"
lock_transport(main, main / "res/xml", app / "proguard-rules.pro")
change(main / "AndroidManifest.xml", '    <uses-permission android:name="android.permission.REQUEST_INSTALL_PACKAGES" />', '')
(main / "res/xml/file_paths.xml").write_text("""<paths>
    <cache-path name="cache" path="subtitles/" />
</paths>
""")
full = app / 'src/full'
(full / 'AndroidManifest.xml').write_text('<manifest />\n')
java = full / 'java'
policy = Path('com/nuvio/tv/core/build/AppFeaturePolicy.kt')
settings = (java / policy).read_text()
replace_tree(java, app / 'src/playstore/java')
(java / policy).write_text(settings)
for name in ('pluginsEnabled', 'inAppUpdatesEnabled'):
    change(java / policy, f'{name}: Boolean = true', f'{name}: Boolean = false')
gradle = app / "build.gradle.kts"
for old, new in [('versionCode = 1124','versionCode = 1125'), ('versionName = "1.1.44"','versionName = "1.1.45"'),
                 ('"FEATURE_PLUGINS_ENABLED", "true"', '"FEATURE_PLUGINS_ENABLED", "false"'),
                 ('"FEATURE_IN_APP_UPDATES_ENABLED", "true"', '"FEATURE_IN_APP_UPDATES_ENABLED", "false"')]:
    change(gradle, old, new)
s = gradle.read_text()
s = s[:s.index('    // Only the full flavor ships')] + s[s.index('\n}', s.index('    // Only the full flavor ships')):]
s = s[:s.index('// Copies the per-API dex metadata')] + s[s.index('\n}',s.index('abstract class EmbedUpdateDexMetadataTask'))+2:]
s = s[:s.index('    add("fullImplementation", files("libs/quickjs')] + '    implementation(libs.jsoup)\n\n' + s[s.index('    // Markdown rendering'):]
gradle.write_text(''.join(line for line in s.splitlines(True) if 'CompileArtProfileTask' not in line and not ('fullImplementation' in line and 'crypto' in line)))
# The old binary fetch test instantiated the removed JS engine. Assert the new contract instead.
test = app / 'src/test/java/com/nuvio/tv/core/plugin/PluginBinaryFetchTest.kt'
test.write_text("""package com.nuvio.tv.core.plugin

import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class PluginBinaryFetchTest {
    @Test fun externalCodeUnavailable() = runBlocking {
        val manager = PluginManager()
        manager.setPluginsEnabled(true)
        assertFalse(manager.pluginsEnabled.first())
        assertTrue(manager.enabledScrapers.first().isEmpty())
        assertTrue(manager.executeScrapers("1", "movie").isEmpty())
    }
}
""")
kt = main / "java/com/nuvio/tv"
diag = kt / 'core/logging/LogDiagnostics.kt'
diag.write_text("""package com.nuvio.tv.core.logging

fun String?.rawForLog(): String = if (isNullOrBlank()) "(empty)" else "[redacted]"
fun String?.urlForLog(): String = rawForLog()
fun String?.bodySnippetForLog(maxLength: Int = Int.MAX_VALUE): String = rawForLog()
fun Throwable.diagnosticSummary(): String = javaClass.simpleName
""")
for file in kt.rglob("*.kt"):
    text = file.read_text()
    def sanitize(match):
        line = match.group()
        line = re.sub(r'\$\{[\w.]+\.message\}|\$\{url\.take\(80\)\}', '[redacted]', line)
        return re.sub(r'\$(?:url|streamUrl|expectedCurrentUrl|requestUrl|subtitleUrl|headers|token)\b', '[redacted]', line)
    clean = re.sub(r'Log\.[diwev]\([^\n]*', sanitize, text)
    if clean != text:
        file.write_text(clean)
