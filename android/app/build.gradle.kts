plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "vn.votrivalley.reader"
    compileSdk = 35
    defaultConfig {
        applicationId = "vn.votrivalley.reader"
        minSdk = 29
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
        applicationIdSuffix = ".giong"  // bản thử, cài song song với Reader chính
        ndk { abiFilters += listOf("arm64-v8a", "x86_64") }
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }
    val keystore = System.getenv("KEYSTORE_FILE")
    if (!keystore.isNullOrEmpty()) {
        signingConfigs.getByName("debug") {
            storeFile = file(keystore)
            storePassword = System.getenv("KEYSTORE_PASSWORD")
            keyAlias = "votri"
            keyPassword = System.getenv("KEYSTORE_PASSWORD")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
}

dependencies {
    implementation(files("libs/sherpa-onnx.aar"))
    testImplementation("junit:junit:4.13.2")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    androidTestImplementation("androidx.test:runner:1.6.2")
}
