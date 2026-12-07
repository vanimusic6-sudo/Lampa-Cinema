import java.security.KeyStore
import java.security.MessageDigest
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}
val keyFile = System.getenv("LAMPA_ANDROID_KEYSTORE")?.let { file(it) }
val password = System.getenv("LAMPA_ANDROID_SIGNING_PASSWORD")
require(keyFile?.isFile == true && !password.isNullOrEmpty()) { "Permanent signing key required" }
val cert = KeyStore.getInstance("PKCS12").apply { keyFile!!.inputStream().use { load(it, password!!.toCharArray()) } }.getCertificate("androiddebugkey")
val fingerprint = MessageDigest.getInstance("SHA-256").digest(requireNotNull(cert).encoded).joinToString("") { "%02x".format(it.toInt() and 255) }
require(fingerprint == "6682816221abc795f4d07decf01afa6036ef5574d7229a667e33e7ae1be54bec") { "Wrong signing certificate" }
val webAssets = tasks.register<Sync>("stageWebAssets") {
    val web = rootProject.file("../build/offline")
    doFirst {
        check(web.resolve("index.html").isFile && web.resolve("app.min.js").isFile && web.resolve("cinema-native.js").isFile) { "Build Web assets from source first" }
        check(listOf("trailer", "artwork", "wiki", "online").all { web.resolve("capsule/$it.js").isFile }) { "Missing bundled Capsule modules" }
    }
    from(web)
    into(layout.buildDirectory.dir("generated/cinemaAssets/lampa"))
}
android {
    namespace = "com.vanimusic.lampa.offline"
    compileSdk = 35
    defaultConfig {
        applicationId = "com.vanimusic.lampa.offline.player"
        minSdk = 24
        targetSdk = 35
        versionCode = 56
        versionName = "0.10.0-dev"
    }
    signingConfigs {
        create("permanent") {
            storeFile = keyFile
            storePassword = password
            keyAlias = "androiddebugkey"
            keyPassword = password
            enableV2Signing = true
        }
    }
    buildTypes {
        getByName("debug") { signingConfig = signingConfigs.getByName("permanent") }
        getByName("release") {
            signingConfig = signingConfigs.getByName("permanent")
            isMinifyEnabled = false
        }
    }
    sourceSets.getByName("main") {
        res.srcDir(rootProject.file("../android-offline/res"))
        assets.srcDir(layout.buildDirectory.dir("generated/cinemaAssets"))
    }
    buildFeatures { compose = true }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}
tasks.named("preBuild") { dependsOn(webAssets) }
dependencies {
    // Apache-2.0: bounded HTTPS requests and local QR encoding.
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("com.google.zxing:core:3.5.3")
    implementation("androidx.activity:activity-compose:1.10.1")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.9.1")
    implementation("androidx.compose.ui:ui:1.8.3")
    implementation("androidx.compose.foundation:foundation:1.8.3")
    implementation("androidx.compose.animation:animation:1.8.3")
    implementation("androidx.compose.material3:material3:1.3.2")
    // Same Material icon family as the original Gemini export (AndroidX, Apache-2.0).
    implementation("androidx.compose.material:material-icons-extended:1.7.8")
}
