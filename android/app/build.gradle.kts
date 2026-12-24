import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "io.github.zvikaz.shiurim"
    compileSdk = 36

    defaultConfig {
        applicationId = "io.github.zvikaz.shiurim"
        minSdk = 26
        targetSdk = 36  // Google Play's minimum for new apps and updates
        versionCode = 5  // raised for every Google Play upload
        versionName = "1.0"
        // the site the app browses: its catalog.json, and a file per series of its lessons (see podtuber/index_page.py)
        // (-PsiteUrl=http://10.0.2.2:8765/ for an emulator to browse one served by tools/preview_site.py)
        val siteUrl = providers.gradleProperty("siteUrl").getOrElse("https://zvikaz.github.io/podtuber/")
        buildConfigField("String", "SITE_URL", "\"$siteUrl\"")
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    signingConfigs {
        // one debug key for every build (here, and the site's workflow), so each APK installs over the one before;
        // Android's standard debug key, not a secret (a Play release is signed with its own)
        getByName("debug") {
            storeFile = rootProject.file("debug.keystore")
            storePassword = "android"
            keyAlias = "androiddebugkey"
            keyPassword = "android"
        }
        // Google Play's upload key: SIGNING_PROPERTIES names a keystore.properties file (storeFile, relative to
        // it, storePassword, keyAlias, keyPassword), kept out of the repository. Without it, release isn't signed
        System.getenv("SIGNING_PROPERTIES")?.let { path ->
            val file = File(path)
            val props = Properties().apply { file.inputStream().use { load(it) } }
            create("release") {
                storeFile = file.absoluteFile.parentFile.resolve(props.getProperty("storeFile"))
                storePassword = props.getProperty("storePassword")
                keyAlias = props.getProperty("keyAlias")
                keyPassword = props.getProperty("keyPassword")
            }
        }
    }
    // whether the app is on Google Play for all: then the site's app asks its listeners to move there (Moving.kt).
    // Turn on only once the app's page in Google Play is public (-PmovedToPlay=true, to try it before)
    val movedToPlay = providers.gradleProperty("movedToPlay").getOrElse("false").toBoolean()
    // to try the move on an emulator, which has no Google Play to say it installed the app from the site's link:
    // -PfromSiteForTests=true makes a release build act as if it had
    val fromSiteForTests = providers.gradleProperty("fromSiteForTests").getOrElse("false").toBoolean()
    buildTypes {
        // the site's app (the site's workflow builds debug): it moves its listeners to Google Play's
        debug {
            buildConfigField("boolean", "SITE_APP", "true")
            buildConfigField("boolean", "MOVED_TO_PLAY", "$movedToPlay")
            buildConfigField("boolean", "FROM_SITE_FOR_TESTS", "false")
        }
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release")
            buildConfigField("boolean", "SITE_APP", "false")
            buildConfigField("boolean", "MOVED_TO_PLAY", "$movedToPlay")
            buildConfigField("boolean", "FROM_SITE_FOR_TESTS", "$fromSiteForTests")
        }
    }
    buildFeatures {
        buildConfig = true
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    val media3 = "1.6.1"
    implementation("androidx.media3:media3-exoplayer:$media3")
    implementation("androidx.media3:media3-session:$media3")
    implementation("androidx.media3:media3-ui:$media3")
    implementation("androidx.core:core-ktx:1.15.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.8.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-guava:1.8.1")
    implementation("com.android.installreferrer:installreferrer:2.2")  // whether Play's app came from the site's

    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")  // Android's own is a stub in JVM tests
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
}
