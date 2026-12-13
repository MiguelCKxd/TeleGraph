# 4.2: the phone's APK carried every class of its libraries (four dex files, about 35 MB). The Python
# shell, Toga and the JNI layer find classes by name, so everything they can reach is kept whole and
# keeps its name. Only the libraries that are reached from Kotlin alone are shrunk to what the Compose
# interface uses: Compose (and its icons), CameraX, Media3, Guava, Okio and the Kotlin libraries.
-dontoptimize
-dontobfuscate
-keep class !androidx.compose.**,!androidx.camera.**,!androidx.media3.**,!com.google.common.**,!okio.**,!kotlin.**,!kotlinx.**,** { *; }
# The Compose interface is opened from Python by name (TGNativeRoot) and keeps all of its own code.
-keep class org.tgas.** { *; }
# Libraries built for the JVM mention classes Android does not have; they are never loaded there.
-dontwarn **
