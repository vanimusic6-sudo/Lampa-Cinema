import com.lagradost.cloudstream3.gradle.CloudstreamExtension
version = 2
extensions.configure<CloudstreamExtension>("cloudstream") {
    description = "Capsule Online: authorised media library and Russian TMDB metadata"
    authors = listOf("Capsule")
    status = 3
    tvTypes = listOf("Movie", "TvSeries")
    language = "ru"
}
