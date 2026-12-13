from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
ui=root/("composeApp/src/commonMain/kotlin/com/nuvio/app" if mobile else "app/src/main/java/com/nuvio/tv")
res=root/("composeApp/src/commonMain/composeResources" if mobile else "app/src/main/res")
folder=ui/("features/streams" if mobile else "ui/screens/stream")
package="com.nuvio.app.features.streams" if mobile else "com.nuvio.tv.ui.screens.stream"
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:120]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")
(folder/"EditionPolicy.kt").write_text("package "+package+"\n\n"+"internal object EditionPolicy {\n    fun label(value: String?): String? = value?.trim()?.replace(Regex(\"\\\\s+\"), \" \")?.takeIf { it.isNotBlank() && it.length <= 120 && it.none(Char::isISOControl) }\n    fun key(value: String?): String? = label(value)?.lowercase()\n    fun choices(values: Iterable<String?>): List<String> = values.mapNotNull(::label).distinctBy(::key)\n    fun multiple(values: Iterable<String?>): Boolean = choices(values).size >= 2\n    fun matches(value: String?, selected: String?): Boolean = selected == null || key(value) == selected\n}\n"+'''
internal fun '''+("StreamItem" if mobile else "com.nuvio.tv.domain.model.Stream")+'''.explicitEdition(): String? =
    EditionPolicy.label(clientResolve?.stream?.raw?.parsed?.edition)
''',encoding="utf-8")
testRoot=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/app/features/streams" if mobile else "app/src/test/java/com/nuvio/tv/ui/screens/stream")
testRoot.mkdir(parents=True,exist_ok=True)
(testRoot/"EditionPolicyTest.kt").write_text("package "+package+"\n\n"+"class EditionPolicyTest {\n    @org.junit.Test fun explicitEditionsOnly() {\n        org.junit.Assert.assertTrue(EditionPolicy.choices(listOf(null, \"\", \"  \")).isEmpty())\n        org.junit.Assert.assertFalse(EditionPolicy.multiple(listOf(\"Director's cut\", \"director's  CUT\")))\n        org.junit.Assert.assertTrue(EditionPolicy.multiple(listOf(\"Color\", \"Black and white\")))\n        org.junit.Assert.assertFalse(EditionPolicy.multiple(listOf(\"Color\", null)))\n        org.junit.Assert.assertTrue(EditionPolicy.matches(\" Color \", \"color\"))\n        org.junit.Assert.assertFalse(EditionPolicy.matches(null, \"color\"))\n        org.junit.Assert.assertTrue(EditionPolicy.matches(null, null))\n        org.junit.Assert.assertFalse(EditionPolicy.matches(\"Black and white\", \"color\"))\n        org.junit.Assert.assertEquals(\"директорская версия\", EditionPolicy.key(\"Директорская  версия\"))\n        org.junit.Assert.assertNull(EditionPolicy.label(\"x\".repeat(121)))\n        org.junit.Assert.assertNull(EditionPolicy.label(\"abc\"+0.toChar()+\"def\"))\n    }\n}\n",encoding="utf-8")
for lang,labels in [("values",["Choose edition","All editions","Edition"]),("values-ru",["Выбери редакцию фильма","Все редакции","Редакция"])]:
    p=res/lang/"strings.xml"
    edit(p,"</resources>",f'\n    <string name="pcore_edition_title">{labels[0]}</string>\n    <string name="pcore_edition_all">{labels[1]}</string>\n    <string name="pcore_edition_button">{labels[2]}</string>\n</resources>')
    ET.parse(p)
if mobile:
    p=folder/"StreamsRepository.kt"
    edit(p,'''                    if (evaluation.stream == null) {
                        current.copy(''','''                    if (EditionPolicy.multiple(current.groups.flatMap { it.streams }.map { it.explicitEdition() }) || evaluation.stream == null) {
                        current.copy(''')
    p=ui/"StreamDestination.kt"
    edit(p,'''        streamsUiState.autoPlayStream == null &&
        !showLoadingScreen''','''        streamsUiState.autoPlayStream == null &&
        !streamsUiState.hasAnyStreams &&
        !showLoadingScreen''')
    edit(p,"showLoadingScreen = showLoadingScreen || instantPlayback,","showLoadingScreen = showLoadingScreen || (instantPlayback && !streamsUiState.hasAnyStreams),")
    p=folder/"StreamsScreen.kt"
    edit(p,"    val uiState by StreamsRepository.uiState.collectAsStateWithLifecycle()","""    val rawUiState by StreamsRepository.uiState.collectAsStateWithLifecycle()
    val editionChoices = remember(rawUiState.groups) {
        EditionPolicy.choices(rawUiState.groups.flatMap { it.streams }.map { it.explicitEdition() })
    }
    var selectedEdition by rememberSaveable(videoId) { mutableStateOf<String?>(null) }
    var editionPromptHandled by rememberSaveable(videoId) { mutableStateOf(false) }
    var editionDialog by rememberSaveable(videoId) { mutableStateOf(false) }
    LaunchedEffect(editionChoices, showLoadingScreen) {
        if (!showLoadingScreen && editionChoices.size >= 2 && !editionPromptHandled) {
            editionPromptHandled = true
            editionDialog = true
        }
    }
    val uiState = remember(rawUiState, selectedEdition) {
        if (selectedEdition == null) rawUiState else rawUiState.copy(groups = rawUiState.groups.map { group ->
            group.copy(streams = group.streams.filter { EditionPolicy.matches(it.explicitEdition(), selectedEdition) })
        }.filter { it.streams.isNotEmpty() || it.isLoading })
    }""")
    # Keep version selector reachable next to the existing Back button.
    edit(p,'''                contentColor = MaterialTheme.colorScheme.onBackground,
            )
        }


        StreamActionsSheet(''','''                contentColor = MaterialTheme.colorScheme.onBackground,
            )
            if (editionChoices.size >= 2) {
                androidx.compose.material3.TextButton(onClick = { editionDialog = true }) {
                    Text(stringResource(Res.string.pcore_edition_button))
                }
            }
        }

        if (editionDialog && editionChoices.size >= 2) {
            androidx.compose.material3.AlertDialog(
                onDismissRequest = { editionDialog = false },
                title = { Text(stringResource(Res.string.pcore_edition_title)) },
                text = {
                    androidx.compose.foundation.lazy.LazyColumn(modifier = Modifier.heightIn(max = 280.dp)) {
                        items(editionChoices.size) { index ->
                            val edition = editionChoices[index]
                            androidx.compose.material3.TextButton(onClick = {
                                selectedEdition = EditionPolicy.key(edition)
                                StreamsRepository.selectFilter(null)
                                editionDialog = false
                            }) { Text(edition) }
                        }
                    }
                },
                confirmButton = {
                    androidx.compose.material3.TextButton(onClick = {
                        selectedEdition = null
                        StreamsRepository.selectFilter(null)
                        editionDialog = false
                    }) { Text(stringResource(Res.string.pcore_edition_all)) }
                }
            )
        }

        StreamActionsSheet(''')
    s=p.read_text(encoding="utf-8")
    for imp in ["androidx.compose.runtime.saveable.rememberSaveable","androidx.compose.foundation.layout.heightIn"]:
        if "import "+imp+"\n" not in s: s=s.replace("\n\nimport ","\n\nimport "+imp+"\nimport ",1)
    p.write_text(s,encoding="utf-8")
    p=root/"iosApp/Configuration/Version.xcconfig"
    edit(p,"CURRENT_PROJECT_VERSION=182","CURRENT_PROJECT_VERSION=183")
    edit(p,"MARKETING_VERSION=1.0.23","MARKETING_VERSION=1.0.24")
else:
    p=folder/"StreamScreenViewModel.kt"
    edit(p,"                val allStreams = mergedAddonStreams.flatMap { it.streams }\n                val availableAddons",'''                val allStreams = mergedAddonStreams.flatMap { it.streams }
                val multipleEditions = EditionPolicy.multiple(allStreams.map { it.explicitEdition() })
                if (multipleEditions) {
                    autoPlayHandledForSession = true
                    directAutoPlayFlowEnabledForSession = false
                }
                val availableAddons''')
    edit(p,"autoPlayStream = selectedAutoPlayStream ?: it.autoPlayStream,","""autoPlayStream = if (multipleEditions) null else selectedAutoPlayStream ?: it.autoPlayStream,
                        autoPlayDecided = if (multipleEditions) true else it.autoPlayDecided,
                        isDirectAutoPlayFlow = if (multipleEditions) false else it.isDirectAutoPlayFlow,""")
    edit(p,"showDirectAutoPlayOverlay = if (directAutoPlayFlowEnabledForSession || it.autoPlayPlaybackInfo != null) {","showDirectAutoPlayOverlay = if (!multipleEditions && (directAutoPlayFlowEnabledForSession || it.autoPlayPlaybackInfo != null)) {")
    edit(p,"                                if (earlyMatch != null) {","                                if (earlyMatch != null && !EditionPolicy.multiple(allStreams.map { it.explicitEdition() })) {")
    p=folder/"StreamScreen.kt"
    edit(p,"    val uiState by viewModel.uiState.collectAsStateWithLifecycle()","""    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val editionChoices = remember(uiState.allStreams) {
        EditionPolicy.choices(uiState.allStreams.map { it.explicitEdition() })
    }
    var selectedEdition by rememberSaveable(uiState.videoId) { mutableStateOf<String?>(null) }
    var editionPromptHandled by rememberSaveable(uiState.videoId) { mutableStateOf(false) }
    var editionDialog by rememberSaveable(uiState.videoId) { mutableStateOf(false) }
    LaunchedEffect(editionChoices, uiState.autoPlayDecided) {
        if (editionChoices.size >= 2 && uiState.autoPlayDecided && !editionPromptHandled) {
            editionPromptHandled = true
            editionDialog = true
        }
    }""")
    edit(p,"        } else if (viewModel.instantPlayback) {","        } else if (viewModel.instantPlayback && uiState.allStreams.isEmpty()) {")
    edit(p,"                    year = uiState.year,\n                    modifier = Modifier","                    year = uiState.year,\n                    onEditionClick = if (editionChoices.size >= 2) ({ editionDialog = true }) else null,\n                    modifier = Modifier")
    edit(p,"                    streams = uiState.filteredStreams,","""                    streams = if (selectedEdition == null) uiState.filteredStreams else uiState.allStreams.filter {
                        (uiState.selectedAddonFilter == null || it.addonName == uiState.selectedAddonFilter) &&
                            EditionPolicy.matches(it.explicitEdition(), selectedEdition)
                    },""")
    edit(p,"        if (showPlayerChoiceDialog && pendingPlaybackInfo != null) {","""        if (editionDialog && editionChoices.size >= 2) {
            EditionChooser(editionChoices, onDismiss = { editionDialog = false }) { edition ->
                selectedEdition = EditionPolicy.key(edition)
                viewModel.onEvent(StreamScreenEvent.OnAddonFilterSelected(null))
                editionDialog = false
            }
        }
        if (showPlayerChoiceDialog && pendingPlaybackInfo != null) {""")
    edit(p,"    year: String?,\n    modifier: Modifier = Modifier\n) {","    year: String?,\n    onEditionClick: (() -> Unit)? = null,\n    modifier: Modifier = Modifier\n) {")
    edit(p,"            // Show episode info or movie info","""            if (onEditionClick != null) {
                androidx.tv.material3.Button(onClick = onEditionClick) {
                    Text(stringResource(R.string.pcore_edition_button))
                }
            }

            // Show episode info or movie info""")
    with p.open("a",encoding="utf-8") as f: f.write('''
@OptIn(ExperimentalTvMaterial3Api::class)
@Composable
private fun EditionChooser(options: List<String>, onDismiss: () -> Unit, onSelected: (String?) -> Unit) {
    val first = remember { FocusRequester() }
    androidx.compose.ui.window.Dialog(onDismissRequest = onDismiss) {
        Column(
            Modifier.width(420.dp).clip(RoundedCornerShape(NuvioTheme.radii.xl))
                .background(NuvioTheme.colors.BackgroundCard).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(stringResource(R.string.pcore_edition_title), style = MaterialTheme.typography.headlineSmall)
            LazyColumn(Modifier.heightIn(max = 270.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(options.size) { index ->
                    androidx.tv.material3.Button(
                        onClick = { onSelected(options[index]) },
                        modifier = Modifier.fillMaxWidth().then(if (index == 0) Modifier.focusRequester(first) else Modifier)
                    ) { Text(options[index], maxLines = 2, overflow = TextOverflow.Ellipsis) }
                }
            }
            androidx.tv.material3.Button(onClick = { onSelected(null) }, modifier = Modifier.fillMaxWidth()) {
                Text(stringResource(R.string.pcore_edition_all))
            }
            LaunchedEffect(Unit) {
                repeat(4) {
                    androidx.compose.runtime.withFrameNanos { }
                    if (runCatching { first.requestFocus() }.getOrDefault(false)) return@LaunchedEffect
                }
            }
        }
    }
}
''')
    s=p.read_text(encoding="utf-8")
    if "import androidx.compose.foundation.layout.heightIn\n" not in s:
        s=s.replace("\n\nimport ","\n\nimport androidx.compose.foundation.layout.heightIn\nimport ",1)
    p.write_text(s,encoding="utf-8")
print("Explicit provider edition chooser; quality and unknown fields are not treated as versions")
