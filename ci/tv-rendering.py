from pathlib import Path
import sys
root=Path(sys.argv[1])
ui=root/"app/src/main/java/com/nuvio/tv"
base=root/"app/src/main/java/com/nuvio/capsule"
def replace(path,old,new):
    s=path.read_text(encoding="utf-8")
    if s.count(old)!=1: raise RuntimeError(f"Unexpected source: {path} {old[:80]}")
    path.write_text(s.replace(old,new,1),encoding="utf-8")

# Retain original successful artwork; do not remove fallback for actual failed images.
replace(base/"CapsuleSources.kt",'        val needsPoster = poster.isNullOrBlank() || poster.startsWith("https://images.metahub.space/")','        val needsPoster = poster.isNullOrBlank()')
replace(base/"CapsuleSources.kt",'            posterPath = resolved.posterPath ?: cached?.posterPath,','            posterPath = cached?.posterPath?.takeIf(String::isNotBlank) ?: resolved.posterPath,')
replace(base/"CubCatalog.kt",'                posterPath = item.posterPath?.takeIf(String::isNotBlank) ?: previous?.posterPath,','                posterPath = previous?.posterPath?.takeIf(String::isNotBlank) ?: item.posterPath,')
replace(base/"CubCatalog.kt",'                backdropPath = item.backdropPath?.takeIf(String::isNotBlank) ?: previous?.backdropPath,','                backdropPath = previous?.backdropPath?.takeIf(String::isNotBlank) ?: item.backdropPath,')
replace(ui/"domain/model/PersonDetail.kt",'            val poster = original?.takeUnless { it.startsWith("https://images.metahub.space/") && !work.poster.isNullOrBlank() }\n                ?: work.poster ?: original','            val poster = original ?: work.poster?.takeIf(String::isNotBlank)')
# A cached, subtle sheen replaces continuous offscreen composition for loading placeholders.
p=ui/"ui/components/Shimmer.kt"
s=p.read_text(encoding="utf-8")
start=s.index("@Composable\nfun Modifier.shimmer")
p.write_text(s[:start]+'''@Composable
fun Modifier.shimmer(active: Boolean = true): Modifier {
    if (!active) return this
    return drawWithCache {
        val sheen = Brush.linearGradient(
            listOf(Color.Transparent, Color.White.copy(alpha = 0.06f), Color.Transparent),
            start = Offset.Zero, end = Offset(size.width, size.height),
        )
        onDrawWithContent { drawContent(); drawRect(sheen) }
    }
}
''',encoding="utf-8")
p=ui/"ui/components/PlaceholderShimmer.kt"
s=p.read_text(encoding="utf-8")
start=s.index("    val shimmerTransition = rememberInfiniteTransition(label = label)")
end=s.index("\n}",start)
p.write_text(s[:start]+'''    return androidx.compose.runtime.remember(label) { androidx.compose.runtime.mutableFloatStateOf(0.15f) }'''+s[end:],encoding="utf-8")
p=ui/"ui/components/Skeletons.kt"
s=p.read_text(encoding="utf-8")
start=s.index('    val transition = rememberInfiniteTransition(label = "shimmer")',s.index("fun rememberShimmerBrush"))
end=s.index("\n}",start)
s=s[:start]+'''    return androidx.compose.runtime.remember(shimmerColors) { Brush.horizontalGradient(shimmerColors) }'''+s[end:]
p.write_text(s,encoding="utf-8")
# The Coil request already applies BlurTransformation for this artwork.
replace(ui/"ui/components/ContinueWatchingSection.kt",'                    modifier = Modifier\n                        .fillMaxSize()\n                        .then(if (shouldBlur) Modifier.blur(12.dp) else Modifier),','                    modifier = Modifier.fillMaxSize(),')
replace(ui/"ui/components/WatchedMarker.kt",'            .shadow(10.dp, shape = CircleShape, spotColor = Color.Transparent)\n','')
replace(ui/"ui/components/ContentCard.kt",'                .data(imageUrl)\n                .crossfade(true)','                .data(imageUrl)\n                .crossfade(160)')
replace(ui/"MainActivity.kt",'            val shouldAutoSelectProfile = rememberLastProfileEnabled &&','            val shouldAutoSelectProfile = profiles.size <= 1 && rememberLastProfileEnabled &&')
replace(root/"app/src/main/res/values-ru/strings.xml",'<string name="search_no_results_title">Нет результатов</string>','<string name="search_no_results_title">Странно? Но ничего похожего нет.</string>')
replace(root/"app/build.gradle.kts","versionCode = 1093","versionCode = 1094")
replace(root/"app/build.gradle.kts",'versionName = "1.1.13"','versionName = "1.1.14"')
print("TV lightweight drawing, stable posters, profile chooser and empty search message applied")
