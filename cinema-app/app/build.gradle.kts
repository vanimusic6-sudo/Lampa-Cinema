import java.security.KeyStore
import java.security.MessageDigest

plugins {
 id("com.android.application")
 id("org.jetbrains.kotlin.android")
 id("org.jetbrains.kotlin.plugin.compose")
}
val keyFile = System.getenv("LAMPA_ANDROID_KEYSTORE")?.let { file(it) }
val password = System.getenv("LAMPA_ANDROID_SIGNING_PASSWORD")
val signingAvailable = keyFile?.isFile == true && !password.isNullOrEmpty()
if(signingAvailable) {
 val cert = KeyStore.getInstance("PKCS12").apply { keyFile!!.inputStream().use { load(it,password!!.toCharArray()) } }.getCertificate("androiddebugkey")
 val fingerprint = MessageDigest.getInstance("SHA-256").digest(requireNotNull(cert).encoded).joinToString("") { "%02x".format(it.toInt() and 255) }
 require(fingerprint == "6682816221abc795f4d07decf01afa6036ef5574d7229a667e33e7ae1be54bec") { "Wrong permanent certificate" }
}
android {
 namespace = "com.vanimusic.cinema"
 compileSdk = 35
 defaultConfig {
  applicationId = "com.vanimusic.lampa.offline.player"
  minSdk = 24
  targetSdk = 35
  versionCode = 27
  versionName = "0.6.0"
  testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
 }
 signingConfigs {
  if(signingAvailable) create("permanent") {
   storeFile = keyFile
   storePassword = password
   keyAlias = "androiddebugkey"
   keyPassword = password
   enableV2Signing = true
  }
 }
 buildTypes {
  getByName("release") {
   if(signingAvailable) signingConfig = signingConfigs.getByName("permanent")
   isMinifyEnabled = false
  }
 }
 buildFeatures { compose = true; buildConfig = true }
 compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
 kotlinOptions { jvmTarget = "17" }
}
gradle.taskGraph.whenReady {
 if(allTasks.any{it.name.contains("Release",ignoreCase=true) && it.name.contains("assemble",ignoreCase=true)}) require(signingAvailable) { "Release requires permanent signing credentials" }
}
dependencies {
 implementation("androidx.activity:activity-compose:1.10.0")
 implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
 implementation("androidx.lifecycle:lifecycle-runtime-compose:2.8.7")
 implementation("androidx.compose.ui:ui:1.7.8")
 implementation("androidx.compose.foundation:foundation:1.7.8")
 implementation("androidx.compose.animation:animation:1.7.8")
 implementation("androidx.compose.material3:material3:1.3.1")
 implementation("androidx.media3:media3-exoplayer:1.5.1")
 implementation("androidx.media3:media3-exoplayer-hls:1.5.1")
 implementation("androidx.media3:media3-ui:1.5.1")
 testImplementation("junit:junit:4.13.2")
 testImplementation("org.json:json:20240303")
 androidTestImplementation("androidx.test.ext:junit:1.2.1")
 androidTestImplementation("androidx.compose.ui:ui-test-junit4:1.7.8")
 debugImplementation("androidx.compose.ui:ui-test-manifest:1.7.8")
}
