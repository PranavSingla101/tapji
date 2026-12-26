plugins { id("com.android.application") }

android {
    namespace = "app.tapji"
    compileSdk = 35

    defaultConfig {
        applicationId = "app.tapji"
        minSdk = 30
        targetSdk = 35
        versionCode = 1
        versionName = "0.1"
        buildConfigField("String", "SERVER", "\"${property("tapjiServer")}\"")
    }
    buildFeatures { buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    // Reads words in a picture on the phone itself. Handles English and Hindi letters.
    implementation("com.google.mlkit:text-recognition-devanagari:16.0.1")
    testImplementation("junit:junit:4.13.2")
}
