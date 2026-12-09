import com.android.build.gradle.BaseExtension
import com.lagradost.cloudstream3.gradle.CloudstreamExtension
import org.jetbrains.kotlin.gradle.dsl.JvmTarget
import org.jetbrains.kotlin.gradle.tasks.KotlinJvmCompile
buildscript {
    repositories { google(); mavenCentral(); maven("https://jitpack.io") }
    dependencies {
        classpath("com.android.tools.build:gradle:8.7.3")
        classpath("com.github.recloudstream:gradle:32895aedb6")
        classpath("org.jetbrains.kotlin:kotlin-gradle-plugin:2.1.0")
    }
}
allprojects { repositories { google(); mavenCentral(); maven("https://jitpack.io") } }
subprojects {
    apply(plugin = "com.android.library")
    apply(plugin = "kotlin-android")
    apply(plugin = "com.lagradost.cloudstream3.gradle")
    extensions.configure<CloudstreamExtension>("cloudstream") { setRepo("vanimusic6-sudo/Lampa-Cinema") }
    extensions.configure<BaseExtension>("android") {
        namespace = "com.capsule.online"
        compileSdkVersion(35)
        defaultConfig { minSdk = 23; targetSdk = 35 }
        compileOptions { sourceCompatibility = JavaVersion.VERSION_1_8; targetCompatibility = JavaVersion.VERSION_1_8 }
    }
    tasks.withType<KotlinJvmCompile>().configureEach { compilerOptions { jvmTarget.set(JvmTarget.JVM_1_8) } }
    dependencies { add("cloudstream", "com.lagradost:cloudstream3:pre-release"); add("implementation", kotlin("stdlib")) }
}
