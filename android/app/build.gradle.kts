import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("com.chaquo.python")
}

val repo = rootDir.parentFile
// Where Python 3.10 is on this machine, if it is not on the PATH.
val local = Properties().apply {
    rootDir.resolve("local.properties").takeIf { it.exists() }?.inputStream()?.use(::load)
}
val toolVersion = Regex("""APP_VERSION = "([\d.]+)"""")
    .find(repo.resolve("src/theme.py").readText())!!.groupValues[1]
// Raise this for a second APK of the same tool version; Android only installs
// over an app when the number grows. 3.40, first build -> 30401; the second is
// 30402 and calls itself 3.40.1.
val apkBuild = 2
val apkVersion = if (apkBuild > 1) "$toolVersion.${apkBuild - 1}" else toolVersion
val apkCode = toolVersion.split(".").let { it[0].toInt() * 10000 + it[1].toInt() * 10 + apkBuild }
// The release key lives outside the checkout, in the folder local.properties names
// as signing.dir. Without it assembleRelease still builds, but unsigned.
val signing = local.getProperty("signing.dir")?.let(::File)?.takeIf { it.isDirectory }
val signingKeys = Properties().apply {
    signing?.resolve("signing.properties")?.inputStream()?.use(::load)
}

// The PC app's own code and templates, copied in at build time: one task loop,
// two apps. Left out is what only a PC has; `dpi` has a stand-in here.
val pcOnly = listOf("app", "app_settings", "autostart", "contact", "dpi", "fonts", "hotkeys",
    "recorder", "single_instance", "theme", "updater").map { "$it.py" }
val sharedPython = layout.buildDirectory.dir("shared-python")
val syncShared by tasks.registering(Sync::class) {
    into(sharedPython)
    from(repo.resolve("src")) { include("*.py"); exclude(pcOnly) }
    from(repo.resolve("screenshots")) {
        into("screenshots")
        // Everything, not just *.png: some end in .PNG and one library is an .npz.
        exclude("playtogether/**")
    }
}

android {
    namespace = "io.github.long173.onmyojitool"
    compileSdk = 35

    defaultConfig {
        applicationId = "io.github.long173.onmyojitool"
        minSdk = 30          // the first Android that lets a service take a screenshot
        targetSdk = 35
        versionCode = apkCode
        versionName = apkVersion
        // Phones, emulators, and (x86) the image it is tried on, only when asked for:
        // gradle assembleDebug -Pabis=x86
        val abis = providers.gradleProperty("abis").getOrElse("arm64-v8a,x86_64")
        ndk { abiFilters += abis.split(",") }
    }
    if (signing != null) signingConfigs.create("release") {
        storeFile = signing.resolve("onmyoji-tool.jks")
        storePassword = signingKeys.getProperty("password")
        keyAlias = "onmyoji-tool"
        keyPassword = signingKeys.getProperty("password")
    }
    buildTypes {
        debug { versionNameSuffix = "-debug" }
        release { signingConfig = signingConfigs.findByName("release") }
    }
    buildFeatures { buildConfig = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    sourceSets {
        getByName("main").assets.srcDir(repo.resolve("assets/fonts"))
        getByName("debug").assets.srcDir(repo.resolve("tests/fixtures/area_boss"))
    }
}

chaquopy {
    defaultConfig {
        version = "3.10"     // the newest with an OpenCV build for Android
        local.getProperty("build.python")?.let { buildPython(it) }
        pip {
            install("numpy==1.23.3")
            install("opencv-python==4.5.1.48")
        }
    }
    sourceSets.getByName("main").srcDir(sharedPython)
}

tasks.matching { it.name.endsWith("PythonSources") }.configureEach { dependsOn(syncShared) }
